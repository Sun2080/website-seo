"""Read an explicit static build. Links are compared to a file index, never fetched."""
import hashlib
import os
import re
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from seo_crawl import check_membership, crawl_allowed, inspect_sitemap, robots_groups
from seo_html import (Document, HeadingChecks, check_canonical, check_markup, check_source_size,
                      meta_blocks, validate_options, validate_markup)
from seo_urls import escaped, is_origin, normalized, require, resolve, valid_path

MAX_HTML = 4 * 1024 * 1024
INDEX = ("index.html", "index.htm")
DOWNLOAD = re.compile(r"\.(?:zip|7z|rar|tar|gz|pdf|exe|dmg|pkg|msi|apk|deb|iso)$", re.I)
SITE_FIELDS = {"origin", "entries", "allow_orphans", "exclude", "dynamic_routes", "pages",
               "expect", "agents", "allow_shared_h1", "canonical"}
PAGE_FIELDS = {"path", "contains", "links", "link_targets", "expected_title", "expect",
               "canonical", "jsonld", "crawl", "in_sitemap"}


def encode(path):
    return quote(path, safe="/:@!$&'()*+,;=-._~")


def route(path):
    # File keys are quoted once. Never decode an encoded separator into another route.
    if re.search(r"%(?![A-Fa-f0-9]{2})|%2f|%5c|%00|\\", path, re.I):
        return None
    try:
        raw = unquote(path, errors="strict")
    except UnicodeError:
        return None
    if any(part in (".", "..") for part in raw.split("/")):
        return None
    return encode(raw)


def validate(plan):
    require(isinstance(plan, dict) and plan.keys() <= SITE_FIELDS, "静态目录清单含未知字段")
    origin = plan.get("origin", "https://example.test")
    require(is_origin(origin), "origin 应为不含路径与凭据的 HTTP(S) 来源")
    validate_options(plan)
    require(plan.get("canonical", "self") == "self", "全站 canonical 预期只支持 self")
    require("pages" not in plan or isinstance(plan["pages"], list))
    require("entries" not in plan or plan["entries"], "entries 不得为空")
    for key in ("entries", "allow_orphans", "exclude", "dynamic_routes"):
        values = plan.get(key, [])
        require(isinstance(values, list))
        validate_paths(values)
    for item in plan.get("pages", []):
        require(isinstance(item, dict) and item.keys() <= PAGE_FIELDS)
        validate_markup(item)
        policy = item.get("expect", plan.get("expect"))
        for key in ("crawl", "in_sitemap"):
            require(key not in item or type(item[key]) is bool)
        require("in_sitemap" not in item or "origin" in plan, "检查静态 sitemap 须指定实际 origin")
        require(not item.get("in_sitemap") or policy != "noindex", "禁止索引的页面不得要求列入 sitemap")
        require(policy != "indexable" or item.get("crawl", True))
    validate_paths([p.get("path") for p in plan.get("pages", [])])
    for item in [plan, *plan.get("pages", [])]:
        require("expect" not in item or item["expect"] in ("noindex", "indexable"))
    if "agents" in plan:
        require("expect" in plan or any("expect" in p for p in plan.get("pages", [])),
                "指定 agents 时需提供静态 meta 索引预期")
    return normalized(origin).rstrip("/")


def validate_paths(paths):
    seen = set()
    for path in paths:
        require(valid_path(path) and "?" not in path, "静态页面须为不带查询和片段的站内路径")
        key = route(path)
        require(key and key not in seen, "静态路径无效或重复")
        seen.add(key)


def files_in(root):
    """Build a closed inventory. Skip hidden entries, refuse to follow symlinks."""
    require(root.is_dir() and not root.is_symlink(), "静态目录不存在或是符号链接")
    root = root.resolve()
    require(root.parent != root, "请指定构建输出目录")
    files, pages, skipped, empty = set(), {}, set(), set()

    def failed(error):
        raise error

    for parent, dirs, names in os.walk(root, onerror=failed, followlinks=False):
        for name in [*dirs, *names]:
            path = Path(parent, name)
            key = encode("/" + path.relative_to(root).as_posix())
            if name.startswith(".") and key != "/.well-known":
                if name in dirs:
                    dirs.remove(name)
                continue
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                skipped.add(key)
                if name in dirs:
                    dirs.remove(name)
                continue
            if name in dirs:
                continue
            if not path.is_file():
                skipped.add(key)
                continue
            files.add(key)
            if path.stat().st_size == 0:
                empty.add(key)
            if path.suffix.lower() in (".html", ".htm") and not key.startswith("/.well-known/"):
                url = key[:-len(name)] if name in INDEX else key
                require(url not in pages, "多个首页文件对应相同静态路径")
                pages[url] = path
                if key in empty:
                    empty.add(url)
    require(pages, "没有找到可检查的 HTML 文件")
    return files, dict(sorted(pages.items())), skipped, empty


def canonical_path(path, pages, files):
    if path in pages:
        return path
    for name in INDEX:
        if path.endswith("/" + name) and path in files and path[:-len(name)] in pages:
            return path[:-len(name)]
    if path not in files and path + "/" in pages:
        return path + "/"
    return path


def read_source(file):
    """Only for indexed files, including the two explicitly requested control files."""
    try:
        if not file.is_symlink() and file.is_file():
            with file.open("rb") as stream:
                body = stream.read(MAX_HTML + 1)
            if len(body) <= MAX_HTML:
                return body.decode("utf-8"), len(body)
    except (OSError, UnicodeError):
        pass
    return None, 0


def read_page(file):
    text, size = read_source(file)
    if text is not None:
        try:
            doc = Document(text)
            doc.size = size
            return doc
        except (AssertionError, RecursionError):
            pass
    return None


def reachable_from(entries, edges):
    distance = {path: 0 for path in entries}
    pending = deque(distance)
    while pending:
        source = pending.popleft()
        for target in edges.get(source, ()):
            if target not in distance:
                distance[target] = distance[source] + 1
                pending.append(target)
    return distance


def under_skipped(dest, skipped):
    return any(dest == p or dest.startswith(p + "/") for p in skipped)


def link_key(source, target, *, download=False):
    # A download needs positive evidence of a nonempty file even if its markup changes.
    kind = "download" if download else "link"
    return hashlib.sha256(f"{kind}\n{source}\n{target}".encode()).hexdigest()[:20]


def scan(root, plan, origin, *, tracked=None):
    files, documents, skipped, empty = files_in(root)
    checks = []

    def record(path, check, ok, reason, agent=None, **extra):
        status = "NOT_RUN" if ok is None else "PASS" if ok else "FAIL"
        checks.append(dict(path=path, check=check, status=status, detail="" if ok else reason,
                           agent=agent, **extra))

    # Resolve aliases only to locate files. Use the declared URL for all checks,
    # including relative links and the identity of a missing or restored page.
    entry_urls = plan.get("entries", ["/"])
    orphan_urls = plan.get("allow_orphans", [])
    aliases = {}
    for value in [*(p["path"] for p in plan.get("pages", [])), *entry_urls, *orphan_urls]:
        key = canonical_path(route(value), documents, files)
        aliases.setdefault(key, escaped(value))

    def destination(key):
        path = canonical_path(key, documents, files)
        return aliases.get(path, path)

    def path_for(value):
        return destination(route(value))

    pages = {aliases.get(k, k): file for k, file in documents.items()}
    empty = {aliases.get(k, k) for k in empty}
    entries = {path_for(p) for p in entry_urls}
    exemptions = {path_for(p) for p in orphan_urls}
    dynamic = {route(p) for p in plan.get("dynamic_routes", [])}
    custom = {path_for(p["path"]): p for p in plan.get("pages", [])}
    require(len(custom) == len(plan.get("pages", [])), "同一页面配置了多个别名")
    require(not dynamic.intersection(documents.keys() | files | {route(p) for p in aliases.values()}),
            "动态路由与静态文件重叠")
    excluded = {path_for(p) for p in plan.get("exclude", [])}
    require(excluded <= pages.keys() and excluded.isdisjoint(entries | exemptions | custom.keys()),
            "排除项须匹配静态页面，不能同时作为入口、独立页或指定样本")
    for path in excluded:
        del pages[path]
    require(pages, "排除后没有可检查的 HTML 文件")
    for path in sorted(skipped):
        record(path, "file", None, "跳过链接或非常规文件")
    # Multiple declarations may collapse into a single document only once it exists.
    # Keep each entry's file requirement independent of that document's URL.
    for path in sorted({escaped(p) for p in entry_urls + orphan_urls} - custom.keys()):
        record(path, "declared_path", path_for(path) in pages, "清单指定的入口或独立页面不存在")
    for path in sorted(custom.keys() - pages.keys()):
        record(path, "page", False, "清单指定的静态页面不存在")

    def read_control(name):
        return read_source(root / name)[0] if "/" + name in files else None

    check_map = any("in_sitemap" in p for p in custom.values())
    check_robots = any("crawl" in p for p in custom.values())
    groups = robots_groups(read_control("robots.txt")) if check_robots else None
    if check_map:
        urls = inspect_sitemap(read_control("sitemap.xml"), origin,
                               lambda *args: record("/sitemap.xml", *args))
    headings = HeadingChecks(plan)
    edges, ids, fragments = defaultdict(set), {}, defaultdict(list)
    agents = [a.lower() for a in plan.get("agents", ["*"])]
    blocked, canonical, conflicts = set(), {}, set()
    tested = defaultdict(int)
    broken, uncertain = defaultdict(dict), defaultdict(set)
    rechecked = defaultdict(set)
    stats = dict(html=len(pages), excluded=len(excluded), internal=0, external=0, dynamic=0, fragments=0)

    def problem(src, target, position, reason, *, download=False):
        # No query, raw destination, fragment or link text in the report.
        key = link_key(src, target, download=download)
        broken[src].setdefault(key, (position, reason))

    def confirm(src, target):
        if tracked:
            for download in (False, True):
                key = link_key(src, target, download=download)
                if key in tracked:
                    rechecked[src].add(key)

    for path, file in pages.items():
        doc = read_page(file)
        record(path, "page", None if doc is None else True, "无法读取 UTF-8 HTML、超过 4 MiB 或解析未完成")
        if doc is None:
            continue
        ids[path] = doc.ids
        spec = dict(custom.get(path, {}))
        if "canonical" in plan:
            spec.setdefault("canonical", plan["canonical"])

        def markup(name, ok, why, agent=None):
            record(path, name, ok, why, agent)

        headings.inspect(path, doc, spec, markup)
        policy = spec.get("expect", plan.get("expect"))
        for agent in agents:
            denied = meta_blocks(doc, agent)
            if denied:
                blocked.add(path)
            if policy:
                markup("meta_index", denied == (policy == "noindex"), "源 HTML 中的 meta 索引指令与预期不符", agent)
            elif denied:
                markup("meta_index", None, "发现禁止索引声明，需指定此环境的预期", agent)
            if check_robots and (policy == "indexable" or "crawl" in spec):
                allowed = crawl_allowed(groups, path, agent)
                markup("robots", None if allowed is None else allowed == spec.get("crawl", True),
                       "未取得可判定的规则" if allowed is None else "抓取规则与预期不符", agent)
        url = origin + path
        check_source_size(doc.size, agents, markup)
        check_markup(spec, doc, url, markup)
        targets = check_canonical(spec, doc, url, markup)
        if check_map:
            alias = any(t and t != url for t in targets)
            check_membership(url, urls, spec, alias or path in blocked or policy == "noindex", markup)
        if targets and len(set(targets)) == 1 and targets[0]:
            canonical[path] = targets[0]
        elif targets:
            conflicts.add(path)
        base = resolve(url, doc.base) if doc.base else url
        if doc.base is not None:
            record(path, "base", bool(base), "无法解析 base")
        for position, href in zip(doc.link_positions, doc.links):
            if re.match(r"^(?:mailto|tel|sms|data|blob|javascript):", href, re.I):
                continue
            target = resolve(base, href)
            if not target:
                problem(path, href, position, "地址无法解析")
                continue
            if not target.startswith(origin + "/"):
                stats["external"] += 1
                continue
            parts = urlsplit(target)
            ref = target[len(origin):]  # Keep the full URL identity, including empty ? and #.
            key = route(parts.path)
            if not key:
                problem(path, ref, position, "路径编码无效")
                continue
            if key in dynamic:
                stats["dynamic"] += 1
                continue
            stats["internal"] += 1
            tested[path] += 1
            dest = destination(key)
            download = bool(href in doc.downloads or DOWNLOAD.search(key)
                            or tracked and link_key(path, ref, download=True) in tracked)
            if dest in pages:
                edges[path].add(dest)
            elif dest not in files and dest not in excluded:
                if under_skipped(dest, skipped):
                    uncertain[path].add(position)
                else:
                    problem(path, ref, position, "静态目录缺少目标", download=download)
                continue
            if download and dest in empty:
                problem(path, ref, position, "下载目标为空文件", download=True)
            elif dest in pages and parts.fragment:
                fragments[path].append((position, dest, parts.fragment, ref, download))
                stats["fragments"] += 1
            else:
                confirm(path, ref)

    if check_map and urls is not None:
        # This directory cannot establish how an application resolves unobserved URLs.
        unobserved = sum(url[len(origin):] not in ids for url in urls)
        record("/sitemap.xml", "sitemap_targets", None if unobserved else True,
               f"{unobserved} 个站内地图地址未能对应到已解析的静态页面，请核对别名、资源或实际响应")
    for path, target in canonical.items():
        if target == origin + path:
            if path not in blocked:
                record(path, "canonical_target", True, "")
            continue
        key = route(urlsplit(target).path)
        if not target.startswith(origin + "/") or not key or key in dynamic or "?" in target:
            ok = None
        else:
            dest = destination(key)
            if dest in excluded or dest in pages and dest not in ids or under_skipped(dest, skipped):
                ok = None
            else:
                ok = (dest in pages and dest not in blocked and dest not in conflicts
                      and canonical.get(dest, target) == target)
        record(path, "canonical_target", ok, "目标在静态范围外或未读全" if ok is None else
               "首选目标不存在、禁止索引或再次指向其他地址")
    for item in headings.duplicates(ids.keys() == pages.keys()):
        record(*item)
    for path, links in fragments.items():
        for position, dest, fragment, ref, download in links:
            if dest not in ids:
                uncertain[path].add(position)
            elif unquote(fragment) not in ids[dest] and unquote(fragment).lower() != "top":
                problem(path, ref, position, "缺少片段目标", download=download)
            else:
                confirm(path, ref)
    distances = reachable_from(entries & pages.keys(), edges)
    complete = entries <= ids.keys() and distances.keys() <= ids.keys()
    for path in ids:
        errors = broken[path]
        extra = {"tested": tested[path]}
        fixed = rechecked.get(path, set()).difference(errors)
        if fixed and not uncertain[path]:
            extra["rechecked"] = sorted(fixed)
        if errors:
            detail = "，".join(f"第{line}行第{col}列 {why}" for (line, col), why in list(errors.values())[:5])
            record(path, "internal_links", False, f"{len(errors)} 个目标异常，{detail}",
                   issues=sorted(errors), **extra)
        else:
            record(path, "internal_links", None if uncertain[path] else True, "部分目标未能核实", **extra)
        if uncertain[path] and errors:
            record(path, "link_coverage", None, "部分目标未能核实")
        if path not in exemptions:
            found = path in distances
            record(path, "reachable", found if complete or found else None,
                   "从入口沿静态链接不可达" if complete else "入口或中间页面未读完")
    stats.update(parsed=len(ids), reachable=len(distances), max_depth=max(distances.values(), default=None),
                 exempt=len(exemptions & pages.keys()))
    return checks, stats

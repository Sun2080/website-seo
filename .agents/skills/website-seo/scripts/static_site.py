"""Read an explicit static build. Links are compared to a file index, never fetched."""
import hashlib
import os
import re
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from seo_html import (Document, HeadingChecks, check_markup, is_origin, meta_blocks, normalized,
                      require, resolve, valid_path, validate_options, validate_markup)

MAX_HTML = 4 * 1024 * 1024
INDEX = ("index.html", "index.htm")
SITE_FIELDS = {"origin", "entries", "allow_orphans", "exclude", "dynamic_routes", "pages",
               "expect", "agents", "allow_shared_h1"}
PAGE_FIELDS = {"path", "contains", "links", "link_targets", "expected_title", "expect"}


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
    require("pages" not in plan or isinstance(plan["pages"], list))
    require("entries" not in plan or plan["entries"], "entries 不得为空")
    for key in ("entries", "allow_orphans", "exclude", "dynamic_routes"):
        values = plan.get(key, [])
        require(isinstance(values, list))
        validate_paths(values)
    for item in plan.get("pages", []):
        require(isinstance(item, dict) and item.keys() <= PAGE_FIELDS)
        validate_markup(item)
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
    files, pages, skipped = set(), {}, set()

    def failed(error):
        raise error

    for parent, dirs, names in os.walk(root, onerror=failed, followlinks=False):
        for name in [*dirs, *names]:
            path = Path(parent, name)
            key = encode("/" + path.relative_to(root).as_posix())
            if name.startswith("."):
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
            if path.suffix.lower() in (".html", ".htm"):
                url = key[:-len(name)] if name in INDEX else key
                require(url not in pages, "多个首页文件对应相同静态路径")
                pages[url] = path
    require(pages, "没有找到可检查的 HTML 文件")
    return files, dict(sorted(pages.items())), skipped


def canonical_path(path, pages, files):
    if path in pages:
        return path
    for name in INDEX:
        if path.endswith("/" + name) and path in files:
            return path[:-len(name)]
    if path not in files and path + "/" in pages:
        return path + "/"
    return path


def read_page(file):
    try:
        if file.is_symlink() or not file.is_file():
            return None
        with file.open("rb") as stream:
            body = stream.read(MAX_HTML + 1)
        if len(body) <= MAX_HTML:
            return Document(body.decode("utf-8-sig"))
    except (OSError, UnicodeError, AssertionError, RecursionError):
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


def scan(root, plan, origin):
    files, pages, skipped = files_in(root)
    checks = []

    def record(path, check, ok, reason, agent=None, **extra):
        status = "NOT_RUN" if ok is None else "PASS" if ok else "FAIL"
        checks.append(dict(path=path, check=check, status=status, detail="" if ok else reason,
                           agent=agent, **extra))

    def path_for(value):
        return canonical_path(route(value), pages, files)

    entries = {path_for(p) for p in plan.get("entries", ["/"])}
    exemptions = {path_for(p) for p in plan.get("allow_orphans", [])}
    dynamic = {route(p) for p in plan.get("dynamic_routes", [])}
    custom = {path_for(p["path"]): p for p in plan.get("pages", [])}
    require(len(custom) == len(plan.get("pages", [])), "同一页面配置了多个别名")
    require(not dynamic.intersection(pages.keys() | files), "动态路由与静态文件重叠")
    excluded = {path_for(p) for p in plan.get("exclude", [])}
    require(excluded <= pages.keys() and excluded.isdisjoint(entries | exemptions | custom.keys()),
            "排除项须匹配静态页面，不能同时作为入口、独立页或指定样本")
    for path in excluded:
        files.add(path)
        del pages[path]
    require(pages, "排除后没有可检查的 HTML 文件")
    for path in sorted(skipped):
        record(path, "file", None, "跳过链接或非常规文件")
    for path in sorted((entries | exemptions | custom.keys()) - pages.keys()):
        record(path, "page", False, "清单指定的静态页面不存在")
    headings = HeadingChecks(plan)
    edges, ids, fragments = defaultdict(set), {}, defaultdict(list)
    broken, uncertain = defaultdict(dict), defaultdict(set)
    stats = dict(html=len(pages), excluded=len(excluded), internal=0, external=0, dynamic=0, fragments=0)

    def problem(src, target, position, reason):
        # No query, raw destination, fragment or link text in the report.
        key = hashlib.sha256((reason + "\n" + target).encode()).hexdigest()[:20]
        broken[src].setdefault(key, (position, reason))

    for path, file in pages.items():
        doc = read_page(file)
        record(path, "page", None if doc is None else True, "无法读取 UTF-8 HTML、超过 4 MiB 或解析未完成")
        if doc is None:
            continue
        ids[path] = doc.ids
        spec = custom.get(path, {})

        def markup(name, ok, why):
            record(path, name, ok, why)

        headings.inspect(path, doc, spec, markup)
        policy = spec.get("expect", plan.get("expect"))
        if policy:
            for agent in plan.get("agents", ["*"]):
                record(path, "meta_index", meta_blocks(doc, agent.lower()) == (policy == "noindex"),
                       "源 HTML 中的 meta 索引指令与预期不符", agent.lower())
        url = origin + path
        check_markup(spec, doc, url, markup)
        base = resolve(url, doc.base) if doc.base else url
        if not base:
            record(path, "base", False, "无法解析 base")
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
            key = route(parts.path)
            if not key:
                problem(path, parts.path, position, "路径编码无效")
                continue
            if key in dynamic:
                stats["dynamic"] += 1
                continue
            stats["internal"] += 1
            dest = canonical_path(key, pages, files)
            if dest in pages:
                edges[path].add(dest)
                if parts.fragment:
                    fragments[path].append((position, dest, parts.fragment))
                    stats["fragments"] += 1
            elif dest not in files:
                if any(dest == p or dest.startswith(p + "/") for p in skipped):
                    uncertain[path].add(position)
                else:
                    problem(path, dest, position, "静态目录缺少目标")

    for item in headings.duplicates(ids.keys() == pages.keys()):
        record(*item)
    for path, links in fragments.items():
        for position, dest, fragment in links:
            if dest not in ids:
                uncertain[path].add(position)
            elif unquote(fragment) not in ids[dest] and unquote(fragment).lower() != "top":
                problem(path, dest + "#" + fragment, position, "缺少片段目标")
    distances = reachable_from(entries & pages.keys(), edges)
    complete = entries <= ids.keys() and distances.keys() <= ids.keys()
    for path in ids:
        errors = broken[path]
        if errors:
            detail = "，".join(f"第{line}行第{col}列 {why}" for (line, col), why in list(errors.values())[:5])
            record(path, "internal_links", False, f"{len(errors)} 个目标异常，{detail}", issues=sorted(errors))
        else:
            record(path, "internal_links", None if uncertain[path] else True, "部分目标未能核实")
        if path in uncertain and errors:
            record(path, "link_coverage", None, "部分目标未能核实")
        if path not in exemptions:
            found = path in distances
            record(path, "reachable", found if complete or found else None,
                   "从入口沿静态链接不可达" if complete else "入口或中间页面未读完")
    stats.update(parsed=len(ids), reachable=len(distances), max_depth=max(distances.values(), default=None),
                 exempt=len(exemptions & pages.keys()))
    return checks, stats

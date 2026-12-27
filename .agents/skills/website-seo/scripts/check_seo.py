"""检查静态目录、离线响应或本机样本，说明见 references/local-check.md。"""
import argparse
import http.client
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET


if __name__ == "__main__":
    # Keep a copied Skill read-only and runnable with python -I.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import audit_report
from seo_html import (Document, HeadingChecks, PlanError, escaped, is_origin, normalized, require,
                      resolve, valid_path, valid_url_text, validate_markup, check_markup,
                      validate_options, meta_blocks)


STATUSES = {
    "indexable": {200}, "noindex": {200}, "protected": {401, 403},
    "gone": {404, 410}, "redirect": {301, 308},
}
MARKUP_FIELDS = {"expected_title", "contains", "links", "link_targets", "jsonld"}
HTML_FIELDS = MARKUP_FIELDS | {"canonical", "crawl"}
PAGE_FIELDS = {"path", "expect", "location", "in_sitemap"} | HTML_FIELDS
RESPONSE_FIELDS = {"status", "headers", "html"}
MAX_BODY = 4 * 1024 * 1024


def unique_keys(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "JSON 存在重复键")
    return result


def invalid_number(_):
    raise PlanError("JSON 数值无效")


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_keys, parse_constant=invalid_number)


def validate(plan, local):
    fields = {"origin", "agents", "pages", "check_headings", "allow_shared_h1"}
    if not local:
        fields.update(("robots", "sitemap"))
    require(isinstance(plan, dict) and plan.keys() <= fields)
    require(type(plan.get("check_headings", False)) is bool)
    require("allow_shared_h1" not in plan or plan.get("check_headings"))
    require(is_origin(plan.get("origin")), "origin 应为不含路径与凭据的 HTTP(S) 来源")
    validate_options(plan)
    for field in ("robots", "sitemap"):
        require(isinstance(plan.get(field, ""), str))
    pages = plan.get("pages")
    require(isinstance(pages, list) and pages, "pages 必须是非空列表")
    seen = set()
    for i, page in enumerate(pages, 1):
        allowed = PAGE_FIELDS if local else PAGE_FIELDS | RESPONSE_FIELDS
        require(isinstance(page, dict) and page.keys() <= allowed, f"样本 {i} 字段未知或混用两种模式")
        path, policy = page.get("path"), page.get("expect")
        require(valid_path(path) and path.isascii() and escaped(path) not in seen,
                f"样本 {i} 请求路径无效或重复，中文请使用 URL 编码")
        seen.add(escaped(path))
        require(isinstance(policy, str) and policy in STATUSES)
        html_page = policy in ("indexable", "noindex")
        require(html_page or not page.keys() & HTML_FIELDS)
        validate_markup(page)
        require(policy != "redirect" or "location" in page, "迁移样本需给出 location")
        require("location" not in page or policy in ("redirect", "protected"))
        for key in ("location", "canonical"):
            if key in page:
                target = page[key]
                require(valid_path(target) or (key == "canonical" and target == "self"),
                        f"样本 {i} 需要站内目标路径")
        for key in ("in_sitemap", "crawl", "jsonld"):
            require(key not in page or type(page[key]) is bool)
        require(not page.get("in_sitemap") or primary(page),
                f"样本 {i} 要求将非索引或非首选 URL 列入 sitemap，请核对预期")
        require(policy != "indexable" or page.get("crawl", True))
        require("links" not in page or (isinstance(page["links"], list)
                and page["links"] and all(map(valid_path, page["links"]))))
        require("status" not in page or (type(page["status"]) is int and 100 <= page["status"] <= 599))
        require(isinstance(page.get("html", ""), str))
        headers = page.get("headers", {})
        require(isinstance(headers, dict))
        for value in headers.values():
            require(isinstance(value, str) or
                    (isinstance(value, list) and value and all(isinstance(v, str) for v in value)))


def primary(page):
    target = page.get("canonical", "self")
    return page["expect"] == "indexable" and (target == "self" or escaped(target) == escaped(page["path"]))


def fetch(port, path):
    """Read one local GET. No proxy, cookies, redirects, or discovered URLs."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    result = {}
    try:
        conn.request("GET", path)
        response = conn.getresponse()
        headers = {}
        for key, value in response.getheaders():
            headers.setdefault(key.lower(), []).append(value)
        result.update(status=response.status, headers=headers)
        if response.status == 200 and response.getheader("Content-Encoding", "identity") == "identity":
            data = response.read(MAX_BODY + 1)
            if len(data) <= MAX_BODY and not response.length:
                result["html"] = data.decode("utf-8-sig")
    except (OSError, http.client.HTTPException, UnicodeError):
        pass  # Preserve partial evidence. Missing observations become NOT_RUN.
    finally:
        conn.close()
    return result


def collect(plan, local):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})", local)
    require(match and int(match[1]) <= 65535, "--local 仅允许 http://127.0.0.1:端口")
    port = int(match[1])
    pages = plan["pages"]
    if any(p["expect"] == "indexable" or "crawl" in p for p in pages):
        plan["robots"] = fetch(port, "/robots.txt").get("html")
    if any("in_sitemap" in p for p in pages):
        plan["sitemap"] = fetch(port, "/sitemap.xml").get("html")
    for page in pages:
        page.update(fetch(port, page["path"]))


def values(page, name):
    for key, value in page.get("headers", {}).items():
        if key.lower() == name:
            yield from ([value] if isinstance(value, str) else value)


def noindex(page, doc, agent):
    if meta_blocks(doc, agent):
        return "meta"
    for value in values(page, "x-robots-tag"):
        scope = "*"
        for rule in value.lower().split(","):
            name, sep, rest = rule.strip().partition(":")
            if (sep and re.fullmatch(r"[a-z][a-z0-9_-]*", name.strip()) and
                    name.strip() not in ("max-snippet", "max-image-preview", "max-video-preview", "unavailable_after")):
                scope, rule = name.strip(), rest
            if scope in ("*", agent) and rule.strip() in ("noindex", "none"):
                return "X-Robots-Tag"
    return None


def canonical_headers(page):
    for raw in values(page, "link"):
        for dest, params in re.findall(r"<([^>]*)>([^<]*)", raw):
            rel = re.search(r';\s*rel\s*=\s*(?:"([^"]*)"|([^;,\s]+))', params, re.I)
            if rel and "canonical" in (rel[1] or rel[2] or "").lower().split():
                yield dest


def valid_ld(blocks):
    try:
        for block in blocks:
            obj = parse_json(block)
            if not isinstance(obj, (dict, list)):
                return False
    except (ValueError, RecursionError):
        return False
    return True


def crawl_allowed(text, path, agent):
    """Conservative subset: exact agent groups and literal path prefixes."""
    if text is None or "%" in path or text.lstrip().startswith("<"):
        return None
    groups = {}
    agents = []
    have_rules = False
    for raw in text.lstrip("\ufeff").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            return None
        if key == "user-agent":
            if not re.fullmatch(r"\*|[a-zA-Z0-9_-]+", value):
                return None
            if have_rules:
                agents = []
                have_rules = False
            agents.append(value.lower())
        elif key in ("allow", "disallow"):
            if not agents:
                return None
            have_rules = True
            for name in agents:
                groups.setdefault(name, []).append((value, key == "allow"))
    matches = []
    for pattern, allow in groups.get(agent, groups.get("*", [])):
        if not pattern:
            continue
        if not re.fullmatch(r"/[!-~]*", pattern) or any(c in pattern for c in "*$%"):
            return None
        if path.startswith(pattern):
            matches.append((len(pattern), allow))
    return max(matches, default=(0, True))[1]


def sitemap_urls(xml):
    if xml is None or re.search(r"<!DOCTYPE|<!ENTITY", xml, re.I):
        return None
    root = ET.fromstring(xml)
    if root.tag not in ("urlset", "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset"):
        return None
    prefix = root.tag[:-len("urlset")]
    urls = set()
    for entry in root.findall(prefix + "url"):
        locations = entry.findall(prefix + "loc")
        if len(locations) != 1 or len(locations[0]):
            raise ValueError("loc")
        raw = (locations[0].text or "").strip()
        loc = normalized(raw) if valid_url_text(raw) else ""
        if not loc:
            raise ValueError("loc")
        urls.add(loc)
    return urls


def page_evidence(page, local, report, headings=False):
    """Keep HTTP-only evidence usable even when we cannot parse the body."""
    media = {v.split(";", 1)[0].strip().lower() for v in values(page, "content-type")}
    needs_html = headings or page["expect"] == "indexable" or not MARKUP_FIELDS.isdisjoint(page)
    # Offline fixtures can provide source HTML without capturing a MIME type.
    # Never sniff markup in a response explicitly served as another type.
    is_html = media == {"text/html"} if media else not local
    if needs_html and (media or (local and page.get("status") == 200)):
        unknown = not media or media == {"application/xhtml+xml"}
        report("content_type", None if unknown else is_html,
               "未确认 HTML 类型或需另验 XHTML" if unknown else "预期 text/html，实际类型不符或冲突")
    html = page.get("html") if is_html else None
    header_only = len(media) == 1 and not is_html and not needs_html and media != {"application/xhtml+xml"}
    complete = (html is not None or header_only) and "headers" in page
    return html, complete


def audit(plan, local=False):
    rows = []
    headings = HeadingChecks(plan) if plan.get("check_headings") else None
    complete_headings = True
    agents = [a.lower() for a in plan.get("agents", ["*"])]
    origin = plan["origin"]
    sample = 0

    def report(check, ok, reason, agent=None):
        status = "NOT_RUN" if ok is None else ("PASS" if ok else "FAIL")
        rows.append(dict(sample=sample, check=check, agent=agent, status=status, detail="" if ok else reason))

    try:
        urls = sitemap_urls(plan.get("sitemap"))
    except (ET.ParseError, ValueError):
        urls = None
        report("sitemap", False, "XML 无法解析，或单个 url 未提供唯一有效的直接子元素 loc")

    for sample, page in enumerate(plan["pages"], 1):
        policy = page["expect"]
        url = normalized(origin + page["path"])
        codes = {302, 303, 307} if policy == "protected" and "location" in page else STATUSES[policy]
        status = page.get("status")
        report("status", None if status is None else status in codes,
               f"预期 {sorted(codes)}，实测 {status if status is not None else '未知'}")
        if "location" in page:
            actual = [resolve(url, v) for v in values(page, "location")]
            report("location", actual == [normalized(origin + page["location"])] if "headers" in page else None,
                   "检查首跳 Location 及响应头是否完整")
        if "in_sitemap" in page or ("sitemap" in plan and not primary(page)):
            found = url in urls if urls is not None else None
            report("sitemap", None if found is None else found == page.get("in_sitemap", False),
                   "缺少可解析的 urlset" if found is None else "样本在 sitemap 中的收录范围与预期不符")
        if policy not in ("indexable", "noindex"):
            continue

        html, complete = page_evidence(page, local, report, headings is not None)
        doc = Document(html or "")

        def markup(check, ok, reason):
            if html is None:
                report(check, None, "没有可解析的 HTML 响应")
            else:
                report(check, ok, reason)

        for agent in agents:
            if policy == "indexable" or "crawl" in page:
                allowed = crawl_allowed(plan.get("robots"), page["path"], agent)
                report("robots", None if allowed is None else allowed == page.get("crawl", True),
                       "robots.txt 缺失或规则超出支持范围" if allowed is None else "抓取规则与预期不符", agent)
            blocked = noindex(page, doc, agent)
            observed = bool(blocked) == (policy == "noindex") if blocked or complete else None
            report("index", observed, "缺可解析的 HTML 或响应头" if observed is None else
                   (f"{blocked} 含 noindex/none" if blocked else "未发现预期的 noindex/none"), agent)
        if headings is not None:
            complete_headings &= html is not None
            headings.inspect(sample, doc, page, markup)
        elif policy == "indexable" or "expected_title" in page:
            title_ok = len(doc.titles) == 1 and bool(doc.titles[0].strip())
            if title_ok and "expected_title" in page:
                title_ok = doc.titles[0].split() == page["expected_title"].split()
            markup("title", title_ok, "核对原始 title 是否唯一、非空且符合预期")
        check_markup(page, doc, url, markup)
        base = resolve(url, doc.base) or url
        if "canonical" in page:
            target = url if page["canonical"] == "self" else normalized(origin + page["canonical"])
            targets = [resolve(base, v) for v in doc.canonicals]
            targets.extend(resolve(url, v) for v in canonical_headers(page))
            ok = bool(targets) and all(v == target for v in targets)
            report("canonical", ok if complete or any(v != target for v in targets) else None,
                   "核对 head 中不带替代属性的 canonical 及 HTTP Link，检查目标、冲突和缺失")
        if doc.ld or "jsonld" in page:
            ok = bool(doc.ld) == page.get("jsonld", True) and valid_ld(doc.ld)
            markup("jsonld", ok, "检查 JSON-LD 是否存在、可解析且为对象或数组")
    if headings is not None:
        for sample, name, ok, why in headings.duplicates(complete_headings):
            report(name, ok, why)
    return rows


def parser():
    result = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    result.add_argument("plan", nargs="?", help="UTF-8 JSON 清单，- 表示标准输入，静态目录可以省略")
    group = result.add_mutually_exclusive_group()
    group.add_argument("--static", type=Path, metavar="DIR", help="只读检查静态构建目录")
    group.add_argument("--local", metavar="http://127.0.0.1:PORT", help="显式读取本地测试服务，默认离线")
    result.add_argument("--baseline", type=Path, metavar="REPORT", help="与同模式同清单的 --json 报告比较")
    result.add_argument("--json", action="store_true", help="输出逐项 JSON")
    return result


def run(args):
    mode = "static" if args.static is not None else "local" if args.local is not None else "offline"
    require(args.plan is not None or mode == "static", "检查样本需指定 JSON 清单")
    plan = {}
    if args.plan is not None:
        text = sys.stdin.read() if args.plan == "-" else Path(args.plan).read_text(encoding="utf-8-sig")
        plan = parse_json(text)
    if mode == "static":
        import static_site
        origin = static_site.validate(plan)
    else:
        validate(plan, mode == "local")
    scope = audit_report.scope_key(mode, plan)
    previous = None
    if args.baseline is not None:
        previous = parse_json(args.baseline.read_text(encoding="utf-8-sig"))
        audit_report.validate_baseline(previous, mode, scope)
    if mode == "static":
        checks, stats = static_site.scan(args.static, plan, origin)
        return audit_report.build(mode, scope, stats["html"], checks, previous, stats)
    if mode == "local":
        collect(plan, args.local)
    checks = audit(plan, local=mode == "local")
    return audit_report.build(mode, scope, len(plan["pages"]), checks, previous)


def main(argv=None, *, command=None, execute=run):
    args = (command or parser()).parse_args(argv)
    try:
        result = execute(args)
    except json.JSONDecodeError as exc:
        print(f"JSON 格式错误，行 {exc.lineno} 列 {exc.colno}", file=sys.stderr)
        return 2
    except (ValueError, OSError, RecursionError, AssertionError, OverflowError) as exc:
        print("输入或解析错误", str(exc) if isinstance(exc, PlanError) else type(exc).__name__, file=sys.stderr)
        return 2
    audit_report.display(result, args.json)
    if not args.json and result["mode"] != "static":
        agents = list(dict.fromkeys(c["agent"] for c in result["checks"] if c["agent"]))
        if agents:
            print("规则组", ",".join(agents))
    return {"PASS": 0, "FAIL": 1, "NOT_RUN": 3}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())

"""Check a small, explicit set of website responses. See references/local-check.md."""
import argparse
import http.client
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urldefrag, urljoin, urlsplit
from xml.etree import ElementTree as ET


STATUSES = {
    "indexable": {200}, "noindex": {200}, "protected": {401, 403},
    "gone": {404, 410}, "redirect": {301, 308},
}
MARKUP_FIELDS = {"expected_title", "contains", "links", "jsonld"}
HTML_FIELDS = MARKUP_FIELDS | {"canonical", "crawl"}
PAGE_FIELDS = {"path", "expect", "location", "in_sitemap"} | HTML_FIELDS
RESPONSE_FIELDS = {"status", "headers", "html"}
MAX_BODY = 4 * 1024 * 1024


class PlanError(ValueError):
    """A validation message that does not include the user's data."""


def require(condition, message="清单字段或类型不符合约定，请对照 local-check.md"):
    if not condition:
        raise PlanError(message)


def unique_keys(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "JSON 存在重复键")
    return result


def invalid_number(_):
    raise PlanError("JSON 数值无效")


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_keys, parse_constant=invalid_number)


def valid_url_text(value):
    return (isinstance(value, str) and value.isprintable()
            and not re.search(r"\s|\\|%(?![0-9a-fA-F]{2})", value))


def valid_path(value):
    return valid_url_text(value) and value.startswith("/") and not value.startswith("//") and "#" not in value


def is_origin(value):
    if not isinstance(value, str) or not re.fullmatch(r"https?://[^/?#@\\\s]+", value):
        return False
    parts = urlsplit(value)
    return bool(parts.hostname) and parts.port != 0 and not value.endswith(":")


def validate(plan, local):
    fields = {"origin", "agents", "pages"} | (set() if local else {"robots", "sitemap"})
    require(isinstance(plan, dict) and plan.keys() <= fields)
    require(is_origin(plan.get("origin")), "origin 应为不含路径与凭据的 HTTP(S) 来源")
    agents = plan.get("agents", ["*"])
    require(isinstance(agents, list) and agents and
            all(isinstance(a, str) and re.fullmatch(r"\*|[a-zA-Z0-9_-]+", a) for a in agents),
            "agents 需提供非空爬虫名称列表")
    require(len({a.lower() for a in agents}) == len(agents), "agents 存在重复名称")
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
        if "expected_title" in page:
            require(isinstance(page["expected_title"], str) and page["expected_title"].strip())
        if "contains" in page:
            fragments = page["contains"]
            require(isinstance(fragments, list) and fragments and
                    all(isinstance(f, str) and f.strip() for f in fragments))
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


class Document(HTMLParser):
    """Extract source markup only. No JS or secondary requests."""
    IGNORED = {"template", "style", "noscript", "svg"}
    HEAD_TAGS = {"html", "head", "title", "base", "meta", "link", "style", "script", "noscript", "template"}
    ALTERNATE_ATTRS = {"hreflang", "lang", "media", "type"}
    BREAKS = set("address article aside blockquote br dd div dl dt fieldset figcaption figure footer "
                 "form h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table td th tr ul".split())

    def __init__(self, html):
        super().__init__()
        self.base = None
        self.titles, self.robots, self.canonicals, self.links, self.ld = [], [], [], [], []
        self.text = []
        self.in_title = self.in_script = self.in_ld = self.body = False
        self.ignored = 0
        self.feed(html.removeprefix("\ufeff"))
        self.close()

    def handle_starttag(self, tag, attrs):
        # In HTML the body may start without an explicit <body> tag.
        if not self.ignored and tag not in self.HEAD_TAGS:
            self.body = True
        if tag in self.IGNORED:
            self.ignored += 1
        if self.ignored:
            return
        if tag in self.BREAKS:
            self.text.append(" ")
        # HTMLParser returns duplicate attributes in order. Browsers keep the first.
        attrs = {k: v or "" for k, v in reversed(attrs)}
        href = attrs.get("href", "").strip()
        if tag == "base" and self.base is None and "href" in attrs:
            self.base = href
        elif tag == "title":
            self.in_title = True
            if not self.body:
                self.titles.append("")
        elif tag == "meta":
            self.robots.append((attrs.get("name", "").lower(), attrs.get("content", "")))
        elif (tag == "link" and not self.body and "canonical" in attrs.get("rel", "").lower().split()
              and self.ALTERNATE_ATTRS.isdisjoint(attrs)):
            self.canonicals.append(href)
        elif tag == "a" and href:
            self.links.append(href)
        elif tag == "script":
            self.in_script = True
            self.in_ld = attrs.get("type", "").split(";")[0].strip().lower() == "application/ld+json"
            if self.in_ld:
                self.ld.append("")

    def handle_endtag(self, tag):
        if tag in self.IGNORED:
            self.ignored = max(0, self.ignored - 1)
        elif self.ignored:
            return
        elif tag in self.BREAKS:
            self.text.append(" ")
        elif tag == "title":
            self.in_title = False
        elif tag == "script":
            self.in_script = self.in_ld = False

    def handle_data(self, data):
        if self.ignored:
            return
        if self.in_title:
            if not self.body:
                self.titles[-1] += data
        elif self.in_ld:
            self.ld[-1] += data
        elif not self.in_script and (self.body or data.strip(" \t\r\n\f")):
            self.body = True
            self.text.append(data)


def values(page, name):
    for key, value in page.get("headers", {}).items():
        if key.lower() == name:
            yield from ([value] if isinstance(value, str) else value)


def noindex(page, doc, agent):
    for name, content in doc.robots:
        # A value like "max-image-preview: none" is not a standalone "none".
        content = re.sub(r":\s*", ":", content.lower())
        if name in ("robots", agent) and {"noindex", "none"} & set(re.split(r"[\s,]+", content)):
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


def escaped(value):
    # Encode literal Unicode once. Never turn %2F, %3F or %26 into separators.
    value = quote(value, safe="/%?:@!$&'()*+,;=")
    return re.sub(r"%[0-9a-fA-F]{2}", lambda m: m[0].upper(), value)


def normalized(url):
    """Comparison key for ordinary HTTP(S) URLs. Never changes what we request."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if not host or parts.scheme not in ("https", "http") or parts.username is not None:
            return ""
        if ":" in host:
            host = f"[{host}]"
        default = 443 if parts.scheme == "https" else 80
        if parts.port is not None and parts.port != default:
            host += f":{parts.port}"
        return parts._replace(netloc=host, path=escaped(parts.path or "/"), query=escaped(parts.query)).geturl()
    except ValueError:
        return ""


def resolve(base, href):
    # A malformed URL must not abort inspection of other pages or links.
    try:
        return normalized(urljoin(base, href)) if href else ""
    except ValueError:
        return ""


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


def page_evidence(page, local, report):
    """Keep HTTP-only evidence usable even when we cannot parse the body."""
    media = {v.split(";", 1)[0].strip().lower() for v in values(page, "content-type")}
    needs_html = page["expect"] == "indexable" or not MARKUP_FIELDS.isdisjoint(page)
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

        html, complete = page_evidence(page, local, report)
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
        if policy == "indexable" or "expected_title" in page:
            title_ok = len(doc.titles) == 1 and bool(doc.titles[0].strip())
            if title_ok and "expected_title" in page:
                title_ok = doc.titles[0].split() == page["expected_title"].split()
            markup("title", title_ok, "核对原始 title 是否唯一、非空且符合预期")
        if "contains" in page:
            text = " ".join("".join(doc.text).split())
            missing = [i for i, s in enumerate(page["contains"], 1) if " ".join(s.split()) not in text]
            markup("text", not missing, f"原始 HTML 缺少预期文字，序号 {missing}")
        base = resolve(url, doc.base) or url
        if "canonical" in page:
            target = url if page["canonical"] == "self" else normalized(origin + page["canonical"])
            targets = [resolve(base, v) for v in doc.canonicals]
            targets.extend(resolve(url, v) for v in canonical_headers(page))
            ok = bool(targets) and all(v == target for v in targets)
            report("canonical", ok if complete or any(v != target for v in targets) else None,
                   "核对 head 中不带替代属性的 canonical 及 HTTP Link，检查目标、冲突和缺失")
        if "links" in page:
            links = {urldefrag(resolve(base, v)).url for v in doc.links if not v.startswith("#")}
            missing = [i for i, path in enumerate(page["links"], 1) if normalized(origin + path) not in links]
            markup("links", not missing, f"缺少预期链接，序号 {missing}")
        if doc.ld or "jsonld" in page:
            ok = bool(doc.ld) == page.get("jsonld", True) and valid_ld(doc.ld)
            markup("jsonld", ok, "检查 JSON-LD 是否存在、可解析且为对象或数组")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", help="UTF-8 JSON 清单，- 表示标准输入")
    parser.add_argument("--local", metavar="http://127.0.0.1:PORT", help="显式读取本地测试服务，默认离线")
    parser.add_argument("--json", action="store_true", help="输出逐项 JSON")
    args = parser.parse_args(argv)
    try:
        text = sys.stdin.read() if args.plan == "-" else Path(args.plan).read_text(encoding="utf-8-sig")
        plan = parse_json(text)
        validate(plan, args.local is not None)
        if args.local is not None:
            collect(plan, args.local)
        checks = audit(plan, local=args.local is not None)
    except json.JSONDecodeError as exc:
        print(f"JSON 格式错误，行 {exc.lineno} 列 {exc.colno}", file=sys.stderr)
        return 2
    except (ValueError, OSError, RecursionError, AssertionError) as exc:
        print("输入或解析错误：", str(exc) if isinstance(exc, PlanError) else type(exc).__name__, file=sys.stderr)
        return 2
    counts = {s: sum(c["status"] == s for c in checks) for s in ("PASS", "FAIL", "NOT_RUN")}
    if args.json:
        print(json.dumps({"summary": counts, "checks": checks}, ensure_ascii=False))
    else:
        for row in checks:
            if row["status"] != "PASS":
                print("#{sample} {check} {status} {detail}".format(**row), row["agent"] or "")
        print("样本信号", " ".join(f"{s}={n}" for s, n in counts.items()),
              "规则组", ",".join(plan.get("agents", ["*"])))
    return 1 if counts["FAIL"] else (3 if counts["NOT_RUN"] else 0)


if __name__ == "__main__":
    sys.exit(main())

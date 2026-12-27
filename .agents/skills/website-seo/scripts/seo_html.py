"""Shared source HTML and HTTP(S) URL checks. No network or DOM execution."""
import re
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import quote, urldefrag, urljoin, urlsplit


class PlanError(ValueError):
    """A validation message that does not include the user's data."""


def require(condition, message="清单字段或类型不符合约定，请对照 local-check.md"):
    if not condition:
        raise PlanError(message)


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
        return parts._replace(netloc=host, path=escaped(parts.path or "/"),
                              query=escaped(parts.query), fragment=escaped(parts.fragment)).geturl()
    except ValueError:
        return ""


def resolve(base, href):
    # A malformed URL must not abort inspection of other pages or links.
    try:
        return normalized(urljoin(base, href)) if href else ""
    except ValueError:
        return ""


def spaces(text):
    return " ".join(text.split())


class HeadingChecks:
    """Keep just the text and source identifiers for cross-page checks."""

    def __init__(self, plan):
        names = ("title",) if plan.get("allow_shared_h1") else ("title", "h1")
        self.groups = {name: defaultdict(list) for name in names}

    def inspect(self, source, doc, spec, report):
        for name, values in (("title", doc.titles), ("h1", doc.headings)):
            ok = len(values) == 1 and bool(spaces(values[0]))
            if ok:
                value = spaces(values[0])
                if name in self.groups:
                    self.groups[name][value].append(source)
                if name == "title" and "expected_title" in spec:
                    ok = value == spaces(spec["expected_title"])
            report(name, ok, f"核对 {name} 是否唯一、非空且符合预期")

    def duplicates(self, complete):
        for name, values in self.groups.items():
            for group in values.values():
                for source in group:
                    if len(group) == 1:
                        yield source, "duplicate_" + name, True if complete else None, "部分页面未能读取"
                    else:
                        other = group[-1] if source == group[0] else group[0]
                        yield source, "duplicate_" + name, False, f"与 {other} 重复，共 {len(group)} 页"


def validate_markup(page):
    if "expected_title" in page:
        require(isinstance(page["expected_title"], str) and page["expected_title"].strip())
    if "contains" in page:
        fragments = page["contains"]
        require(isinstance(fragments, list) and fragments and
                all(isinstance(f, str) and f.strip() for f in fragments))
    if "links" in page:
        require(isinstance(page["links"], list) and page["links"] and all(map(valid_path, page["links"])))
    if "link_targets" in page:
        pairs = page["link_targets"]
        require(isinstance(pairs, dict) and pairs, "link_targets 需要非空的链接文字与目标对照表")
        labels = set()
        for label, dest in pairs.items():
            key = spaces(label)
            require(key and key not in labels, "链接文字为空或合并空白后重复")
            labels.add(key)
            require(valid_url_text(dest) and (valid_path(dest.partition("#")[0]) or
                    (dest.startswith(("https://", "http://")) and normalized(dest))),
                    "目标应为站内绝对路径或无凭据的 HTTP(S) 网址")


def check_markup(page, doc, url, report):
    if "contains" in page:
        text = spaces("".join(doc.text))
        missing = [i for i, s in enumerate(page["contains"], 1) if spaces(s) not in text]
        report("text", not missing, f"原始 HTML 缺少预期文字，序号 {missing}")
    base = resolve(url, doc.base) if doc.base else url
    if "links" in page:
        links = {urldefrag(resolve(base, v)).url for v in doc.links if not v.startswith("#")}
        missing = [i for i, path in enumerate(page["links"], 1) if resolve(url, path) not in links]
        report("links", not missing, f"缺少预期链接，序号 {missing}")
    for i, (label, dest) in enumerate(page.get("link_targets", {}).items(), 1):
        # A correct menu link must not mask a wrong button with the same text.
        key = spaces(label)
        expected = resolve(url, dest)
        actual = [resolve(base, href) for text, href in doc.anchors if text == key]
        ok = bool(expected) and set(actual) == {expected}
        report(f"link_target[{i}]", ok, "同名链接指向错误地址" if actual else "缺少指定文字的链接")


class Document(HTMLParser):
    """Extract source markup only. No JS or secondary requests."""
    IGNORED = {"template", "style", "noscript", "svg"}
    HEAD_TAGS = {"html", "head", "title", "base", "meta", "link", "style", "script", "noscript", "template"}
    ALTERNATE_ATTRS = {"hreflang", "lang", "media", "type"}
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())
    BREAKS = set("address article aside blockquote br dd div dl dt fieldset figcaption figure footer "
                 "form h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table td th tr ul".split())

    def __init__(self, html):
        super().__init__()
        self.base = None
        self.titles, self.robots, self.canonicals, self.links, self.ld = [], [], [], [], []
        self.headings, self.anchors, self.ids = [], [], set()
        self.link_positions = []
        self.heading = self.anchor = None
        self.hidden = []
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
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("name"):
            self.ids.add(attrs["name"])
        if tag not in self.VOID and (self.hidden or "hidden" in attrs or attrs.get("aria-hidden", "").lower() == "true"):
            self.hidden.append(tag)
        if tag == "h1":
            self.heading = []
            self.headings.append(self.heading)
        if tag == "a":
            self.finish_anchor()
            if "href" in attrs:
                self.anchor = (href, [])
        if tag == "br":
            self.capture(" ")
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
            line, column = self.getpos()
            self.link_positions.append((line, column + 1))
        elif tag == "script":
            self.in_script = True
            self.in_ld = attrs.get("type", "").split(";")[0].strip().lower() == "application/ld+json"
            if self.in_ld:
                self.ld.append("")

    def handle_endtag(self, tag):
        if tag in self.IGNORED:
            self.ignored = max(0, self.ignored - 1)
            return
        if self.ignored:
            return
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        if tag == "h1":
            self.heading = None
        if tag == "a":
            self.finish_anchor()
        if tag in self.BREAKS:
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
            self.capture(data)

    def capture(self, data):
        if not self.hidden:
            if self.anchor is not None:
                self.anchor[1].append(data)
            if self.heading is not None:
                self.heading.append(data)

    def finish_anchor(self):
        if self.anchor is not None:
            href, chunks = self.anchor
            self.anchors.append((spaces("".join(chunks)), href))
            self.anchor = None

    def close(self):
        super().close()
        self.finish_anchor()
        self.headings = [spaces("".join(chunks)) for chunks in self.headings]


def validate_options(plan):
    require(type(plan.get("allow_shared_h1", False)) is bool)
    agents = plan.get("agents", ["*"])
    require(isinstance(agents, list) and agents and
            all(isinstance(a, str) and re.fullmatch(r"\*|[a-zA-Z0-9_-]+", a) for a in agents),
            "agents 需提供非空爬虫名称列表")
    require(len({a.lower() for a in agents}) == len(agents), "agents 存在重复名称")


def meta_blocks(doc, agent):
    for name, content in doc.robots:
        # A value like "max-image-preview: none" is not a standalone "none".
        content = re.sub(r":\s*", ":", content.lower())
        if name in ("robots", agent) and {"noindex", "none"} & set(re.split(r"[\s,]+", content)):
            return True
    return False

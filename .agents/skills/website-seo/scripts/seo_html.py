"""Shared source HTML and HTTP(S) URL checks. No network or DOM execution."""
import json
import re
from collections import defaultdict
from html import unescape
from html.parser import HTMLParser
from seo_urls import PlanError, canonical_headers, require, resolve, valid_path, valid_url_text, normalized


def unique_keys(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "JSON 存在重复键")
    return result


def invalid_number(_):
    raise PlanError("JSON 数值无效")


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_keys, parse_constant=invalid_number)


def valid_ld(blocks):
    try:
        return all(isinstance(parse_json(block), (dict, list)) for block in blocks)
    except (ValueError, RecursionError):
        return False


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
    if "canonical" in page:
        require(page["canonical"] == "self" or valid_path(page["canonical"]),
                "canonical 需为 self 或站内绝对路径")
    if "jsonld" in page:
        require(type(page["jsonld"]) is bool)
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


def check_canonical(page, doc, url, report, *, headers=(), complete=True):
    targets, parsed = canonical_headers(url, headers)
    base = resolve(url, doc.base) if doc.base else url
    targets.extend(resolve(base, value) for value in doc.canonicals)
    if "canonical" in page or targets or not parsed:
        wanted = page.get("canonical")
        target = (url if wanted == "self" else resolve(url, wanted)) if wanted else None
        bad = any(not value or "#" in value or (target and value != target) for value in targets)
        if bad or len(set(targets)) > 1:
            ok = False
        elif not parsed or not complete:
            ok = None
        else:
            ok = bool(targets)
        report("canonical", ok, "声明或响应头未能读全" if ok is None else
               "首选地址缺失、冲突、无法解析或与预期不符")
    return targets


def check_source_size(size, agents, report):
    if "googlebot" in agents and size >= 2_000_000:
        report("googlebot_size", None, "源文达到 2 MB，请核对 Googlebot 截止位置和响应头", "googlebot")


def check_markup(page, doc, url, report):
    if doc.ld or "jsonld" in page:
        ok = bool(doc.ld) == page.get("jsonld", True) and valid_ld(doc.ld)
        report("jsonld", ok, "检查 JSON-LD 是否存在、可解析且为对象或数组")
    if "contains" in page:
        text = spaces("".join(doc.text))
        missing = [i for i, s in enumerate(page["contains"], 1) if spaces(s) not in text]
        report("text", not missing, f"原始 HTML 缺少预期文字，序号 {missing}")
    base = resolve(url, doc.base) if doc.base else url
    if "links" in page:
        links = {resolve(base, v).partition("#")[0] for v in doc.links if not v.startswith("#")}
        missing = [i for i, path in enumerate(page["links"], 1) if resolve(url, path) not in links]
        report("links", not missing, f"缺少预期链接，序号 {missing}")
    if not page.get("link_targets"):
        return
    by_label = defaultdict(set)
    for label, href in doc.anchors:
        by_label[label].add(href)
    for i, (label, dest) in enumerate(page["link_targets"].items(), 1):
        # A correct menu link must not mask a wrong button with the same text.
        key = spaces(label)
        expected = resolve(url, dest)
        actual = [resolve(base, href) for href in by_label[key]]
        ok = bool(expected) and set(actual) == {expected}
        report(f"link_target[{i}]", ok, "同名链接指向错误地址" if actual else "缺少指定文字的链接")


class Document(HTMLParser):
    """Extract source markup only. No JS or secondary requests."""
    # Older Python versions only recognize script/style. Tokenize these elements
    # consistently as text, decoding character references in the title ourselves.
    CDATA_CONTENT_ELEMENTS = ("script", "style", "xmp", "iframe", "noembed", "noframes",
                              "noscript", "title", "textarea")
    IGNORED = {"template", "style", "noscript", "svg", "iframe", "textarea", "noembed", "noframes"}
    HEAD_TAGS = {"html", "head", "title", "base", "meta", "link", "style", "script", "noscript", "template"}
    ALTERNATE_ATTRS = {"hreflang", "lang", "media", "type"}
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())
    BREAKS = set("address article aside blockquote br dd div dl dt fieldset figcaption figure footer "
                 "form h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table td th tr ul".split())
    CLOSE_P = BREAKS - {"br", "td", "th", "tr"} | {"details", "hgroup", "menu", "search"}
    # New sibling -> optional end tags to infer, then boundaries of the enclosing group.
    SIBLINGS = {
        "li": (("li",), ("ul", "ol", "menu")),
        "option": (("option",), ("select", "datalist")),
        "optgroup": (("optgroup",), ("select",)),
        "tr": (("tr",), ("table",)),
        **dict.fromkeys(("dt", "dd"), (("dt", "dd"), ("dl",))),
        **dict.fromkeys(("td", "th"), (("td", "th"), ("tr", "table"))),
        **dict.fromkeys(("thead", "tbody", "tfoot"), (("thead", "tbody", "tfoot"), ("table",))),
    }

    def __init__(self, html):
        super().__init__()
        self.base = None
        self.titles, self.robots, self.canonicals, self.links, self.ld = [], [], [], [], []
        self.headings, self.anchors, self.ids = [], [], set()
        self.link_positions, self.downloads = [], set()
        self.heading = self.anchor = None
        self.stack = [("", False, 0)]  # tag, hidden by HTML, aria-hidden nesting depth
        self.opened = defaultdict(list)
        self.text = []
        self.in_title = self.in_script = self.in_ld = self.body = False
        self.ignored = []
        self.feed(html.removeprefix("\ufeff"))
        self.close()

    def handle_startendtag(self, tag, attrs):
        # HTML ignores the slash on non-void elements. HTMLParser also skips its
        # normal raw-text setup here, so <script/> would expose fake markup.
        foreign = tag == "svg" or (bool(self.ignored) and self.ignored[-1] == "svg")
        self.handle_starttag(tag, attrs)
        if foreign:
            self.handle_endtag(tag)
        elif tag in self.CDATA_CONTENT_ELEMENTS:
            self.set_cdata_mode(tag)

    def close_open(self, names, boundaries=()):
        # Unwind omitted end tags without letting nested lists/tables end an
        # outer hidden container. Open positions avoid scanning the full stack.
        depth = max((self.opened[n][-1] for n in names if self.opened.get(n)), default=0)
        if not depth or any(self.opened.get(n) and self.opened[n][-1] > depth for n in boundaries):
            return
        while len(self.stack) > depth:
            name, _, _ = self.stack.pop()
            self.opened[name].pop()
            if name == "h1":
                self.heading = None
            elif name == "a":
                self.finish_anchor()

    def handle_starttag(self, tag, attrs):
        if self.ignored:
            if tag in self.IGNORED:
                self.ignored.append(tag)
            return
        # In HTML the body may start without an explicit <body> tag.
        if tag not in self.HEAD_TAGS:
            self.body = True
        # HTMLParser returns duplicate attributes in order. Browsers keep the first.
        attrs = {k: v or "" for k, v in reversed(attrs)}
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag in self.IGNORED:
            self.ignored.append(tag)
            return
        if tag in self.BREAKS:
            self.text.append(" ")
        if tag in self.CLOSE_P:
            self.close_open(("p",), ("button", "table", "td", "th"))
        if tag == "optgroup":
            self.close_open(*self.SIBLINGS["option"])
        if tag in self.SIBLINGS:
            self.close_open(*self.SIBLINGS[tag])
        if tag == "a":
            self.close_open(("a",))
        href = attrs.get("href", "").strip(" \t\r\n\f")
        if tag == "a" and attrs.get("name"):
            self.ids.add(attrs["name"])
        _, hidden, aria = self.stack[-1]
        hidden = hidden or "hidden" in attrs
        aria += attrs.get("aria-hidden", "").lower() == "true"
        if tag not in self.VOID:
            self.opened[tag].append(len(self.stack))
            self.stack.append((tag, hidden, aria))
        if tag == "h1":
            self.heading = []
            self.headings.append(self.heading)
        if tag == "a" and not hidden:
            self.anchor = (href, aria, [], [])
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
        elif tag == "a" and href and not hidden:
            self.links.append(href)
            if "download" in attrs:
                self.downloads.add(href)
            line, column = self.getpos()
            self.link_positions.append((line, column + 1))
        elif tag == "script":
            self.in_script = True
            self.in_ld = attrs.get("type", "").split(";")[0].strip().lower() == "application/ld+json"
            if self.in_ld:
                self.ld.append("")

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return
        self.close_open((tag,))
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
                self.titles[-1] += unescape(data)
        elif self.in_ld:
            self.ld[-1] += data
        elif not self.in_script and (self.body or data.strip(" \t\r\n\f")):
            self.body = True
            _, hidden, aria = self.stack[-1]
            if not hidden and not aria:
                self.text.append(data)
            self.capture(data)

    def capture(self, data):
        _, hidden, aria = self.stack[-1]
        if hidden:
            return
        if self.anchor is not None:
            # aria-hidden does not disable navigation. Ignore decorative child
            # text unless it is the only source label for this clickable link.
            _, level, chunks, fallback = self.anchor
            if aria == level:
                chunks.append(data)
            fallback.append(data)
        if self.heading is not None and not aria:
            self.heading.append(data)

    def finish_anchor(self):
        if self.anchor is not None:
            href, _, chunks, fallback = self.anchor
            self.anchors.append((spaces("".join(chunks)) or spaces("".join(fallback)), href))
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

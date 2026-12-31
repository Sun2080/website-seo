"""Common offline robots prefix and sitemap membership checks. No file or HTTP access."""
import re
from xml.etree import ElementTree as ET

from seo_urls import normalized, request_target, valid_url_text

GOOGLE_ROBOTS_BYTES = 500 * 1024
SITEMAP_URLS = 50_000
SITEMAP_BYTES = 50 * 1024 * 1024


def robot_path(path):
    # RFC 9309 §2.2.2. Compare UTF-8 octets and decode only ASCII unreserved bytes.
    def unreserved(match):
        c = chr(int(match[0][1:], 16))
        return c if c.isascii() and (c.isalnum() or c in "-._~") else match[0]
    return re.sub("%[0-9A-F]{2}", unreserved, request_target(path))


def robots_groups(text):
    """Share the normal rules. Only Googlebot has this specific byte limit."""
    rules = parse_groups(text)
    raw = text.encode("utf-8") if text else b""
    if len(raw) <= GOOGLE_ROBOTS_BYTES:
        return rules, rules
    prefix = raw[:GOOGLE_ROBOTS_BYTES]
    tail = prefix.replace(b"\r", b"\n").rsplit(b"\n", 1)[-1]
    # A truncated directive could change its meaning. A split comment is harmless.
    if tail.strip() and not tail.lstrip().startswith(b"#") and raw[len(prefix)] not in b"\r\n":
        return rules, None
    return rules, parse_groups(prefix.decode("utf-8", errors="ignore"))


def parse_groups(text):
    if text is None or text.lstrip("\ufeff \t\r\n").startswith("<"):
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
            simple = not value or (valid_url_text(value) and value.startswith("/") and not set("*$") & set(value))
            pattern = robot_path(value) if simple else None
            for name in agents:
                groups.setdefault(name, []).append((pattern, key == "allow"))
    return groups


def crawl_allowed(groups, path, agent):
    if groups is not None:
        groups = groups[1 if agent == "googlebot" else 0]
    if groups is None:
        return None
    path = robot_path(path)
    matches = []
    for pattern, allow in groups.get(agent, groups.get("*", [])):
        if pattern is None:
            return None
        if not pattern:
            continue
        if path.startswith(pattern):
            matches.append((len(pattern), allow))
    return max(matches, default=(0, True))[1]


def sitemap_urls(xml):
    if xml is None or re.search(r"<!DOCTYPE|<!ENTITY", xml, re.I):
        return None
    if len(xml.encode("utf-8")) > SITEMAP_BYTES:
        raise OverflowError
    root = ET.fromstring(xml)
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    if root.tag in ("sitemapindex", ns + "sitemapindex"):
        return None
    if root.tag not in ("urlset", ns + "urlset") or not len(root) or (root.text or "").strip():
        raise ValueError("urlset")
    if len(root) > SITEMAP_URLS:
        raise OverflowError
    prefix = root.tag[:-len("urlset")]
    urls = []
    fields = {prefix + name for name in ("loc", "lastmod", "changefreq", "priority")}
    for entry in root:
        if entry.tag != prefix + "url" or (entry.tail or "").strip() or (entry.text or "").strip():
            raise ValueError("url")
        for field in entry:
            extension = field.tag.startswith("{") and not field.tag.startswith(ns)
            if (field.tail or "").strip() or (not extension and (field.tag not in fields or len(field))):
                raise ValueError("url field")
        locations = entry.findall(prefix + "loc")
        if len(locations) != 1 or len(locations[0]):
            raise ValueError("loc")
        raw = (locations[0].text or "").strip()
        loc = normalized(raw) if valid_url_text(raw) else ""
        if not loc or "#" in raw:
            raise ValueError("loc")
        urls.append(loc)
    return urls


def inspect_sitemap(xml, origin, report):
    try:
        urls = sitemap_urls(xml)
    except OverflowError:
        report("sitemap", False, "单份 urlset 超过 50,000 个条目或未压缩 50 MiB，请拆分")
        return None
    except (ET.ParseError, ValueError):
        report("sitemap", False, "核对 XML、urlset 层级、命名空间与每条 url 的唯一有效 loc")
        return None
    if urls is None:
        report("sitemap", None, "未取得可检查的单份 urlset")
        return None
    unique = set(urls)
    report("sitemap_unique", len(unique) == len(urls), "当前清单重复列出相同网址，请去重")
    prefix = normalized(origin)
    local = {url for url in unique if url.startswith(prefix)}
    report("sitemap", True if local == unique else None, "含其他来源的网址，跨站或跨协议地图需另验")
    # Preserve contradictions in a mixed file but never let an unrelated file prove exclusion.
    return local or None


def check_membership(url, urls, page, excluded, report):
    if urls is None:
        report("sitemap", None, "缺少可解析的 urlset")
        return
    found = url in urls
    expected = page.get("in_sitemap")
    ok = (expected is None or expected == found) and not (excluded and found)
    report("sitemap", ok, "页面列入范围与预期、实际索引限制或首选地址不一致")

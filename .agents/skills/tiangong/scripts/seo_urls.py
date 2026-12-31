"""HTTP(S) comparison keys. No URL here authorizes a network request."""
import re
from ipaddress import IPv4Address, IPv6Address
from urllib.parse import quote, urlsplit


class PlanError(ValueError):
    """A validation message that does not include the user's data."""


def require(condition, message="清单字段或类型不符合约定，请对照检查手册"):
    if not condition:
        raise PlanError(message)


def valid_url_text(value):
    return (isinstance(value, str) and value.isprintable()
            and not re.search(r"\s|\\|%(?![0-9a-fA-F]{2})", value))


def valid_path(value):
    if not valid_url_text(value) or not value.startswith("/") or value.startswith("//") or "#" in value:
        return False
    # A request must already use its intended path. Never silently redirect a local GET.
    return not any(dot_segment(s) for s in value.partition("?")[0].split("/"))


def is_origin(value):
    return (isinstance(value, str) and bool(re.fullmatch(r"https?://[^/?#@\\\s]+", value))
            and not value.endswith(":") and bool(normalized(value)))


# Extra safe characters per component for ordinary WHATWG special URLs.
EXTRA = {"path": "'", "query": "^{}`", "fragment": "'^{}#"}


def escaped(value, component="path"):
    # Encode literal Unicode once. Never turn %2F, %3F or %26 into separators.
    value = quote(value, safe="/%?:@!$&()*+,;=[]|" + EXTRA[component])
    return re.sub(r"%[0-9a-fA-F]{2}", lambda m: m[0].upper(), value)


def request_target(value):
    """Serialize the path and query with the same component rules as normalized()."""
    path, sep, query = value.partition("?")
    return escaped(path) + sep + escaped(query, "query")


def dot_segment(segment):
    raw = re.sub("%2e", ".", segment, flags=re.I)
    return raw if raw in (".", "..") else None


def clean_path(path):
    # Browser paths retain interior empty segments. urljoin drops some of them.
    output = []
    dot = None
    for part in path.split("/")[1:]:
        dot = dot_segment(part)
        if not dot:
            output.append(part)
        elif dot == ".." and output:
            output.pop()
    if dot:
        output.append("")
    return "/" + "/".join(output)


def normalized(url):
    """Absolute URL for comparison, preserving even an explicitly empty query."""
    try:
        if not url or re.search(r"[\x00-\x1f\x7f\\]", url):
            return ""
        parts = urlsplit(url)
        host = parts.hostname
        if (not host or parts.scheme not in ("https", "http") or parts.username is not None
                or re.search(r"[\s%<>^|]", host) or parts.port == 0):
            return ""
        if ":" in host:
            if not re.fullmatch(r"\[[^]]+\](?::\d*)?", parts.netloc):
                return ""
            host = f"[{IPv6Address(host).compressed}]"
        elif not host.isascii():
            # Reject lossy IDNA mappings rather than silently comparing different hosts.
            ascii_host = host.encode("idna")
            if ascii_host.decode("idna") != host:
                return ""
            host = ascii_host.decode("ascii")
        # Ambiguous short, hexadecimal and octal IPv4 forms are outside this tool.
        if ":" not in host and re.fullmatch(r"\d+|0x[0-9a-f]*", host.rstrip(".").split(".")[-1]):
            host = str(IPv4Address(host))
        default = 443 if parts.scheme == "https" else 80
        if parts.port is not None and parts.port != default:
            host += f":{parts.port}"
        path = escaped(clean_path(parts.path or "/"))
        query = "?" + escaped(parts.query, "query") if "?" in url.partition("#")[0] else ""
        fragment = "#" + escaped(parts.fragment, "fragment") if "#" in url else ""
        return f"{parts.scheme}://{host}{path}{query}{fragment}"
    except ValueError:
        return ""


def resolve(base, href):
    """Ordinary web links only. Reject unsupported forms instead of guessing."""
    if not href or not href.strip(" \t\n\r\f"):
        return ""
    value = href.strip(" \t\n\r\f")
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", value):
        return normalized(value)
    if not base:
        return ""
    try:
        parts = urlsplit(base)
        if value.startswith("//"):
            return normalized(parts.scheme + "://" + value.lstrip("/"))
        if value.startswith("#"):
            return normalized(base.partition("#")[0] + value)
        if value.startswith("?"):
            return normalized(base.partition("#")[0].partition("?")[0] + value)
        folder = "" if value.startswith("/") else parts.path.rpartition("/")[0] + "/"
        return normalized(f"{parts.scheme}://{parts.netloc}{folder}{value}")
    except ValueError:
        return ""


# RFC 8288. Parse delimiters only outside quoted parameter values and URI references.
LINK = re.compile(r"\s*<([^<>]*)>\s*")
PARAM = re.compile(r';\s*([^\s,;=]+)\s*(?:=\s*(?:"((?:[^"\\]|\\.)*)"|([^\s,;"]+)))?\s*')


def canonical_headers(url, headers):
    targets = []
    for line in headers:
        pos = 0
        while pos < len(line):
            link = LINK.match(line, pos)
            if not link:
                return targets, False
            params = {}
            pos = link.end()
            while pos < len(line) and line[pos] == ";":
                match = PARAM.match(line, pos)
                if not match:
                    return targets, False
                name, quoted, bare = match.groups()
                value = re.sub(r"\\(.)", r"\1", quoted) if quoted is not None else bare
                params.setdefault(name.lower(), value)
                pos = match.end()
            if "canonical" in (params.get("rel") or "").lower().split():
                # RFC 3986 §5.4.1: an empty URI reference inherits path and query.
                anchor = params.get("anchor", "")
                context = url if anchor == "" else resolve(url, anchor)
                if not context:
                    return targets, False
                if context == url:
                    targets.append(resolve(url, link[1]))
            if pos == len(line):
                break
            if line[pos] != "," or pos + 1 == len(line):
                return targets, False
            pos += 1
    return targets, True

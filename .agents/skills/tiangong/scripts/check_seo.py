"""检查静态目录、离线响应或本机样本，说明见 references/local-check.md。"""
import argparse
import http.client
import json
import re
import sys
from pathlib import Path


if __name__ == "__main__":
    # Keep a copied Skill read-only and runnable with python -I.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import audit_report
from seo_crawl import check_membership, crawl_allowed, inspect_sitemap, robots_groups
from seo_html import (Document, HeadingChecks, check_canonical, check_markup, check_source_size,
                      meta_blocks, parse_json,
                      validate_markup, validate_options)
from seo_urls import PlanError, is_origin, normalized, request_target, require, resolve, valid_path


STATUSES = {
    "indexable": {200}, "noindex": {200}, "protected": {401, 403},
    "gone": {404, 410}, "redirect": {301, 308},
}
MARKUP_FIELDS = {"expected_title", "contains", "links", "link_targets", "jsonld"}
HTML_FIELDS = MARKUP_FIELDS | {"canonical", "crawl"}
PAGE_FIELDS = {"path", "expect", "location", "in_sitemap", "forbidden"} | HTML_FIELDS
RESPONSE_FIELDS = {"status", "headers", "html"}
MAX_BODY = 4 * 1024 * 1024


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
        key = normalized(plan["origin"] + path) if valid_path(path) and path.isascii() else None
        require(key and key not in seen, f"样本 {i} 请求路径无效或重复，中文请使用 URL 编码")
        if local:
            # Never silently issue a different GET from the one approved by the caller.
            quoted = re.sub("%[0-9a-fA-F]{2}", lambda m: m[0].upper(), path)
            require(quoted == request_target(path), f"样本 {i} 请求路径或查询需先按浏览器规则编码")
        seen.add(key)
        require(isinstance(policy, str) and policy in STATUSES)
        html_page = policy in ("indexable", "noindex")
        require(html_page or not page.keys() & HTML_FIELDS)
        validate_markup(page)
        if "forbidden" in page:
            markers = page["forbidden"]
            require(isinstance(markers, list) and markers
                    and all(isinstance(m, str) and m.strip() for m in markers),
                    "forbidden 仅用非空合成标记列表")
        require(policy != "redirect" or "location" in page, "迁移样本需给出 location")
        require("location" not in page or policy in ("redirect", "protected"))
        if "location" in page:
            require(valid_path(page["location"]), f"样本 {i} 需要站内目标路径")
        for key in ("in_sitemap", "crawl"):
            require(key not in page or type(page[key]) is bool)
        require(not page.get("in_sitemap") or primary(page, plan["origin"]),
                f"样本 {i} 要求将非索引或非首选 URL 列入 sitemap，请核对预期")
        require(policy != "indexable" or page.get("crawl", True))
        require("status" not in page or (type(page["status"]) is int and 100 <= page["status"] <= 599))
        require(isinstance(page.get("html", ""), str))
        headers = page.get("headers", {})
        require(isinstance(headers, dict))
        for value in headers.values():
            require(isinstance(value, str) or
                    (isinstance(value, list) and value and all(isinstance(v, str) for v in value)))


def primary(page, origin):
    target = page.get("canonical", "self")
    return (page["expect"] == "indexable" and
            (target == "self" or normalized(origin + target) == normalized(origin + page["path"])))


def fetch(port, path, *, include_body=False):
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
        charset = response.headers.get_content_charset()
        encoding = response.getheader("Content-Encoding", "identity").strip().lower()
        if (response.status == 200 or include_body) and encoding == "identity" and charset in (None, "utf-8", "utf8"):
            data = response.read(MAX_BODY + 1)
            if len(data) <= MAX_BODY and not response.length:
                result["html"] = data.decode("utf-8")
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
        page.update(fetch(port, page["path"], include_body="forbidden" in page))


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


def redirect_results(redirects, samples):
    """Only classify a chain whose terminal response or cycle is actually known."""
    verdicts = {}
    for start in redirects:
        path = set()
        node = start
        while node in redirects and node not in verdicts and node not in path:
            path.add(node)
            node = redirects[node]
        code = samples.get(node, {}).get("status")
        if node in path:
            ok = False
        elif node in verdicts:
            ok = verdicts[node]
        elif code is None or 300 <= code < 400:
            ok = None
        else:
            ok = code == 200
        verdicts.update(dict.fromkeys(path, ok))
    return verdicts


def audit(plan, local=False):
    rows = []
    headings = HeadingChecks(plan) if plan.get("check_headings") else None
    complete_headings = True
    agents = [a.lower() for a in plan.get("agents", ["*"])]
    origin = plan["origin"]
    samples = {normalized(origin + p["path"]): p for p in plan["pages"]}
    redirects = {}
    canonicals = {}
    blocked_urls, non_primary = set(), set()
    groups = robots_groups(plan.get("robots"))
    sample = 0

    def report(check, ok, reason, agent=None):
        status = "NOT_RUN" if ok is None else ("PASS" if ok else "FAIL")
        rows.append(dict(sample=sample, check=check, agent=agent, status=status, detail="" if ok else reason))

    urls = inspect_sitemap(plan["sitemap"], origin, report) if "sitemap" in plan else None

    for sample, page in enumerate(plan["pages"], 1):
        policy = page["expect"]
        url = normalized(origin + page["path"])
        codes = {302, 303, 307} if policy == "protected" and "location" in page else STATUSES[policy]
        status = page.get("status")
        report("status", None if status is None else status in codes,
               f"预期 {sorted(codes)}，实测 {status if status is not None else '未知'}")
        if "forbidden" in page:
            body = page.get("html")
            report("forbidden", None if body is None else all(m not in body for m in page["forbidden"]),
                   "缺少完整 UTF-8 响应体" if body is None else "响应源文中出现禁止返回的合成标记")
        if "location" in page:
            actual = [resolve(url, v) for v in values(page, "location")]
            report("location", actual == [normalized(origin + page["location"])] if "headers" in page else None,
                   "检查首跳 Location 及响应头是否完整")
            if len(actual) == 1 and actual[0] and status in (301, 302, 303, 307, 308):
                redirects[url] = actual[0].partition("#")[0]

        if policy not in ("indexable", "noindex"):
            if "sitemap" in plan or "in_sitemap" in page:
                check_membership(url, urls, page, True, report)
            continue

        html, complete = page_evidence(page, local, report, headings is not None)
        doc = Document(html or "")
        if html is not None and policy == "indexable" and "contains" not in page:
            report("body_text", True if "".join(doc.text).strip() else None,
                   "没有可确认的正文文字，核对空壳、媒体内容及浏览器渲染")
        if html is not None and "googlebot" in agents:
            check_source_size(len(html.encode("utf-8")), agents, report)

        def markup(check, ok, reason):
            if html is None:
                report(check, None, "没有可解析的 HTML 响应")
            else:
                report(check, ok, reason)

        for agent in agents:
            if policy == "indexable" or "crawl" in page:
                allowed = crawl_allowed(groups, page["path"], agent)
                report("robots", None if allowed is None else allowed == page.get("crawl", True),
                       "robots.txt 缺失或规则超出支持范围" if allowed is None else "抓取规则与预期不符", agent)
            blocked = noindex(page, doc, agent)
            if blocked:
                blocked_urls.add(url)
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
        targets = check_canonical(page, doc, url, report, headers=values(page, "link"), complete=complete)
        alias = any(target and target != url for target in targets)
        if any(target != url for target in targets):
            non_primary.add(url)
        if "sitemap" in plan or "in_sitemap" in page:
            excluded = (not primary(page, origin) or alias or url in blocked_urls
                        or status is not None and status != 200)
            check_membership(url, urls, page, excluded, report)
        if targets and len(set(targets)) == 1 and targets[0]:
            canonicals[url] = targets[0]

    # No additional requests. Only draw conclusions about supplied observations.
    chains = redirect_results(redirects, samples)
    incomplete = {r["sample"] for r in rows if r["status"] == "NOT_RUN"
                  and r["check"] in ("index", "canonical", "status")}
    unknown = {url for i, url in enumerate(samples, 1) if i in incomplete}
    for sample, url in enumerate(samples, 1):
        if chains.get(url) is not None:
            report("redirect_chain", chains[url], "已知跳转形成循环或未到达 200 页面")
        dest = canonicals.get(url)
        if dest in samples:
            target = samples[dest]
            if dest == url and (dest in blocked_urls or target.get("status") != 200):
                continue  # Self declarations on intentionally restricted pages are not aliases.
            ok = (target["expect"] == "indexable" and dest not in blocked_urls
                  and dest not in non_primary and target.get("status", 200) == 200)
            report("canonical_target", None if ok and (dest in unknown or url in unknown) else ok,
                   "首选目标非公开索引页、状态异常、另有首选或响应证据不全")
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
    result.add_argument("--context", help="可选站点和环境标识，仅计入预期摘要，不填写秘密")
    result.add_argument("--baseline", type=Path, metavar="REPORT", help="与同模式同清单的 --json 报告比较")
    result.add_argument("--json", action="store_true", help="输出逐项 JSON")
    return result


def run(args, *, link_history=None):
    mode = "static" if args.static is not None else "local" if args.local is not None else "offline"
    require(args.plan is not None or mode == "static", "检查样本需指定 JSON 清单")
    plan = {}
    if args.plan is not None:
        if args.plan == "-":
            text = sys.stdin.buffer.read().decode("utf-8-sig") if hasattr(sys.stdin, "buffer") else sys.stdin.read()
        else:
            text = Path(args.plan).read_text(encoding="utf-8-sig")
        plan = parse_json(text)
    if mode == "static":
        import static_site
        origin = static_site.validate(plan)
    else:
        validate(plan, mode == "local")
    require(args.context is None or args.context.strip(), "--context 不能为空")
    scope = audit_report.scope_key(mode, plan, args.context)
    previous = None
    if args.baseline is not None:
        previous = parse_json(args.baseline.read_text(encoding="utf-8-sig"))
        audit_report.validate_baseline(previous, mode, scope, plan, args.context)
    if mode == "static":
        tracked = audit_report.links_to_recheck(previous)
        if link_history is not None:
            tracked.update(link_history(scope))
        checks, stats = static_site.scan(args.static, plan, origin, tracked=tracked)
        return audit_report.build(mode, scope, stats["html"], checks, previous, stats,
                                  plan=plan, context=args.context)
    if mode == "local":
        collect(plan, args.local)
    checks = audit(plan, local=mode == "local")
    return audit_report.build(mode, scope, len(plan["pages"]), checks, previous,
                              plan=plan, context=args.context)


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

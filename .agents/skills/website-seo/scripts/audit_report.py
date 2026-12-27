"""Versioned local output and same-policy comparisons. No response bodies or headers."""
import hashlib
import json
import re
from datetime import datetime

from seo_html import require, valid_path

VERSION = "2.4"
FORMAT = "website-seo/1"
STATES = ("PASS", "FAIL", "NOT_RUN")


def scope_key(mode, plan):
    """Bind a comparison to expectations, not to transient response data."""
    policy = {k: v for k, v in plan.items() if k not in ("robots", "sitemap", "pages")}
    policy["pages"] = []
    for page in plan.get("pages", []):
        item = {k: v for k, v in page.items() if k not in ("headers", "html", "status")}
        if "link_targets" in item:
            item["link_targets"] = list(item["link_targets"].items())  # rule order names the checks
        policy["pages"].append(item)
    data = json.dumps([mode, policy], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def counts(rows):
    return {s: sum(c["status"] == s for c in rows) for s in STATES}


def identity(row):
    return (row.get("path", row.get("sample")), row["check"], row["agent"] or "")


def validate_baseline(previous, mode, scope):
    require(isinstance(previous, dict) and previous.get("format") == FORMAT
            and previous.get("mode") == mode and previous.get("scope") == scope,
            "基线格式、模式或检查预期不同，请用同一清单重新生成基线")
    rows = previous.get("checks")
    require(isinstance(rows, list) and rows, "基线缺少逐项结果")
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and row.get("status") in STATES and "agent" in row)
        if mode == "static":
            require(valid_path(row.get("path")) and "?" not in row["path"] and "sample" not in row)
        else:
            require(type(row.get("sample")) is int and row["sample"] >= 0 and "path" not in row)
        require(isinstance(row.get("check"), str) and re.fullmatch(r"[a-z0-9_]+(?:\[\d+\])?", row["check"]))
        require(row["agent"] is None or (isinstance(row["agent"], str)
                                        and re.fullmatch(r"\*|[a-z0-9_-]+", row["agent"])))
        require(identity(row) not in seen, "基线中有重复的检查项")
        seen.add(identity(row))
        if "issues" in row:
            keys = row["issues"]
            require(row["check"] == "internal_links" and row["status"] == "FAIL" and isinstance(keys, list)
                    and keys and all(isinstance(k, str) and re.fullmatch("[a-f0-9]{20}", k) for k in keys))
    require(previous.get("summary") == counts(rows), "基线汇总与逐项记录不一致")


def compare(old, new):
    """Only an observed correction closes a failure. A removed test/page is a gap."""
    before = {identity(r): r for r in old}
    after = {identity(r): r for r in new}
    changes = {k: [] for k in ("new", "remaining", "resolved", "unverified")}
    for key in sorted(before.keys() | after.keys()):
        prev, now = before.get(key, {}), after.get(key, {})
        item = {k: v for k, v in (now or prev).items() if k in ("sample", "path", "check", "agent")}
        was = set(prev.get("issues", [""])) if prev.get("status") == "FAIL" else set()
        is_bad = set(now.get("issues", [""])) if now.get("status") == "FAIL" else set()
        if is_bad - was:
            changes["new"].append(item)
        if was & is_bad:
            changes["remaining"].append(item)
        if was - is_bad:
            verified = now.get("status") in ("PASS", "FAIL")
            if key[1] == "internal_links" and (key[0], "link_coverage", "") in after:
                verified = False
            changes["resolved" if verified else "unverified"].append(item)
    def paths(rows):
        return {r["path"] for r in rows if r["check"] == "page" and r["status"] != "FAIL"}
    changes["added_pages"] = sorted(paths(new) - paths(old))
    changes["removed_pages"] = sorted(paths(old) - paths(new))
    return changes


def build(mode, scope, pages, rows, baseline=None, static=None):
    summary = counts(rows)
    result = dict(format=FORMAT, version=VERSION, time=datetime.now().astimezone().isoformat(timespec="seconds"),
                  mode=mode, scope=scope, pages=pages, summary=summary, checks=rows)
    if static is not None:
        result["static"] = static
    if baseline is not None:
        result["comparison"] = compare(baseline["checks"], rows)
    missing = summary["NOT_RUN"] or result.get("comparison", {}).get("unverified")
    result["status"] = "FAIL" if summary["FAIL"] else "NOT_RUN" if missing else "PASS"
    return result


def label(row):
    place = row["path"] if "path" in row else "#" + str(row["sample"])
    return " ".join(filter(None, (place, row["check"], row["agent"])))


def display(result, as_json):
    if as_json:
        print(json.dumps(result, ensure_ascii=False))
        return
    if "static" in result:
        print("静态目录  已解析 {parsed}/{html} 页，排除 {excluded} 页，入口可达 {reachable} 页，"
              "独立页 {exempt} 页，站内链接 {internal} 处，片段 {fragments} 处，"
              "跳过动态链接 {dynamic} 处和外链 {external} 处".format(**result["static"]))
    diff = result.get("comparison")
    if diff:
        for key, name in (("new", "新增问题"), ("resolved", "已解决"), ("remaining", "仍存在"),
                          ("unverified", "未能复核"), ("added_pages", "新增页面"), ("removed_pages", "移除页面")):
            values = [row if isinstance(row, str) else label(row) for row in diff[key]]
            print(name, len(values), "、".join(values[:8]), "…" if len(values) > 8 else "")
    for row in result["checks"]:
        if row["status"] != "PASS":
            print(label(row), row["status"], row["detail"])
    print(result["mode"], result["status"], " ".join(f"{s}={n}" for s, n in result["summary"].items()))

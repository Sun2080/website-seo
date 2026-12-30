"""Versioned local output and same-policy comparisons. No response bodies or headers."""
import hashlib
import json
import re
from datetime import datetime

from seo_urls import require, valid_path

VERSION = "2.6"
FORMAT = "website-seo/2"
STATES = ("PASS", "FAIL", "NOT_RUN")


def scope_key(mode, plan, context=None):
    """Bind a comparison to expectations, not to transient response data."""
    policy = {k: v for k, v in plan.items() if k not in ("robots", "sitemap", "pages")}
    policy["pages"] = []
    for page in plan.get("pages", []):
        item = {k: v for k, v in page.items() if k not in ("headers", "html", "status")}
        if "link_targets" in item:
            item["link_targets"] = list(item["link_targets"].items())  # rule order names the checks
        policy["pages"].append(item)
    # Bind the final v2.5 target identities separately from pre-release reports.
    data = json.dumps([FORMAT, mode, context, policy], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def counts(rows):
    return {s: sum(c["status"] == s for c in rows) for s in STATES}


def identity(row):
    return (row.get("path", row.get("sample")), row["check"], row["agent"] or "")


def outcome(summary, comparison):
    if summary["FAIL"]:
        return "FAIL"
    return "NOT_RUN" if summary["NOT_RUN"] or comparison.get("unverified") else "PASS"


def validate_keys(rows, mode, *, pending=False, brief=False):
    require(isinstance(rows, list))
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and "agent" in row)
        if mode == "static":
            require(valid_path(row.get("path")) and "?" not in row["path"] and "sample" not in row)
        else:
            require(type(row.get("sample")) is int and row["sample"] >= 0 and "path" not in row)
        require(isinstance(row.get("check"), str) and re.fullmatch(r"[a-z0-9_]+(?:\[\d+\])?", row["check"]))
        require(row["agent"] is None or (isinstance(row["agent"], str)
                                        and re.fullmatch(r"\*|[a-z0-9_-]+", row["agent"])))
        require(identity(row) not in seen, "基线中有重复的检查项")
        seen.add(identity(row))
        fields = {"path" if mode == "static" else "sample", "check", "agent"}
        if brief:
            require(row.keys() == fields)
            continue
        if pending:
            fields.add("prior")
            require("prior" not in row or row["prior"] in ("PASS", "NOT_RUN"))
        else:
            fields.update(("status", "detail"))
            require(row.get("status") in STATES and isinstance(row.get("detail"), str)
                    and (row["status"] == "PASS") == (row["detail"] == ""))
        if row["check"] == "internal_links":
            fields.update(("tested", "issues"))
            if not pending:
                fields.add("rechecked")
            require(mode == "static" and type(row.get("tested")) is int and row["tested"] >= 0)
            require(("issues" in row) == (pending or row["status"] == "FAIL"))
            for name in ("issues", "rechecked"):
                if name in row:
                    keys = row[name]
                    require(isinstance(keys, list) and keys and
                            all(isinstance(k, str) and re.fullmatch("[a-f0-9]{20}", k) for k in keys)
                            and keys == sorted(set(keys)))
        require(row.keys() <= fields)


def validate_baseline(previous, mode, scope, plan, context):
    # The final v2.5 and v2.6 checks and scope match. Review compatibility on the next release.
    require(isinstance(previous, dict) and previous.get("format") == FORMAT
            and previous.get("version") in ("2.5", "2.6")
            and previous.get("mode") == mode and previous.get("scope") == scope,
            "基线版本、模式、上下文或预期不同，请用当前工具和相同清单重测旧样本")
    rows = previous.get("checks")
    require(isinstance(rows, list) and rows, "基线缺少逐项结果")
    validate_keys(rows, mode)
    diff = previous.get("comparison", {})
    require(isinstance(diff, dict))
    if "comparison" in previous:
        require(diff.keys() == {"new", "remaining", "resolved", "unverified", "added_pages", "removed_pages"}
                and all(isinstance(v, list) for v in diff.values()))
        validate_keys(diff["unverified"], mode, pending=True)
        for key in ("new", "remaining", "resolved"):
            validate_keys(diff[key], mode, brief=True)
        for key in ("added_pages", "removed_pages"):
            require(not diff[key] or mode == "static" and all(valid_path(p) and "?" not in p for p in diff[key]))
    expected = coverage(mode, plan, rows, context)
    require(previous.get("coverage") == expected and type(previous["coverage"]["context_bound"]) is bool
            and all(type(n) is int for n in previous["coverage"]["assessed_pages"].values()),
            "基线覆盖统计与逐项结果不一致")
    summary = counts(rows)
    require(previous.get("summary") == summary and previous.get("status") == outcome(summary, diff)
            and all(type(n) is int for n in previous["summary"].values()), "基线状态与逐项记录不一致")
    require(isinstance(previous.get("time"), str))
    stamp = datetime.fromisoformat(previous["time"])
    require(stamp.tzinfo is not None and stamp.isoformat(timespec="seconds") == previous["time"])
    n = previous.get("pages")
    require(type(n) is int and 0 < n <= len(rows))
    if mode == "static":
        require(n == len(paths(rows)) and isinstance(previous.get("static"), dict)
                and previous["static"].get("html") == n)
    else:
        require(n == len(plan["pages"])
                and {r["sample"] for r in rows if r["check"] == "status"} == set(range(1, n+1))
                and all(r["sample"] <= n for r in rows + diff.get("unverified", [])))


def paths(rows):
    return {r["path"] for r in rows if r["check"] == "page" and r["status"] != "FAIL"}


def links_to_recheck(previous):
    """Only collect target fingerprints for outstanding failures, never all links."""
    tracked = set()
    if previous:
        for group in (previous["checks"], previous.get("comparison", {}).get("unverified", [])):
            for row in group:
                tracked.update(row.get("issues", ()))
    return tracked


def compare(previous, new):
    """A gap survives rolling baselines until the signal is observed again."""
    old = previous["checks"]
    before = {identity(r): r for r in old}
    after = {identity(r): r for r in new}
    pending = {identity(r): r for r in previous.get("comparison", {}).get("unverified", [])}
    changes = {k: [] for k in ("new", "remaining", "resolved", "unverified")}
    changes["added_pages"] = sorted(paths(new) - paths(old))
    changes["removed_pages"] = sorted(paths(old) - paths(new))
    for key in sorted(before.keys() | after.keys() | pending.keys()):
        prev, now, gap = before.get(key, {}), after.get(key, {}), pending.get(key, {})
        item = {k: v for k, v in (now or prev or gap).items() if k in ("sample", "path", "check", "agent")}
        was = set(prev.get("issues", [""])) if prev.get("status") == "FAIL" else set()
        if gap and "prior" not in gap:
            was.update(gap.get("issues", [""]))
        is_bad = set(now.get("issues", [""])) if now.get("status") == "FAIL" else set()
        if is_bad - was:
            changes["new"].append(item)
        if was & is_bad:
            changes["remaining"].append(item)
        if was - is_bad:
            verified = now.get("status") in ("PASS", "FAIL")
            if key[1] == "internal_links":
                unseen = was - is_bad
                if verified and (key[0], "link_coverage", "") not in after:
                    unseen = unseen.difference(now.get("rechecked", []))
                if unseen != was - is_bad:
                    changes["resolved"].append(item)
                if unseen:
                    changes["unverified"].append(dict(item, tested=now.get("tested", 0), issues=sorted(unseen)))
            else:
                changes["resolved" if verified else "unverified"].append(item)
        elif not was and not is_bad and now.get("status") != "PASS":
            # Loss of a formerly good signal is a gap, not a failure that can be "fixed".
            if "prior" in gap:
                changes["unverified"].append(gap)
            elif not now and key[1] in ("page", "content_type", "canonical", "canonical_target",
                                       "redirect_chain", "jsonld", "sitemap"):
                changes["unverified"].append(dict(item, prior=prev["status"]))
    return changes


def coverage(mode, plan, rows, context):
    """Count distinct samples with a verdict, not rules, agents or successful checks."""
    names = ("index", "robots", "canonical", "canonical_target", "sitemap", "jsonld", "text", "link_target")
    if mode != "static":
        names += ("content_type", "forbidden", "location", "redirect_chain")
    observed = {name: set() for name in names}
    for row in rows:
        page = row.get("path", row.get("sample"))
        check = row["check"].partition("[")[0]
        if check == "meta_index":
            check = "index"
        if (check in observed and page and row["status"] != "NOT_RUN"
                and not (page == "/sitemap.xml" and check == "sitemap")):
            observed[check].add(page)
    limits = ["浏览器交互与业务结果", "真实抓取与索引"]
    if mode == "static":
        limits.append("HTTP 状态和响应头")
        if "origin" not in plan:
            limits.append("真实站点绝对地址归属")
    else:
        limits.append("清单外的跳转与目标内容")
    if not any(agent != "*" for agent in plan.get("agents", [])):
        limits.append("爬虫专属规则")
    return dict(assessed_pages={k: len(v) for k, v in observed.items()},
                context_bound=context is not None, outside_scope=limits)


def build(mode, scope, pages, rows, baseline=None, static=None, *, plan, context):
    summary = counts(rows)
    result = dict(format=FORMAT, version=VERSION, time=datetime.now().astimezone().isoformat(timespec="seconds"),
                  mode=mode, scope=scope, pages=pages, summary=summary, checks=rows,
                  coverage=coverage(mode, plan, rows, context))
    if static is not None:
        result["static"] = static
    if baseline is not None:
        result["comparison"] = compare(baseline, rows)
    result["status"] = outcome(summary, result.get("comparison", {}))
    return result


def label(row):
    place = row["path"] if "path" in row else "#" + str(row["sample"])
    return " ".join(filter(None, (place, row["check"], row["agent"])))


def display(result, as_json):
    if as_json:
        print(json.dumps(result, ensure_ascii=True))
        return
    if "static" in result:
        print("静态目录  已解析 {parsed}/{html} 页，排除 {excluded} 页，入口可达 {reachable} 页，"
              "独立页 {exempt} 页，站内链接 {internal} 处，片段 {fragments} 处，"
              "跳过动态链接 {dynamic} 处和外链 {external} 处".format(**result["static"]))
    info = result["coverage"]
    print(f'各信号已判定页数（共{result["pages"]}页，含失败）',
          " ".join(f"{key}={value}" for key, value in info["assessed_pages"].items()))
    print("另验", "、".join(info["outside_scope"]))
    diff = result.get("comparison")
    if diff and not info["context_bound"]:
        print("未指定 --context，请确认两次检查的站点与环境一致")
    if diff:
        for key, name in (("new", "新增问题"), ("resolved", "已解决"), ("remaining", "仍存在"),
                          ("unverified", "未能复核"), ("added_pages", "新增页面"), ("removed_pages", "移除页面")):
            values = [row if isinstance(row, str) else label(row) for row in diff[key]]
            print(name, len(values), "、".join(values[:8]), "…" if len(values) > 8 else "")
    for row in result["checks"]:
        if row["status"] != "PASS":
            print(label(row), row["status"], row["detail"])
    print(result["mode"], result["status"], " ".join(f"{s}={n}" for s, n in result["summary"].items()))

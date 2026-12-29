"""在中央仓库只读盘点 website-seo，可核对用户级升级前后的状态。"""

import argparse
import ast
import json
import os
import posixpath
import re
import subprocess
import sys
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_records


ROOT = Path(__file__).resolve().parents[1]
NAME = "website-seo"
SKILL = Path(".agents/skills") / NAME
USER = Path.home() / SKILL
LEGACY = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "skills" / NAME


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Site:
    root: Path
    workdir: Path | None
    error: str = ""

    @property
    def cwds(self):
        if self.error:
            return ()
        return (self.root,) if self.root == self.workdir else (self.root, self.workdir)


def site_from(entry):
    if (not isinstance(entry, dict) or set(entry) - {"root", "workdir"}
            or not isinstance(entry.get("root"), str) or not Path(entry["root"]).is_absolute()):
        raise InputError("每站须填写绝对路径 root，可选相对路径 workdir")
    root = Path(entry["root"]).resolve()
    pattern = entry.get("workdir", ".")
    if (not isinstance(pattern, str) or not pattern or Path(pattern).anchor or ".." in Path(pattern).parts
            or pattern.count("*") > 1 or any(c in pattern for c in "?[]")):
        raise InputError("workdir 只能在站点内，最多使用一个 *")
    if not root.is_dir():
        return Site(root, None, "入口目录不存在或不可读")
    if Path(pattern) == Path("."):
        return Site(root, root)
    matches = [root]
    for part in Path(pattern).parts:
        # Never expand a wildcard by walking through a link to another project.
        matches = [p for folder in matches for p in folder.glob(part)
                   if not p.is_symlink() and p.is_dir() and p.resolve() == p]
    if len(matches) != 1 or not matches[0].is_relative_to(root):
        return Site(root, None, "开发目录缺失、不唯一或指向站点外")
    return Site(root, matches[0])


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InputError("清单中有重复字段")
    return result


def sites_from(config, discover):
    if discover:
        # Never walk a whole machine or assume every developer project is a site.
        entries = [{"root": str(p), "workdir": "web" if (p / "web").is_dir() else "."}
                   for p in sorted(discover.resolve().iterdir())
                   if not p.name.startswith(".") and not p.is_symlink() and p.is_dir()]
    else:
        path = config or ROOT / "sites.local.json"
        if not path.is_file():
            raise InputError("没有本机清单。见 README 的多站盘点，或用 --discover 指定网站父目录")
        obj = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        if not isinstance(obj, dict) or set(obj) != {"sites"}:
            raise InputError("清单只接受 sites 数组")
        entries = obj["sites"]
    if not isinstance(entries, list) or not entries:
        raise InputError("没有可盘点的站点")
    sites = [site_from(e) for e in entries]
    if len({s.root for s in sites}) != len(sites):
        raise InputError("清单含重复站点")
    return sites


def git(*args):
    """Read only the local central repository, never a site's Git configuration."""
    return subprocess.run(["git", "--no-optional-locks", "-C", str(ROOT), *args],
                          env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, timeout=10,
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def commit_files(ref):
    sha = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    tree = sha + ":" + SKILL.as_posix()
    names = git("ls-tree", "-rz", "--name-only", tree).decode().split("\0")
    return sha, {n: git("cat-file", "blob", tree + "/" + n) for n in names if n}


def disk_files(directory):
    """Read the package layout only. Flag unrelated entries without opening them."""
    files = {}
    if directory.is_symlink() or not directory.is_dir():
        return files
    folders = {"references": ".md", "scripts": ".py"}

    def record(path, expected):
        key = path.relative_to(directory).as_posix()
        if not expected or path.is_symlink() or not path.is_file():
            files[key] = None
        elif path.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("unsupported skill file")
        else:
            files[key] = path.read_bytes()

    for path in directory.iterdir():
        if path.name in folders and not path.is_symlink() and path.is_dir():
            for item in path.iterdir():
                record(item, item.suffix == folders[path.name])
        else:
            record(path, path.name == "SKILL.md")
    return files


def installed(directory):
    try:
        return disk_files(directory)
    except (OSError, ValueError):
        return {}  # Unreadable is never a valid installation.


def missing_reference(files):
    for name, data in files.items():
        if data is None or not name.endswith(".md"):
            continue
        for ref in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", data.decode("utf-8", errors="replace")):
            path = unquote(ref.split("#", 1)[0])
            if path and ":" not in path:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
                if not (files.get(target) or b"").strip():
                    return True
    return False


def valid_scripts(files):
    # Never import or execute discovered scripts. A parse is not a runtime test.
    try:
        return all(data and ast.parse(data.decode("utf-8-sig")).body
                   for name, data in files.items() if name.startswith("scripts/") and name.endswith(".py"))
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return False


def info(files):
    entry = (files.get("SKILL.md") or b"").decode("utf-8-sig", errors="replace")
    rules = (files.get("references/acceptance.md") or b"").decode("utf-8-sig", errors="replace")
    version = re.search(r"^# .+?v(\d+(?:\.\d+)+)\b", entry, re.M)
    gates = re.findall(r"^\|\s*G(\d\d)\b", rules, re.M)
    valid = bool(re.search(r"^name:\s*website-seo\s*$", entry, re.M) and version and gates
                 and gates == [f"{n:02}" for n in range(1, len(gates) + 1)] and not missing_reference(files)
                 and valid_scripts(files))
    return dict(version=version[1] if version else None, files=len(files),
                gates=f"G{gates[-1]}" if gates else None, valid=valid)


def compare(current, target):
    before, after = current.keys(), target.keys()
    return {"added": sorted(after - before), "extra": sorted(before - after),
            "changed": sorted(k for k in before & after if current[k] != target[k])}


def matching_revision(files, refs):
    # Report an identical local snapshot, not a claim about how it was installed.
    for sha, snapshot in refs:
        if snapshot == files:
            return sha
    if not files:
        return None
    try:
        for sha in git("log", "-12", "--format=%H", "--", (SKILL / "SKILL.md").as_posix()).decode().splitlines():
            if git("cat-file", "blob", sha + ":" + (SKILL / "SKILL.md").as_posix()) == files.get("SKILL.md"):
                if commit_files(sha)[1] == files:
                    return sha
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def request(process, method, params, number=None):
    message = {"method": method, "params": params}
    if number is not None:
        message["id"] = number
    print(json.dumps(message), file=process.stdin, flush=True)
    if number is not None:
        for line in process.stdout:
            reply = json.loads(line)
            if reply.get("id") == number:
                return reply["result"]
        raise ValueError("missing response")


def list_skills(cwds):
    """Only the stdio handshake and skills/list. No model turn or site command."""
    command = ["codex", "app-server", "--listen", "stdio://", "-c", "analytics.enabled=false",
               "-c", "check_for_update_on_startup=false"]
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, encoding="utf-8") as proc:
        timer = threading.Timer(20, proc.kill)
        timer.start()
        try:
            request(proc, "initialize", {"clientInfo": {"name": "seo_inventory", "version": "1.0"}}, 1)
            request(proc, "initialized", {})
            result = request(proc, "skills/list", {"cwds": list(map(str, cwds)), "forceReload": True}, 2)
            return {Path(row["cwd"]).resolve(): row for row in result["data"]}
        finally:
            timer.cancel()
            proc.stdin.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()


def instruction_evidence(path, text):
    text = re.sub(r"<!--.*?(?:-->|\Z)", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    evidence = []
    fenced = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        line = line.lower().replace("`", "")
        limit = re.search(r"g01\s*[-~～—–至]+\s*(g\d\d)", line)
        if not re.search(r"(?<![\w-])website-seo(?![\w-])", line, re.ASCII):
            if limit and evidence and evidence[-1]["line"] == n - 1 and not evidence[-1]["gates"]:
                evidence[-1]["gates"] = limit[1].upper()
            continue
        negative = (r"(?:禁用|停用|(?:禁止|不得|不会|不能|不可|不要|不再|无需|不应|勿|不允许)[^，。；,;]{0,15}|不)"
                    r"(?:使用|启用|安装|调用|加载)?\s*(?:(?:全局|用户级|项目级)\s*)?\$?website-seo"
                    r"|(?:never|do not|don't|must not)\s+(?:use|load|enable|install)\s+\$?website-seo"
                    r"|website-seo.{0,5}(?:停用|禁用)")
        optional = r"不强制|不要求|不必|可以|可选|酌情|其他项目|仅供参考|\b(?:may|optional|optionally)\b"
        # A restriction on another task in the same line must not change this instruction.
        for clause in re.split(r"[，。；,;]|[.!?](?=\s|$)", line):
            if not re.search(r"(?<![\w-])website-seo(?![\w-])", clause, re.ASCII):
                continue
            if re.search(negative, clause):
                kind = "negative"
            elif re.search(optional, clause):
                kind = "mention"
            elif re.search(r"(?:使用|启用|遵循|按|加载|调用|采用|\b(?:use|load|enable)\b)"
                           r"\s*(?:(?:全局|用户级|项目级)\s*)?\$?website-seo", clause):
                kind = "require"
            else:
                kind = "mention"
            version = re.search(r"website-seo[\s:：()（）*]*v?(\d+(?:\.\d+)+)", clause)
            evidence.append(dict(path=str(path), line=n, kind=kind, version=version[1] if version else None,
                                 gates=limit[1].upper() if limit else None))
    return evidence


def rules_for(site):
    """Collect evidence from instructions, without printing their contents."""
    evidence, profiles = [], []
    current = site.root
    folders = [current]
    for part in site.workdir.relative_to(site.root).parts:
        current = current / part
        folders.append(current)
    for cwd in folders:
        if cwd.resolve() != cwd:
            raise OSError("instruction directory changed")
        profile = cwd / "docs/seo-profile.md"
        if profile.resolve() == profile and profile.is_file():
            profiles.append(str(profile))
        for name in ("AGENTS.override.md", "AGENTS.md"):
            path = cwd / name
            if path.is_symlink():
                raise OSError("linked instructions are outside inventory checks")
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8-sig")
            if not text.strip():
                continue
            evidence.extend(instruction_evidence(path, text))
            break  # Only the first non-empty instruction file at this level.
    kinds = {r["kind"] for r in evidence}
    if "negative" in kinds:
        state = "约定冲突" if "require" in kinds else "有停用提示"
    else:
        state = "明确引用" if "require" in kinds else "仅提及" if kinds else "未见引用"
    return {"state": state, "evidence": evidence, "profiles": profiles}


def rule_notes(rules, reference):
    notes = []
    if rules["state"] != "明确引用":
        notes.append(rules["state"])
    for record in rules["evidence"]:
        for key, prefix in (("version", "v"), ("gates", "G01～")):
            value = record[key]
            if value and value != reference[key]:
                notes.append("规则写有 " + prefix + value)
    return list(dict.fromkeys(notes))


def inspect_context(cwd, root, row, packages):
    """Files are candidates. Only the runtime can establish enabled status."""
    folders = {USER, LEGACY, cwd / SKILL}
    if cwd != root:
        folders.update(p / SKILL for p in cwd.parents if p.is_relative_to(root))
    candidates = {p: {"scope": "disk", "enabled": None} for p in folders if p.exists()}
    skills = (row or {}).get("skills")
    known = isinstance(skills, list) and not row.get("errors")
    if not isinstance(skills, list):
        skills = []
    active = []
    for skill in skills:
        if not isinstance(skill, dict):
            known = False
            continue
        if skill.get("name") != NAME:
            continue
        path = Path(skill["path"]) if isinstance(skill.get("path"), str) else Path()
        if not path.is_absolute() or path.name != "SKILL.md" or type(skill.get("enabled")) is not bool:
            known = False
            continue
        candidates[path.parent] = {"scope": skill.get("scope"), "enabled": skill["enabled"]}
        if skill["enabled"]:
            active.append(path.parent)

    copies = []
    for directory, fields in sorted(candidates.items()):
        if directory not in folders or (directory not in (USER, LEGACY) and directory.resolve() != directory):
            known = False
            data = {}
        else:
            if directory not in packages:
                packages[directory] = installed(directory)
            data = packages[directory]
        copies.append(dict(path=str(directory), **fields, **info(data)))

    enabled = [p for p in copies if p["enabled"]]
    if not known:
        status, reason = "NOT_RUN", "未取得完整的启用清单"
    elif not enabled:
        status, reason = "FAIL", "已停用" if any(p["enabled"] is False for p in copies) else "未识别"
    elif len(active) > 1:
        status, reason = "FAIL", "多个同名副本已启用"
    elif not enabled[0]["valid"]:
        status, reason = "FAIL", "启用目录缺失、不可读或格式异常"
    else:
        status, reason = "PASS", "已启用"
    return dict(cwd=str(cwd), status=status, reason=reason, copies=copies,
                active=enabled[0] if status == "PASS" else None,
                uses_user=USER in active if known else None)


def aggregate(statuses):
    if "FAIL" in statuses:
        return "FAIL"
    return "NOT_RUN" if "NOT_RUN" in statuses else "PASS"


def inspect_site(site, rows, packages, target, mode):
    base = dict(root=str(site.root), contexts=[], rules=None, notes=[], impact="待核实",
                last_check=site_records.read(ROOT, site))
    if site.error:
        return dict(base, status="NOT_RUN", reason=site.error)
    contexts = [inspect_context(cwd, site.root, rows.get(cwd), packages) for cwd in site.cwds]
    base["contexts"] = contexts
    status = aggregate([c["status"] for c in contexts])
    reasons = [c["reason"] for c in contexts if c["status"] != "PASS"]
    if any(len(c["copies"]) > 1 for c in contexts):
        base["notes"].append("发现多个安装目录")
    if status == "PASS":
        paths = {c["active"]["path"] for c in contexts}
        if len(paths) > 1:
            status = "FAIL"
            reasons.append("入口与开发目录启用路径不同")
        elif all(c["uses_user"] for c in contexts):
            changed = "用户级将变更" if mode == "preflight" else "用户级与对照不同"
            base["impact"] = changed if packages[USER] != target else "用户级已一致"
        else:
            base["impact"] = "独立副本"
            if mode != "report":
                status = "FAIL"
                reasons.append("启用路径并非本次用户级目标")
    try:
        rules = rules_for(site)
    except (OSError, RuntimeError, UnicodeError):
        base["notes"].append("项目规则不可读")
        status = aggregate([status, "NOT_RUN"])
    else:
        base["rules"] = rules
        reference = contexts[-1]["active"] if mode == "report" else None
        base["notes"].extend(rule_notes(rules, reference or info(target)))
    if status == "PASS" and mode == "verify" and packages[USER] != target:
        status = "FAIL"
        reasons.append("用户级文件与目标不一致")
    return dict(base, status=status, reason="、".join(dict.fromkeys(reasons)))


def inventory(sites, mode, ref, offline):
    working = disk_files(ROOT / SKILL)
    sha, target = (None, working) if ref == "worktree" else commit_files(ref)
    if not info(target)["valid"] or None in target.values():
        raise InputError("目标的 Skill 入口、验收编号或引用文件不完整")
    refs = [(sha, target)] if sha else []
    if ref != "HEAD":
        try:
            refs.append(commit_files("HEAD"))
        except (OSError, subprocess.SubprocessError):
            pass

    cwds = list(dict.fromkeys(cwd for site in sites for cwd in site.cwds))
    current = installed(USER)
    rows = {}
    runtime = "按要求只查文件" if offline else "未取得 Codex 清单"
    if not offline and cwds:
        try:
            rows = list_skills(cwds)
            runtime = "Codex skills/list"
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            pass  # Never print raw server errors or other skills' metadata.

        after = installed(USER)
        if after != current:
            current, rows = after, {}
            runtime = "查询期间用户级文件变化，需重新盘点"
    packages = {USER: current}
    matched = matching_revision(current, refs)
    checks = [inspect_site(site, rows, packages, target, mode) for site in sites]
    problems = []
    if mode == "preflight" and not matched and current != target:
        problems.append("未匹配到旧版提交，请先核查缺失文件或本机定制")
    if mode == "verify" and current != target:
        problems.append("用户级安装与目标文件不同")
    status = "FAIL" if problems else aggregate([c["status"] for c in checks])
    summary = {
        "sites": len(checks),
        "referenced": sum(bool(s["rules"] and s["rules"]["state"] == "明确引用") for s in checks),
        "user_enabled": sum(bool(s["contexts"]) and all(c["active"] and c["uses_user"] for c in s["contexts"])
                            for s in checks),
        "unconfirmed": sum(not s["contexts"] or any(c["status"] == "NOT_RUN" for c in s["contexts"])
                           for s in checks),
        "review": sum(bool(s["notes"]) for s in checks),
        "recorded": sum(s["last_check"]["state"] == "recorded" for s in checks),
        "passed": sum(s["last_check"].get("combined") == "PASS" for s in checks),
        "attention": sum(s["last_check"].get("combined") in ("FAIL", "NOT_RUN")
                         or s["last_check"]["state"] == "invalid" for s in checks),
    }
    return {
        "time": datetime.now().astimezone().isoformat(timespec="seconds"),
        "mode": mode, "runtime": runtime, "status": status, "problems": problems,
        "user": dict(path=str(USER), **info(current), matches=matched),
        "target": dict(**info(target), commit=sha),
        "workspace": dict(**info(working), matches_target=working == target),
        "difference": compare(current, target), "sites": checks, "summary": summary,
    }


def version(pkg):
    return "v" + pkg["version"] if pkg["version"] else "版本未知"


def display(result):
    user, target = result["user"], result["target"]
    counts = result["summary"]
    source = target["commit"][:12] if target["commit"] else "工作区，未指定提交"
    match = user["matches"][:12] if user["matches"] else "未匹配到本地提交"
    print(f'{result["time"]}  {result["runtime"]}  共 {counts["sites"]} 站')
    print(f'确认启用用户级 {counts["user_enabled"]} 站，启用情况未核实 {counts["unconfirmed"]} 站，'
          f'规则明确引用 {counts["referenced"]} 站')
    print(f'本机有执行记录 {counts["recorded"]} 站，各登记范围均通过 {counts["passed"]} 站，需复核 {counts["attention"]} 站')
    print(f'用户级  {version(user)}  {user["files"]} 个文件  {match}  {user["path"]}')
    print(f'对照    {version(target)}  {target["files"]} 个文件  {source}  规则到 {target["gates"]}')
    if not result["workspace"]["matches_target"]:
        print(f'工作区  {version(result["workspace"])}  与对照版本不同')
    for key, label in (("added", "目标新增"), ("changed", "内容不同"), ("extra", "本机多出")):
        if result["difference"][key]:
            print(label, "、".join(result["difference"][key]))
    for site in result["sites"]:
        rules = site["rules"]
        policy = rules["state"] if rules else "规则未核实"
        print(f'\n{site["root"]}  {site["status"]}  {site["impact"]}  {policy}')
        last = site["last_check"]
        if last["state"] == "recorded":
            print(f'  登记范围汇总 {last["combined"]}，仅代表相应的样本和检查时间')
            if last["invalid"]:
                print("  另有无法核实的记录")
            for row in last["ranges"]:
                kind = site_records.MODES[row["mode"]]
                label = row.get("series", "旧版未分范围")[:10]
                print(f'  {label}  {row["time"]}  中央库 v{row["version"]}  {kind} {row["pages"]} 页'
                      f'  {row["status"]}  失败 {row["summary"]["FAIL"]} 项  未测 {row["summary"]["NOT_RUN"]} 项'
                      f'  旧问题未复核 {row["unverified"]} 项')
                if row.get("max_pages", 0) > row["pages"]:
                    print(f'    范围缩小，此前最多 {row["max_pages"]} 页')
                if row.get("open_failure") and row["status"] != "FAIL":
                    print(f'    历史失败尚未完整复核，原检查项待核 {row["pending_count"]} 项')
        else:
            print("  执行记录不可核实" if last["state"] == "invalid" else "  未见本机执行记录")
        if site["reason"]:
            print("  " + site["reason"])
        for context in site["contexts"]:
            copies = []
            for item in context["copies"]:
                state = {None: "仅见文件", True: "启用", False: "停用"}[item["enabled"]]
                label = "用户级" if item["path"] == user["path"] else item["path"]
                copies.append(f'{label} {version(item)} {state}')
            path = Path(context["cwd"]).relative_to(site["root"])
            print(f'  {path}  {"、".join(copies) or "未发现副本"}')
        if rules:
            for rec in rules["evidence"]:
                where = Path(rec["path"]).relative_to(site["root"])
                print(f'  {where}:{rec["line"]}')
        notes = [n for n in site["notes"] if n != policy]
        if notes:
            print("  " + "，".join(notes))
    for problem in result["problems"]:
        print(problem)
    title = {"report": "启用检查", "preflight": "用户级升级预检", "verify": "用户级安装核验"}[result["mode"]]
    print(f'\n{title} {result["status"]}  另有 {counts["review"]} 站需核对规则或副本')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=["report", "preflight", "verify"], default="report", nargs="?",
                        help="默认盘点，preflight 预检升级影响，verify 核验安装")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--config", type=Path, help="本机 JSON 站点清单，默认读中央库 sites.local.json")
    group.add_argument("--discover", type=Path, help="仅检查指定父目录的直接子目录，替代本机清单")
    parser.add_argument("--ref", default="HEAD", help="本地 Git 提交，默认 HEAD，worktree 表示工作区")
    parser.add_argument("--offline", action="store_true", help="只查文件，不启动 Codex，不判定启用")
    parser.add_argument("--json", action="store_true", help="结构化输出，包含本机路径")
    args = parser.parse_args(argv)
    try:
        sites = sites_from(args.config, args.discover)
        result = inventory(sites, args.mode, args.ref, args.offline)
    except InputError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError, subprocess.SubprocessError, RuntimeError) as exc:
        print(f"清单、目录或本地 Git 对照版本无法读取（{type(exc).__name__}）", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=True))
    else:
        display(result)
    return {"PASS": 0, "FAIL": 1, "NOT_RUN": 3}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())

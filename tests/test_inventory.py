"""Synthetic local installations. Never start Codex or inspect a real site."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import skill_inventory as inv


def package(version, count=14):
    return {
        "SKILL.md": f"---\nname: website-seo\n---\n# 网站 SEO（v{version}）\n".encode(),
        "references/acceptance.md": "".join(f"| G{i:02} test | x |\n" for i in range(1, count + 1)).encode(),
    }


def install(directory, files):
    for key, data in files.items():
        path = directory / key
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)


def listed(folder, enabled=True, scope="user"):
    return {"name": "website-seo", "path": str(folder / "SKILL.md"), "enabled": enabled, "scope": scope}


class InventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.user = self.root / "home" / inv.SKILL
        self.repo = self.root / "repo"
        self.site = self.root / "sites" / "例子.test"
        self.web = self.site / "web"
        self.web.mkdir(parents=True)
        self.config = self.repo / "sites.local.json"
        self.release = package("2.2")
        self.draft = {**package("2.3"), "scripts/check.py": b"raise RuntimeError()"}
        install(self.user, self.release)
        install(self.repo / inv.SKILL, self.draft)
        self.write_sites([{"root": str(self.site), "workdir": "web"}])
        self.rows = {p: {"skills": [listed(self.user)], "errors": []} for p in (self.site, self.web)}
        self.api = self.mock("list_skills", return_value=self.rows)
        self.mock("commit_files", return_value=("a" * 40, self.release))
        self.mock("git", return_value=b"")
        for key, value in (("ROOT", self.repo), ("USER", self.user), ("LEGACY", self.root / "legacy")):
            self.mock(key, new=value)

    def mock(self, name, **kwargs):
        change = patch.object(inv, name, **kwargs)
        self.addCleanup(change.stop)
        return change.start()

    def write_sites(self, entries):
        self.config.write_text(json.dumps({"sites": entries}), encoding="utf-8")

    def check(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            actual = inv.main([*args, "--json"])
        self.assertEqual(actual, code, err.getvalue() + out.getvalue())
        return json.loads(out.getvalue()) if code != 2 else err.getvalue()

    def test_registered_scope_and_version_sources(self):
        (self.site.parent / "unrelated").mkdir()
        (self.web / "AGENTS.md").write_text("按 website-seo v2.1 查 G01～G12。内部备注不输出。")
        result = self.check()
        self.api.assert_called_once_with([self.site, self.web])
        self.assertEqual(result["user"]["matches"], "a" * 40)
        self.assertEqual(result["user"]["version"], "2.2")
        self.assertEqual(result["workspace"]["version"], "2.3")
        self.assertFalse(result["workspace"]["matches_target"])
        self.assertEqual(result["summary"]["user_enabled"], 1)
        self.assertEqual(result["summary"]["referenced"], 1)
        row, = result["sites"]
        self.assertEqual(row["rules"]["state"], "明确引用")
        self.assertEqual(row["notes"], ["规则写有 v2.1", "规则写有 G01～G12"])
        self.assertNotIn("内部备注", json.dumps(result, ensure_ascii=False))

    def test_verify_before_and_after_a_simulated_upgrade(self):
        before = self.check("preflight", "--ref", "worktree")
        self.assertEqual(before["difference"]["added"], ["scripts/check.py"])
        self.assertEqual(before["sites"][0]["impact"], "用户级将变更")
        self.check("verify", "--ref", "worktree", code=1)
        self.assertEqual(inv.disk_files(self.user), self.release)
        install(self.user, self.draft)
        self.assertEqual(self.check("verify", "--ref", "worktree")["sites"][0]["impact"], "用户级已一致")

    def test_same_version_local_customization_is_not_a_match(self):
        install(self.user, {"SKILL.md": self.release["SKILL.md"] + b"\nlocal\n", "extra.md": b"private-content"})
        result = self.check("preflight", code=1)
        self.assertIsNone(result["user"]["matches"])
        self.assertEqual(result["difference"]["changed"], ["SKILL.md"])
        self.assertEqual(result["difference"]["extra"], ["extra.md"])
        self.assertNotIn("private-content", str(result))
        self.assertEqual(self.check("verify", code=1)["sites"][0]["status"], "FAIL")

    def test_project_and_user_duplicates_do_not_imply_precedence(self):
        local = self.web / inv.SKILL
        install(local, self.draft)
        self.rows[self.web]["skills"].append(listed(local, scope="repo"))
        result = self.check("verify", code=1)
        ctx = result["sites"][0]["contexts"][-1]
        self.assertEqual({c["version"] for c in ctx["copies"]}, {"2.2", "2.3"})
        self.assertIsNone(ctx["active"])
        self.rows[self.web]["skills"][0]["enabled"] = False
        self.assertIn("路径不同", self.check(code=1)["sites"][0]["reason"])

    def test_independent_copy_is_visible_but_cannot_verify_user_upgrade(self):
        local = self.site / inv.SKILL
        install(local, self.release)
        for row in self.rows.values():
            row["skills"] = [listed(local, scope="repo")]
        self.assertEqual(self.check()["sites"][0]["impact"], "独立副本")
        self.check("verify", code=1)

    def test_disabled_missing_and_unavailable_have_different_meanings(self):
        self.rows[self.web]["skills"][0]["enabled"] = False
        self.assertIn("停用", self.check(code=1)["sites"][0]["reason"])
        self.rows[self.web]["skills"] = []
        self.assertIn("未识别", self.check(code=1)["sites"][0]["reason"])
        self.rows[self.web]["errors"] = [{"message": "private-server-error"}]
        self.assertNotIn("private-server-error", str(self.check(code=3)))
        del self.rows[self.web]
        self.check("verify", code=3)
        self.api.side_effect = FileNotFoundError()
        self.assertEqual(self.check(code=3)["status"], "NOT_RUN")

    def test_offline_checks_rules_without_claiming_activation(self):
        (self.site / "AGENTS.md").write_text("使用 website-seo，检查 G01-G12")
        result = self.check("--offline", code=3)
        self.api.assert_not_called()
        self.assertIsNone(result["sites"][0]["contexts"][0]["active"])
        self.assertEqual(result["summary"]["unconfirmed"], 1)
        self.assertIn("规则写有 G01～G12", result["sites"][0]["notes"])

    def test_mid_scan_change_prevents_success(self):
        def switch(_):
            install(self.user, self.draft)
            return self.rows
        self.api.side_effect = switch
        self.check("verify", "--ref", "worktree", code=3)

    def test_discovery_does_not_recurse_or_register_new_sites(self):
        config = self.config.read_bytes()
        parent = self.site.parent
        (parent / ".cache").mkdir()
        (parent / "another.test" / "docs").mkdir(parents=True)
        (parent / "another.test" / "docs/seo-profile.md").write_text("profile only")
        rows = self.check("--discover", str(parent), "--offline", code=3)["sites"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["rules"]["state"], "未见引用")
        self.assertEqual(len(rows[0]["rules"]["profiles"]), 1)
        self.assertEqual(len(rows[1]["contexts"]), 2)
        self.assertEqual(config, self.config.read_bytes())

    def test_one_private_workdir_and_no_guessing_when_ambiguous(self):
        other = self.site.parent / "docs.test"
        self.write_sites([{"root": str(other), "workdir": ".local/repo-*/dev"}, {"root": str(self.site)}])
        paths = [other / f".local/repo-{n}/dev" for n in range(2)]
        result = self.check(code=3)
        self.assertEqual([s["status"] for s in result["sites"]], ["NOT_RUN", "PASS"])
        paths[0].mkdir(parents=True)
        for p in (other, paths[0]):
            self.rows[p] = {"skills": [listed(self.user)]}
        self.check()
        paths[1].mkdir(parents=True)
        self.assertIn("不唯一", self.check(code=3)["sites"][0]["reason"])
        self.api.assert_called_with([self.site])

    def test_inconsistent_or_unsafe_configuration_does_not_start_codex(self):
        root = str(self.site)
        for sites in ([], [{"root": root}, {"root": root}], [{"root": "relative"}],
                      [{"root": root, "other": True}], [{"root": root, "workdir": "../out"}],
                      [{"root": root, "workdir": "**/dev"}], [{"root": root, "workdir": root}]):
            self.write_sites(sites)
            self.check(code=2)
        self.config.write_text('{"sites": [], "sites": [{"root": ' + json.dumps(root) + '}]}')
        self.check(code=2)
        self.api.assert_not_called()

    def test_legacy_copy_is_identified_without_assuming_it_is_active(self):
        install(inv.LEGACY, package("2.1", count=12))
        site = self.check()["sites"][0]
        self.assertIn("发现多个安装目录", site["notes"])
        copies = site["contexts"][0]["copies"]
        self.assertEqual([(p["version"], p["enabled"]) for p in copies if p["gates"] == "G12"], [("2.1", None)])

    def test_instruction_override_and_examples_are_not_requirements(self):
        (self.site / "AGENTS.md").write_text("停用 website-seo")
        (self.site / "AGENTS.override.md").write_text(
            "~~~text\n请使用 website-seo v2.0\n~~~\n<!-- 使用 website-seo -->\n")
        (self.web / "AGENTS.md").write_text("使用 $website-seo 执行相关验收。\n按 G01-G12 逐项检查。")
        site = self.check()["sites"][0]
        self.assertEqual(site["rules"]["state"], "明确引用")
        self.assertEqual(len(site["rules"]["evidence"]), 1)
        self.assertIn("规则写有 G01～G12", site["notes"])
        (self.site / "AGENTS.override.md").write_text("  \n")
        self.assertEqual(self.check()["sites"][0]["rules"]["state"], "约定冲突")
        (self.web / "AGENTS.md").write_text("请不要使用 website-seo。")
        self.assertEqual(self.check()["sites"][0]["rules"]["state"], "有停用提示")

    def test_ambiguous_and_negative_instructions_do_not_confirm_use(self):
        for text in ("不要在本项目使用 website-seo。", "Do not load $website-seo.", "本项目禁止调用 website-seo"):
            (self.site / "AGENTS.md").write_text(text)
            self.assertEqual(self.check()["sites"][0]["rules"]["state"], "有停用提示")
        for text in ("不强制使用 website-seo。", "website-seo 仅用于其他项目，本仓库请按原规则。",
                     "You may use website-seo.", "可选用 $website-seo"):
            (self.site / "AGENTS.md").write_text(text)
            self.assertEqual(self.check()["summary"]["referenced"], 0, text)
        (self.site / "AGENTS.md").write_text("发布前按 website-seo 验收")
        self.assertEqual(self.check()["summary"]["referenced"], 1)

    def test_negation_precedence_and_clause_scope(self):
        rules = self.site / "AGENTS.md"
        for text in ("本项目不得使用 website-seo。", "本站不会使用 website-seo。",
                     "禁止使用 website-seo，仅供其他项目参考。", "Do not use website-seo. Optional for others."):
            rules.write_text(text)
            self.assertEqual(self.check()["sites"][0]["rules"]["state"], "有停用提示", text)
        for text in ("不必使用 website-seo。", "可以使用 website-seo。", "不要求使用 website-seo。"):
            rules.write_text(text)
            self.assertEqual(self.check()["summary"]["referenced"], 0, text)
        for text in ("使用 website-seo 验收，不要求 G14。", "其他项目不要求，本站使用 website-seo。"):
            rules.write_text(text)
            self.assertEqual(self.check()["summary"]["referenced"], 1, text)

    def test_explicit_installation_scope_in_site_rules(self):
        rules = self.site / "AGENTS.md"
        for scope in ("全局", "用户级", "项目级"):
            rules.write_text(f"网站开发使用{scope} `website-seo`，按 G01～G14 验收。")
            self.assertEqual(self.check()["summary"]["referenced"], 1, scope)
            rules.write_text(f"网站开发不得使用{scope} `website-seo`。")
            self.assertEqual(self.check()["sites"][0]["rules"]["state"], "有停用提示", scope)
        rules.write_text("使用全局 website-seo。不要使用项目级 website-seo。")
        self.assertEqual(self.check()["sites"][0]["rules"]["state"], "约定冲突")

    def test_middle_instructions_and_linked_files(self):
        sub = self.web / "frontend"
        sub.mkdir()
        self.rows[sub] = self.rows[self.web]
        self.write_sites([{"root": str(self.site), "workdir": "web/frontend"}])
        (self.site / "AGENTS.md").write_text("使用 website-seo")
        (self.web / "AGENTS.md").write_text("使用 website-seo")
        (self.web / "AGENTS.override.md").write_text("不要使用 website-seo")
        self.assertEqual(self.check()["sites"][0]["rules"]["state"], "约定冲突")
        outside = self.repo / "unrelated"
        outside.write_text("使用 website-seo v1.0")
        try:
            (sub / "AGENTS.md").symlink_to(outside)
        except OSError:
            self.skipTest("Links unavailable")
        result = self.check(code=3)
        self.assertIsNone(result["sites"][0]["rules"])
        self.assertIn("项目规则不可读", result["sites"][0]["notes"])

    def test_installed_empty_or_broken_python_cannot_pass(self):
        for data in [b"", b" # comment only", b"def broken("]:
            install(self.user, {"scripts/check.py": data})
            self.assertFalse(self.check(code=1)["user"]["valid"])
        install(self.user, {"scripts/check.py": b"raise AssertionError('never run installed code')"})
        self.assertTrue(self.check()["user"]["valid"])

    def test_missing_referenced_resource_is_not_a_valid_upgrade_target(self):
        extra = {"SKILL.md": self.draft["SKILL.md"] + b"[guide](references/missing.md)\n"}
        install(self.repo / inv.SKILL, extra)
        self.check("preflight", "--ref", "worktree", code=2)
        self.api.assert_not_called()

    def test_unrelated_files_stay_unread_and_outside_scoped_projects(self):
        install(self.user, {"local.txt": b"not part of the package"})
        self.assertIsNone(inv.disk_files(self.user)["local.txt"])
        self.write_sites([{"root": str(self.site), "workdir": "./"}])
        self.check()
        self.api.assert_called_once_with([self.site])
        link = self.site / "external"
        try:
            link.symlink_to(self.repo, target_is_directory=True)
        except OSError:
            self.skipTest("Directory links unavailable")
        self.write_sites([{"root": str(self.site), "workdir": "external"}])
        self.check(code=3)
        self.api.assert_called_once_with([self.site])


class ProtocolTests(unittest.TestCase):
    def test_fresh_list_only_with_a_notification_in_the_stream(self):
        cwd = Path(__file__).resolve().parent
        server = MagicMock()
        server.stdout = iter(json.dumps(o) for o in [
            {"id": 1, "result": {}}, {"method": "skills/changed"},
            {"id": 2, "result": {"data": [{"cwd": str(cwd), "skills": []}]}}
        ])
        with patch.object(inv.subprocess, "Popen") as popen:
            popen.return_value.__enter__.return_value = server
            rows = inv.list_skills([cwd])
        self.assertEqual(list(rows), [cwd])
        messages = [json.loads(call.args[0]) for call in server.stdin.write.call_args_list if call.args[0].strip()]
        self.assertEqual([m["method"] for m in messages], ["initialize", "initialized", "skills/list"])
        self.assertEqual(messages[-1]["params"], {"cwds": [str(cwd)], "forceReload": True})
        server.stdin.close.assert_called_once()

"""Registration and local evidence are independent of installation/activation."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import record_check
import skill_inventory as inv


class RecordTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.sites = [self.repo / "sites" / name for name in ("A", "B")]
        for root in self.sites:
            (root / "public").mkdir(parents=True)
        self.config = self.repo / "sites.local.json"
        self.config.write_text(json.dumps({"sites": [{"root": str(p)} for p in self.sites]}))
        self.home = self.sites[0] / "public" / "index.html"
        self.home.write_text("<title>PRIVATETEST</title><h1>PRIVATETEST</h1>")
        self.reg = self.repo / ".seo-local"
        self.package = {"SKILL.md": b"name: website-seo\n# Local v2.3\n",
                        "references/acceptance.md": b"| G01 page | x |\n"}
        def mock(key, **args):
            setting = patch.object(inv, key, **args)
            self.addCleanup(setting.stop)
            return setting.start()
        mock("ROOT", new=self.repo)
        mock("USER", new=self.repo / "home" / inv.SKILL)
        mock("LEGACY", new=self.repo / "legacy")
        mock("commit_files", return_value=("f" * 40, self.package))
        mock("installed", return_value=self.package)
        mock("list_skills", return_value={root: {"skills": [dict(name="website-seo", enabled=True,
             path=str(inv.USER / "SKILL.md"), scope="user")]} for root in self.sites})

    def invoke(self, command, args, code, data=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                patch("sys.stdin", io.StringIO(json.dumps(data))):
            self.assertEqual(command([*map(str, args), "--json"]), code, err.getvalue())
        return err.getvalue() if code == 2 else json.loads(out.getvalue())

    def record(self, code=0):
        return self.invoke(record_check.main, ["--site", self.sites[0], "--static", self.home.parent], code)

    def inventory(self):
        return self.invoke(inv.main, [], 0)

    def test_unknown_pass_fail_incomplete_latest_only_and_no_private_data(self):
        first = self.inventory()
        self.assertEqual(first["summary"]["user_enabled"], 2)
        self.assertEqual(first["summary"]["recorded"], 0)
        self.assertFalse(self.reg.exists())
        contents = self.home.read_bytes()
        report = self.record()
        self.assertEqual(self.home.read_bytes(), contents)
        file, = self.reg.glob("*.json")
        for value in ("PRIVATETEST", "index.html", str(self.repo), "<h1>", "path"):
            self.assertNotIn(value, file.read_text())
        snapshot = self.inventory()
        self.assertEqual(snapshot["summary"]["passed"], 1)
        self.assertEqual(snapshot["sites"][0]["last_check"]["version"], report["version"])
        self.assertEqual(snapshot["user"]["version"], "2.3")
        self.assertEqual(snapshot["sites"][1]["last_check"], {"state": "unknown"})
        self.home.write_text("<title>broken</title>")
        self.record(code=1)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["status"], "FAIL")
        self.home.write_bytes(b"\xff")
        self.record(code=3)
        latest = self.inventory()
        self.assertEqual(latest["sites"][0]["last_check"]["status"], "NOT_RUN")
        self.assertEqual(latest["summary"]["passed"], 0)
        self.assertEqual(latest["summary"]["recorded"], 1)
        self.assertEqual(list(self.reg.iterdir()), [file])
        self.assertEqual(latest["status"], "PASS")

    def test_do_not_record_wrong_site_or_failed_input(self):
        for root in (self.sites[1], self.repo, Path("relative")):
            self.invoke(record_check.main, ["--site", root, "--static", self.home.parent], 2)
        self.assertFalse(self.reg.exists())
        self.record()
        file, = self.reg.iterdir()
        data = file.read_bytes()
        self.invoke(record_check.main, ["--site", self.sites[0], "-"], 2, {"invalid": True})
        self.assertEqual(data, file.read_bytes())
        self.config.write_text(json.dumps({"sites": [{"root": str(self.sites[0]), "workdir": "public"}]}))
        changed = self.invoke(inv.main, ["--offline"], 3)
        self.assertEqual(changed["sites"][0]["last_check"], {"state": "unknown"})

    def test_bad_existing_record_is_ignored_and_not_overwritten(self):
        self.record()
        file, = self.reg.iterdir()
        row = json.loads(file.read_text())
        for broken in (dict(row, time="not a date"), dict(row, site="wrong"), dict(row, status="FAIL"),
                       dict(row, pages=True), dict(row, mode=[]), dict(row, detail="PRIVATE")):
            text = json.dumps(broken)
            file.write_text(text)
            report = self.inventory()
            self.assertEqual(report["sites"][0]["last_check"], {"state": "invalid"})
            self.assertNotIn("PRIVATE", str(report))
            self.record(code=2)
            self.assertEqual(file.read_text(), text)

    def test_offline_samples_are_labeled_and_do_not_store_responses(self):
        sample = dict(origin="https://example.test", pages=[
            dict(path="/?SECRET", status=404, expect="gone", headers={"Set-Cookie": "SECRET"}, html="SECRET")])
        self.invoke(record_check.main, ["--site", self.sites[0], "-"], 0, sample)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["mode"], "offline")
        self.assertNotIn("SECRET", next(self.reg.iterdir()).read_text())

    def test_do_not_write_through_link(self):
        try:
            self.reg.symlink_to(self.sites[1], target_is_directory=True)
        except OSError:
            self.skipTest("Directory links unavailable")
        self.record(code=2)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["state"], "invalid")
        self.assertEqual([p.name for p in self.sites[1].iterdir()], ["public"])

"""Registration and local evidence are independent of installation/activation."""
import contextlib
import io
import json
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import record_check
import skill_inventory as inv


def save_concurrently(repo, site, report, ready, done, resume=None):
    """Pause one genuine writer after its read so a second process can contend."""
    read = inv.site_records.read

    def read_and_pause(*args, **kwargs):
        old = read(*args, **kwargs)
        if resume is not None:
            ready.set()
            if not resume.wait(10):
                raise TimeoutError("Writer was not released")
        return old

    with patch.object(inv.site_records, "read", read_and_pause):
        if resume is None:
            ready.set()
        inv.site_records.save(repo, site, report, "public")
        if done is not None:
            done.set()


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
        self.assertEqual(list(self.reg.glob("*.json")), [file])
        self.assertEqual(latest["status"], "PASS")

    def test_do_not_record_wrong_site_or_failed_input(self):
        for root in (self.sites[1], self.repo, Path("relative")):
            self.invoke(record_check.main, ["--site", root, "--static", self.home.parent], 2)
        self.invoke(record_check.main, ["--site", self.sites[0], "-"], 2, {"invalid": True})
        self.assertFalse(self.reg.exists())
        self.record()
        file, = self.reg.glob("*.json")
        data = file.read_bytes()
        self.invoke(record_check.main, ["--site", self.sites[0], "-"], 2, {"invalid": True})
        self.assertEqual(data, file.read_bytes())
        self.config.write_text(json.dumps({"sites": [{"root": str(self.sites[0]), "workdir": "public"}]}))
        changed = self.invoke(inv.main, ["--offline"], 3)
        self.assertEqual(changed["sites"][0]["last_check"], {"state": "unknown"})

    def test_bad_existing_record_is_ignored_and_not_overwritten(self):
        self.record()
        file, = self.reg.glob("*.json")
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
        self.assertNotIn("SECRET", next(self.reg.glob("*.json")).read_text())

    def test_smaller_or_other_check_does_not_clear_failure(self):
        self.home.write_text("<title>x</title><h1>x</h1><a href='/download.zip'>下载</a>")
        failed = self.record(code=1)
        sample = dict(origin="https://example.test", pages=[dict(path="/old", status=410, expect="gone")])
        self.invoke(record_check.main, ["--site", self.sites[0], "-"], 0, sample)
        other = self.sites[0] / "old-build"
        other.mkdir()
        (other / "index.html").write_text("<title>ok</title><h1>ok</h1>")
        self.invoke(record_check.main, ["--site", self.sites[0], "--static", other], 0)
        public = ["--site", self.sites[0], "--static", self.home.parent]
        self.invoke(record_check.main, [*public, "--context", "PrivatePreview", "-"], 0,
                    {"dynamic_routes": ["/download.zip"]})
        snapshot = self.inventory()
        last = snapshot["sites"][0]["last_check"]
        self.assertEqual(last["status"], "PASS")
        self.assertEqual(last["combined"], "FAIL")
        self.assertEqual(len(last["ranges"]), 4)
        self.assertEqual([r["status"] for r in last["ranges"] if r["scope"] == failed["scope"]].count("FAIL"), 1)
        self.assertEqual(snapshot["summary"]["passed"], 0)
        self.assertEqual(snapshot["summary"]["attention"], 1)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            inv.display(snapshot)
        self.assertIn("FAIL", out.getvalue())
        for file in self.reg.iterdir():
            self.assertNotIn("PrivatePreview", file.read_text())
            self.assertNotIn("old-build", file.read_text())
        (self.home.parent / "download.zip").write_bytes(b"data")
        self.record()
        self.assertEqual(self.inventory()["summary"]["passed"], 1)

    def test_same_static_scope_losing_pages_and_temporary_read_failure(self):
        page = self.home.parent / "extra.html"
        page.write_text("<title>missing heading</title>")
        self.record(code=1)
        page.rename(self.repo / "saved")
        self.record()
        last = self.inventory()["sites"][0]["last_check"]
        self.assertEqual((last["max_pages"], last["pages"], last["combined"]), (2, 1, "FAIL"))
        page.write_bytes(b"\xff")
        self.record(code=3)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "FAIL")
        page.write_text("<title>new</title><h1>new</h1>")
        self.home.write_text("<title>x</title><h1>x</h1><a href='/extra.html'>new</a>")
        self.record()
        self.assertEqual(self.inventory()["summary"]["passed"], 1)

    def test_repaired_failure_with_smaller_coverage_is_incomplete(self):
        extra = self.home.with_name("extra.html")
        extra.write_text("<title>Extra</title><h1>Extra</h1>")
        self.home.write_text('<title>Home</title><a href="extra.html">Extra</a>')
        self.record(code=1)
        self.home.write_text("<title>Home</title><h1>Home</h1>")
        extra.unlink()
        self.record()
        last = self.inventory()["sites"][0]["last_check"]
        self.assertEqual((last["combined"], last["pending_count"], last["max_pages"]), ("NOT_RUN", 0, 2))

    def test_restored_directory_index_clears_declared_alias_failure(self):
        args = ["--site", self.sites[0], "--static", self.home.parent, "-"]
        plan = {"pages": [{"path": "/help/index.html"}]}
        self.home.write_text(self.home.read_text() + '<a href="/help/">Help</a>')
        self.invoke(record_check.main, args, 1, plan)
        directory = self.home.parent / "help"
        directory.mkdir()
        (directory / "index.html").write_text("<title>Help</title><h1>Help</h1>")
        self.invoke(record_check.main, args, 0, plan)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")

    def test_equally_large_replacement_cannot_hide_a_failed_page(self):
        product = self.home.parent / "product.html"
        product.write_text("<title>错</title>")
        self.home.write_text('<title>入口</title><h1>入口</h1><a href="product.html">产品</a>')
        self.record(code=1)
        receipt, = self.reg.glob("*.json")
        self.assertNotIn("product.html", receipt.read_text())
        product.rename(self.repo / "saved")
        (self.home.parent / "different.html").write_text("<title>新</title><h1>新</h1>")
        self.home.write_text('<title>入口</title><h1>入口</h1><a href="different.html">新</a>')
        for _ in range(2):
            self.record()
            last = self.inventory()["sites"][0]["last_check"]
            self.assertEqual((last["status"], last["combined"], last["pending_count"]), ("PASS", "FAIL", 1))
            self.assertNotIn("pending", last["ranges"][0])
        product.write_text("<title>产品</title><h1>产品</h1>")
        self.home.write_text(self.home.read_text() + '<a href="product.html">产品</a>')
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")

    def test_implicit_failure_requires_positive_recheck_and_valid_receipt(self):
        self.home.write_text('<title>内容</title><h1>内容</h1><script type="application/ld+json">{</script>')
        self.record(code=1)
        self.home.write_text("<title>内容</title><h1>内容</h1>")
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "FAIL")
        self.home.write_text(self.home.read_text() + '<script type="application/ld+json">{}</script>')
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")
        file, = self.reg.glob("*.json")
        raw = file.read_text()
        for tampered in (raw.replace('"pending": []', '"pending": ["PRIVATE"]'),
                         raw.replace('"pending": []', '"pending": ["PRIVATE"], "pending": []')):
            file.write_text(tampered)
            self.assertEqual(self.inventory()["sites"][0]["last_check"]["state"], "invalid")
            self.record(code=2)
            self.assertEqual(file.read_text(), tampered)

    def test_external_baseline_retains_unverified_failures_per_signal_and_link(self):
        base = self.home.read_text()
        link = '<a href="missing.zip">下载</a>'
        self.home.write_text(base + '<script type="application/ld+json">{</script>' + link)
        args = ["--static", self.home.parent]
        before = self.invoke(record_check.check_seo.main, args, 1)
        baseline = self.repo / "before.json"
        baseline.write_text(json.dumps(before))
        self.home.write_text(base)
        result = self.invoke(record_check.main, ["--site", self.sites[0], *args, "--baseline", baseline], 3)
        self.assertEqual(len(result["comparison"]["unverified"]), 2)
        for expected in ("NOT_RUN", "PASS"):
            if expected == "PASS":
                self.record()
            last = self.inventory()["sites"][0]["last_check"]
            self.assertEqual((last["status"], last["combined"], last["pending_count"]), (expected, "FAIL", 2))
        self.assertNotIn("missing.zip", next(self.reg.glob("*.json")).read_text())
        self.home.write_text(base + '<script type="application/ld+json">{}</script>')
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["pending_count"], 1)
        self.home.with_name("missing.zip").write_bytes(b"ok")
        self.home.write_text(self.home.read_text() + link)
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")

    def test_gap_in_previously_good_baseline_does_not_create_failure(self):
        base = self.home.read_text()
        self.home.write_text(base + '<script type="application/ld+json">{}</script>')
        args = ["--static", self.home.parent]
        before = self.invoke(record_check.check_seo.main, args, 0)
        baseline = self.repo / "before.json"
        baseline.write_text(json.dumps(before))
        self.home.write_text(base)
        self.invoke(record_check.main, ["--site", self.sites[0], *args, "--baseline", baseline], 3)
        last = self.inventory()["sites"][0]["last_check"]
        self.assertEqual((last["combined"], last["pending_count"]), ("NOT_RUN", 0))

    def test_repaired_failure_and_unrelated_gap_is_incomplete(self):
        args = ["--site", self.sites[0], "--static", self.home.parent, "-"]
        plan = {"pages": [{"path": "/", "crawl": True}]}
        rules = self.home.with_name("robots.txt")
        rules.write_text("User-agent: *\nDisallow:\n")
        self.home.write_text("<title>Title</title>")
        self.invoke(record_check.main, args, 1, plan)
        self.home.write_text("<title>Title</title><h1>Title</h1>")
        rules.unlink()
        self.invoke(record_check.main, args, 3, plan)
        last = self.inventory()["sites"][0]["last_check"]
        self.assertEqual((last["combined"], last["pending_count"], last["open_failure"]), ("NOT_RUN", 0, False))
        # An older writer could persist a stale failure flag with an empty list.
        file, = self.reg.glob("*.json")
        stale = json.dumps(dict(json.loads(file.read_text()), open_failure=True))
        file.write_text(stale)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "NOT_RUN")
        self.assertEqual(file.read_text(), stale)
        rules.write_text("User-agent: *\nDisallow:\n")
        self.invoke(record_check.main, args, 0, plan)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")

    def test_overlapping_saves_cannot_lose_an_unrechecked_failure(self):
        args = ["--static", self.home.parent]
        clean = self.invoke(record_check.check_seo.main, args, 0)
        self.home.write_text(self.home.read_text() + '<script type="application/ld+json">{</script>')
        failed = self.invoke(record_check.check_seo.main, args, 1)
        site = inv.sites_from(self.config, None)[0]
        ctx = multiprocessing.get_context("spawn")
        paused, resume, started, done = (ctx.Event() for _ in range(4))
        first = ctx.Process(target=save_concurrently, args=(self.repo, site, clean, paused, None, resume))
        second = ctx.Process(target=save_concurrently, args=(self.repo, site, failed, started, done))
        first.start()
        try:
            self.assertTrue(paused.wait(10))
            second.start()
            self.assertTrue(started.wait(10))
            # Without serialization, the second writer commits first and is then overwritten.
            done.wait(0.5)
        finally:
            resume.set()
            for process in (first, second):
                if process.pid:
                    process.join(10)
                    if process.is_alive():
                        process.kill()
                        process.join()
        self.assertEqual((first.exitcode, second.exitcode), (0, 0))
        last = self.inventory()["sites"][0]["last_check"]
        self.assertEqual((last["combined"], last["pending_count"]), ("FAIL", 1))

    def test_failed_replace_keeps_old_receipt_and_releases_writer(self):
        self.record()
        receipt, = self.reg.glob("*.json")
        original = receipt.read_bytes()
        files = set(self.reg.iterdir())
        self.home.write_text("<title>Title</title>")
        with patch.object(inv.site_records.os, "replace", side_effect=OSError):
            self.record(code=2)
        self.assertEqual(receipt.read_bytes(), original)
        self.assertEqual(set(self.reg.iterdir()), files)
        self.record(code=1)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "FAIL")

    def test_download_file_is_checked_even_if_attribute_disappears(self):
        base = self.home.read_text()
        file = self.home.with_name("fixture.bin")
        file.write_bytes(b"")
        self.home.write_text(base + '<a href="fixture.bin" download>下载</a>')
        self.record(code=1)
        self.home.write_text(base + '<a href="fixture.bin">下载</a>')
        self.record(code=1)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["pending_count"], 1)
        file.write_bytes(b"payload")
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")

    def test_record_rechecks_each_missing_target_on_the_original_page(self):
        base = '<title>产品</title><h1>产品</h1><a href="help.html">说明</a>'
        link = '<a href="setup.zip">下载</a>'
        help_page = self.home.parent / "help.html"
        help_page.write_text("<title>说明</title><h1>说明</h1>")
        self.home.write_text(base + link)
        self.record(code=1)
        self.assertNotIn("setup.zip", next(self.reg.glob("*.json")).read_text())
        self.home.write_text(base + '<a href="/">首页</a>')
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "FAIL")
        (self.home.parent / "setup.zip").write_bytes(b"nonempty")
        help_page.write_text(help_page.read_text() + link)
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "FAIL")
        self.home.write_text(base + link)
        self.record()
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["combined"], "PASS")

    def test_old_records_are_read_without_mutation(self):
        report = self.record()
        current, = self.reg.glob("*.json")
        data = json.loads(current.read_text())
        site = inv.sites_from(self.config, None)[0]
        legacy = self.reg / (inv.site_records.key_for(site) + ".json")
        data = {k: v for k, v in data.items() if k in inv.site_records.FIELDS}
        data.update(version="2.4", status="FAIL", summary={"PASS": 1, "FAIL": 1, "NOT_RUN": 0})
        legacy.write_text(json.dumps(data))
        saved = legacy.read_bytes()
        self.record()
        snapshot = self.inventory()
        self.assertEqual(snapshot["summary"]["passed"], 0)
        self.assertEqual(len(snapshot["sites"][0]["last_check"]["ranges"]), 2)
        self.assertEqual(legacy.read_bytes(), saved)
        self.assertEqual(snapshot["sites"][0]["last_check"]["version"], report["version"])

    def test_do_not_write_through_link(self):
        try:
            self.reg.symlink_to(self.sites[1], target_is_directory=True)
        except OSError:
            self.skipTest("Directory links unavailable")
        self.record(code=2)
        self.assertEqual(self.inventory()["sites"][0]["last_check"]["state"], "invalid")
        self.assertEqual([p.name for p in self.sites[1].iterdir()], ["public"])

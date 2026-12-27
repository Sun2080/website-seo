"""Static build and label/destination tests, using only disposable fixture files."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/website-seo"
sys.path.insert(0, str(SKILL / "scripts"))
import check_seo as seo
import static_site


def cli(plan=None, *args, code=0):
    out, err = io.StringIO(), io.StringIO()
    data = json.dumps(plan) if plan is not None else ""
    options = ["-"] if plan is not None else []
    with patch("sys.stdin", io.StringIO(data)), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err), patch.object(seo, "fetch", side_effect=AssertionError("network")):
        actual = seo.main([*options, *map(str, args), "--json"])
    if actual != code:
        raise AssertionError(f"expected {code}, got {actual}: {err.getvalue()} {out.getvalue()[:1200]}")
    return json.loads(out.getvalue()) if code != 2 else err.getvalue()


def failures(report):
    return {(row.get("path"), row["check"]) for row in report["checks"] if row["status"] == "FAIL"}


def page(title, body="", heading=None):
    heading = title if heading is None else heading
    return f"<title>{title}</title><body><h1>{heading}</h1>{body}</body>"


def response(body):
    return dict(origin="https://example.test", robots="", pages=[
        dict(path="/", expect="indexable", status=200, headers={}, html=body)
    ])


class LinkTargets(unittest.TestCase):
    def test_opt_in_sample_headings_catch_both_old_blind_spots(self):
        plan = response(page("首页", heading="入口"))
        plan["check_headings"] = True
        other = dict(plan["pages"][0], path="/guide", html=page("教程", heading="任务"))
        plan["pages"] += [other, {"path": "/gone", "status": 404, "expect": "gone"}]
        cli(plan)
        other["html"] = "<title>首页</title><p>没有主标题</p>"
        self.assertEqual(failures(cli(plan, code=1)), {(None, "duplicate_title"), (None, "h1")})
        other["html"] = page("教程", heading="入口")
        self.assertEqual(failures(cli(plan, code=1)), {(None, "duplicate_h1")})
        cli(dict(plan, allow_shared_h1=True))
        other["html"] = "<title>首页</title>"
        self.assertEqual(failures(cli(dict(plan, allow_shared_h1=True), code=1)),
                         {(None, "duplicate_title"), (None, "h1")})
        del other["html"]
        rows = cli(plan, code=3)["checks"]
        self.assertTrue(any(r["check"] == "duplicate_h1" and r["status"] == "NOT_RUN" for r in rows))
        cli(dict(plan, check_headings=1), code=2)

    def test_swapped_outbound_links_and_duplicate_text(self):
        a, b = "https://carrier.example/track/", "https://carrier.example/plan/"
        content = (f'<a href="{a}"><svg><title>装饰</title></svg><span>货物<b>追踪</b>&nbsp;'
                   f'<i aria-hidden="true">↗</i></span></a><a href="{b}">查船期</a>')
        plan = response(page("工具", content))
        sample = plan["pages"][0]
        sample.update(contains=["货物追踪", "查船期"], link_targets={"货物追踪": a, "查船期": b})
        cli(plan)
        sample["html"] = page("工具", f'<a href="{b}">货物追踪</a><a href="{a}">查船期</a>')
        self.assertEqual(failures(cli(plan, code=1)), {(None, "link_target[1]"), (None, "link_target[2]")})
        sample["html"] = page("工具", content + f'<a href="{a}">货物追踪</a>')
        cli(plan)
        sample["html"] += f'<a href="{b}">货物追踪</a>'
        self.assertEqual(failures(cli(plan, code=1)), {(None, "link_target[1]")})

    def test_different_elements_cannot_supply_the_pair(self):
        plan = response(page("测算", '<a href="/speed/">公测进度</a><a href="/beta/">显卡测试</a>'))
        plan["pages"][0].update(links=["/speed/", "/beta/"], contains=["显卡测试", "公测进度"],
                                link_targets={"显卡测试": "/speed/", "公测进度": "/beta/"})
        self.assertEqual(failures(cli(plan, code=1)), {(None, "link_target[1]"), (None, "link_target[2]")})

    def test_base_unicode_fragments_query_and_default_port(self):
        plan = response('<title>测试</title><base href="/help/"><a href="说明?a=1&amp;b=2#设置">A<br>B</a>')
        plan["pages"][0]["link_targets"] = {"A B": "https://EXAMPLE.test:443/help/说明?a=1&b=2#%E8%AE%BE%E7%BD%AE"}
        cli(plan)
        for wrong in ["/help/说明?a=1&b=2", "/help/说明?b=2&a=1#设置", "/help/说明?a=1&b=2#其他"]:
            plan["pages"][0]["link_targets"] = {"A B": wrong}
            cli(plan, code=1)

    def test_missing_source_is_unverified_and_template_is_not_an_anchor(self):
        plan = response("<title>页面</title><template><a href='/x'>指引</a></template>")
        plan["pages"][0]["link_targets"] = {"指引": "/x"}
        cli(plan, code=1)
        del plan["pages"][0]["html"]
        checks = cli(plan, code=3)["checks"]
        self.assertTrue(any(r["check"] == "link_target[1]" and r["status"] == "NOT_RUN" for r in checks))

    def test_targets_validated_before_http_and_no_sensitive_output(self):
        for targets in [{}, [], {"": "/ok"}, {"x": "//host"}, {"x": "javascript:alert(1)"},
                        {"x": "https://a:private@host/"}, {"x": "/bad%xx"}, {"a": "/a", " a ": "/b"}]:
            plan = {"origin": "https://example.test",
                    "pages": [{"path": "/", "expect": "indexable", "link_targets": targets}]}
            error = cli(plan, "--local", "http://127.0.0.1:8888", code=2)
            self.assertNotIn("private", error)
        plan = response(page("PRIVATE", '<a href="/?key=PRIVATE">PRIVATE</a>'))
        plan["pages"][0]["link_targets"] = {"PRIVATE": "https://example.test/b?key=PRIVATE"}
        self.assertNotIn("PRIVATE", json.dumps(cli(plan, code=1)))


class StaticTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = self.work / "site"
        self.root.mkdir()

    def write(self, rel, text):
        dest = self.root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(text if isinstance(text, bytes) else text.encode())
        return dest

    def scan(self, plan=None, *args, code=0):
        return cli(plan, "--static", self.root, *args, code=code)

    def baseline(self, result):
        file = self.work / "report.json"
        file.write_text(json.dumps(result), encoding="utf-8")
        return file

    def test_index_aliases_real_assets_depth_and_unreachable_cycle(self):
        self.write("index.html", page("首页", '<a href="tool/">工具</a><a href="/file.pdf#p">PDF</a>'))
        self.write("tool/index.htm", page("工具", '<a href="../帮助.html?utm=1#段落">帮助</a>'))
        self.write("帮助.html", page("帮助", '<p id="段落"></p><a href="/index.html">首页</a>'))
        self.write("file.pdf", b"not html")
        self.write("one.html", page("1", '<a href="two.html">go</a>'))
        self.write("two.html", page("2", '<a href="one.html">back</a>'))
        report = self.scan(code=1)
        self.assertEqual(failures(report), {("/one.html", "reachable"), ("/two.html", "reachable")})
        self.assertEqual(report["static"]["reachable"], 3)
        self.assertEqual(report["static"]["max_depth"], 2)
        self.scan({"entries": ["/", "/one.html"], "pages": [{"path": "/tool/index.htm", "contains": ["工具"]}]})

    def test_missing_duplicate_and_empty_titles_headings(self):
        self.write("index.html", page("相同 标题", '<a href="/b.html">B</a><a href="c.html">C</a>', "同名"))
        self.write("b.html", page("相同  标题", "<script>'<h1>ignored</h1>'</script>", "同<b>名</b>"))
        self.write("c.html", "<title>1</title><title>2</title><h1> </h1><template><h1>Fake</h1></template>")
        self.assertEqual(failures(self.scan(code=1)),
                         {(p, k) for p in ("/", "/b.html") for k in ("duplicate_title", "duplicate_h1")}
                         | {("/c.html", "h1"), ("/c.html", "title")})
        self.write("b.html", "<body>没有标题</body>")
        self.write("c.html", page("c", "<h1>two</h1>"))
        self.assertEqual(failures(self.scan(code=1)), {("/b.html", "h1"), ("/b.html", "title"), ("/c.html", "h1")})

    def test_internal_absolute_links_fragments_and_unrelated_domains(self):
        self.write("index.html", page("首页", '<a href="https://EXAMPLE.test:443/guide?q=2#step">跳转</a>'
                                    '<a href="https://example.test.elsewhere/missing">外站</a>'
                                    '<a href="//elsewhere.test/">外站</a><a href="mailto:name@example.test">信</a>'))
        self.write("guide/index.html", page("教程", '<a name="step"></a><a href="#top">返回</a>'))
        self.assertEqual(self.scan()["static"]["external"], 2)
        self.write("guide/index.html", page("教程", '<a href="/absent?token=SECRET">缺页</a>'
                                             '<script>const t="<p id=step>SECRET</p>"</script>'))
        report = self.scan(code=1)
        self.assertEqual(failures(report), {("/", "internal_links"), ("/guide/", "internal_links")})
        self.assertNotIn("SECRET", str(report))
        self.assertIn("第1行第", str(report))

    def test_plan_exceptions_are_explicit_and_do_not_hide_leaks(self):
        self.write("index.html", '<meta name=robots content=noindex>' + page("A", '<a href="/login">登录</a>'))
        self.write("admin.html", b"\xff")
        self.write("single.html", '<meta name=robots content=none>' + page("独立页"))
        rules = {"expect": "noindex", "exclude": ["/admin.html"], "allow_orphans": ["/single.html"],
                 "dynamic_routes": ["/login"], "pages": [{"path": "/", "link_targets": {"登录": "/login"}}]}
        info = self.scan(rules)["static"]
        self.assertEqual([info[k] for k in ("html", "parsed", "reachable", "excluded", "exempt", "dynamic")],
                         [2, 2, 1, 1, 1, 1])
        self.write("single.html", page("独立页"))
        self.assertEqual(failures(self.scan(rules, code=1)), {("/single.html", "meta_index")})
        for changes in ({"exclude": ["/unknown"]}, {"exclude": ["/"]}, {"exclude": ["/single.html"]},
                        {"dynamic_routes": ["/single.html"]}):
            self.scan(dict(rules, **changes), code=2)

    def test_static_meta_policies_are_not_http_evidence(self):
        self.write("index.html", '<meta name=Googlebot content=noindex>' + page("私密"))
        plan = {"expect": "indexable", "agents": ["Bingbot", "Googlebot"]}
        checks = self.scan(plan, code=1)["checks"]
        self.assertEqual([(r["check"], r["agent"]) for r in checks if r["status"] == "FAIL"],
                         [("meta_index", "googlebot")])
        self.assertFalse({r["check"] for r in checks} & {"status", "robots", "index", "canonical"})

    def test_unreadable_page_is_not_a_pass_or_proof_of_orphans(self):
        self.write("index.html", b"\xfe")
        self.write("new.html", page("新"))
        report = self.scan(code=3)
        self.assertFalse(failures(report))
        self.assertEqual(report["static"]["parsed"], 1)
        with patch.object(static_site, "MAX_HTML", 8):
            self.assertEqual(self.scan(code=3)["static"]["parsed"], 0)
        self.write("index.html", page("首页"))
        self.assertIn(("/new.html", "reachable"), failures(self.scan(code=1)))

    def test_file_traversal_never_opens_link_targets(self):
        self.write(".private/hidden.html", page("Hidden"))
        self.scan(code=2)
        self.write("index.html", page("入口", '<a href="/linked/target.html">别处</a><a href="/leak.html">文件</a>'))
        secret = self.work / "target.html"
        secret.write_text("PRIVATE_DATA")
        try:
            (self.root / "linked").symlink_to(self.work, target_is_directory=True)
            (self.root / "leak.html").symlink_to(secret)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with patch.object(static_site, "read_page", wraps=static_site.read_page) as read:
            report = self.scan(code=3)
            self.assertEqual(read.call_count, 1)
            self.assertNotIn("PRIVATE_DATA", str(report))
            self.assertNotIn("hidden.html", str(report))

    def test_encoded_names_reserved_delimiters_and_base(self):
        self.write("index.html", page("a", '<a href="a%20b.html">有空格</a><a href="a%23b.html">井号</a>'
                                     '<a href="100%25.html">百分号</a><a href="/%E5%B8%AE%E5%8A%A9/">中文</a>'))
        for n in ("a b", "a#b", "100%"):
            self.write(n + ".html", page(n))
        self.write("帮助/index.html", "<base href='../'>" + page("help", '<a href="a%20b.html">Go</a>'))
        self.scan()
        self.write("帮助/index.html", page("help", '<a href="/%2f">X</a><a href="/%2e%2e/secret">Y</a>'))
        self.assertEqual(failures(self.scan(code=1)), {("/%E5%B8%AE%E5%8A%A9/", "internal_links")})

    def test_invalid_static_plans_and_no_hidden_http_inputs(self):
        self.write("index.html", page("ok"))
        for bad in ({"bogus": 1}, {"entries": []}, {"entries": ["//a"]}, {"entries": ["../"]},
                    {"entries": ["/q?1"]}, {"agents": ["bot"]}, {"expect": "private"},
                    {"pages": [{"path": "/", "headers": {}}]}, {"pages": [{"path": "/"}, {"path": "/index.html"}]},
                    {"pages": [{"link_targets": {"x": "/ok"}}]}, {"origin": "https://a:pass@host"}):
            self.scan(bad, code=2)
        result = self.scan({"pages": [{"path": "/missing"}]}, code=1)
        self.assertIn(("/missing", "page"), failures(result))
        self.write("index.htm", page("ambiguous"))
        self.scan(code=2)

    def test_changed_target_and_removed_or_unreadable_page_stay_distinct(self):
        self.write("index.html", page("a", '<a href="/bad-a">A</a><a href="/old.html">go</a>'))
        old = self.write("old.html", "<title>old</title>")
        before = self.baseline(self.scan(code=1))
        self.write("index.html", page("a", '<a href="/bad-b">B</a><a href="/new.html">go</a>'))
        old.rename(self.root / "new.html")
        diff = self.scan(None, "--baseline", before, code=1)["comparison"]
        self.assertEqual(diff["removed_pages"], ["/old.html"])
        self.assertEqual(diff["added_pages"], ["/new.html"])
        self.assertEqual([r["check"] for r in diff["resolved"]], ["internal_links"])
        self.assertEqual([r["check"] for r in diff["unverified"]], ["h1"])
        self.assertCountEqual([r["check"] for r in diff["new"]], ["h1", "internal_links"])
        self.write("index.html", page("a", '<a href="/new.html">go</a>'))
        self.write("new.html", page("new"))
        self.assertEqual(self.scan(None, "--baseline", before, code=3)["summary"]["FAIL"], 0)

    def test_comparison_rejects_changed_policy_or_bad_baseline(self):
        self.write("index.html", page("a"))
        report = self.scan()
        file = self.baseline(report)
        self.scan({"expect": "indexable"}, "--baseline", file, code=2)
        cli(response("<title>a</title>"), "--baseline", file, code=2)
        for key, value in (("summary", {}), ("checks", []), ("format", "old"),
                           ("checks", [{"path": "/secret\n", "status": "FAIL"}])):
            self.scan(None, "--baseline", self.baseline(dict(report, **{key: value})), code=2)

    def test_sample_diff_never_discloses_private_paths_and_handles_gaps(self):
        plan = response("<title>wrong</title>")
        sample = plan["pages"][0]
        sample.update(expected_title="right", path="/?x=SECRET")
        initial = self.baseline(cli(plan, code=1))
        same = cli(plan, "--baseline", initial, code=1)["comparison"]
        self.assertEqual(len(same["remaining"]), 1)
        self.assertNotIn("SECRET", str(same))
        sample["html"] = "<title>right</title>"
        self.assertEqual(cli(plan, "--baseline", initial)["comparison"]["resolved"][0]["check"], "title")
        del sample["html"]
        diff = cli(plan, "--baseline", initial, code=3)["comparison"]
        self.assertEqual(diff["unverified"][0]["check"], "title")
        self.assertFalse(diff["resolved"])

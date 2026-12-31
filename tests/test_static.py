"""Static build and label/destination tests, using only disposable fixture files."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/tiangong"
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

    def test_explicit_index_url_is_not_its_directory_for_url_checks(self):
        def write_home(url):
            self.write("index.html", f'<link rel=canonical href="{url}">' + page("首页"))
            self.write("sitemap.xml", f"<urlset><url><loc>https://example.test{url}</loc></url></urlset>")

        write_home("/")
        self.write("robots.txt", "User-agent: *\nDisallow: /index.html")
        rules = dict(origin="https://example.test", expect="indexable", canonical="self",
                     pages=[dict(path="/", crawl=True, in_sitemap=True)])
        self.scan(rules)
        rules["pages"][0]["path"] = "/index.html"
        bad = self.scan(rules, code=1)
        self.assertEqual(failures(bad), {("/index.html", k) for k in ("robots", "canonical", "sitemap")})
        self.assertIn(("sitemap_targets", "NOT_RUN"), {(r["check"], r["status"]) for r in bad["checks"]})
        write_home("/index.html")
        self.write("robots.txt", "User-agent: *\nAllow: /")
        good = self.scan(rules)
        self.assertEqual({r["path"] for r in good["checks"] if r["check"] in
                          ("page", "canonical", "canonical_target", "robots", "sitemap")},
                         {"/index.html", "/sitemap.xml"})

    def test_directory_alias_preserves_base_for_links_and_entry_checks(self):
        self.write("guide/index.html", '<link rel=canonical href="/guide">' +
                   page("指南", '<a href="next.html#read">说明</a>'))
        self.write("next.html", page("说明", '<i id="read"></i>'))
        rules = {"entries": ["/guide"], "pages": [{"path": "/guide", "canonical": "self",
                                                   "link_targets": {"说明": "/next.html#read"}}]}
        self.assertEqual(self.scan(rules)["static"]["reachable"], 2)
        self.scan({"entries": ["/guide"]})
        rules["pages"][0]["path"] = "/guide/"
        self.assertEqual(failures(self.scan(rules, code=1)), {
            ("/guide/", "canonical"), ("/guide/", "internal_links"),
            ("/guide/", "link_target[1]"), ("/next.html", "reachable")})

    def test_missing_declared_alias_keeps_identity_when_restored(self):
        self.write("index.html", page("首页", '<a href="/help/">帮助</a>'))
        for alias in ("/help", "/help/index.html", "/%68elp/"):
            with self.subTest(alias=alias):
                rules = {"pages": [{"path": alias}]}
                bad = self.scan(rules, code=1)
                self.assertIn((alias, "page"), failures(bad))
                restored = self.write("help/index.html", page("帮助"))
                try:
                    fixed = self.scan(rules, "--baseline", self.baseline(bad))
                finally:
                    restored.unlink()
                self.assertEqual(fixed["comparison"]["added_pages"], [alias])
                self.assertIn({"path": alias, "check": "page", "agent": None}, fixed["comparison"]["resolved"])

    def test_missing_default_entry_and_index_sample_restore_together(self):
        self.write("other.html", page("说明"))
        rules = {"pages": [{"path": "/index.html"}]}
        bad = self.scan(rules, code=1)
        self.write("index.html", page("入口", '<a href="/other.html">说明</a>'))
        fixed = self.scan(rules, "--baseline", self.baseline(bad))
        self.assertEqual(fixed["comparison"]["unverified"], [])
        self.assertEqual(fixed["pages"], 2)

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

    def test_opt_in_controls_use_only_root_files(self):
        self.write("index.html", page("首页", '<a href="/preview/">预览</a>'))
        self.write("preview/index.html", '<meta name=robots content=noindex>' + page("预览"))
        rules = {"origin": "https://example.test", "expect": "indexable", "agents": ["Bingbot"],
                 "pages": [{"path": "/", "in_sitemap": True, "crawl": True},
                           {"path": "/preview/", "expect": "noindex"}]}
        pending = self.scan(rules, code=3)
        self.assertEqual({c["check"] for c in pending["checks"] if c["status"] == "NOT_RUN"}, {"robots", "sitemap"})
        self.write("robots.txt", "User-agent: *\nAllow: /")
        xml = "<urlset><url><loc>https://example.test/</loc></url></urlset>"
        self.write("sitemap.xml", xml)
        self.scan(rules)
        self.write("robots.txt", "User-agent: Bingbot\nDisallow: /")
        self.write("sitemap.xml", xml.replace("</urlset>", "<url><loc>https://example.test/preview/</loc></url></urlset>"))
        self.assertEqual(failures(self.scan(rules, code=1)), {("/", "robots"), ("/preview/", "sitemap")})
        self.scan({"expect": "indexable", "pages": [{"path": "/preview/", "expect": "noindex"}]})
        for field in ("in_sitemap", "crawl"):
            self.scan(dict(rules, pages=[{"path": "/", field: 1}]), code=2)

    def test_static_unmatched_sitemap_targets_cannot_be_silently_accepted(self):
        self.write("index.html", page("入口"))
        rules = {"origin": "https://example.test", "pages": [{"path": "/", "in_sitemap": True}]}
        xml = "<urlset><url><loc>https://example.test/</loc></url><url><loc>https://example.test/lost.html</loc></url></urlset>"
        self.write("sitemap.xml", xml)
        report = self.scan(rules, code=3)
        self.assertEqual([r["check"] for r in report["checks"] if r["status"] == "NOT_RUN"], ["sitemap_targets"])
        self.write("index.html", page("入口", '<a href="/lost.html">恢复</a>'))
        self.write("lost.html", page("恢复"))
        self.scan(rules)
        self.write("sitemap.xml", xml.replace("example.test", "different.test"))
        self.scan(rules, code=3)

    def test_linked_control_files_are_never_opened(self):
        self.write("index.html", page("首页"))
        target = self.work / "outside"
        target.write_text("DO NOT READ")
        try:
            (self.root / "robots.txt").symlink_to(target)
            (self.root / "sitemap.xml").symlink_to(target)
        except OSError:
            self.skipTest("No symlinks")
        rules = {"origin": "https://example.test", "pages": [{"path": "/", "crawl": True, "in_sitemap": True}]}
        with patch.object(static_site, "read_source", wraps=static_site.read_source) as opened:
            self.scan(rules, code=3)
            self.assertEqual([c.args[0] for c in opened.call_args_list], [self.root / "index.html"])

    def test_static_implicit_noindex_and_explicit_policies(self):
        self.write("index.html", '<meta name=robots content=noindex>' + page("预览"))
        unplanned = self.scan(code=3)
        self.assertIn("meta_index", {r["check"] for r in unplanned["checks"] if r["status"] == "NOT_RUN"})
        self.scan({"expect": "noindex"})
        self.assertIn(("/", "meta_index"), failures(self.scan({"expect": "indexable"}, code=1)))
        self.write("index.html", page("正常"))
        self.scan()

    def test_static_canonical_and_ld(self):
        ld = '<script type="application/ld+json">{}</script>'
        head = '<link rel=canonical href="/"><title>站点</title>'
        body = '<h1>网站</h1>'
        self.write("index.html", head + ld + body)
        cfg = {"canonical": "self", "pages": [{"path": "/", "jsonld": True}]}
        self.scan(cfg)
        self.write("index.html", head + body)
        self.assertEqual(failures(self.scan(cfg, code=1)), {("/", "jsonld")})
        self.write("index.html", head + ld.replace("{}", "{") + body)
        self.assertEqual(failures(self.scan(code=1)), {("/", "jsonld")})
        self.write("index.html", head.replace('href="/"', 'href="/missing"') + ld + body)
        self.assertEqual(failures(self.scan(code=1)), {("/", "canonical_target")})
        self.assertIn(("/", "canonical"), failures(self.scan(cfg, code=1)))

    def test_static_alias_cannot_point_to_noindex_or_a_second_alias(self):
        self.write("index.html", '<link rel=canonical href="/product/">' +
                   page("入口", '<a href="/product/">产品</a>'))
        self.write("product/index.html", page("产品"))
        plan = {"expect": "indexable", "pages": [{"path": "/", "canonical": "/product/"}]}
        self.scan(plan)
        self.write("product/index.html", '<meta name=robots content=noindex>' + page("产品"))
        plan["pages"].append({"path": "/product/", "expect": "noindex"})
        self.assertIn(("/", "canonical_target"), failures(self.scan(plan, code=1)))
        self.write("product/index.html", '<link rel=canonical href="/">' + page("产品"))
        self.assertEqual(failures(self.scan(code=1)), {("/", "canonical_target"), ("/product/", "canonical_target")})

    def test_alias_target_must_not_have_conflicting_canonicals(self):
        self.write("index.html", '<link rel=canonical href=/help/>' + page("首页", '<a href="/help/">帮助</a>'))
        first = '<link rel=canonical href=/help/>'
        self.write("help/index.html", first + page("帮助"))
        self.scan()
        self.write("help/index.html", first + '<link rel=canonical href=/other/>' + page("帮助"))
        self.assertEqual(failures(self.scan(code=1)), {("/", "canonical_target"), ("/help/", "canonical")})

    def test_well_known_and_empty_download(self):
        self.write("index.html", page("资源", '<a href="/.well-known/security.txt">安全</a>'
                                      '<a href="/setup.zip">安装</a>'))
        self.write(".well-known/security.txt", "synthetic")
        self.write("setup.zip", b"")
        report = self.scan(code=1)
        self.assertEqual(failures(report), {("/", "internal_links")})
        self.assertIn("空文件", str(report))
        self.write("setup.zip", b"nonempty")
        self.scan()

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
        self.assertEqual(diff["resolved"], [])
        self.assertCountEqual([r["check"] for r in diff["unverified"]], ["h1", "page", "internal_links"])
        self.assertCountEqual([r["check"] for r in diff["new"]], ["h1", "internal_links"])
        self.write("index.html", page("a", '<a href="/new.html">go</a>'))
        self.write("new.html", page("new"))
        self.assertEqual(self.scan(None, "--baseline", before, code=3)["summary"]["FAIL"], 0)

    def test_comparison_rejects_changed_policy_or_bad_baseline(self):
        self.write("index.html", page("a"))
        report = self.scan()
        self.assertEqual(report["format"], "tiangong/2")
        file = self.baseline(report)
        self.scan({"expect": "indexable"}, "--baseline", file, code=2)
        cli(response("<title>a</title>"), "--baseline", file, code=2)
        for key, value in (("summary", {}), ("checks", []), ("format", "old"),
                           ("checks", [{"path": "/secret\n", "status": "FAIL"}])):
            self.scan(None, "--baseline", self.baseline(dict(report, **{key: value})), code=2)

    def test_v25_baseline_still_needs_original_evidence(self):
        self.write("index.html", page("工具", '<a href="/lost.pdf" download>下载</a>'))
        old = dict(self.scan(None, "--context", "demo", code=1), version="2.5")
        self.write("index.html", page("工具"))
        pending = self.scan(None, "--context", "demo", "--baseline", self.baseline(old), code=3)
        self.assertFalse(pending["comparison"]["resolved"])
        self.assertEqual([r["check"] for r in pending["comparison"]["unverified"]], ["internal_links"])
        self.scan(None, "--context", "other", "--baseline", self.baseline(old), code=2)
        for change in (dict(version="2.4"), dict(version="2.5-dev"), dict(format="tiangong/1"),
                       dict(scope="wrong"), dict(summary={}), dict(checks=[])):
            self.scan(None, "--context", "demo", "--baseline", self.baseline(dict(old, **change)), code=2)
        self.write("index.html", page("工具", '<a href="/lost.pdf" download>下载</a>'))
        self.write("lost.pdf", b"synthetic")
        fixed = self.scan(None, "--context", "demo", "--baseline", self.baseline(pending))
        self.assertEqual([r["check"] for r in fixed["comparison"]["resolved"]], ["internal_links"])

    def test_v25_response_baseline_cannot_change_expectations(self):
        plan = response(page("旧标题"))
        plan["pages"][0]["expected_title"] = "工具"
        old = self.baseline(dict(cli(plan, code=1), version="2.5"))
        plan["pages"][0]["expected_title"] = "旧标题"
        cli(plan, "--baseline", old, code=2)
        plan["pages"][0].update(expected_title="工具", html=page("工具"))
        diff = cli(plan, "--baseline", old)["comparison"]
        self.assertEqual([r["check"] for r in diff["resolved"]], ["title"])

    def test_healthy_page_removed_remains_pending_until_rechecked(self):
        self.write("index.html", page("首页", '<a href="/product.html">产品</a>'))
        product = self.write("product.html", page("产品"))
        initial = self.scan()
        product.rename(self.work / "saved")
        self.write("index.html", page("首页"))
        prev = initial
        for i in range(3):
            prev = self.scan(None, "--baseline", self.baseline(prev), code=3)
            changes = prev["comparison"]
            self.assertEqual(changes["removed_pages"], ["/product.html"] if i == 0 else [])
            self.assertEqual([(r["path"], r["check"]) for r in changes["unverified"]],
                             [("/product.html", "page")])
        self.write("index.html", page("首页", '<a href="/product.html">产品</a>'))
        self.write("product.html", page("产品"))
        verified = self.scan(None, "--baseline", self.baseline(prev))
        self.assertFalse(verified["comparison"]["unverified"])
        self.assertFalse(verified["comparison"]["resolved"])

    def test_restored_optional_signal_can_be_a_new_failure(self):
        ld = '<script type="application/ld+json">{}</script>'
        self.write("index.html", page("首页", ld))
        good = self.scan()
        self.write("index.html", page("首页"))
        prev = self.scan(None, "--baseline", self.baseline(good), code=3)
        self.write("index.html", page("首页", ld.replace("{}", "bad")))
        changes = self.scan(None, "--baseline", self.baseline(prev), code=1)["comparison"]
        self.assertEqual([e["check"] for e in changes["new"]], ["jsonld"])
        self.assertEqual(changes["remaining"], [])

    def test_recheck_repaired_self_canonical(self):
        page_text = '<link rel=canonical href="/missing">' + page("首页")
        self.write("index.html", page_text)
        prev = self.scan(code=1)
        self.write("index.html", page_text.replace("/missing", "/"))
        fixed = self.scan(None, "--baseline", self.baseline(prev))
        self.assertEqual([r["check"] for r in fixed["comparison"]["resolved"]], ["canonical_target"])

    def test_coverage_counts_distinct_pages_and_distinguishes_untested_signals(self):
        self.write("index.html", page("首页"))
        summary = self.scan()["coverage"]
        for key in ("index", "robots", "canonical", "sitemap", "link_target"):
            self.assertEqual(summary["assessed_pages"][key], 0)
        self.assertIn("HTTP 状态和响应头", summary["outside_scope"])
        self.assertIn("真实站点绝对地址归属", summary["outside_scope"])
        plan = {"origin": "https://example.test", "expect": "indexable", "agents": ["Bingbot", "Googlebot"]}
        checked = self.scan(plan, "--context", "demo-private")
        self.assertNotIn("demo-private", str(checked))
        self.assertEqual(checked["coverage"]["assessed_pages"]["index"], 1)
        self.assertTrue(checked["coverage"]["context_bound"])
        self.scan(plan, "--context", "another", "--baseline", self.baseline(checked), code=2)

    def test_broken_action_disappearing_never_proves_a_fix(self):
        self.write("index.html", page("a", '<a href="/download.zip">下载</a>'))
        prev = self.scan(code=1)
        for html in ('<a>下载</a>', '<a href="javascript:void(0)">下载</a>', "", '<a href="/">别的入口</a>'):
            self.write("index.html", page("a", html))
            prev = self.scan(None, "--baseline", self.baseline(prev), code=3)
            diff = prev["comparison"]
            self.assertEqual(diff["resolved"], [])
            self.assertEqual([r["check"] for r in diff["unverified"]], ["internal_links"])
        self.write("index.html", page("a", '<a href="/download.zip">下载</a>'))
        self.write("download.zip", b"contents")
        fixed = self.scan(None, "--baseline", self.baseline(prev))
        self.assertEqual([r["check"] for r in fixed["comparison"]["resolved"]], ["internal_links"])

    def test_empty_download_remains_broken_after_removing_attribute(self):
        self.write("asset.bin", b"")
        self.write("index.html", page("下载", '<a download href="/asset.bin">文件</a>'))
        old = self.scan(code=1)
        self.write("index.html", page("下载", '<a href="/asset.bin">文件</a>'))
        self.scan()  # No download expectation for an ordinary file in a fresh scan.
        changed = self.scan(None, "--baseline", self.baseline(old), code=1)
        self.assertEqual(changed["comparison"]["resolved"], [])
        self.assertEqual([r["check"] for r in changed["comparison"]["remaining"]], ["internal_links"])
        self.write("asset.bin", b"payload")
        repaired = self.scan(None, "--baseline", self.baseline(changed))
        self.assertEqual([r["check"] for r in repaired["comparison"]["resolved"]], ["internal_links"])

    def test_link_history_requires_original_query_and_redacts_it(self):
        html = page("下载", '<a href="/asset.zip?version=PRIVATE#doc">文件</a>')
        self.write("index.html", html)
        bad = self.scan(code=1)
        self.assertNotIn("PRIVATE", str(bad))
        self.write("asset.zip", b"payload")
        for version in ("?version=OTHER", "?", ""):
            self.write("index.html", html.replace("?version=PRIVATE", version))
            still = self.scan(None, "--baseline", self.baseline(bad), code=3)
            self.assertEqual(still["comparison"]["resolved"], [])
            self.assertEqual([r["check"] for r in still["comparison"]["unverified"]], ["internal_links"])
            self.assertNotIn("OTHER", str(still))
        self.write("index.html", html)
        fixed = self.scan(None, "--baseline", self.baseline(still))
        self.assertEqual([r["check"] for r in fixed["comparison"]["resolved"]], ["internal_links"])

    def test_download_file_added_but_fragment_still_missing(self):
        self.write("index.html", page("下载", '<a href="/doc.html#part" download>文档</a>'))
        missing = self.scan(code=1)
        self.write("doc.html", page("说明"))
        incomplete = self.scan(None, "--baseline", self.baseline(missing), code=1)
        self.assertFalse(incomplete["comparison"]["resolved"])
        self.assertEqual([r["check"] for r in incomplete["comparison"]["remaining"]], ["internal_links"])
        self.write("doc.html", page("说明", '<p id="part">正文</p>'))
        restored = self.scan(None, "--baseline", self.baseline(incomplete))
        self.assertEqual([r["check"] for r in restored["comparison"]["resolved"]], ["internal_links"])

    def test_two_missing_files_one_repaired_and_one_dropped(self):
        a, b = '<a href="/a.zip">第一份</a>', '<a href="/b.zip">第二份</a>'
        self.write("index.html", page("资料", a + b))
        initial = self.scan(code=1)
        self.write("a.zip", b"one")
        self.write("index.html", page("资料", a + '<a href="/">回首页</a>'))
        half = self.scan(None, "--baseline", self.baseline(initial), code=3)
        changes = half["comparison"]
        self.assertEqual([r["check"] for r in changes["resolved"]], ["internal_links"])
        self.assertEqual(len(changes["unverified"][0]["issues"]), 1)
        self.write("b.zip", b"two")
        self.write("index.html", page("资料", a + b))
        done = self.scan(None, "--baseline", self.baseline(half))
        self.assertEqual([r["check"] for r in done["comparison"]["resolved"]], ["internal_links"])

    def test_recheck_real_sitemap_repair_and_dropped_evidence(self):
        plan = response(page("首页"))
        plan["pages"][0]["in_sitemap"] = True
        plan["sitemap"] = "<urlset><url/></urlset>"
        prev = cli(plan, code=1)
        plan["sitemap"] = "<urlset><url><loc>https://example.test/</loc></url></urlset>"
        fixed = cli(plan, "--baseline", self.baseline(prev))
        self.assertEqual(fixed["comparison"]["resolved"], [{"sample": 0, "check": "sitemap", "agent": None}])
        plan = response(page("首页", '<script type="application/ld+json">{</script>'))
        bad = cli(plan, code=1)
        plan["pages"][0]["html"] = page("首页")
        prev = bad
        for _ in range(3):
            prev = cli(plan, "--baseline", self.baseline(prev), code=3)
            self.assertEqual([r["check"] for r in prev["comparison"]["unverified"]], ["jsonld"])
        plan["pages"][0]["html"] = page("首页", '<script type="application/ld+json">{}</script>')
        self.assertEqual(len(cli(plan, "--baseline", self.baseline(prev))["comparison"]["resolved"]), 1)
        plan["pages"][0]["headers"] = {"Content-Type": "text/html"}
        good = cli(plan)
        plan["pages"][0]["headers"] = {}
        plan["pages"][0]["html"] = page("首页")
        dropped = cli(plan, "--baseline", self.baseline(good), code=3)
        self.assertEqual({r["check"] for r in dropped["comparison"]["unverified"]}, {"jsonld", "content_type"})

    def test_reject_inconsistent_metadata_and_pending_rows(self):
        plan = response(page("首页"))
        ok = cli(plan)
        for changes in (dict(pages=333), dict(pages=True), dict(status="FAIL"), dict(time="yesterday"),
                        dict(version="100.0"), dict(comparison={"unverified": [{"path": "/abc"}]}),
                        dict(coverage={}), dict(coverage=dict(ok["coverage"], context_bound=True)),
                        dict(checks=[dict(ok["checks"][0], detail={"broken": 1}), *ok["checks"][1:]])):
            cli(plan, "--baseline", self.baseline(dict(ok, **changes)), code=2)

    def test_sample_diff_never_discloses_private_paths_and_handles_gaps(self):
        plan = response(page("wrong"))
        sample = plan["pages"][0]
        sample.update(expected_title="right", path="/?x=SECRET")
        initial = self.baseline(cli(plan, code=1))
        same = cli(plan, "--baseline", initial, code=1)["comparison"]
        self.assertEqual(len(same["remaining"]), 1)
        self.assertNotIn("SECRET", str(same))
        sample["html"] = page("right")
        self.assertEqual(cli(plan, "--baseline", initial)["comparison"]["resolved"][0]["check"], "title")
        del sample["html"]
        diff = cli(plan, "--baseline", initial, code=3)["comparison"]
        self.assertEqual(diff["unverified"][0]["check"], "title")
        self.assertFalse(diff["resolved"])

"""Behavior checks against synthetic responses. No site or live network needed."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/website-seo"
sys.path.insert(0, str(SKILL / "scripts"))
import check_seo as seo


def sample(**page):
    return {
        "origin": "https://example.test",
        "robots": "User-agent: *\nAllow: /",
        "pages": [{
            "path": "/tool", "expect": "indexable", "status": 200,
            "headers": {}, "html": "<title>换算</title><p>输入长度</p>", **page,
        }],
    }


def run(plan, *args):
    data = json.dumps(plan, ensure_ascii=False)
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO(data)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = seo.main(["-", "--json", *args])
    return code, out.getvalue(), err.getvalue()


class AuditTests(unittest.TestCase):
    def check(self, plan, code=0, *, failed=(), missing=()):
        result, out, err = run(plan)
        self.assertEqual(result, code, err + out)
        rows = json.loads(out)["checks"]
        self.assertEqual({r["check"] for r in rows if r["status"] == "FAIL"}, set(failed))
        self.assertEqual({r["check"] for r in rows if r["status"] == "NOT_RUN"}, set(missing))
        return rows

    def test_header_only_regression_on_unchanged_url(self):
        self.check(sample())
        self.check(sample(headers={"X-Robots-Tag": ["nofollow", "NOINDEX"]}), 1, failed=["index"])

    def test_preview_and_protected_expectations(self):
        self.check(sample(expect="noindex", headers={"x-robots-tag": "none"}))
        self.check(sample(expect="noindex"), 1, failed=["index"])
        for code in (401, 403):
            self.check(sample(expect="protected", status=code))
        self.check(sample(expect="protected"), 1, failed=["status"])

    def test_bot_specific_directives_are_scoped(self):
        doc = sample(headers={"X-ROBOTS-TAG": ["OtherBot: noindex", "noimageindex"]},
                     html='<title>x</title><meta name="GoogleBot" content="noindex,follow"><p>正文</p>')
        doc["agents"] = ["Bingbot", "Googlebot"]
        rows = self.check(doc, 1, failed=["index"])
        self.assertEqual([(r["agent"], r["status"]) for r in rows if r["check"] == "index"],
                         [("bingbot", "PASS"), ("googlebot", "FAIL")])

    def test_missing_headers_do_not_prove_indexability(self):
        doc = sample()
        del doc["pages"][0]["headers"]
        self.check(doc, 3, missing=["index"])

    def test_canonical_conflict_and_real_links(self):
        doc = sample(canonical="self", links=["/guide"],
                     html='<title>x</title><link rel="canonical" href="/tool"><a href="/guide#tips">说明</a>')
        self.check(doc)
        doc["pages"][0]["headers"] = {"Link": '<https://example.test/other>; rel="canonical"'}
        self.check(doc, 1, failed=["canonical"])
        doc["pages"][0]["headers"] = {}
        doc["pages"][0]["html"] = '<title>x</title><a onclick="go()">说明</a>'
        self.check(doc, 1, failed=["canonical", "links"])

    def test_sitemap_and_retired_page(self):
        doc = sample(in_sitemap=True)
        doc["pages"].append({"path": "/old", "expect": "gone", "status": 410})
        doc["sitemap"] = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                          '<url><loc>https://example.test/tool</loc></url></urlset>')
        self.check(doc)
        doc["sitemap"] = doc["sitemap"].replace("/tool", "/old")
        rows = self.check(doc, 1, failed=["sitemap"])
        self.assertEqual(sum(r["status"] == "FAIL" for r in rows), 2)

    def test_title_and_ld_are_checked_in_html(self):
        self.check(sample(html='<script type="application/ld+json">{</script><p>正文</p>'),
                   1, failed=["title", "jsonld"])

    def test_docs_example_runs_in_isolation(self):
        text = (SKILL / "references/local-check.md").read_text("utf-8")
        plan = json.loads(text.split("```json\n", 1)[1].split("```", 1)[0])
        with patch("http.client.HTTPConnection", side_effect=AssertionError("unexpected request")):
            rows = self.check(plan)
        self.assertTrue({"status", "content_type", "title", "index", "canonical", "robots", "sitemap", "links", "jsonld"}
                        <= {r["check"] for r in rows if r["status"] == "PASS"})

    def test_shared_template_with_scoped_bot_and_wrong_redirect(self):
        doc = sample(headers={"X-Robots-Tag": ["max-snippet:100", "bingbot: noindex"]})
        doc["robots"] = "User-agent: *\nAllow: /\nUser-agent: Bingbot\nDisallow: /tool"
        doc["agents"] = ["Baiduspider", "Bingbot"]
        doc["pages"] += [
            {"path": "/preview", "expect": "noindex", "status": 200,
             "headers": {"X-Robots-Tag": "noindex"}, "html": "<title>验收</title>"},
            {"path": "/old", "expect": "redirect", "location": "/tool",
             "status": 301, "headers": {"Location": "/"}},
        ]
        rows = self.check(doc, 1, failed=["robots", "index", "location"])
        self.assertEqual({(r["sample"], r["agent"], r["check"]) for r in rows if r["status"] == "FAIL"},
                         {(1, "bingbot", "robots"), (1, "bingbot", "index"), (3, None, "location")})
        doc["pages"][2]["headers"]["Location"] = "/tool"
        self.check(doc, 1, failed=["robots", "index"])
        doc["pages"][0]["headers"] = {}
        self.check(doc, 1, failed=["robots"])
        doc["robots"] = "User-agent: *\nAllow: /"
        self.check(doc)

    def test_robots_specific_groups_merge_and_most_specific_path_wins(self):
        doc = sample(path="/docs/tool")
        doc["agents"] = ["Googlebot"]
        doc["robots"] = ("User-agent: *\nDisallow: /docs/tool\n"
                         "User-agent: Googlebot\nDisallow: /docs/\n"
                         "User-agent: Googlebot\nUser-agent: Bingbot\nAllow: /docs/to")
        self.check(doc)
        doc["robots"] += "\nDisallow: /docs/tool"
        self.check(doc, 1, failed=["robots"])
        doc["robots"] += "\nAllow: /docs/tool # equal length"
        self.check(doc)

    def test_unobserved_and_unsupported_are_not_passes(self):
        doc = sample(in_sitemap=True)
        doc["robots"] = "User-agent: *\nDisallow: /*?query="
        doc["sitemap"] = "<sitemapindex/>"
        self.check(doc, 3, missing=["robots", "sitemap"])
        doc["sitemap"] = "<urlset/><"
        self.check(doc, 1, failed=["sitemap"], missing=["robots", "sitemap"])
        doc = sample()
        del doc["robots"]
        self.check(doc, 3, missing=["robots"])

    def test_noindex_visibility_is_a_separate_expectation(self):
        doc = sample(expect="noindex", html='<meta name=robots content=noindex>')
        doc["robots"] = "User-agent: *\nDisallow: /"
        self.check(doc)
        doc["pages"][0]["crawl"] = True
        self.check(doc, 1, failed=["robots"])
        doc["pages"][0]["crawl"] = False
        self.check(doc)

    def test_login_redirect_requires_correct_target(self):
        doc = sample(expect="protected", status=302, location="/login", headers={"Location": "/login"})
        self.check(doc)
        doc["pages"][0]["headers"]["Location"] = "https://other.example/login"
        self.check(doc, 1, failed=["location"])
        doc["pages"][0]["status"] = 200
        self.check(doc, 1, failed=["location", "status"])

    def test_base_does_not_rewrite_http_headers(self):
        self.check(sample(canonical="self", links=["/dir/help"],
                          html='<title>Help</title><base href="/dir/"><a href="help">说明</a>',
                          headers={"Link": '<x>; rel=preload, </tool>; rel="canonical"'}))

    def test_jsonld_must_be_strict_and_template_links_do_not_count(self):
        doc = sample(jsonld=True, links=["/doc"],
                     html='<title>About</title><template><a href="/doc">Link</a></template>'
                          '<script type="application/ld+json">{"a": NaN}</script><p>正文</p>')
        self.check(doc, 1, failed=["links", "jsonld"])
        doc["pages"][0]["html"] = "<title>a</title><title>b</title><p>正文</p>"
        self.check(doc, 1, failed=["title", "links", "jsonld"])

    def test_cli_validates_all_targets_before_any_requests(self):
        plan = {"origin": "https://example.test", "pages": [{"path": "/ok", "expect": "indexable"}]}
        valid_local = "http://127.0.0.1:8123"
        with patch.object(seo, "fetch", side_effect=AssertionError("unexpected request")):
            for url in ("http://example.test", "http://localhost:80", "http://127.0.0.1:8123/x",
                        "https://127.0.0.1:1234", "http://127.0.0.1:65536", ""):
                self.assertEqual(run(plan, "--local", url)[0], 2, url)
            for path in ("relative", "//other.site", "/no space", "/a\nb", "/bad%2g", "/#hash", "/ok"):
                invalid = dict(plan, pages=plan["pages"] + [{"path": path, "expect": "gone"}])
                self.assertEqual(run(invalid, "--local", valid_local)[0], 2, path)
            self.assertEqual(run(sample(), "--local", valid_local)[0], 2)
            for invalid in (dict(plan, pages=[]), dict(plan, agents=[]), dict(plan, bogus=True),
                            dict(plan, agents=["Bot", "bot"]), sample(headers=[]),
                            sample(status="200"), sample(expect="redirect"), sample(expect="unknown")):
                self.assertEqual(run(invalid)[0], 2)

    def test_transport_failure_and_missing_evidence(self):
        with patch.object(seo, "fetch", return_value={}):
            plan = {"origin": "https://example.test", "pages": [{"path": "/", "expect": "indexable"}]}
            code, out, _ = run(plan, "--local", "http://127.0.0.1:8123")
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(out)["summary"], {"PASS": 0, "FAIL": 0, "NOT_RUN": 4})

    def test_failure_does_not_echo_html_paths_or_private_headers(self):
        code, out, err = run(sample(path="/?token=hidden", headers={"Set-Cookie": "hidden"},
                                    html='<meta name="robots" content="noindex">hidden'))
        self.assertEqual(code, 1)
        self.assertNotIn("hidden", out + err)

    def test_noindex_directives_do_not_match_parameter_values_or_lose_dates(self):
        self.check(sample(html='<title>x</title><meta name="robots" content="max-image-preview: none"><p>正文</p>',
                          headers={"X-Robots-Tag": "max-image-preview: none"}))
        self.check(sample(headers={"X-Robots-Tag": "unavailable_after: Wed, 25 Jun 2031 15:00:00 PST, noindex"}),
                   1, failed=["index"])
        self.check(sample(html='<title>x</title><meta name="robots" content="none"><p>正文</p>'),
                   1, failed=["index"])

    def test_unrelated_invalid_href_does_not_hide_good_links_or_stop_the_batch(self):
        html = "<title>x</title><a href='http://[invalid'>bad</a><a href='/ok'>good</a><a href='#top'>top</a>"
        self.check(sample(html=html, links=["/ok"]))
        self.check(sample(html=html, links=["/tool"]), 1, failed=["links"])

    def test_alias_cannot_enter_the_sitemap(self):
        doc = sample(canonical="/primary", html="<title>x</title><link rel=canonical href=/primary><p>正文</p>")
        doc["sitemap"] = "<urlset><url><loc>https://example.test/tool</loc></url></urlset>"
        self.check(doc, 1, failed=["sitemap"])
        doc["pages"][0]["in_sitemap"] = True
        self.assertEqual(run(doc)[0], 2)

    def test_http_200_login_page_and_script_literals_cannot_replace_task_content(self):
        doc = sample(expected_title="换算工具", contains=["输入长度", "结果"],
                     html="<title>换算工具</title><label>输入<b>长度</b></label><span>结果</span>")
        self.check(doc)
        doc["pages"][0]["html"] = ("<title>请登录</title><body>请登录"
                                   "<script>const label='输入长度'</script><template>结果</template>"
                                   "<style>/* 结果 */</style><noscript>输入长度</noscript></body>")
        self.check(doc, 1, failed=["title", "text"])

    def test_missing_body_is_not_a_test_failure_by_itself(self):
        doc = sample(expected_title="换算工具", contains=["输入长度"], jsonld=True)
        del doc["pages"][0]["html"]
        self.check(doc, 3, missing=["title", "text", "index", "jsonld"])

    def test_first_attribute_wins_like_the_html_parser_in_a_browser(self):
        head = '<title>x</title><meta name=robots content="{}" CONTENT="{}"><p>正文</p>'
        self.check(sample(html=head.format("noindex", "index")), 1, failed=["index"])
        self.check(sample(html=head.format("index", "noindex")))
        self.check(sample(html='<title>x</title><link rel=canonical href=/wrong href=/tool>'
                          '<a href=/guide HREF=/wrong>指南</a>', canonical="self", links=["/guide"]),
                   1, failed=["canonical"])

    def test_canonical_must_precede_explicit_or_implied_body(self):
        title = "<title>工具</title>"
        link = '<link rel="canonical" href="/tool">'
        self.check(sample(html=title + link + "<p>正文</p>", canonical="self"))
        self.check(sample(html="<head>" + title + link + "</head><body>工具</body>", canonical="self"))
        self.check(sample(html="<head>" + title + "</head>" + link + "<body>工具</body>", canonical="self"))
        for body in ("<body>", "<main>说明</main>", "<img src=/x>", "已进入正文", "<svg></svg>"):
            with self.subTest(body=body):
                self.check(sample(html=title + body + link + "<p>正文</p>", canonical="self"), 1, failed=["canonical"])

    def test_alternate_annotations_cannot_satisfy_a_plain_canonical(self):
        for attr in ('hreflang="zh"', 'LANG="zh"', 'media="screen"', 'type="text/html"'):
            with self.subTest(attr=attr):
                doc = sample(html=f'<title>T</title><link rel=canonical {attr} href=/tool><p>正文</p>', canonical="self")
                doc["agents"] = ["Googlebot"]
                self.check(doc, 1, failed=["canonical"])
                doc["pages"][0]["headers"] = {"Link": '<https://example.test/tool>; rel="canonical"'}
                self.check(doc)

    def test_content_type_controls_whether_markup_is_html(self):
        markup = "<title>工具</title><a href=/guide>说明</a>"
        self.check(sample(html=markup, headers={"cOnTent-TyPe": "Text/HTML; charset=UTF-8"}, links=["/guide"]))
        for mime in ("text/plain; charset=utf-8", "application/json", ["text/html", "text/plain"]):
            with self.subTest(mime=mime):
                doc = sample(html=markup, headers={"Content-Type": mime}, links=["/guide"], contains=["说明"],
                             canonical="self", jsonld=True)
                self.check(doc, 1, failed=["content_type"],
                           missing=["index", "title", "links", "text", "canonical", "jsonld"])
        self.check(sample(html=markup, headers={"Content-Type": "application/xhtml+xml"}),
                   3, missing=["content_type", "index", "title"])

    def test_unavailable_markup_does_not_hide_http_conflicts(self):
        headers = {"Content-Type": "text/plain", "X-Robots-Tag": "noindex", "Link": "</other>; rel=canonical"}
        doc = sample(headers=headers, canonical="self", html="<title>T</title><link rel=canonical href=/tool>")
        self.check(doc, 1, failed=["content_type", "index", "canonical"], missing=["title"])

    def test_non_html_noindex_needs_http_evidence(self):
        doc = sample(expect="noindex", headers={"Content-Type": "application/pdf"},
                     html="<meta name=robots content=noindex>")
        self.check(doc, 1, failed=["index"])
        doc["pages"][0]["headers"]["X-Robots-Tag"] = "noindex"
        self.check(doc)

    def test_links_and_canonical_use_equivalent_http_urls(self):
        html = ('<title>工具</title><link rel=canonical href="https://EXAMPLE.TEST:443/tool">'
                '<a href="/帮助?词=示例&amp;lang=zh#位置">说明</a>')
        self.check(sample(html=html, canonical="self",
                          links=["/%e5%b8%ae%e5%8a%a9?%E8%AF%8D=%E7%A4%BA%E4%BE%8B&lang=zh"]))
        self.check(sample(html='<title>T</title><a href="/%E5%B8%AE%E5%8A%A9">说明</a>',
                          links=["/帮助"]))
        doc = sample(html='<title>T</title><link rel=canonical href="/帮助"><p>正文</p>', canonical="self",
                     path="/%E5%B8%AE%E5%8A%A9", in_sitemap=True)
        doc["sitemap"] = "<urlset><url><loc>https://EXAMPLE.TEST:443/%e5%b8%ae%e5%8a%a9</loc></url></urlset>"
        self.check(doc)
        self.check(sample(expect="redirect", status=308, location="/帮助",
                          headers={"Location": "https://example.test/%E5%B8%AE%E5%8A%A9"}))

    def test_url_comparison_preserves_significant_differences(self):
        for href in ("/A/B", "/a%2Fb", "/a/b/", "/a/b?x=1", "http://example.test/a/b",
                     "https://example.test:444/a/b", "https://elsewhere.test/a/b"):
            with self.subTest(href=href):
                self.check(sample(html=f'<title>x</title><a href="{href}">x</a>', links=["/a/b"]),
                           1, failed=["links"])

    def test_body_title_does_not_count_as_task_text_or_page_title(self):
        for opening in ("<body>", "<main>", "说明"):
            html = "<title>工具</title>" + opening + "<title>输入长度</title><p>请登录</p>"
            self.check(sample(html=html, expected_title="工具", contains=["输入长度"]), 1, failed=["text"])
            self.check(sample(html=html + "<label>输入<b>长度</b></label>", contains=["输入长度"]))

    def test_text_cannot_join_words_across_block_boundaries(self):
        for markup in ("<div>计算</div><div>结果</div>", "计算<br>结果", "计算<p>结果</p>"):
            with self.subTest(markup=markup):
                html = "<title>T</title>" + markup
                self.check(sample(html=html, contains=["计算结果"]), 1, failed=["text"])
                self.check(sample(html=html, contains=["计算 结果"]))
        self.check(sample(html="<title>T</title>计算<b>结果</b>", contains=["计算结果"]))

    def test_html_self_closing_syntax_does_not_end_raw_text(self):
        title = "<title>工具</title>"
        block = "<meta name=robots content=noindex>"
        task = "<link rel=canonical href=/tool><a href=/file>下载</a>"
        for tag in ("script", "style"):
            with self.subTest(tag=tag):
                start = title + f"<{tag}/>"
                end = f"</{tag}>"
                self.check(sample(expect="noindex", html=start + block), 1, failed=["index"])
                self.check(sample(expect="noindex", html=start + end + block))
                requirements = dict(canonical="self", contains=["下载"], links=["/file"],
                                    link_targets={"下载": "/file"})
                self.check(sample(html=start + task, **requirements), 1,
                           failed=["canonical", "text", "links", "link_target[1]"])
                self.check(sample(html=start + task + end + task, **requirements))
        self.check(sample(html=title + '<script type="application/ld+json"/>{}</script><p>正文</p>',
                          jsonld=True))
        self.check(sample(html='<title/>A &amp;amp; B</title><p>正文</p>', expected_title="A &amp; B"))

    def test_hidden_containers_need_real_end_tags(self):
        title = "<title>工具</title>"
        task = "<a href=/file>下载</a>"
        requirements = dict(contains=["下载"], links=["/file"], link_targets={"下载": "/file"})
        self.check(sample(html=title + "<div hidden/>" + task, **requirements), 1,
                   failed=["text", "links", "link_target[1]"])
        self.check(sample(html=title + "<div hidden/></div><img hidden/><br/><svg/>" + task,
                          **requirements))

    def test_optional_end_tags_restore_visibility_within_their_scope(self):
        for body in ("<p hidden>旧<p>新", "<p hidden>旧<div>新</div>",
                     "<section><p hidden>旧</section>新",
                     "<ul><li aria-hidden=true>旧<li>新</ul>",
                     "<dl><dt hidden>旧<dd>新</dl>",
                     "<table><tr><th hidden>旧<td>新</table>",
                     "<table><tr hidden><td>旧<tr><td>新</table>",
                     "<table><thead hidden><tr><th>旧<tbody><tr><td>新</table>",
                     "<select><option hidden>旧<option>新</select>",
                     "<select><optgroup hidden><option>旧<optgroup><option>新</select>"):
            with self.subTest(body=body):
                self.check(sample(html="<title>T</title>" + body, contains=["新"]))
                self.check(sample(html="<title>T</title>" + body, contains=["旧"]), 1, failed=["text"])
        nested = "<ul><li hidden>旧<ul><li>仍隐藏</ul><li>新</ul>"
        self.check(sample(html="<title>T</title>" + nested, contains=["仍隐藏"]), 1, failed=["text"])

    def test_aria_hidden_does_not_disable_clickable_links(self):
        title = "<title>T</title><p>正文</p>"
        requirements = dict(links=["/file"], link_targets={"下载": "/file"})
        for link in ('<a aria-hidden=true href="/file">下载</a>',
                     '<div aria-hidden=true><a href="/file">下载<i aria-hidden=true>↗</i></a></div>',
                     '<a href="/file"><span aria-hidden=true>下载</span></a>'):
            with self.subTest(link=link):
                self.check(sample(html=title + link, **requirements))
                duplicate = '<a href="/file">下载</a>' + link.replace("/file", "/wrong")
                self.check(sample(html=title + duplicate, **requirements), 1, failed=["link_target[1]"])
                self.check(sample(html=title + link, contains=["下载"]), 1, failed=["text"])
        self.check(sample(html=title + '<a href="/file">下载<i aria-hidden=true>↗</i></a>'
                          '<div hidden><a href="/wrong">下载</a></div>', **requirements))

    def test_ignored_content_does_not_hide_host_fragment_ids(self):
        for tag in ("textarea", "iframe", "svg", "template", "noscript", "noembed", "noframes"):
            with self.subTest(tag=tag):
                doc = seo.Document(f'<{tag} id="field"><a id="fake" href="/fake">旧</a></{tag}>'
                                   '<a href="#field">跳转</a>')
                self.assertEqual(doc.ids, {"field"})
                self.assertEqual(doc.links, ["#field"])
                self.assertEqual(doc.anchors, [("跳转", "#field")])

    def test_sitemap_entries_have_exactly_one_direct_page_location(self):
        doc = sample(expect="noindex", headers={"X-Robots-Tag": "noindex"}, in_sitemap=False)
        xml = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="urn:image">'
               '<url>{}</url></urlset>')
        guide = '<loc>https://example.test/guide</loc>'
        image = '<image:image><image:loc>https://example.test/img</image:loc></image:image>'
        doc["sitemap"] = xml.format(guide + image)
        self.check(doc)
        for entry in ("", image, "<loc> </loc>", "<loc>/guide</loc>", guide + guide,
                      "<loc>https://example.test/a b</loc>", "<loc>https://example.test/%ZZ</loc>",
                      guide + "<loc>https://example.test/tool</loc>", "<loc>https://example.test/<b/></loc>"):
            with self.subTest(entry=entry):
                doc["sitemap"] = xml.format(entry)
                rows = self.check(doc, 1, failed=["sitemap"], missing=["sitemap"])
                self.assertEqual([(r["sample"], r["status"]) for r in rows if r["check"] == "sitemap"],
                                 [(0, "FAIL"), (1, "NOT_RUN")])

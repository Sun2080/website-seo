"""Adversarial checks with synthetic URLs only. Never follows a URL."""
import json
import unittest

from test_seo import run, sample


class Consistency(unittest.TestCase):
    def check(self, plan, code=0, *, failed=(), gaps=()):
        status, data, err = run(plan)
        self.assertEqual(status, code, err + data[:1500])
        if status != 2:
            rows = json.loads(data)["checks"]
            for state, keys in (("FAIL", failed), ("NOT_RUN", gaps)):
                self.assertEqual({row["check"] for row in rows if row["status"] == state}, set(keys), rows)
            return rows

    def test_browser_resolved_targets(self):
        # Checked with Chrome document.links on a synthetic page.
        for href, wanted, different in [
            ("///guide.test", "https://guide.test/", "/guide.test"),
            ("a//b", "/a//b", "/a/b"),
            ("?", "/tool?", "/tool?session=1"),
            ("/x/%2e%2E/real", "/real", "/x/real"),
            ("?x=1#part", "/tool?x=1#part", "/tool?session=1#part"),
            ("../guide", "/guide", "/guide/"),
            ("#", "/tool?session=1#", "/tool?session=1"),
            ("##part", "/tool?session=1##part", "/tool?session=1#%23part"),
            ("/guide[]", "/guide[]", "/guide%5B%5D"),
            ("?tag[]=a", "/tool?tag[]=a", "/tool?tag%5B%5D=a"),
            ("?name='", "/tool?name=%27", "/tool?name=%2527"),
            ("/guide\u3000", "/guide%E3%80%80", "/guide"),
            ("//[2001:0db8::1]", "https://[2001:db8::1]/", "https://[2001:db8::2]/"),
        ]:
            with self.subTest(href=href):
                plan = sample(path="/tool?session=1", html=f'<title>X</title><a href="{href}">去</a>',
                              link_targets={"去": wanted})
                self.check(plan)
                plan["pages"][0]["link_targets"]["去"] = different
                self.check(plan, 1, failed=["link_target[1]"])
        self.check(sample(html='<title>T</title><link rel=canonical href="///guide.test"><p>正文</p>',
                          canonical="/guide.test"), 1, failed=["canonical"])
        self.check(sample(status=301, expect="redirect", location="/guide.test",
                          headers={"Location": "///guide.test"}), 1, failed=["location"])

    def test_distinct_request_keys_and_ambiguous_hosts(self):
        plan = sample(path="/?q='")
        plan["pages"].append(dict(plan["pages"][0], path="/?q=%27"))
        self.check(plan, 2)
        plan["pages"][0]["path"] = "/?q=[]"
        plan["pages"][1]["path"] = "/?q=%5B%5D"
        self.check(plan)
        for host in ["1.123", "0x7f.0.0.1", "user:password@example.test"]:
            self.check(dict(sample(), origin="https://" + host), 2)

    def test_headers_with_quoted_parameters_and_context(self):
        source = '<title>T</title><p>Hello</p>'
        for value in ('</tool>; title="sample; rel=canonical "; rel=preload',
                      '</tool>; rel=canonical; anchor="/else"'):
            self.check(sample(html=source, canonical="self", headers={"Link": value}), 1, failed=["canonical"])
        self.check(sample(html=source, canonical="self", headers={
            "Link": r'</a>; title="\"a, ; rel=canonical "; rel=preload, </tool>; rel="canonical"'}))
        self.check(sample(html=source, canonical="self", headers={
            "Link": '</tool>; rel=canonical, </else>; title="; rel=preload "; rel=canonical'}),
            1, failed=["canonical"])
        self.check(sample(html=source, canonical="self", headers={
            "Link": '</tool>; title="not closed; rel=canonical'}), 3, gaps=["canonical"])

    def test_cross_page_redirects(self):
        def move(old, new):
            return dict(path=old, expect="redirect", status=301, location=new, headers={"Location": new})
        for pages in ([move("/a", "/a")], [move("/a", "/b"), move("/b", "/a")],
                      [move("/a", "/b"), move("/b", "/gone"), dict(path="/gone", expect="gone", status=410)]):
            self.check(dict(sample(), pages=pages), 1, failed=["redirect_chain"])
        landing = sample(path="/new", html="<title>New</title><p>Hello</p>")["pages"][0]
        self.check(dict(sample(), pages=[move("/a", "/b"), move("/b", "/new"), landing]))
        # No automatic follow when the final page is outside the plan.
        self.check(dict(sample(), pages=[move("/a", "/else")]))
        partial = dict(sample(), pages=[move("/a", "/b"), move("/b", "/else")])
        rows = self.check(partial)
        self.assertFalse(any(c["check"] == "redirect_chain" for c in rows))
        self.assertEqual(json.loads(run(partial)[1])["coverage"]["assessed_pages"]["location"], 2)
        partial["pages"].append(dict(landing, path="/else"))
        rows = self.check(partial)
        self.assertEqual(sum(c["check"] == "redirect_chain" for c in rows), 2)

    def test_known_canonical_contradictions(self):
        source = '<title>Alias</title><link rel=canonical href="/target"><p>Alias</p>'
        for page in (dict(path="/target", expect="gone", status=410),
                     dict(path="/target", expect="protected", status=403),
                     dict(path="/target", expect="noindex", status=200, headers={"X-Robots-Tag": "noindex"}),
                     dict(path="/target", expect="redirect", status=308, location="/new", headers={"Location": "/new"})):
            plan = sample(html=source, canonical="/target")
            plan["pages"].append(page)
            self.check(plan, 1, failed=["canonical_target"])
        body = '<title>Real</title><link rel=canonical href="/target"><p>Real</p>'
        plan = sample(html=source)
        plan["pages"].append(sample(path="/target", html=body)["pages"][0])
        self.check(plan)
        plan["pages"][1]["html"] = body.replace("/target", "/tool")
        self.check(plan, 1, failed=["canonical_target"])

    def test_sitemap_compared_to_observed_canonical(self):
        plan = sample(html='<title>T</title><link rel=canonical href="/other"><p>Alias</p>')
        plan["sitemap"] = "<urlset><url><loc>https://example.test/tool</loc></url></urlset>"
        for specified in [False, True]:
            if specified:
                plan["pages"][0]["in_sitemap"] = True
            self.check(plan, 1, failed=["sitemap"])
        plan["pages"][0]["html"] = plan["pages"][0]["html"].replace("/other", "/tool")
        self.check(plan)
        plan["pages"][0]["headers"]["Link"] = "</else>; rel=canonical"
        self.check(plan, 1, failed=["canonical", "sitemap"])

    def test_missing_or_misnested_urlset_does_not_clear_private_url(self):
        doc = sample(expect="gone", status=410, in_sitemap=False)
        ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        for malformed in ("<urlset/>", "<html/>", "<urlset><loc>https://example.test/tool</loc></urlset>",
                          f'<urlset {ns}><url xmlns=""><loc>https://example.test/tool</loc></url></urlset>',
                          "<urlset><url><loc>https://example.test/tool#part</loc></url></urlset>"):
            self.check(dict(doc, sitemap=malformed), 1, failed=["sitemap"], gaps=["sitemap"])
        good = f'<urlset {ns}><url><loc>https://example.test/public</loc></url></urlset>'
        self.check(dict(doc, sitemap=good))
        self.check(dict(doc, sitemap="<sitemapindex/>"), 3, gaps=["sitemap"])

    def test_map_source_deduplication_and_observed_error_target(self):
        def xml(*locs):
            return "<urlset>" + "".join(f"<url><loc>{v}</loc></url>" for v in locs) + "</urlset>"
        private = sample(expect="protected", status=403, in_sitemap=False)
        other = "https://elsewhere.test/"
        public = "https://example.test/"
        self.check(dict(private, sitemap=xml(other)), 3, gaps=["sitemap"])
        self.check(dict(private, sitemap=xml(other, public + "tool")), 1, failed=["sitemap"], gaps=["sitemap"])
        self.check(dict(private, sitemap=xml(public, "https://EXAMPLE.test:443/")), 1, failed=["sitemap_unique"])
        self.check(dict(private, sitemap=xml(public, public + "else")))
        self.check(dict(sample(status=404), sitemap=xml(public+"tool")), 1, failed=["status", "sitemap"])

    def test_encoded_paths_for_chinese_sites(self):
        doc = sample(path="/%E5%B7%A5%e5%85%b7", html="<title>工具</title><p>计算结果</p>")
        self.check(doc)
        for blocked in ("/工具", "/%e5%b7%a5", "/"):
            self.check(dict(doc, robots=f"User-agent: *\nDisallow: {blocked}"), 1, failed=["robots"])
        disallow = "User-agent: *\nDisallow: /工具\nAllow: /%E5%B7%A5%E5%85%B7"
        self.check(dict(doc, robots=disallow))
        self.check(dict(doc, robots="User-agent: *\nDisallow: /*?"), 3, gaps=["robots"])

    def test_source_evidence_and_non_actionable_duplicate(self):
        title = "<title>下载</title>"
        self.check(sample(html=title), 3, gaps=["body_text"])
        self.check(sample(html=title+"<span hidden>下载</span><p>请稍候</p>", contains=["下载"]), 1, failed=["text"])
        self.check(sample(html=title+"<span aria-hidden=true>下载</span><p>请稍候</p>", contains=["下载"]),
                   1, failed=["text"])
        # Chrome innerText excludes fallback HTML and editable values.
        for tag in ("iframe", "textarea", "noembed", "noframes"):
            placeholder = f'<{tag}>下载<a href="/demo">购买</a></{tag}>'
            self.check(sample(html=title+placeholder, contains=["下载"], links=["/demo"]), 1, failed=["text", "links"])
            self.check(sample(html=title+placeholder+"<p>下载</p>", contains=["下载"]))
        self.check(sample(html=title+"<span hidden>下载</span><p>下载</p>", contains=["下载"]))
        self.check(sample(html=title+'<a>下<b>载</b></a><a href="/real">下载</a>',
                          link_targets={"下载": "/real"}), 1, failed=["link_target[1]"])

    def test_optional_synthetic_leak_marker(self):
        page = sample(status=403, expect="protected", forbidden=["SYNTHETIC_CANARY"], html="Access denied")
        self.check(page)
        page["pages"][0]["html"] = "denied <!--SYNTHETIC_CANARY-->"
        rows = self.check(page, 1, failed=["forbidden"])
        self.assertNotIn("SYNTHETIC_CANARY", str(rows))
        del page["pages"][0]["html"]
        self.check(page, 3, gaps=["forbidden"])
        page["pages"][0]["forbidden"] = [""]
        self.check(page, 2)

    def test_googlebot_large_source_requires_separate_verification(self):
        body = "<title>工具</title><!--" + "字"*710000 + "--><p>换算</p>"
        doc = sample(html=body, contains=["换算"])
        self.check(dict(doc, agents=["Bingbot", "Baiduspider"]))
        self.check(dict(doc, agents=["Googlebot"]), 3, gaps=["googlebot_size"])
        doc["pages"][0]["html"] = "<title>工具</title><p>换算</p>"
        self.check(dict(doc, agents=["Googlebot"]))

    def test_anchor_empty_is_same_context_but_missing_value_is_unknown(self):
        head = '</tool>; rel=canonical, </other>; rel=canonical; anchor'
        for suffix, code in [('=""', 1), ('="/tool"', 1), ('="/else"', 0), ('', 3)]:
            with self.subTest(suffix=suffix):
                plan = sample(canonical="self", headers={"Link": head + suffix})
                rc, raw, err = run(plan)
                self.assertEqual(rc, code, err + raw)
                verdict = next(c for c in json.loads(raw)["checks"] if c["check"] == "canonical")
                self.assertEqual(verdict["status"], {0: "PASS", 1: "FAIL", 3: "NOT_RUN"}[code])

    def test_canonical_target_missing_evidence_cannot_discharge_failure(self):
        import tempfile
        from pathlib import Path
        plan = sample(html='<title>Alias</title><link rel=canonical href="/target"><p>Alias</p>')
        target = dict(path="/target", expect="indexable", status=200,
                      html="<title>Real</title><p>Real</p>", headers={"X-Robots-Tag": "noindex"})
        plan["pages"].append(target)
        first, raw, err = run(plan)
        self.assertEqual(first, 1, err + raw)
        with tempfile.TemporaryDirectory() as tmp:
            baseline = Path(tmp) / "before.json"
            baseline.write_text(raw, encoding="utf-8")
            for headers, html in ((None, None), ({}, None), (None, target["html"]),
                                  ({"Link": "malformed"}, target["html"]),
                                  ({"Link": "</target>; rel=canonical"}, target["html"])):
                current = dict(path="/target", expect="indexable", status=200)
                if headers is not None:
                    current["headers"] = headers
                if html is not None:
                    current["html"] = html
                plan["pages"][1] = current
                code, raw, err = run(plan, "--baseline", str(baseline))
                good = headers == {"Link": "</target>; rel=canonical"}
                self.assertEqual(code, 0 if good else 3, err + raw)
                result = json.loads(raw)
                group = "resolved" if good else "unverified"
                self.assertIn("canonical_target", [i["check"] for i in result["comparison"][group]])
                baseline.write_text(raw, encoding="utf-8")

    def test_robot_query_key_and_literal_path_are_distinct(self):
        for rule in ["/tool?a=%27", "/tool?a='"]:
            for path in ["/tool?a='", "/tool?a=%27"]:
                self.check(dict(sample(path=path), robots="User-agent: *\nDisallow: " + rule),
                           1, failed=["robots"])
        self.check(dict(sample(path="/tool'"), robots="User-agent: *\nDisallow: /tool%27"))
        from unittest.mock import patch
        with patch("check_seo.fetch", side_effect=AssertionError("unexpected request")):
            bad = dict(origin="https://example.test", pages=[dict(path="/tool?a='", expect="indexable")])
            self.assertEqual(run(bad, "--local", "http://127.0.0.1:8123")[0], 2)

    def test_googlebot_robots_byte_limit_is_engine_specific(self):
        start = "User-agent: *\nDisallow: /\n#"
        allow = "\nAllow: /tool\n"
        padding = 500 * 1024 - len(start) - len(allow)
        exact = start + "字" * (padding // 3) + "-" * (padding % 3) + allow
        self.assertEqual(len(exact.encode()), 500 * 1024)
        plan = dict(sample(), agents=["Googlebot", "Bingbot"])
        self.check(dict(plan, robots=exact))
        self.check(dict(plan, robots=exact + "# ignored"))
        over = exact[:-len(allow)] + "-" * len(allow) + allow
        rows = self.check(dict(plan, robots=over), 1, failed=["robots"])
        self.assertEqual([(r["agent"], r["status"]) for r in rows if r["check"] == "robots"],
                         [("googlebot", "FAIL"), ("bingbot", "PASS")])
        self.check(dict(plan, agents=["Googlebot"], robots=exact[:-1] + "/private\n"), 3, gaps=["robots"])

    def test_urlset_protocol_capacity(self):
        def xml(count):
            return "<urlset>" + "".join(f"<url><loc>https://example.test/{n}</loc></url>"
                                      for n in range(count)) + "</urlset>"
        plan = sample(path="/0", in_sitemap=True)
        self.check(dict(plan, sitemap=xml(50_000)))
        self.check(dict(plan, sitemap=xml(50_001)), 1, failed=["sitemap"], gaps=["sitemap"])

    def test_conflicting_target_cannot_be_confirmed(self):
        plan = sample(html='<title>A</title><link rel=canonical href="/target"><p>A</p>')
        target = sample(path="/target", html='<title>T</title><link rel=canonical href="/target"><p>T</p>')["pages"][0]
        plan["pages"].append(target)
        self.check(plan)
        target["headers"]["Link"] = "</other>; rel=canonical"
        self.check(plan, 1, failed=["canonical", "canonical_target"])

    def test_urlset_counts_bytes_before_parsing(self):
        from unittest.mock import patch
        import seo_crawl
        xml = '<urlset><url><loc>https://example.test/测试</loc></url></urlset>'
        plan = dict(sample(in_sitemap=False), sitemap=xml)
        with patch.object(seo_crawl, "SITEMAP_BYTES", len(xml.encode())):
            self.check(plan)
            self.check(dict(plan, sitemap=xml + " "), 1, failed=["sitemap"], gaps=["sitemap"])

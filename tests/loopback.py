"""Optional end-to-end check. Only the ephemeral fixture on 127.0.0.1 is used."""
import json
import subprocess
import sys
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/website-seo"


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.requests.append(self.path)
        status, headers, body = self.server.samples.get(self.path, (404, [], ""))
        self.send_response(status)
        for name, value in headers:
            self.send_header(name, value)
        data = body.encode()
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class LocalTest(unittest.TestCase):
    def test_real_http_local(self):
        text = (SKILL / "references/local-check.md").read_text("utf-8")
        plan = json.loads(text.split("```json\n")[2].split("```", 1)[0])
        plan["pages"][0]["link_targets"] = {"说明": "/guide", "查询": "https://service.example/status/"}
        plan["pages"].append({"path": "/old", "expect": "redirect", "location": "/new"})
        plan["pages"].append({"path": "/protected", "expect": "protected", "forbidden": ["SYNTH_CANARY"]})
        home_headers = []
        with HTTPServer(("127.0.0.1", 0), Fixture) as server:
            server.samples = {
                "/robots.txt": (200, [], "User-agent: *\nAllow: /"),
                "/sitemap.xml": (200, [], "<urlset><url><loc>https://example.test/</loc></url></urlset>"),
                "/": (200, home_headers, "<title>工具</title><link rel=canonical href=/><a href=/guide>说明</a>"
                      "<a href='https://service.example/status/'>查询</a>"),
                "/preview": (200, [("Content-Type", "text/html"), ("X-Robots-Tag", "noindex")], "<title>预览</title>"),
                "/protected": (403, [], "access denied"),
                "/old": (301, [("Location", "/new")], ""),
            }
            thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            try:
                for expected, mime, directives, private in (
                    (0, "text/html; charset=UTF-8", [], "denied"),
                    (1, "text/html", [], "denied <!--SYNTH_CANARY-->"),
                    (1, "text/html", [("X-Robots-Tag", "noimageindex"), ("X-ROBOTS-TAG", "bingbot: noindex")], "denied"),
                    (1, "text/plain", [], "denied"),
                    (3, None, [], "denied"),
                    (3, "text/html; charset=GBK", [], "denied"),
                    (3, "text/html", [("Content-Encoding", "gzip")], "denied"),
                ):
                    server.requests = []
                    server.samples["/protected"] = (403, [], private)
                    home_headers[:] = [("Content-Type", mime)] if mime else []
                    home_headers.extend(directives)
                    result = subprocess.run(
                        [sys.executable, "-B", str(SKILL / "scripts/check_seo.py"), "-", "--json",
                         "--local", f"http://127.0.0.1:{server.server_port}"],
                        input=json.dumps(plan).encode(), capture_output=True, timeout=10,
                    )
                    self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
                    checks = json.loads(result.stdout)["checks"]
                    failures = [(c["sample"], c["check"], c["agent"]) for c in checks if c["status"] != "PASS"]
                    self.assertNotIn(b"SYNTH_CANARY", result.stdout + result.stderr)
                    if "SYNTH_CANARY" in private:
                        self.assertEqual(failures, [(4, "forbidden", None)])
                    elif "GBK" in (mime or "") or ("Content-Encoding", "gzip") in directives:
                        self.assertIn((1, "title", None), failures)
                        self.assertTrue(all(c["status"] == "NOT_RUN" and c["sample"] == 1
                                            for c in checks if c["status"] != "PASS"))
                    elif mime in ("text/plain", None):
                        home = [c for c in checks if c["sample"] == 1]
                        self.assertEqual([c["status"] for c in home if c["check"] == "content_type"],
                                         ["FAIL" if mime else "NOT_RUN"])
                        self.assertEqual({c["check"] for c in home if c["status"] == "PASS"},
                                         {"robots", "status", "sitemap"})
                        self.assertEqual({c["check"] for c in home if c["status"] == "NOT_RUN" and
                                          c["check"] != "content_type"}, {"title", "canonical", "links", "index",
                                                                          "link_target[1]", "link_target[2]"})
                        self.assertFalse(any(sample != 1 for sample, _, _ in failures))
                    else:
                        self.assertEqual(sum(c["check"].startswith("link_target[") and c["status"] == "PASS"
                                             for c in checks), 2)
                        self.assertEqual(failures, [(1, "index", "bingbot"), (1, "sitemap", None)] if expected else [])
                    self.assertCountEqual(server.requests, ["/", "/preview", "/old", "/protected", "/robots.txt", "/sitemap.xml"])
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()

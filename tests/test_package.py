"""Ensure a copied Skill can resolve its own resources and run its example."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/website-seo"


def local_links(doc):
    for ref in re.findall(r"\[[^\]\n]+\]\(([^)\n]+)\)", doc.read_text("utf-8")):
        target = urlsplit(ref)
        if target.path and not target.scheme:
            yield (doc.parent / unquote(target.path)).resolve()


class Distribution(unittest.TestCase):
    def test_local_references(self):
        for doc in ROOT.glob("*.md"):
            for path in local_links(doc):
                self.assertTrue(path.is_relative_to(ROOT) and path.is_file(), f"{doc} -> {path}")

        visited = set()
        pending = [SKILL / "SKILL.md"]
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            self.assertTrue(path.is_relative_to(SKILL) and path.is_file(), str(path))
            visited.add(path)
            if path.suffix == ".md":
                pending.extend(local_links(path))
        resources = {p for p in SKILL.rglob("*") if p.suffix in (".md", ".py")}
        self.assertEqual(visited, resources)

    def test_release_versions_and_gate_numbers_match_the_entry(self):
        title = (SKILL / "SKILL.md").read_text("utf-8")
        version = re.search(r"^# .*?v(\d+(?:\.\d+)+)\b", title, re.M)[1]
        for name in ("README.md", "playbook.md", "website.md", "seo.md"):
            self.assertRegex((ROOT / name).read_text("utf-8"), r"(?m)^(?:# Website SEO · |版本 )"
                             + re.escape(version) + r"\b", name)
        for name in ("acceptance.md", "feedback.md", "search-engines.md"):
            heading = (SKILL / "references" / name).read_text("utf-8").splitlines()[0]
            self.assertTrue(heading.endswith("· " + version), name)
        gates = re.findall(r"^\| (G\d{2}) ", (SKILL / "references/acceptance.md").read_text("utf-8"), re.M)
        self.assertEqual(gates, [f"G{i:02}" for i in range(1, 15)])
        self.assertIn(gates[0] + "～" + gates[-1], title)

    def test_documented_installation(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        tree = readme.split("```text\nwebsite-seo/\n", 1)[1].split("```", 1)[0]
        manifest = set()
        for line in tree.splitlines():
            name = line.split()[-1]
            if name.endswith("/"):
                directory = name
            else:
                manifest.add(name if line.startswith(("├", "└")) else directory + name)
        files = {p.relative_to(SKILL).as_posix() for p in SKILL.rglob("*") if p.suffix in (".md", ".py")}
        self.assertEqual(manifest, files)
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "standalone skill"
            for name in files:
                (copy / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SKILL / name, copy / name)
            doc = (copy / "references/local-check.md").read_text("utf-8")
            data = doc.split("```json\n", 1)[1].split("```", 1)[0]
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(copy / "scripts/check_seo.py"), "-", "--json"],
                input=data.encode(), cwd=folder, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
            checks = json.loads(result.stdout)["checks"]
            self.assertEqual({c["agent"] for c in checks if c["check"] == "index"},
                             {agent.lower() for agent in json.loads(data)["agents"]})
            self.assertTrue(any(c["check"] == "link_target[1]" for c in checks))

            static = (copy / "references/static-check.md").read_text("utf-8")
            rules = static.split("```json\n", 1)[1].split("```", 1)[0]
            dist = Path(folder) / "dist"
            (dist / "help").mkdir(parents=True)
            (dist / "admin.html").write_text("excluded")
            meta = '<meta name=robots content=noindex>'
            (dist / "help/index.html").write_text(meta + '<title>使用帮助</title><h1 id=start>帮助</h1>', "utf-8")
            home = (meta + '<title>首页</title><h1>选择任务</h1><a href="/help/#start">查看帮助</a>'
                    '<a href="https://service.example/status/">查询进度</a><a href="/login">登录</a>')
            (dist / "index.html").write_text(home, "utf-8")
            command = [sys.executable, "-I", str(copy / "scripts/check_seo.py"),
                       "--static", str(dist), "-", "--json"]
            def scan(*options):
                return subprocess.run([*command, *options], input=rules.encode(), cwd=folder,
                                      capture_output=True, timeout=10)
            first = scan()
            self.assertEqual(first.returncode, 0, first.stderr or first.stdout)
            self.assertEqual(json.loads(first.stdout)["pages"], 2)
            self.assertIn("v" + json.loads(first.stdout)["version"], (copy / "SKILL.md").read_text("utf-8"))
            baseline = Path(folder) / "before.json"
            baseline.write_bytes(first.stdout)
            (dist / "index.html").write_text(home.replace("status/", "other/"), "utf-8")
            second = scan("--baseline", str(baseline))
            self.assertEqual(second.returncode, 1, second.stderr or second.stdout)
            new, = json.loads(second.stdout)["comparison"]["new"]
            self.assertEqual(new["check"], "link_target[2]")
            self.assertFalse(list(copy.rglob("*.pyc")))

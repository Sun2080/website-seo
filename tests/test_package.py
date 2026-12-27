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

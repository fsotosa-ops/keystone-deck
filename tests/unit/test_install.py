"""Tests for scripts/install.py (Codex and Cursor). Run: python3 -m unittest discover tests/unit"""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT / "scripts" / "install.py"
DIRS = {"codex": ".agents/skills", "cursor": ".cursor/skills"}
SKILLS = {"narrative-arc", "evidence-ledger", "visual-grammar", "brand-kit", "render-review",
          "stage-deck", "pptx-export", "narrated-video"}
EXPLICIT = {"keystone-new", "keystone-brand", "keystone-review", "deck-critic"}


def run(*args):
    return subprocess.run([sys.executable, str(INSTALL), *args], capture_output=True, text=True)


def front(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return dict(l.split(":", 1) for l in m.group(1).splitlines() if ":" in l) if m else {}


class Install(unittest.TestCase):
    def test_each_target(self):
        for target, sub in DIRS.items():
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                r = run("--target", target, "--project", tmp)
                self.assertEqual(r.returncode, 0, r.stderr)
                skills = Path(tmp) / sub
                names = {d.name for d in skills.iterdir()}
                self.assertEqual(names, SKILLS | EXPLICIT)

                for f in skills.rglob("*"):
                    if f.is_file() and f.suffix in {".md", ".yaml"}:
                        text = f.read_text(encoding="utf-8")
                        self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", text, f)
                        self.assertNotIn("$ARGUMENTS", text, f)
                        self.assertNotIn("`deck-critic` agent", text, f)   # subagents are Claude Code only

                for d in skills.iterdir():
                    meta = front((d / "SKILL.md").read_text(encoding="utf-8"))
                    self.assertEqual(meta.get("name", "").strip(), d.name)   # name matches folder
                    self.assertTrue(meta.get("description", "").strip())

                # Paths point at real scripts in this clone.
                new = (skills / "keystone-new" / "SKILL.md").read_text(encoding="utf-8")
                core = (ROOT / "plugins" / "keystone" / "scripts" / "keystone.py").as_posix()
                self.assertIn(core, new)
                for p in re.findall(r'"([^"]+/scripts/[a-z_]+\.py)"', new):
                    self.assertTrue(Path(p).exists(), p)
                self.assertTrue((skills / "narrative-arc" / "references" / "pitch.md").exists())

                # Commands and the critic run only when called by name.
                for n in EXPLICIT:
                    md = (skills / n / "SKILL.md").read_text(encoding="utf-8")
                    yaml = skills / n / "agents" / "openai.yaml"
                    if target == "cursor":
                        self.assertIn("disable-model-invocation: true", md)
                        self.assertFalse(yaml.exists())
                    else:
                        self.assertNotIn("disable-model-invocation", md)
                        self.assertIn("allow_implicit_invocation: false", yaml.read_text(encoding="utf-8"))

                r = run("--target", target, "--project", tmp, "--uninstall")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(list(skills.iterdir()), [])

    def test_engine_alone_brings_the_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = run("--target", "codex", "--project", tmp, "--plugins", "keystone-pptx")
            self.assertEqual(r.returncode, 0, r.stderr)
            names = {d.name for d in (Path(tmp) / DIRS["codex"]).iterdir()}
            self.assertIn("pptx-export", names)
            self.assertIn("narrative-arc", names)
            self.assertNotIn("stage-deck", names)

    def test_reinstall_replaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run("--target", "cursor", "--project", tmp).returncode, 0)
            stale = Path(tmp) / DIRS["cursor"] / "brand-kit" / "stale.txt"
            stale.write_text("x")
            self.assertEqual(run("--target", "cursor", "--project", tmp).returncode, 0)
            self.assertFalse(stale.exists())

    def test_claude_plugins_untouched(self):
        # The plugins keep the Claude Code placeholder; only installed copies are rewritten.
        md = (ROOT / "plugins" / "keystone" / "commands" / "new.md").read_text(encoding="utf-8")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}", md)


if __name__ == "__main__":
    unittest.main()

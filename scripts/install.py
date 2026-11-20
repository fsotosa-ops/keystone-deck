#!/usr/bin/env python3
"""Install the keystone-deck skills for OpenAI Codex or Cursor (Python stdlib only).

Claude Code loads the plugins from the marketplace and needs nothing from this script.
Codex and Cursor load Agent Skills (a folder with a SKILL.md) from fixed directories:

  target   --project DIR               --user
  codex    DIR/.agents/skills          ~/.agents/skills
  cursor   DIR/.cursor/skills          ~/.cursor/skills

What it does:
  - copies every skill of the chosen plugins into that directory;
  - turns the core commands (new, brand, review) into skills that run only when
    called by name: /keystone-new, /keystone-brand, /keystone-review in Cursor,
    $keystone-new … in Codex;
  - turns the deck-critic agent into a skill of the same kind;
  - rewrites ${CLAUDE_PLUGIN_ROOT} to the absolute path of each plugin in this clone,
    so the scripts run from where the repository lives. Keep the clone; if you move
    it, run the installer again.

Usage:
  python3 scripts/install.py --target codex --user
  python3 scripts/install.py --target cursor --project path/to/repo
  python3 scripts/install.py --target cursor --project . --uninstall
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGINS_DIR = ROOT / "plugins"
PLUGINS = ["keystone", "keystone-html", "keystone-pptx", "keystone-video"]
PLACEHOLDER = "${CLAUDE_PLUGIN_ROOT}"
TARGETS = {"codex": ".agents/skills", "cursor": ".cursor/skills"}


def frontmatter(text: str) -> tuple[dict, str]:
    """Split a Markdown file into its flat YAML front matter (key: value) and body."""
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            meta[k.strip()] = v
    return meta, text[m.end():]


def quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def portable(text: str, plugin_root: Path) -> str:
    """Make Claude Code wording work in another agent."""
    text = text.replace(PLACEHOLDER, plugin_root.as_posix())
    # Subagents are Claude Code only: the critic becomes a skill, run in a fresh chat.
    text = re.sub(r"([Dd])ispatch the `deck-critic` agent",
                  lambda m: ("R" if m.group(1) == "D" else "r") + "un the `deck-critic` skill in a new chat",
                  text)
    return text


def write_skill(dest: Path, name: str, description: str, body: str, target: str, explicit_only: bool) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    head = [f"name: {name}", f"description: {quote(description)}"]
    if explicit_only and target == "cursor":
        head.append("disable-model-invocation: true")
    (dest / "SKILL.md").write_text("---\n" + "\n".join(head) + "\n---\n" + body, encoding="utf-8")
    if explicit_only and target == "codex":
        (dest / "agents").mkdir(exist_ok=True)
        (dest / "agents" / "openai.yaml").write_text(
            "policy:\n  allow_implicit_invocation: false\n", encoding="utf-8")


def plan(plugins: list[str]) -> list[tuple[str, str, Path]]:
    """(installed skill name, kind, source) for every skill the chosen plugins provide."""
    out = []
    for p in plugins:
        base = PLUGINS_DIR / p
        for s in sorted((base / "skills").glob("*/SKILL.md")):
            out.append((s.parent.name, "skill", s.parent))
        for c in sorted((base / "commands").glob("*.md")) if (base / "commands").is_dir() else []:
            out.append((f"{p}-{c.stem}", "command", c))
        for a in sorted((base / "agents").glob("*.md")) if (base / "agents").is_dir() else []:
            out.append((a.stem, "agent", a))
    return out


def install(target: str, dest_root: Path, plugins: list[str]) -> list[Path]:
    skills_dir = dest_root / TARGETS[target]
    skills_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, kind, src in plan(plugins):
        plugin_root = src.parents[2] if kind == "skill" else src.parents[1]
        dest = skills_dir / name
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)
        if kind == "skill":
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            for f in dest.rglob("*.md"):
                f.write_text(portable(f.read_text(encoding="utf-8"), plugin_root), encoding="utf-8")
        else:
            meta, body = frontmatter(src.read_text(encoding="utf-8"))
            desc = meta.get("description", name)
            if kind == "command":
                hint = meta.get("argument-hint")
                body = body.replace("`$ARGUMENTS`", "the arguments the user gave with the request")
                body = body.replace("$ARGUMENTS", "the arguments the user gave with the request")
                if hint:
                    body = f"Arguments: `{hint}`\n\n" + body.lstrip("\n")
                desc += f". Run only when the user calls {name} by name."
            else:
                body = ("Use only when the user asks for an independent review. Run it in a new chat, "
                        "read files only, and edit nothing.\n\n" + body.lstrip("\n"))
            write_skill(dest, name, desc, portable(body, plugin_root), target, explicit_only=True)
        written.append(dest)
    return written


def uninstall(target: str, dest_root: Path, plugins: list[str]) -> list[Path]:
    skills_dir = dest_root / TARGETS[target]
    removed = []
    for name, _, _ in plan(plugins):
        d = skills_dir / name
        if d.is_symlink() or d.is_file():
            d.unlink(); removed.append(d)
        elif d.is_dir():
            shutil.rmtree(d); removed.append(d)
    return removed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Install the keystone-deck skills for Codex or Cursor.")
    ap.add_argument("--target", required=True, choices=sorted(TARGETS))
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--project", metavar="DIR", help="install into this project (checked in with it)")
    where.add_argument("--user", action="store_true", help="install for every project of this user")
    ap.add_argument("--plugins", nargs="+", choices=PLUGINS, default=PLUGINS,
                    help="plugins to install (default: all)")
    ap.add_argument("--uninstall", action="store_true", help="remove what this script installs")
    a = ap.parse_args(argv)

    plugins = list(dict.fromkeys(a.plugins))
    if any(p != "keystone" for p in plugins) and "keystone" not in plugins:
        print("note: the engines need the core; adding `keystone`.", file=sys.stderr)
        plugins.insert(0, "keystone")
    dest_root = Path.home() if a.user else Path(a.project).expanduser().resolve()

    if a.uninstall:
        removed = uninstall(a.target, dest_root, plugins)
        print(f"removed {len(removed)} skills from {dest_root / TARGETS[a.target]}")
        return 0
    written = install(a.target, dest_root, plugins)
    print(f"installed {len(written)} skills into {dest_root / TARGETS[a.target]}:")
    for w in written:
        print(f"  {w.name}")
    print(f"scripts run from {PLUGINS_DIR}; keep this clone in place.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

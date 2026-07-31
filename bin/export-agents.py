#!/usr/bin/env python3
"""Export persona skills (agents/<name>/SKILL.md) as pi-subagents agent files.

pi-subagents (npm:pi-subagents) discovers agents from ~/.pi/agent/agents/**/*.md:
markdown with YAML frontmatter (name, description, optional model) and a system
prompt body. Our personas are skill-ified (disable-model-invocation) for
/skill:<name> use; this exports the same bodies in the extension's format so
the `subagent` tool can spawn them. Re-run after editing personas (install.sh
runs it automatically).

Usage: export-agents.py [--repo DIR] [--out DIR]
"""
import argparse
import re
import sys
from pathlib import Path

def convert(skill_md: Path) -> str | None:
    text = skill_md.read_text()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return None
    fm, body = m.groups()

    name = desc_lines = None
    desc_lines, model, capturing = [], None, False
    for ln in fm.splitlines():
        if capturing:
            if ln.startswith(" "):
                desc_lines.append(ln.strip())
                continue
            capturing = False
        if ln.startswith("name:"):
            name = ln.split(":", 1)[1].strip()
        elif ln.startswith("description:"):
            rest = ln.split(":", 1)[1].strip()
            if rest in (">-", ">", "|", "|-", ""):
                capturing = True
            else:
                desc_lines.append(rest)
        elif ln.strip().startswith("pi-model:"):
            model = ln.split(":", 1)[1].strip()
    if not name:
        return None
    desc = " ".join(desc_lines)

    out = ["---", f"name: {name}"]
    out.append("description: >-")
    out.append(f"  {desc}")
    if model:
        # models.json provider is `litellm`; qualify so pi resolves unambiguously
        out.append(f"model: litellm/{model}")
    out += ["---", "", body.strip(), ""]
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--out", default=str(Path.home() / ".pi/agent/agents"))
    args = ap.parse_args()

    agents_dir = Path(args.repo) / "agents"
    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for skill_md in sorted(agents_dir.glob("*/SKILL.md")):
        converted = convert(skill_md)
        if converted is None:
            print(f"skip (no frontmatter): {skill_md}", file=sys.stderr)
            continue
        target = out_dir / f"{skill_md.parent.name}.md"
        target.write_text(converted)
        count += 1
    print(f"exported {count} personas -> {out_dir}")
    return 0

if __name__ == "__main__":
    sys.exit(main())

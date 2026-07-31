#!/usr/bin/env python3
"""Mine real user prompts from Claude Code and pi history into an eval corpus.

Sources (all on by default, each skippable):
  - ~/.claude/history.jsonl                 (prompt launcher history: display/project/timestamp)
  - ~/.claude/projects/**/*.jsonl           (full session transcripts: user messages)
  - ~/.pi/agent/sessions/**/*.jsonl         (pi session transcripts: user messages)

Output: JSONL, one {"source","project","ts","text"} per line, deduped.

Usage:
  mine_history.py [--out FILE] [--project SUBSTR] [--since YYYY-MM-DD]
                  [--min-len 15] [--max-len 2000] [--sample N] [--seed 7]
                  [--no-claude-history] [--no-claude-sessions] [--no-pi-sessions]
"""
import argparse, json, random, re, sys
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()

def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()

def looks_like_prompt(text: str, min_len: int, max_len: int) -> bool:
    t = text.strip()
    if not (min_len <= len(t) <= max_len):
        return False
    if t.startswith("/"):                       # slash commands
        return False
    if t.startswith("<") and ("<command-" in t or "<local-command" in t):
        return False                            # Claude local-command wrappers
    if "[Request interrupted" in t or t.startswith("Caveat:"):
        return False
    if t.count("\n") > 40:                      # pasted logs/blobs
        return False
    return True

def ts_to_iso(ms_or_iso):
    if isinstance(ms_or_iso, (int, float)):
        return datetime.fromtimestamp(ms_or_iso / 1000, tz=timezone.utc).isoformat()
    return str(ms_or_iso or "")

def iter_claude_history():
    p = HOME / ".claude" / "history.jsonl"
    if not p.exists():
        return
    for line in p.open():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        yield ("claude-history", d.get("project", ""), ts_to_iso(d.get("timestamp")), d.get("display", ""))

def user_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content
                 if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(p for p in parts if p)
    return ""

def iter_claude_sessions():
    root = HOME / ".claude" / "projects"
    if not root.is_dir():
        return
    for f in root.rglob("*.jsonl"):
        project = f.parent.name
        try:
            for line in f.open():
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if d.get("type") != "user" or d.get("isSidechain"):
                    continue
                msg = d.get("message") or {}
                if msg.get("role") != "user":
                    continue
                if isinstance(msg.get("content"), list) and any(
                        isinstance(b, dict) and b.get("type") == "tool_result"
                        for b in msg["content"]):
                    continue
                text = user_text(msg.get("content"))
                if text:
                    yield ("claude-session", project, str(d.get("timestamp", "")), text)
        except OSError:
            continue

def iter_pi_sessions():
    root = HOME / ".pi" / "agent" / "sessions"
    if not root.is_dir():
        return
    for f in root.rglob("*.jsonl"):
        project = f.parent.name
        try:
            for line in f.open():
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if d.get("type") != "message":
                    continue
                msg = d.get("message") or {}
                if msg.get("role") != "user":
                    continue
                text = user_text(msg.get("content"))
                if text:
                    yield ("pi-session", project, str(d.get("timestamp", "")), text)
        except OSError:
            continue

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HOME / ".pi/agent/benchmarks/corpus/queries.jsonl"))
    ap.add_argument("--project", default="", help="substring filter on project path")
    ap.add_argument("--since", default="", help="YYYY-MM-DD")
    ap.add_argument("--min-len", type=int, default=15)
    ap.add_argument("--max-len", type=int, default=2000)
    ap.add_argument("--sample", type=int, default=0, help="random sample size (0 = all)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-claude-history", action="store_true")
    ap.add_argument("--no-claude-sessions", action="store_true")
    ap.add_argument("--no-pi-sessions", action="store_true")
    args = ap.parse_args()

    gens = []
    if not args.no_claude_history: gens.append(iter_claude_history())
    if not args.no_claude_sessions: gens.append(iter_claude_sessions())
    if not args.no_pi_sessions: gens.append(iter_pi_sessions())

    seen, rows = set(), []
    for gen in gens:
        for source, project, ts, text in gen:
            if args.project and args.project not in project:
                continue
            if args.since and ts and ts[:10] < args.since:
                continue
            if not looks_like_prompt(text, args.min_len, args.max_len):
                continue
            key = norm(text)
            if key in seen:
                continue
            seen.add(key)
            rows.append({"source": source, "project": project, "ts": ts, "text": text.strip()})

    rows.sort(key=lambda r: r["ts"])
    if args.sample and len(rows) > args.sample:
        rows = random.Random(args.seed).sample(rows, args.sample)
        rows.sort(key=lambda r: r["ts"])

    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    by_src = {}
    for r in rows:
        by_src[r["source"]] = by_src.get(r["source"], 0) + 1
    print(f"wrote {len(rows)} queries -> {out}")
    for s, n in sorted(by_src.items()):
        print(f"  {s}: {n}")
    return 0

if __name__ == "__main__":
    sys.exit(main())

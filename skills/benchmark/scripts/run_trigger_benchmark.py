#!/usr/bin/env python3
"""Skill-trigger benchmark for the installed pi skill roster.

Two modes:
  labeled (default) — for every installed skill shipping evals/trigger-eval.json,
    route each labeled query against the REAL roster; score per-skill recall
    (should-trigger routed to the skill) and false-fire rate (should-NOT-trigger
    routed to it anyway).
  --corpus FILE     — replay real, unlabeled user prompts (mined from Claude Code
    / pi history via mine_history.py); report the routing distribution: which
    skills fire on real usage, how often nothing fires.

Judge = one chat completion per query against the LiteLLM proxy (stdlib urllib,
no SDK). Every run writes an iteration dir under ~/.pi/agent/benchmarks/ and
appends a summary line to ~/.pi/agent/benchmarks/history.jsonl.

Usage: run_trigger_benchmark.py [--model gpt-oss-120b] [--workers 8]
         [--skills-dir ~/.pi/agent/skills] [--only skill1,skill2]
         [--corpus queries.jsonl] [--limit N] [--label NAME]
"""
import argparse, json, os, sys, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
BENCH_DIR = HOME / ".pi" / "agent" / "benchmarks"

def proxy_config():
    key = os.environ.get("LITELLM_API_KEY", "")
    if not key:
        sys.exit("LITELLM_API_KEY not set (see pi-dev-agents/.env)")
    base = os.environ.get("LITELLM_BASE_URL", "")
    if not base:
        mj = HOME / ".pi" / "agent" / "models.json"
        try:
            data = json.loads(mj.read_text())
            for p in (data.get("providers") or {}).values():
                if p.get("baseUrl"):
                    base = p["baseUrl"]
                    break
        except Exception:
            pass
    if not base:
        sys.exit("could not resolve proxy baseUrl (set LITELLM_BASE_URL)")
    base = base.rstrip("/")
    if not base.endswith("/v1"):
        base += "/v1"
    return base, key

def frontmatter(skill_md: Path) -> dict:
    """Crude frontmatter parse: description (incl. block scalars) + flags."""
    try:
        fm = skill_md.read_text().split("---", 2)[1]
    except Exception:
        return {}
    out, capturing, buf = {}, False, []
    for ln in fm.splitlines():
        if capturing:
            if ln and not ln.startswith(" "):
                capturing = False
            else:
                buf.append(ln.strip())
                continue
        if ln.startswith("description:"):
            rest = ln.split(":", 1)[1].strip()
            if rest in (">-", ">", "|", "|-", ""):
                capturing = True
            else:
                buf.append(rest)
        elif ":" in ln and not ln.startswith(" "):
            k, v = ln.split(":", 1)
            out[k.strip()] = v.strip()
    out["description"] = " ".join(b for b in buf if b)
    return out

def build_roster(skills_dir: Path):
    """Installed skills visible to the model (skips disable-model-invocation)."""
    roster = []
    for md in sorted(skills_dir.glob("*/SKILL.md")) + sorted(skills_dir.glob("*/*/SKILL.md")):
        fm = frontmatter(md)
        if fm.get("disable-model-invocation", "").lower() == "true":
            continue
        name = fm.get("name") or md.parent.name
        desc = fm.get("description", "").strip()
        if desc:
            roster.append((name, desc))
    # dedupe by name, keep first (mirrors pi collision rule)
    seen, uniq = set(), []
    for n, d in roster:
        if n not in seen:
            seen.add(n)
            uniq.append((n, d))
    return uniq

def build_prompt(roster, query: str) -> str:
    listing = "\n".join(f"- {n}: {d}" for n, d in roster)
    return (
        "You are the skill router inside a coding assistant. Below is the list "
        "of available skills with their descriptions. A user has sent a request. "
        "Decide which SINGLE skill (if any) should be consulted first to best "
        "handle it. If none fit, answer NONE.\n\n"
        f"AVAILABLE SKILLS:\n{listing}\n\n"
        f"USER REQUEST:\n\"{query}\"\n\n"
        "Reply with ONLY the exact skill name from the list, or NONE. "
        "No explanation, no punctuation."
    )

def ask_judge(base, key, model, roster, query, timeout=120) -> str:
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": build_prompt(roster, query)}],
        # reasoning models (gpt-oss) spend tokens on chain-of-thought before
        # the answer: give headroom, or content comes back empty (finish=length)
        "temperature": 0, "max_tokens": 2048,
    }).encode()
    req = urllib.request.Request(
        f"{base}/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        msg = data["choices"][0]["message"]
        text = (msg.get("content") or "").strip()
        if not text:  # reasoning-only reply: take the tail of the CoT
            text = (msg.get("reasoning_content") or "").strip().splitlines()[-1] if (msg.get("reasoning_content") or "").strip() else ""
        if not text:
            return "__ERROR__:empty-response"
    except Exception as e:
        return f"__ERROR__:{e}"
    low = text.lower()
    names = [n for n, _ in roster]
    for n in names:
        if low == n.lower():
            return n
    hits = [n for n in names if n.lower() in low]
    if len(hits) == 1:
        return hits[0]
    if hits:
        return max(hits, key=len)
    return "NONE" if "none" in low else (text[:60] or "NONE")

def route_all(jobs, roster, base, key, model, workers):
    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(ask_judge, base, key, model, roster, q): meta
                for meta, q in jobs}
        done = 0
        for f in as_completed(futs):
            meta = futs[f]
            results.append({**meta, "pick": f.result()})
            done += 1
            if done % 25 == 0:
                print(f"  {done}/{len(jobs)}", flush=True)
    return results

def append_history(record: dict):
    BENCH_DIR.mkdir(parents=True, exist_ok=True)
    with (BENCH_DIR / "history.jsonl").open("a") as f:
        f.write(json.dumps(record) + "\n")

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-oss-120b")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--skills-dir", default=str(HOME / ".pi/agent/skills"))
    ap.add_argument("--only", default="", help="comma-separated owner skill names (labeled mode)")
    ap.add_argument("--corpus", default="", help="mined queries JSONL -> unlabeled replay mode")
    ap.add_argument("--limit", type=int, default=0, help="cap number of queries")
    ap.add_argument("--label", default="", help="tag for the iteration dir / history line")
    args = ap.parse_args()

    base, key = proxy_config()
    skills_dir = Path(args.skills_dir).expanduser()
    roster = build_roster(skills_dir)
    print(f"roster: {len(roster)} skills (judge: {args.model})", flush=True)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    kind = "trigger-corpus" if args.corpus else "trigger-labeled"
    label = args.label or kind
    out_dir = BENCH_DIR / f"{ts}-{label}"
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.corpus:
        rows = [json.loads(l) for l in Path(args.corpus).expanduser().open()]
        if args.limit:
            rows = rows[: args.limit]
        jobs = [({"idx": i, "source": r.get("source"), "project": r.get("project"),
                  "query": r["text"]}, r["text"]) for i, r in enumerate(rows)]
        print(f"jobs: {len(jobs)} real-usage queries", flush=True)
        results = route_all(jobs, roster, base, key, args.model, args.workers)
        dist = defaultdict(int)
        for r in results:
            dist[r["pick"] if not r["pick"].startswith("__ERROR__") else "__ERROR__"] += 1
        graded = sum(v for k, v in dist.items() if k != "__ERROR__")
        fired = sum(v for k, v in dist.items() if k not in ("NONE", "__ERROR__"))
        summary = {"kind": kind, "ts": ts, "model": args.model, "roster_size": len(roster),
                   "queries": len(results), "errors": dist.get("__ERROR__", 0),
                   "fire_rate": round(fired / graded, 3) if graded else None,
                   "distribution": dict(sorted(dist.items(), key=lambda kv: -kv[1]))}
        (out_dir / "results.json").write_text(json.dumps({**summary, "results": results}, indent=2))
        print(f"\nfire rate: {summary['fire_rate']}  (queries routed to some skill)")
        for k, v in list(summary["distribution"].items())[:20]:
            print(f"  {k:42s} {v}")
    else:
        jobs = []
        for te in sorted(skills_dir.glob("*/evals/trigger-eval.json")):
            # owner = the skill's roster name (frontmatter), not the dir name —
            # a mismatch would otherwise silently zero the skill's recall
            owner = frontmatter(te.parent.parent / "SKILL.md").get("name") or te.parent.parent.name
            if args.only and owner not in set(args.only.split(",")):
                continue
            for i, item in enumerate(json.loads(te.read_text())):
                jobs.append(({"owner": owner, "idx": i, "query": item["query"],
                              "should_trigger": bool(item["should_trigger"])}, item["query"]))
        if args.limit:
            jobs = jobs[: args.limit]
        print(f"jobs: {len(jobs)} labeled queries across {len({m['owner'] for m, _ in jobs})} skills", flush=True)
        results = route_all(jobs, roster, base, key, args.model, args.workers)
        per = defaultdict(lambda: {"tp": 0, "fn": 0, "fp": 0, "tn": 0, "errors": 0})
        for r in results:
            r["triggered"] = r["pick"] == r["owner"]
            r["correct"] = r["triggered"] == r["should_trigger"]
            s = per[r["owner"]]
            if r["pick"].startswith("__ERROR__"):
                s["errors"] += 1
            elif r["should_trigger"]:
                s["tp" if r["triggered"] else "fn"] += 1
            else:
                s["fp" if r["triggered"] else "tn"] += 1
        per_skill = {}
        for owner, s in sorted(per.items()):
            pos, neg = s["tp"] + s["fn"], s["fp"] + s["tn"]
            per_skill[owner] = {**s,
                "recall": round(s["tp"] / pos, 3) if pos else None,
                "false_fire_rate": round(s["fp"] / neg, 3) if neg else None,
                "accuracy": round((s["tp"] + s["tn"]) / (pos + neg), 3) if pos + neg else None}
        graded = [r for r in results if not r["pick"].startswith("__ERROR__")]
        correct = sum(1 for r in graded if r["correct"])
        summary = {"kind": kind, "ts": ts, "model": args.model, "roster_size": len(roster),
                   "queries": len(results), "errors": len(results) - len(graded),
                   "overall_accuracy": round(correct / len(graded), 3) if graded else None}
        (out_dir / "results.json").write_text(json.dumps(
            {**summary, "per_skill": per_skill, "results": results}, indent=2))
        print(f"\nOVERALL: {correct}/{len(graded)} = {summary['overall_accuracy']}")
        print(f"{'skill':42s} {'recall':>7s} {'false-fire':>10s} {'acc':>6s}")
        for owner, s in sorted(per_skill.items(), key=lambda kv: kv[1]["accuracy"] or 0):
            print(f"{owner:42s} {str(s['recall']):>7s} {str(s['false_fire_rate']):>10s} {str(s['accuracy']):>6s}")

    append_history({**summary, "out_dir": str(out_dir)})
    print(f"\nresults: {out_dir}/results.json\nhistory: {BENCH_DIR}/history.jsonl")
    return 0

if __name__ == "__main__":
    sys.exit(main())

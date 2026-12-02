#!/usr/bin/env python3
"""Dev tool: measure whether each Dailies skill description triggers on the right prompts.

Windows-safe stand-in for skill-creator's run_eval.py (which uses select() on pipes). It installs all three
descriptions as commands in a throwaway project, runs `claude -p "<query>"` once per query per run, and stops at the
first tool call to see which skill (if any) the model reached for. It calls a model through the `claude` CLI, so it is
NOT part of pytest or CI. Results are written to evals/skills/results/.

    python evals/skills/run_trigger_eval.py [--runs 2] [--model sonnet] [--workers 6] [--tag run1]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ("dailies-plan", "dailies-build", "dailies-review")


def description_of(skill: str) -> str:
    text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    return re.search(r"(?m)^description:\s*(.+)$", text).group(1).strip()


def setup_project(descs: dict[str, str]) -> tuple[Path, dict[str, str]]:
    proj = Path(tempfile.mkdtemp(prefix="dailies_trigger_"))
    cmds = proj / ".claude" / "commands"
    cmds.mkdir(parents=True)
    names = {}
    for skill, desc in descs.items():
        name = f"{skill}-{uuid.uuid4().hex[:6]}"
        names[skill] = name
        (cmds / f"{name}.md").write_text(
            "---\ndescription: |\n  " + desc + f"\n---\n\n# {skill}\n\nThis skill handles: {desc}\n", encoding="utf-8")
    return proj, names


def run_query(query: str, proj: Path, names: dict[str, str], model: str, timeout: int) -> str | None:
    """Return the skill name the model reached for first, or None."""
    cmd = ["claude", "-p", query, "--output-format", "stream-json", "--verbose", "--include-partial-messages",
           "--model", model]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=proj, text=True,
                            encoding="utf-8", errors="replace")
    result: dict = {"hit": None, "done": False}

    def reader():
        pending = None
        acc = ""
        for line in proc.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "stream_event":
                se = ev.get("event", {})
                t = se.get("type")
                if t == "content_block_start" and se.get("content_block", {}).get("type") == "tool_use":
                    pending, acc = se["content_block"].get("name"), ""
                elif t == "content_block_delta" and pending:
                    acc += se.get("delta", {}).get("partial_json", "")
                elif t == "content_block_stop" and pending:
                    for skill, n in names.items():
                        if n in acc:
                            result["hit"] = skill
                    result["done"] = True  # first tool call decides
                    return
            elif ev.get("type") == "assistant":
                for blk in ev.get("message", {}).get("content", []):
                    if blk.get("type") == "tool_use":
                        blob = json.dumps(blk.get("input", {}))
                        for skill, n in names.items():
                            if n in blob:
                                result["hit"] = skill
                        result["done"] = True
                        return
            elif ev.get("type") == "result":
                result["done"] = True
                return

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    th.join(timeout)
    proc.kill()
    return result["hit"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--tag", default="run")
    ap.add_argument("--only", help="only this expected skill (or 'none')")
    args = ap.parse_args()

    queries = []
    for skill in SKILLS:
        data = json.loads((ROOT / "evals/skills" / skill / "trigger_evals.json").read_text(encoding="utf-8"))
        for q in data:
            queries.append({"query": q["query"], "expected": skill if q["should_trigger"] else None, "owner": skill,
                            "near_miss": q.get("near_miss", False)})
    if args.only:
        queries = [q for q in queries if (q["expected"] or "none") == args.only]
    descs = {s: description_of(s) for s in SKILLS}
    proj, names = setup_project(descs)
    jobs = [(q, r) for q in queries for r in range(args.runs)]
    t0 = time.time()
    try:
        with ThreadPoolExecutor(args.workers) as ex:
            hits = list(ex.map(lambda j: run_query(j[0]["query"], proj, names, args.model, args.timeout), jobs))
    finally:
        shutil.rmtree(proj, ignore_errors=True)
    per = {}
    for (q, _r), hit in zip(jobs, hits):
        e = per.setdefault(q["query"], {**q, "hits": []})
        e["hits"].append(hit)
    summary = {}
    for skill in SKILLS:
        pos = [e for e in per.values() if e["expected"] == skill]
        neg = [e for e in per.values() if e["owner"] == skill and e["expected"] is None]
        tp = sum(h == skill for e in pos for h in e["hits"])
        n_pos = sum(len(e["hits"]) for e in pos)
        fp = sum(h == skill for e in per.values() if e["expected"] != skill for h in e["hits"])
        n_neg = sum(len(e["hits"]) for e in per.values() if e["expected"] != skill)
        summary[skill] = {"trigger_rate_on_should_trigger": f"{tp}/{n_pos}", "false_trigger_rate_on_others": f"{fp}/{n_neg}"}
    out = {"model": args.model, "runs_per_query": args.runs, "descriptions": descs, "summary": summary,
           "queries": list(per.values()), "seconds": round(time.time() - t0)}
    outdir = ROOT / "evals/skills/results"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / f"trigger-{args.tag}.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for e in per.values():
        ok = all(h == e["expected"] for h in e["hits"])
        print(("ok  " if ok else "MISS"), e["expected"], e["hits"], e["query"][:90])
    return 0


if __name__ == "__main__":
    sys.exit(main())

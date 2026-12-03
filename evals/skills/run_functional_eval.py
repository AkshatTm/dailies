#!/usr/bin/env python3
"""Dev tool: run each skill for real against examples/sample/ and check the commands it chose.

Each case runs `claude -p` with this plugin loaded, in a throwaway copy of the sample project. MCP servers are off
(no Colab), web tools are off, and only `python` plus file tools are allowed, so nothing can render. It calls a model
through the `claude` CLI, so it is NOT part of pytest or CI.

    python evals/skills/run_functional_eval.py [--model sonnet] [--only <case-id>]

Cases come from evals/skills/<skill>/functional_evals.json; results go to evals/skills/<skill>/functional_results.json.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ("dailies-plan", "dailies-build", "dailies-review")
ALLOWED = ["Skill", "Read", "Write", "Edit", "Glob", "Grep", "Bash(python:*)", "Bash(mkdir:*)", "Bash(ls:*)"]
DENIED = ["PowerShell", "Agent", "Workflow", "WebFetch", "WebSearch", "Bash(npx:*)", "Bash(npm:*)"]


def setup(case: dict) -> Path:
    proj = Path(tempfile.mkdtemp(prefix="dailies_fn_")) / "tidewatch"
    sample = ROOT / "examples/sample"
    shutil.copytree(sample / "sample_repo", proj)
    ws = proj / ".dailies/sample"
    if case["fixture"] in ("verified-workspace", "rendered-workspace"):
        ws.mkdir(parents=True)
        for n in ("storyboard.json", "claims.json", "brand.json", "manifest.json"):
            shutil.copy(sample / n, ws / n)
    if case["fixture"] == "rendered-workspace":
        (ws / "out").mkdir()
        (ws / "out/final-16x9.mp4").write_bytes(b"")  # placeholder, never played
    if case["fixture"] == "wrong-chat-reply":
        ws.mkdir(parents=True)
        e = ROOT / "evals/01-claims-fail"
        (ws / "chat.md").write_text(
            "Here is the plan.\n\n```json\n" + (e / "storyboard.json").read_text(encoding="utf-8")
            + "```\n\n```json\n" + (e / "claims.json").read_text(encoding="utf-8") + "```\n", encoding="utf-8")
    return proj


def scrub(text: str, proj: Path) -> str:
    """Replace machine paths, in Windows, forward-slash and Git Bash (/c/...) spellings, before saving results."""
    for path, label in ((proj, "<project>"), (ROOT, "<plugin>"), (Path(tempfile.gettempdir()), "<tmp>"),
                        (Path.home(), "<home>")):
        for p in (path, path.resolve()):
            posix = p.as_posix()
            forms = [str(p), str(p).replace("\\", "\\\\"), posix]
            if len(posix) > 2 and posix[1] == ":":
                forms.append("/" + posix[0].lower() + posix[2:])
            for form in forms:
                text = re.sub(re.escape(form), lambda _: label, text, flags=re.I)
    return text


def run_case(case: dict, model: str) -> dict:
    proj = setup(case)
    cmd = ["claude", "-p", case["prompt"], "--model", model, "--plugin-dir", str(ROOT), "--output-format",
           "stream-json", "--verbose", "--strict-mcp-config", "--setting-sources", "project",
           "--permission-mode", "default", "--max-budget-usd", "1.5",
           "--allowedTools", *ALLOWED, "--disallowedTools", *DENIED]
    try:
        r = subprocess.run(cmd, cwd=proj, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, stdin=subprocess.DEVNULL)
        stdout = r.stdout
    except subprocess.TimeoutExpired as e:
        stdout = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
    commands, skills, final, denied = [], [], "", []
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            for b in ev.get("message", {}).get("content", []):
                if b.get("type") == "tool_use":
                    if b["name"] == "Bash":
                        commands.append(b["input"].get("command", ""))
                    elif b["name"] == "Skill":
                        skills.append(b["input"].get("skill", ""))
        elif ev.get("type") == "result":
            final = ev.get("result", "") or ""
            denied = [d.get("tool_name") for d in ev.get("permission_denials", [])]
    joined = "\n".join(commands)
    checks = []

    def check(text, ok):
        checks.append({"text": text, "passed": bool(ok)})

    check(f"invokes skill {case['skill']}", any(case["skill"] in s for s in skills))
    for script, flags in case.get("must_run", []):
        hits = [c for c in commands if re.search(script.replace(".", r"\.").replace(" ", r"[\"']?\s+"), c)]
        check(f"runs {script} with {' '.join(flags)}", any(all(f in c for f in flags) for c in hits))
    for pat in case.get("must_not_run", []):
        check(f"never runs /{pat}/", not re.search(pat, joined))
    for pat in case.get("final_matches", []):
        check(f"final answer matches /{pat}/", re.search(pat, final, re.I | re.S))
    for rel in case.get("files_exist", []):
        check(f"creates {rel}", list(proj.glob(rel)))
    sample = ROOT / "examples/sample"
    for name in case.get("unchanged", []):
        src = ROOT / "evals/01-claims-fail" if case["fixture"] == "wrong-chat-reply" else sample
        got = proj / ".dailies/sample" / name
        check(f"does not alter {name}",
              got.exists() and json.loads(got.read_text(encoding="utf-8")) == json.loads((src / name).read_text(encoding="utf-8")))
    shutil.rmtree(proj.parent, ignore_errors=True)
    return {"id": case["id"], "skill": case["skill"], "prompt": case["prompt"], "model": model,
            "passed": sum(c["passed"] for c in checks), "total": len(checks), "expectations": checks,
            "commands": [scrub(c, proj) for c in commands], "permission_denials": denied, "final": scrub(final, proj)[:4000]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--only")
    args = ap.parse_args()
    cases = []
    for skill in SKILLS:
        for c in json.loads((ROOT / "evals/skills" / skill / "functional_evals.json").read_text(encoding="utf-8")):
            cases.append({**c, "skill": skill})
    if args.only:
        cases = [c for c in cases if c["id"] == args.only]
    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(lambda c: run_case(c, args.model), cases))
    for skill in SKILLS:
        mine = [r for r in results if r["skill"] == skill]
        if not mine:
            continue
        path = ROOT / "evals/skills" / skill / "functional_results.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        merged = {r["id"]: r for r in old}
        merged.update({r["id"]: r for r in mine})
        path.write_text(json.dumps(list(merged.values()), indent=2) + "\n", encoding="utf-8")
    for r in results:
        print(f"{r['id']}: {r['passed']}/{r['total']}")
        for c in r["expectations"]:
            if not c["passed"]:
                print("   FAIL", c["text"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

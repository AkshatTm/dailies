"""Run every eval folder against the real scripts."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EVALS = sorted(p.parent for p in (ROOT / "evals").glob("[0-9]*/expected.json"))


def run(script, *args):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args), "--json"],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, json.loads(r.stdout)


def test_both_phase1_evals_present():
    assert [p.name for p in EVALS] == ["01-claims-fail", "03-plan-from-dossier"]


@pytest.mark.parametrize("folder", EVALS, ids=lambda p: p.name)
def test_eval(folder, tmp_path):
    assert (folder / "README.md").exists()
    expected = json.loads((folder / "expected.json").read_text(encoding="utf-8"))
    repo = folder / "repo"
    if (folder / "planner_reply.md").exists():
        code, body = run("validate.py", "--extract", folder / "planner_reply.md", "--outdir", tmp_path, "--repo", repo)
        assert code == 0, body
        claims = tmp_path / "claims.json"
    else:
        # the plan is self-consistent; only the repo can show it is wrong
        code, body = run("validate.py", "--storyboard", folder / "storyboard.json", "--claims",
                         folder / "claims.json", "--repo", repo)
        assert code == 0, body
        claims = folder / "claims.json"
    code, body = run("verify_claims.py", "--claims", claims, "--repo", repo)
    if expected["expect"] == "pass":
        assert code == 0, body
    else:
        assert code == 1
        assert [e["rule"] for e in body["errors"]] == expected["codes"]
        assert body["errors"][0]["id"] == expected["claim"]

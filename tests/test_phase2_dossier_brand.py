"""R3 (the dossier surfaces the results that matter) and R4 (brand found in an app subfolder)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import brand as B  # noqa: E402
import dossier as D  # noqa: E402
import verify_claims as VC  # noqa: E402

README = """# Prospectus reader

[![CI](https://example.com/badge.svg)](https://example.com/ci)

Formerly OldName.

It reads offer documents and gives back a report.

## Results

| What | Result | File |
| --- | --- | --- |
| Key facts | **0.774** (195 rows) | [e14](https://github.com/o/r/blob/main/eval_results/final/e14.json) |

## Risks

Each risk is marked usual or rare against **29,677** risks from 440 past IPOs.
**It runs 13 red-flag checks on every file.**
"""


def put(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture
def results_repo(tmp_path):
    put(tmp_path, "README.md", README)
    for i in range(30):  # many seed/epoch files that sort before final/
        put(tmp_path, f"eval_results/aa_run_{i:02d}.json",
            json.dumps({"seed": 13, "epoch": 3, "step": 900, "per_epoch": [{"loss": 0.1}], "f1": 0.5, "loss": 0.2}))
    put(tmp_path, "eval_results/final/e14.json",
        json.dumps({"run_at": 1700000000, "summary": {"seed": 7, "nvm": 0.774, "n_valued": 195}}))
    big = {f"k{i}": i for i in range(40)}
    put(tmp_path, "eval_results/a_big.json", json.dumps(big))
    return tmp_path


def facts(text):
    return [l for l in text.split("## Citable facts")[1].splitlines() if l.startswith("| ") and "---" not in l][1:]


def test_results_that_matter_survive_the_cap(results_repo):
    rows = facts(D.build_dossier(results_repo))
    joined = "\n".join(rows)
    assert "eval_results/final/e14.json | json-pointer | `/summary/nvm` | 0.774" in joined
    for value in ("| 29,677 |", "| 13 |", "| 440 |", "| 0.774 |"):
        assert value in joined, value
    assert rows[0].startswith("| README.md")
    assert joined.index("final/e14.json") < joined.index("aa_run_00.json")


def test_run_bookkeeping_keys_skipped_and_rows_per_file_capped(results_repo):
    rows = facts(D.build_dossier(results_repo, max_chars=20000))
    joined = "\n".join(rows)
    for noise in ("/seed", "/epoch", "/step", "per_epoch", "/run_at"):
        assert noise not in joined, noise
    assert sum("eval_results/a_big.json" in r for r in rows) == D.MAX_ROWS_PER_FILE


def test_every_readme_row_verifies(results_repo):
    for row in facts(D.build_dossier(results_repo)):
        path, kind, locator, value = [c.strip() for c in row.strip("|").split("|")]
        if kind != "regex":
            continue
        claim = {"id": "c01", "on_screen": value, "value": C.parse_number(value), "match": {"kind": "exact"},
                 "source": {"path": path, "locator": {"kind": kind, "value": locator.strip("`")}}}
        assert VC.check_claim(claim, results_repo)["ok"], row


def test_focus_puts_a_file_first(results_repo):
    rows = facts(D.build_dossier(results_repo, focus=("eval_results/a_big.json",)))
    assert "eval_results/a_big.json" in rows[0]


def test_intro_skips_badges_and_formerly(results_repo):
    assert "Intro: It reads offer documents" in D.build_dossier(results_repo)


def test_ignored_data_cannot_crowd_out_results(results_repo, monkeypatch):
    if subprocess.run(["git", "init", "-q", str(results_repo)]).returncode != 0:
        pytest.skip("git not available")
    put(results_repo, ".gitignore", "data/\n")
    for i in range(30):
        put(results_repo, f"data/{i}.json", "{}")
    monkeypatch.setattr(D, "MAX_FILES", 40)
    files = D.walk_repo(results_repo)
    assert "eval_results/final/e14.json" in files and not any(f.startswith("data/") for f in files)


@pytest.fixture
def app_repo(tmp_path):
    put(tmp_path, "README.md", "# App\n")
    put(tmp_path, "frontend/app/globals.css", """
/* --stamp: #000000; */
:root { --bg: #faf8f4; --text: #1a1a1a; --text-muted: #6b6459; --stamp: #e2591b; }
:root[data-theme="dark"] { --bg: #17161a; --text: #f5f1ea; --text-muted: #a9a399; --stamp: #e2591b; }
@theme inline { --color-bg: var(--bg); --color-muted: var(--text-muted); }
""")
    put(tmp_path, "frontend/app/layout.tsx", 'import { Inter } from "next/font/google";\n')
    return tmp_path


def test_brand_found_in_app_folder_with_map(app_repo, tmp_path):
    out = tmp_path / "brand.json"
    assert B.main(["--repo", str(app_repo), "--out", str(out), "--css", "frontend/app/globals.css",
                   "--map", "accent=--stamp"]) == 0
    brand = C.load_json(out)
    assert brand["colors"] == {"bg": "#17161A", "fg": "#F5F1EA", "accent": "#E2591B", "muted": "#A9A399"}
    assert brand["fonts"]["heading"] == brand["fonts"]["body"] == "Inter"
    assert brand["sources"]["colors"]["accent"].startswith("override: ")


def test_light_theme_opt_out(app_repo):
    assert B.build_brand(app_repo, theme="light")["colors"]["bg"] == "#FAF8F4"
    assert B.build_brand(app_repo)["colors"]["bg"] == "#17161A"


@pytest.mark.parametrize("args", [["--map", "accent=--nope"], ["--map", "colour=--stamp"], ["--map", "accent"],
                                  ["--css", "../outside.css"], ["--css", "frontend/.env"]])
def test_bad_overrides_are_usage_errors(app_repo, tmp_path, args):
    assert B.main(["--repo", str(app_repo), "--out", str(tmp_path / "b.json"), *args]) == 2
    assert not (tmp_path / "b.json").exists()

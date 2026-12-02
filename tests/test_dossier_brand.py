import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT / "scripts"))
import _common as C  # noqa: E402
import brand as B  # noqa: E402
import dossier as D  # noqa: E402
import verify_claims as V  # noqa: E402


def _make_metrics_repo() -> Path:
    """Copy repo_metrics and add the secret-like and ignored files at run time (they cannot be committed)."""
    import tempfile
    dst = Path(tempfile.mkdtemp(prefix="dailies_metrics_")) / "repo"
    shutil.copytree(FIX / "repo_metrics", dst)
    (dst / ".env").write_text("SECRET_TOKEN_VALUE=hunter2xyz\nHF_TOKEN=hf_abcdef123456\n", encoding="utf-8")
    (dst / "credentials.json").write_text('{"token": "hunter2xyz-in-json", "n": 31337}', encoding="utf-8")
    (dst / "results_secret.json").write_text('{"leak": 424242}', encoding="utf-8")
    (dst / "node_modules" / "dep").mkdir(parents=True)
    (dst / "node_modules" / "dep" / "index.js").write_text("module.exports = { huge: 99999 }\n", encoding="utf-8")
    return dst


METRICS = _make_metrics_repo()


def channels(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def close(h, expected, tol=1):
    return all(abs(a - b) <= tol for a, b in zip(channels(h), channels(expected)))


# ---------------------------------------------------------------- dossier


@pytest.fixture(scope="module")
def dossier_text():
    return D.build_dossier(METRICS)


def test_dossier_sections_in_order(dossier_text):
    heads = [l for l in dossier_text.splitlines() if l.startswith("## ")]
    assert heads == ["## Project", "## README summary", "## Demo URL", "## Metrics", "## Decision records",
                     "## Citable facts"]


def test_dossier_project_and_readme_facts(dossier_text):
    assert "Name: metricsapp" in dossier_text
    assert "Licence: MIT" in dossier_text
    assert "Python (1 files)" in dossier_text
    assert "Title: MetricsApp" in dossier_text
    assert "https://metrics.example.com/demo" in dossier_text
    assert "docs/adr/0001-choose-postgres.md" in dossier_text
    assert "eval_results/summary.json" in dossier_text


def test_dossier_metrics_yield_json_pointer_rows(dossier_text):
    assert "| eval_results/summary.json | json-pointer | `/latency/p95` | 240 |" in dossier_text
    assert "`/accuracy` | 0.91" in dossier_text
    assert "/ok" not in dossier_text  # booleans are not facts


def test_dossier_under_max_chars(dossier_text):
    assert len(dossier_text) < 8000
    for cap in (600, 900, 1200):
        t = D.build_dossier(METRICS, cap)
        assert len(t) <= cap


def test_dossier_trims_low_priority_first():
    t = D.build_dossier(METRICS, 1100)
    assert "## Citable facts" in t and "/latency/p95" in t or "/accuracy" in t
    assert "## Project" in t


def test_dossier_never_reads_secrets(tmp_path):
    assert (METRICS / ".env").exists() and (METRICS / "credentials.json").exists()
    out = tmp_path / "d.md"
    assert D.main(["--repo", str(METRICS), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    for needle in ("hunter2xyz", "hf_abcdef", "SECRET_TOKEN_VALUE", ".env", "credentials.json", "31337", "424242"):
        assert needle not in text


def test_dossier_skips_node_modules(dossier_text):
    assert "99999" not in dossier_text and "node_modules" not in dossier_text


def test_dossier_does_not_report_enclosing_git_repo(dossier_text):
    assert "Git remote: none" in dossier_text  # the fixture lives inside the dailies repo, but is not a repo itself


def test_readme_regex_rows_are_accepted_by_verify_claims(dossier_text):
    repo = METRICS
    rows = [l for l in dossier_text.splitlines() if l.startswith("| README.md | regex")]
    assert len(rows) >= 2
    for row in rows:
        _p, _k, loc, val = [c.strip() for c in row.strip("|").split("|")]
        claim = {"id": "c01", "on_screen": "x", "value": C.parse_number(val),
                 "source": {"path": "README.md", "locator": {"kind": "regex", "value": loc.strip("`")}},
                 "match": {"kind": "exact"}}
        assert V.check_claim(claim, repo)["ok"], row


def test_every_citable_fact_row_verifies(dossier_text):
    repo = METRICS
    rows = [l for l in dossier_text.split("## Citable facts")[1].splitlines() if l.startswith("| ") and "---" not in l][1:]
    assert rows
    for row in rows:
        path, kind, loc, val = [c.strip() for c in row.strip("|").split("|")]
        locator = {"kind": kind, "value": loc.strip("`")}
        claim = {"id": "c01", "on_screen": "x", "value": C.parse_number(val),
                 "source": {"path": path, "locator": locator}, "match": {"kind": "exact"}}
        assert V.check_claim(claim, repo)["ok"], row


def test_readme_numbers_in_code_blocks_are_not_facts(dossier_text):
    assert "999" not in dossier_text


def test_dossier_citable_facts_capped(tmp_path):
    repo = tmp_path / "r"
    (repo / "eval_results").mkdir(parents=True)
    for i in range(10):
        (repo / "eval_results" / f"m{i}.json").write_text(json.dumps({f"k{j}": j + 1 for j in range(15)}), encoding="utf-8")
    t = D.build_dossier(repo, 100000)
    assert t.count("| json-pointer |") <= 60


def test_dossier_cli(tmp_path, capsys):
    out = tmp_path / "x" / "dossier.md"
    assert D.main(["--repo", str(FIX / "repo_bare"), "--out", str(out), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert out.exists()
    text = out.read_text(encoding="utf-8")
    assert "none found" in text and "no numeric facts" in text


def test_dossier_missing_repo_exit_2(tmp_path):
    assert D.main(["--repo", str(tmp_path / "nope"), "--out", str(tmp_path / "d.md")]) == 2
    assert D.main(["--repo", str(FIX / "repo_bare"), "--out", str(tmp_path / "d.md"), "--max-chars", "10"]) == 2


def test_dossier_symlink_out_of_repo_ignored(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    (repo / "README.md").write_text("# T\n\nHello.\n", encoding="utf-8")
    outside = tmp_path / "outside.json"
    outside.write_text('{"leak": 31337}', encoding="utf-8")
    try:
        os.symlink(outside, repo / "results.json")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    assert "31337" not in D.build_dossier(repo)


# ---------------------------------------------------------------- brand


def test_brand_tailwind():
    b = B.build_brand(FIX / "repo_tailwind")
    assert b["colors"] == {"bg": "#0F172A", "fg": "#F8FAFC", "accent": "#22C55E", "muted": "#64748B"}
    assert b["fonts"] == {"heading": "Poppins", "body": "Poppins", "mono": "Fira Code"}
    assert b["radius"] == 8
    assert b["logo"] == "public/logo.svg"
    assert b["sources"]["colors"]["accent"].startswith("tailwind.config.js")
    assert b["sources"]["logo"] == "public/logo.svg"


def test_brand_css_variables_hsl_converted():
    b = B.build_brand(FIX / "repo_cssvars")
    assert close(b["colors"]["bg"], "#0F172A") and close(b["colors"]["fg"], "#F8FAFC")
    assert close(b["colors"]["accent"], "#3B82F6") and close(b["colors"]["muted"], "#64748B")
    assert b["radius"] == 12  # 0.75rem
    assert b["sources"]["colors"]["bg"] == "src/index.css --background"
    assert b["fonts"]["mono"] == "JetBrains Mono" and b["fonts"]["heading"] == "Inter"
    assert b["fonts"]["body"] == "Merriweather"
    assert b["logo"] is None and b["sources"]["logo"] == "fallback"


def test_brand_bare_repo_falls_back():
    b = B.build_brand(FIX / "repo_bare")
    assert b["colors"] == B.FALLBACK["colors"] == {"bg": "#0B0D10", "fg": "#E6E8EB", "accent": "#4F8CFF", "muted": "#8A94A6"}
    assert b["fonts"] == {"heading": "Inter", "body": "Inter", "mono": "JetBrains Mono"}
    assert b["radius"] == 12 and b["logo"] is None
    flat = list(b["sources"]["colors"].values()) + list(b["sources"]["fonts"].values()) + [b["sources"]["radius"]]
    assert set(flat) == {"fallback"}


@pytest.mark.parametrize("name", ["repo_tailwind", "repo_cssvars", "repo_bare", "repo_metrics"])
def test_brand_output_validates(name, tmp_path, capsys):
    out = tmp_path / "brand.json"
    assert B.main(["--repo", str(FIX / name), "--out", str(out)]) == 0
    assert C.schema_errors(C.load_json(out), "brand", "brand.json") == []


def test_brand_falls_back_per_field(tmp_path):
    repo = tmp_path / "r"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "a.css").write_text(":root { --primary: #123456; }", encoding="utf-8")
    b = B.build_brand(repo)
    assert b["colors"]["accent"] == "#123456" and b["sources"]["colors"]["accent"] == "src/a.css --primary"
    assert b["colors"]["bg"] == "#0B0D10" and b["sources"]["colors"]["bg"] == "fallback"


def test_brand_fontsource_and_fonts(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    (repo / "package.json").write_text(json.dumps({"dependencies": {
        "@fontsource-variable/space-grotesk": "1", "@fontsource/jetbrains-mono": "1"}}), encoding="utf-8")
    b = B.build_brand(repo)
    assert b["fonts"] == {"heading": "Space Grotesk", "body": "Space Grotesk", "mono": "Jetbrains Mono"}
    assert b["sources"]["fonts"]["heading"].startswith("package.json")


@pytest.mark.parametrize("raw,expected", [
    ("#abc", "#AABBCC"), ("#0f172a", "#0F172A"), ("#11223344", "#112233"),
    ("rgb(100, 116, 139)", "#64748B"), ("rgba(255,0,0,0.5)", "#FF0000"),
    ("hsl(0 100% 50%)", "#FF0000"), ("120 100% 25%", "#007F00"), ("hsl(240, 100%, 50%)", "#0000FF"),
])
def test_to_hex(raw, expected):
    got = B.to_hex(raw)
    assert got is not None and close(got, expected)


@pytest.mark.parametrize("raw", ["red", "oklch(0.5 0.1 200)", "var(--x)", "#12", "", "hsl(var(--primary))"])
def test_to_hex_rejects(raw):
    assert B.to_hex(raw) is None


def test_brand_radius_clamped(tmp_path):
    repo = tmp_path / "r"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "a.css").write_text(":root { --radius: 100px; }", encoding="utf-8")
    assert B.build_brand(repo)["radius"] == 48


def test_brand_ignores_secret_named_css(tmp_path):
    repo = tmp_path / "r"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "secrets.css").write_text(":root { --primary: #FF00FF; }", encoding="utf-8")
    assert B.build_brand(repo)["colors"]["accent"] == "#4F8CFF"


def test_brand_missing_repo_exit_2(tmp_path):
    assert B.main(["--repo", str(tmp_path / "none"), "--out", str(tmp_path / "b.json")]) == 2


def test_brand_never_executes_tailwind_config(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    marker = tmp_path / "pwned"
    (repo / "tailwind.config.js").write_text(
        f"require('fs').writeFileSync({json.dumps(str(marker))}, 'x'); module.exports = {{ colors: {{ primary: '#010203' }} }}",
        encoding="utf-8")
    b = B.build_brand(repo)
    assert not marker.exists() and b["colors"]["accent"] == "#010203"

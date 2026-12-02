import json
import os
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import _common as C  # noqa: E402
import verify_claims as V  # noqa: E402

DATA = {"a": {"b": [10, 20.5, "30"]}, "a/b": 7, "m~n": 9, "n": 38, "pct": 0.942, "s": "hello ", "t": True,
        "nul": None, "obj": {"x": 1}, "str_num": "1,234", "money": "$38", "ratio": "94.2%", "big": 1234567.891}
README = "# Proj\nProcesses 38 vessels in 2 s.\nLatency: 112 ms\nCost is -38 dollars\nv2-38 build\nRange 10-20\nTotal 138 items\n"


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / "data.json").write_text(json.dumps(DATA), encoding="utf-8")
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    (tmp_path / ".env").write_text("TOKEN=38\n", encoding="utf-8")
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "x.txt").write_text("x 5", encoding="utf-8")
    return tmp_path


def claim(value, locator, match=None, path="data.json", cid="c01"):
    return {"id": cid, "on_screen": "x", "value": value,
            "source": {"path": path, "locator": locator}, "match": match or {"kind": "exact"}}


def ptr(p):
    return {"kind": "json-pointer", "value": p}


def rx(p):
    return {"kind": "regex", "value": p}


def line(n, e):
    return {"kind": "line", "line": n, "expected": e}


def check(repo, c):
    r = V.check_claim(c, repo)
    return r["code"] if not r["ok"] else "PASS"


# ---------------------------------------------------------------- json-pointer


def test_pointer_hit_int(repo):
    assert check(repo, claim(38, ptr("/n"))) == "PASS"


def test_pointer_nested_array_index(repo):
    assert check(repo, claim(10, ptr("/a/b/0"))) == "PASS"


def test_pointer_missing_key(repo):
    assert check(repo, claim(38, ptr("/nope"))) == "pointer-missing"


def test_pointer_index_out_of_range_and_bad_index(repo):
    assert check(repo, claim(1, ptr("/a/b/9"))) == "pointer-missing"
    assert check(repo, claim(1, ptr("/a/b/01"))) == "pointer-missing"
    assert check(repo, claim(1, ptr("/a/b/-"))) == "pointer-missing"
    assert check(repo, claim(1, ptr("/a/b/x"))) == "pointer-missing"


def test_pointer_escapes(repo):
    assert check(repo, claim(7, ptr("/a~1b"))) == "PASS"
    assert check(repo, claim(9, ptr("/m~0n"))) == "PASS"


def test_pointer_without_leading_slash(repo):
    assert check(repo, claim(38, ptr("n"))) == "pointer-missing"


def test_pointer_into_scalar(repo):
    assert check(repo, claim(38, ptr("/n/x"))) == "pointer-missing"


def test_pointer_invalid_json_source(repo):
    assert check(repo, claim(1, ptr("/n"), path="bad.json")) == "pointer-missing"


def test_pointer_to_container_not_a_number(repo):
    assert check(repo, claim(1, ptr("/obj"))) == "not-a-number"
    assert check(repo, claim(1, ptr(""))) == "not-a-number"


def test_pointer_to_bool_and_null_not_a_number(repo):
    assert check(repo, claim(1, ptr("/t"))) == "not-a-number"
    assert check(repo, claim(0, ptr("/nul"))) == "not-a-number"


def test_exact_float_is_decimal_exact(repo):
    assert check(repo, claim(Decimal("0.942"), ptr("/pct"))) == "PASS"
    assert check(repo, claim(Decimal("0.9420001"), ptr("/pct"))) == "value-mismatch"
    assert check(repo, claim(Decimal("1234567.891"), ptr("/big"))) == "PASS"


def test_int_vs_float_equal(repo):
    assert check(repo, claim(Decimal("38.0"), ptr("/n"))) == "PASS"


# ---------------------------------------------------------------- regex


def test_regex_hit(repo):
    assert check(repo, claim(38, rx(r"Processes (\d+) vessels"), path="README.md")) == "PASS"


def test_regex_no_match(repo):
    assert check(repo, claim(38, rx(r"Handles (\d+) boats"), path="README.md")) == "regex-no-match"


def test_regex_zero_or_two_groups(repo):
    assert check(repo, claim(38, rx(r"Processes \d+"), path="README.md")) == "regex-bad-groups"
    assert check(repo, claim(38, rx(r"(Processes) (\d+)"), path="README.md")) == "regex-bad-groups"


def test_regex_invalid_pattern(repo):
    assert check(repo, claim(38, rx(r"(\d+"), path="README.md")) == "regex-bad-groups"


def test_regex_nonparticipating_group(repo):
    assert check(repo, claim(38, rx(r"(zzz)?Processes"), path="README.md")) == "regex-no-match"


def test_regex_capture_not_a_number(repo):
    assert check(repo, claim(38, rx(r"(Processes)"), path="README.md")) == "not-a-number"


def test_regex_wrong_number(repo):
    assert check(repo, claim(39, rx(r"Processes (\d+) vessels"), path="README.md")) == "value-mismatch"


def test_regex_partial_capture_of_longer_number_fails(repo):
    # 'Total 138 items': capturing only two digits would turn 138 into 13
    assert check(repo, claim(13, rx(r"Total (\d{2})"), path="README.md")) == "partial-number"
    assert check(repo, claim(38, rx(r"Total \d(\d+)"), path="README.md")) == "partial-number"


def test_regex_dropped_sign_fails(repo):
    assert check(repo, claim(38, rx(r"is -(\d+) dollars"), path="README.md")) == "partial-number"
    assert check(repo, claim(-38, rx(r"is (-\d+) dollars"), path="README.md")) == "PASS"
    assert check(repo, claim(38, rx(r"is (-\d+) dollars"), path="README.md")) == "value-mismatch"


def test_regex_range_hyphen_is_not_a_sign(repo):
    assert check(repo, claim(20, rx(r"Range 10-(\d+)"), path="README.md")) == "PASS"


def test_regex_decimal_fraction_partial_fails(repo, tmp_path):
    (tmp_path / "f.txt").write_text("rate 3.75 percent", encoding="utf-8")
    assert check(tmp_path, claim(3, rx(r"rate (\d)"), path="f.txt")) == "partial-number"
    assert check(tmp_path, claim(Decimal("3.75"), rx(r"rate ([\d.]+)"), path="f.txt")) == "PASS"


# ---------------------------------------------------------------- line


def test_line_hit(repo):
    # the claim value is the first number inside `expected`, so the number leads the text
    assert check(repo, claim(38, line(2, "38 vessels"), path="README.md")) == "PASS"


def test_line_out_of_range(repo):
    assert check(repo, claim(38, line(99, "38 vessels"), path="README.md")) == "line-out-of-range"


def test_line_text_mismatch(repo):
    assert check(repo, claim(38, line(2, "39 vessels"), path="README.md")) == "line-text-mismatch"
    assert check(repo, claim(38, line(1, "38 vessels"), path="README.md")) == "line-text-mismatch"


def test_line_number_inside_longer_number_fails(repo):
    # line 7 is 'Total 138 items'; '38 items' is a substring but not the number 38
    assert check(repo, claim(38, line(7, "38 items"), path="README.md")) == "partial-number"
    assert check(repo, claim(138, line(7, "138 items"), path="README.md")) == "PASS"


def test_line_wrong_value_for_text(repo):
    assert check(repo, claim(39, line(2, "38 vessels"), path="README.md")) == "value-mismatch"


def test_line_expected_without_number(repo):
    assert check(repo, claim(38, line(2, "vessels"), path="README.md")) == "not-a-number"


def test_line_negative_number(repo):
    assert check(repo, claim(-38, line(4, "-38 dollars"), path="README.md")) == "PASS"
    assert check(repo, claim(38, line(4, "38 dollars"), path="README.md")) == "partial-number"


def test_line_crlf(tmp_path):
    (tmp_path / "w.txt").write_bytes(b"a\r\nb 5 c\r\n")
    assert check(tmp_path, claim(5, line(2, "5 c"), path="w.txt")) == "PASS"


# ---------------------------------------------------------------- matches


def test_exact_string(repo):
    assert check(repo, claim("hello", ptr("/s"))) == "PASS"  # trimmed
    assert check(repo, claim("Hello", ptr("/s"))) == "value-mismatch"
    assert check(repo, claim("hello", ptr("/s"), {"kind": "rounded", "decimals": 1})) == "not-a-number"


def test_string_claim_against_number_source(repo):
    assert check(repo, claim("38", ptr("/n"))) == "PASS"
    assert check(repo, claim("39", ptr("/n"))) == "value-mismatch"
    assert check(repo, claim("true", ptr("/t"))) == "value-mismatch"


def test_numeric_claim_against_string_source(repo):
    assert check(repo, claim(30, ptr("/a/b/2"))) == "PASS"
    assert check(repo, claim(1234, ptr("/str_num"))) == "PASS"      # comma stripped
    assert check(repo, claim(38, ptr("/money"))) == "PASS"          # $ stripped
    assert check(repo, claim(Decimal("94.2"), ptr("/ratio"))) == "PASS"  # % stripped
    assert check(repo, claim(Decimal("0.942"), ptr("/ratio"))) == "value-mismatch"  # no silent /100


def test_commas_must_be_thousands_separators(tmp_path):
    (tmp_path / "d.json").write_text('{"x": "1,2", "y": "12,34", "z": "1,234.5"}', encoding="utf-8")
    assert check(tmp_path, claim(12, ptr("/x"), path="d.json")) == "not-a-number"
    assert check(tmp_path, claim(1234, ptr("/y"), path="d.json")) == "not-a-number"
    assert check(tmp_path, claim(Decimal("1234.5"), ptr("/z"), path="d.json")) == "PASS"


def test_rounded_pass_and_fail(repo):
    m = {"kind": "rounded", "decimals": 2}
    # source 0.942 rounds half-up to 0.94
    assert check(repo, claim(Decimal("0.94"), ptr("/pct"), m)) == "PASS"
    assert check(repo, claim(Decimal("0.95"), ptr("/pct"), m)) == "value-mismatch"


def test_rounded_boundary_via_files(tmp_path):
    (tmp_path / "d.json").write_text('{"x": 0.945, "y": 2.5}', encoding="utf-8")
    r2 = {"kind": "rounded", "decimals": 2}
    assert check(tmp_path, claim(Decimal("0.95"), ptr("/x"), r2, "d.json")) == "PASS"
    assert check(tmp_path, claim(Decimal("0.94"), ptr("/x"), r2, "d.json")) == "value-mismatch"
    r0 = {"kind": "rounded", "decimals": 0}
    assert check(tmp_path, claim(3, ptr("/y"), r0, "d.json")) == "PASS"
    assert check(tmp_path, claim(2, ptr("/y"), r0, "d.json")) == "value-mismatch"


def test_range_pass_and_fail(repo):
    m = {"kind": "range", "min": 30, "max": 40}
    assert check(repo, claim(38, ptr("/n"), m)) == "PASS"
    assert check(repo, claim(50, ptr("/n"), m)) == "out-of-range"           # claim outside
    assert check(repo, claim(38, ptr("/n"), {"kind": "range", "min": 1, "max": 5})) == "out-of-range"  # source outside
    assert check(repo, claim(38, ptr("/n"), {"kind": "range", "min": 38, "max": 38})) == "PASS"  # closed interval
    assert check(repo, claim(38, ptr("/n"), {"kind": "range", "min": 40, "max": 30})) == "out-of-range"


# ---------------------------------------------------------------- paths + secrets


def test_dotdot_escape_fails(repo):
    assert check(repo, claim(1, ptr("/n"), path="../data.json")) == "path-unsafe"
    assert check(repo, claim(1, ptr("/n"), path="sub/../../data.json")) == "path-unsafe"
    assert check(repo, claim(1, ptr("/n"), path="sub\\..\\..\\data.json")) == "path-unsafe"


def test_absolute_path_fails(repo):
    assert check(repo, claim(1, ptr("/n"), path=str(repo / "data.json"))) == "path-unsafe"
    assert check(repo, claim(1, ptr("/n"), path="/etc/passwd")) == "path-unsafe"
    assert check(repo, claim(1, ptr("/n"), path="C:\\Windows\\win.ini")) == "path-unsafe"
    assert check(repo, claim(1, ptr("/n"), path="\\\\server\\share\\x")) == "path-unsafe"


def test_env_source_refused(repo):
    assert check(repo, claim(38, line(1, "TOKEN=38"), path=".env")) == "secret-file"
    for name in ("sub/.env.local", "id_rsa", "server.pem", "api.key", "my_secrets.json", "aws_credentials.txt",
                 ".git/config", "a/.git/HEAD"):
        assert check(repo, claim(1, ptr("/n"), path=name)) == "secret-file", name


def test_symlink_out_of_repo_fails(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "o.json").write_text('{"n": 38}', encoding="utf-8")
    link = repo / "link.json"
    try:
        os.symlink(outside / "o.json", link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    assert check(repo, claim(38, ptr("/n"), path="link.json")) == "path-unsafe"


def test_symlink_to_secret_inside_repo_refused(repo):
    link = repo / "innocent.json"
    try:
        os.symlink(repo / ".env", link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    assert check(repo, claim(38, line(1, "TOKEN=38"), path="innocent.json")) == "secret-file"


def test_file_missing_and_directory(repo):
    assert check(repo, claim(1, ptr("/n"), path="nope.json")) == "file-missing"
    assert check(repo, claim(1, ptr("/n"), path="sub")) == "file-missing"


def test_binary_file_unreadable(repo):
    (repo / "b.bin").write_bytes(b"\xff\xfe\x00\x01")
    assert check(repo, claim(1, ptr("/n"), path="b.bin")) == "file-unreadable"


def test_secret_value_never_printed(repo, capsys):
    cf = repo / "claims.json"
    cf.write_text(json.dumps({"version": "1", "claims": [claim(38, line(1, "TOKEN=38"), path=".env")]}), encoding="utf-8")
    assert V.run(str(cf), str(repo)) == 1
    out = capsys.readouterr().out
    assert "TOKEN" not in out


# ---------------------------------------------------------------- document level


def _write(tmp, claims):
    p = tmp / "claims.json"
    p.write_text(json.dumps({"version": "1", "claims": claims}), encoding="utf-8")
    return str(p)


def test_run_pass_and_exit_codes(repo, capsys):
    p = _write(repo, [claim(38, ptr("/n"))])
    assert V.run(p, str(repo)) == 0
    assert "PASS c01" in capsys.readouterr().out


def test_run_fail_reports_id_and_reason(repo, capsys):
    p = _write(repo, [claim(39, ptr("/n"))])
    assert V.run(p, str(repo)) == 1
    out = capsys.readouterr().out
    assert "FAIL c01 value-mismatch" in out and "expected 39, found 38" in out


def test_run_json_output(repo, capsys):
    p = _write(repo, [claim(39, ptr("/n"))])
    assert V.run(p, str(repo), as_json=True) == 1
    body = json.loads(capsys.readouterr().out)
    assert body["ok"] is False and body["errors"][0]["rule"] == "value-mismatch" and body["errors"][0]["id"] == "c01"


def test_one_bad_claim_fails_whole_run(repo):
    good, bad = claim(38, ptr("/n"), cid="c01"), claim(39, ptr("/n"), cid="c02")
    assert V.run(_write(repo, [good, bad]), str(repo)) == 1


def test_duplicate_ids_rejected(repo):
    p = _write(repo, [claim(38, ptr("/n")), claim(38, ptr("/n"))])
    assert V.run(p, str(repo)) == 1


def test_schema_invalid_claims_rejected(repo):
    p = repo / "claims.json"
    p.write_text(json.dumps({"version": "1", "claims": [{"id": "c01"}]}), encoding="utf-8")
    assert V.run(str(p), str(repo)) == 1


def test_missing_claims_file_and_repo_exit_2(repo):
    with pytest.raises(C.DailiesError):
        V.run(str(repo / "none.json"), str(repo))
    p = _write(repo, [])
    assert V.run(p, str(repo / "no-such-dir")) == 2
    assert V.main(["--claims", str(repo / "none.json"), "--repo", str(repo)]) == 2


def test_empty_claims_pass(repo):
    assert V.run(_write(repo, []), str(repo)) == 0


def test_bool_claim_value_rejected_by_schema(repo):
    assert V.run(_write(repo, [claim(True, ptr("/t"))]), str(repo)) == 1


def test_sample_example_passes():
    root = Path(__file__).resolve().parent.parent / "examples" / "sample"
    assert V.run(str(root / "claims.json"), str(root / "sample_repo")) == 0

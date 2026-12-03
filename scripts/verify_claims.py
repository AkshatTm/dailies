#!/usr/bin/env python3
"""Evidence lock: re-read every claim's source file and fail on any missing or mismatched value.

    verify_claims.py --claims .dailies/<slug>/claims.json --repo . [--json]

Exit codes: 0 all claims pass, 1 any claim fails, 2 usage or I/O error.

Reason codes: file-missing, file-unreadable, path-unsafe, secret-file, pointer-missing, regex-no-match,
regex-bad-groups, line-out-of-range, line-text-mismatch, not-a-number, partial-number, value-mismatch,
out-of-range, duplicate-id, self-citation, schema.
Warning: coarse-rounding.
"""
from __future__ import annotations

import argparse
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

FIXES = {
    "file-missing": "point source.path at a file that exists in the repo (repo-relative)",
    "file-unreadable": "use a UTF-8 text file under 5 MB",
    "path-unsafe": "use a repo-relative path without '..', drive letters or leading slashes",
    "secret-file": "claims cannot cite secret-like files (.env*, *.pem, *.key, id_*, *secret*, *credentials*, .git/)",
    "pointer-missing": "check the JSON pointer against the file (RFC 6901; escape '/' as ~1 and '~' as ~0)",
    "regex-no-match": "the pattern found nothing; test it against the file text",
    "regex-bad-groups": "the regex must be valid and have exactly one capture group",
    "line-out-of-range": "the file has fewer lines than the locator expects; re-read the file",
    "line-text-mismatch": "the line no longer contains `expected`; update the locator or the claim",
    "not-a-number": "the located text is not a plain number; adjust the locator or the claim value type",
    "partial-number": "the locator selects only part of a longer number; widen or anchor the pattern",
    "value-mismatch": "update claims.json to the value in the source (or fix the source), then re-plan on-screen text",
    "out-of-range": "the source or claim value lies outside min..max",
    "duplicate-id": "claim ids must be unique",
    "schema": "match schemas/claims.schema.json",
    "self-citation": "cite a file from the project itself, never a Dailies planning file",
}


class Fail(Exception):
    def __init__(self, code: str, message: str, expected: Any = None, found: Any = None):
        super().__init__(message)
        self.code, self.message, self.expected, self.found = code, message, expected, found


def _short(v: Any, n: int = 80) -> str:
    s = v if isinstance(v, str) else (C.fmt_num(v) if isinstance(v, Decimal) else repr(v))
    s = C.redact(s.replace("\n", " "))
    return s if len(s) <= n else s[: n - 3] + "..."


# --------------------------------------------------------------------------- locators


def _unescape_pointer_token(tok: str) -> str:
    return tok.replace("~1", "/").replace("~0", "~")


def resolve_pointer(doc: Any, pointer: str) -> Any:
    """RFC 6901 lookup. Raises Fail('pointer-missing')."""
    if pointer == "":
        return doc
    if not pointer.startswith("/"):
        raise Fail("pointer-missing", f"pointer must be empty or start with '/': {pointer!r}")
    cur = doc
    for raw in pointer[1:].split("/"):
        tok = _unescape_pointer_token(raw)
        if isinstance(cur, dict):
            if tok not in cur:
                raise Fail("pointer-missing", f"key {tok!r} not found at {pointer}")
            cur = cur[tok]
        elif isinstance(cur, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", tok):
                raise Fail("pointer-missing", f"{tok!r} is not a valid array index at {pointer}")
            idx = int(tok)
            if idx >= len(cur):
                raise Fail("pointer-missing", f"index {idx} out of range (length {len(cur)}) at {pointer}")
            cur = cur[idx]
        else:
            raise Fail("pointer-missing", f"cannot descend into a scalar at {pointer}")
    return cur


def locate(claim: dict, text: str) -> tuple[str, Any]:
    """Apply the locator. Returns (kind, raw) where raw is a JSON scalar (json-pointer) or text (regex/line)."""
    loc = claim["source"]["locator"]
    kind = loc["kind"]
    if kind == "json-pointer":
        try:
            doc = C.loads_json(text)
        except ValueError as e:
            raise Fail("pointer-missing", f"source is not valid JSON: {e}")
        return kind, resolve_pointer(doc, loc["value"])
    if kind == "regex":
        try:
            rx = re.compile(loc["value"], re.MULTILINE)
        except re.error as e:
            raise Fail("regex-bad-groups", f"invalid regex: {e}")
        if rx.groups != 1:
            raise Fail("regex-bad-groups", f"regex must have exactly one capture group, found {rx.groups}")
        m = rx.search(text)
        if not m or m.group(1) is None:
            raise Fail("regex-no-match", "regex matched nothing in the file")
        cap = m.group(1)
        lead = len(cap) - len(cap.lstrip(" " + C._CURRENCY))
        trail = len(cap) - len(cap.rstrip(" %"))
        s0, e0 = m.start(1) + lead, m.end(1) - trail
        if s0 < e0 and C.is_partial_number(text, s0, e0):
            raise Fail("partial-number", f"capture {cap!r} is only part of a longer number in the source",
                       found=text[max(0, s0 - 10): e0 + 10])
        return kind, cap
    if kind == "line":
        lines = re.split(r"\r\n|\n|\r", text)
        n = loc["line"]
        if n < 1 or n > len(lines):
            raise Fail("line-out-of-range", f"line {n} requested but file has {len(lines)} lines")
        line = lines[n - 1]
        exp = loc["expected"]
        hit = False
        partial = False
        pos = line.find(exp)
        while pos != -1:
            if C.is_partial_number(line, pos, pos + len(exp)):
                partial = True
            else:
                hit = True
                break
            pos = line.find(exp, pos + 1)
        if not hit:
            if partial:
                raise Fail("partial-number", f"line {n} contains the expected text only inside a longer number",
                           found=line.strip())
            raise Fail("line-text-mismatch", f"line {n} does not contain {exp!r}", found=line.strip())
        return kind, (exp, line)
    raise Fail("regex-bad-groups", f"unknown locator kind {kind!r}")  # pragma: no cover (schema rejects)


# --------------------------------------------------------------------------- matching


def _found_decimal(kind: str, raw: Any) -> Decimal:
    if kind == "line":
        exp, _line = raw
        d = C.first_number(exp)
        if d is None:
            raise Fail("not-a-number", f"no number in expected text {exp!r}")
        return d
    if isinstance(raw, str):
        d = C.parse_number(raw)
        if d is None:
            raise Fail("not-a-number", f"{_short(raw)!r} is not a plain number", found=raw)
        return d
    d = C.to_decimal(raw)
    if d is None:
        raise Fail("not-a-number", f"source value is {type(raw).__name__}, not a number", found=_short(raw))
    return d


def _found_string(kind: str, raw: Any) -> str:
    if kind == "line":
        return raw[1].strip()
    if isinstance(raw, str):
        return raw
    d = C.to_decimal(raw)
    if d is not None:
        return format(d, "f")
    return "<%s>" % type(raw).__name__


def check_claim(claim: dict, repo: Path, claims_file: str | Path | None = None) -> dict:
    """Verify one claim. Returns {id, ok, code, message, expected, found}."""
    cid = claim["id"]
    try:
        if C.is_self_citation(repo, claim["source"]["path"], claims_file):
            raise Fail("self-citation", f"{claim['source']['path']} is a Dailies planning file, not evidence")
        _, text = C.read_repo_text(repo, claim["source"]["path"])
        kind, raw = locate(claim, text)
        value, match = claim["value"], claim["match"]
        if isinstance(value, str):
            if match["kind"] != "exact":
                raise Fail("not-a-number", f"match kind {match['kind']!r} needs a numeric claim value")
            found = _found_string(kind, raw)
            if found.strip() != value.strip():
                raise Fail("value-mismatch", f"expected {_short(value)!r}, found {_short(found)!r}", value, found)
            return {"id": cid, "ok": True, "code": None, "message": "ok", "expected": value, "found": _short(found)}
        want = C.to_decimal(value)
        if want is None:
            raise Fail("not-a-number", "claim value must be a number or a string")
        got = _found_decimal(kind, raw)
        mk = match["kind"]
        if mk == "exact":
            ok = got == want
        elif mk == "rounded":
            n = match["decimals"]
            ok = C.round_half_up(got, n) == C.round_half_up(want, n)
        elif mk == "range":
            lo, hi = C.to_decimal(match["min"]), C.to_decimal(match["max"])
            if lo > hi:
                raise Fail("out-of-range", f"range min {C.fmt_num(lo)} is greater than max {C.fmt_num(hi)}")
            if not (lo <= got <= hi):
                raise Fail("out-of-range", f"source {C.fmt_num(got)} is outside [{C.fmt_num(lo)}, {C.fmt_num(hi)}]",
                           f"{C.fmt_num(lo)}..{C.fmt_num(hi)}", got)
            if not (lo <= want <= hi):
                raise Fail("out-of-range", f"claim value {C.fmt_num(want)} is outside [{C.fmt_num(lo)}, {C.fmt_num(hi)}]",
                           f"{C.fmt_num(lo)}..{C.fmt_num(hi)}", want)
            ok = True
        else:  # pragma: no cover (schema rejects)
            raise Fail("value-mismatch", f"unknown match kind {mk!r}")
        if not ok:
            suffix = f" (rounded to {match['decimals']} places)" if mk == "rounded" else ""
            raise Fail("value-mismatch",
                       f"expected {C.fmt_num(want)}, found {C.fmt_num(got)}{suffix}", C.fmt_num(want), C.fmt_num(got))
        res = {"id": cid, "ok": True, "code": None, "message": "ok",
               "expected": C.fmt_num(want), "found": C.fmt_num(got)}
        if mk == "rounded" and abs(got - want) > abs(got) * Decimal("0.05"):
            res["warning"] = (f"claim value {C.fmt_num(want)} differs from the source {C.fmt_num(got)} by more than 5%; "
                              f"it only passes because match.decimals is coarse")
        return res
    except C.PathRefused as e:
        return {"id": cid, "ok": False, "code": e.code, "message": e.message, "expected": None, "found": None}
    except Fail as e:
        return {"id": cid, "ok": False, "code": e.code, "message": e.message,
                "expected": None if e.expected is None else str(e.expected),
                "found": None if e.found is None else _short(e.found)}


def verify_claims(doc: Any, repo: str | Path, file: str = "claims.json") -> tuple[list[dict], list[dict]]:
    """Return (results, errors). ``errors`` are schema/duplicate-id findings; failed claims are in results."""
    errors = C.schema_errors(doc, "claims", file)
    if errors:
        return [], errors
    seen: set[str] = set()
    results = []
    for idx, claim in enumerate(doc["claims"]):
        if claim["id"] in seen:
            errors.append(C.finding(file, f"/claims/{idx}/id", "duplicate-id", f"claim id {claim['id']} is used twice",
                                    FIXES["duplicate-id"]))
            continue
        seen.add(claim["id"])
        res = check_claim(claim, Path(repo), file if Path(file).is_file() else None)
        res["index"] = idx
        results.append(res)
    return results, errors


def failures_as_findings(results: list[dict], file: str) -> list[dict]:
    out = []
    for r in results:
        if not r["ok"]:
            out.append(C.finding(file, f"/claims/{r['index']}", r["code"], f"{r['id']}: {r['message']}",
                                 FIXES.get(r["code"], ""), id=r["id"]))
    return out


# --------------------------------------------------------------------------- CLI


def run(claims_path: str, repo: str, as_json: bool = False, stream=None) -> int:
    repo_p = Path(repo)
    if not repo_p.is_dir():
        print(f"error: --repo is not a directory: {repo}", file=sys.stderr)
        return C.EXIT_USAGE
    doc = C.load_json(claims_path)
    results, errors = verify_claims(doc, repo_p, str(claims_path))
    errors = errors + failures_as_findings(results, str(claims_path))
    ok = not errors
    warnings = [C.finding(str(claims_path), f"/claims/{r['index']}/match", "coarse-rounding", f"{r['id']}: {r['warning']}",
                          "use a finer match.decimals") for r in results if r.get("warning")]
    if as_json:
        C.emit_report(ok, errors, warnings, True, {"results": results}, stream=stream)
    else:
        for e in errors:
            if e["rule"] in ("schema", "duplicate-id"):
                print(C.format_finding("ERROR", e), file=stream or sys.stdout)
        for r in results:
            if r["ok"]:
                print(f"PASS {r['id']}", file=stream or sys.stdout)
            else:
                print(f"FAIL {r['id']} {r['code']}: {r['message']}. Fix: {FIXES.get(r['code'], '')}",
                      file=stream or sys.stdout)
        for w in warnings:
            print(C.format_finding("WARN", w), file=stream or sys.stdout)
        if ok:
            print(f"OK: {len(results)} claim(s) verified", file=stream or sys.stdout)
    return C.EXIT_OK if ok else C.EXIT_FAIL


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify every claim against the repo (the evidence lock).")
    ap.add_argument("--claims", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    try:
        return run(args.claims, args.repo, args.json)
    except C.DailiesError as e:
        print(f"error: {e}", file=sys.stderr)
        return C.EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())

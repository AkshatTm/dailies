#!/usr/bin/env python3
"""Validate a storyboard + claims pair (the planning half of the evidence lock).

    validate.py --storyboard S --claims C [--repo .] [--json]
    validate.py --extract chat.md --outdir D [--repo .] [--json]

Exit codes: 0 pass, 1 rule failure, 2 usage or I/O error.

Rule codes (section 6 of the PRD): schema, duplicate-id, unknown-claim, unused-claim (warning), duration-sum,
capture-share, ai-share, ai-shot-length, consecutive-fade, bad-reference, vo-too-long, unknown-component,
statcard-literal, statcard-claim, number-lock, exempt-reason, exempt-invalid, on-screen-number, model-credit,
claim-path, extract-missing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

KIT_COMPONENTS = ("Flowchart", "StatCard", "KineticTitle", "ClipSlot", "IllustrationTag", "Captions", "EndCard",
                  "Placeholder")
STATCARD_KEYS = {"claimId", "label", "showSource"}
# Prop keys skipped by the number lock: fixed layout values, plus identifier keys that hold ids, paths and URLs.
LAYOUT_KEYS = {"delay_s", "stagger", "fontSize", "index"}
IDENTIFIER_KEYS = {"claimId", "src", "repoUrl"}
SKIP_KEYS = LAYOUT_KEYS | IDENTIFIER_KEYS
MAX_VO_WORDS = 12


def _scene_path(i: int, *rest: str) -> str:
    return "/".join(["/scenes", str(i), *rest]) if rest else f"/scenes/{i}"


def walk_props(value: Any, path: str) -> Iterator[tuple[str, Any]]:
    """Yield (json-path, scalar) for every string or number inside props, skipping allowlisted keys."""
    if isinstance(value, dict):
        for k, v in value.items():
            if k in SKIP_KEYS:
                continue
            yield from walk_props(v, f"{path}/{k}")
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            yield from walk_props(v, f"{path}/{i}")
    elif isinstance(value, str) or C.to_decimal(value) is not None:
        yield path, value


def numbers_of(value: Any) -> list[Decimal]:
    d = C.to_decimal(value)
    if d is not None:
        return [d]
    return C.find_numbers(value) if isinstance(value, str) else []


def claim_allowed_numbers(claim: dict) -> list[Decimal]:
    if isinstance(claim.get("value"), str):
        return C.find_numbers(claim["value"])
    n = C.display_number(claim)
    return [n] if n is not None else []


def validate(sb: Any, cl: Any, repo: str | Path | None = None, sb_file: str = "storyboard.json",
             cl_file: str = "claims.json") -> dict:
    """Run every rule. Returns {"errors": [...], "warnings": [...], "exemptions": [...]}."""
    errors = C.schema_errors(sb, "storyboard", sb_file) + C.schema_errors(cl, "claims", cl_file)
    warnings: list[dict] = []
    exemptions: list[dict] = []
    if errors:  # rule 1: nothing else is safe to evaluate on a malformed document
        return {"errors": errors, "warnings": warnings, "exemptions": exemptions}

    def err(file, path, rule, msg, fix=""):
        errors.append(C.finding(file, path, rule, msg, fix))

    claims = cl["claims"]
    scenes = sb["scenes"]
    duration = C.to_decimal(sb["duration_s"])

    # ---- rule 2: unique ids, references, unused claims
    claim_by_id: dict[str, dict] = {}
    for i, c in enumerate(claims):
        if c["id"] in claim_by_id:
            err(cl_file, f"/claims/{i}/id", "duplicate-id", f"claim id {c['id']} is used more than once",
                "give every claim a unique id")
        claim_by_id.setdefault(c["id"], c)
    scene_ids: dict[str, int] = {}
    for i, s in enumerate(scenes):
        if s["id"] in scene_ids:
            err(sb_file, _scene_path(i, "id"), "duplicate-id", f"scene id {s['id']} is used more than once",
                "give every scene a unique id")
        scene_ids.setdefault(s["id"], i)
    used: set[str] = set()
    for i, s in enumerate(scenes):
        for j, cid in enumerate(s["claims"]):
            used.add(cid)
            if cid not in claim_by_id:
                err(sb_file, _scene_path(i, "claims", str(j)), "unknown-claim",
                    f"scene {s['id']} lists claim {cid}, which is not in claims.json",
                    "add the claim to claims.json or remove it from the scene")
    for i, c in enumerate(claims):
        if c["id"] not in used:
            warnings.append(C.finding(cl_file, f"/claims/{i}", "unused-claim",
                                      f"claim {c['id']} is not used by any scene", "remove it or list it on a scene"))

    # claim source paths must be plain repo-relative paths (no escapes, no secrets)
    for i, c in enumerate(claims):
        rel = c["source"]["path"]
        try:
            C.safe_resolve(repo, rel) if repo is not None else None
            problem = C.lexical_path_problem(rel)
            if problem:
                raise C.PathRefused("path-unsafe", problem)
            if C.is_secret_relpath(rel):
                raise C.PathRefused("secret-file", "secret-like file")
        except C.PathRefused as e:
            err(cl_file, f"/claims/{i}/source/path", "claim-path", f"{c['id']}: {e.message}",
                "cite a repo-relative file that is not a secret")

    for i, c in enumerate(claims):  # a very wide range proves almost nothing
        m = c["match"]
        v = C.to_decimal(c["value"])
        if m["kind"] == "range" and v is not None and C.to_decimal(m["max"]) - C.to_decimal(m["min"]) > abs(v) * 2:
            warnings.append(C.finding(cl_file, f"/claims/{i}/match", "loose-match",
                                      f"{c['id']}: range {C.fmt_num(C.to_decimal(m['min']))}..{C.fmt_num(C.to_decimal(m['max']))} "
                                      f"is much wider than the value, so it proves little",
                                      "prefer exact or rounded, or tighten min/max"))

    # ---- rule 3: durations
    total = sum((C.to_decimal(s["duration_s"]) for s in scenes), Decimal(0))
    if abs(total - duration) > Decimal("0.5"):
        err(sb_file, "/duration_s", "duration-sum",
            f"scene durations sum to {C.fmt_num(total)} s but duration_s is {C.fmt_num(duration)} s",
            "make the scene durations add up to duration_s (within 0.5 s)")

    # ---- rule 4: capture and ai shares
    cap = sum((C.to_decimal(s["duration_s"]) for s in scenes if s["source"] == "capture"), Decimal(0))
    ai = sum((C.to_decimal(s["duration_s"]) for s in scenes if s["source"] == "ai"), Decimal(0))
    if cap > duration * Decimal("0.10"):
        err(sb_file, "/scenes", "capture-share",
            f"capture scenes total {C.fmt_num(cap)} s, over 10% of {C.fmt_num(duration)} s",
            "shorten or remove capture scenes")
    if ai > duration * Decimal("0.20"):
        err(sb_file, "/scenes", "ai-share",
            f"ai scenes total {C.fmt_num(ai)} s, over 20% of {C.fmt_num(duration)} s",
            "shorten or remove ai scenes")
    for i, s in enumerate(scenes):
        if s["source"] == "ai" and C.to_decimal(s["duration_s"]) > 5:
            err(sb_file, _scene_path(i, "duration_s"), "ai-shot-length",
                f"ai scene {s['id']} is {C.fmt_num(C.to_decimal(s['duration_s']))} s; the maximum is 5 s",
                "shorten the scene to 5 s or less")

    # ---- rule 5: fades and references
    for i in range(len(scenes) - 1):
        if scenes[i]["transition_out"]["type"] == "fade" and scenes[i + 1]["transition_out"]["type"] == "fade":
            err(sb_file, _scene_path(i + 1, "transition_out", "type"), "consecutive-fade",
                f"scenes {scenes[i]['id']} and {scenes[i + 1]['id']} both end with a fade",
                "use a different transition on one of them")
    for i, s in enumerate(scenes):
        to = s["transition_out"].get("to")
        if to is not None and to not in scene_ids:
            err(sb_file, _scene_path(i, "transition_out", "to"), "bad-reference",
                f"transition_out.to points at {to}, which is not a scene", "point at an existing scene id")
        kf = (s.get("ai") or {}).get("keyframe_from")
        if kf is not None and (kf not in scene_ids or kf == s["id"]):
            err(sb_file, _scene_path(i, "ai", "keyframe_from"), "bad-reference",
                f"ai.keyframe_from points at {kf}, which is not another scene", "point at a different, existing scene id")

    # ---- rule 6: vo length
    for i, s in enumerate(scenes):
        vo = s.get("vo")
        if vo is not None and len(vo.split()) > MAX_VO_WORDS:
            err(sb_file, _scene_path(i, "vo"), "vo-too-long",
                f"vo has {len(vo.split())} words; the maximum is {MAX_VO_WORDS}", "tighten the line")

    # ---- rule 7: components and StatCard
    for i, s in enumerate(scenes):
        if s["source"] != "remotion":
            continue
        comp = s["component"]
        if comp not in KIT_COMPONENTS:
            err(sb_file, _scene_path(i, "component"), "unknown-component",
                f"{comp!r} is not a kit component", "use one of: " + ", ".join(KIT_COMPONENTS))
            continue
        if comp == "StatCard":
            props = s["props"]
            extra = sorted(set(props) - STATCARD_KEYS)
            cid = props.get("claimId")
            if not isinstance(cid, str):
                err(sb_file, _scene_path(i, "props", "claimId"), "statcard-literal",
                    "StatCard needs a claimId prop", "set props.claimId to a claim id; never type the number")
            if extra:
                err(sb_file, _scene_path(i, "props"), "statcard-literal",
                    f"StatCard props {extra} are not allowed; the value comes from claims.json by claimId",
                    "remove them and keep only claimId, label and showSource")
            if isinstance(cid, str):
                if cid not in claim_by_id:
                    err(sb_file, _scene_path(i, "props", "claimId"), "unknown-claim",
                        f"StatCard claimId {cid} is not in claims.json", "add the claim or fix the id")
                if cid not in s["claims"]:
                    err(sb_file, _scene_path(i, "props", "claimId"), "statcard-claim",
                        f"StatCard claimId {cid} is not listed in scene {s['id']}'s claims",
                        "add the id to the scene's claims array")

    # ---- rule 8: the number lock
    for i, s in enumerate(scenes):
        allowed: list[Decimal] = []
        for cid in s["claims"]:
            if cid in claim_by_id:
                allowed.extend(claim_allowed_numbers(claim_by_id[cid]))
        exempt: list[Decimal] = []
        for k, ex in enumerate(s.get("exempt_numbers", [])):
            epath = _scene_path(i, "exempt_numbers", str(k))
            nums = numbers_of(ex["value"])
            if not nums:
                err(sb_file, epath + "/value", "exempt-invalid", f"exempt value {ex['value']!r} is not a number",
                    "use a number such as 4 or the word 'four'")
            if not str(ex["reason"]).strip():
                err(sb_file, epath + "/reason", "exempt-reason",
                    f"exempt number {ex['value']!r} has no reason", "write why this number needs no source")
            else:
                for n in nums:
                    exempt.append(n)
                    exemptions.append({"scene": s["id"], "value": ex["value"], "reason": ex["reason"]})
        fields: list[tuple[str, Any]] = []
        if "vo" in s:
            fields.append((_scene_path(i, "vo"), s["vo"]))
        if "props" in s:
            fields.extend(walk_props(s["props"], _scene_path(i, "props")))
        if s["source"] == "title":
            fields.append((_scene_path(i, "title", "text"), s["title"]["text"]))
        if s["source"] == "ai" and s["ai"]["engine"] == "none":  # the beat is shown as a KineticTitle card
            fields.append((_scene_path(i, "beat"), s["beat"]))
        seen_in_fields: list[Decimal] = []
        for path, val in fields:
            for n in numbers_of(val):
                seen_in_fields.append(n)
                if C.number_in(n, allowed) or C.number_in(n, exempt):
                    continue
                err(sb_file, path, "number-lock",
                    f"number {C.fmt_num(n)} in scene {s['id']} is not the display number of any claim on this scene",
                    "add a claim for it and list the claim on the scene, or add it to exempt_numbers with a reason")
        for ex in s.get("exempt_numbers", []):
            for n in numbers_of(ex["value"]):
                if not C.number_in(n, seen_in_fields):
                    warnings.append(C.finding(sb_file, _scene_path(i, "exempt_numbers"), "unused-exemption",
                                              f"exempt number {C.fmt_num(n)} does not appear in scene {s['id']}",
                                              "remove the exemption"))
    end = sb["end_card"]
    for path, val in [("/end_card/cta", end["cta"])] + [(f"/end_card/team/{k}", t) for k, t in enumerate(end["team"])]:
        if numbers_of(val):
            err(sb_file, path, "number-lock",
                f"end_card text {val!r} contains a number, which cannot be sourced there",
                "remove the number, or show it in a scene with a claim")

    # ---- rule 9: each claim's on_screen holds its display number and no other number
    for i, c in enumerate(claims):
        nums = C.find_numbers(c["on_screen"])
        allowed = claim_allowed_numbers(c)
        path = f"/claims/{i}/on_screen"
        if not isinstance(c["value"], str) and allowed:
            if not any(n == allowed[0] for n in nums):
                err(cl_file, path, "on-screen-number",
                    f"{c['id']}: on_screen {c['on_screen']!r} does not contain the display number {C.fmt_num(allowed[0])}",
                    "write the number exactly as value x scale rounded to display.decimals")
        elif isinstance(c["value"], str) and allowed and not all(C.number_in(a, nums) for a in allowed):
            err(cl_file, path, "on-screen-number",
                f"{c['id']}: on_screen does not contain the numbers in value {c['value']!r}", "include the value text")
        extra = [n for n in nums if not C.number_in(n, allowed)]
        if extra:
            err(cl_file, path, "on-screen-number",
                f"{c['id']}: on_screen contains other number(s) {', '.join(C.fmt_num(n) for n in extra)}",
                "one number per claim: split the text into separate claims")

    # ---- rule 10: model credit for AI engines
    for i, s in enumerate(scenes):
        if s["source"] == "ai":
            a = s["ai"]
            if a["engine"] in ("colab", "flow") and not str(a.get("model_credit", "")).strip():
                err(sb_file, _scene_path(i, "ai", "model_credit"), "model-credit",
                    f"ai scene {s['id']} uses engine {a['engine']} but has no model_credit",
                    "name the model that made the shot, e.g. its public model name")
    return {"errors": errors, "warnings": warnings, "exemptions": exemptions}


# --------------------------------------------------------------------------- --extract

_FENCE = re.compile(r"(?P<fence>`{3,}|~{3,})[ \t]*[A-Za-z0-9_+-]*[ \t]*\r?\n(?P<body>.*?)\r?\n?[ \t]*(?P=fence)",
                    re.DOTALL)
EXTRACT_HELP = ("Ask the chat to reply with TWO fenced ```json blocks: first storyboard.json (an object with a "
                "\"scenes\" array), then claims.json (an object with a \"claims\" array).")


def extract_blocks(text: str) -> tuple[Any | None, Any | None, list[str]]:
    """Return (storyboard, claims, notes) from the first fenced JSON blocks that have `scenes` / `claims`."""
    sb = cl = None
    notes: list[str] = []
    for m in _FENCE.finditer(text):
        body = m.group("body").strip()
        if not body.startswith("{"):
            continue
        try:
            data = C.loads_json(body)
        except ValueError as e:
            notes.append(f"skipped a fenced block that is not valid JSON ({e})")
            continue
        if not isinstance(data, dict):
            continue
        if sb is None and "scenes" in data:
            sb = data
        elif cl is None and "claims" in data:
            cl = data
    return sb, cl, notes


def run_extract(chat: str, outdir: str) -> tuple[Path, Path] | tuple[None, list[dict]]:
    try:
        text = Path(chat).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise C.DailiesError(f"cannot read {chat}: {e}")
    sb, cl, notes = extract_blocks(text)
    missing = [n for n, v in (("storyboard (a JSON object with \"scenes\")", sb), ("claims (a JSON object with \"claims\")", cl)) if v is None]
    if missing:
        msg = "no fenced JSON block found for: " + "; ".join(missing)
        return None, [C.finding(str(chat), "/", "extract-missing", msg + ". " + " ".join(notes), EXTRACT_HELP)]
    out = Path(outdir)
    C.write_json_atomic(out / "storyboard.json", sb)
    C.write_json_atomic(out / "claims.json", cl)
    return out / "storyboard.json", out / "claims.json"


# --------------------------------------------------------------------------- CLI


def report(res: dict, as_json: bool, stream=None) -> int:
    ok = not res["errors"]
    notes = [f"NOTE exempt {e['scene']} {e['value']!r}: {e['reason']}" for e in res["exemptions"]]
    if as_json:
        C.emit_report(ok, res["errors"], res["warnings"], True, {"exemptions": res["exemptions"]}, stream=stream)
    else:
        C.emit_report(ok, res["errors"], res["warnings"], False, notes=notes, stream=stream)
        if ok:
            print("OK: storyboard and claims pass all rules", file=stream or sys.stdout)
    return C.EXIT_OK if ok else C.EXIT_FAIL


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate storyboard.json and claims.json against the Dailies rules.")
    ap.add_argument("--storyboard")
    ap.add_argument("--claims")
    ap.add_argument("--repo", default=None, help="repo root; used to check claim paths stay inside it")
    ap.add_argument("--extract", help="chat reply (Markdown) holding the two fenced JSON blocks")
    ap.add_argument("--outdir", help="where --extract writes storyboard.json and claims.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    try:
        if args.extract:
            if not args.outdir:
                print("error: --extract needs --outdir", file=sys.stderr)
                return C.EXIT_USAGE
            a, b = run_extract(args.extract, args.outdir)
            if a is None:
                C.emit_report(False, b, [], args.json)
                return C.EXIT_FAIL
            sb_path, cl_path = str(a), str(b)
        else:
            if not (args.storyboard and args.claims):
                print("error: give --storyboard and --claims, or --extract", file=sys.stderr)
                return C.EXIT_USAGE
            sb_path, cl_path = args.storyboard, args.claims
        sb, cl = C.load_json(sb_path), C.load_json(cl_path)
        return report(validate(sb, cl, args.repo, sb_path, cl_path), args.json)
    except C.DailiesError as e:
        print(f"error: {e}", file=sys.stderr)
        return C.EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())

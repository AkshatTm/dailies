#!/usr/bin/env python3
"""Validate a storyboard + claims pair (the planning half of the evidence lock).

    validate.py --storyboard S --claims C [--repo .] [--json]
    validate.py --extract chat.md --outdir D [--repo .] [--json]

Exit codes: 0 pass, 1 rule failure, 2 usage or I/O error.

Rule codes (section 6 of the PRD): schema, duplicate-id, unknown-claim, unused-claim (warning), duration-sum,
capture-share, ai-share, ai-shot-length, consecutive-fade, bad-reference, vo-too-long, unknown-component,
statcard-literal, statcard-claim, number-lock, exempt-reason, exempt-invalid, on-screen-number, model-credit,
claim-path, self-citation, weak-locator, display-affix, display-scale,
display-rounding, end-card-url, screenshot, extract-missing.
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
                  "Placeholder", "Screenshot")
SCREENSHOT_KEYS = {"src", "pan", "fit"}
SCREENSHOT_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
STATCARD_KEYS = {"claimId", "label", "showSource"}
# Prop keys the number lock may skip, and only when the value really is what the key says.
LAYOUT_KEYS = {"delay_s", "stagger", "fontSize", "index"}  # numeric values only
_NO_SPACE = re.compile(r"^\S+$")
_URL = re.compile(r"^(?:https?://)?[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[A-Za-z0-9._~%/#?=&-]*)?$")
MAX_CREDIT_CHARS = 60

# A scale other than 1 must be a recognisable unit conversion, shown by the suffix.
SCALE_SUFFIXES = {
    Decimal("100"): ("%", "percent"),
    Decimal("1000"): ("ms",),
    Decimal("0.001"): ("k", "K", "s", "KB", "kB"),
    Decimal("0.000001"): ("M", "s", "MB", "million"),
    Decimal("0.000000001"): ("B", "G", "s", "GB", "billion"),
    Decimal("0.00001"): ("lakh",),
    Decimal("0.0000001"): ("crore", "Cr"),
}

# A unit or multiplier written right after a number must also be part of how the claim is displayed.
_MARKED = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?(%|percent\b|[x\u00d7](?![A-Za-z])|times\b|[kK](?![A-Za-z])|"
                     r"M(?![A-Za-z])|B(?![A-Za-z])|thousand\b|million\b|billion\b|lakh\b|crore\b)")
_MARKER_FAMILY = {"%": ("%", "percent"), "percent": ("%", "percent"), "x": ("x", "\u00d7", "times"),
                  "\u00d7": ("x", "\u00d7", "times"), "times": ("x", "\u00d7", "times"), "k": ("k", "K", "thousand"),
                  "K": ("k", "K", "thousand"), "thousand": ("k", "K", "thousand"), "M": ("M", "million"),
                  "million": ("M", "million"), "B": ("B", "billion"), "billion": ("B", "billion"),
                  "lakh": ("lakh",), "crore": ("crore", "Cr")}
_LEADING_UNIT = re.compile(r"^\s*(%|percent\b|[x\u00d7](?![A-Za-z])|times\b|[kK](?![A-Za-z])|M(?![A-Za-z])|"
                           r"B(?![A-Za-z])|thousand\b|million\b|billion\b|lakh\b|crore\b)")
_SCALE_WORD_VALUES = {"thousand": Decimal(10**3), "million": Decimal(10**6), "billion": Decimal(10**9),
                      "lakh": Decimal(10**5), "crore": Decimal(10**7)}
MAX_VO_WORDS = 12
_VAGUE = re.compile(r"\b(dozens|hundreds|thousands|millions|billions|lakhs|crores)\b", re.I)


def _scene_path(i: int, *rest: str) -> str:
    return "/".join(["/scenes", str(i), *rest]) if rest else f"/scenes/{i}"


def _skip_prop(key: str, value: Any, repo_url: str) -> bool:
    if key in LAYOUT_KEYS:
        return C.to_decimal(value) is not None
    if key in ("claimId", "src"):  # never drawn as text
        return isinstance(value, str) and bool(_NO_SPACE.match(value))
    if key == "repoUrl":  # drawn on the end card, so it must be exactly the checked end_card.repo_url
        return value == repo_url
    return False


def walk_props(value: Any, path: str, repo_url: str = "") -> Iterator[tuple[str, Any]]:
    """Yield (json-path, scalar) for every string or number inside props, skipping allowlisted values."""
    if isinstance(value, dict):
        for k, v in value.items():
            if _skip_prop(k, v, repo_url):
                continue
            yield from walk_props(v, f"{path}/{k}", repo_url)
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            yield from walk_props(v, f"{path}/{i}", repo_url)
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


def _is_edge_list(value: Any) -> bool:
    return isinstance(value, list) and all(
        isinstance(e, list) and len(e) == 2 and all(isinstance(n, int) and not isinstance(n, bool) for n in e)
        for e in value)


def screenshot_problem(props: dict, repo: str | Path | None) -> str | None:
    """Why a Screenshot's props are not usable, or None. The image is shown as is, so only the file is checked."""
    extra = set(props) - SCREENSHOT_KEYS
    if extra:
        return f"unknown Screenshot prop(s): {', '.join(sorted(extra))}"
    src = props.get("src")
    problem = C.lexical_path_problem(src)
    if problem:
        return f"src {src!r}: {problem}"
    if C.is_secret_relpath(src):
        return f"src {src!r} is a secret-like file"
    if ".dailies" in [p.lower() for p in re.split(r"[\\/]", src)]:
        return f"src {src!r} is inside .dailies/; use a screenshot kept in the project"
    if not src.lower().endswith(SCREENSHOT_SUFFIXES):
        return f"src {src!r} is not a PNG, JPG or WebP file"
    if props.get("pan", "in") not in ("none", "in", "left", "right"):
        return "pan must be none, in, left or right"
    if props.get("fit", "contain") not in ("contain", "cover"):
        return "fit must be contain or cover"
    if repo is not None:
        try:
            if not C.safe_resolve(repo, src).is_file():
                return f"src {src!r} does not exist in the repo"
        except C.PathRefused as e:
            return e.message
    return None


def scene_props_to_check(scene: dict, credits: set[str]) -> dict:
    """Props minus structural values the kit never draws as numbers (Flowchart edges, generated EndCard credits)."""
    props = dict(scene["props"])
    comp = scene.get("component")
    if comp == "Flowchart" and _is_edge_list(props.get("edges")):
        del props["edges"]
    if comp == "EndCard" and isinstance(props.get("credits"), list) and all(c in credits for c in props["credits"]):
        del props["credits"]  # the renderer builds credits from ai.model_credit
    if comp == "Screenshot":  # src is a file path (checked by screenshot_problem), pan and fit are fixed words
        for key in SCREENSHOT_KEYS:
            props.pop(key, None)
    if comp == "Placeholder" and re.fullmatch(r"s[0-9]{2,3}", str(props.get("sceneId", ""))):
        del props["sceneId"]
    return props


def unit_mismatches(text: str, claims: list[dict], exempt: list[Decimal]) -> tuple[str, list[str]]:
    """Find '38%' or '38k' where no claim on the scene displays that unit. Returns (text, problems).

    The returned text has matched scale words removed, so "1.5 million" is not also read as the number 1000000.
    """
    problems: list[str] = []
    drop: list[tuple[int, int]] = []
    for m in _MARKED.finditer(text):
        num = C.parse_number(m.group(1))
        marker = m.group(2)
        if num is None or C.number_in(num, exempt):
            continue
        same = [c for c in claims if C.number_in(num, claim_allowed_numbers(c))]
        if not same:
            continue  # the plain number lock already reports it
        family = _MARKER_FAMILY[marker]
        if any(any(f in C.format_claim(c) for f in family) for c in same):
            if marker in _SCALE_WORD_VALUES:
                drop.append((m.start(2), m.end(2)))
        else:
            problems.append(f"'{m.group(0)}' adds a unit or multiplier that no claim on this scene displays")
    for a, b in reversed(drop):
        text = text[:a] + text[b:]
    return text, problems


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
            if C.is_self_citation(repo, rel, cl_file if Path(cl_file).is_file() else None):
                err(cl_file, f"/claims/{i}/source/path", "self-citation",
                    f"{c['id']}: {rel} is a Dailies planning file, not evidence", "cite a file from the project itself")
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

    # ---- a locator and a display block must not be able to manufacture a number
    for i, c in enumerate(claims):
        loc = c["source"]["locator"]
        if loc["kind"] == "regex":
            literal_group = re.search(r"\((?:\?P<\w+>)?[0-9.,\\]+\)", loc["value"])
            context = re.sub(r"\\[A-Za-z]|\(\?[:=!<]*", "", loc["value"])
            if literal_group and not re.search(r"[A-Za-z]{2,}", context):
                err(cl_file, f"/claims/{i}/source/locator/value", "weak-locator",
                    f"{c['id']}: the regex types the number itself with no surrounding words, so it proves nothing",
                    "capture with \\d+ and anchor on the words around the number")
        disp = c.get("display") or {}
        for key in ("prefix", "suffix"):
            affix = disp.get(key, "").replace("\u00b2", "").replace("\u00b3", "")  # m2, m3 units
            if C.find_numbers(affix):
                err(cl_file, f"/claims/{i}/display/{key}", "display-affix",
                    f"{c['id']}: display.{key} {disp[key]!r} contains a number that no source backs",
                    "keep prefix and suffix to units; give every number its own claim")
        value = C.to_decimal(c["value"])
        if value is None:
            continue
        scale = C.to_decimal(disp.get("scale", 1))
        if scale != 1:
            suffix = disp.get("suffix", "").strip()
            units = next((u for k, u in SCALE_SUFFIXES.items() if k == scale), ())
            if not any(suffix == u or suffix.startswith(u + " ") for u in units):
                err(cl_file, f"/claims/{i}/display/scale", "display-scale",
                    f"{c['id']}: scale {C.fmt_num(scale)} with suffix {suffix!r} is not a unit conversion",
                    "use 100 with '%', 1000 with 'ms', 0.001 with 'k' or 's', 0.000001 with 'M', or scale 1")
        raw, shown = value * scale, C.display_number(c)
        if raw != 0 and shown is not None and abs(shown - raw) > abs(raw) * Decimal("0.05"):
            err(cl_file, f"/claims/{i}/display/decimals", "display-rounding",
                f"{c['id']}: shows {C.fmt_num(shown)} for {C.fmt_num(raw)}, off by more than 5%",
                "raise display.decimals")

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
    ai_max = C.to_decimal(sb.get("ai_share_max", 0.2))
    if ai > duration * ai_max:
        err(sb_file, "/scenes", "ai-share",
            f"ai scenes total {C.fmt_num(ai)} s, over {C.fmt_num(ai_max * 100)}% of {C.fmt_num(duration)} s",
            "shorten or remove ai scenes, or raise ai_share_max (at most 0.4)")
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
            lead = _LEADING_UNIT.match(str(props.get("label", "")))
            if lead and cid in claim_by_id:
                family = _MARKER_FAMILY[lead.group(1)]
                if not any(f in C.format_claim(claim_by_id[cid]) for f in family):
                    err(sb_file, _scene_path(i, "props", "label"), "number-lock",
                        f"label {props['label']!r} starts with a unit that claim {cid} does not display",
                        "put units in the claim's display, not in the label")
            if isinstance(cid, str):
                if cid not in claim_by_id:
                    err(sb_file, _scene_path(i, "props", "claimId"), "unknown-claim",
                        f"StatCard claimId {cid} is not in claims.json", "add the claim or fix the id")
                if cid not in s["claims"]:
                    err(sb_file, _scene_path(i, "props", "claimId"), "statcard-claim",
                        f"StatCard claimId {cid} is not listed in scene {s['id']}'s claims",
                        "add the id to the scene's claims array")

    for i, s in enumerate(scenes):
        if s.get("component") == "Screenshot" and s["source"] == "remotion":
            problem = screenshot_problem(s["props"], repo)
            if problem:
                err(sb_file, _scene_path(i, "props"), "screenshot", f"scene {s['id']}: {problem}",
                    "use props {src: <repo path to an image>, pan?, fit?}")

    # ---- rule 8: the number lock
    repo_url = sb["end_card"]["repo_url"]
    credits = {s["ai"]["model_credit"] for s in scenes if s.get("ai", {}).get("model_credit")}
    for track in ("voiceover", "music"):
        credit = sb.get(track, {}).get("model_credit")
        if credit is not None and ("%" in credit or len(credit) > MAX_CREDIT_CHARS):
            err(sb_file, f"/{track}/model_credit", "model-credit",
                f"model_credit {credit!r} is shown unchecked on the end card, so it may only be a short model name",
                "give just the model's name")
    if not _URL.match(repo_url):
        err(sb_file, "/end_card/repo_url", "end-card-url", f"{repo_url!r} is not a URL", "give the repository URL")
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
            fields.extend(walk_props(scene_props_to_check(s, credits), _scene_path(i, "props"), repo_url))
        if s["source"] == "title":
            fields.append((_scene_path(i, "title", "text"), s["title"]["text"]))
        if s["source"] == "ai" and s["ai"]["engine"] == "none":  # the beat is shown as a KineticTitle card
            fields.append((_scene_path(i, "beat"), s["beat"]))
        seen_in_fields: list[Decimal] = []
        scene_claims = [claim_by_id[cid] for cid in s["claims"] if cid in claim_by_id]
        for path, val in fields:
            if isinstance(val, str):
                val, problems = unit_mismatches(val, scene_claims, exempt)
                for p in problems:
                    err(sb_file, path, "number-lock", f"{p} (scene {s['id']})",
                        "write the number with the same unit as the claim's display")
            for n in numbers_of(val):
                seen_in_fields.append(n)
                if C.number_in(n, allowed) or C.number_in(n, exempt):
                    continue
                vague = _VAGUE.search(val) if isinstance(val, str) else None
                if vague and C.number_in(n, C.find_numbers(vague.group(0))):
                    err(sb_file, path, "number-lock", f"vague quantity '{vague.group(0)}' in scene {s['id']}",
                        "rephrase, or add a claim for the exact number")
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
    end_texts = [("/end_card/cta", end["cta"]), ("/end_card/disclaimer", end.get("disclaimer", ""))]
    for path, val in end_texts + [(f"/end_card/team/{k}", t) for k, t in enumerate(end["team"])]:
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
            credit = str(a.get("model_credit", ""))
            if "%" in credit or len(credit) > MAX_CREDIT_CHARS:
                err(sb_file, _scene_path(i, "ai", "model_credit"), "model-credit",
                    f"model_credit {credit!r} is shown unchecked on the end card, so it may only be a short model name",
                    "give just the model's name")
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

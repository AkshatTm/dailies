#!/usr/bin/env python3
"""Cost preview with a hard cap.

    estimate.py --storyboard S [--max-cu 5] [--max-flow-credits 200] [--rates R] [--gpu L4] [--json]

Exit codes: 0 within caps, 1 invalid storyboard, 2 usage or I/O error, 3 a cap is exceeded.
"""
from __future__ import annotations

import argparse
import math
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

DEFAULT_RATES = Path(__file__).resolve().parent / "rates.json"


def scene_engine(scene: dict) -> str:
    if scene["source"] == "ai":
        return scene["ai"]["engine"]
    return {"remotion": "remotion", "title": "title", "capture": "capture"}[scene["source"]]


def load_rates(path: str | Path | None) -> dict:
    rates = C.load_json(path or DEFAULT_RATES)
    try:
        units = rates["colab"]["units_per_hour"]
        for k in ("gpu_minutes_per_shot", "model_download_minutes"):
            rates["colab"][k]
        rates["flow"]["flow_credits_per_shot"]
        rates["claude"]["scenes_per_session"]
    except (KeyError, TypeError):
        raise C.DailiesError(f"rates file {path or DEFAULT_RATES} is missing required keys (see scripts/rates.json)")
    if not isinstance(units, dict):
        raise C.DailiesError("rates colab.units_per_hour must be an object")
    return rates


def estimate(sb: dict, rates: dict, gpu: str = "L4") -> dict:
    units = rates["colab"]["units_per_hour"]
    if gpu not in units:
        raise C.DailiesError(f"unknown GPU {gpu!r}; known: {', '.join(sorted(units))}")
    rate = C.to_decimal(units[gpu])
    shot_min = C.to_decimal(rates["colab"]["gpu_minutes_per_shot"])
    dl_min = C.to_decimal(rates["colab"]["model_download_minutes"])
    flow_per = C.to_decimal(rates["flow"]["flow_credits_per_shot"])
    per_scene = []
    colab_shots = 0
    flow_credits = Decimal(0)
    cu = Decimal(0)
    for s in sb["scenes"]:
        eng = scene_engine(s)
        c_cu, c_flow = Decimal(0), Decimal(0)
        if eng == "colab":
            c_cu = shot_min / 60 * rate
            colab_shots += 1
        elif eng == "flow":
            c_flow = flow_per
        cu += c_cu
        flow_credits += c_flow
        per_scene.append({"id": s["id"], "engine": eng, "cu": c_cu, "flow_credits": c_flow})
    download_cu = dl_min / 60 * rate if colab_shots else Decimal(0)
    cu += download_cu
    n = len(sb["scenes"])
    sessions = math.ceil(n / int(rates["claude"]["scenes_per_session"])) + 1
    return {"gpu": gpu, "scenes": per_scene, "colab_shots": colab_shots, "download_cu": download_cu,
            "total_cu": cu, "total_flow_credits": flow_credits, "claude_sessions": sessions,
            "rates_checked_on": rates.get("checked_on")}


def check_caps(est: dict, max_cu: Decimal, max_flow: Decimal) -> list[dict]:
    out = []
    if est["total_cu"] > max_cu:
        out.append(C.finding("estimate", "/total_cu", "cap-exceeded",
                             f"estimated {C.fmt_num(round(est['total_cu'], 2))} compute units exceeds --max-cu {C.fmt_num(max_cu)}",
                             "switch some ai shots to engine 'none' or 'flow', or raise --max-cu"))
    if est["total_flow_credits"] > max_flow:
        out.append(C.finding("estimate", "/total_flow_credits", "cap-exceeded",
                             f"estimated {C.fmt_num(est['total_flow_credits'])} Flow credits exceeds --max-flow-credits {C.fmt_num(max_flow)}",
                             "switch some ai shots to engine 'none' or 'colab', or raise --max-flow-credits"))
    return out


def _r2(d: Decimal) -> Decimal:
    return C.round_half_up(d, 2)


def table(est: dict) -> list[str]:
    lines = [f"{'scene':<6} {'engine':<9} {'CU':>7} {'flow credits':>13}"]
    for s in est["scenes"]:
        lines.append(f"{s['id']:<6} {s['engine']:<9} {format(_r2(s['cu']), 'f'):>7} {C.fmt_num(s['flow_credits']):>13}")
    lines.append(f"one-time model download ({est['gpu']}): {format(_r2(est['download_cu']), 'f')} CU")
    lines.append(f"TOTAL: {format(_r2(est['total_cu']), 'f')} CU on {est['gpu']}, "
                 f"{C.fmt_num(est['total_flow_credits'])} Flow credits, "
                 f"{est['claude_sessions']} Claude session(s). Rates checked {est['rates_checked_on']}; re-check before spending.")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Estimate Colab units, Flow credits and Claude sessions for a storyboard.")
    ap.add_argument("--storyboard", required=True)
    ap.add_argument("--max-cu", default="5")
    ap.add_argument("--max-flow-credits", default="200")
    ap.add_argument("--rates")
    ap.add_argument("--gpu", default="L4")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    try:
        try:
            max_cu, max_flow = Decimal(args.max_cu), Decimal(args.max_flow_credits)
        except Exception:
            raise C.DailiesError("--max-cu and --max-flow-credits must be numbers")
        sb = C.load_json(args.storyboard)
        errors = C.schema_errors(sb, "storyboard", args.storyboard)
        if errors:
            C.emit_report(False, errors, [], args.json)
            return C.EXIT_FAIL
        est = estimate(sb, load_rates(args.rates), args.gpu)
    except C.DailiesError as e:
        print(f"error: {e}", file=sys.stderr)
        return C.EXIT_USAGE
    cap_errors = check_caps(est, max_cu, max_flow)
    if args.json:
        C.emit_report(not cap_errors, cap_errors, [], True, {"estimate": est})
    else:
        for line in table(est):
            print(line)
        C.emit_report(not cap_errors, cap_errors, [], False)
    return C.EXIT_COST if cap_errors else C.EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

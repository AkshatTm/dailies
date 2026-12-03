#!/usr/bin/env python3
"""Resumable per-scene manifest.

    manifest.py init  --storyboard S --manifest M
    manifest.py show  --manifest M [--storyboard S]
    manifest.py set   --manifest M --scene s05 --status done --output media/s05.mp4 [--seed n] [--model m]
                      [--cu x] [--flow-credits y] [--error msg]
    manifest.py next  --manifest M [--force s05,s07] [--storyboard S]
    manifest.py reset --manifest M --scene s05

Every subcommand also takes --json.
Exit codes: 0 ok, 1 unknown scene id or bad status, 2 usage or I/O error. Writes are atomic.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

STATUSES = ("planned", "rendering", "done", "failed")


class ManifestError(Exception):
    """Validation failure (exit 1)."""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: str | Path) -> str:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError as e:
        raise C.DailiesError(f"cannot read {path}: {e.strerror}")


def scene_engine(scene: dict) -> str:
    if scene["source"] == "ai":
        return scene["ai"]["engine"]
    return {"remotion": "remotion", "title": "remotion", "capture": "capture"}[scene["source"]]


def new_entry(engine: str) -> dict:
    return {"status": "planned", "engine": engine, "seed": None, "model": None, "output": None,
            "cost": {"cu": Decimal(0), "flow_credits": Decimal(0)}, "attempts": 0, "error": None,
            "updated_at": now()}


def recompute_totals(m: dict) -> None:
    m["totals"] = {
        "cu": sum((C.to_decimal(s["cost"]["cu"]) for s in m["scenes"].values()), Decimal(0)),
        "flow_credits": sum((C.to_decimal(s["cost"]["flow_credits"]) for s in m["scenes"].values()), Decimal(0)),
    }


def save(path: str | Path, m: dict) -> None:
    recompute_totals(m)
    C.write_json_atomic(path, m)


def load(path: str | Path) -> dict:
    m = C.load_json(path)
    errors = C.schema_errors(m, "manifest", str(path))
    if errors:
        raise C.DailiesError(f"{path} is not a valid manifest: {errors[0]['message']}")
    return m


def init(storyboard: str | Path, manifest: str | Path) -> dict:
    sb = C.load_json(storyboard)
    errors = C.schema_errors(sb, "storyboard", str(storyboard))
    if errors:
        raise C.DailiesError(f"{storyboard} is not a valid storyboard: {errors[0]['message']}")
    old = {}
    if Path(manifest).exists():
        old = load(manifest)["scenes"]
    scenes = {}
    for s in sb["scenes"]:
        eng = scene_engine(s)
        prev = old.get(s["id"])
        if prev and prev["status"] == "done" and prev["engine"] == eng:
            scenes[s["id"]] = prev  # keep finished work whose scene still exists unchanged in kind
        else:
            scenes[s["id"]] = new_entry(eng)
            if prev:  # money already spent stays on record, so the cost totals never shrink
                scenes[s["id"]].update(cost=prev["cost"], attempts=prev["attempts"])
    m = {"version": "1", "storyboard_sha256": sha256_file(storyboard), "scenes": scenes,
         "totals": {"cu": Decimal(0), "flow_credits": Decimal(0)}}
    save(manifest, m)
    return m


def set_scene(m: dict, scene: str, status: str | None = None, output: str | None = None, seed: int | None = None,
              model: str | None = None, cu: Decimal | None = None, flow_credits: Decimal | None = None,
              error: str | None = None) -> None:
    if scene not in m["scenes"]:
        raise ManifestError(f"unknown scene id {scene!r}; known: {', '.join(m['scenes'])}")
    if status is not None and status not in STATUSES:
        raise ManifestError(f"bad status {status!r}; use one of: {', '.join(STATUSES)}")
    e = m["scenes"][scene]
    if status is not None:
        if status == "rendering":
            e["attempts"] = int(e["attempts"]) + 1
        e["status"] = status
        if status in ("rendering", "done") and error is None:
            e["error"] = None
    if output is not None:
        e["output"] = output
    if seed is not None:
        e["seed"] = seed
    if model is not None:
        e["model"] = model
    if cu is not None:
        if cu < 0:
            raise ManifestError("--cu must not be negative")
        e["cost"]["cu"] = cu
    if flow_credits is not None:
        if flow_credits < 0:
            raise ManifestError("--flow-credits must not be negative")
        e["cost"]["flow_credits"] = flow_credits
    if error is not None:
        e["error"] = error
    e["updated_at"] = now()


def next_scenes(m: dict, force: list[str] | None = None) -> list[str]:
    force = force or []
    for f in force:
        if f not in m["scenes"]:
            raise ManifestError(f"unknown scene id {f!r} in --force")
    return [sid for sid, e in m["scenes"].items() if e["status"] != "done" or sid in force]


def reset_scene(m: dict, scene: str) -> None:
    if scene not in m["scenes"]:
        raise ManifestError(f"unknown scene id {scene!r}; known: {', '.join(m['scenes'])}")
    e = m["scenes"][scene]
    e["status"], e["output"], e["error"] = "planned", None, None
    e["updated_at"] = now()


def show_lines(m: dict) -> list[str]:
    lines = [f"{'scene':<6} {'status':<10} {'engine':<9} {'tries':>5} {'CU':>7} {'credits':>8}  output"]
    for sid, e in m["scenes"].items():
        lines.append(f"{sid:<6} {e['status']:<10} {e['engine']:<9} {e['attempts']:>5} "
                     f"{C.fmt_num(C.to_decimal(e['cost']['cu'])):>7} {C.fmt_num(C.to_decimal(e['cost']['flow_credits'])):>8}  "
                     f"{e['output'] or ''}")
    t = m["totals"]
    lines.append(f"totals: {C.fmt_num(C.to_decimal(t['cu']))} CU, {C.fmt_num(C.to_decimal(t['flow_credits']))} Flow credits")
    return lines


def _dec(v: str | None) -> Decimal | None:
    if v is None:
        return None
    try:
        d = Decimal(v)
    except InvalidOperation:
        raise C.DailiesError(f"not a number: {v!r}")
    if not d.is_finite():
        raise C.DailiesError(f"not a number: {v!r}")
    return d


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Resumable scene manifest for a Dailies video.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--storyboard", required=True)
    p.add_argument("--manifest", required=True)
    for name in ("show", "next"):
        p = sub.add_parser(name)
        p.add_argument("--manifest", required=True)
        p.add_argument("--storyboard")
    sub.choices["next"].add_argument("--force", default="")
    p = sub.add_parser("set")
    p.add_argument("--manifest", required=True)
    p.add_argument("--scene", required=True)
    p.add_argument("--status")
    p.add_argument("--output")
    p.add_argument("--seed", type=int)
    p.add_argument("--model")
    p.add_argument("--cu")
    p.add_argument("--flow-credits")
    p.add_argument("--error")
    p = sub.add_parser("reset")
    p.add_argument("--manifest", required=True)
    p.add_argument("--scene", required=True)
    for p in sub.choices.values():
        p.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    warnings: list[dict] = []

    def done(text: str, extra: dict) -> int:
        if args.json:
            C.emit_report(True, [], warnings, True, extra)
        else:
            print(text)
        return C.EXIT_OK

    def failed(rule: str, exc: Exception, code: int) -> int:
        if args.json:
            C.emit_report(False, [C.finding(args.manifest, "/", rule, str(exc))], warnings, True)
        else:
            print(f"ERROR {exc}", file=sys.stderr)
        return code

    try:
        if args.cmd == "init":
            m = init(args.storyboard, args.manifest)
            return done(f"initialised {len(m['scenes'])} scene(s) in {args.manifest}", {"manifest": m})
        m = load(args.manifest)
        sbp = getattr(args, "storyboard", None)
        if sbp and sha256_file(sbp) != m["storyboard_sha256"]:
            msg = ("storyboard.json changed since the manifest was created; re-run `manifest.py init` "
                   "and `manifest.py reset` the changed scenes")
            warnings.append(C.finding(args.manifest, "/storyboard_sha256", "storyboard-changed", msg))
            if not args.json:
                print("WARN " + msg, file=sys.stderr)
        if args.cmd == "show":
            return done("\n".join(show_lines(m)), {"manifest": m})
        if args.cmd == "next":
            ids = next_scenes(m, [x.strip() for x in args.force.split(",") if x.strip()])
            return done("\n".join(ids), {"next": ids})
        if args.cmd == "set":
            set_scene(m, args.scene, args.status, args.output, args.seed, args.model, _dec(args.cu),
                      _dec(args.flow_credits), args.error)
        else:
            reset_scene(m, args.scene)
        save(args.manifest, m)
        return done(f"{args.scene}: {m['scenes'][args.scene]['status']}", {"scene": m["scenes"][args.scene]})
    except ManifestError as e:
        return failed("manifest", e, C.EXIT_FAIL)
    except C.DailiesError as e:
        return failed("usage", e, C.EXIT_USAGE)


if __name__ == "__main__":
    raise SystemExit(main())

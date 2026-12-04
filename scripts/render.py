#!/usr/bin/env python3
"""Every Remotion call goes through this script, so paths and --public-dir are never typed by hand.

    render.py setup
    render.py props --workdir .dailies/<slug> [--mode animatic|final]
    render.py video --workdir .dailies/<slug> --composition Animatic|Main-16x9|Main-1x1|Main-4x5|Main-9x16
    render.py still --workdir .dailies/<slug> --composition Main-16x9 --frame <n> --out thumb.png [--scale 0.6667]
    render.py srt   --workdir .dailies/<slug>

Every subcommand but setup first re-runs the evidence lock (validate.py and verify_claims.py) and refuses to
continue if it fails. The kit is installed into a user cache; the plugin folder is never written to.

Exit codes: 0 ok, 1 gate failure, missing media or render failure, 2 usage or I/O error.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import validate as V  # noqa: E402
import verify_claims as VC  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
KIT_SOURCE = PLUGIN_ROOT / "remotion-kit"
COMPOSITIONS = {"Animatic": "animatic", "Main-16x9": "16x9", "Main-1x1": "1x1", "Main-4x5": "4x5",
                "Main-9x16": "9x16"}
CLI_JS = "node_modules/@remotion/cli/remotion-cli.js"
SKIP_COPY = ("node_modules", ".test-dist", "out", "test")


class RenderFailed(Exception):
    """A gate, media or render failure (exit code 1). ``findings`` follow the shared report format."""

    def __init__(self, findings: list[dict]):
        super().__init__("; ".join(f["message"] for f in findings))
        self.findings = findings


def version() -> str:
    return str(C.load_json(PLUGIN_ROOT / ".claude-plugin" / "plugin.json")["version"])


def kit_dir() -> Path:
    """%LOCALAPPDATA%\\dailies\\kit\\<version> on Windows, ~/.dailies/kit/<version> elsewhere.

    DAILIES_HOME overrides the base folder (tests and CI use it).
    """
    base = os.environ.get("DAILIES_HOME")
    if base:
        root = Path(base)
    elif os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        root = Path(os.environ["LOCALAPPDATA"]) / "dailies"
    else:
        root = Path.home() / ".dailies"
    return (root / "kit" / version()).resolve()


def _tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise C.DailiesError(f"{name} is not on PATH; install Node 20 or newer")
    return path


def _run(cmd: list[str], cwd: Path, quiet: bool = False) -> int:
    """Run an external tool. ``quiet`` keeps --json output clean by sending tool chatter to stderr."""
    return subprocess.run(cmd, cwd=cwd, stdout=sys.stderr if quiet else None).returncode


# --------------------------------------------------------------------------- setup


def setup(quiet: bool = False) -> Path:
    target = kit_dir()
    if target == PLUGIN_ROOT or PLUGIN_ROOT in target.parents:
        raise C.DailiesError(f"the kit cache {target} is inside the plugin folder; set DAILIES_HOME elsewhere")
    target.mkdir(parents=True, exist_ok=True)
    shutil.copytree(KIT_SOURCE, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_COPY))
    lock = hashlib.sha256((KIT_SOURCE / "package-lock.json").read_bytes()).hexdigest()
    marker = target / ".installed"
    if (target / CLI_JS).is_file() and marker.is_file() and marker.read_text(encoding="utf-8") == lock:
        return target
    marker.unlink(missing_ok=True)
    if _run([_tool("npm"), "ci", "--no-audit", "--no-fund"], target, quiet) != 0:
        raise RenderFailed([C.finding(str(target), "/", "npm-ci", "npm ci failed in the kit cache",
                                      "read the npm output above, then run `render.py setup` again")])
    marker.write_text(lock, encoding="utf-8")
    return target


def require_kit() -> Path:
    target = kit_dir()
    if not (target / CLI_JS).is_file():
        raise C.DailiesError(f"the render kit is not installed in {target}; run `render.py setup` once")
    return target


# --------------------------------------------------------------------------- workspace


class Workspace:
    def __init__(self, workdir: str | Path, repo: str | Path | None = None):
        self.dir = Path(workdir).resolve()
        if not self.dir.is_dir():
            raise C.DailiesError(f"workdir not found: {self.dir}")
        if repo is not None:
            self.repo = Path(repo).resolve()
        elif self.dir.parent.name == ".dailies":
            self.repo = self.dir.parent.parent
        else:
            raise C.DailiesError("cannot tell which repo this workdir belongs to; pass --repo")
        self.slug = self.dir.name
        self.out = self.dir / "out"
        self.storyboard_path = self.dir / "storyboard.json"
        self.claims_path = self.dir / "claims.json"
        self.storyboard = C.load_json(self.storyboard_path)
        self.claims = C.load_json(self.claims_path)

    def gate(self) -> None:
        """Re-run the evidence lock immediately before anything is rendered."""
        res = V.validate(self.storyboard, self.claims, self.repo, str(self.storyboard_path), str(self.claims_path))
        errors = list(res["errors"])
        if not any(e["rule"] == "schema" for e in errors):
            file = str(self.claims_path)
            results, problems = VC.verify_claims(self.claims, self.repo, file)
            errors += problems + VC.failures_as_findings(results, file)  # failed claims are in results
        if errors:
            raise RenderFailed(errors)

    def brand(self) -> dict:
        rel = self.storyboard["style"]["brand"]
        path = (self.dir / rel).resolve()
        brand = C.load_json(path)
        errors = C.schema_errors(brand, "brand", str(path))
        if errors:
            raise RenderFailed(errors)
        return brand

    def has_file(self, rel: str) -> bool:
        try:
            return C.safe_resolve(self.dir, rel).is_file()
        except C.PathRefused:
            return False


def missing_media(ws: Workspace, mode: str) -> list[str]:
    """Files (relative to the workdir) the storyboard needs for this mode and that do not exist."""
    if mode == "animatic":
        return []  # the animatic draws placeholders
    needed: list[str] = []
    for s in ws.storyboard["scenes"]:
        if s["source"] == "capture" or (s["source"] == "ai" and s["ai"]["engine"] in ("colab", "flow")):
            needed.append(f"media/{s['id']}.mp4")
        elif s["source"] == "remotion" and s["component"] == "ClipSlot":
            needed.append(str(s["props"].get("src", "")))
    return [n for n in needed if not ws.has_file(n)]


def write_props(ws: Workspace, mode: str) -> Path:
    ws.gate()
    props = {"storyboard": ws.storyboard, "claims": ws.claims, "brand": ws.brand(), "mode": mode}
    path = ws.out / "props.json"
    C.write_json_atomic(path, props)
    return path


# --------------------------------------------------------------------------- render


def _check_media(ws: Workspace, mode: str) -> None:
    missing = missing_media(ws, mode)
    if missing:
        raise RenderFailed([C.finding(str(ws.dir), "/" + m, "missing-media", f"missing file: {m}",
                                      "produce it, then render again") for m in missing])


def render(ws: Workspace, kind: str, composition: str, out: Path, extra: list[str], quiet: bool = False,
           browser: str | None = None) -> Path:
    mode = "animatic" if composition == "Animatic" else "final"
    props = write_props(ws, mode)
    _check_media(ws, mode)
    kit = require_kit()
    cmd = [_tool("node"), str(kit / CLI_JS), kind, "src/index.ts", composition, str(out), f"--props={props}",
           f"--public-dir={ws.dir}", *extra]
    if browser:
        cmd.append(f"--browser-executable={Path(browser).resolve()}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)  # a failed render must not leave an old file that looks new
    if _run(cmd, kit, quiet) != 0 or not out.is_file():
        raise RenderFailed([C.finding(str(out), "/", "render", f"Remotion failed to render {composition}",
                                      "read the Remotion output above")])
    return out


def video_path(ws: Workspace, composition: str) -> Path:
    if composition == "Animatic":
        return ws.out / "animatic.mp4"
    return ws.out / f"{ws.slug}-{COMPOSITIONS[composition]}.mp4"


# --------------------------------------------------------------------------- captions


def _js_round(x: float) -> int:
    return math.floor(x + 0.5)  # Math.round, so Python and the kit produce identical timestamps


def _srt_time(seconds: float) -> str:
    ms = _js_round(seconds * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def build_srt(scenes: list[dict]) -> str:
    """One cue per scene with a vo line, scene start to scene end minus 0.2 s (``buildSrt`` in src/srt.ts)."""
    start = 0.0
    cues: list[str] = []
    for scene in scenes:
        duration = float(scene["duration_s"])
        if scene.get("vo"):
            cues.append(f"{len(cues) + 1}\n{_srt_time(start)} --> {_srt_time(start + duration - 0.2)}\n{scene['vo']}\n")
        start += duration
    return "\n".join(cues)


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render a Dailies video.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    for name in ("props", "video", "still", "srt"):
        p = sub.add_parser(name)
        p.add_argument("--workdir", required=True)
        p.add_argument("--repo", help="repo the claims cite (default: the folder holding .dailies/)")
    sub.choices["props"].add_argument("--mode", choices=("animatic", "final"), default="final")
    for name in ("video", "still"):
        sub.choices[name].add_argument("--composition", required=True, choices=list(COMPOSITIONS))
        sub.choices[name].add_argument("--browser-executable")
    still = sub.choices["still"]
    still.add_argument("--frame", type=int, required=True)
    still.add_argument("--out", required=True, help="file name, written into <workdir>/out/")
    still.add_argument("--scale", type=float)
    for p in sub.choices.values():
        p.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()

    def done(text: str, extra: dict) -> int:
        if args.json:
            C.emit_report(True, [], [], True, extra)
        else:
            print(text)
        return C.EXIT_OK

    try:
        if args.cmd == "setup":
            target = setup(args.json)
            return done(f"kit ready in {target}", {"kit": str(target)})
        ws = Workspace(args.workdir, args.repo)
        if args.cmd == "props":
            path = write_props(ws, args.mode)
            _check_media(ws, args.mode)
            return done(f"wrote {path}", {"props": str(path)})
        if args.cmd == "srt":
            ws.gate()
            path = ws.out / f"{ws.slug}.srt"
            C.write_text_atomic(path, build_srt(ws.storyboard["scenes"]))
            return done(f"wrote {path}", {"srt": str(path)})
        if args.cmd == "video":
            out = render(ws, "render", args.composition, video_path(ws, args.composition), [], args.json,
                         args.browser_executable)
        else:
            if Path(args.out).name != args.out:
                raise C.DailiesError("--out is a file name only; it is written into <workdir>/out/")
            extra = [f"--frame={args.frame}"] + ([f"--scale={args.scale}"] if args.scale else [])
            out = render(ws, "still", args.composition, ws.out / args.out, extra, args.json, args.browser_executable)
        return done(f"wrote {out}", {"output": str(out)})
    except RenderFailed as e:
        C.emit_report(False, e.findings, [], args.json, stream=sys.stdout)
        return C.EXIT_FAIL
    except C.DailiesError as e:
        if args.json:
            C.emit_report(False, [C.finding("render.py", "/", "usage", str(e))], [], True)
        else:
            print(f"ERROR {e}", file=sys.stderr)
        return C.EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())

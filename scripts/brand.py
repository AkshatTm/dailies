#!/usr/bin/env python3
"""Extract a brand (colours, fonts, radius, logo) from a repo into brand.json.

    brand.py --repo . --out .dailies/<slug>/brand.json [--json]

Tailwind configs and CSS are parsed with regular expressions and never executed. Every missing field falls back
individually to the neutral dark theme and is marked ``fallback`` in ``sources``. Never fails on a missing brand.
Exit codes: 0 ok, 2 repo path missing or I/O error.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

FALLBACK = {
    "colors": {"bg": "#0B0D10", "fg": "#E6E8EB", "accent": "#4F8CFF", "muted": "#8A94A6"},
    "fonts": {"heading": "Inter", "body": "Inter", "mono": "JetBrains Mono"},
    "radius": 12,
}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__", ".dailies", ".next"}
CSS_DIRS = ("src", "app", "styles")
LOGO_DIRS = ("public", "assets", "docs", "static")
LOGO_NAMES = ("logo.svg", "logo.png")
MAX_CSS_FILES = 40
MAX_BYTES = 512 * 1024

# role -> candidate names, in priority order
TW_COLOR_KEYS = {"bg": ("background", "bg"), "fg": ("foreground", "fg", "text"),
                 "accent": ("primary", "accent", "brand"), "muted": ("muted",)}
CSS_COLOR_VARS = {"bg": ("background",), "fg": ("foreground",), "accent": ("primary", "accent"), "muted": ("muted",)}


# --------------------------------------------------------------------------- colour parsing


def _clamp(x: float, lo: float = 0, hi: float = 255) -> float:
    return max(lo, min(hi, x))


def _hex(r: float, g: float, b: float) -> str:
    return "#%02X%02X%02X" % (round(_clamp(r)), round(_clamp(g)), round(_clamp(b)))


def to_hex(value: str) -> str | None:
    """Convert a CSS colour (hex, rgb(), hsl(), or a bare shadcn 'H S% L%' triplet) to #RRGGBB, else None."""
    v = value.strip().rstrip(";").strip()
    m = re.fullmatch(r"#([0-9a-fA-F]{3,8})", v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h[:3])
        elif len(h) in (6, 8):
            h = h[:6]
        else:
            return None
        return "#" + h.upper()
    m = re.fullmatch(r"rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)\s*(?:[,/]\s*[\d.%]+\s*)?\)", v, re.I)
    if m:
        ch = []
        for g in m.groups():
            ch.append(float(g[:-1]) * 2.55 if g.endswith("%") else float(g))
        return _hex(*ch)
    m = re.fullmatch(r"(?:hsla?\(\s*)?([\d.]+)(?:deg)?[\s,]+([\d.]+)%[\s,]+([\d.]+)%\s*(?:[,/]\s*[\d.%]+\s*)?\)?", v, re.I)
    if m:
        h, s, l = float(m.group(1)) % 360 / 360, _clamp(float(m.group(2)), 0, 100) / 100, _clamp(float(m.group(3)), 0, 100) / 100
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        return _hex(r * 255, g * 255, b * 255)
    return None


def to_px(value: str) -> float | None:
    m = re.fullmatch(r"\s*([\d.]+)\s*(px|rem|em)?\s*", value)
    if not m:
        return None
    n = float(m.group(1))
    return n * 16 if m.group(2) in ("rem", "em") else n


# --------------------------------------------------------------------------- file access


def read(repo: Path, rel: str) -> str | None:
    try:
        p = C.safe_resolve(repo, rel)
        if not p.is_file() or p.stat().st_size > MAX_BYTES:
            return None
        return p.read_text(encoding="utf-8")
    except (C.PathRefused, OSError, UnicodeDecodeError):
        return None


def find_files(repo: Path, dirs: tuple[str, ...], exts: tuple[str, ...], limit: int) -> list[str]:
    out: list[str] = []
    for d in dirs:
        base = repo / d
        if not base.is_dir():
            continue
        for root, subdirs, files in os.walk(base, followlinks=False):
            subdirs[:] = sorted(x for x in subdirs if x not in SKIP_DIRS and not C.is_secret_name(x))
            for f in sorted(files):
                if f.endswith(exts):
                    rel = (Path(root) / f).relative_to(repo).as_posix()
                    if not C.is_secret_relpath(rel):
                        out.append(rel)
                        if len(out) >= limit:
                            return out
    return out


# --------------------------------------------------------------------------- extractors


def tailwind(repo: Path) -> tuple[dict, str | None]:
    """Return ({colors:{role:(hex)}, fonts:{role:name}, radius:px}, config-path)."""
    for name in ("tailwind.config.js", "tailwind.config.ts", "tailwind.config.cjs", "tailwind.config.mjs"):
        text = read(repo, name)
        if text is None:
            continue
        found: dict = {"colors": {}, "fonts": {}, "radius": None}
        for role, keys in TW_COLOR_KEYS.items():
            for key in keys:
                m = re.search(r"""['"]?\b%s['"]?\s*:\s*(?:\{([^{}]*)\}|(['"][^'"]*['"]))""" % re.escape(key), text)
                if not m:
                    continue
                if m.group(2):
                    hx = to_hex(m.group(2).strip("'\""))
                else:
                    inner = m.group(1)
                    pick = (re.search(r"""DEFAULT['"]?\s*:\s*['"]([^'"]+)['"]""", inner)
                            or re.search(r"""['"]?500['"]?\s*:\s*['"]([^'"]+)['"]""", inner)
                            or re.search(r"""['"]([^'"]+)['"]""", inner))
                    hx = to_hex(pick.group(1)) if pick else None
                if hx:
                    found["colors"][role] = hx
                    break
        ff = re.search(r"fontFamily\s*:\s*\{(.*?)\}\s*[,}]", text, re.S)
        if ff:
            for role, keys in (("heading", ("heading", "display")), ("body", ("sans", "body")), ("mono", ("mono",))):
                for key in keys:
                    m = re.search(r"""['"]?\b%s['"]?\s*:\s*\[\s*['"]([^'"]+)['"]""" % key, ff.group(1))
                    if m:
                        found["fonts"][role] = m.group(1).strip()
                        break
        br = re.search(r"borderRadius\s*:\s*\{([^{}]*)\}", text)
        if br:
            for key in ("DEFAULT", "lg", "md"):
                m = re.search(r"""['"]?%s['"]?\s*:\s*['"]([^'"]+)['"]""" % key, br.group(1))
                if m and to_px(m.group(1)) is not None:
                    found["radius"] = to_px(m.group(1))
                    break
            if found["radius"] is None:
                m = re.search(r"""['"]?[\w-]+['"]?\s*:\s*['"]([^'"]+)['"]""", br.group(1))
                if m and to_px(m.group(1)) is not None:
                    found["radius"] = to_px(m.group(1))
        return found, name
    return {"colors": {}, "fonts": {}, "radius": None}, None


def css_vars(repo: Path) -> tuple[dict, dict[str, str]]:
    """First definition wins. Returns ({colors, radius}, {field: 'path --var'})."""
    found: dict = {"colors": {}, "radius": None}
    src: dict[str, str] = {}
    for rel in find_files(repo, CSS_DIRS, (".css",), MAX_CSS_FILES):
        text = read(repo, rel) or ""
        for role, names in CSS_COLOR_VARS.items():
            if role in found["colors"]:
                continue
            for n in names:
                m = re.search(r"--(?:color-)?%s\s*:\s*([^;}]+);" % re.escape(n), text)
                if m and (hx := to_hex(m.group(1))):
                    found["colors"][role] = hx
                    src[role] = f"{rel} --{n}"
                    break
        if found["radius"] is None:
            m = re.search(r"--radius\s*:\s*([^;}]+);", text)
            if m and (px := to_px(m.group(1))) is not None:
                found["radius"] = px
                src["radius"] = f"{rel} --radius"
    return found, src


def title_font(slug: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", slug) if w)


def is_mono(name: str) -> bool:
    return bool(re.search(r"mono|code|courier|consolas", name, re.I))


def fonts_from_code(repo: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """(fontsource, next/font, css font-family) lists of (family, source)."""
    fontsource: list[tuple[str, str]] = []
    pkg = read(repo, "package.json")
    if pkg:
        try:
            deps = json.loads(pkg)
            allv = {**deps.get("dependencies", {}), **deps.get("devDependencies", {})}
            for dep in allv:
                m = re.fullmatch(r"@fontsource(?:-variable)?/(.+)", dep)
                if m:
                    fontsource.append((title_font(m.group(1)), f"package.json {dep}"))
        except (ValueError, AttributeError):
            pass
    nextfont: list[tuple[str, str]] = []
    for rel in find_files(repo, ("app", "src", "pages"), (".ts", ".tsx", ".js", ".jsx"), 40):
        text = read(repo, rel) or ""
        for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*['\"]next/font/google['\"]", text):
            for name in m.group(1).split(","):
                if name.strip():
                    nextfont.append((name.strip().replace("_", " "), f"{rel} next/font/google"))
    cssfont: list[tuple[str, str]] = []
    for rel in find_files(repo, CSS_DIRS, (".css",), MAX_CSS_FILES):
        text = read(repo, rel) or ""
        for m in re.finditer(r"font-family\s*:\s*([^;}]+);", text):
            first = m.group(1).split(",")[0].strip().strip("'\"")
            if first and not first.startswith(("var(", "-apple", "system-ui")) and first.lower() not in (
                    "sans-serif", "serif", "monospace", "inherit"):
                cssfont.append((first, f"{rel} font-family"))
    return fontsource, nextfont, cssfont


def find_logo(repo: Path) -> str | None:
    for d in LOGO_DIRS:
        for n in LOGO_NAMES:
            rel = f"{d}/{n}"
            try:
                p = C.safe_resolve(repo, rel)
            except C.PathRefused:
                continue
            if p.is_file():
                return rel
    return None


# --------------------------------------------------------------------------- assembly


def build_brand(repo: str | Path) -> dict:
    repo = Path(repo)
    tw, tw_path = tailwind(repo)
    css, css_src = css_vars(repo)
    colors, csrc = {}, {}
    for role in ("bg", "fg", "accent", "muted"):
        if role in tw["colors"]:
            colors[role], csrc[role] = tw["colors"][role], f"{tw_path} colors"
        elif role in css["colors"]:
            colors[role], csrc[role] = css["colors"][role], css_src[role]
        else:
            colors[role], csrc[role] = FALLBACK["colors"][role], "fallback"

    fonts, fsrc = {}, {}
    for role, name in tw["fonts"].items():
        fonts[role], fsrc[role] = name, f"{tw_path} fontFamily"
    fontsource, nextfont, cssfont = fonts_from_code(repo)
    sans: list[tuple[str, str]] = []
    for family, where in fontsource + nextfont + cssfont:  # priority order
        if is_mono(family):
            if "mono" not in fonts:
                fonts["mono"], fsrc["mono"] = family, where
        elif not any(family == f for f, _ in sans):
            sans.append((family, where))
    if sans and "heading" not in fonts and "body" not in fonts:
        fonts["heading"], fsrc["heading"] = sans[0]
        fonts["body"], fsrc["body"] = sans[1] if len(sans) > 1 else sans[0]
    if "heading" in fonts and "body" not in fonts:
        fonts["body"], fsrc["body"] = fonts["heading"], fsrc["heading"]
    if "body" in fonts and "heading" not in fonts:
        fonts["heading"], fsrc["heading"] = fonts["body"], fsrc["body"]
    for r in ("heading", "body", "mono"):
        if r not in fonts:
            fonts[r], fsrc[r] = FALLBACK["fonts"][r], "fallback"

    radius, rsrc = FALLBACK["radius"], "fallback"
    if tw["radius"] is not None:
        radius, rsrc = tw["radius"], f"{tw_path} borderRadius"
    elif css["radius"] is not None:
        radius, rsrc = css["radius"], css_src["radius"]
    radius = max(0, min(48, radius))
    radius = int(radius) if float(radius).is_integer() else round(radius, 2)

    logo = find_logo(repo)
    return {"version": "1", "colors": colors, "fonts": fonts, "radius": radius, "logo": logo,
            "sources": {"colors": csrc, "fonts": fsrc, "radius": rsrc, "logo": logo or "fallback"}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Extract brand.json from a repo (Tailwind, CSS variables, fonts, logo).")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    if not Path(args.repo).is_dir():
        print(f"error: --repo is not a directory: {args.repo}", file=sys.stderr)
        return C.EXIT_USAGE
    brand = build_brand(args.repo)
    errors = C.schema_errors(brand, "brand", args.out)
    if errors:  # would be a bug in this script; never write an invalid file
        C.emit_report(False, errors, [], args.json)
        return C.EXIT_FAIL
    try:
        C.write_json_atomic(args.out, brand)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return C.EXIT_USAGE
    if args.json:
        C.emit_report(True, [], [], True, {"brand": brand})
    else:
        fb = [k for k, v in brand["sources"]["colors"].items() if v == "fallback"]
        print(f"wrote {args.out} (fallback colours: {', '.join(fb) or 'none'})")
    return C.EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

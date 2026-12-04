#!/usr/bin/env python3
"""Extract a brand (colours, fonts, radius, logo) from a repo into brand.json.

    brand.py --repo . --out .dailies/<slug>/brand.json [--css PATH ...] [--map accent=--stamp ...]
             [--theme dark|light] [--json]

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
CSS_COLOR_VARS = {"bg": ("background", "bg", "surface"), "fg": ("foreground", "text", "fg"),
                  "accent": ("primary", "accent", "brand"), "muted": ("muted", "text-muted", "muted-foreground")}
APP_DIRS = ("frontend", "web", "client", "site")
APP_GLOBS = ("apps", "packages")
_DARK_BLOCK = re.compile(r"(?:\.dark\b|\[data-theme=['\"]?dark['\"]?\]|prefers-color-scheme\s*:\s*dark)[^{};]*\{")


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


def app_roots(repo: Path) -> list[str]:
    """"" (the repo itself) plus one level of app folders, as path prefixes ending in "/"."""
    out = [""] + [f"{d}/" for d in APP_DIRS if (repo / d).is_dir()]
    for parent in APP_GLOBS:
        if (repo / parent).is_dir():
            out += [f"{parent}/{c.name}/" for c in sorted((repo / parent).iterdir())
                    if c.is_dir() and c.name not in SKIP_DIRS]
    return out


def dark_blocks(css: str) -> str:
    """The text inside every dark-theme block (braces balanced, so nested @media blocks work)."""
    out = []
    for m in _DARK_BLOCK.finditer(css):
        depth, i = 1, m.end()
        while i < len(css) and depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out.append(css[m.end(): i - 1])
    return "\n".join(out)


def css_colour(texts: list[tuple[str, str]], names: tuple[str, ...], theme: str) -> tuple[str, str] | None:
    """(hex, source) for the first parsable definition of one of ``names``; dark-theme values win when asked for."""
    passes = ("dark", "all") if theme == "dark" else ("light",)
    for which in passes:
        for rel, text in texts:
            if which == "dark":
                text = dark_blocks(text)
            elif which == "light":
                dark = dark_blocks(text)
                for part in filter(None, dark.split("\n")):
                    text = text.replace(part, "")
            for n in names:
                for m in re.finditer(r"(?<![\w-])--(?:color-)?%s\s*:\s*([^;}]+)[;}]" % re.escape(n), text):
                    hx = to_hex(m.group(1))
                    if hx:
                        return hx, f"{rel} --{n}"
    return None


def tailwind(repo: Path, prefix: str = "") -> tuple[dict, str | None]:
    """Return ({colors:{role:(hex)}, fonts:{role:name}, radius:px}, config-path)."""
    for name in ("tailwind.config.js", "tailwind.config.ts", "tailwind.config.cjs", "tailwind.config.mjs"):
        name = prefix + name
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


def css_texts(repo: Path, roots: list[str], extra: tuple[str, ...]) -> list[tuple[str, str]]:
    """(path, text) for --css files first, then the CSS under each app folder."""
    rels = list(extra)
    for prefix in roots:
        rels += find_files(repo, tuple(prefix + d for d in CSS_DIRS), (".css",), MAX_CSS_FILES)
    out = []
    for rel in dict.fromkeys(rels):
        text = read(repo, rel)
        if text is not None:
            out.append((rel, re.sub(r"/\*.*?\*/", "", text, flags=re.S)))
    return out


def css_vars(texts: list[tuple[str, str]], theme: str) -> tuple[dict, dict[str, str]]:
    """Returns ({colors, radius}, {field: 'path --var'})."""
    found: dict = {"colors": {}, "radius": None}
    src: dict[str, str] = {}
    for role, names in CSS_COLOR_VARS.items():
        hit = css_colour(texts, names, theme)
        if hit:
            found["colors"][role], src[role] = hit
    for rel, text in texts:
        m = re.search(r"--radius(?:-panel)?\s*:\s*([^;}]+);", text)
        if m and (px := to_px(m.group(1))) is not None:
            found["radius"] = px
            src["radius"] = f"{rel} --radius"
            break
    return found, src


def title_font(slug: str) -> str:
    return " ".join(w.capitalize() for w in re.split(r"[-_]+", slug) if w)


def is_mono(name: str) -> bool:
    return bool(re.search(r"mono|code|courier|consolas", name, re.I))


def fonts_from_code(repo: Path, prefix: str = "") -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """(fontsource, next/font, css font-family) lists of (family, source)."""
    fontsource: list[tuple[str, str]] = []
    pkg = read(repo, prefix + "package.json")
    if pkg:
        try:
            deps = json.loads(pkg)
            allv = {**deps.get("dependencies", {}), **deps.get("devDependencies", {})}
            for dep in allv:
                m = re.fullmatch(r"@fontsource(?:-variable)?/(.+)", dep)
                if m:
                    fontsource.append((title_font(m.group(1)), f"{prefix}package.json {dep}"))
        except (ValueError, AttributeError, TypeError):
            pass
    nextfont: list[tuple[str, str]] = []
    for rel in find_files(repo, tuple(prefix + d for d in ("app", "src", "pages")), (".ts", ".tsx", ".js", ".jsx"), 40):
        text = read(repo, rel) or ""
        for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*['\"]next/font/google['\"]", text):
            for name in m.group(1).split(","):
                if name.strip():
                    nextfont.append((name.strip().replace("_", " "), f"{rel} next/font/google"))
    cssfont: list[tuple[str, str]] = []
    for rel in find_files(repo, tuple(prefix + d for d in CSS_DIRS), (".css",), MAX_CSS_FILES):
        text = read(repo, rel) or ""
        for m in re.finditer(r"font-family\s*:\s*([^;}]+);", text):
            first = m.group(1).split(",")[0].strip().strip("'\"")
            if first and not first.startswith(("var(", "-apple", "system-ui")) and first.lower() not in (
                    "sans-serif", "serif", "monospace", "inherit"):
                cssfont.append((first, f"{rel} font-family"))
    return fontsource, nextfont, cssfont


def find_logo(repo: Path, roots: list[str]) -> str | None:
    for d in [prefix + x for prefix in roots for x in LOGO_DIRS]:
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


def build_brand(repo: str | Path, css_files: tuple[str, ...] = (), overrides: dict[str, str] | None = None,
                theme: str = "dark") -> dict:
    repo = Path(repo)
    roots = app_roots(repo)
    tw, tw_path = {"colors": {}, "fonts": {}, "radius": None}, None
    for prefix in roots:
        tw, tw_path = tailwind(repo, prefix)
        if tw_path:
            break
    css_files = tuple(f.replace("\\", "/") for f in css_files)
    texts = css_texts(repo, roots, css_files)
    css, css_src = css_vars(texts, theme)
    if css_files:  # files named with --css beat everything found by searching
        named, named_src = css_vars([t for t in texts if t[0] in css_files], theme)
        tw["colors"] = {k: v for k, v in tw["colors"].items() if k not in named["colors"]}
        css["colors"].update(named["colors"])
        css_src.update(named_src)
    mapped: dict[str, tuple[str, str]] = {}
    for role, var in (overrides or {}).items():
        hit = css_colour(texts, (var.removeprefix("--"),), theme)
        if not hit:
            raise C.DailiesError(f"--map {role}={var}: no colour value for that variable in the CSS files")
        mapped[role] = (hit[0], "override: " + hit[1])
    colors, csrc = {}, {}
    for role in ("bg", "fg", "accent", "muted"):
        if role in mapped:
            colors[role], csrc[role] = mapped[role]
        elif role in tw["colors"]:
            colors[role], csrc[role] = tw["colors"][role], f"{tw_path} colors"
        elif role in css["colors"]:
            colors[role], csrc[role] = css["colors"][role], css_src[role]
        else:
            colors[role], csrc[role] = FALLBACK["colors"][role], "fallback"

    fonts, fsrc = {}, {}
    for role, name in tw["fonts"].items():
        fonts[role], fsrc[role] = name, f"{tw_path} fontFamily"
    fontsource, nextfont, cssfont = [], [], []
    for prefix in roots:
        a, b, c = fonts_from_code(repo, prefix)
        fontsource, nextfont, cssfont = fontsource + a, nextfont + b, cssfont + c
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

    logo = find_logo(repo, roots)
    return {"version": "1", "colors": colors, "fonts": fonts, "radius": radius, "logo": logo,
            "sources": {"colors": csrc, "fonts": fsrc, "radius": rsrc, "logo": logo or "fallback"}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Extract brand.json from a repo (Tailwind, CSS variables, fonts, logo).")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--css", action="append", default=[], help="CSS file to read first, repo-relative (repeatable)")
    ap.add_argument("--map", action="append", default=[], metavar="ROLE=--var",
                    help="take bg, fg, accent or muted from this CSS variable (repeatable)")
    ap.add_argument("--theme", choices=("dark", "light"), default="dark",
                    help="which theme to read when the CSS has both (default: dark)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    if not Path(args.repo).is_dir():
        print(f"error: --repo is not a directory: {args.repo}", file=sys.stderr)
        return C.EXIT_USAGE
    try:
        overrides = {}
        for item in args.map:
            role, sep, var = item.partition("=")
            if not sep or role not in CSS_COLOR_VARS or not var.startswith("--"):
                raise C.DailiesError(f"--map takes role=--variable with role bg, fg, accent or muted, not {item!r}")
            overrides[role] = var
        for rel in args.css:
            if read(Path(args.repo), rel.replace("\\", "/")) is None:
                raise C.DailiesError(f"--css file not readable inside the repo: {rel}")
        brand = build_brand(args.repo, tuple(args.css), overrides, args.theme)
    except C.DailiesError as e:
        print(f"error: {e}", file=sys.stderr)
        return C.EXIT_USAGE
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

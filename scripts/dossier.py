#!/usr/bin/env python3
"""Build a compact fact dossier for a repo so Claude never has to read the whole thing.

    dossier.py --repo . --out .dailies/<slug>/dossier.md [--max-chars 8000] [--json]

Exit codes: 0 ok, 2 repo path missing or I/O error.
Never opens secret-like files or anything under .git/. The git remote URL is read by asking git, not by opening files.
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import verify_claims as V  # noqa: E402

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".venv", "venv", "__pycache__", ".dailies", ".tox",
             ".pytest_cache", ".next", ".mypy_cache"}
MAX_FILE = 1024 * 1024
MAX_METRIC_FILE = 200 * 1024
MAX_FILES = 6000
MAX_FACTS = 60
LANG = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".ts": "TypeScript",
        ".tsx": "TypeScript", ".go": "Go", ".rs": "Rust", ".java": "Java", ".rb": "Ruby", ".c": "C", ".h": "C",
        ".cpp": "C++", ".cc": "C++", ".cs": "C#", ".php": "PHP", ".swift": "Swift", ".kt": "Kotlin",
        ".ipynb": "Jupyter Notebook", ".html": "HTML", ".css": "CSS", ".scala": "Scala", ".dart": "Dart"}
METRIC_GLOBS = ("eval_results/*", "*/eval_results/*", "*metrics*.json", "*results*.json", "*benchmark*", "*.csv")
ADR_GLOBS = ("docs/adr/*", "docs/decisions/*", "*/docs/adr/*", "*/docs/decisions/*")
DEMO_WORDS = re.compile(r"\b(demo|live|app|try)\b", re.I)
_NUM = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w])")


# --------------------------------------------------------------------------- file walk


def walk_repo(repo: Path) -> list[str]:
    """Repo-relative posix paths of readable, non-binary, non-secret files (sorted, capped)."""
    out: list[str] = []
    for root, dirs, files in os.walk(repo, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not C.is_secret_name(d)
                         and not os.path.islink(os.path.join(root, d)))
        for f in sorted(files):
            p = Path(root) / f
            rel = p.relative_to(repo).as_posix()
            if C.is_secret_relpath(rel) or p.is_symlink():
                continue
            try:
                if p.stat().st_size > MAX_FILE:
                    continue
            except OSError:
                continue
            out.append(rel)
            if len(out) >= MAX_FILES:
                return out
    return out


def read_text(repo: Path, rel: str, limit: int = MAX_FILE) -> str | None:
    """Read a text file safely; None for binary, unreadable or secret files."""
    try:
        p = C.safe_resolve(repo, rel)
        if not p.is_file() or p.stat().st_size > limit:
            return None
        data = p.read_bytes()
    except (C.PathRefused, OSError):
        return None
    if b"\x00" in data[:4096]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def load_json_file(repo: Path, rel: str) -> Any | None:
    t = read_text(repo, rel)
    if t is None:
        return None
    try:
        return C.loads_json(t)
    except ValueError:
        return None


# --------------------------------------------------------------------------- sections


def git_remote(repo: Path) -> str | None:
    try:
        top = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=5)
        if top.returncode != 0 or Path(top.stdout.strip()).resolve() != repo.resolve():
            return None  # not itself a git repo (e.g. a folder inside another repo)
        r = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True,
                           timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    url = r.stdout.strip() if r.returncode == 0 else ""
    return re.sub(r"//[^/@]*@", "//", url) or None  # drop any credentials embedded in the URL


def find_readme(files: list[str]) -> str | None:
    cands = [f for f in files if "/" not in f and re.fullmatch(r"readme(\.(md|markdown|rst|txt))?", f, re.I)]
    return sorted(cands, key=lambda f: (not f.lower().endswith(".md"), f))[0] if cands else None


def project_section(repo: Path, files: list[str], readme: str | None, readme_text: str) -> list[str]:
    pkg = load_json_file(repo, "package.json") if "package.json" in files else None
    pyproject = read_text(repo, "pyproject.toml") if "pyproject.toml" in files else None
    name = desc = lic = None
    if isinstance(pkg, dict):
        name, desc, lic = pkg.get("name"), pkg.get("description"), pkg.get("license")
    if pyproject:
        m = re.search(r'(?m)^name\s*=\s*"([^"]+)"', pyproject)
        name = name or (m.group(1) if m else None)
        m = re.search(r'(?m)^description\s*=\s*"([^"]+)"', pyproject)
        desc = desc or (m.group(1) if m else None)
        m = re.search(r'(?m)^license\s*=\s*(?:\{\s*text\s*=\s*)?"([^"]+)"', pyproject)
        lic = lic or (m.group(1) if m else None)
    if not lic:
        for f in files:
            if re.fullmatch(r"licen[sc]e(\.\w+)?", f, re.I):
                t = (read_text(repo, f) or "").strip().splitlines()
                lic = t[0].strip() if t else None
                break
    if not desc and readme_text:
        desc = first_paragraph(readme_text)
    counts = Counter(LANG[Path(f).suffix.lower()] for f in files if Path(f).suffix.lower() in LANG)
    langs = ", ".join(f"{k} ({v} files)" for k, v in counts.most_common(3)) or "none detected"
    return [
        f"- Name: {name or repo.resolve().name}",
        f"- Description: {clip(desc or 'none found', 200)}",
        f"- Languages: {langs}",
        f"- Licence: {clip(str(lic), 60) if lic else 'none found'}",
        f"- Git remote: {git_remote(repo) or 'none'}",
    ]


def clip(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def strip_md(s: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[`*>#]", "", s).strip()


def first_paragraph(md: str) -> str | None:
    para: list[str] = []
    in_code = False
    for line in md.splitlines():
        if line.strip().startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code:
            continue
        s = line.strip()
        if not s or s.startswith(("#", "![", "<", "|", "---", "[![")):
            if para:
                break
            continue
        para.append(s)
    return strip_md(" ".join(para)) if para else None


def first_sentence(text: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", text.strip())
    return m.group(1) if m else text.strip()


def readme_summary(md: str) -> list[str]:
    if not md:
        return ["(no README found)"]
    lines = md.splitlines()
    title = next((strip_md(l.lstrip("# ")) for l in lines if re.match(r"^#\s+\S", l)), None)
    out = [f"- Title: {clip(title or 'none', 100)}", f"- Intro: {clip(first_paragraph(md) or 'none', 300)}"]
    in_code = False
    for i, l in enumerate(lines):
        if l.strip().startswith(("```", "~~~")):
            in_code = not in_code
        m = None if in_code else re.match(r"^(#{2,4})\s+(.+)", l)
        if not m:
            continue
        body: list[str] = []
        for nxt in lines[i + 1:]:
            if nxt.startswith("#"):
                break
            if nxt.strip() and not nxt.strip().startswith(("```", "|", "![")):
                body.append(nxt.strip())
                if len(" ".join(body)) > 40:
                    break
        out.append(f"- {strip_md(m.group(2))}: {clip(first_sentence(strip_md(' '.join(body))) if body else '', 140)}")
    return out


def demo_url(md: str, pkg_home: str | None) -> str:
    for text, url in re.findall(r"\[([^\]]*)\]\((https?://[^)\s]+)\)", md):
        if DEMO_WORDS.search(text) or DEMO_WORDS.search(re.sub(r"[^A-Za-z0-9]+", " ", url)):
            return url
    return pkg_home or "none found"


def matches_any(rel: str, globs: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(rel, g) for g in globs)


def metrics_files(repo: Path, files: list[str]) -> list[str]:
    out = []
    for f in files:
        if matches_any(f, METRIC_GLOBS) or f.startswith("eval_results/"):
            try:
                if (repo / f).stat().st_size <= MAX_METRIC_FILE:
                    out.append(f)
            except OSError:
                pass
    return out


def metrics_section(repo: Path, mfiles: list[str]) -> list[str]:
    if not mfiles:
        return ["(none found)"]
    out = []
    for f in mfiles[:25]:
        extra = ""
        if f.endswith(".json"):
            d = load_json_file(repo, f)
            if isinstance(d, dict):
                extra = " keys: " + ", ".join(list(d)[:8])
        out.append(f"- {f}{extra}")
    return out


def decision_records(repo: Path, files: list[str]) -> list[str]:
    out = []
    for f in files:
        if f.lower().endswith((".md", ".markdown")) and (matches_any(f, ADR_GLOBS) or re.search(r"(^|/)ADR[^/]*\.md$", f)):
            t = read_text(repo, f) or ""
            m = re.search(r"(?m)^#\s+(.+)", t)
            out.append(f"- {f}: {clip(strip_md(m.group(1)) if m else Path(f).stem, 100)}")
    return out or ["(none found)"]


# --------------------------------------------------------------------------- citable facts


def json_number_rows(doc: Any, base: str = "", limit: int = 15) -> list[tuple[str, Decimal]]:
    rows: list[tuple[str, Decimal]] = []

    def rec(node: Any, ptr: str):
        if len(rows) >= limit:
            return
        if isinstance(node, bool):
            return
        d = C.to_decimal(node)
        if d is not None:
            rows.append((ptr, d))
        elif isinstance(node, dict):
            for k, v in node.items():
                rec(v, ptr + "/" + str(k).replace("~", "~0").replace("/", "~1"))
        elif isinstance(node, list):
            for i, v in enumerate(node[:10]):
                rec(v, f"{ptr}/{i}")

    rec(doc, base)
    return rows


def readme_regex_rows(md: str) -> list[tuple[str, Decimal, str]]:
    """(pattern, value, context) for numbers in README prose; patterns are checked against the README itself."""
    prose: list[str] = []
    in_code = False
    for line in md.splitlines():
        if line.strip().startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code or line.lstrip().startswith("|"):
            continue
        prose.append(line)
    rows: list[tuple[str, Decimal, str]] = []
    seen: set[str] = set()
    for line in prose:
        clean = re.sub(r"\]\([^)]*\)", "]", line)
        clean = re.sub(r"https?://\S+", " ", clean)
        for m in _NUM.finditer(clean):
            # context words either side, widened until the pattern's first match in the README is this number
            before = re.findall(r"[A-Za-z][\w'-]*", clean[: m.start()])
            after = re.findall(r"[A-Za-z][\w'-]*", clean[m.end():])
            for nb, na in ((2, 2), (3, 3), (4, 4), (1, 1)):
                bw, aw = before[-nb:], after[:na]
                if not bw and not aw:
                    continue
                prefix = r"\s+".join(re.escape(w) for w in bw) + r"\s+" if bw else ""
                suffix = r"\s+" + r"\s+".join(re.escape(w) for w in aw) if aw else ""
                pat = f"{prefix}(\\d+(?:\\.\\d+)?){suffix}"
                if "|" in pat or pat in seen:
                    continue
                try:
                    hit = re.search(pat, md, re.M)
                except re.error:
                    continue
                if hit and C.parse_number(hit.group(1)) == Decimal(m.group(1)):
                    seen.add(pat)
                    rows.append((pat, Decimal(m.group(1)), clip(clean.strip(), 60)))
                    break
    return rows


def citable_facts(repo: Path, mfiles: list[str], readme: str | None, readme_text: str) -> list[tuple[str, str, str, str]]:
    cands: list[dict] = []
    for f in mfiles:
        if f.endswith(".json"):
            d = load_json_file(repo, f)
            if d is not None:
                for ptr, val in json_number_rows(d):
                    cands.append({"path": f, "kind": "json-pointer", "loc": ptr, "val": val,
                                  "claim": {"id": "c00", "on_screen": "x", "value": val,
                                            "source": {"path": f, "locator": {"kind": "json-pointer", "value": ptr}},
                                            "match": {"kind": "exact"}}})
    if readme:
        for pat, val, _ctx in readme_regex_rows(readme_text):
            cands.append({"path": readme, "kind": "regex", "loc": pat, "val": val,
                          "claim": {"id": "c00", "on_screen": "x", "value": val,
                                    "source": {"path": readme, "locator": {"kind": "regex", "value": pat}},
                                    "match": {"kind": "exact"}}})
    rows = []
    for c in cands:
        if V.check_claim(c["claim"], repo)["ok"]:  # only rows verify_claims itself accepts
            rows.append((c["path"], c["kind"], c["loc"], C.fmt_num(c["val"])))
        if len(rows) >= MAX_FACTS:
            break
    return rows


def facts_table(rows: list[tuple[str, str, str, str]]) -> list[str]:
    if not rows:
        return ["(no numeric facts found; ask the user which numbers matter)"]
    out = ["| path | locator kind | locator | value |", "| --- | --- | --- | --- |"]
    for p, k, loc, v in rows:
        out.append(f"| {p} | {k} | `{loc}` | {v} |")
    return out


# --------------------------------------------------------------------------- assembly


def build_dossier(repo: str | Path, max_chars: int = 8000) -> str:
    repo = Path(repo)
    files = walk_repo(repo)
    readme = find_readme(files)
    readme_text = (read_text(repo, readme) if readme else "") or ""
    pkg = load_json_file(repo, "package.json") if "package.json" in files else None
    home = pkg.get("homepage") if isinstance(pkg, dict) and isinstance(pkg.get("homepage"), str) else None
    mfiles = metrics_files(repo, files)
    sections: dict[str, list[str]] = {
        "Project": project_section(repo, files, readme, readme_text),
        "README summary": readme_summary(readme_text),
        "Demo URL": [demo_url(readme_text, home)],
        "Metrics": metrics_section(repo, mfiles),
        "Decision records": decision_records(repo, files),
    }
    facts = citable_facts(repo, mfiles, readme, readme_text)

    def render(secs: dict[str, list[str]], fact_rows) -> str:
        parts = ["# Dossier", ""]
        for title, lines in secs.items():
            parts += [f"## {title}", *lines, ""]
        parts += ["## Citable facts", *facts_table(fact_rows), ""]
        return "\n".join(parts)

    text = render(sections, facts)
    # trim lowest priority first; citable facts last
    for title in ("Decision records", "Metrics", "README summary"):
        while len(text) > max_chars and len(sections[title]) > 1:
            sections[title].pop()
            text = render(sections, facts)
        if len(text) > max_chars:
            sections[title] = ["(trimmed)"]
            text = render(sections, facts)
    while len(text) > max_chars and facts:
        facts = facts[:-1]
        text = render(sections, facts)
    if len(text) > max_chars:  # last resort: hard cut so the cap always holds
        text = text[: max_chars - 1].rstrip() + "…"
    return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write a compact repo fact dossier (dossier.md).")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-chars", type=int, default=8000)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    C.require_jsonschema()
    repo = Path(args.repo)
    if not repo.is_dir():
        print(f"error: --repo is not a directory: {args.repo}", file=sys.stderr)
        return C.EXIT_USAGE
    if args.max_chars < 500:
        print("error: --max-chars must be at least 500", file=sys.stderr)
        return C.EXIT_USAGE
    try:
        text = build_dossier(repo, args.max_chars)
        C.write_text_atomic(args.out, text)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return C.EXIT_USAGE
    if args.json:
        C.emit_report(True, [], [], True, {"out": args.out, "chars": len(text)})
    else:
        print(f"wrote {args.out} ({len(text)} chars)")
    return C.EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

"""Shared helpers for the Dailies scripts.

Standard library plus ``jsonschema`` only. No network access.

Exit codes used by every script:
    0 pass, 1 validation or verification failure, 2 usage or I/O error, 3 cost cap exceeded.
"""
from __future__ import annotations

import fnmatch
import json
import re
import sys
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterable

EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_COST = 0, 1, 2, 3

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"
MAX_READ_BYTES = 5 * 1024 * 1024


class DailiesError(Exception):
    """Raised for usage or I/O problems (exit code 2)."""


class PathRefused(Exception):
    """Raised when a repo path is unsafe or secret. ``code`` is a stable reason code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- findings


def finding(file: str, path: str, rule: str, message: str, fix: str = "", **extra: Any) -> dict:
    d = {"file": file, "path": path, "rule": rule, "message": message, "fix": fix}
    d.update(extra)
    return d


def format_finding(level: str, f: dict) -> str:
    line = f"{level} {f['file']}:{f['path']} {f['rule']}: {f['message']}"
    if f.get("fix"):
        line += f". Fix: {f['fix']}"
    return line


_DEC_OPEN, _DEC_CLOSE = "@@DAILIES-DEC<", ">DAILIES-DEC@@"


def _mark_decimals(o: Any) -> Any:
    if isinstance(o, Decimal):
        return f"{_DEC_OPEN}{format(o, 'f')}{_DEC_CLOSE}"
    if isinstance(o, dict):
        return {k: _mark_decimals(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_mark_decimals(v) for v in o]
    return o


def dumps_json(data: Any, indent: int | None = 2) -> str:
    """json.dumps that writes Decimal values as exact JSON numbers."""
    text = json.dumps(_mark_decimals(data), indent=indent, ensure_ascii=False)
    return re.sub(r'"@@DAILIES-DEC<(.*?)>DAILIES-DEC@@"', r"\1", text)


def emit_report(ok: bool, errors: list, warnings: list, as_json: bool, extra: dict | None = None,
                notes: Iterable[str] = (), stream=None) -> None:
    stream = stream or sys.stdout
    if as_json:
        body = {"ok": ok, "errors": errors, "warnings": warnings}
        if extra:
            body.update(extra)
        print(dumps_json(body), file=stream)
        return
    for e in errors:
        print(format_finding("ERROR", e), file=stream)
    for w in warnings:
        print(format_finding("WARN", w), file=stream)
    for n in notes:
        print(n, file=stream)


# --------------------------------------------------------------------------- dependencies


def require_jsonschema():
    try:
        import jsonschema  # noqa: F401
        return jsonschema
    except ImportError:
        print("jsonschema is required: run `pip install -r requirements.txt`", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


# --------------------------------------------------------------------------- JSON loading


def _reject_constant(name: str):
    raise ValueError(f"invalid JSON constant {name}")


def loads_json(text: str) -> Any:
    """Parse JSON keeping decimals exact (0.942 stays Decimal('0.942')) and rejecting NaN/Infinity."""
    return json.loads(text, parse_float=Decimal, parse_constant=_reject_constant)


def load_json(path: str | Path) -> Any:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise DailiesError(f"file not found: {p}")
    except (OSError, UnicodeDecodeError) as e:
        raise DailiesError(f"cannot read {p}: {e}")
    try:
        return loads_json(text)
    except ValueError as e:
        raise DailiesError(f"{p} is not valid JSON: {e}")


def write_json_atomic(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(dumps_json(data) + chr(10), encoding="utf-8")
    tmp.replace(p)


def write_text_atomic(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(p)


def load_schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def schema_errors(instance: Any, schema_name: str, file: str) -> list[dict]:
    """Return findings (rule ``schema``) for every JSON Schema violation."""
    jsonschema = require_jsonschema()
    validator = jsonschema.Draft202012Validator(load_schema(schema_name))
    out = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path)):
        ptr = "/" + "/".join(str(p) for p in err.absolute_path) if err.absolute_path else "/"
        out.append(finding(file, ptr, "schema", err.message[:300],
                           "match the schema in schemas/%s.schema.json" % schema_name))
    return out


# --------------------------------------------------------------------------- path + secret safety

SECRET_PATTERNS = (".env*", "*.pem", "*.key", "id_*", "*secret*", "*credentials*", ".netrc", ".npmrc", ".pypirc")

# Dailies' own planning files can never be evidence: citing them would let a number prove itself.
WORKSPACE_FILES = {"claims.json", "storyboard.json", "manifest.json", "dossier.md", "chat.md", "planner-paste.md"}

_TOKEN_PREFIXED = re.compile(r"(?:hf_|sk-|ghp_|gho_|github_pat_|xox[abp]-|AKIA)[A-Za-z0-9_\-]{8,}")
_TOKEN_LONG = re.compile(r"(?<![A-Za-z0-9_+=-])(?=[A-Za-z0-9_+=-]*[A-Za-z])(?=[A-Za-z0-9_+=-]*\d)[A-Za-z0-9_+=-]{32,}")


def redact(text: str) -> str:
    """Blank out token-like strings so a source value is never echoed into logs or the dossier."""
    return _TOKEN_LONG.sub("[redacted]", _TOKEN_PREFIXED.sub("[redacted]", text))


def is_self_citation(repo: str | Path | None, rel: str, claims_file: str | Path | None = None) -> bool:
    """True if ``rel`` is inside .dailies/ or is a planning file sitting next to the claims file."""
    parts = [p.lower() for p in re.split(r"[\\/]", str(rel)) if p and p != "."]
    if ".dailies" in parts:
        return True
    if repo is None or claims_file is None or not parts or parts[-1] not in WORKSPACE_FILES:
        return False
    return (Path(repo) / rel).resolve().parent == Path(claims_file).resolve().parent


def is_secret_name(name: str) -> bool:
    n = name.lower()
    return any(fnmatch.fnmatch(n, pat) for pat in SECRET_PATTERNS)


def is_secret_relpath(rel: str | Path) -> bool:
    """True if any path component is a secret-like name or the path is under ``.git``."""
    parts = [p.rstrip(". ") for p in re.split(r"[\\/]", str(rel)) if p.rstrip(". ")]  # Windows ignores trailing dots
    return any(p.lower() == ".git" or is_secret_name(p) for p in parts)


def lexical_path_problem(rel: Any) -> str | None:
    """Return a reason if ``rel`` is not a plain repo-relative path, without touching the disk."""
    if not isinstance(rel, str) or not rel.strip():
        return "path must be a non-empty string"
    if "\x00" in rel:
        return "path contains a NUL byte"
    if PurePosixPath(rel).is_absolute() or PureWindowsPath(rel).is_absolute() or rel.startswith(("/", "\\")):
        return "absolute paths are not allowed"
    if re.match(r"^[A-Za-z]:", rel):
        return "drive-letter paths are not allowed"
    if ":" in rel:
        return "':' is not allowed (drive letters and alternate data streams)"
    if ".." in re.split(r"[\\/]", rel):
        return "'..' is not allowed"
    return None


def safe_resolve(repo: str | Path, rel: Any) -> Path:
    """Resolve ``rel`` inside ``repo``; raise PathRefused for escapes, symlinks out, or secret files."""
    problem = lexical_path_problem(rel)
    if problem:
        raise PathRefused("path-unsafe", f"{problem}: {rel!r}")
    if is_secret_relpath(rel):
        raise PathRefused("secret-file", f"refusing to open secret-like file: {rel}")
    repo_resolved = Path(repo).resolve()
    resolved = (repo_resolved / rel).resolve()
    try:
        inner = resolved.relative_to(repo_resolved)
    except ValueError:
        raise PathRefused("path-unsafe", f"path resolves outside the repo: {rel}")
    if is_secret_relpath(inner):
        raise PathRefused("secret-file", f"refusing to open secret-like file: {rel}")
    return resolved


def read_repo_text(repo: str | Path, rel: Any) -> tuple[Path, str]:
    """Safely read a UTF-8 text file from the repo. Raises PathRefused (incl. file-missing/file-unreadable)."""
    p = safe_resolve(repo, rel)
    if not p.is_file():
        raise PathRefused("file-missing", f"file not found: {rel}")
    try:
        if p.stat().st_size > MAX_READ_BYTES:
            raise PathRefused("file-unreadable", f"file larger than {MAX_READ_BYTES} bytes: {rel}")
        return p, p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise PathRefused("file-unreadable", f"file is not valid UTF-8: {rel}")
    except OSError as e:
        raise PathRefused("file-unreadable", f"cannot read {rel}: {e.strerror}")


# --------------------------------------------------------------------------- numbers

_PLAIN_NUM = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
_GROUPED_NUM = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_INDIAN_NUM = re.compile(r"^[+-]?\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$")
_CURRENCY = "$€£¥₹"


def is_grouped_number(text: str) -> bool:
    """A number with valid thousands separators, international (29,677) or Indian (2,96,770)."""
    return bool(_GROUPED_NUM.match(text) or _INDIAN_NUM.match(text))


def parse_number(text: str) -> Decimal | None:
    """Parse ``text`` as a number, stripping surrounding whitespace, currency symbols and ``%``.

    Commas are accepted only as thousands separators ("1,234"); anything else returns None.
    """
    if not isinstance(text, str):
        return None
    t = text.strip()
    t = t.strip(_CURRENCY + "%").strip() if t else t
    t = t.lstrip(_CURRENCY).strip()
    if is_grouped_number(t):
        t = t.replace(",", "")
    if not _PLAIN_NUM.match(t):
        return None
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def round_half_up(d: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 80
        return d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def to_decimal(v: Any) -> Decimal | None:
    """Convert a JSON number (int/Decimal) to Decimal; reject bool and anything else."""
    if isinstance(v, bool):
        return None
    if isinstance(v, Decimal):
        return v
    if isinstance(v, int):
        return Decimal(v)
    if isinstance(v, float):  # only appears if a caller bypassed loads_json
        return Decimal(repr(v))
    return None


def effective_decimals(claim: dict) -> int | None:
    """display.decimals, or else the decimals needed to show ``value x scale`` exactly (0.774 shows 0.774)."""
    disp = claim.get("display") or {}
    if "decimals" in disp:
        d = disp["decimals"]
        return d if isinstance(d, int) and not isinstance(d, bool) else None
    val, scale = to_decimal(claim.get("value")), to_decimal(disp.get("scale", 1))
    if val is None or scale is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 80
        return max(0, -(val * scale).normalize().as_tuple().exponent)


def group_digits(fixed: str, grouping: str) -> str:
    """Add thousands separators to a fixed-point string: ``intl`` 296,770 or ``indian`` 2,96,770."""
    if grouping not in ("intl", "indian"):
        return fixed
    sign = "-" if fixed.startswith("-") else ""
    whole, dot, frac = fixed[len(sign):].partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        size = 3 if grouping == "intl" else 2
        parts: list[str] = []
        while len(head) > size:
            parts.insert(0, head[-size:])
            head = head[:-size]
        whole = ",".join([head, *parts, tail])
    return sign + whole + dot + frac


def display_number(claim: dict) -> Decimal | None:
    """The number shown on screen: ``value x scale`` rounded half-up to ``decimals``."""
    val = to_decimal(claim.get("value"))
    if val is None:
        return None
    disp = claim.get("display") or {}
    scale = to_decimal(disp.get("scale", 1))
    decimals = effective_decimals(claim)
    if scale is None or decimals is None:
        return None
    with localcontext() as ctx:
        ctx.prec = 80
        return round_half_up(val * scale, decimals)


def format_decimal_fixed(d: Decimal, decimals: int) -> str:
    s = format(round_half_up(d, decimals), "f")
    if s.startswith("-") and Decimal(s) == 0:
        s = s[1:]
    return s


def format_claim(claim: dict) -> str:
    """Text shown on screen for a claim; mirrors ``formatClaim`` in remotion-kit/src/format.ts."""
    disp = claim.get("display") or {}
    prefix, suffix = disp.get("prefix", ""), disp.get("suffix", "")
    n = display_number(claim)
    if n is None:
        return f"{prefix}{claim.get('value')}{suffix}"
    fixed = format_decimal_fixed(n, effective_decimals(claim))
    return f"{prefix}{group_digits(fixed, disp.get('grouping', 'none'))}{suffix}"


# --------------------------------------------------------------------------- number words

_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate(
    "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
_SCALES = {"hundred": 100, "thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12,
           "lakh": 10**5, "crore": 10**7}
_SPECIAL = {"dozen": 12, "twice": 2, "thrice": 3, "dozens": 12, "hundreds": 100, "thousands": 10**3,
            "millions": 10**6, "billions": 10**9, "lakhs": 10**5, "crores": 10**7}  # vague plurals are quantity claims too
_NUMBER_WORDS = set(_UNITS) | set(_TENS) | set(_SCALES) | set(_SPECIAL)
_WORD_TOKEN = re.compile(r"[A-Za-z]+")
_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[A-Za-z]+")


def _digit_tokens(token: str) -> list[Decimal]:
    """Split a digit token like '1,234.5' or '1,2' into numbers; commas must be thousands separators."""
    if "," not in token:
        return [Decimal(token)]
    if is_grouped_number(token):
        return [Decimal(token.replace(",", ""))]
    out: list[Decimal] = []
    for piece in token.split(","):
        if piece:
            out.append(Decimal(piece))
    return out


def find_numbers(text: str) -> list[Decimal]:
    """Every number in ``text``: digit numbers and spelled cardinals ("thirty-eight", "one hundred and two")."""
    if not isinstance(text, str):
        return []
    out: list[Decimal] = []
    for ch in text:  # vulgar fractions and superscripts such as 1/2 or a squared sign are numbers too
        if ord(ch) > 127 and unicodedata.category(ch) == "No":
            num = unicodedata.numeric(ch, None)
            if num is not None:
                out.append(Decimal(str(num)))
    words = [(m.start(), m.group(0), m.group(0).lower()) for m in _TOKEN.finditer(text)]
    i = 0
    while i < len(words):
        _, raw, low = words[i]
        if raw[0].isdigit():
            out.extend(_digit_tokens(raw))
            i += 1
            continue
        if low not in _NUMBER_WORDS:
            i += 1
            continue
        if low in _SPECIAL:
            out.append(Decimal(_SPECIAL[low]))
            i += 1
            continue
        # a run of number words, optionally joined by "and" ("one hundred and two")
        total, current, last = 0, 0, None
        j = i
        while j < len(words):
            w = words[j][2]
            if words[j][1][0].isdigit():
                break
            if w in _UNITS:
                v = _UNITS[w]
                if v == 0 and last is not None:
                    break
                if last in (None, "hundred", "scale", "and") or (last == "tens" and 1 <= v <= 9):
                    current += v
                    last = "unit" if last != "tens" else "tens-unit"
                else:
                    break
            elif w in _TENS:
                if last in (None, "hundred", "scale", "and"):
                    current += _TENS[w]
                    last = "tens"
                else:
                    break
            elif w == "hundred":
                if last in (None, "unit", "tens-unit") and current < 100:
                    current = (current or 1) * 100
                    last = "hundred"
                else:
                    break
            elif w in _SCALES:  # thousand, million, ...
                if last != "scale":
                    total += (current or 1) * _SCALES[w]
                    current = 0
                    last = "scale"
                else:
                    break
            elif (w == "and" and last in ("hundred", "scale") and j + 1 < len(words)
                  and (words[j + 1][2] in _UNITS or words[j + 1][2] in _TENS)):
                last = "and"
            else:
                break
            j += 1
        value = Decimal(total + current)
        # "point" decimals: "ninety four point two"
        if j + 1 < len(words) and words[j][2] == "point":
            k = j + 1
            digits = ""
            while k < len(words) and words[k][2] in _UNITS and _UNITS[words[k][2]] < 10:
                digits += str(_UNITS[words[k][2]])
                k += 1
            if digits:
                value = Decimal(f"{value}.{digits}")
                j = k
        out.append(value)
        i = max(j, i + 1)
    return out


def same_number(a: Decimal, b: Decimal) -> bool:
    return a == b


def number_in(n: Decimal, pool: Iterable[Decimal]) -> bool:
    return any(n == p for p in pool)


def fmt_num(d: Decimal | None) -> str:
    if d is None:
        return "?"
    s = format(d.normalize(), "f") if d != 0 else "0"
    return s


# --------------------------------------------------------------------------- number boundaries

_NUM_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?")


def sign_before(text: str, start: int) -> bool:
    """True if a +/- directly before ``start`` is a sign (not a hyphen inside a word or range like 10-20)."""
    if start < 1 or text[start - 1] not in "+-":
        return False
    return start - 2 < 0 or not text[start - 2].isalnum()


def first_number(text: str) -> Decimal | None:
    """First number in ``text`` as a Decimal, honouring a leading sign. Commas must be thousands separators."""
    m = _NUM_TOKEN.search(text)
    if not m:
        return None
    tok = m.group(0)
    if "," in tok and not is_grouped_number(tok):
        tok = tok.split(",")[0]
    d = Decimal(tok.replace(",", ""))
    return -d if sign_before(text, m.start()) and text[m.start() - 1] == "-" else d


def is_partial_number(text: str, start: int, end: int) -> bool:
    """True if text[start:end] is only part of a longer number in ``text`` (digit, '.5', ',234' or sign dropped)."""
    seg = text[start:end]
    if not seg:
        return False
    if seg[0].isdigit() and start > 0:
        b = text[start - 1]
        if b.isdigit():
            return True
        if b in ".," and start >= 2 and text[start - 2].isdigit():
            return True
        if sign_before(text, start):
            return True
    if seg[-1].isdigit() and end < len(text):
        a = text[end]
        if a.isdigit():
            return True
        if a in ".," and end + 1 < len(text) and text[end + 1].isdigit():
            return True
    return False

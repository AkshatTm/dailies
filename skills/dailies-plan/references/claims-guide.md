# Claims guide

A claim is a number (or short fact) on screen plus the exact place in the repo that proves it. `verify_claims.py` re-reads that place before every render.

## Reading the dossier's Citable facts table

Each row is `path | locator kind | locator | value`. Copy it into a claim:

| Row | Claim source |
| --- | --- |
| `eval_results/summary.json | json-pointer | /latency/p95 | 240` | `{"path": "eval_results/summary.json", "locator": {"kind": "json-pointer", "value": "/latency/p95"}}` |
| `README.md | regex | merges\s+(\d+)\s+data\s+feeds | 12` | `{"path": "README.md", "locator": {"kind": "regex", "value": "merges\\s+(\\d+)\\s+data\\s+feeds"}}` (escape backslashes in JSON) |

Every row in the table has already been checked against the repo by `verify_claims.py`. If a number is not in the table, find it with the user and use a locator below; never type it from memory.

## Locators

- **json-pointer** (RFC 6901): `/a/b/0`. Escape `/` as `~1` and `~` as `~0`. Best for JSON metrics.
- **regex**: the first match in the file; exactly one capture group, the number. A capture that is only part of a longer number (`13` out of `138`) fails with `partial-number`.
- **line**: `{"kind": "line", "line": 42, "expected": "38 vessels"}`. The line must contain `expected`; the claim value is the first number inside `expected`, so start `expected` with the number's context carefully. `38 items` will not match inside `138 items`.

## Match kinds

- **exact**: numbers compared as decimals (`38` equals `38.0`); strings equal after trimming. Default choice.
- **rounded** `{"kind": "rounded", "decimals": n}`: the source and the claim value agree when both are rounded half-up to n places. Use when the source has more digits than you display, e.g. source `0.9421`, value `0.942`, decimals 3.
- **range** `{"kind": "range", "min": a, "max": b}`: source and claim value must both lie in [a, b]. For vague statements like "over 1,000 users" when the source is a changing count. A wide range proves little and triggers a `loose-match` warning.

Commas, `%` and currency symbols in the source text are stripped before comparing; `1,2` is not a number. A source of `94.2%` does not equal `0.942`: store the value as written (`94.2`) and use `display` for presentation.

## Display

`display` controls how the stored value looks: `scale` (default 1), `decimals`, `grouping`, `prefix`, `suffix`. Display number = value x scale, rounded half-up to `decimals`; with no `decimals`, the exact stored precision is shown. `grouping`: `none` (default), `intl` (29,677) or `indian` (2,96,770). Worked examples:

| Source value | display | On screen |
| --- | --- | --- |
| `0.942` | `{"scale": 100, "decimals": 1, "suffix": "%"}` | 94.2% |
| `112` | `{"suffix": " ms"}` | 112 ms |
| `29677` | `{"grouping": "intl"}` | 29,677 |
| `0.774` | (none) | 0.774 |
| `1500000` | `{"scale": 0.000001, "decimals": 1, "suffix": "M"}` | 1.5M |

The claim's `on_screen` sentence must contain that display number (94.2) and no other number. Voiceover and props must use the display number too ("94.2 percent", not "about 94").

## Worked examples

1. Exact, JSON: vessels in a window.
   `{"id": "c01", "on_screen": "38 vessels in the area", "value": 38, "source": {"path": "eval_results/summary.json", "locator": {"kind": "json-pointer", "value": "/ais/vessels_in_window"}}, "match": {"kind": "exact"}}`
2. Rounded with display: accuracy.
   `{"id": "c02", "on_screen": "94.2% scene accuracy", "value": 0.942, "source": {..."/scene_accuracy"...}, "match": {"kind": "rounded", "decimals": 3}, "display": {"scale": 100, "decimals": 1, "suffix": "%"}}`
3. Regex from a README sentence: `"merges (\\d+) data feeds"`, value 12, exact.
4. Range: a changing star count the user will not re-plan. `{"kind": "range", "min": 900, "max": 1200}` with value 1000; keep ranges tight.

## Rules that keep a claim honest

| Rule code | What it rejects |
| --- | --- |
| `display-affix` | A number inside `prefix` or `suffix` |
| `display-scale` | A `scale` that is not a unit conversion (100 `%`, 1000 `ms`, 0.001 `k`/`s`, 0.000001 `M`, 1e-9 `B`/`GB`, 1e-5 `lakh`, 1e-7 `crore`) |
| `display-rounding` | A displayed number more than 5% away from `value x scale` |
| `weak-locator` | A regex like `(38)` that types the number and has no surrounding words |
| `self-citation` | A source under `.dailies/` or a planning file next to `claims.json` |
| `number-lock` | Also a unit the claim does not show (`38k`, `38%`), and vague plurals ("thousands") |

## When verification fails

`value-mismatch` means the repo disagrees with the claim: report it, never edit the value to a number you cannot source. `file-missing`, `pointer-missing` and `regex-no-match` mean the evidence moved; ask the user where it lives now. `secret-file` means the cited file is off limits; cite a different file.

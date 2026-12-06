"""Every schema is a valid draft 2020-12 schema and every example/eval JSON validates."""
import json
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = {n: json.loads((ROOT / "schemas" / f"{n}.schema.json").read_text(encoding="utf-8"))
           for n in ("storyboard", "claims", "manifest", "brand")}


@pytest.mark.parametrize("name", list(SCHEMAS))
def test_schema_is_valid(name):
    jsonschema.Draft202012Validator.check_schema(SCHEMAS[name])


def _kind(path: Path):
    return path.stem if path.stem in SCHEMAS else None


def _targets():
    out = []
    for base in ("examples", "evals"):
        for p in (ROOT / base).rglob("*.json"):
            if "sample_repo" in p.parts or "fixtures" in p.parts:
                continue
            if _kind(p):
                out.append(p)
    return out


def test_found_examples():
    assert len(_targets()) >= 4


@pytest.mark.parametrize("path", _targets(), ids=lambda p: str(p.relative_to(ROOT)))
def test_example_validates(path):
    # evals with expect=fail may hold intentionally invalid *values*, but never invalid *shape*
    jsonschema.Draft202012Validator(SCHEMAS[path.stem]).validate(json.loads(path.read_text(encoding="utf-8")))


def _sb():
    return json.loads((ROOT / "examples/sample/storyboard.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("mutate", [
    lambda s: s.update(extra=1),
    lambda s: s.update(duration_s=59),
    lambda s: s.update(duration_s=241),
    lambda s: s.update(formats=[]),
    lambda s: s.update(formats=["16:9", "16:9"]),
    lambda s: s.update(version="2"),
    lambda s: s.update(scenes=s["scenes"][:2]),
    lambda s: s["scenes"][0].update(id="x1"),
    lambda s: s["scenes"][0].update(beat="x" * 121),
    lambda s: s["scenes"][0].update(duration_s=21),
    lambda s: s["scenes"][1].pop("component"),
    lambda s: s["scenes"][1].pop("props"),
    lambda s: s["scenes"][3].pop("capture"),
    lambda s: s["scenes"][4].pop("ai"),
    lambda s: s["scenes"][0].pop("title"),
    lambda s: s["scenes"][0].pop("claims"),
    lambda s: s["scenes"][0].pop("transition_out"),
    lambda s: s["scenes"][0]["transition_out"].update(type="spin"),
    lambda s: s["scenes"][4]["ai"].update(engine="gpu"),
], ids=range(19))
def test_storyboard_rejects(mutate):
    sb = _sb()
    mutate(sb)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(SCHEMAS["storyboard"]).validate(sb)


def test_claims_reject_bad_shapes():
    v = jsonschema.Draft202012Validator(SCHEMAS["claims"])
    base = json.loads((ROOT / "examples/sample/claims.json").read_text(encoding="utf-8"))
    for mut in (
        lambda c: c["claims"][0].update(id="c1"),
        lambda c: c["claims"][0]["source"]["locator"].update(kind="xpath"),
        lambda c: c["claims"][0]["match"].update(kind="fuzzy"),
        lambda c: c["claims"][0].pop("match"),
        lambda c: c["claims"][0]["display"].update(color="red") if "display" in c["claims"][0] else c["claims"][1]["display"].update(color="red"),
        lambda c: c["claims"][0].update(typo=1),
    ):
        c = json.loads(json.dumps(base))
        mut(c)
        with pytest.raises(jsonschema.ValidationError):
            v.validate(c)


def test_brand_rejects_bad_hex():
    b = json.loads((ROOT / "examples/sample/brand.json").read_text(encoding="utf-8"))
    b["colors"]["bg"] = "red"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(SCHEMAS["brand"]).validate(b)


def test_storyboard_accepts_four_minutes():
    sb = _sb()
    sb["duration_s"] = 240
    jsonschema.Draft202012Validator(SCHEMAS["storyboard"]).validate(sb)

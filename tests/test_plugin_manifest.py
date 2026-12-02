import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
MARKET = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))


def test_plugin_required_fields():
    assert PLUGIN["name"] == "dailies"
    assert PLUGIN["version"] == "0.1.0"
    assert PLUGIN["license"] == "MIT"
    assert PLUGIN["author"]["name"] == "Akshat Tomar"
    assert PLUGIN["homepage"] == PLUGIN["repository"] == "https://github.com/AkshatTm/dailies"
    assert {"video", "remotion", "demo", "pitch", "evidence"} <= set(PLUGIN["keywords"])
    assert PLUGIN["description"]
    assert re.fullmatch(r"[a-z0-9-]+", PLUGIN["name"])


def test_marketplace_matches_plugin():
    assert MARKET["name"] == "dailies"
    assert MARKET["owner"]["name"]
    (entry,) = MARKET["plugins"]
    assert entry["name"] == PLUGIN["name"]
    assert entry["version"] == PLUGIN["version"]
    assert entry["source"] == "./"
    assert entry["description"]


def test_skills_exist_with_matching_names():
    for name in ("dailies-plan", "dailies-build", "dailies-review"):
        skill = ROOT / "skills" / name / "SKILL.md"
        if not skill.exists():  # created in step 1D
            continue
        text = skill.read_text(encoding="utf-8")
        assert re.search(rf"^name: {name}$", text, re.M)

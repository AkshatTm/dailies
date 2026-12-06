"""Static checks on the three skills: authoring rules, and that every script command they show really exists."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ("dailies-plan", "dailies-build", "dailies-review")
FORBIDDEN_IN_NAME = ("claude", "anthropic")


def read(skill):
    return (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, "missing frontmatter"
    return dict(re.findall(r"(?m)^(\w+):\s*(.+)$", m.group(1)))


@pytest.mark.parametrize("skill", SKILLS)
def test_frontmatter_rules(skill):
    fm = frontmatter(read(skill))
    assert fm["name"] == skill and re.fullmatch(r"[a-z0-9-]{1,64}", fm["name"])
    assert not any(w in fm["name"] for w in FORBIDDEN_IN_NAME)
    desc = fm["description"]
    assert len(desc) <= 1024
    assert re.match(r"(Plans|Produces|Reviews) ", desc), "third person, says what it does"
    assert "Use when" in desc or "Use after" in desc
    assert not re.search(r"\b(I|you|your)\b", desc.split("Use ")[0]), "no first/second person"


@pytest.mark.parametrize("skill", SKILLS)
def test_body_under_500_lines(skill):
    assert len(read(skill).splitlines()) < 500


@pytest.mark.parametrize("skill", SKILLS)
def test_references_exist_and_are_one_level_deep(skill):
    text = read(skill)
    refs = set(re.findall(r"references/([\w-]+\.md)", text))
    on_disk = {p.name for p in (ROOT / "skills" / skill / "references").glob("*")}
    assert refs <= on_disk, refs - on_disk
    for p in (ROOT / "skills" / skill / "references").glob("*"):
        assert p.is_file(), "no nested folders under references/"
        body = p.read_text(encoding="utf-8")
        assert not re.search(r"\]\((?!https?://)[^)]*\.md\)", body), f"{p.name} links to another file"


def test_expected_reference_files():
    names = {s: {p.name for p in (ROOT / "skills" / s / "references").glob("*")} for s in SKILLS}
    assert names["dailies-plan"] == {"planner-prompt.md", "storyboard-guide.md", "claims-guide.md"}
    assert names["dailies-build"] == {"remotion-kit.md", "capture.md", "ai-shots-colab.md", "ai-shots-flow.md",
                                      "audio.md", "export.md"}
    assert names["dailies-review"] == {"review-prompt.md"}


def script_commands():
    out = []
    for skill in SKILLS:
        for block in re.findall(r"```\n(.*?)```", read(skill), re.S):
            for line in block.splitlines():
                m = re.search(r'python "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/(\w+)\.py"(.*)', line)
                if m:
                    out.append((skill, m.group(1), m.group(2)))
        for m in re.finditer(r'`python "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/(\w+)\.py"([^`]*)`', read(skill)):
            out.append((skill, m.group(1), m.group(2)))
    return out


def test_script_commands_found():
    assert len(script_commands()) >= 9


@pytest.mark.parametrize("skill,script,args", script_commands())
def test_script_exists_and_flags_are_real(skill, script, args):
    path = ROOT / "scripts" / f"{script}.py"
    assert path.exists(), f"{skill} calls missing script {script}"
    sub = re.match(r"\s+(init|show|set|next|reset|setup|props|video|still|srt)\b", args)
    cmd = [sys.executable, str(path)] + ([sub.group(1)] if sub else []) + ["--help"]
    helptext = subprocess.run(cmd, capture_output=True, text=True).stdout
    for flag in re.findall(r"(?<![\w-])(--[a-z][\w-]*)", args):
        assert flag in helptext, f"{skill}: {script}.py has no {flag}"


@pytest.mark.parametrize("skill", SKILLS)
def test_scripts_referenced_via_plugin_root_only(skill):
    text = read(skill)
    assert "../../scripts" not in text
    for m in re.finditer(r"scripts/(\w+)\.py", text):
        assert (ROOT / "scripts" / f"{m.group(1)}.py").exists()


@pytest.mark.parametrize("skill", SKILLS)
def test_no_secret_values_in_skills(skill):
    for p in (ROOT / "skills" / skill).rglob("*.md"):
        assert not re.search(r"hf_[A-Za-z0-9]{10,}", p.read_text(encoding="utf-8"))


def test_hf_token_only_as_colab_secret():
    for p in (ROOT / "skills").rglob("*.md"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if "HF_TOKEN" in line:
                assert "secret" in line.lower() or "never" in line.lower() or "reads" in line.lower(), line


def test_external_skills_named_with_exact_repos():
    text = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "skills").rglob("*.md"))
    for repo in ("ultrademo-hq/ultrademo", "mojomast/open-higgsfield-skills", "digitalsamba/claude-code-video-toolkit",
                 "googlecolab/colab-mcp"):
        assert repo in text
    assert "new-xp/ultrademo" not in text.replace("(not `new-xp/ultrademo`)", "")


def test_description_wording_matches_prd_meaning():
    plan = frontmatter(read("dailies-plan"))["description"]
    for w in ("60 to 240 second", "storyboard", "claims", "every number", "make a video of this project"):
        assert w in plan, w

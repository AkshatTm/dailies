"""Static checks on the Remotion kit that run without Node."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "remotion-kit"
PKG = json.loads((KIT / "package.json").read_text(encoding="utf-8"))


def test_remotion_packages_pinned_to_one_exact_version():
    deps = {**PKG["dependencies"], **PKG["devDependencies"]}
    versions = {v for k, v in deps.items() if k == "remotion" or k.startswith("@remotion/")}
    assert len(versions) == 1
    assert re.fullmatch(r"4\.\d+\.\d+", versions.pop())


def test_lockfile_committed_and_matches():
    lock = json.loads((KIT / "package-lock.json").read_text(encoding="utf-8"))
    assert lock["packages"][""]["dependencies"] == PKG["dependencies"]


def test_all_components_present():
    names = ("Flowchart", "StatCard", "KineticTitle", "ClipSlot", "IllustrationTag", "Captions", "EndCard",
             "Placeholder", "Screenshot")
    for n in names + ("Root", "Video", "ClaimsContext", "BrandContext"):
        assert (KIT / "src" / f"{n}.tsx").exists(), n
    for n in ("types.ts", "format.ts", "transitions.ts", "index.ts"):
        assert (KIT / "src" / n).exists(), n


def test_compositions_registered():
    root = (KIT / "src" / "Root.tsx").read_text(encoding="utf-8")
    for cid in ("Main-16x9", "Main-1x1", "Main-4x5", "Main-9x16", "Animatic"):
        assert cid in root
    assert "960, height: 540" in root


def test_statcard_takes_no_raw_number():
    src = (KIT / "src" / "StatCard.tsx").read_text(encoding="utf-8")
    assert "useClaim(claimId)" in src
    assert re.search(r"StatCardProps = \{ claimId: string; label: string; showSource\?: boolean \}", src)
    assert "Missing claim" in (KIT / "src" / "ClaimsContext.tsx").read_text(encoding="utf-8")


def test_kit_component_list_matches_validator():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import validate
    video = (KIT / "src" / "Video.tsx").read_text(encoding="utf-8")
    for name in validate.KIT_COMPONENTS:
        assert f"case '{name}':" in video

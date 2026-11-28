"""The Opportunity Engine reads other modules only through their public contracts: spoken truth,
the text models (semantic beats) and the graphics engine's scene-part catalog."""

from pathlib import Path

from tests.architecture.analysis import scan

SRC = Path(__file__).resolve().parents[2] / "src"
MOD = "media_house.modules.opportunity_engine"
DOMAIN = f"{MOD}.domain"
ALLOWED = (
    "media_house.modules.spoken_truth.application.contracts",
    "media_house.modules.content_intelligence.application.contracts",
    "media_house.modules.motion_graphics_engine.application.contracts",
)


def test_it_imports_other_modules_only_through_contracts() -> None:
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(MOD)
        for i in info.imports
        if i.target.startswith("media_house.modules.")
        and not i.target.startswith(MOD)
        and not i.target.startswith(ALLOWED)
    ]

    assert offenders == []


def test_domain_imports_no_other_module_and_does_no_io() -> None:
    forbidden = {"sqlite3", "subprocess", "shutil", "os", "pathlib", "io", "tempfile", "json"}
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(DOMAIN)
        for i in info.imports
        if (i.target.startswith("media_house.modules.") and not i.target.startswith(MOD))
        or i.target.split(".")[0] in forbidden
    ]

    assert offenders == []


def test_other_modules_reach_it_only_through_contracts() -> None:
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if not name.startswith(MOD) and not name.startswith("media_house.bootstrap")
        for i in info.imports
        if i.target.startswith(MOD) and not i.target.startswith(f"{MOD}.application.contracts")
    ]

    assert offenders == []

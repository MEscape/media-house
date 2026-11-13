"""Screen recording intelligence: pure domain, adapters in infrastructure, no module imports."""

from pathlib import Path

from tests.architecture.analysis import scan

SRC = Path(__file__).resolve().parents[2] / "src"
MOD = "media_house.modules.screen_recording_intelligence"
DOMAIN = f"{MOD}.domain"


def test_it_imports_no_other_module() -> None:
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(MOD)
        for i in info.imports
        if i.target.startswith("media_house.modules.") and not i.target.startswith(MOD)
    ]

    assert offenders == []


def test_domain_has_no_io_and_no_numerics_library() -> None:
    forbidden = {
        "sqlite3",
        "subprocess",
        "shutil",
        "os",
        "pathlib",
        "io",
        "tempfile",
        "numpy",
        "scipy",
        "PIL",
    }
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(DOMAIN)
        for i in info.imports
        if i.target.split(".")[0] in forbidden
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

"""Spoken Truth is a pure builder: no I/O in its domain, no other module's internals."""

from pathlib import Path

from tests.architecture.analysis import scan

SRC = Path(__file__).resolve().parents[2] / "src"
MOD = "media_house.modules.spoken_truth"
DOMAIN = f"{MOD}.domain"


def test_spoken_truth_imports_no_other_module() -> None:
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(MOD)
        for i in info.imports
        if i.target.startswith("media_house.modules.") and not i.target.startswith(MOD)
    ]

    assert offenders == []


def test_spoken_truth_domain_does_no_io() -> None:
    forbidden = {"sqlite3", "subprocess", "shutil", "os", "pathlib", "io", "tempfile"}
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

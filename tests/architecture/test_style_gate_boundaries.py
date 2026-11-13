"""The style gate is pure rules plus a source scanner: no other module, no I/O in the domain."""

from pathlib import Path

from tests.architecture.analysis import scan

SRC = Path(__file__).resolve().parents[2] / "src"
MOD = "media_house.modules.style_gate"


def test_it_imports_no_other_module() -> None:
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(MOD)
        for i in info.imports
        if i.target.startswith("media_house.modules.") and not i.target.startswith(MOD)
    ]

    assert offenders == []


def test_domain_does_no_io() -> None:
    forbidden = {"sqlite3", "subprocess", "shutil", "os", "pathlib", "io", "tempfile", "re"}
    offenders = [
        (name, i.target)
        for name, info in scan(SRC).items()
        if name.startswith(f"{MOD}.domain")
        for i in info.imports
        if i.target.split(".")[0] in forbidden
    ]

    assert offenders == []

"""MakeShow with fakes: brochure read, speech followed, art prepared, render reused by identity."""

from pathlib import Path
from typing import Any

from media_house.modules.brochure_show.application.contracts import (
    BrochureFile,
    ShowCommand,
    SpokenWord,
    TalkingClip,
)
from media_house.modules.brochure_show.application.make_show import MakeShow, cam_window
from media_house.modules.brochure_show.domain.model import Box, PagePrimitives, ProductPicture
from media_house.shared.errors import Ok
from tests.unit.brochure_show.test_domain import _page


class _Reader:
    def primitives(self, path: Path) -> list[PagePrimitives]:
        return [_page(0, "12"), _page(1, "13")]

    def save_picture(self, path: Path, page: int, index: int, out: Path) -> ProductPicture:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"png")
        return ProductPicture(str(out), "00ff00ff00ff00ff", True)


class _Renderer:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def render(self, **kw: Any) -> Path:
        self.calls.append(kw)
        out: Path = kw["out"]
        out.write_bytes(b"video")
        return out


def _command(tmp: Path) -> ShowCommand:
    pdf = tmp / "b.pdf"
    pdf.write_bytes(b"%PDF fake")
    words = [
        SpokenWord("Seite", 1.0, 1.2), SpokenWord("dreizehn", 1.2, 1.6),
        SpokenWord("Thunder", 2.0, 2.3), SpokenWord("King", 2.3, 2.5), SpokenWord("12", 2.5, 2.8),
        SpokenWord("für", 2.9, 3.0), SpokenWord("3,99", 3.0, 3.5),
    ]  # fmt: skip
    clip = TalkingClip(0.0, 30.0, "a1", tmp / "cam.mp4", 100.0)
    return ShowCommand(
        brochures=[BrochureFile(pdf, "t", "Test Prospekt")],
        words=words,
        clips=[clip],
        duration=30.0,
        spans=[(0.0, 30.0)],
        fps=(30000, 1001),
        out_dir=tmp / "out",
    )


def test_the_show_follows_speech_and_reuses_an_identical_render(tmp_path: Path) -> None:
    renderer = _Renderer()
    maker = MakeShow(_Reader(), renderer)
    first = maker.execute(_command(tmp_path))
    assert isinstance(first, Ok)
    result = first.value
    assert not result.reused
    assert any(m.item_id == "t-p02-thunder-king-12" for m in result.mentions)
    assert result.report.is_file()
    assert len(renderer.calls) == 1
    again = maker.execute(_command(tmp_path))
    assert isinstance(again, Ok) and again.value.reused
    assert len(renderer.calls) == 1  # same inputs: nothing rendered twice


def test_the_face_cam_window_keeps_the_face_in_the_upper_part() -> None:
    x, y, w, h = cam_window(Box(0.45, 0.2, 0.06, 0.1), 1920, 1080, 456 / 576)
    assert 0 <= x and x + w <= 1920 and 0 <= y and y + h <= 1080
    face_top = 0.2 * 1080
    assert y <= face_top <= y + h * 0.4

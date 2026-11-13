"""Style facts of one graphic and the rules of the clean-professional style (prompt v3, 17.3)."""

from dataclasses import dataclass, field
from enum import StrEnum


class Feel(StrEnum):
    CLEAN = "clean"
    PUNCH = "punch"
    BRAND_COMIC = "brand_comic"


@dataclass(frozen=True, slots=True)
class StyleFacts:
    """What a graphic's scene code does, counted (no pixels, no model)."""

    name: str
    #: Brand moments (wordmark, wolf, end screen, membership plug) may keep the comic look.
    brand_moment: bool = False
    boil_or_wobble: int = 0
    halftone: int = 0
    squash_stretch: int = 0
    comic_burst: int = 0
    elastic_or_bounce: int = 0
    shake: int = 0
    sparks: int = 0
    #: Largest ``back`` ease overshoot parameter (GSAP default 1.7 ~ 10 % overshoot).
    back_overshoot: float = 0.0
    #: Thickest text outline or border in design pixels.
    outline_px: float = 0.0
    sticker_edge: int = 0
    display_face: int = 0
    emoji: int = 0


@dataclass(frozen=True, slots=True)
class Finding:
    rule: str
    detail: str


@dataclass(frozen=True, slots=True)
class GateResult:
    name: str
    passed: bool
    findings: tuple[Finding, ...] = ()
    exempt: str = ""


@dataclass(frozen=True, slots=True)
class Thresholds:
    #: ``back`` overshoot parameter above which motion reads as cartoon bounce (about 4 %).
    back_overshoot_clean: float = 0.9
    back_overshoot_punch: float = 1.8
    outline_clean_px: float = 3.0


@dataclass(frozen=True, slots=True)
class Calibration:
    references_pass: bool
    baselines_fail: bool
    references_failed: tuple[str, ...] = field(default=())
    baselines_passed: tuple[str, ...] = field(default=())

    @property
    def ok(self) -> bool:
        return self.references_pass and self.baselines_fail

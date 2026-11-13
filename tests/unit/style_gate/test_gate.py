from pathlib import Path

from media_house.modules.style_gate.application.contracts import (
    Feel,
    StyleFacts,
    calibrate,
    evaluate,
)
from media_house.modules.style_gate.infrastructure.scene_scanner import scan_dir, scan_source

SKINS = (
    Path(__file__).resolve().parents[3]
    / "src/media_house/modules/motion_graphics_engine/infrastructure/skins"
)
BRAND = frozenset({"silhouette_teaser"})


def test_clean_facts_pass_and_each_comic_trait_fails() -> None:
    assert evaluate(StyleFacts("ok", back_overshoot=0.5)).passed
    for trait in (
        {"boil_or_wobble": 1},
        {"halftone": 1},
        {"squash_stretch": 1},
        {"comic_burst": 2},
        {"elastic_or_bounce": 1},
        {"sparks": 1},
        {"back_overshoot": 2.2},
        {"outline_px": 9.0},
        {"display_face": 1},
    ):
        assert not evaluate(StyleFacts("x", **trait)).passed, trait


def test_brand_moments_keep_the_comic_look_and_punch_allows_a_stamp() -> None:
    comic = StyleFacts("end", brand_moment=True, boil_or_wobble=3, comic_burst=4)
    assert evaluate(comic).passed
    stamp = StyleFacts("stamp", elastic_or_bounce=1, shake=1, back_overshoot=1.5)
    assert not evaluate(stamp, Feel.CLEAN).passed
    assert evaluate(stamp, Feel.PUNCH).passed


def test_the_scanner_counts_the_vocabulary() -> None:
    f = scan_source(
        "s", 'K.shake(tl); ease: "back.out(2.2)"; webkitTextStroke: "12px #000"; boil(x)'
    )
    assert (
        f.shake == 1 and f.back_overshoot == 2.2 and f.outline_px == 12.0 and f.boil_or_wobble == 1
    )


def test_the_gate_is_calibrated_on_the_real_skins() -> None:
    facts = {f.name: f for f in scan_dir(SKINS, brand=BRAND)}
    refs = [facts[n] for n in ("clean_stat", "clean_rank", "clean_panel")]
    baseline = [
        facts[n]
        for n in ("rank_slam", "counter", "sticker", "product_showcase", "spec_instruments")
    ]
    cal = calibrate(refs, baseline)
    assert cal.ok, (cal.references_failed, cal.baselines_passed)

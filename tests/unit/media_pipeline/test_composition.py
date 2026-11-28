"""The composition judge: a well framed speaker passes, a drifting or cut one is named."""

from media_house.modules.media_pipeline.domain.composition import (
    FaceBox,
    FramingSample,
    judge_composition,
)

GOOD = FaceBox(0.36, 0.12, 0.28, 0.17)


def _run(face: FaceBox, n: int = 20) -> list[FramingSample]:
    return [FramingSample(i * 0.5, face) for i in range(n)]


def test_a_well_framed_speaker_passes() -> None:
    verdict = judge_composition(_run(GOOD))
    assert verdict.passed
    assert verdict.frames_judged == 20


def test_too_few_faces_judge_nothing() -> None:
    verdict = judge_composition([FramingSample(0.0, GOOD), FramingSample(0.5, None)])
    assert verdict.passed and verdict.frames_judged == 1


def test_off_centre_face_is_named_with_examples() -> None:
    verdict = judge_composition(_run(FaceBox(0.55, 0.12, 0.28, 0.17)))
    codes = {f.code for f in verdict.findings}
    assert "face_off_centre" in codes
    assert verdict.findings[0].examples


def test_head_touching_the_top_has_no_headroom() -> None:
    verdict = judge_composition(_run(FaceBox(0.36, 0.0, 0.28, 0.17)))
    assert "headroom" in {f.code for f in verdict.findings}


def test_face_cut_by_the_edge() -> None:
    verdict = judge_composition(_run(FaceBox(0.36, -0.05, 0.28, 0.17)))
    assert "face_cut_by_edge" in {f.code for f in verdict.findings}


def test_wandering_crop_is_a_jump() -> None:
    a, b = GOOD, FaceBox(0.55, 0.12, 0.28, 0.17)
    samples = [FramingSample(i * 0.5, a if i % 2 else b) for i in range(20)]
    assert "face_jumps" in {f.code for f in judge_composition(samples).findings}


def test_a_few_bad_frames_are_allowed() -> None:
    samples = _run(GOOD, 20)
    samples[3] = FramingSample(1.5, FaceBox(0.7, 0.12, 0.28, 0.17))
    assert judge_composition(samples).passed

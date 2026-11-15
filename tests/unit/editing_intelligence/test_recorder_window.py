"""A recording that opens with the recorder's own window has its footage after it."""

from media_house.modules.editing_intelligence.domain.facts import ShotFact, VideoFacts


def shot(index: int, start: float, end: float, profile: str | None) -> ShotFact:
    return ShotFact(
        shot_id=f"s{index}",
        index=index,
        start=start,
        end=end,
        black_in=False,
        camera=None,
        usability=None,
        previous_shot_id=None,
        jump_cut_likelihood=None,
        luma_delta=None,
        color_delta=None,
        content_profile=profile,
    )


def video(*shots: ShotFact) -> VideoFacts:
    return VideoFacts(asset_id="a", shots=shots, identity="x")


def test_footage_starts_at_the_first_lasting_shot_after_the_screen() -> None:
    v = video(
        shot(0, 0, 5.8, "tutorial_screen"),
        shot(1, 5.8, 7.8, "vlog"),  # the player's own chrome: too short to be footage
        shot(2, 7.8, 8.9, "night_fireworks"),
        shot(3, 8.9, 18.2, "vlog"),
        shot(4, 18.2, 40.0, "vlog"),
    )
    assert v.lead_in_end() == 8.9


def test_a_screen_recording_has_no_lead_in() -> None:
    v = video(shot(0, 0, 20, "tutorial_screen"), shot(1, 20, 25, "vlog"))
    assert v.lead_in_end() is None


def test_footage_that_does_not_open_with_a_screen_has_none() -> None:
    v = video(shot(0, 0, 10, "vlog"), shot(1, 10, 15, "tutorial_screen"))
    assert v.lead_in_end() is None
    assert video().lead_in_end() is None

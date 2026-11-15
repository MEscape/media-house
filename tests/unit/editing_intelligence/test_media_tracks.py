"""A recording the edit places always gets a track, so the timeline never has a hole."""

from media_house.modules.editing_intelligence.domain.assemble import media_tracks
from media_house.modules.editing_intelligence.domain.facts import AssetEvidence, SourceFacts


def evidence(has_video: bool | None, has_audio: bool | None) -> AssetEvidence:
    return AssetEvidence(
        source=SourceFacts(
            asset_id="a",
            name="a",
            duration=5.0,
            frame_rate=None,
            variable_frame_rate=None,
            has_video=has_video,
            has_audio=has_audio,
            sample_rate=None,
            usable=None,
            identity="a",
        )
    )


def test_an_uninspected_recording_is_placed_as_a_picture() -> None:
    assert media_tracks(evidence(None, None)) == (True, False)


def test_inspected_streams_are_taken_as_they_are() -> None:
    assert media_tracks(evidence(False, True)) == (False, True)
    assert media_tracks(evidence(True, False)) == (True, False)
    assert media_tracks(evidence(True, True)) == (True, True)

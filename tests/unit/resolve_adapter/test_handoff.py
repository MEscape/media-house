"""The handoff: the timeline reaches the editor named, coloured, locked where it should be.

The stand-in follows what was MEASURED on Resolve Studio 21.1: ``SetTrackLock`` answers True on
every page and only takes effect on the Edit page; a locked track takes no new clips.
"""

from dataclasses import replace
from pathlib import Path

from media_house.modules.resolve_adapter.domain.appearance import color_for, readable_name
from media_house.modules.resolve_adapter.domain.config import ResolveAdapterConfig
from media_house.modules.resolve_adapter.domain.handoff import handle_frames
from media_house.modules.resolve_adapter.domain.values import Area, Verification
from tests.support.resolve_fakes import FakeResolve
from tests.unit.resolve_adapter import fixtures as f
from tests.unit.resolve_adapter.test_execution import PROJECT, placed


def _check(ex: object, name: str) -> tuple[Verification, str]:
    checks = [c for c in ex.ledger.checks if c.name == name]  # type: ignore[attr-defined]
    assert len(checks) == 1, (name, [c.name for c in ex.ledger.checks])  # type: ignore[attr-defined]
    return checks[0].state, checks[0].detail


class TestRules:
    def test_each_role_has_one_colour_and_unknown_roles_none(self) -> None:
        assert color_for("music") == "Orange"
        assert color_for("primary") == "Blue"
        assert color_for("something new") == ""

    def test_a_name_is_one_line_and_not_endless(self) -> None:
        assert readable_name("Dialogue  ·\n clip @ 00.01") == "Dialogue · clip @ 00.01"
        assert len(readable_name("x" * 300)) == 80

    def test_a_name_has_none_of_the_characters_resolve_refuses(self) -> None:
        # measured: SetName("... @ 00:00:00.047") answers False and keeps the old name
        name = readable_name("Sfx · Dry pop @ 00:00:00.047 a/b")
        assert ":" not in name and "/" not in name
        assert name == "Sfx · Dry pop @ 00.00.00.047 a-b"

    def test_handles_are_the_source_left_before_and_after(self) -> None:
        assert handle_frames(40, 100, 500) == (40, 360)
        assert handle_frames(0, 100, 100) == (0, 0)
        assert handle_frames(5, 10, None) is None


class TestHandoff:
    def test_music_and_ambience_are_locked_and_nothing_else(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path)
        f.run(ex)
        timeline = fake.projects[PROJECT].timeline
        assert timeline is not None

        locked = {timeline.GetTrackName(kind, index) for kind, index in sorted(timeline.locked)}
        assert locked == {n for n in locked if "Music" in n or "Ambience" in n}
        assert any("Music" in n for n in locked)
        state, _ = _check(ex, "handoff: locked layers")
        assert state is Verification.VERIFIED

    def test_the_edit_page_is_opened_because_a_lock_needs_it(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path)
        assert fake.page == "deliver"
        f.run(ex)

        assert fake.page == "edit"

    def test_a_lock_that_did_not_take_is_reported_not_claimed(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path)
        # a Resolve that ignores the page change: the lock call answers True and does nothing
        fake.OpenPage = lambda page: True  # type: ignore[method-assign]
        f.run(ex)

        state, detail = _check(ex, "handoff: locked layers")
        assert state is Verification.FAILED and "Edit page" in detail
        assert any("could not be locked" in w for w in ex.ledger.warnings)

    def test_clips_are_named_and_coloured_by_their_track(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path)
        state = f.run(ex)
        timeline = fake.projects[PROJECT].timeline
        assert timeline is not None
        assert state is not None

        names = {
            item.GetName(): item.GetClipColor()
            for lanes in timeline.tracks.values()
            for lane in lanes
            for item in lane
        }
        assert all(names.values()), names
        assert not any(len(n) == 32 and n.isalnum() for n in names)
        verdict, _ = _check(ex, "handoff: clip names and colours")
        assert verdict is Verification.VERIFIED

    def test_picture_and_sound_are_read_back_as_linked(self, tmp_path: Path) -> None:
        ex, _ = f.execution(tmp_path)
        f.run(ex)

        state, detail = _check(ex, "handoff: picture and sound")
        assert state is Verification.VERIFIED, detail

    def test_the_main_picture_is_checked_for_gaps(self, tmp_path: Path) -> None:
        ex, _ = f.execution(tmp_path)
        f.run(ex)

        state, _ = _check(ex, "handoff: main picture is continuous")
        assert state in {Verification.VERIFIED, Verification.PARTIALLY_VERIFIED}

    def test_off_means_the_timeline_is_left_as_before(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path, config=ResolveAdapterConfig(handoff=False))
        f.run(ex)
        timeline = fake.projects[PROJECT].timeline
        assert timeline is not None

        assert fake.page == "deliver" and not timeline.locked
        assert not [c for c in ex.ledger.checks if c.name.startswith("handoff:")]
        assert all(
            item.GetClipColor() == ""
            for lanes in timeline.tracks.values()
            for lane in lanes
            for item in lane
        )

    def test_the_clips_are_where_they_were_with_the_handoff_off(self, tmp_path: Path) -> None:
        """The handoff changes how the project looks, never what is in it."""
        on_dir, off_dir = tmp_path / "on", tmp_path / "off"
        on_dir.mkdir(), off_dir.mkdir()
        ex_on, fake_on = f.execution(on_dir)
        f.run(ex_on)
        ex_off, fake_off = f.execution(off_dir, config=ResolveAdapterConfig(handoff=False))
        f.run(ex_off)

        assert placed(fake_on) == placed(fake_off)


class TestSecondRun:
    def test_a_locked_layer_is_opened_for_new_clips_and_locked_again(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path)
        state = f.run(ex)
        timeline = fake.projects[PROJECT].timeline
        assert timeline is not None
        locked_before = set(timeline.locked)
        assert locked_before

        facts = f.facts_of()
        music = next(c for c in facts.clips if c.clip_id.startswith("a:music"))
        moved = replace(
            music,
            start_frame=music.start_frame,
            end_frame=music.end_frame + 5,
            source_frames=music.source_frames + 5,
        )
        facts = replace(facts, clips=tuple(moved if c is music else c for c in facts.clips))
        ex2, _ = f.rerun(tmp_path, fake, state, facts=facts)

        assert set(timeline.locked) == locked_before
        assert ex2.ledger.errors == []

    def test_a_layer_a_person_unlocked_stays_unlocked(self, tmp_path: Path) -> None:
        ex, fake = f.execution(tmp_path)
        state = f.run(ex)
        timeline = fake.projects[PROJECT].timeline
        assert timeline is not None
        for key in list(timeline.locked):
            timeline.locked.discard(key)  # the editor unlocked the music to change it

        f.rerun(tmp_path, fake, state)

        assert not timeline.locked

    def test_the_report_area_of_the_handoff_checks(self, tmp_path: Path) -> None:
        ex, _ = f.execution(tmp_path)
        f.run(ex)

        areas = {c.area for c in ex.ledger.checks if c.name.startswith("handoff:")}
        assert areas <= {Area.TRACK, Area.CLIP, Area.AUDIO}


def test_the_fake_follows_the_measured_lock_behaviour() -> None:
    fake = FakeResolve()
    project = fake.manager.CreateProject("p")
    assert project is not None
    timeline = project.new_timeline("t")
    assert timeline.SetTrackLock("audio", 1, True) is True
    assert timeline.GetIsTrackLocked("audio", 1) is False  # the Deliver page: no effect
    fake.OpenPage("edit")
    assert timeline.SetTrackLock("audio", 1, True) is True
    assert timeline.GetIsTrackLocked("audio", 1) is True

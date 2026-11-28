import sys; sys.path.insert(0, "scratch/handoff")
from ed import sub
R = "src/media_house/modules/resolve_adapter/"
S = R+"infrastructure/scripting.py"
sub(S, '''        wanted = {s.item_id: s for s in styles}
        timeline = self._timeline()
        done: dict[str, bool] = {}''', '''        wanted = {s.item_id: s for s in styles}
        timeline = self._timeline()
        offset = int(timeline.GetStartFrame() or 0)
        done: dict[str, bool] = {}''')
sub(S, "style = wanted.get(self._item_id(raw, kind, index, 0))", "style = wanted.get(\n                        self._item_id(raw, kind, index, int(raw.GetStart()) - offset)\n                    )")
sub(S, '''from media_house.modules.resolve_adapter.domain.live import (
    LiveItem,''', '''from media_house.modules.resolve_adapter.domain.live import (
    ItemStyle,
    LiveItem,''')

E = R+"application/execution.py"
sub(E, '''from media_house.modules.resolve_adapter.domain.live import (
    LiveItem,''', '''from media_house.modules.resolve_adapter.domain.handoff import check_handoff, handle_frames
from media_house.modules.resolve_adapter.domain.live import (
    ItemStyle,
    LiveItem,''')
sub(E, '''    meter: PictureMeter | None = None
    grades: dict[str, Cdl | None] = field(default_factory=dict)
''', '''    meter: PictureMeter | None = None
    grades: dict[str, Cdl | None] = field(default_factory=dict)
    #: Tracks this run created, and tracks it had to unlock to place clips on them (locked on
    #: delivery by an earlier run): the handoff locks exactly these again, never a track a person
    #: unlocked on purpose.
    new_tracks: set[tuple[str, int]] = field(default_factory=set)
    relock: set[tuple[str, int]] = field(default_factory=set)
''')
# open the page + record new tracks
sub(E, '''        before_v = have.video_tracks if have else 1
        before_a = have.audio_tracks if have else 1
''', '''        before_v = have.video_tracks if have else 1
        before_a = have.audio_tracks if have else 1
        if self.config.handoff:
            shown = self.backend.open_page("edit")
            self.ledger.op(
                "timeline",
                Area.PROJECT,
                "open the Edit page",
                OperationStatus.EXECUTED if shown else OperationStatus.PARTIAL,
                detail="track locks only take effect on the Edit page",
            )
            if not shown:
                self.ledger.warn("the Edit page could not be opened; track locks may not apply")
''')
sub(E, '''            created = track.index > (before_v if track.kind == "video" else before_a)
            live = now.track(track.kind, track.index)''', '''            created = track.index > (before_v if track.kind == "video" else before_a)
            if created or self.fresh:
                self.new_tracks.add((track.kind, track.index))
            live = now.track(track.kind, track.index)''')
# unlock before apply, lock after
sub(E, '''        self._apply(expected, wanted, snapshot)

    @staticmethod
    def _adopted(''', '''        self._unlock_layers(expected, snapshot)
        self._apply(expected, wanted, snapshot)
        self._lock_layers(expected)

    def _unlock_layers(self, expected: Expected, snapshot: TimelineSnapshot) -> None:
        """A layer an earlier run locked refuses new clips: open it for this run, lock it again."""
        if not self.config.handoff:
            return
        for track in expected.tracks:
            live = snapshot.track(track.kind, track.index)
            if track.lock and live is not None and live.locked:
                if self.backend.lock_track(track.kind, track.index, False):
                    self.relock.add((track.kind, track.index))
                else:
                    self.ledger.warn(f"{track.name} is locked and could not be opened for editing")

    def _lock_layers(self, expected: Expected) -> None:
        """Lock the continuous layers (music, ambience) so a ripple delete cannot cut them."""
        if not self.config.handoff:
            return
        own = self.new_tracks | self.relock
        locked: list[str] = []
        failed: list[str] = []
        for track in expected.tracks:
            if not track.lock or (track.kind, track.index) not in own:
                continue
            ok = self.backend.lock_track(track.kind, track.index, True)
            (locked if ok else failed).append(track.name)
        if locked or failed:
            self.ledger.op(
                "timeline",
                Area.TRACK,
                "lock the continuous layers",
                OperationStatus.PARTIAL if failed else OperationStatus.EXECUTED,
                verification=Verification.VERIFIED if not failed else Verification.FAILED,
                detail="locked: " + (", ".join(locked) or "-")
                + ("; not locked: " + ", ".join(failed) if failed else ""),
            )
        for name in failed:
            self.ledger.warn(f"{name} could not be locked: a ripple delete can cut it")

    def _style(self, wanted: Mapping[str, ExpectedItem], placed: list[str]) -> None:
        """Readable names and role colours on the clips this run placed."""
        if not self.config.handoff:
            return
        styles = [
            ItemStyle(self.element_item[e], wanted[e].label, wanted[e].color)
            for e in placed
            if e in self.element_item and (wanted[e].label or wanted[e].color)
        ]
        if not styles:
            return
        done = self.backend.style_items(styles)
        refused = sum(1 for ok in done.values() if not ok) + (len(styles) - len(done))
        self.ledger.op(
            "timeline",
            Area.CLIP,
            "name and colour the clips",
            OperationStatus.PARTIAL if refused else OperationStatus.EXECUTED,
            detail=f"{len(styles) - refused} of {len(styles)} clips"
            + (f"; {refused} not accepted" if refused else ""),
        )

    @staticmethod
    def _adopted(''')
sub(E, '''        self._link(wanted, set(place))
        self.checkpoint()
''', '''        self._link(wanted, set(place))
        self._style(wanted, place)
        self.checkpoint()
''')
# verify: handoff checks
sub(E, '''        checks.extend(self._identity_checks())
        if any(c.state is Verification.VERIFIED for c in checks if c.area is Area.CLIP):''', '''        checks.extend(self._identity_checks())
        if self.config.handoff:
            checks.extend(
                check_handoff(expected, snapshot, self.element_item, self._handles(expected, snapshot))
            )
        if any(c.state is Verification.VERIFIED for c in checks if c.area is Area.CLIP):''')
sub(E, '''    def _final_end(self, element_id: str) -> int:''', '''    def _handles(
        self, expected: Expected, snapshot: TimelineSnapshot
    ) -> dict[str, tuple[int, int]]:
        """Unused source before and after every picture clip (where the file's length is known)."""
        found: dict[str, tuple[int, int]] = {}
        for item in expected.items:
            pool = self.pool.get(item.asset_id)
            live = snapshot.item(self.element_item.get(item.element_id, ""))
            if item.kind != "video" or pool is None or live is None:
                continue
            handles = handle_frames(live.left_offset, item.src_frames, pool.frames)
            if handles is not None:
                found[item.element_id] = handles
        return found

    def _final_end(self, element_id: str) -> int:''')

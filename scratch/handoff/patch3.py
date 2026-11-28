import sys; sys.path.insert(0, "scratch/handoff")
from ed import sub
R = "src/media_house/modules/resolve_adapter/"

# --- ports
sub(R+"application/ports.py", '''from media_house.modules.resolve_adapter.domain.live import (
    Placed,''', '''from media_house.modules.resolve_adapter.domain.live import (
    ItemStyle,
    Placed,''')
sub(R+"application/ports.py", '''    def name_track(self, kind: str, index: int, name: str) -> bool: ...
''', '''    def name_track(self, kind: str, index: int, name: str) -> bool: ...

    def open_page(self, page: str) -> bool:
        """Show a page of Resolve (``edit``). Some calls only take effect on the Edit page."""
        ...

    def lock_track(self, kind: str, index: int, locked: bool) -> bool:
        """Lock or unlock a track; ``True`` only when the lock reads back as asked."""
        ...

    def style_items(self, styles: Sequence[ItemStyle]) -> dict[str, bool]:
        """Name and colour clips; item id -> whether every asked field was accepted."""
        ...
''')

# --- scripting
S = R+"infrastructure/scripting.py"
sub(S, '''    @_guarded
    def place(self, requests: Sequence[PlaceRequest]) -> tuple[Placed, ...]:''', '''    @_guarded
    def open_page(self, page: str) -> bool:
        return bool(self._call("open the page", self._need().OpenPage, page))

    @_guarded
    def lock_track(self, kind: str, index: int, locked: bool) -> bool:
        timeline = self._timeline()
        accepted = bool(self._call("lock the track", timeline.SetTrackLock, kind, index, locked))
        # Resolve answers True and does nothing off the Edit page: only the read-back counts.
        return accepted and bool(timeline.GetIsTrackLocked(kind, index)) == locked

    @_guarded
    def style_items(self, styles: Sequence[ItemStyle]) -> dict[str, bool]:
        wanted = {s.item_id: s for s in styles}
        timeline = self._timeline()
        done: dict[str, bool] = {}
        for kind in ("video", "audio"):
            for index in range(1, int(timeline.GetTrackCount(kind) or 0) + 1):
                for raw in timeline.GetItemListInTrack(kind, index) or []:
                    style = wanted.get(self._item_id(raw, kind, index, 0))
                    if style is None:
                        continue
                    ok = True
                    if style.name:
                        ok = bool(self._call("name the clip", raw.SetName, style.name)) and ok
                    if style.color:
                        ok = bool(self._call("colour the clip", raw.SetClipColor, style.color)) and ok
                    done[style.item_id] = ok
        return done

    @_guarded
    def place(self, requests: Sequence[PlaceRequest]) -> tuple[Placed, ...]:''')
sub(S, '''            enabled=bool(raw.GetClipEnabled()) if hasattr(raw, "GetClipEnabled") else True,
            properties=props,
        )''', '''            enabled=bool(raw.GetClipEnabled()) if hasattr(raw, "GetClipEnabled") else True,
            properties=props,
            color=str(raw.GetClipColor() or "") if hasattr(raw, "GetClipColor") else "",
            linked=tuple(
                str(other.GetUniqueId())
                for other in (raw.GetLinkedItems() or [])
                if hasattr(other, "GetUniqueId")
            )
            if hasattr(raw, "GetLinkedItems")
            else (),
        )''')

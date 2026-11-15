"""My Reaction Library: the owner's photos, the poses made from them, and their review state.

Storage is the Media Library (pictures tagged ``reaction``, the ``reaction.*`` metadata of
``domain.reaction_library``); generation is visual asset generation's policy-gated image
generation with the owner's ORIGINAL photos as identity references. A generated pose starts
``pending``: thumbnails use it only after the owner approved it.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

from media_house.modules.media_library.application.contracts import (
    MediaAssetDto,
    MediaError,
    MediaLibrary,
    MediaQuery,
    MediaType,
)
from media_house.modules.thumbnail_design.application.advisor import ThumbnailAdvisorSlot
from media_house.modules.thumbnail_design.application.reactions import REACTION_TAG
from media_house.modules.thumbnail_design.domain.reaction_library import (
    POSES_BY_ID,
    Expression,
    Gaze,
    ReactionInfo,
    ReactionKind,
    ReactionStatus,
    pose_prompt,
)
from media_house.modules.visual_asset_generation.application.contracts import (
    GenerateImageCommand,
    GenerationKind,
    GenerationRequest,
    ImageGenerationService,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok, Result

#: The size the poses are asked for (3:4, enough for a 1920 master's face slot).
POSE_WIDTH: Final = 896
POSE_HEIGHT: Final = 1200
MAX_REFERENCES: Final = 6


@dataclass(frozen=True, slots=True)
class ReactionEntry:
    info: ReactionInfo
    #: A local file to preview, ``None`` when it is not available.
    path: str | None


@dataclass(frozen=True, slots=True)
class GenerationOutcome:
    made: tuple[ReactionEntry, ...]
    #: Pose label -> why it failed.
    failed: tuple[tuple[str, str], ...]


class ReactionLibrary:
    def __init__(
        self,
        library: MediaLibrary,
        generator: ImageGenerationService,
        advisors: ThumbnailAdvisorSlot,
        nonce: Callable[[], str],
    ) -> None:
        self._library = library
        self._generator = generator
        self._advisors = advisors
        self._nonce = nonce

    # --- read ----------------------------------------------------------------------------------

    def entries(self) -> tuple[ReactionEntry, ...]:
        page = self._library.search(
            MediaQuery(
                media_types=frozenset({MediaType.IMAGE}),
                tags=frozenset({REACTION_TAG}),
                page_size=MediaQuery.MAX_PAGE_SIZE,
            )
        )
        return tuple(self._entry(a) for a in page.items)

    def infos(self) -> tuple[ReactionInfo, ...]:
        return tuple(e.info for e in self.entries())

    def _entry(self, asset: MediaAssetDto) -> ReactionEntry:
        info = ReactionInfo.from_metadata(
            asset.id, asset.display_name, asset.metadata, favorite=asset.is_favorite
        )
        local = self._library.local_path(asset.id)
        return ReactionEntry(info, str(local.value) if isinstance(local, Ok) else None)

    # --- originals -----------------------------------------------------------------------------

    def import_photos(
        self, paths: Sequence[Path], ctx: JobContext
    ) -> Result[tuple[ReactionEntry, ...], MediaError]:
        """Import the owner's photos; with an AI advisor each one is tagged (expression, gaze)."""
        made: list[ReactionEntry] = []
        for done, path in enumerate(paths):
            ctx.raise_if_cancelled()
            ctx.progress.report(done, len(paths), f"Importing {path.name}")
            imported = self._library.import_file(path, tags=(REACTION_TAG,))
            if isinstance(imported, Err):
                return imported
            asset = imported.value.asset
            tagged = self._library.add_tags(asset.id, (REACTION_TAG,))
            if isinstance(tagged, Err):
                return tagged
            info = ReactionInfo.from_metadata(asset.id, asset.display_name, asset.metadata)
            if "reaction" not in asset.metadata:  # a first import: describe it
                info = replace(info, kind=ReactionKind.ORIGINAL, status=ReactionStatus.APPROVED)
                info = self._described(info, path)
                updated = self._library.update_metadata(asset.id, info.to_metadata())
                if isinstance(updated, Err):
                    return updated
            fresh = self._library.get(asset.id)
            made.append(self._entry(fresh.value if isinstance(fresh, Ok) else asset))
        ctx.progress.report(len(paths), len(paths), "Photos imported")
        return Ok(tuple(made))

    def _described(self, info: ReactionInfo, path: Path) -> ReactionInfo:
        advisor = self._advisors.creative
        if advisor is None:
            return info
        try:
            advice = advisor.describe_reaction(path)
        except Exception:  # noqa: BLE001 - advice is optional, a failing model never blocks
            return info
        if not advice:
            return info
        expression = str(advice.get("expression", "")).lower()
        gaze = str(advice.get("gaze", "")).lower()
        return replace(
            info,
            expression=Expression(expression)
            if expression in Expression._value2member_map_
            else info.expression,
            gaze=Gaze(gaze) if gaze in Gaze._value2member_map_ else info.gaze,
            gesture=str(advice.get("gesture", ""))[:40],
        )

    def references(self) -> tuple[ReactionEntry, ...]:
        """The owner's own photos (identity references for generation)."""
        return tuple(
            e
            for e in self.entries()
            if e.info.kind is ReactionKind.ORIGINAL and e.info.status is not ReactionStatus.REJECTED
        )

    # --- generated poses -----------------------------------------------------------------------

    def generate(
        self,
        pose_ids: Sequence[str],
        ctx: JobContext,
        *,
        reference_ids: Sequence[str] = (),
        appearance: str = "",
    ) -> Result[GenerationOutcome, MediaError]:
        refs = list(reference_ids) or [e.info.asset_id for e in self.references()]
        files: list[str] = []
        for asset_id in refs[:MAX_REFERENCES]:
            local = self._library.local_path(asset_id)
            if isinstance(local, Err):
                return local
            files.append(str(local.value))
        made: list[ReactionEntry] = []
        failed: list[tuple[str, str]] = []
        poses = [POSES_BY_ID[p] for p in pose_ids if p in POSES_BY_ID]
        if not files:
            return Ok(
                GenerationOutcome(
                    (), tuple((p.label, "Add photos of yourself first.") for p in poses)
                )
            )
        for done, pose in enumerate(poses):
            ctx.raise_if_cancelled()
            ctx.progress.report(done, len(poses), f"Generating: {pose.label}")
            request = GenerationRequest(
                request_id=f"reaction-{pose.pose_id}-{self._nonce()}",
                concept=f"Reaction · {pose.label}",
                kind=GenerationKind.CREATOR_REACTION,
                prompt=pose_prompt(pose, len(files), appearance),
                reason="The owner asked for this reaction pose for thumbnails.",
                width=POSE_WIDTH,
                height=POSE_HEIGHT,
                references=tuple(files),
            )
            result = self._generator.execute(GenerateImageCommand(request=request), ctx)
            if isinstance(result, Err):
                failed.append((pose.label, result.error.user_message))
                continue
            asset = result.value.asset
            info = ReactionInfo(
                asset_id=asset.id,
                name=pose.label,
                expression=pose.expression,
                gaze=pose.gaze,
                gesture=pose.gesture,
                kind=ReactionKind.GENERATED,
                status=ReactionStatus.PENDING,
                pose_id=pose.pose_id,
            )
            tagged = self._library.add_tags(asset.id, (REACTION_TAG,))
            if isinstance(tagged, Err):
                return tagged
            described = self._library.update_metadata(asset.id, info.to_metadata())
            if isinstance(described, Err):
                return described
            renamed = self._library.rename(asset.id, f"Reaction · {pose.label}")
            if isinstance(renamed, Err):
                return renamed
            made.append(self._entry(renamed.value))
        ctx.progress.report(len(poses), len(poses), "Poses ready")
        return Ok(GenerationOutcome(tuple(made), tuple(failed)))

    # --- review --------------------------------------------------------------------------------

    def update(self, info: ReactionInfo) -> Result[ReactionEntry, MediaError]:
        """Store what a reaction shows and its review state (expression, gaze, labels, status)."""
        updated = self._library.update_metadata(info.asset_id, info.to_metadata())
        if isinstance(updated, Err):
            return updated
        if updated.value.display_name != info.name and info.name.strip():
            renamed = self._library.rename(info.asset_id, info.name.strip())
            if isinstance(renamed, Err):
                return renamed
            updated = renamed
        if updated.value.is_favorite != info.favorite:
            fav = self._library.set_favorite(info.asset_id, info.favorite)
            if isinstance(fav, Err):
                return fav
            updated = fav
        return Ok(self._entry(updated.value))

    def remove(self, asset_id: str) -> Result[None, MediaError]:
        """Generated poses are deleted; the owner's own photos only leave the collection."""
        asset = self._library.get(asset_id)
        if isinstance(asset, Err):
            return asset
        info = ReactionInfo.from_metadata(asset_id, asset.value.display_name, asset.value.metadata)
        if info.kind is ReactionKind.GENERATED:
            deleted = self._library.delete(asset_id)
            return Ok(None) if isinstance(deleted, Ok) else deleted
        untagged = self._library.remove_tags(asset_id, (REACTION_TAG,))
        return Ok(None) if isinstance(untagged, Ok) else untagged

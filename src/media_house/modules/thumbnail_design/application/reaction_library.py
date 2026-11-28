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
from media_house.modules.thumbnail_design.application.inputs import (
    REACTION_CANVAS,
    InputError,
    PictureFiles,
)
from media_house.modules.thumbnail_design.application.ports import ReferencePictures
from media_house.modules.thumbnail_design.application.reactions import REACTION_TAG
from media_house.modules.thumbnail_design.domain.reaction_library import (
    POSES_BY_ID,
    Expression,
    Gaze,
    ReactionInfo,
    ReactionKind,
    ReactionStatus,
    base_photo,
    pose_prompt,
)
from media_house.modules.visual_asset_generation.application.contracts import (
    GenerateImageCommand,
    GenerationKind,
    GenerationNotAvailable,
    GenerationRequest,
    ImageGenerationService,
)
from media_house.shared.concurrency import JobContext
from media_house.shared.errors import Err, Ok, Result
from media_house.shared.filesystem import AppPaths

#: The size the poses are asked for (3:4, enough for a 1920 master's face slot).
POSE_WIDTH: Final = 896
POSE_HEIGHT: Final = 1200
MAX_REFERENCES: Final = 6
NO_PHOTOS: Final = "Add photos of yourself first."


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
        *,
        files: PictureFiles,
        references: ReferencePictures,
        paths: AppPaths,
    ) -> None:
        self._library = library
        self._generator = generator
        self._advisors = advisors
        self._nonce = nonce
        self._files = files
        self._refs = references
        self._paths = paths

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
    ) -> Result[GenerationOutcome, InputError]:
        """Edit the owner's own photo into each pose, with head close-ups as identity.

        Stops at the first refusal of the generator (budget used up, no key, provider down):
        the remaining poses are reported as not made, never retried.
        """
        poses = [POSES_BY_ID[p] for p in pose_ids if p in POSES_BY_ID]
        originals = [e.info for e in self.references()]
        if reference_ids:
            originals = [o for o in originals if o.asset_id in set(reference_ids)]
        originals = originals[:MAX_REFERENCES]
        if not originals:
            return Ok(GenerationOutcome((), tuple((p.label, NO_PHOTOS) for p in poses)))
        made: list[ReactionEntry] = []
        failed: list[tuple[str, str]] = []
        with self._paths.temporary_directory(prefix="reaction-refs-") as tmp:
            full: dict[str, str] = {}
            heads: list[str] = []
            for info in originals:
                ctx.raise_if_cancelled()
                cut = self._files.cutout("reaction", info.asset_id, REACTION_CANVAS, ctx)
                if isinstance(cut, Err):
                    return cut
                full[info.asset_id] = str(
                    self._refs.on_grey(cut.value, tmp / f"{info.asset_id}.jpg")
                )
                heads.append(str(self._refs.head(cut.value, tmp / f"{info.asset_id}_head.jpg")))
            for done, pose in enumerate(poses):
                ctx.raise_if_cancelled()
                ctx.progress.report(done, len(poses), f"Generating: {pose.label}")
                base = base_photo(originals, pose) or originals[0]
                request = GenerationRequest(
                    request_id=f"reaction-{pose.pose_id}-{self._nonce()}",
                    concept=f"Reaction · {pose.label}",
                    kind=GenerationKind.CREATOR_REACTION,
                    prompt=pose_prompt(pose, len(heads), appearance),
                    reason="The owner asked for this reaction pose for thumbnails.",
                    width=POSE_WIDTH,
                    height=POSE_HEIGHT,
                    references=(full[base.asset_id], *heads),
                )
                result = self._generator.execute(GenerateImageCommand(request=request), ctx)
                if isinstance(result, Err):
                    failed.append((pose.label, result.error.user_message))
                    if isinstance(result.error, GenerationNotAvailable):
                        failed.extend((p.label, "not attempted") for p in poses[done + 1 :])
                        break
                    continue
                entry = self._register(result.value.asset, pose.pose_id)
                if isinstance(entry, Err):
                    return entry
                made.append(entry.value)
        ctx.progress.report(len(poses), len(poses), "Poses ready")
        return Ok(GenerationOutcome(tuple(made), tuple(failed)))

    def _register(self, asset: MediaAssetDto, pose_id: str) -> Result[ReactionEntry, MediaError]:
        pose = POSES_BY_ID[pose_id]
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
        return Ok(self._entry(renamed.value))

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

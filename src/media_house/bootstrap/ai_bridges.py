"""Composition-root AI bridges wiring optional advisors, VLM gateway, and GPU pressure."""

import json
from collections.abc import Sequence
from pathlib import Path

from media_house.core.modules import Container, DependencyError
from media_house.modules.caption_engine.application.contracts import (
    AiEmojiCandidateDto,
    AiEmojiGroupDto,
    CaptionAdvisorSlot,
    EmojiContextBatchItem,
)
from media_house.modules.content_intelligence.application.contracts import (
    DecisionService,
    GpuPressureBridge,
    ImageFramePart,
    NoulQuestion,
    PaidSpend,
    TaskProfile,
    TaskTextGenerator,
    json_object_validator,
)
from media_house.modules.media_pipeline.application.contracts import GpuPressureTracker
from media_house.modules.music_and_sound_design.application.contracts import (
    CreativeSfxProposal,
    MusicBreakProposal,
    MusicDirectionProposal,
    SoundDesignAdvisorSlot,
    SoundDirectionAdvice,
    SoundDirectionRequest,
)
from media_house.modules.opportunity_engine.application.contracts import OpportunityAdvisorSlot
from media_house.modules.revision_engine.application.contracts import RevisionAdvisorSlot
from media_house.modules.screen_recording_intelligence.application.contracts import (
    ScreenSemanticSlot,
)
from media_house.modules.thumbnail_design.application.contracts import (
    Advice,
    ThumbnailAdvisorSlot,
)
from media_house.modules.video_intelligence.application.contracts import (
    RemoteVisionRegistry,
    VisionImageInput,
    VisionLanguageAnalyzer,
    VisionReply,
)
from media_house.modules.visual_asset_generation.application.contracts import PaidSpendSlot
from media_house.shared.concurrency import CancellationToken
from media_house.shared.configuration import AppSettings
from media_house.shared.errors import ExternalSystemError, MediaHouseError
from media_house.shared.logging import get_logger

_log = get_logger(__name__)


def _try_resolve[T](container: Container, key: type[T]) -> T | None:
    try:
        return container.resolve(key)
    except DependencyError:
        return None


class _RouterVisionBackend:
    """Routes VLM keyframe analysis through Content Intelligence's budgeted AI router."""

    def __init__(self, container: Container) -> None:
        self._container = container

    def _generator(self) -> TaskTextGenerator | None:
        return _try_resolve(self._container, TaskTextGenerator)

    def identity(self) -> str:
        gen = self._generator()
        return (
            "vision-router/unavailable"
            if gen is None
            else gen.identity(TaskProfile.VISION_MULTIMODAL)
        )

    def unavailable(self) -> str | None:
        gen = self._generator()
        if gen is None:
            return "task text generator is not registered"
        if not gen.is_enabled(TaskProfile.VISION_MULTIMODAL):
            return "vision multimodal tier disabled by policy"
        return gen.unavailable(TaskProfile.VISION_MULTIMODAL)

    def describe(
        self,
        prompt: str,
        images: Sequence[VisionImageInput],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
    ) -> VisionReply:
        gen = self._generator()
        if gen is None or not gen.is_enabled(TaskProfile.VISION_MULTIMODAL):
            raise ExternalSystemError(
                "Remote vision backend disabled",
                user_message="Remote multimodal vision tier is disabled by policy.",
            )
        parts = tuple(
            ImageFramePart(mime_type=img.mime_type, data_base64=img.data_base64) for img in images
        )
        try:
            outcome = gen.generate_for_task(
                TaskProfile.VISION_MULTIMODAL,
                "Describe concisely what is visible in these video frames.",
                prompt,
                cancellation,
                images=parts,
                source_asset_id=source_asset_id,
                prompt_version="1",
                schema_version="1",
            )
        except MediaHouseError as exc:
            raise ExternalSystemError(str(exc), user_message=exc.user_message) from exc
        return VisionReply(
            text=outcome.text,
            provider=outcome.provenance.provider,
            model=outcome.provenance.model,
            tier=outcome.provenance.route_tier.value,
            cost_usd=outcome.provenance.cost_usd,
        )


def _run_short_list_advice(
    container: Container,
    *,
    profile: TaskProfile,
    system: str,
    payload: dict[str, object],
    key: str,
) -> tuple[str, ...]:
    gen = _try_resolve(container, TaskTextGenerator)
    if gen is None or not gen.is_enabled(profile) or gen.unavailable(profile) is not None:
        return ()
    try:
        outcome = gen.generate_for_task(
            profile,
            system,
            json.dumps(payload, sort_keys=True),
            CancellationToken(),
            validator=json_object_validator(required_keys=(key,)),
            prompt_version="1",
            schema_version="1",
        )
        parsed = json.loads(outcome.text)
    except (MediaHouseError, ValueError, TypeError) as exc:
        _log.debug("Optional AI advisory skipped", key=key, error=str(exc))
        return ()
    raw = parsed.get(key) if isinstance(parsed, dict) else None
    if not isinstance(raw, list):
        return ()
    return tuple(f"AI advice: {str(item).strip()}" for item in raw[:4] if str(item).strip())


class _OpportunityAdvisorBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def advise(self, script_text: str, chosen_labels: tuple[str, ...]) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.FAST_STRUCTURED,
            system=(
                "Provide up to 3 concise graphic/B-roll opportunity tips for the script. "
                'Return JSON only: {"notes": ["..."]}.'
            ),
            payload={"script_excerpt": script_text[:1500], "chosen": list(chosen_labels)},
            key="notes",
        )


class _CaptionStylingBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def advise_styling(self, texts: tuple[str, ...]) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.FAST_STRUCTURED,
            system=(
                "Identify key emphasis words or concise phrasing tweaks for captions. "
                'Return JSON only: {"tips": ["..."]}.'
            ),
            payload={"captions": list(texts)},
            key="tips",
        )


class _EmojiIntelligenceBridge:
    """Batched semantic emoji classifier using Content Intelligence's budgeted AI router."""

    _BATCH_SIZE = 20

    def __init__(self, container: Container) -> None:
        self._container = container

    def identity(self) -> str:
        gen = _try_resolve(self._container, TaskTextGenerator)
        if (
            gen is None
            or not gen.is_enabled(TaskProfile.FAST_STRUCTURED)
            or gen.unavailable(TaskProfile.FAST_STRUCTURED) is not None
        ):
            return ""
        return f"emoji-ai:{gen.identity(TaskProfile.FAST_STRUCTURED)}"

    def classify_batch(
        self,
        items: Sequence[EmojiContextBatchItem],
        *,
        categories: tuple[str, ...],
        style_preset: str,
        language: str,
    ) -> tuple[AiEmojiGroupDto, ...]:
        gen = _try_resolve(self._container, TaskTextGenerator)
        if (
            gen is None
            or not items
            or not gen.is_enabled(TaskProfile.FAST_STRUCTURED)
            or gen.unavailable(TaskProfile.FAST_STRUCTURED) is not None
        ):
            return ()
        system = (
            "You are a senior motion-graphics editor choosing contextually relevant emojis for "
            f"{language} video captions (preset: {style_preset}). "
            "Understand literal vs figurative meaning (e.g. 'Der Preis ist explodiert' means "
            "rising prices 📈/💸/🤯, NOT a literal 💥 explosion), humor, sarcasm, emphasis, "
            "and surrounding sentence context. Never pick an emoji when a caption is ordinary "
            "filler or negated. Return 0-3 ranked candidates per caption group; omit weak groups. "
            f"Allowed categories: {', '.join(categories)}. "
            "Allowed animation_style: throw_in, pop_bounce, spin_in, impact, drop_in, burst_up, "
            "fast_fly, gentle_drop. Allowed timing_strategy: keyword, caption_start, emphasis, "
            "after_punchline. Return JSON only: "
            '{"items": [{"group_id": "...", "figurative": false, "tone": "...", "confidence": 0.9, '
            '"candidates": [{"emoji": "💶", "category": "MONEY", "relevance": 0.95, '
            '"word_index": 2, "reason": "...", "animation_style": "pop_bounce", '
            '"timing_strategy": "keyword"}]}]}.'
        )
        out: list[AiEmojiGroupDto] = []
        for start in range(0, len(items), self._BATCH_SIZE):
            chunk = items[start : start + self._BATCH_SIZE]
            payload = {
                "captions": [
                    {
                        "group_id": item.group_id,
                        "caption": item.caption_text,
                        "words": list(item.words),
                        "prev_sentence": item.previous_sentence,
                        "sentence": item.current_sentence,
                        "next_sentence": item.next_sentence,
                        "beat": item.beat_function,
                        "caveat": item.caveat,
                    }
                    for item in chunk
                ]
            }
            try:
                outcome = gen.generate_for_task(
                    TaskProfile.FAST_STRUCTURED,
                    system,
                    json.dumps(payload, sort_keys=True, ensure_ascii=False),
                    CancellationToken(),
                    validator=json_object_validator(required_keys=("items",)),
                    prompt_version="emoji-v1",
                    schema_version="1",
                )
                parsed = json.loads(outcome.text)
            except (MediaHouseError, ValueError, TypeError) as exc:
                _log.debug("Batched emoji AI classification skipped", error=str(exc))
                continue
            raw_items = parsed.get("items") if isinstance(parsed, dict) else None
            if not isinstance(raw_items, list):
                continue
            for row in raw_items:
                if not isinstance(row, dict):
                    continue
                gid = str(row.get("group_id") or "").strip()
                raw_cands = row.get("candidates")
                if not gid or not isinstance(raw_cands, list):
                    continue
                cands: list[AiEmojiCandidateDto] = []
                for c in raw_cands[:4]:
                    if not isinstance(c, dict):
                        continue
                    glyph = str(c.get("emoji") or "").strip()
                    if not glyph or " " in glyph:
                        continue
                    try:
                        rel = float(c.get("relevance", 0.0))
                        widx = int(c.get("word_index", 0))
                    except (TypeError, ValueError):
                        continue
                    cands.append(
                        AiEmojiCandidateDto(
                            emoji=glyph,
                            category=str(c.get("category") or "REACTION").upper(),
                            relevance=min(max(rel, 0.0), 1.0),
                            reason=str(c.get("reason") or "")[:160],
                            word_index=max(0, widx),
                            animation_style=str(c.get("animation_style") or ""),
                            timing_strategy=str(c.get("timing_strategy") or "keyword"),
                        )
                    )
                if cands:
                    try:
                        conf = float(row.get("confidence", cands[0].relevance))
                    except (TypeError, ValueError):
                        conf = cands[0].relevance
                    out.append(
                        AiEmojiGroupDto(
                            group_id=gid,
                            candidates=tuple(cands),
                            confidence=min(max(conf, 0.0), 1.0),
                            tone=str(row.get("tone") or ""),
                            figurative=bool(row.get("figurative", False)),
                        )
                    )
        return tuple(out)


class _ThumbnailCopyBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def critique_brief(
        self, headlines: tuple[str, ...], product_names: tuple[str, ...]
    ) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.FAST_STRUCTURED,
            system=(
                "Give up to 3 concise YouTube thumbnail CTR & headline punchiness critiques. "
                'Return JSON only: {"tips": ["..."]}.'
            ),
            payload={"headlines": list(headlines), "products": list(product_names)},
            key="tips",
        )


class _ThumbnailCreativeBridge:
    """Creative-director advice for the Thumbnail Studio through the budgeted AI router."""

    def __init__(self, container: Container) -> None:
        self._container = container

    def _json(
        self,
        profile: TaskProfile,
        system: str,
        payload: dict[str, object],
        *,
        picture: Path | None = None,
        required: tuple[str, ...] = (),
    ) -> Advice | None:
        gen = _try_resolve(self._container, TaskTextGenerator)
        if gen is None or not gen.is_enabled(profile) or gen.unavailable(profile) is not None:
            return None
        images: tuple[ImageFramePart, ...] = ()
        if picture is not None:
            encoded = _jpeg_base64(picture)
            if encoded is None:
                return None
            images = (ImageFramePart(mime_type="image/jpeg", data_base64=encoded),)
        try:
            outcome = gen.generate_for_task(
                profile,
                system,
                json.dumps(payload, sort_keys=True, ensure_ascii=False),
                CancellationToken(),
                images=images,
                validator=json_object_validator(required_keys=required),
                prompt_version="1",
                schema_version="1",
            )
            parsed = json.loads(outcome.text)
        except (MediaHouseError, ValueError, TypeError) as exc:
            _log.debug("Thumbnail advice skipped", error=str(exc))
            return None
        return parsed if isinstance(parsed, dict) else None

    def concepts(self, brief: Advice) -> Advice | None:
        return self._json(
            TaskProfile.FAST_STRUCTURED,
            "You are the creative director of a German fireworks YouTube channel (MEsc). Write "
            "thumbnail words for three different concepts. Words must be German, punchy, true to "
            "the title. Prefer ONE line of 1-2 words; never more than 3 words in total and 14 "
            "characters per line. 'accent' is the one "
            "word (or part of a word) to colour. 'hook' is one sentence on the curiosity gap. "
            'Return JSON only: {"concepts": [{"lines": ["..."], "accent": "...", "hook": "..."}]}.',
            dict(brief),
            required=("concepts",),
        )

    def describe_reaction(self, picture: Path) -> Advice | None:
        return self._json(
            TaskProfile.VISION_MULTIMODAL,
            "Describe the person's reaction for a thumbnail library. expression is one of "
            "shocked, excited, pointing, confused, suspicious, thinking, laughing, smiling, "
            "serious, disappointed, scared, neutral, other. gaze is where they look as seen in "
            "the picture: camera, left, right, up, down. gesture: a few words or empty. "
            'Return JSON only: {"expression": "...", "gaze": "...", "gesture": "..."}.',
            {},
            picture=picture,
            required=("expression", "gaze"),
        )

    def describe_reference(self, picture: Path) -> Advice | None:
        return self._json(
            TaskProfile.VISION_MULTIMODAL,
            "Analyse this YouTube thumbnail's design. face_side: left, right or none. "
            "text_position: top or bottom. words: how many words of text. objects: how many "
            "main objects. notes: up to 4 short reasons why it works. "
            'Return JSON only: {"face_side": "...", "text_position": "...", "words": 0, '
            '"objects": 0, "notes": ["..."]}.',
            {},
            picture=picture,
            required=("face_side", "text_position"),
        )

    def critique(self, picture: Path, context: Advice) -> tuple[str, ...]:
        advice = self._json(
            TaskProfile.VISION_MULTIMODAL,
            "You are a strict YouTube thumbnail critic. Look at the thumbnail as a phone viewer "
            "would (small). Give up to 4 short, concrete notes on what is weak, confusing or "
            "unreadable, and what to change. Do not predict click-through rates. "
            'Return JSON only: {"notes": ["..."]}.',
            dict(context),
            picture=picture,
            required=("notes",),
        )
        notes = advice.get("notes") if advice else None
        if not isinstance(notes, list):
            return ()
        return tuple(str(n).strip() for n in notes[:4] if str(n).strip())

    def look(
        self, system: str, payload: Advice, pictures: Sequence[tuple[Path, int]]
    ) -> Advice | None:
        """One vision reviewer of the thumbnail review team. Sends the pictures only with the
        owner's thumbnail permission (``ai.allow_thumbnail_upload``) or the global one."""
        gen = _try_resolve(self._container, TaskTextGenerator)
        settings = _try_resolve(self._container, AppSettings)
        if gen is None or settings is None:
            return None
        consent = settings.ai.allow_thumbnail_upload
        images = []
        for path, side in pictures:
            encoded = _jpeg_base64(path, side)
            if encoded is None:
                return None
            images.append(ImageFramePart(mime_type="image/jpeg", data_base64=encoded))
        try:
            outcome = gen.generate_for_task(
                TaskProfile.VISION_MULTIMODAL,
                system,
                json.dumps(payload, sort_keys=True, ensure_ascii=False),
                CancellationToken(),
                images=tuple(images),
                validator=json_object_validator(required_keys=("scores", "issues")),
                prompt_version="review-1",
                schema_version="1",
                media_consent=consent,
            )
            parsed = json.loads(outcome.text)
        except (MediaHouseError, ValueError, TypeError) as exc:
            _log.info("Thumbnail vision review skipped", error=str(exc))
            return None
        if not isinstance(parsed, dict):
            return None
        parsed["_model"] = outcome.provenance.model
        return parsed


def _jpeg_base64(path: Path, side: int = 768) -> str | None:
    import base64
    from io import BytesIO

    from PIL import Image

    try:
        with Image.open(path) as im:
            rgb = im.convert("RGB")
    except OSError:
        return None
    rgb.thumbnail((side, side))
    buffer = BytesIO()
    rgb.save(buffer, format="JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


class _RevisionAdviceBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def suggest_fixes(self, feedback: tuple[str, ...], issues: tuple[str, ...]) -> tuple[str, ...]:
        return _run_short_list_advice(
            self._container,
            profile=TaskProfile.REASONING_EDITORIAL,
            system=(
                "Propose concise actionable revision steps resolving ambiguous feedback/QC issues. "
                'Return JSON only: {"proposals": ["..."]}.'
            ),
            payload={"feedback": list(feedback), "issues": list(issues)},
            key="proposals",
        )


class _ScreenSemanticBridge:
    def __init__(self, container: Container) -> None:
        self._container = container

    def describe_ui_frames(self, prompt: str, frame_paths: tuple[Path, ...]) -> str | None:
        analyzer = _try_resolve(self._container, VisionLanguageAnalyzer)
        if analyzer is None or not frame_paths:
            return None
        images: list[VisionImageInput] = []
        import base64

        for path in frame_paths[:3]:
            if path.is_file():
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                images.append(VisionImageInput("image/jpeg", encoded))
        if not images:
            return None
        try:
            reply = analyzer.analyze_frames(prompt, tuple(images), CancellationToken())
        except MediaHouseError:
            return None
        return reply.text.strip() or None


#: Jev cross-model verification threshold (20-item live German sound benchmark:
#: 100.0% accuracy, 0 FP, 0 FN at 0.50; genuine hits 0.52-0.93, figurative traps 0.08-0.49).
_JEV_SOUND_VERIFY_THRESHOLD = 0.50


class _SoundDesignAdvisorBridge:
    """Two-stage creative sound & YungBrooke music director:
    1. Batched structured chat LLM (``TaskProfile.FAST_STRUCTURED``) proposes creative SFX,
       music direction, and intentional breaks using full transcript + real catalog IDs.
    2. Optional Jev (``DecisionService``, e.g. ``typesafe/jev-1.14``) cross-model verification
       gate (~270 ms, ~$0.0002) vetoes figurative/off-tone false positives before placement.
    """

    def __init__(self, container: Container) -> None:
        self._container = container

    def _decision_service(self) -> DecisionService | None:
        dec = _try_resolve(self._container, DecisionService)
        if dec is None or not dec.is_enabled():
            return None
        return dec

    def identity(self) -> str:
        gen = _try_resolve(self._container, TaskTextGenerator)
        if (
            gen is None
            or not gen.is_enabled(TaskProfile.FAST_STRUCTURED)
            or gen.unavailable(TaskProfile.FAST_STRUCTURED) is not None
        ):
            return ""
        base = f"sound-director:{gen.identity(TaskProfile.FAST_STRUCTURED)}"
        dec = self._decision_service()
        return f"{base}+{dec.identity()}" if dec is not None else base

    def advise(
        self, request: SoundDirectionRequest, cancellation: CancellationToken
    ) -> SoundDirectionAdvice | None:
        gen = _try_resolve(self._container, TaskTextGenerator)
        if (
            gen is None
            or not gen.is_enabled(TaskProfile.FAST_STRUCTURED)
            or gen.unavailable(TaskProfile.FAST_STRUCTURED) is not None
        ):
            return None
        system = (
            "You are a senior film sound designer and music supervisor for Media House. "
            "Analyze the complete surrounding transcript, visual events, and ONLY the provided "
            "YungBrooke music catalog and SFX catalog. STRICT RULES:\n"
            "1. The speaking voice is ALWAYS the loudest, clearest element. Be conservative!\n"
            "2. Mandatory animation SFX (pops, whooshes, emojis) are already placed "
            "deterministically: ONLY propose contextual creative SFX that genuinely improve "
            "storytelling (comedy punchline, money/price emphasis, dramatic reveal impact, "
            "justified riser before a major payoff).\n"
            "3. Never trigger SFX from figurative words (e.g. 'prices exploded' is NOT a "
            "literal explosion).\n"
            "4. Risers are RARE: only before a major reveal with >=1.2s build-up and real "
            "visual payoff.\n"
            "5. ONLY use exact asset_id / track_id values from the provided catalog; NEVER "
            "invent paths.\n"
            "6. Music breaks (0.5s-2.0s silence) are RARE: only for sharp comedic punchlines "
            "or dramatic pauses.\n"
            "Allowed sfx_kind: comedy_horn, comedy_boing, comedy_fail, comedy_crash, "
            "comedy_whistle, comedy_bonk, record_scratch, cash_register, coins, bell_ding, "
            "celebration, cinematic_impact, riser, explosion, thunder, digital_glitch, "
            "suspense_drone.\n"
            "Allowed moods: ENERGETIC, HAPPY, EMOTIONAL, DARK, SUSPENSEFUL, MOTIVATIONAL, "
            "PLAYFUL, DRAMATIC, CALM, AGGRESSIVE.\n"
            "Allowed usages: INTRO, OUTRO, MAIN_CONTENT, PRODUCT_SHOWCASE, REVEAL, BUILD_UP, "
            "TRANSITION, COMEDY, EMOTIONAL_MOMENT, BACKGROUND.\n"
            'Return JSON only: {"music_direction": {"preferred_track_ids": [...], '
            '"preferred_moods": [...], "preferred_usages": [...], "reason": "...", '
            '"breaks": [{"start_seconds": 12.0, "end_seconds": 13.0, "reason": "..."}]}, '
            '"creative_sfx": [{"timestamp_seconds": 13.4, "sfx_kind": "cinematic_impact", '
            '"asset_id": "...", "mix_profile": "MAJOR_IMPACT", "confidence": 0.9, '
            '"start_offset_ms": 0, "reason": "..."}]}.'
        )
        payload = {
            "profile": request.profile_name,
            "story_format": request.story_format,
            "short_form": request.short_form,
            "duration_seconds": request.duration_seconds,
            "allow": {
                "comedy": request.allow_comedy,
                "cinematic": request.allow_cinematic,
                "risers": request.allow_risers,
                "music_breaks": request.allow_music_breaks,
            },
            "transcript": [
                {"start": p.start_seconds, "end": p.end_seconds, "text": p.text}
                for p in request.transcript
            ],
            "visual_moments": [
                {"at": v.at_seconds, "source": v.source, "kind": v.kind, "ctx": v.context_text}
                for v in request.visual_moments[:60]
            ],
            "yungbrooke_music": [
                {
                    "asset_id": m.asset_id,
                    "track_id": m.track_id,
                    "title": m.title,
                    "bpm": m.bpm,
                    "moods": list(m.moods),
                    "usages": list(m.usages),
                    "energy": m.energy_level,
                    "vocals": m.vocals_present,
                    "desc": m.description,
                }
                for m in request.music_catalog
            ],
            "sfx_catalog": [
                {
                    "asset_id": s.asset_id,
                    "title": s.title,
                    "cats": list(s.categories),
                    "dur": s.duration_seconds,
                    "profile": s.mix_profile,
                }
                for s in request.sfx_catalog
            ],
        }
        try:
            reply = gen.generate_for_task(
                TaskProfile.FAST_STRUCTURED,
                system,
                json.dumps(payload, ensure_ascii=False),
                cancellation,
                validator=json_object_validator(required_keys=("creative_sfx", "music_direction")),
                source_asset_id=request.source_asset_id,
                prompt_version="sound-director-v1",
                schema_version="1",
            )
        except MediaHouseError:
            return None
        try:
            data = json.loads(reply.text)
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None
        proposals: list[CreativeSfxProposal] = []
        raw_sfx = data.get("creative_sfx")
        if isinstance(raw_sfx, list):
            for row in raw_sfx:
                if not isinstance(row, dict):
                    continue
                ts = row.get("timestamp_seconds")
                kind = row.get("sfx_kind")
                if not isinstance(ts, int | float) or not isinstance(kind, str) or not kind:
                    continue
                conf = row.get("confidence", 0.75)
                off = row.get("start_offset_ms", 0)
                proposals.append(
                    CreativeSfxProposal(
                        timestamp_seconds=float(ts),
                        sfx_kind=kind.strip(),
                        asset_id=str(row.get("asset_id") or "").strip(),
                        mix_profile=str(row.get("mix_profile") or "").strip(),
                        confidence=float(conf) if isinstance(conf, int | float) else 0.75,
                        reason=str(row.get("reason") or "").strip(),
                        start_offset_ms=int(off) if isinstance(off, int | float) else 0,
                    )
                )
        music_dir: MusicDirectionProposal | None = None
        raw_md = data.get("music_direction")
        if isinstance(raw_md, dict):
            raw_breaks = raw_md.get("breaks") or []
            breaks: list[MusicBreakProposal] = []
            if isinstance(raw_breaks, list):
                for b in raw_breaks:
                    if (
                        isinstance(b, dict)
                        and isinstance(b.get("start_seconds"), int | float)
                        and isinstance(b.get("end_seconds"), int | float)
                    ):
                        breaks.append(
                            MusicBreakProposal(
                                start_seconds=float(b["start_seconds"]),
                                end_seconds=float(b["end_seconds"]),
                                reason=str(b.get("reason") or "").strip(),
                            )
                        )
            music_dir = MusicDirectionProposal(
                preferred_track_ids=tuple(
                    str(x) for x in (raw_md.get("preferred_track_ids") or []) if isinstance(x, str)
                ),
                preferred_moods=tuple(
                    str(x).upper()
                    for x in (raw_md.get("preferred_moods") or [])
                    if isinstance(x, str)
                ),
                preferred_usages=tuple(
                    str(x).upper()
                    for x in (raw_md.get("preferred_usages") or [])
                    if isinstance(x, str)
                ),
                breaks=tuple(breaks),
                reason=str(raw_md.get("reason") or "").strip(),
            )
        verified_sfx, verified_breaks = self._verify_with_jev(
            request,
            proposals,
            list(music_dir.breaks) if music_dir is not None else [],
            cancellation,
        )
        if music_dir is not None and len(verified_breaks) != len(music_dir.breaks):
            music_dir = MusicDirectionProposal(
                preferred_track_ids=music_dir.preferred_track_ids,
                preferred_moods=music_dir.preferred_moods,
                preferred_usages=music_dir.preferred_usages,
                breaks=tuple(verified_breaks),
                reason=music_dir.reason,
            )
        return SoundDirectionAdvice(
            creative_sfx=tuple(verified_sfx),
            music_direction=music_dir,
            provider_identity=self.identity(),
        )

    def _verify_with_jev(
        self,
        request: SoundDirectionRequest,
        proposals: list[CreativeSfxProposal],
        breaks: list[MusicBreakProposal],
        cancellation: CancellationToken,
    ) -> tuple[list[CreativeSfxProposal], list[MusicBreakProposal]]:
        """Cross-check proposed creative SFX & music breaks with Jev (``DecisionService``)."""
        dec = self._decision_service()
        if dec is None or (not proposals and not breaks):
            return proposals, breaks

        def _context_near(ts: float) -> str:
            near = [
                p.text
                for p in request.transcript
                if p.end_seconds >= ts - 3.0 and p.start_seconds <= ts + 3.0
            ]
            return " ".join(near).strip() or "(no nearby speech)"

        state: dict[str, dict[str, str]] = {}
        questions: dict[str, NoulQuestion] = {}
        for idx, prop in enumerate(proposals):
            key = f"sfx_{idx}"
            spoken = _context_near(prop.timestamp_seconds)
            state[key] = {
                "spoken_line": spoken,
                "proposed_audio_effect": prop.sfx_kind,
                "editor_reason": prop.reason,
            }
            questions[key] = NoulQuestion(
                instructions=(
                    f"For item '{key}': the speaker says {spoken!r} and an editor proposes "
                    f"placing the creative audio effect '{prop.sfx_kind}' here. Does this "
                    "effect genuinely fit the literal meaning, emotional tone, and "
                    "comedic/dramatic storytelling of this moment?"
                ),
                criteria={
                    "true": (
                        "The effect genuinely reinforces a real punchline, climax, literal "
                        "action, notable price/savings payoff, or dramatic pivot."
                    ),
                    "false": (
                        "The trigger word is merely figurative/idiomatic (e.g. 'Preise "
                        "explodiert', 'Knaller', 'Donnerwetter'), the sentence is serious/"
                        "safety/dry specs, or the effect would feel forced or off-tone."
                    ),
                },
            )
        for idx, brk in enumerate(breaks):
            key = f"brk_{idx}"
            mid = 0.5 * (brk.start_seconds + brk.end_seconds)
            spoken = _context_near(mid)
            state[key] = {
                "spoken_line": spoken,
                "proposed_audio_effect": "music_break",
                "editor_reason": brk.reason,
            }
            questions[key] = NoulQuestion(
                instructions=(
                    f"For item '{key}': around {spoken!r}, an editor proposes a brief "
                    "intentional music break (silence drop). Does this pause genuinely "
                    "elevate a punchline, reveal, or audience pivot?"
                ),
                criteria={
                    "true": "A clear punchline, hero reveal, or dramatic pivot benefits from it.",
                    "false": "Ordinary transitional speech where dropping music kills flow.",
                },
            )
        try:
            outcome = dec.decide(
                state,
                questions,
                cancellation,
                source_asset_id=request.source_asset_id,
                prompt_version="sound-director-jev-v1",
            )
        except (MediaHouseError, ValueError, TypeError) as exc:
            _log.warning("Jev sound verifier unavailable; keeping Stage-1 advice", error=str(exc))
            return proposals, breaks

        kept_sfx: list[CreativeSfxProposal] = []
        for idx, prop in enumerate(proposals):
            ans = outcome.answers.get(f"sfx_{idx}")
            prob = ans.probability if ans is not None else None
            if prob is None or prob >= _JEV_SOUND_VERIFY_THRESHOLD:
                kept_sfx.append(prop)
            else:
                _log.info(
                    "Jev vetoed creative SFX proposal",
                    kind=prop.sfx_kind,
                    at=prop.timestamp_seconds,
                    p=round(prob, 3),
                )
        kept_breaks: list[MusicBreakProposal] = []
        for idx, brk in enumerate(breaks):
            ans = outcome.answers.get(f"brk_{idx}")
            prob = ans.probability if ans is not None else None
            if prob is None or prob >= _JEV_SOUND_VERIFY_THRESHOLD:
                kept_breaks.append(brk)
            else:
                _log.info(
                    "Jev vetoed music break proposal",
                    start=brk.start_seconds,
                    p=round(prob, 3),
                )
        return kept_sfx, kept_breaks


class AiBridgeModule:
    """Composition-root module wiring cross-module AI bridges after all modules register."""

    name: str = "ai_bridges"

    def register(self, container: Container) -> None:
        pressure_bridge = _try_resolve(container, GpuPressureBridge)
        tracker = _try_resolve(container, GpuPressureTracker)
        if pressure_bridge is not None and tracker is not None:
            pressure_bridge.set_pressure_provider(tracker.snapshot)

        vision_registry = _try_resolve(container, RemoteVisionRegistry)
        if vision_registry is not None:
            vision_registry.attach(_RouterVisionBackend(container))

        if (opp := _try_resolve(container, OpportunityAdvisorSlot)) is not None:
            opp.advisor = _OpportunityAdvisorBridge(container)
        if (cap := _try_resolve(container, CaptionAdvisorSlot)) is not None:
            cap.advisor = _CaptionStylingBridge(container)
            cap.emoji_advisor = _EmojiIntelligenceBridge(container)
        spend = _try_resolve(container, PaidSpend)
        if spend is not None and (slot := _try_resolve(container, PaidSpendSlot)) is not None:
            # one AI budget: paid pictures are gated by and booked into the router's ledger
            slot.can_spend = spend.can_spend
            slot.record = lambda provider, model, usd: spend.record_spend(
                provider, model, "image_generation", usd
            )
        if (thumb := _try_resolve(container, ThumbnailAdvisorSlot)) is not None:
            thumb.advisor = _ThumbnailCopyBridge(container)
            thumb.creative = _ThumbnailCreativeBridge(container)
        if (rev := _try_resolve(container, RevisionAdvisorSlot)) is not None:
            rev.advisor = _RevisionAdviceBridge(container)
        if (scr := _try_resolve(container, ScreenSemanticSlot)) is not None:
            scr.advisor = _ScreenSemanticBridge(container)
        if (snd := _try_resolve(container, SoundDesignAdvisorSlot)) is not None:
            snd.advisor = _SoundDesignAdvisorBridge(container)

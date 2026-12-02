"""Explain each measured pause, including pauses deliberately left in the edit."""

from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from itertools import accumulate, pairwise

from media_house.modules.editing_intelligence.domain.facts import AudioFacts, SourceFacts
from media_house.modules.editing_intelligence.domain.model import PauseAssessment, Trim
from media_house.modules.editing_intelligence.domain.profile import EditingProfile
from media_house.modules.editing_intelligence.domain.ranges import make_range
from media_house.modules.editing_intelligence.domain.semantic import (
    KEEP_CLASSIFICATIONS,
    GapVerdict,
    SpeechClassification,
    SpeechEdit,
)
from media_house.modules.editing_intelligence.domain.timing import exact
from media_house.modules.editing_intelligence.domain.values import Action, Executability, Precision


def assess_pauses(
    audio: AudioFacts,
    source: SourceFacts,
    profile: EditingProfile,
    proposals: Sequence[SpeechEdit],
    trims: Sequence[Trim],
    gap_verdicts: Mapping[tuple[int, int], GapVerdict] | None = None,
) -> tuple[PauseAssessment, ...]:
    words = {str(w.index): w for w in audio.words}
    verdict_by_span: dict[tuple[int, int], GapVerdict] = {}
    if gap_verdicts:
        for left, right in pairwise(audio.words):
            verdict = gap_verdicts.get((left.index, right.index))
            if verdict is not None:
                verdict_by_span[(round(left.end * 1000), round(right.start * 1000))] = verdict
    applied = sorted(
        (t.range.start.value, t.range.end.value)
        for t in trims
        if t.executability is Executability.EXECUTABLE
    )
    trim_starts = [a for a, _ in applied]
    trim_ends = list(accumulate((b for _, b in applied), max))
    out: list[PauseAssessment] = []
    for pause in audio.pauses:
        if pause.start < 0 or pause.end <= pause.start:
            continue
        protection = next(
            (
                p
                for p in proposals
                if p.classification in KEEP_CLASSIFICATIONS
                and p.confidence >= profile.semantic_confidence
                and p.first_word_id in words
                and p.last_word_id in words
                and words[p.first_word_id].start <= pause.start
                and words[p.last_word_id].end >= pause.end
            ),
            None,
        )
        verdict = verdict_by_span.get((round(pause.start * 1000), round(pause.end * 1000)))
        removed = sum(
            max(0.0, min(b, pause.end) - max(a, pause.start))
            for a, b in applied[
                bisect_right(trim_ends, pause.start) : bisect_left(trim_starts, pause.end)
            ]
        )
        action = Action.SHORTEN if removed > 0 else Action.KEEP
        if protection is not None:
            category, confidence, reason = (
                protection.classification,
                protection.confidence,
                protection.reason,
            )
        elif pause.speech:
            category, confidence, reason = (
                SpeechClassification.VALID_SPEECH,
                0.9,
                "measured speech is absent from the transcript; preserve its acoustic runs",
            )
        elif verdict is not None and verdict.keep:
            category, confidence, reason = (
                verdict.classification,
                verdict.confidence,
                verdict.reason,
            )
        elif (pause.packaging or pause.handling) and profile.cut_handling_noise:
            if verdict is not None and not verdict.keep:
                category, confidence, reason = (
                    verdict.classification,
                    verdict.confidence,
                    verdict.reason,
                )
            elif pause.packaging and sum(b - a for a, b in pause.packaging) >= sum(
                b - a for a, b in pause.handling
            ):
                category, confidence, reason = (
                    SpeechClassification.PACKAGING_NOISE,
                    0.82,
                    "unvoiced packaging/crinkling noise without speech; cut like silence",
                )
            else:
                category, confidence, reason = (
                    SpeechClassification.OBJECT_HANDLING,
                    0.8,
                    "loud activity without voice (packaging, handling): cut like silence",
                )
        elif pause.handling or pause.packaging:
            category, confidence, reason = (
                SpeechClassification.VALID_SPEECH,
                0.9,
                "measured speech is absent from the transcript; preserve its acoustic runs",
            )
        elif verdict is not None and not verdict.keep:
            category, confidence, reason = (
                verdict.classification,
                verdict.confidence,
                verdict.reason,
            )
        elif pause.duration <= profile.pause_max and any(
            e.kind == "breath" and e.end > pause.start and e.start < pause.end for e in audio.events
        ):
            category, confidence, reason = (
                SpeechClassification.NATURAL_PAUSE,
                0.8,
                "breathing room between spoken words",
            )
        elif pause.silence_ratio is None or pause.silence_ratio < profile.pause_confirm:
            category, confidence, reason = (
                SpeechClassification.BACKGROUND_NOISE,
                0.3,
                "acoustic silence is unconfirmed; keep original footage",
            )
        elif pause.duration <= profile.pause_max:
            category, confidence, reason = (
                SpeechClassification.NATURAL_PAUSE,
                pause.silence_ratio,
                "short pause within the selected pacing profile",
            )
        else:
            category, confidence, reason = (
                SpeechClassification.UNNECESSARY_SILENCE,
                pause.silence_ratio,
                "long measured pause; shortening still requires safe word boundaries",
            )
        out.append(
            PauseAssessment(
                range=make_range(
                    source,
                    exact(pause.start),
                    exact(pause.end),
                    Precision.SEGMENT_ALIGNED,
                    Precision.SEGMENT_ALIGNED,
                ),
                classification=category.value,
                confidence=confidence,
                action=action,
                reason=reason,
            )
        )
    return tuple(out)

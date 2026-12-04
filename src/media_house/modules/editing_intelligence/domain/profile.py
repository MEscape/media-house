"""Editing profiles and the run configuration.

A profile is DATA: it changes preferences and constraints (how long a pause may be, whether
fillers go, how much cover footage the style wants, which story functions are never cut), never
the algorithms. A style is a table entry; ``EditConfig`` picks one, optionally sets a target
duration and says whether structural alternatives may be applied.

Hard constraints (never a preference): a story's ordering constraints, key information and its
qualifications, context a kept passage needs, source ranges inside the recording. Soft
preferences: pause length, filler removal, cover appetite, effects density, a soft target
duration. A profile can lower or raise a soft preference; it can never switch a hard constraint
off (only a person's explicit override can, and the plan then says so).
"""

from dataclasses import dataclass, replace
from types import MappingProxyType

from media_house.core.domain import Rational
from media_house.modules.editing_intelligence.domain.errors import InvalidEditConfig
from media_house.modules.editing_intelligence.domain.values import DurationMode, ExcerptMode

DEFAULT_PROFILE = "generic"


@dataclass(frozen=True, slots=True, kw_only=True)
class EditingProfile:
    name: str
    version: int = 1
    description: str = ""
    # --- pauses (seconds) ---
    #: A silent gap inside kept speech longer than this is shortened.
    pause_max: float = 0.9
    #: What remains of a shortened gap (inside a sentence, and every class left unset below).
    pause_keep: float = 0.4
    #: What remains of a shortened pause between two sentences, after a question, and before a
    #: reveal (a rank, price, figure, payoff or turning point). ``None``: ``pause_keep`` (a
    #: reveal's ``None`` keeps the dramatic beat), and no figure or breath rule applies.
    sentence_keep: float | None = None
    question_keep: float | None = None
    reveal_keep: float | None = None
    #: Least silence a shortened pause keeps after a word ends / before a word begins; the timing
    #: guard of the edge word is the floor. 0 and 0: the kept silence is split evenly.
    min_tail: float = 0.0
    min_lead: float = 0.0
    #: Silence ratio from which a gap counts as confirmed silence.
    pause_confirm: float = 0.8
    #: Emphasis score of the next word from which a pause is treated as deliberate.
    hold_before_emphasis: float = 0.7
    #: Keep a long gap that is not confirmed silence (a loud gap is footage: a firework test
    #: between two comments). Truly silent gaps are still shortened.
    keep_unconfirmed_gaps: bool = False
    #: Cut loud unvoiced packaging/object-handling noise between sentences like silence when no
    #: voice is present. Off: conservative reading treats loud activity as missed speech.
    cut_handling_noise: bool = False
    #: Target duration (s) kept when trimming a long (>= 1.0 s) packaging/handling noise gap.
    action_keep: float = 0.25
    #: Recognition confidence required on edge words around a pause cut (forced alignment and
    #: acoustic measurement still verify the boundary; speech cuts keep ``semantic_confidence``).
    pause_edge_confidence: float = 0.7
    #: When True, ``cut_in`` does not pull the start back over a standalone pre-sentence breath.
    trim_pre_sentence_breath: bool = False
    #: Use the contextual gap advisor (e.g. Jev) when available to judge ambiguous pauses and
    #: unboxing non-speech activity before trimming.
    gap_ai_analysis: bool = True
    # --- content ---
    cut_fillers: bool = True
    cut_redundant: bool = True
    trim_greeting: bool = False
    #: Cut score from which an unprotected passage is proposed for removal, and the margin by which
    #: it must beat the keep score.
    cut_threshold: float = 0.65
    cut_margin: float = 0.25
    #: Story beat functions whose passages are never proposed for removal.
    protected_functions: frozenset[str] = frozenset({"hook", "payoff", "caveat"})
    # --- boundaries (seconds) ---
    lead_in: float = 0.12
    tail_out: float = 0.2
    #: Boundary confidence below which a cut is only a suggestion.
    min_auto_confidence: float = 0.6
    #: Semantic repair proposals use the existing routed AI service when it is available.
    #: Calibrated against Claude Haiku 5.5 on the speech-edit benchmark (0.80-0.98 for real
    #: repairs, 0 false positives on guards; 0.92 previously demoted 94% of valid repairs).
    semantic_analysis: bool = True
    semantic_confidence: float = 0.80
    #: A spoken word removed between two others with no frame-wide gap ("werden" in "verkauft
    #: werden und gezündet werden"): the cut may take this much (s) of a neighbour's edge.
    frame_slop: float = 0.0
    detect_self_corrections: bool = True
    detect_failed_takes: bool = True
    remove_repetitions: bool = True
    #: Hold past the last word of a payoff / turning point, when the recording has the room.
    payoff_hold: float = 0.0
    #: The very last cut of an edit ends this long after the last word (the recording's own room
    #: tone, when it has the room): a video never stops on the word itself.
    closing_hold: float = 0.6
    # --- visual coverage ---
    cover_appetite: float = 0.5
    cover_threshold: float = 0.45
    #: The same for a graphic the story names (a figure, a date, a definition): it covers no
    #: picture, so a short passage with a strong figure is worth it where B-roll would not be.
    graphic_threshold: float = 0.3
    #: Seconds of unchanged picture before repetition starts to count (scaled by importance).
    static_seconds: float = 8.0
    min_cover_seconds: float = 1.0
    max_cover_seconds: float = 6.0
    #: A cut inside one continuous shot is part of the style (talking head, short form).
    jump_cuts_ok: bool = True
    # --- audio and effects ---
    bridge_audio: bool = True
    audio_fade: float = 0.012
    #: Most requests for later stages (transitions, cues, reframes) per minute of edit.
    effects_per_minute: float = 4.0
    section_transitions: bool = False
    reveal_cue: bool = False
    emphasis_reframe: bool = False
    continuity_review: float = 0.7
    #: Duration mode when the caller sets none and the story names a target length.
    story_target_mode: DurationMode = DurationMode.SOFT

    def problems(self) -> list[str]:
        out: list[str] = []
        for label, value in (
            ("pause_confirm", self.pause_confirm),
            ("hold_before_emphasis", self.hold_before_emphasis),
            ("cut_threshold", self.cut_threshold),
            ("cut_margin", self.cut_margin),
            ("min_auto_confidence", self.min_auto_confidence),
            ("pause_edge_confidence", self.pause_edge_confidence),
            ("semantic_confidence", self.semantic_confidence),
            ("frame_slop", self.frame_slop),
            ("cover_appetite", self.cover_appetite),
            ("cover_threshold", self.cover_threshold),
            ("graphic_threshold", self.graphic_threshold),
            ("continuity_review", self.continuity_review),
        ):
            if not 0.0 <= value <= 1.0:
                out.append(f"{label} must be within [0, 1]")
        for label, value in (
            ("pause_max", self.pause_max),
            ("pause_keep", self.pause_keep),
            ("action_keep", self.action_keep),
            ("sentence_keep", self.sentence_keep or 0.0),
            ("question_keep", self.question_keep or 0.0),
            ("reveal_keep", self.reveal_keep or 0.0),
            ("min_tail", self.min_tail),
            ("min_lead", self.min_lead),
            ("lead_in", self.lead_in),
            ("tail_out", self.tail_out),
            ("payoff_hold", self.payoff_hold),
            ("closing_hold", self.closing_hold),
            ("audio_fade", self.audio_fade),
            ("static_seconds", self.static_seconds),
            ("min_cover_seconds", self.min_cover_seconds),
            ("max_cover_seconds", self.max_cover_seconds),
            ("effects_per_minute", self.effects_per_minute),
        ):
            if value < 0:
                out.append(f"{label} must not be negative")
        if self.pause_keep > self.pause_max:
            out.append("pause_keep must not exceed pause_max")
        if self.min_cover_seconds > self.max_cover_seconds:
            out.append("min_cover_seconds must not exceed max_cover_seconds")
        return out

    def fingerprint(self) -> dict[str, object]:
        return {
            name: sorted(value) if isinstance(value, frozenset) else getattr(value, "value", value)
            for name in self.__dataclass_fields__
            for value in [getattr(self, name)]
        }


_BASE = EditingProfile(name=DEFAULT_PROFILE, description="Neutral defaults for any recording.")


def _profile(name: str, description: str, **changes: object) -> EditingProfile:
    return replace(_BASE, name=name, description=description, **changes)  # type: ignore[arg-type]


_PROFILES: tuple[EditingProfile, ...] = (
    _BASE,
    _profile(
        "top_n",
        "Ranking: entries stay in order, each reveal gets room, the last one is protected.",
        protected_functions=frozenset({"hook", "payoff", "caveat", "turning_point", "claim"}),
        pause_max=1.2,
        pause_keep=0.5,
        keep_unconfirmed_gaps=True,
        cover_appetite=0.7,
        reveal_cue=True,
        section_transitions=True,
        payoff_hold=0.4,
    ),
    _profile(
        "product_introduction",
        "A product shown and explained: claims need their demonstration.",
        protected_functions=frozenset({"hook", "payoff", "caveat", "demonstration", "claim"}),
        keep_unconfirmed_gaps=True,
        cover_appetite=0.6,
    ),
    _profile(
        "review",
        "Claims, evidence, pros, cons and a verdict stay balanced and in context.",
        protected_functions=frozenset(
            {"hook", "payoff", "caveat", "demonstration", "claim", "evidence", "counterpoint"}
        ),
        keep_unconfirmed_gaps=True,
        cover_appetite=0.6,
        trim_greeting=True,
    ),
    _profile(
        "unboxing",
        "Fast-paced creator unboxing: dead air, micro-pauses, packaging crinkle and incidental "
        "handling go; reveals, reactions, demonstrations and product sounds stay.",
        protected_functions=frozenset({"hook", "payoff", "caveat", "demonstration", "example"}),
        pause_max=0.25,
        pause_keep=0.10,
        sentence_keep=0.14,
        question_keep=0.22,
        reveal_keep=0.45,
        min_tail=0.05,
        min_lead=0.04,
        lead_in=0.07,
        tail_out=0.10,
        action_keep=0.18,
        keep_unconfirmed_gaps=False,
        cut_handling_noise=True,
        pause_edge_confidence=0.40,
        min_auto_confidence=0.55,
        trim_pre_sentence_breath=True,
        cut_fillers=True,
        cover_appetite=0.5,
        reveal_cue=True,
        payoff_hold=0.35,
    ),
    _profile(
        "fast_paced",
        "Very fast-paced YouTube style: aggressive micro-pause and dead-air removal, tight "
        "sentence transitions, incidental packaging/handling removed while protecting speech "
        "boundaries, intentional beats and meaningful demonstrations.",
        protected_functions=frozenset(
            {"hook", "payoff", "caveat", "demonstration", "turning_point"}
        ),
        pause_max=0.22,
        pause_keep=0.08,
        sentence_keep=0.12,
        question_keep=0.20,
        reveal_keep=0.35,
        min_tail=0.05,
        min_lead=0.04,
        lead_in=0.06,
        tail_out=0.09,
        action_keep=0.15,
        keep_unconfirmed_gaps=False,
        cut_handling_noise=True,
        pause_edge_confidence=0.40,
        min_auto_confidence=0.55,
        trim_pre_sentence_breath=True,
        cut_fillers=True,
        trim_greeting=True,
        cover_appetite=0.6,
        static_seconds=3.0,
        max_cover_seconds=3.0,
        emphasis_reframe=True,
        effects_per_minute=10.0,
        reveal_cue=True,
        payoff_hold=0.25,
        closing_hold=0.35,
    ),
    _profile(
        "talking_head",
        "One person to camera: dead air and fillers go, natural delivery stays.",
        pause_max=0.7,
        pause_keep=0.3,
        trim_greeting=True,
        cover_appetite=0.5,
        jump_cuts_ok=True,
    ),
    _profile(
        "tutorial",
        "Prerequisites, steps in order, demonstrations and the check that it worked.",
        protected_functions=frozenset(
            {
                "hook",
                "payoff",
                "caveat",
                "setup",
                "context",
                "demonstration",
                "explanation",
                "evidence",
            }
        ),
        pause_max=1.2,
        pause_keep=0.5,
        cut_redundant=False,
        cover_appetite=0.7,
        static_seconds=12.0,
    ),
    _profile(
        "interview",
        "A conversation: context, intent and reactions are kept; speech is rarely trimmed.",
        protected_functions=frozenset({"hook", "payoff", "caveat", "question", "answer"}),
        pause_max=1.6,
        pause_keep=0.8,
        semantic_confidence=0.88,
        cut_fillers=False,
        cut_redundant=False,
        cover_appetite=0.3,
        jump_cuts_ok=False,
    ),
    _profile(
        "podcast",
        "Long form conversation: like an interview, with the same restraint.",
        protected_functions=frozenset({"hook", "payoff", "caveat", "question", "answer"}),
        pause_max=1.8,
        pause_keep=0.9,
        semantic_confidence=0.88,
        cut_fillers=False,
        cut_redundant=False,
        cover_appetite=0.2,
        jump_cuts_ok=False,
    ),
    _profile(
        "documentary",
        "Evidence, coherence and atmosphere: deliberate pace, plenty of cover.",
        protected_functions=frozenset(
            {"hook", "payoff", "caveat", "evidence", "context", "turning_point"}
        ),
        pause_max=2.0,
        pause_keep=1.0,
        semantic_confidence=0.88,
        cut_fillers=False,
        cover_appetite=0.8,
        jump_cuts_ok=False,
        static_seconds=10.0,
        section_transitions=True,
    ),
    _profile(
        "short",
        "Vertical short form: the premise lands fast, the payoff is delivered, nothing idles.",
        pause_max=0.30,
        pause_keep=0.12,
        sentence_keep=0.15,
        question_keep=0.22,
        reveal_keep=0.35,
        min_tail=0.05,
        min_lead=0.04,
        lead_in=0.07,
        tail_out=0.10,
        action_keep=0.16,
        cut_handling_noise=True,
        pause_edge_confidence=0.45,
        trim_pre_sentence_breath=True,
        cut_threshold=0.55,
        cut_margin=0.2,
        trim_greeting=True,
        cover_appetite=0.85,
        static_seconds=2.5,
        max_cover_seconds=3.0,
        emphasis_reframe=True,
        effects_per_minute=14.0,
    ),
    _profile(
        "creator_ranking",
        "Fast creator ranking to camera (16:9): a cut or punch-in every 1.5-3 s, dead air gone, "
        "entries in order, each reveal and the payoff kept.",
        protected_functions=frozenset({"hook", "payoff", "caveat", "turning_point", "claim"}),
        pause_max=0.3,
        # "tight + protected": per pause class, with a short beat before a reveal
        pause_keep=0.10,
        sentence_keep=0.15,
        question_keep=0.25,
        reveal_keep=0.35,
        min_tail=0.06,
        min_lead=0.04,
        lead_in=0.08,
        tail_out=0.15,
        cut_threshold=0.6,
        cover_appetite=0.8,
        static_seconds=2.5,
        max_cover_seconds=3.0,
        emphasis_reframe=True,
        effects_per_minute=12.0,
        reveal_cue=True,
        section_transitions=True,
        payoff_hold=0.3,
    ),
    _profile(
        "montage",
        "Cinematic montage: rhythm, movement and atmosphere; speech is not the spine.",
        protected_functions=frozenset({"hook", "payoff", "turning_point"}),
        pause_max=3.0,
        pause_keep=1.5,
        cut_fillers=False,
        cut_redundant=False,
        cover_appetite=1.0,
        jump_cuts_ok=False,
        reveal_cue=True,
        section_transitions=True,
        static_seconds=3.0,
    ),
)

PROFILES = MappingProxyType({p.name: p for p in _PROFILES})


@dataclass(frozen=True, slots=True, kw_only=True)
class TargetDuration:
    """A wanted length in seconds (either end may be open)."""

    low: float | None = None
    high: float | None = None
    mode: DurationMode = DurationMode.SOFT

    def problems(self) -> list[str]:
        out: list[str] = []
        for label, value in (("low", self.low), ("high", self.high)):
            if value is not None and value <= 0:
                out.append(f"target {label} must be positive")
        if self.low is not None and self.high is not None and self.low > self.high:
            out.append("target low must not exceed high")
        if self.mode is not DurationMode.NONE and self.low is None and self.high is None:
            out.append("a target duration needs a low or a high end")
        return out


@dataclass(frozen=True, slots=True, kw_only=True)
class CoverWish:
    """Footage someone asked for over a spoken range ("over 'in die Schlange vor Lidl' show the
    rush archive"): ``footage_asset_id`` from ``footage_start`` plays muted over the edit wherever
    ``over_asset_id`` ``[over_start, over_end)`` is heard, for at most ``max_seconds``."""

    footage_asset_id: str
    over_asset_id: str
    over_start: float
    over_end: float
    footage_start: float = 0.0
    max_seconds: float = 8.0
    note: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class ConformCut:
    """Speech of ``asset_id`` ``[start, end)`` the script conform found abandoned. ``exact``: the
    kept take says the same (high word overlap) and is complete, so the cut runs unreviewed."""

    asset_id: str
    start: float
    end: float
    reason: str
    exact: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class EditConfig:
    #: A profile name, a profile built for this run, or ``None`` = the one named like the story's
    #: format (else ``generic``).
    profile: str | EditingProfile | None = None
    #: ``None`` = the story's own target length as a soft preference (none if the story has none).
    target: TargetDuration | None = None
    #: Apply structural alternatives (dropping a supporting section to meet a target). Off: they
    #: are only proposed.
    allow_structural: bool = False
    #: Play the story's recommended opening first when it is not the natural start.
    use_recommended_opening: bool = True
    #: The timeline's frame rate; ``None`` = the most common constant rate of the recordings.
    timeline_frame_rate: Rational | None = None
    #: Footage a person or the script asked for: placed as asked, never judged or replaced.
    cover_wishes: tuple[CoverWish, ...] = ()
    #: A short cut from the long edit: only the best self-contained stretch of ``(low, high)``
    #: spoken seconds is kept (no cold open; the long video carries the story's essentials).
    excerpt: tuple[float, float] | None = None
    #: How the short is cut: ``condensed`` (the hook, every item's strongest phrases and the
    #: verdict, from the whole story) or ``contiguous`` (the best single stretch). A story without
    #: items gets the contiguous stretch either way.
    excerpt_mode: ExcerptMode = ExcerptMode.CONDENSED
    #: The channel's own intro and outro clips (played whole, with their sound): the intro
    #: right before the greeting (else after the hook), the outro as the last clip.
    intro_asset_id: str | None = None
    outro_asset_id: str | None = None
    #: Names the video is about (products of the brief): a short keeps each figure with the
    #: sentence that names its product ("Die kosten 2,95" never without "Tweet Tweet Boom").
    entities: tuple[str, ...] = ()
    #: The codes the brief names (a discount code): a Short never plays a sentence that says
    #: another one (a slip of the tongue stays out of a sponsored video).
    codes: tuple[str, ...] = ()
    #: The shop or channel the video is about ("Pyroteam Store"): a Short must say its name.
    brand: str = ""
    #: The pages of a shop recording: (recording asset id, article name, first, last second the
    #: page is on screen). A passage naming an article is covered by that article's page.
    product_pages: tuple[tuple[str, str, float, float], ...] = ()
    #: Recordings made later for one spot: (recording asset id, anchor phrase). The whole
    #: recording plays right after the last sentence that says the phrase.
    inserts: tuple[tuple[str, str], ...] = ()
    #: Overlapping voices (a fast creator style): the next sentence starts up to this many
    #: seconds before the last word of the one before has died away (never over a word's body:
    #: see ``assemble.voice_overlaps``). 0 = off.
    voice_overlap: float = 0.0
    #: The channel intro opens the video (a Short) instead of coming before the greeting.
    intro_first: bool = False
    #: Words the owner wants out of kept sentences: (asset id, start, end, reason), seconds.
    speech_cuts: tuple[tuple[str, float, float, str], ...] = ()
    #: Whole clips that play right after the sentence saying their phrase, untouched: (clip asset
    #: id, anchor phrase).
    interludes: tuple[tuple[str, str], ...] = ()
    #: Passages that are re-recorded or dropped: (replacement recording asset id or "" for a plain
    #: cut, first phrase, last phrase). The sentences from the first one that says the first
    #: phrase to the first one after it that says the last phrase leave; the replacement plays in
    #: their place.
    replaces: tuple[tuple[str, str, str], ...] = ()
    #: Run policy: apply every removal that needs review (trims and whole-sentence cuts) without a
    #: person's verdict, recorded as accepted by run policy. Off: proposals until approved.
    accept_review_trims: bool = False
    #: Speech the script conform found abandoned (a retake, a false start): an exact retake is
    #: cut automatically, a possible one is a proposal for review.
    conform_cuts: tuple[ConformCut, ...] = ()

    def resolve(self, story_format: str) -> EditingProfile:
        if isinstance(self.profile, EditingProfile):
            profile = self.profile
        else:
            name = self.profile or (story_format if story_format in PROFILES else DEFAULT_PROFILE)
            found = PROFILES.get(name)
            if found is None:
                raise InvalidEditConfig(
                    f"Unknown profile {name!r}; known: {', '.join(sorted(PROFILES))}"
                )
            profile = found
        problems = [*profile.problems(), *(self.target.problems() if self.target else [])]
        if problems:
            raise InvalidEditConfig("; ".join(problems))
        return profile

    def fingerprint(self, profile: EditingProfile) -> dict[str, object]:
        """Everything of the configuration that can change a plan, as JSON-safe data."""
        rate = self.timeline_frame_rate
        return {
            "profile": profile.fingerprint(),
            "target": None
            if self.target is None
            else [self.target.low, self.target.high, self.target.mode.value],
            "allow_structural": self.allow_structural,
            "recommended_opening": self.use_recommended_opening,
            "timeline_rate": None if rate is None else str(rate),
            "cover_wishes": [
                [
                    w.footage_asset_id,
                    w.over_asset_id,
                    w.over_start,
                    w.over_end,
                    w.footage_start,
                    w.max_seconds,
                    w.note,  # the placement's rationale quotes it
                ]
                for w in self.cover_wishes
            ],
            "excerpt": None if self.excerpt is None else list(self.excerpt),
            "excerpt_mode": self.excerpt_mode.value,
            "bookends": [self.intro_asset_id, self.outro_asset_id],
            "entities": sorted(self.entities),
            "codes": sorted(self.codes),
            "brand": self.brand,
            "product_pages": [list(p) for p in self.product_pages],
            "inserts": [list(i) for i in self.inserts],
            "interludes": [list(i) for i in self.interludes],
            "voice_overlap": self.voice_overlap,
            "intro_first": self.intro_first,
            "speech_cuts": [list(c) for c in self.speech_cuts],
            "replaces": [list(r) for r in self.replaces],
            "accept_review_trims": self.accept_review_trims,
            "conform_cuts": [
                [c.asset_id, c.start, c.end, c.reason, c.exact] for c in self.conform_cuts
            ],
        }

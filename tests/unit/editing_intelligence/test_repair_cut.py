"""A spoken correction is cut out of the real timing of a recording, tight gaps and all."""

from media_house.modules.editing_intelligence.domain.assemble import _repair_cut
from media_house.modules.editing_intelligence.domain.cutpoints import CutContext
from media_house.modules.editing_intelligence.domain.facts import AudioFacts, VideoFacts, WordFact
from media_house.modules.editing_intelligence.domain.profile import PROFILES
from media_house.modules.editing_intelligence.domain.speech import AudioIndex
from tests.support.edit_fakes import S, talk

# "... eins davon ist für 375 Märkte falsch 378 Märkte": the gaps between the words are 20-40 ms
REAL = [
    ("eins", 77.86, 78.06),
    ("davon", 78.08, 78.36),
    ("ist", 78.40, 78.58),
    ("für", 78.62, 78.94),
    ("375", 78.98, 79.12),
    ("märkte", 79.14, 79.74),
    ("falsch", 79.803, 80.123),
    ("378", 80.14, 80.30),
    ("märkte", 80.32, 80.58),
    ("und", 82.50, 82.70),
]


def test_the_slip_before_falsch_is_cut_even_when_the_words_touch() -> None:
    words = [WordFact(index=i, start=a, end=b, text=t) for i, (t, a, b) in enumerate(REAL)]
    audio = AudioFacts(
        asset_id="a",
        duration=400.0,
        alignment_method="forced_alignment",
        words=tuple(words),
        pauses=(),
        events=(),
        identity="t",
    )
    source = talk([S("x")]).evidence.source
    ctx = CutContext(
        source,
        AudioIndex(audio),
        VideoFacts(asset_id="a", shots=(), identity="v"),
        PROFILES["generic"],
    )
    owner = talk([S("x")]).units[0] if hasattr(talk([S("x")]), "units") else None
    spoken = [(w.text, w.start, w.end) for w in words]
    cut = _repair_cut(words, spoken, 6, {w.index: owner for w in words}, ctx)  # type: ignore[arg-type]
    assert cut is not None
    # "375 märkte falsch" goes: the cut starts after "für" and ends before "378"
    assert 78.94 <= float(cut.out) <= 78.98
    assert 80.123 <= float(cut.in_) <= 80.14


# "... eins für Sachsen-Anhalt. [3.8 s] Falsch, nicht Sachsen, Sachsen.": the punctuation of the
# transcript's own words tells where the denied wording ends (the bare words carry none)
SACHSEN = [
    ("eins", "eins", 99.98, 100.16),
    ("für", "für", 100.18, 100.36),
    ("sachsenanhalt", "Sachsen-Anhalt.", 100.38, 101.1),
    ("falsch", "Falsch,", 104.885, 105.465),
    ("nicht", "nicht", 105.505, 105.706),
    ("sachsen", "Sachsen,", 105.72, 106.24),
    ("sachsen", "Sachsen.", 107.02, 107.627),
    ("und", "Und", 129.09, 129.27),
]


def test_a_correction_after_a_long_pause_is_cut_with_the_punctuated_words() -> None:
    words = [
        WordFact(index=i, start=a, end=b, text=t, raw=r) for i, (t, r, a, b) in enumerate(SACHSEN)
    ]
    audio = AudioFacts(
        asset_id="a",
        duration=400.0,
        alignment_method="forced_alignment",
        words=tuple(words),
        pauses=(),
        events=(),
        identity="t",
    )
    source = talk([S("x")]).evidence.source
    ctx = CutContext(
        source,
        AudioIndex(audio),
        VideoFacts(asset_id="a", shots=(), identity="v"),
        PROFILES["generic"],
    )
    owner = talk([S("x")]).units[0] if hasattr(talk([S("x")]), "units") else None
    spoken = [(w.raw or w.text, w.start, w.end) for w in words]
    cut = _repair_cut(words, spoken, 3, {w.index: owner for w in words}, ctx)  # type: ignore[arg-type]
    assert cut is not None
    # "Sachsen-Anhalt. Falsch, nicht Sachsen," goes, the last "Sachsen." stays
    assert 100.36 <= float(cut.out) <= 100.4
    assert 106.24 <= float(cut.in_) <= 107.02

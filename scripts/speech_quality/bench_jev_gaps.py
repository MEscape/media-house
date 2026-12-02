"""Live benchmark of ``JevGapAdvisor`` (``typesafe/jev-1.14``) on unboxing & fast-paced gaps.

Tests 16 realistic German/English scenarios covering:
- Micro-pauses & dead air between sentences (should CUT/SHORTEN)
- Plastic packaging crinkling & box opening between thoughts (Example B -> CUT)
- Putting products away / table handling between sentences (Examples A & C -> CUT)
- Intentional dramatic / reveal / visual inspection pauses in unboxings (MUST KEEP)
- Intentional product sound demonstrations (clicks, bangs, buttons, ASMR -> MUST KEEP)
- Meaningful visual unboxing demonstrations (MUST KEEP)

Usage:
    python -m scripts.speech_quality.bench_jev_gaps
"""

import os
import sys
import time
from dataclasses import dataclass

from scripts.speech_quality.bench_jev import _post
from scripts.speech_quality.bench_speech_edits import _load_dotenv

from media_house.modules.content_intelligence.domain.decisions import (
    DEFAULT_DECISION_MODEL,
    build_decision_payload,
    parse_decision_response,
)
from media_house.modules.editing_intelligence.domain.profile import PROFILES
from media_house.modules.editing_intelligence.domain.semantic import GapContext
from media_house.modules.editing_intelligence.infrastructure.gap_advisor import JevGapAdvisor
from media_house.shared.concurrency import CancellationToken


@dataclass(frozen=True)
class GapCase:
    id: str
    expected_keep: bool
    gap: GapContext


class _LiveDecisionAdapter:
    def __init__(self, key: str, model: str = DEFAULT_DECISION_MODEL) -> None:
        self._key = key
        self._model = model
        self.total_cost = 0.0
        self.calls = 0

    def is_enabled(self) -> bool:
        return True

    def unavailable(self) -> str | None:
        return None

    def identity(self) -> str:
        return f"openrouter/{self._model}"

    def decide(
        self,
        state: object,
        questions: dict[str, object],
        cancellation: CancellationToken,
        *,
        source_asset_id: str | None = None,
        prompt_version: str = "1",
    ) -> object:
        _ = (source_asset_id, prompt_version)
        cancellation.raise_if_cancelled()
        payload = build_decision_payload(self._model, state, questions)  # type: ignore[arg-type]
        raw = _post(self._key, payload)
        outcome = parse_decision_response(raw, questions, requested_model=self._model)  # type: ignore[arg-type]
        self.total_cost += outcome.cost_usd
        self.calls += 1
        return outcome


def _case(
    cid: str,
    *,
    expected_keep: bool,
    before: str,
    after: str,
    duration: float,
    packaging: float = 0.0,
    handling: float = 0.0,
    impulse: bool = False,
    silence_ratio: float = 0.95,
    voiced_share: float = 0.0,
) -> GapCase:
    prof = PROFILES["unboxing"]
    return GapCase(
        id=cid,
        expected_keep=expected_keep,
        gap=GapContext(
            asset_id="bench",
            gap_id=cid,
            left_word_index=10,
            right_word_index=11,
            start=10.0,
            end=10.0 + duration,
            duration=duration,
            silence_ratio=silence_ratio,
            voiced_share=voiced_share,
            handling_seconds=handling,
            packaging_seconds=packaging,
            peak_relative_db=-4.0 if (packaging or handling or impulse) else -38.0,
            has_impulse=impulse,
            has_breath=False,
            looking_away=0.0,
            before_text=before,
            after_text=after,
            profile_name=prof.name,
            profile_description=prof.description,
        ),
    )


def corpus() -> tuple[GapCase, ...]:
    return (
        # --- SHOULD CUT / SHORTEN (8 cases) ---
        _case(
            "cut_micro_pause_between_sentences",
            expected_keep=False,
            before="Die Verarbeitung wirkt auf den ersten Blick echt hochwertig und stabil.",
            after="Als nächstes schauen wir uns direkt das Zubehör an.",
            duration=0.65,
        ),
        _case(
            "cut_dead_air_waiting",
            expected_keep=False,
            before="Okay, das war das erste Produkt aus der Bestellung.",
            after="Machen wir weiter mit Nummer zwei, das habe ich mir extra gewünscht.",
            duration=3.2,
        ),
        _case(
            "cut_example_a_putting_product_away",
            expected_keep=False,
            before="Also für 12 Euro kann man da wirklich nichts falsch machen, klare Empfehlung.",
            after="So, kommen wir jetzt zum nächsten Artikel aus dem Paket.",
            duration=4.1,
            handling=3.0,
            silence_ratio=0.22,
        ),
        _case(
            "cut_example_b_opening_plastic_bag",
            expected_keep=False,
            before="Hier haben wir noch eine kleine Tüte mit Kleinteilen drin.",
            after="Drin sind zwei Adapter, ein USB-C Kabel und die Anleitung.",
            duration=3.4,
            packaging=2.6,
            silence_ratio=0.18,
        ),
        _case(
            "cut_example_c_moving_box_on_table",
            expected_keep=False,
            before="Der Karton ist übrigens komplett aus recycelter Pappe gemacht.",
            after="Die technischen Daten stehen hier hinten auf der Rückseite.",
            duration=1.8,
            handling=1.2,
            silence_ratio=0.30,
        ),
        _case(
            "cut_foil_rustle_between_topics",
            expected_keep=False,
            before="Das Design gefällt mir in Schwarz deutlich besser als in Weiß.",
            after="Übrigens habe ich euch alle Links unten in die Beschreibung gepackt.",
            duration=2.5,
            packaging=1.8,
            silence_ratio=0.25,
        ),
        _case(
            "cut_en_putting_away_packaging",
            expected_keep=False,
            before="So that wraps up the battery charger, really solid build quality overall.",
            after="Next up in the box is the wireless microphone kit.",
            duration=3.8,
            handling=2.9,
            silence_ratio=0.20,
        ),
        _case(
            "cut_short_hesitation_gap",
            expected_keep=False,
            before="Wir testen heute insgesamt fünf verschiedene Batterien im Vergleich.",
            after="Angefangen mit der günstigsten aus dem Discounter.",
            duration=0.85,
        ),
        # --- MUST KEEP / PROTECT (8 cases) ---
        _case(
            "keep_intentional_unboxing_reveal_pause",
            expected_keep=True,
            before="Und jetzt schaut mal genau hin, was ganz unten in dieser Box versteckt war...",
            after="Jawohl! Die streng limitierte Sammler-Edition!",
            duration=2.0,
        ),
        _case(
            "keep_dramatic_price_suspense_pause",
            expected_keep=True,
            before="Und jetzt ratet mal, was dieses komplette Paket am Ende gekostet hat...",
            after="Gerade mal 19 Euro 99! Unfassbar!",
            duration=1.6,
        ),
        _case(
            "keep_intentional_button_click_demo",
            expected_keep=True,
            before="Hört euch mal kurz diesen mechanischen Klick an, wenn ich den Schalter drücke.",
            after="Boah, das klingt richtig satt und wertig, oder?",
            duration=1.9,
            handling=0.8,
            impulse=True,
            silence_ratio=0.40,
        ),
        _case(
            "keep_intentional_firework_bang_demo",
            expected_keep=True,
            before="Jetzt zünden wir den ersten Böller, passt auf wie laut der knallt!",
            after="Alter Schwede, der hat richtig gedrückt!",
            duration=2.8,
            handling=0.6,
            impulse=True,
            silence_ratio=0.35,
        ),
        _case(
            "keep_intentional_asmr_peel_demo",
            expected_keep=True,
            before="Für alle ASMR Fans kommt jetzt das Abziehen der Schutzfolie, hört mal hin.",
            after="Oh, das war so befriedigend.",
            duration=2.4,
            packaging=1.8,
            silence_ratio=0.20,
        ),
        _case(
            "keep_en_switch_sound_test",
            expected_keep=True,
            before="Let me do a quick sound test of these tactile switches right next to the mic.",
            after="Super thocky and crisp right out of the box.",
            duration=2.5,
            handling=1.5,
            impulse=True,
            silence_ratio=0.30,
        ),
        _case(
            "keep_visual_inspection_pause",
            expected_keep=True,
            before=(
                "Ich halte euch das Finish mal ganz nah in die Kamera, "
                "schaut euch die Details an."
            ),
            after="Man sieht sofort die feine gebürstete Struktur.",
            duration=2.1,
        ),
        _case(
            "keep_comedic_beat_pause",
            expected_keep=True,
            before="In der Werbung stand, das hält mindestens zehn Jahre ohne Probleme...",
            after="Es ist nach genau drei Minuten abgebrochen.",
            duration=1.5,
        ),
    )


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    _load_dotenv()
    key = os.environ.get("MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY", "")
    if not key:
        print("MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY is not set; skipping live Jev benchmark.")
        return 1
    cases = corpus()
    client = _LiveDecisionAdapter(key)
    advisor = JevGapAdvisor(client)  # type: ignore[arg-type]
    t0 = time.monotonic()
    verdicts = advisor.assess([c.gap for c in cases], CancellationToken())
    elapsed = time.monotonic() - t0
    if verdicts is None:
        print("JevGapAdvisor returned None")
        return 1

    cut_ok = cut_total = keep_ok = keep_total = 0
    for c in cases:
        v = verdicts[c.id]
        ok = v.keep == c.expected_keep
        if c.expected_keep:
            keep_total += 1
            keep_ok += int(ok)
        else:
            cut_total += 1
            cut_ok += int(ok)
        status = "OK  " if ok else "MISS"
        print(
            f"[{status}] {c.id:42} exp_keep={c.expected_keep!s:5} got_keep={v.keep!s:5} "
            f"cls={v.classification.value:26} p={v.confidence:.2f}"
        )
    print(
        f"\nSummary: keep_protect={keep_ok}/{keep_total} (harm={keep_total - keep_ok}), "
        f"cut_recall={cut_ok}/{cut_total}, total={cut_ok + keep_ok}/{len(cases)}, "
        f"calls={client.calls}, wall={elapsed:.2f}s, cost=${client.total_cost:.6f}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

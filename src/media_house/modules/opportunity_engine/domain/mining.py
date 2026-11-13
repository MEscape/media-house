"""Opportunity mining: over-generate every plausible visual, then let curation choose.

Pass 0 (catalog sweep) asks, for every catalog entry, which content signals trigger it; passes
2-5 add what only the whole video shows: persistent scoreboards (P2), the repeated block grammar
(P3), hand-offs (P4), callbacks (P5), combined realisations (graphic over footage, reaction plus
graphic on the pointed side). The idle pass (needs a draft selection) lives in ``plan.py``.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal

from media_house.modules.opportunity_engine.domain.ledger import display_of
from media_house.modules.opportunity_engine.domain.model import (
    Anchor,
    AssetInventory,
    Catalog,
    CatalogEntry,
    Feasibility,
    Layer,
    Opportunity,
    Profile,
    Realisation,
    Signal,
    Speech,
    Value,
)
from media_house.modules.opportunity_engine.domain.placement import (
    feasibility_of,
    function_of,
    layer_of,
    needs_of,
)

_GROUP_CLARITY = {
    "data": 1.0,
    "map": 0.95,
    "ui": 0.9,
    "text": 0.85,
    "paper": 0.8,
    "camera": 0.85,
    "transition": 0.7,
    "creator": 0.8,
}
_TIER_MEMORY = {"L4": 0.9, "L3": 0.75, "L2": 0.7, "L1": 0.55, "L0": 0.4, "EDIT": 0.5, "SFX": 0.3}
_FUNCTION_RHYTHM = {
    "emphasise": 0.8,
    "joke": 0.8,
    "transition": 0.7,
    "rhythm": 0.8,
    "compare": 0.6,
    "inform": 0.5,
    "brand": 0.5,
    "legal": 0.2,
}
_NO_SWEEP_TRIGGERS = frozenset(
    {"none", "any_text", "any_graphic", "every_cut", "paper_card", "emphasis", "data_card_backdrop"}
)
#: Signals that fire in every scene or on every number: they only trigger an entry where the
#: brief's fit lists the scene (or the entry has no scene limit), and count less.
_GENERIC = frozenset(
    {
        "scene_open",
        "topic_shift",
        "scene_end",
        "number_stated",
        "object_named",
        "impact",
        "climax",
        "title_phrase",
        "abstract_idea_with_icon",
        "block_boundary",
        "silence_gag",
        "speaker_title_phrase_with_matte",
        "footage_plus_title_word",
    }
)
_GENERIC_FACTOR = 0.8
_EXTENSION_FACTOR = 0.85
_CORROBORATE_S = 12.0
#: Added to the value of items from the structural passes.
_STRUCTURAL = 0.15
_PRIMARY = 2


def _hold(profile: Profile, layer: Layer, entry: CatalogEntry) -> float:
    base = profile.hold_s.get(layer.value, 2.0)
    return max(base, 3.0) if "hold_time_3s" in entry.compliance_flags else base


def make_realisation(
    entry: CatalogEntry,
    profile: Profile,
    assets: AssetInventory,
    *,
    params: tuple[tuple[str, str], ...] = (),
    kind: str = "",
    with_component: str = "",
    note: str = "",
) -> Realisation:
    layer = layer_of(entry)
    k = kind or {
        Layer.FOOTAGE: "broll",
        Layer.EDIT: "edit_move",
        Layer.SOUND: "sound",
    }.get(layer, "graphic")
    return Realisation(
        kind="combined" if with_component else k,
        component=entry.id,
        layer=layer,
        feasibility=feasibility_of(entry, profile, assets),
        tier=entry.tier,
        needs=needs_of(entry),
        params=params,
        with_component=with_component,
        note=note,
    )


def _value(
    entry: CatalogEntry, signal: Signal, corroboration: float, fit_bonus: float, fn: str
) -> Value:
    clarity = min(
        1.0,
        signal.strength * _GROUP_CLARITY.get(entry.group, 0.8) + 0.15 * corroboration + fit_bonus,
    )
    return Value(
        clarity=round(clarity, 3),
        memorability=_TIER_MEMORY.get(entry.tier, 0.5),
        rhythm=_FUNCTION_RHYTHM.get(fn, 0.5),
    )


def _constraints(entry: CatalogEntry, numbers_status: Sequence[str]) -> tuple[str, ...]:
    out = [f"flag:{f}" for f in entry.compliance_flags]
    if any(s == "conflict" for s in numbers_status):
        out.append("number:conflict")
    elif any(s != "verified" for s in numbers_status):
        out.append("number:unverified")
    return tuple(out)


def _anchor(speech: Speech, signal: Signal, profile: Profile, hold: float) -> Anchor:
    return Anchor(
        word_id=signal.word_ids[0],
        time=signal.start,
        lead_frames=profile.lead_frames,
        hold_s=hold,
    )


class _Ids:
    def __init__(self) -> None:
        self.n = 0

    def next(self) -> str:
        self.n += 1
        return f"opp_{self.n:04d}"


def sweep(
    speech: Speech,
    signals: Sequence[Signal],
    catalog: Catalog,
    profile: Profile,
    assets: AssetInventory,
    number_status: dict[str, str],
    ids: _Ids,
) -> list[Opportunity]:
    """Pass 0: every catalog entry against every signal."""
    by_id: dict[str, list[Signal]] = defaultdict(list)
    for s in signals:
        by_id[s.id].append(s)
    out: list[Opportunity] = []
    for entry in catalog.entries:
        fit = catalog.fit.get(entry.id)
        if fit is not None and fit.verdict == "Avoid":
            continue
        trig = [t for t in entry.triggers if t not in _NO_SWEEP_TRIGGERS]
        if not trig or entry.tier in ("RULE", "SFX"):
            continue
        seen: set[tuple[str, str]] = set()
        for prim in trig[:_PRIMARY]:
            for s in by_id.get(prim, ()):
                key = (entry.id, s.word_ids[0])
                if key in seen:
                    continue
                if prim in _GENERIC and (
                    fit is None or not (s.scene_id in fit.scenes or "ALL" in fit.scenes)
                ):
                    continue
                seen.add(key)
                others = [t for t in entry.triggers if t != prim]
                near = [
                    t
                    for t in others
                    if any(abs(x.start - s.start) <= _CORROBORATE_S for x in by_id.get(t, ()))
                ]
                corr = len(near) / len(others) if others else 0.0
                fn = function_of(entry, prim)
                fit_bonus = (
                    0.1 if fit and (s.scene_id in fit.scenes or "ALL" in fit.scenes) else 0.0
                )
                real = make_realisation(entry, profile, assets, params=s.params)
                nums = [n for n in s.param("number_ids").split(",") if n]
                statuses = [number_status.get(n, "unverified") for n in nums]
                out.append(
                    Opportunity(
                        id=ids.next(),
                        scene_id=s.scene_id,
                        units=s.word_ids,
                        function=fn,
                        realisations=(real,),
                        anchor=_anchor(speech, s, profile, _hold(profile, real.layer, entry)),
                        value=_value(entry, s, corr, fit_bonus, fn),
                        constraints=_constraints(entry, statuses)
                        + (("fit:adapt",) if fit and fit.verdict == "Adapt" else ()),
                        signals=(prim, *near),
                        catalog_id=entry.id,
                        stage="sweep",
                        number_ids=tuple(nums),
                    )
                )
    return out


def _entry(catalog: Catalog, entry_id: str) -> CatalogEntry | None:
    return catalog.entry(entry_id)


def _mk(
    ids: _Ids,
    catalog: Catalog,
    profile: Profile,
    assets: AssetInventory,
    entry_id: str,
    signal: Signal,
    stage: str,
    state_ref: str,
    *,
    time: float | None = None,
    strength: float = 0.8,
    params: tuple[tuple[str, str], ...] = (),
    fn: str | None = None,
    with_component: str = "",
    kind: str = "",
    scene_id: str | None = None,
    number_ids: tuple[str, ...] = (),
    constraints: tuple[str, ...] = (),
    note: str = "",
) -> Opportunity | None:
    entry = _entry(catalog, entry_id)
    if entry is None:
        return None
    fit = catalog.fit.get(entry_id)
    if fit is not None and fit.verdict == "Avoid":
        return None
    f = fn or function_of(entry, signal.id)
    real = make_realisation(
        entry, profile, assets, params=params, with_component=with_component, kind=kind, note=note
    )
    t = signal.start if time is None else time
    sig = Signal(
        id=signal.id,
        word_ids=signal.word_ids,
        start=t,
        end=signal.end,
        strength=strength,
        evidence=signal.evidence,
        scene_id=signal.scene_id,
        params=signal.params,
    )
    return Opportunity(
        id=ids.next(),
        scene_id=scene_id or signal.scene_id,
        units=signal.word_ids,
        function=f,
        realisations=(real,),
        anchor=Anchor(
            signal.word_ids[0], t, profile.lead_frames, _hold(profile, real.layer, entry)
        ),
        value=replace(_value(entry, sig, 1.0, 0.2, f), priority=_STRUCTURAL),
        constraints=_constraints(entry, ()) + constraints,
        state_ref=state_ref,
        signals=(signal.id,),
        catalog_id=entry_id,
        stage=stage,
        number_ids=number_ids,
    )


def cross_scene(
    speech: Speech,
    signals: Sequence[Signal],
    catalog: Catalog,
    profile: Profile,
    assets: AssetInventory,
    prices: Sequence[tuple[str, Decimal]],
    ids: _Ids,
) -> list[Opportunity]:
    """Passes 2 and 3: scoreboards, the block grammar, hand-offs, callbacks."""
    out: list[Opportunity] = []

    def add(o: Opportunity | None) -> None:
        if o is not None:
            out.append(o)

    blocks = sorted(
        (s for s in signals if s.id == "repeated_block_item_intro"), key=lambda s: s.start
    )
    by_id: dict[str, list[Signal]] = defaultdict(list)
    for s in signals:
        by_id[s.id].append(s)
    scenes = {s.scene_id: s for s in speech.scenes}
    # P3: one template per block
    for k, b in enumerate(blocks):
        end = blocks[k + 1].start if k + 1 < len(blocks) else b.start + 40.0
        scene = scenes.get(b.scene_id or "")
        if scene is not None:
            end = min(end, scene.end)
        ref = f"block:{b.param('block', str(k + 1))}"
        add(
            _mk(
                ids,
                catalog,
                profile,
                assets,
                "tx_rank_chapter_card",
                b,
                "block_grammar",
                ref,
                strength=0.95,
                params=b.params,
            )
        )
        add(
            _mk(
                ids,
                catalog,
                profile,
                assets,
                "cre_sticker_cutout_outline",
                b,
                "block_grammar",
                ref,
                time=b.start + 0.4,
                strength=0.9,
            )
        )
        sig_in = [s for s in signals if b.start <= s.start < end]
        ratio = next((s for s in sig_in if s.id == "ratio_derived"), None)
        if ratio is not None:
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "dat_equation_walkthrough",
                    ratio,
                    "block_grammar",
                    ref,
                    strength=0.9,
                    number_ids=tuple(n for n in ratio.param("number_ids").split(",") if n),
                )
            )
        rate = next((s for s in sig_in if s.id in ("events_over_time_rate", "rate_value")), None)
        if rate is not None:
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "dat_event_barcode",
                    rate,
                    "block_grammar",
                    ref,
                    strength=0.85,
                    number_ids=tuple(n for n in rate.param("number_ids").split(",") if n),
                )
            )
        spec = next((s for s in sig_in if s.id == "price_stated"), None)
        if spec is not None:
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "dat_stat_counter",
                    spec,
                    "block_grammar",
                    ref,
                    time=spec.start,
                    strength=0.85,
                    number_ids=tuple(n for n in spec.param("number_ids").split(",") if n),
                )
            )
        if k + 1 < len(blocks):
            tail = Signal(
                "block_boundary",
                blocks[k + 1].word_ids,
                end - 2.0,
                end,
                0.8,
                "next block",
                b.scene_id,
            )
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "dat_ranking_leaderboard",
                    tail,
                    "block_grammar",
                    ref,
                    time=end - 6.0,
                    strength=0.8,
                )
            )
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "trn_sticker_burst",
                    tail,
                    "block_grammar",
                    ref,
                    time=end - 2.0,
                    strength=0.75,
                    note="silhouette of the next item",
                )
            )
    # P2: the basket scoreboard follows the prices that come with the blocks
    total = Decimal(0)
    for k, b in enumerate(blocks):
        end = blocks[k + 1].start if k + 1 < len(blocks) else b.start + 40.0
        price = next((s for s in by_id.get("price_stated", ()) if b.start <= s.start < end), None)
        if price is None:
            continue
        val = next((v for nid, v in prices if nid == price.param("number_ids")), None)
        if val is None:
            continue
        total += val
        p = (("running_total", display_of(total, "EUR")), ("item_price", display_of(val, "EUR")))
        add(
            _mk(
                ids,
                catalog,
                profile,
                assets,
                "tx_cart_checkout",
                price,
                "scoreboard",
                "scoreboard:basket",
                strength=0.9,
                params=p,
                number_ids=(price.param("number_ids"),),
                constraints=("number:derived",),
            )
        )
        add(
            _mk(
                ids,
                catalog,
                profile,
                assets,
                "tx_toast_notification",
                price,
                "scoreboard",
                "scoreboard:basket",
                time=price.start + 1.2,
                strength=0.75,
                params=(("text", "+1 im Warenkorb"),),
            )
        )
    # P4: hand-offs and their redaction setups
    for s in by_id.get("forward_reference", ()):
        if "naechstes" in s.evidence:
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "dat_ghost_bar_delta",
                    s,
                    "hand_off",
                    "handoff:next",
                    strength=0.85,
                )
            )
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "trn_sticker_burst",
                    s,
                    "hand_off",
                    "handoff:next",
                    time=s.start + 0.5,
                    strength=0.7,
                    note="silhouette of the next item",
                )
            )
        if "gleich" in s.evidence:
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "pap_redaction_bars",
                    s,
                    "hand_off",
                    f"motif:{s.word_ids[0]}",
                    strength=0.85,
                    note="hide the announced item until the payoff",
                )
            )
    # P5: payoff of a motif
    for s in by_id.get("callback_payoff", ()):
        motif = s.param("motif")
        add(
            _mk(
                ids,
                catalog,
                profile,
                assets,
                "cre_callback",
                s,
                "callback",
                f"motif:{motif}",
                strength=0.9,
            )
        )
        if s.param("origin"):
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "pap_redaction_bars",
                    s,
                    "callback",
                    f"motif:{s.param('origin')}",
                    strength=0.9,
                    note="remove the bar: payoff",
                    params=(("action", "remove"),),
                )
            )
        if motif.startswith("#clock") or motif == "wecker":
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "trn_clock_alarm_motif",
                    s,
                    "callback",
                    f"motif:{motif}",
                    strength=0.9,
                )
            )
            add(
                _mk(
                    ids,
                    catalog,
                    profile,
                    assets,
                    "trn_match_cut_clocks",
                    s,
                    "callback",
                    f"motif:{motif}",
                    strength=0.7,
                )
            )
    return out


def combine(
    opps: Sequence[Opportunity],
    catalog: Catalog,
    profile: Profile,
    assets: AssetInventory,
    ids: _Ids,
) -> list[Opportunity]:
    """Pass 4: for each strong candidate, a combined realisation."""
    out: list[Opportunity] = []
    for o in opps:
        if o.value.total < 0.6 or not o.realisations:
            continue
        r = o.realisations[0]
        entry = catalog.entry(o.catalog_id)
        if entry is None or r.layer not in (Layer.EVENT, Layer.ACCENT):
            continue
        extra = ""
        if "product_intro" in o.signals and assets.fireworks_background:
            extra = "cre_strategic_broll_insertion"
        elif o.function == "joke" and assets.reactions:
            extra = "cre_reaction_insert"
        elif "screen_recording_present" in o.signals and assets.screen_recording:
            extra = "ui_screen_tilt_magnifier"
        if not extra or extra == o.catalog_id:
            continue
        other = catalog.entry(extra)
        if other is None:
            continue
        real = make_realisation(
            entry, profile, assets, params=r.params, with_component=extra, note=f"with {extra}"
        )
        feas = min((r.feasibility, feasibility_of(other, profile, assets)), key=_rank)
        real = Realisation(
            kind="combined",
            component=real.component,
            layer=real.layer,
            feasibility=feas,
            tier=real.tier,
            needs=real.needs + needs_of(other),
            params=real.params,
            with_component=extra,
            note=real.note,
        )
        out.append(
            Opportunity(
                id=ids.next(),
                scene_id=o.scene_id,
                units=o.units,
                function=o.function,
                realisations=(real,),
                anchor=o.anchor,
                value=Value(
                    clarity=min(1.0, o.value.clarity + 0.05),
                    memorability=min(1.0, o.value.memorability + 0.1),
                    rhythm=o.value.rhythm,
                ),
                constraints=o.constraints
                + (("tag:Symbolbild",) if extra == "cre_strategic_broll_insertion" else ()),
                conflicts_with=(o.id,),
                state_ref=o.state_ref,
                signals=o.signals,
                catalog_id=o.catalog_id,
                stage="combination",
                number_ids=o.number_ids,
            )
        )
    return out


_ORDER = {
    Feasibility.READY: 0,
    Feasibility.BUILD: 1,
    Feasibility.NEEDS_ASSET: 2,
    Feasibility.BLOCKED: 3,
}


def _rank(f: Feasibility) -> int:
    return _ORDER[f]

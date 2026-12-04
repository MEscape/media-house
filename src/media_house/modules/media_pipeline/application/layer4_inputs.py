"""The edit view as each Layer 4 module's own input DTO (the modules never see the edit plan).

Every mapper reads the same ``EditView`` (``edit_view.py``), so clip ids (= placement ids), times,
sections and the frame rate agree across the graphics, caption, transition, VFX and sound plans
of one edit. Each table is the owning module's README "EditPlan -> DTO" mapping; facts a module
reads itself from the stored analyses (words, story, pacing) are not re-derived here.
"""

import dataclasses
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Any

from media_house.core.domain import Rational
from media_house.modules.audio_intelligence.application.contracts import AudioIntelligenceTimeline
from media_house.modules.caption_engine.application.contracts import (
    CaptionClip,
    CaptionPlan,
    CaptionTimeline,
    EmphasisLevel,
    RenderStatus,
)
from media_house.modules.caption_engine.application.contracts import EditRef as CaptionEditRef
from media_house.modules.content_intelligence.application.contracts import (
    CommerceFact,
    CommerceKind,
    commerce_facts,
)
from media_house.modules.media_library.application.contracts import (
    VaultEntry,
    VaultKind,
    fold,
    mentions,
    pick,
)
from media_house.modules.media_pipeline.application.edit_view import (
    EditView,
    ViewClip,
    fr,
    rat,
    seconds,
)
from media_house.modules.media_pipeline.application.graphic_patch import apply_patch
from media_house.modules.media_pipeline.application.script_grounding import ground_concept
from media_house.modules.motion_graphics_engine.application.contracts import (
    SCENE_PARTS,
    SHORTS_LOOK,
    BriefSection,
    Busy,
    ChartKind,
    EditorialGraphic,
    EventKind,
    GraphicKind,
    GraphicOrder,
    GraphicsBrief,
    GraphicsPlan,
    Intent,
    ItemStatus,
    OnScreenText,
    ProductFacts,
    Sighting,
    SlotValue,
    plan_showcases,
    product_facts,
    rank_of,
)
from media_house.modules.motion_graphics_engine.application.contracts import (
    EditRef as GraphicsEditRef,
)
from media_house.modules.music_and_sound_design.application.contracts import (
    AudioBridge,
    BridgeKind,
    ClipAudio,
    EventSource,
    SoundtrackTimeline,
    SyncEvent,
    TimelineClip,
    TimelineSection,
)
from media_house.modules.music_and_sound_design.application.contracts import (
    EditRef as SoundEditRef,
)
from media_house.modules.opportunity_engine.application.contracts import (
    GraphicSuggestion,
    OpportunitySuggester,
    StillIn,
    SuggestCommand,
    TimedWord,
    join_split_numbers,
    speech_brief,
)
from media_house.modules.transition_engine.application.contracts import (
    AudioBridgeMark,
    Bookend,
    BookendKind,
    SectionMark,
    TransitionClip,
    TransitionPlan,
    TransitionRequest,
    TransitionSequence,
)
from media_house.modules.transition_engine.application.contracts import (
    EditRef as TransitionEditRef,
)
from media_house.modules.vfx_engine.application.contracts import (
    ClipAudio as VfxClipAudio,
)
from media_house.modules.vfx_engine.application.contracts import (
    EditRef as VfxEditRef,
)
from media_house.modules.vfx_engine.application.contracts import (
    RequestKind,
    SourceSpan,
    VfxClip,
    VfxRequest,
    VfxShots,
)
from media_house.modules.video_intelligence.application.contracts import VideoAnalysis
from media_house.shared.logging import get_logger

_log = get_logger(__name__)
#: Editing's effect kinds as each consumer's vocabulary (kinds another module owns are not mapped).
_VFX_REQUESTS = {"reframe": RequestKind.EMPHASIS, "music_cue": RequestKind.REVEAL}
_EDIT_SOUND_EVENTS = {"transition": "section_change", "music_cue": "reveal"}
#: A graphic's entry as music's event vocabulary (``SfxRule.kind`` of the graphics source).
_GRAPHIC_REVEALS = {
    GraphicKind.RANK_CARD: "rank_reveal",
    GraphicKind.PRICE_TAG: "price_reveal",
    GraphicKind.LOGO_STING: "logo_sting",
    GraphicKind.SILHOUETTE_TEASER: "reveal",
    GraphicKind.URL_CARD: "typing",
    GraphicKind.CTA: "cta_appear",
}
_ENTRY_EVENTS = {"pop_in": "pop_in", "slide_in": "fly_in", "wipe_in": "wipe_in"}
#: A scene part's arrival as the ear should meet it (``None``: silent, a footnote or ambient layer):
#: what the part DOES decides the sound, not a generic "flies in" for everything.
_SCENE_SOUNDS: dict[str, str | None] = {
    # Core 29
    "rank": "rank_reveal", "packshot": "reveal", "silhouette": "fly_in", "cart": "register",
    "stamp": "drop", "equation": "counter", "stat": "counter", "barcode": "counter",
    "stopwatch": "tick", "clock": "tick", "bars": "pop_in", "spectrum": "fly_in",
    "price_ladder": "pop_in", "spec_card": "fly_in", "date_chip": "notify", "toast": "notify",
    "redaction": "pop_in", "url_bar": "typing", "search": "typing", "keyword": "pop_in",
    "coupon": "typing", "two_lane": "fly_in", "matrix": "fly_in", "scatter": "pop_in",
    "waterfall": "pop_in", "leaderboard": "rank_reveal", "lineup": "fly_in", "title": "text_reveal",
    "source_tag": None,
    # the long-form creator family (scene_parts_catalog/creator.py)
    "cinema_bars": "cinema_open", "part_rewind": "tape_rewind", "part_recap": "tape_rewind",
    "window_card": "reveal",
    # Charts 15
    "columns": "pop_in", "donut": "pop_in", "line_chart": "fly_in", "dot_plot": "pop_in",
    "slope_chart": "fly_in", "treemap": "pop_in", "sparklines": "pop_in", "receipt": "page_turn",
    "venn": "pop_in", "flowchart": "fly_in", "bump_chart": "fly_in", "heatmap": "pop_in",
    "small_multiples": "pop_in", "sankey": "fly_in", "versus": "drop",
    # Creator 15 (ambient accents & badges stay silent; transitions & logos get crisp audio)
    "logo_sting": "logo_sting", "corner_badge": None, "disclosure": None, "end_screen": None,
    "accent_embers": None, "accent_leak": None,
    "trans_burn": "wipe_in", "trans_push": "wipe_in", "trans_pixels": "wipe_in",
    "trans_tunnel": "wipe_in", "trans_swipe": "wipe_in", "trans_shape": "wipe_in",
    "trans_liquid": "wipe_in", "trans_radial": "wipe_in", "trans_ink": "wipe_in",
    # Interface 14
    "social_post": "notify", "chat_thread": "notify", "order_confirmation": "register",
    "os_windows": "pop_in", "loading_bar": "ui_click", "autocomplete": "typing",
    "checkout_scan": "ui_click", "frosted_panel": "fly_in", "pinned_comment": "notify",
    "video_call": "notify", "device_frame": "pop_in", "quantity_stepper": "ui_click",
    "toggle_switch": "ui_click", "subscribe_cta": "cta_appear",
    # Paper 13
    "photo_focus": "pop_in", "polaroid": "pop_in", "sticky_notes": "pop_in",
    "torn_reveal": "page_turn", "news_clipping": "page_turn", "evidence_board": "fly_in",
    "headline_cutout": "pop_in", "case_file": "page_turn", "pen_reveal": "page_turn",
    "split_compare": "fly_in", "card_carousel": "fly_in", "product_turn": "page_turn",
    "grid_sheet": "fly_in",
    # Process 10
    "checklist": "ui_click", "pictograms": "pop_in", "days_left": "counter",
    "calendar_tear": "page_turn", "step_tracker": "ui_click", "route": "fly_in",
    "iso_blocks": "pop_in", "blueprint": "fly_in", "blob_morph": "fly_in", "bubble": "pop_in",
    # Shorts 11
    "calendar_flip": "page_turn", "stamp_slam": "drop", "keyword_slam": "drop",
    "facts_board": "pop_in", "cta_vote": "cta_appear", "doc_cross": "fly_in",
    "hero_lines": "hero_open", "ribbon_minis": "fly_in", "brochure_page": "page_turn",
    "wipe_slab": "wipe_in", "logo_pop": "logo_sting",
    "class_mosaic": "drop", "rules_board": "pop_in",
    # Typography 13
    "lower_third": "fly_in", "quote_card": "text_reveal", "typewriter": "typing",
    "overlay_text": "text_reveal", "marker_swipe": "wipe_in", "location_stamp": "pop_in",
    "stack_headline": "text_reveal", "glitch_text": "fx_zap", "dynamic_words": "text_reveal",
    "fluid_type": "text_reveal", "text_path": "text_reveal", "step_counter": "counter",
    "extrude_text": "drop",
    # VFX overlays 15
    "fx_money_rain": "fx_cash", "fx_coin_burst": "fx_coins", "fx_confetti": "fx_party",
    "fx_sparks": "fx_sparkle", "fx_firework": "fx_firework", "fx_shockwave": "fx_impact",
    "fx_lightning": "fx_zap", "fx_glint": "fx_shine", "fx_glyphs": "pop_in", "fx_arrow": "fly_in",
    "fx_speed_lines": "fly_in", "fx_smoke": None, "fx_lens_flare": None, "fx_spotlight": None,
    "fx_delivery": "fx_vehicle",
}  # fmt: skip
#: Graphic kinds whose fast exits earn a very subtle reverse/exit whoosh.
_EXIT_SOUND_KINDS = frozenset(
    {
        GraphicKind.PRODUCT_STICKER,
        GraphicKind.PRICE_TAG,
        GraphicKind.RANK_CARD,
        GraphicKind.SPEC_CARD,
        GraphicKind.CALLOUT,
    }
)
#: Scene parts that represent rapid panel/card exits (not wipes or ambient overlays).
_SILENT_EXIT_PARTS = frozenset(
    {
        "source_tag",
        "corner_badge",
        "disclosure",
        "end_screen",
        "accent_embers",
        "accent_leak",
        "fx_smoke",
        "fx_lens_flare",
        "fx_spotlight",
        "wipe_slab",
        "trans_burn",
        "trans_push",
        "trans_pixels",
        "trans_tunnel",
        "trans_swipe",
        "trans_shape",
        "trans_liquid",
        "trans_radial",
        "trans_ink",
    }
)
#: A side sticker is left out this close to the product's own packshot card (seconds).
_CARDED = Fraction(40)
#: Parts whose drawing has a second action that makes its own sound: (seconds after inAt, kind).
_SCENE_FOLLOW_UPS: dict[str, tuple[tuple[Fraction, str], ...]] = {
    "fx_delivery": ((Fraction(177, 100), "fx_doorbell"),),
    # the riser ends where the bars have closed; the impact lands with them
    "cinema_bars": ((Fraction(4, 5), "cinema_riser"),),
}


def _follow_ups(part: str, scene: str) -> tuple[tuple[Fraction, str], ...]:
    """The sounds a scene part makes after it starts: the part's fixed ones (seconds after inAt),
    and for the previous part's recap the beats its own timing sets (the thumbnail lands, the
    window opens, the new part's name slams in; seconds after its start), read from its spec."""
    fixed = _SCENE_FOLLOW_UPS.get(part, ())
    if part != "part_recap":
        return fixed
    try:
        spec = json.loads(scene or "{}")
        ins = Fraction(str(spec.get("ins", 1.0)))
        thumb = Fraction(str(spec.get("thumb", 3.2)))
        tail = Fraction(str(spec.get("tail", 1.4)))
        dur = Fraction(str(spec["dur"])) if "dur" in spec else None
    except (ValueError, TypeError, ArithmeticError):
        return fixed
    cues = [(ins, "drop"), (ins + thumb, "reveal")]
    if dur is not None:
        cues.append((dur - tail, "drop"))
    return (*fixed, *cues)


#: How far into its entry a graphic "appears" for the ear: a pop is heard when the shape starts
#: to grow, not when it has settled (a share of start -> peak; the others land on arrival).
_APPEARS = {"pop_in": 0.4, "price_reveal": 0.4, "text_reveal": 0.2}
#: A hero card's price starburst pops this long after the card has landed (product_sticker.js).
_PRICE_AFTER_CARD = Fraction(11, 10)
#: Visual arrival delay for caption sticker emojis (physics takes ~0.08-0.12s from opacity=0).
_EMOJI_ARRIVAL_OFFSET = Fraction(9, 100)
#: A price, a rank or a product reveal is a key moment by what it says, however calm its motion
#: (a graphic's own strength follows its animation intensity: 2 of 4 is 0.5).
_REVEAL_STRENGTH = 0.8
#: A spoken product name labels a figure said after it, at most this far ("Pure Impact. Die
#: kostet 79,99"), or just before it ("für 79,99 die Pure Impact"); never an earlier figure.
_NAME_REACH = Fraction(12)
_NAME_BEFORE = Fraction(2)
#: Caption emphasis as an event strength (music's ``keyword`` rule takes only the strongest).
_EMPHASIS_STRENGTH = {
    EmphasisLevel.CRITICAL: 1.0,
    EmphasisLevel.HIGH: 0.9,
    EmphasisLevel.MEDIUM: 0.6,
}
#: A planned item whose output a timeline will hold (a missing renderer still means "planned").
_PLANNED = {ItemStatus.OK, ItemStatus.NOT_AVAILABLE}
#: Caption items that will be seen (a failed or impossible render falls back to nothing).
_SHOWN = {RenderStatus.RENDERED, RenderStatus.REUSED, RenderStatus.NOT_REQUESTED}


def _sound_ids(view: EditView) -> set[str]:
    return {c.clip_id for c in view.sound() if c.audio != "muted"}


# --- motion_graphics_engine -------------------------------------------------------------------
type _Heard = list[tuple[str, Fraction]]  # (word, timeline time it is spoken)
#: One recording's transcript (the anchor's), or every recording's by asset id (a project).
type Transcripts = AudioIntelligenceTimeline | Mapping[str, AudioIntelligenceTimeline] | None


def _by_asset(view: EditView, transcript: Transcripts) -> Mapping[str, AudioIntelligenceTimeline]:
    if transcript is None:
        return {}
    if isinstance(transcript, Mapping):
        return transcript
    return {view.anchor_asset_id: transcript}


def section_words(view: EditView, transcript: Transcripts) -> dict[str, _Heard]:
    """The words heard in each section with their timeline time (through the sound clips of
    every recording with a transcript)."""
    by_asset = _by_asset(view, transcript)
    heard: dict[str, _Heard] = {}
    for clip in view.sound():
        if clip.section_id is None or (transcript := by_asset.get(clip.asset_id)) is None:
            continue
        offset = fr(clip.timeline_start) - fr(clip.source_start)
        words = transcript.words_between(float(fr(clip.source_start)), float(fr(clip.source_end)))
        heard.setdefault(clip.section_id, []).extend(
            (w.word.raw_word, max(fr(clip.timeline_start), seconds(w.word.start) + offset))
            for w in words
        )
    return heard


def section_text(view: EditView, transcript: Transcripts) -> dict[str, str]:
    """The words heard in each section (the transcript through the section's sound clips)."""
    return {
        sid: " ".join(w for w, _ in heard) for sid, heard in section_words(view, transcript).items()
    }


def _timed_facts(heard: _Heard, language: str | None) -> list[tuple[CommerceFact, Fraction]]:
    """``commerce_facts`` of the joined words, each with the time its first word is spoken."""
    text, starts = "", []
    for word, _ in heard:
        starts.append(len(text) + (1 if text else 0))
        text = f"{text} {word}" if text else word
    out = []
    for fact in commerce_facts(text, language):
        index = max(i for i, at in enumerate(starts) if at <= fact.start) if starts else 0
        out.append((fact, heard[index][1]))
    return out


def _named(heard: _Heard, images: Mapping[str, str]) -> tuple[str, str, Fraction] | None:
    """The product name spoken first in the words (all of its words in a row, any case), with
    the time its first word is spoken."""
    starts: list[int] = []
    text = ""
    for word, _ in heard:
        starts.append(len(text))
        text += word.casefold() + " "
    spoken = [
        (m.start(), name, asset_id)
        for name, asset_id in images.items()
        if (
            m := re.search(
                r"\b" + r"\W+".join(map(re.escape, name.casefold().split())) + r"\b", text
            )
        )
    ]
    if not spoken:
        return None
    offset, name, asset_id = min(spoken)
    index = max(i for i, at in enumerate(starts) if at <= offset)
    return name, asset_id, heard[index][1]


def _products(section_id: str, timed: list[tuple[CommerceFact, Fraction]]) -> list[ProductFacts]:
    """One product per spoken price (the facts heard since the previous price name it); facts
    after the last price belong to it; no price at all = one product of every fact."""
    groups: list[list[tuple[CommerceFact, Fraction]]] = [[]]
    for fact, at in timed:
        groups[-1].append((fact, at))
        if fact.kind is CommerceKind.PRICE:
            groups.append([])
    if len(groups) > 1 and groups[-1]:
        groups[-2].extend(groups.pop())
    out = []
    for n, group in enumerate(g for g in groups if g):
        facts = tuple(f for f, _ in group)
        priced = [at for f, at in group if f.kind is CommerceKind.PRICE]
        product = product_facts(
            f"product:{section_id}" + (f":{n + 1}" if n else ""),
            facts,
            source=f"speech:{section_id}",
        )
        at = priced[0] if priced else group[0][1]
        specs = tuple(
            replace(spec, timeline_at=rat(next(a for f, a in group if f.text == spec.text)))
            for spec in product.specs
        )
        out.append(replace(product, specs=specs, timeline_at=rat(at), section_id=section_id))
    return out


def on_screen_text(view: EditView, video: VideoAnalysis | None) -> tuple[OnScreenText, ...]:
    """Text the anchor's picture already shows (video OCR: overlays and the text tracked in each
    shot, e.g. a price card mid-picture), mapped through its picture clips."""
    if video is None:
        return ()
    out = []
    read = [(o.text, o.first.seconds, o.last.seconds) for o in video.overlays] + [
        (i.text, i.first.seconds, i.last.seconds) for s in video.shots for i in s.text.items
    ]
    for text, first_at, last_at in read:
        if not text:
            continue
        first, last = Fraction(first_at), Fraction(last_at)
        for clip in view.picture():
            if clip.asset_id != video.asset_id:
                continue
            a, b = max(first, fr(clip.source_start)), min(last, fr(clip.source_end))
            if b < a:
                continue
            offset = fr(clip.timeline_start) - fr(clip.source_start)
            out.append(
                OnScreenText(
                    timeline_start=rat(a + offset), timeline_end=rat(b + offset), text=text
                )
            )
    return tuple(sorted(out, key=lambda t: (fr(t.timeline_start), t.text)))


def graphics_brief(
    view: EditView,
    *,
    width: int,
    height: int,
    sponsored: bool = False,
    transcript: Transcripts = None,
    video: VideoAnalysis | None = None,
    product_images: Mapping[str, str] | None = None,
    wishes: Sequence["GraphicWish"] = (),
    product_cards: Sequence[tuple[str, str, tuple[tuple[str, str], ...]]] = (),
    end_screen: bool | None = None,
    script_text: str = "",
    opportunities: OpportunitySuggester | None = None,
    opportunity_script: str = "",
    show_pictures: Sequence["ShowPicture"] = (),
    fire_plate: bool = False,
    stills: Sequence["StillPicture"] = (),
    brand: str = "",
    brand_url: str = "",
    brief_notes: str = "",
    clip_credits: Sequence[tuple[str, str]] = (),
    patch: Sequence[Mapping[str, Any]] = (),
) -> GraphicsBrief:
    """Sections with their rank and product facts (content's ``commerce_facts`` of the words
    heard in them, each with the time it is spoken), editorial GRAPHIC requests, the text the
    picture already shows, the delivery size and the timeline length. ``product_images`` (product
    name -> library picture): the first product of a section that speaks a name gets that name
    and picture."""
    language = next((t.language for t in _by_asset(view, transcript).values()), None)
    sections: list[BriefSection] = []
    products: list[ProductFacts] = []
    heard = section_words(view, transcript)
    for s in view.sections:
        timed = _timed_facts(heard.get(s.section_id, []), language)
        found = [
            p for p in _products(s.section_id, timed)
            if p.price_cents is not None or p.specs or p.name
        ]  # fmt: skip
        if product_images:
            # The owner named the products: a counted phrase ("25 Batterien") is none of them.
            found = [p if p.name in product_images else replace(p, name="") for p in found]
        if found and (named := _named(heard.get(s.section_id, []), product_images or {})):
            name, asset_id, said_at = named
            # The name belongs to the price it introduces, never to a figure said well before it.
            near = [
                p for p in found
                if p.timeline_at is None
                or -_NAME_BEFORE <= fr(p.timeline_at) - said_at <= _NAME_REACH
            ]  # fmt: skip
            if near:
                i = found.index(near[0])
                found[i] = replace(found[i], name=name, image_asset_ids=(asset_id,))
        products += found
        ranked = [(f, at) for f, at in timed if f.kind is CommerceKind.RANK]
        rank = rank_of(tuple(f for f, _ in timed))
        rank_at = next((at for f, at in ranked if rank_of((f,)) == rank), None)
        sections.append(
            BriefSection(
                section_id=s.section_id,
                title=s.label,
                purpose=s.purpose,
                timeline_start=s.timeline_start,
                timeline_end=s.timeline_end,
                rank=rank,
                product_id=found[0].product_id if found else None,
                rank_at=None if rank_at is None else rat(rank_at),
            )
        )
    scenes = opportunity_scenes(
        heard,
        opportunities,
        opportunity_script,
        sponsored=sponsored,
        brief_notes=brief_notes,
        # the library's clean cut-out where one was made, else the supplied picture
        pictures={**(product_images or {}), **{name: cut for name, cut, _ in product_cards}},
        stills=stills,
        footage=tuple(
            (float(fr(c.timeline_start)), float(fr(c.timeline_end)))
            for c in view.picture()
            if c.layer >= 1
        ),
        profile="shorts_dense" if height > width else "",
    )
    credit_chips = _clip_credit_orders(view, clip_credits)
    if scenes:
        scenes = (*scenes, *credit_chips)
        # The Opportunity Engine composed the graphics of the whole timeline from the verified
        # facts: the legacy per-section planners (ranks, prices, product cards, editorial cards)
        # would say the same things twice. Brand moments, the label and owner wishes stay.
        sections = [replace(s, rank=None, product_id=None, rank_at=None) for s in sections]
        return GraphicsBrief(
            anchor_asset_id=view.anchor_asset_id,
            project_id=view.project_id,
            edit=_edit(view, GraphicsEditRef),
            frame_rate=view.frame_rate,
            width=width,
            height=height,
            timeline_duration=view.duration,
            story_format=view.story_format,
            sponsored=sponsored,
            sections=tuple(sections),
            graphics=(),
            products=(),
            on_screen=on_screen_text(view, video),
            end_screen=end_screen,
            brand=brand,
            brand_url=brand_url,
            # the automatic brief's guesses are what the composer replaces; the owner's own
            # wishes (no reason) stay; named brands and products are shown on top
            orders=_showcased(
                view,
                heard,
                _merged(
                    wished(heard, [w for w in wishes if not w.reason]),
                    scenes,
                    Fraction(1, 2) if height > width else _SAME_MOMENT,
                ),
                show_pictures,
                fire_plate=fire_plate,
                rapid=height > width,
                patch=patch,
            ),
        )
    by_section = {s.section_id: s.product_id for s in sections}
    timeline_words = _timeline_words(heard)
    graphics = tuple(
        EditorialGraphic(
            request_id=e.request_id,
            intent=Intent(e.intent),
            timeline_at=e.timeline_at,
            priority=e.priority,
            concept=shown,
            section_id=e.section_id,
            duration=e.duration,
            product_id=by_section.get(e.section_id or ""),
            reason=e.reason,
            # the SPOKEN words time it (what the recogniser heard), the script's words are shown
            spoken_at=_said_at(timeline_words, e.concept or "", e.timeline_at),
        )
        for e in view.effects_of("graphic")
        if e.intent in {i.value for i in Intent}
        and (shown := ground_concept(e.concept or e.reason, script_text)) is not None
    )
    return GraphicsBrief(
        anchor_asset_id=view.anchor_asset_id,
        project_id=view.project_id,
        edit=_edit(view, GraphicsEditRef),
        frame_rate=view.frame_rate,
        width=width,
        height=height,
        timeline_duration=view.duration,
        story_format=view.story_format,
        sponsored=sponsored,
        sections=tuple(sections),
        graphics=graphics,
        products=tuple(products),
        on_screen=on_screen_text(view, video),
        end_screen=end_screen,
        brand=brand,
        brand_url=brand_url,
        orders=_known_urls(
            _showcased(
                view,
                heard,
                _merged(
                    (
                        *spoken_urls(heard, known=(brand_url,) if brand_url else ()),
                        *card_orders(heard, product_cards, products),
                        *wished(heard, wishes),
                    ),
                    opportunity_orders(
                        heard, opportunities, opportunity_script, sponsored=sponsored
                    ),
                ),
                show_pictures,
                fire_plate=fire_plate,
                rapid=height > width,
            ),
            (brand_url,) if brand_url else (),
        ),
    )


@dataclass(frozen=True, slots=True)
class StillPicture:
    """A supplied still (shelf photo, brochure page, screenshot) with its printed text, shown when
    it or a product printed in it is talked about. ``key`` names it in scene orders."""

    key: str
    image: str
    name: str
    texts: tuple[tuple[str, float, float, float, float], ...] = ()
    credit: str = ""


@dataclass(frozen=True, slots=True)
class ShowPicture:
    """A picture the edit SHOWS when its entity is named: a vault entry, a project packshot or a
    brand logo (``image``: library asset id, the cut-out where one exists)."""

    entity: str
    image: str
    aliases: tuple[str, ...] = ()
    logo: bool = False
    #: Season of the picture ("2025/26"): "letztes Jahr X" shows the older one.
    era: str = ""


#: Words just before a name that introduce it ("Neuheit eins: Plasma Pulse", "Platz 3").
_INTRO_CUES = frozenset(
    [
        "neuheit",
        "neuheiten",
        "nummer",
        "nr",
        "platz",
        "artikel",
        "eins",
        "zwei",
        "drei",
        "vier",
        "fuenf",
        "sechs",
        "erste",
        "zweite",
        "dritte",
        "vierte",
        "fuenfte",
        "letzte",
        "naechste",
        "heute",
        "zuerst",
    ]
)
#: A name this soon after a section starts introduces the section's subject.
_SECTION_OPENING = Fraction(3)
#: Graphic kinds (and variants) that fill the frame.
_FULL_KINDS = {
    (GraphicKind.SPEC_CARD, "showcase"), (GraphicKind.RANK_CARD, "intro"),
    (GraphicKind.SCENE, "full"), (GraphicKind.PRODUCT_STICKER, "hero"),
    (GraphicKind.PRODUCT_STICKER, "hero_fire"), (GraphicKind.COMPARISON_MATRIX, ""),
}  # fmt: skip


def _busy_of(o: GraphicOrder) -> Busy:
    at = fr(o.at)
    hold = fr(o.duration) if o.duration is not None else Fraction(3)
    images: set[str] = set()
    for key in ("image", "images", "left_image", "right_image"):
        v = o.slots.get(key)
        if isinstance(v, str) and v:
            images.add(v)
        elif isinstance(v, tuple):
            images |= {str(i) for i in v if i}
    full = (o.kind, o.variant) in _FULL_KINDS or (o.kind, "") in _FULL_KINDS
    # a scene part beside the speaker can wait until a full-screen card is over
    movable = o.kind is GraphicKind.SCENE and o.variant in {"side", "band", ""}
    return Busy(
        at - Fraction(1, 2), at + hold, full_frame=full, images=frozenset(images), movable=movable
    )


#: A side part pushed behind a full-screen card starts this long after the card.
_AFTER_CARD = Fraction(1, 4)
#: A side part cut short by a card keeps at least this much, else it waits for the card.
_KEEP_AT_LEAST = Fraction(6, 5)


def _make_way(
    orders: Sequence[GraphicOrder], heroes: Sequence[tuple[Fraction, Fraction]]
) -> list[GraphicOrder]:
    """Side scene parts that would sit on top of a full-screen card (full-screen cards lie under
    the small graphics) end before it, or start after it."""
    out: list[GraphicOrder] = []
    for o in orders:
        b = _busy_of(o)
        if not b.movable:
            out.append(o)
            continue
        said = fr(o.at)
        at, hold = said, (fr(o.duration) if o.duration is not None else Fraction(3))
        for h0, h1 in sorted(heroes):
            start, end = at - Fraction(1, 2), at + hold
            if not (start < h1 and h0 < end):
                continue
            if at < h0 and h0 - at >= _KEEP_AT_LEAST:
                hold = h0 - at - Fraction(1, 10)  # it was there first: it ends as the card comes
            else:
                at = h1 + _AFTER_CARD + Fraction(1, 2)  # it waits for the card
        if at - said > _LATEST:
            continue  # it would come long after its words: the full-screen card carried the moment
        out.append(replace(o, at=rat(at), duration=rat(hold)))
    return out


#: A side part that waits for a full-screen card may arrive at most this late after its words.
_LATEST = Fraction(3, 2)


#: A scene part of the same product within this long (s) of a card is the card's price / place.
_CARRIED = Fraction(4)


def _scene_specs(
    planned: Sequence[GraphicOrder], component: str
) -> list[tuple[Fraction, dict[str, Any]]]:
    return [
        (fr(o.at), json.loads(str(o.slots.get("spec") or "{}")))
        for o in planned
        if o.kind is GraphicKind.SCENE and o.slots.get("component") == component
    ]


def _said_price(planned: Sequence[GraphicOrder], entity: str, at: Fraction) -> int | None:
    """The price (cents) a packshot scene of this product states near ``at`` ("8,99 €" -> 899)."""
    for when, spec in _scene_specs(planned, "packshot"):
        digits = re.fullmatch(r"\s*(\d+)(?:,(\d{1,2}))?\s*€?\s*", str(spec.get("price", "")))
        if digits and fold(str(spec.get("name", ""))) == fold(entity) and abs(when - at) < _CARRIED:
            return int(digits[1]) * 100 + int((digits[2] or "0").ljust(2, "0"))
    return None


def _said_rank(planned: Sequence[GraphicOrder], at: Fraction) -> int | None:
    """The place a rank scene names just before ``at`` ("Platz 3" -> 3)."""
    for when, spec in _scene_specs(planned, "rank"):
        index = spec.get("index")
        if isinstance(index, int) and Fraction(-1) <= at - when < _CARRIED:
            return index
    return None


#: A brand's logo pops on this long (s), and not again within the next ``_LOGO_APART`` seconds.
_LOGO_HOLD = Fraction(11, 5)
_LOGO_APART = Fraction(20)


def _logo_pops(sightings: Sequence[Sighting]) -> list[GraphicOrder]:
    out: list[GraphicOrder] = []
    last: dict[str, Fraction] = {}
    for n, s in enumerate(sorted((x for x in sightings if x.logo), key=lambda x: x.at)):
        if s.at - last.get(s.entity, -_LOGO_APART) < _LOGO_APART:
            continue
        last[s.entity] = s.at
        out.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                at=rat(s.at + Fraction(1, 5)),
                slots={
                    "component": "logo_pop",
                    "spec": json.dumps({"corner": "right" if n % 2 == 0 else "left"}),
                    "images": (s.image,),
                },
                variant="overlay",
                duration=rat(_LOGO_HOLD),
                request_id=f"logo:{n}:{fold(s.entity).replace(' ', '-')}",
                priority=0.5,
                reason=f"{s.entity} is named: its logo pops on as a sticker",
            )
        )
    return out


def showcase_orders(
    view: EditView,
    heard: Mapping[str, _Heard],
    planned: Sequence[GraphicOrder],
    pictures: Sequence[ShowPicture],
    *,
    fire_plate: bool,
    rapid: bool = False,
) -> tuple[tuple[GraphicOrder, ...], tuple[str, ...]]:
    """Product stickers (with their shine) for every brand and product named in the edit that has
    a picture, decided by ``plan_showcases`` around what is already planned; plus one note per
    decision (why it is a full-screen card, a side sticker, a logo bug, or not shown)."""
    words = _timeline_words(heard)
    if not pictures or len(words) < 2:
        return (), ()
    entries = [
        VaultEntry(key=p.image, kind=VaultKind.LOGO if p.logo else VaultKind.PACKSHOT,
                   entity=p.entity, file=p.image, sha256=p.image, aliases=p.aliases, era=p.era)
        for p in pictures
    ]  # fmt: skip
    starts = [fr(s.timeline_start) for s in view.sections]
    sightings: list[Sighting] = []
    for m in mentions([w for w, _ in words], entries):
        entry = pick(m, prefer=(VaultKind.PACKSHOT, VaultKind.LOGO))
        if entry is None:
            continue
        at = words[m.index][1]
        before = {fold(w) for w, _ in words[max(0, m.index - 3) : m.index]}
        intro = bool(before & _INTRO_CUES) or any(0 <= at - s0 <= _SECTION_OPENING for s0 in starts)
        sightings.append(
            Sighting(m.entity, at, entry.file, logo=entry.kind is VaultKind.LOGO, intro=intro,
                     past=m.past)
        )  # fmt: skip
    busy = [_busy_of(o) for o in planned] + [
        Busy(fr(c.timeline_start), fr(c.timeline_end), cover=True)
        for c in view.picture()
        if c.layer >= 1
    ]
    shows, skipped = plan_showcases(
        sightings, busy, duration=fr(view.duration), fire_plate=fire_plate, rapid=rapid
    )
    # products the edit already presents as a packshot card (with its price), and when
    carded = [
        (fold(str(json.loads(str(o.slots.get("spec") or "{}")).get("name", ""))), fr(o.at))
        for o in planned
        if o.kind is GraphicKind.SCENE and o.slots.get("component") == "packshot"
    ]
    out: list[GraphicOrder] = []
    for n, sh in enumerate(shows):
        if sh.mode == "side" and any(
            name == fold(sh.entity) and abs(at - sh.at) < _CARDED for name, at in carded
        ):
            continue  # the product's own card (with its price) is near: no second sticker
        if sh.mode == "side":
            # one product language: beside the speaker a product is the clean packshot part
            # (cut-out, white edge, shine), the same as everywhere else in the video
            out.append(
                GraphicOrder(
                    kind=GraphicKind.SCENE,
                    at=rat(sh.at + Fraction(1, 4)),
                    slots={
                        "component": "packshot",
                        "spec": json.dumps({"name": sh.entity}, ensure_ascii=False),
                        "images": (sh.image,),
                    },
                    variant="side",
                    duration=rat(sh.duration + Fraction(1, 2)),
                    request_id=f"showcase:{n}:{fold(sh.entity).replace(' ', '-')}",
                    priority=0.6,
                    zone="callout_left",
                    reason=f"showcase ({sh.entity}): {sh.reason}",
                )
            )
            continue
        variant = {"hero": "hero_fire" if sh.plate == "fire" else "hero", "logo": "glow"}.get(
            sh.mode, "focus" if sh.blur else "glow"
        )
        slots: dict[str, SlotValue] = {"image": sh.image}
        if sh.mode == "hero":
            slots["title"] = sh.entity[:32]
            # the card carries what is said about the product: its price and its place
            if (cents := _said_price(planned, sh.entity, sh.at)) is not None:
                slots["price"] = cents
            if (rank := _said_rank(planned, sh.at)) is not None:
                slots["rank"] = rank
        out.append(
            GraphicOrder(
                kind=GraphicKind.PRODUCT_STICKER,
                at=rat(sh.at + Fraction(1, 4)),
                slots=slots,
                variant=variant,
                emphasis=0 if sh.mode == "logo" else None,
                duration=rat(sh.duration),
                request_id=f"showcase:{n}:{fold(sh.entity).replace(' ', '-')}",
                priority=0.75 if sh.mode == "hero" else 0.6,
                zone="callout_left" if sh.mode in {"side", "logo"} and not sh.blur else "",
                reason=f"showcase ({sh.entity}): {sh.reason}",
            )
        )
    if rapid:  # a Short: a named brand's logo slaps on as a sticker (not a corner bug)
        out += _logo_pops(sightings)
    notes = tuple(
        [f"{float(sh.at):7.1f}s {sh.mode:4} {sh.entity}: {sh.reason}" for sh in shows]
        + [f"{float(k.at):7.1f}s skip {k.entity}: {k.reason}" for k in skipped]
    )
    return tuple(out), notes


def _priced_heroes(
    placed: Sequence[GraphicOrder], shows: Sequence[GraphicOrder]
) -> list[GraphicOrder]:
    """A Short names a product with its price: the packshot that says it becomes the hero card
    (floating product, name letters, starburst price counting up), not a small sticker on the side.
    A hero card that already stands there keeps the place."""
    heroes = [fr(o.at) for o in shows if o.variant in {"hero", "hero_fire"}]
    out: list[GraphicOrder] = []
    for o in placed:
        spec = (
            json.loads(str(o.slots.get("spec") or "{}"))
            if o.slots.get("component") == "packshot"
            else {}
        )
        images = o.slots.get("images")
        digits = re.fullmatch(r"\s*(\d+)(?:,(\d{1,2}))?\s*€?\s*", str(spec.get("price", "")))
        if not (digits and images and not any(abs(fr(o.at) - h) < _CARRIED for h in heroes)):
            out.append(o)
            continue
        cents = int(digits[1]) * 100 + int((digits[2] or "0").ljust(2, "0"))
        out.append(
            GraphicOrder(
                kind=GraphicKind.PRODUCT_STICKER,
                at=o.at,
                slots={
                    "image": str(images[0]),  # type: ignore[index]
                    "title": str(spec.get("name", ""))[:32],
                    "price": cents,
                },
                variant="hero",
                duration=rat(max(Fraction(16, 5), fr(o.duration or rat(Fraction(3))))),
                request_id=o.request_id,
                priority=0.8,
                reason=f"{o.reason}: a named price is a hero card in a Short",
            )
        )
    return out


def _showcased(
    view: EditView,
    heard: Mapping[str, _Heard],
    orders: tuple[GraphicOrder, ...],
    pictures: Sequence[ShowPicture],
    *,
    fire_plate: bool,
    rapid: bool = False,
    patch: Sequence[Mapping[str, Any]] = (),
) -> tuple[GraphicOrder, ...]:
    shows, notes = showcase_orders(
        view, heard, orders, pictures, fire_plate=fire_plate, rapid=rapid
    )
    for note in notes:
        _log.info("Showcase decision", note=note)
    heroes = [
        (fr(o.at) - Fraction(1, 2), fr(o.at) + fr(o.duration or rat(Fraction(3))))
        for o in shows
        if o.variant in {"hero", "hero_fire"}
    ]
    carried = {(fold(str(o.slots.get("title", ""))), fr(o.at)) for o in shows if "price" in o.slots}
    placed = [
        o
        for o in _make_way(orders, heroes)
        if not (
            o.slots.get("component") == "packshot"
            and any(
                fold(str(json.loads(str(o.slots.get("spec") or "{}")).get("name", ""))) == name
                and abs(fr(o.at) - at) < _CARRIED
                for name, at in carried
            )
        )
    ]  # a hero card that shows the price replaces the packshot that said it
    if rapid:
        placed = _priced_heroes(placed, shows)
    core = apply_patch((*placed, *shows), patch) if patch else (*placed, *shows)
    wipes = _scene_wipes(core) if rapid else ()
    slams: tuple[GraphicOrder, ...] = ()
    if rapid:
        words = _timeline_words(heard)
        _log_motion_gaps(core, words, fr(view.duration))
        slams = _gap_slams(core, words, fr(view.duration))
    return (*core, *wipes, *slams, *_chapter_cuts(view, core))


#: A stretch of a Short with no graphic for this long is a gap the catalog did not fill (s).
_MOTION_GAP = Fraction(5, 2)


def _log_motion_gaps(
    planned: Sequence[GraphicOrder], words: Sequence[tuple[str, Fraction]], total: Fraction
) -> None:
    """Log every stretch of a Short that no graphic covers, with what is said in it: where the
    catalog has no part yet (or no rule picks one). Read these after a run: each is a new part or
    a new rule to build (docs/shorts-engine/new-scene-part.md)."""
    spans = sorted(
        (fr(o.at), fr(o.at) + (fr(o.duration) if o.duration is not None else Fraction(3)))
        for o in planned
        if o.kind is not GraphicKind.SCENE or o.slots.get("component") != "wipe_slab"
    )
    cursor = Fraction(0)
    for a, b in [*spans, (total, total)]:
        if a - cursor >= _MOTION_GAP:
            said = " ".join(w for w, t in words if cursor <= t < a)
            _log.info(
                "Motion gap",
                start=round(float(cursor), 1),
                end=round(float(a), 1),
                said=said[:140],
            )
        cursor = max(cursor, b)


_STOPWORDS = frozenset(
    "der die das den dem des ein eine einen einem und oder aber doch noch schon auch nur mal ist "  # noqa: SIM905
    "sind war hat habe haben wird werden mit von für auf aus bei nach über unter zum zur im am "
    "ich du er sie es wir ihr euch uns mir mich dir dich ja nein nicht kein so wie was wer wo "
    "dann denn dass als wenn weil jetzt hier da dort gibt gerade letztes".split()
)


#: Nouns that say nothing on their own: never a slam word.
_GENERIC = frozenset(
    "jahren jahre jahr mal stück leute sachen sache ding dinge zeit fakten euro".split()
)


def _punchline(inside: Sequence[tuple[str, Fraction]]) -> list[tuple[str, Fraction]]:
    """The slam words of a stretch: the best run of up to three telling words that stand right
    next to each other (a noun, written capitalised in German, counts double); words from
    different places are never glued together."""
    ok = [len(w) >= 4 and fold(w) not in _STOPWORDS and fold(w) not in _GENERIC for w, _ in inside]
    runs: list[list[int]] = []
    for i, good in enumerate(ok):
        if good:
            if runs and runs[-1][-1] == i - 1 and len(runs[-1]) < 3:
                runs[-1].append(i)
            else:
                runs.append([i])
    if not runs:
        return []

    def score(run: list[int]) -> int:
        return sum(len(inside[i][0]) * (2 if inside[i][0][0].isupper() else 1) for i in run)

    return [inside[i] for i in max(runs, key=score)]


#: A stretch of a Short with no graphic for this long is filled (s): something new every 1-2 s.
_FILL_GAP = Fraction(9, 5)
#: Slam words keep this far apart (s).
_FILL_SLAM_APART = Fraction(5)


def _gap_slams(
    planned: Sequence[GraphicOrder], words: Sequence[tuple[str, Fraction]], total: Fraction
) -> tuple[GraphicOrder, ...]:
    """A stretch of a Short with no graphic gets the sentence's punchline as a slam word (at most
    one per ``_FILL_SLAM_APART``): the most telling spoken words of the stretch, each on the moment
    it is said. Only what is said; a bare pause (no words) stays bare."""
    spans = sorted(
        (fr(o.at), fr(o.at) + (fr(o.duration) if o.duration is not None else Fraction(3)))
        for o in planned
        if o.kind is not GraphicKind.SCENE or o.slots.get("component") != "wipe_slab"
    )
    out: list[GraphicOrder] = []
    cursor = Fraction(0)
    last_slam = Fraction(-100)
    for a, b in [*spans, (total, total)]:
        if a - cursor >= _FILL_GAP:
            inside = [(w.strip(".,!?;:"), t) for w, t in words if cursor + Fraction(1, 5) <= t < a]
            tell = _punchline(inside)
            if tell and tell[0][1] - last_slam >= _FILL_SLAM_APART:
                start = tell[0][1] - Fraction(1, 5)
                last_slam = start
                out.append(
                    GraphicOrder(
                        kind=GraphicKind.SCENE,
                        at=rat(max(Fraction(0), start)),
                        slots={
                            "component": "keyword_slam",
                            "spec": json.dumps(
                                {
                                    "text": " ".join(w for w, _ in tell),
                                    "beats": [round(float(t - start), 2) for _, t in tell],
                                },
                                ensure_ascii=False,
                            ),
                        },
                        variant="band",
                        duration=rat(min(Fraction(12, 5), a - start)),
                        request_id=f"slam:{float(start):.1f}",
                        priority=0.5,
                        reason="a stretch with no graphic: the punchline of what is said as a slam",
                    )
                )
        cursor = max(cursor, b)
    return tuple(out)


#: A Short's scene change: a slab wipe covers the frame at the start of every full-screen scene.
_WIPE_LENGTH = Fraction(3, 5)
#: No second wipe this close to the last one (s).
_WIPE_APART = Fraction(3, 2)


def _scene_wipes(planned: Sequence[GraphicOrder]) -> tuple[GraphicOrder, ...]:
    """A wipe (``wipe_slab``) whose cover moment is the start of each full-screen scene or card, so
    the speaker never just jumps to a card; one per scene, never two within ``_WIPE_APART``."""
    starts = sorted(fr(o.at) for o in planned if _busy_of(o).full_frame)
    out: list[GraphicOrder] = []
    last = Fraction(-100)
    for s in starts:
        if s - last < _WIPE_APART:
            continue
        last = s
        at = max(Fraction(0), s - _WIPE_LENGTH / 2)
        out.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                at=rat(at),
                slots={
                    "component": "wipe_slab",
                    "spec": json.dumps({"cut": float(s - at), "direction": "right"}),
                },
                variant="overlay",
                duration=rat(_WIPE_LENGTH),
                request_id=f"wipe:{float(s):.2f}",
                priority=0.55,
                reason="scene change of a Short: a wipe covers the cut to the full-screen scene",
            )
        )
    return tuple(out)


#: Chapter transitions: at most this many, this far apart, this long (centred on the cut).
_CHAPTER_CUTS = 8
_CHAPTER_APART = Fraction(30)
_CUT_LENGTH = Fraction(7, 10)


def _chapter_cuts(view: EditView, planned: Sequence[GraphicOrder]) -> tuple[GraphicOrder, ...]:
    """A short push transition (an overlay that covers the frame at the cut and is transparent
    before and after) where the story moves to its next chapter; never over a full-screen card."""
    full = [_busy_of(o) for o in planned if _busy_of(o).full_frame]
    out: list[GraphicOrder] = []
    last = Fraction(-_CHAPTER_APART)
    for s in view.sections[1:]:
        cut = fr(s.timeline_start)
        if cut - last < _CHAPTER_APART or len(out) >= _CHAPTER_CUTS:
            continue
        if any(b.start - 1 <= cut <= b.end + 1 for b in full):
            continue
        last = cut
        out.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                at=rat(cut),
                slots={
                    "component": "trans_push",
                    "spec": json.dumps({"cut": float(_CUT_LENGTH / 2), "direction": "left"}),
                },
                variant="overlay",
                duration=rat(_CUT_LENGTH),
                request_id=f"chapter-cut:{s.section_id}",
                priority=0.5,
                reason=f"chapter change: {s.label}"[:120],
            )
        )
    return tuple(out)


#: A suggestion this close to an order of the same kind is the same graphic.
_SAME_MOMENT = Fraction(5, 2)


def _merged(
    owned: Sequence[GraphicOrder],
    suggested: Sequence[GraphicOrder],
    gap: Fraction = _SAME_MOMENT,
) -> tuple[GraphicOrder, ...]:
    """The owner's orders and the legacy planners' first; a suggestion only fills what they left
    (two scene parts clash only when they are the same part within ``gap``)."""
    kept = list(owned)

    def same(a: GraphicOrder, b: GraphicOrder) -> bool:
        if a.kind is not b.kind or abs(fr(a.at) - fr(b.at)) >= gap:
            return False
        scene = a.kind is GraphicKind.SCENE
        return not scene or a.slots.get("component") == b.slots.get("component")

    for o in suggested:
        if not any(same(k, o) for k in kept):
            kept.append(o)
    return tuple(kept)


def _short_spec(was: str, now: str, spec: Mapping[str, Any]) -> Mapping[str, Any]:
    """The spec of the part a Short draws instead (the same words, the other part's fields): a
    photo focus becomes a brochure page: the first region is the circled block, its label the red
    tag, the brand words the chip."""
    if (was, now) != ("photo_focus", "brochure_page"):
        return spec
    regions = spec.get("regions") or [{"x": 0.05, "y": 0.05, "w": 0.9, "h": 0.9}]
    r = regions[0]
    hl = [r["x"], r["y"], r["w"], r["h"]]
    out: dict[str, Any] = {"hl": hl, "beats": spec.get("beats", [])[:1]}
    if r.get("label"):
        out["label"] = str(r["label"])
    if spec.get("chip"):
        out["chip"] = str(spec["chip"])
    return out


def _clip_credit_orders(
    view: EditView, clip_credits: Sequence[tuple[str, str]]
) -> tuple[GraphicOrder, ...]:
    """A small "Video: <creator>" chip while a third-party clip plays (its creator is named,
    the source is never hidden)."""
    named = dict(clip_credits)
    out: list[GraphicOrder] = []
    for n, c in enumerate(view.picture()):
        creator = named.get(c.asset_id)
        if not creator:
            continue
        start, end = fr(c.timeline_start), fr(c.timeline_end)
        hold = min(end - start, Fraction(7, 2))
        if hold < Fraction(1):
            continue
        out.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                at=rat(start + Fraction(3, 10)),
                slots={
                    "component": "credit_tag",
                    "spec": json.dumps({"text": f"Video: {creator}"}, ensure_ascii=False),
                },
                variant="overlay",
                duration=rat(hold),
                request_id=f"credit:{n}:{c.asset_id[:8]}",
                priority=0.9,
                reason=f"third-party clip: its creator ({creator}) is named while it plays",
            )
        )
    return tuple(out)


def opportunity_scenes(
    heard: Mapping[str, _Heard],
    suggester: OpportunitySuggester | None,
    script_text: str,
    *,
    sponsored: bool,
    pictures: Mapping[str, str],
    footage: tuple[tuple[float, float], ...] = (),
    stills: Sequence["StillPicture"] = (),
    profile: str = "",
    brief_notes: str = "",
) -> tuple[GraphicOrder, ...]:
    """The Opportunity Engine's scene parts for the words of this edit (data-filled from the
    script's verified facts), as ``scene`` orders. Without a script the take is the script
    (``speech_brief``: what is said, the prices said for the pictured products). Empty without a
    suggester."""
    if suggester is None:
        return ()
    words = _timeline_words(heard)
    if len(words) < 2:
        return ()
    timed = join_split_numbers(
        tuple(
            TimedWord(w, float(t), float(words[i + 1][1]) if i + 1 < len(words) else float(t) + 0.3)
            for i, (w, t) in enumerate(words)
        )
    )
    # the take's own brief, plus what the owner names for it but a take does not carry (the
    # discount code, the shop address): a script of the owner's replaces both
    script_text = script_text or (speech_brief(timed, tuple(pictures)) + brief_notes)
    result = suggester.suggest(
        SuggestCommand(
            "edit",
            timed,
            script_text=script_text,
            sponsored=sponsored,
            pictures=tuple(pictures),
            footage=footage,
            beats=True,
            stills=tuple(StillIn(s.key, s.name, s.texts, s.credit) for s in stills),
            profile=profile,
        )
    )
    pictures = {**pictures, **{s.key: s.image for s in stills}}
    out: list[GraphicOrder] = []
    for n, c in enumerate(result.scenes):
        images = tuple(pictures[p] for p in c.products if p in pictures)
        if len(images) != len(c.products):
            continue  # a part that draws a picture we do not have is not drawn
        # a Short draws a quiet part with the loud look of the same spec (date chip -> flip)
        component = SHORTS_LOOK.get(c.component, c.component) if profile else c.component
        # the part's own stage (a full-screen part drawn as "side" is dropped by the graphics engine)
        stage = SCENE_PARTS[component].stage.value if component in SCENE_PARTS else c.stage
        spec = _short_spec(c.component, component, c.spec)
        slots: dict[str, SlotValue] = {
            "component": component,
            "spec": json.dumps(spec, ensure_ascii=False, sort_keys=True),
        }
        if images:
            slots["images"] = images
        out.append(
            GraphicOrder(
                kind=GraphicKind.SCENE,
                at=rat(Fraction(str(c.at))),
                slots=slots,
                variant=stage,
                duration=rat(Fraction(str(round(c.duration, 3)))),
                request_id=f"scene:{n}:{component}:{c.opportunity_id or 'detector'}",
                priority=round(min(0.95, c.priority), 3),
                zone="callout_left" if c.side == "left" and stage == "side" else "",
                reason=c.reason,
            )
        )
    return tuple(out)


#: What a stock clip's emotion sounds like where it cuts in (a sound library category).
EMOTION_SOUNDS: dict[str, str] = {
    "shock": "record_scratch",
    "no": "fail_buzzer",
    "yes": "correct_success",
    "laugh": "laugh",
    "fail": "comedy",
    "cheer": "crowd_cheer_applause",
}


def emotion_sounds(
    view: EditView, emotions: Sequence[tuple[str, str]]
) -> tuple[SyncEvent, ...]:
    """The sound of the emotion a stock clip shows (``--cover-clip ...|emotion``), at the moment
    the clip cuts in: a shock gets a record scratch, a shaken head a buzzer, a thumbs up a ding."""
    named = dict(emotions)
    out: list[SyncEvent] = []
    for n, c in enumerate(view.picture()):
        category = EMOTION_SOUNDS.get(named.get(c.asset_id, ""))
        if category is None or c.layer < 1:
            continue
        out.append(
            SyncEvent(
                event_id=f"emotion:{n}:{category}",
                source=EventSource.EDIT,
                kind=f"direction_{category}",
                timeline_at=rat(fr(c.timeline_start)),
                strength=0.9,
            )
        )
    return tuple(out)


def opening_sounds(view: EditView) -> tuple[SyncEvent, ...]:
    """A Short opens with a hit on its first frame (the sound of the cut that starts it)."""
    return (
        SyncEvent(
            event_id="opening:hit",
            source=EventSource.EDIT,
            kind="opening_hit",
            timeline_at=rat(Fraction(1, 8)),
            strength=0.9,
        ),
    )


def direction_sounds(
    view: EditView,
    transcript: Transcripts,
    suggester: OpportunitySuggester | None,
    script_text: str,
    *,
    sponsored: bool,
) -> tuple[SyncEvent, ...]:
    """Sounds the script's stage directions ask for, at their moment in this edit ("[Record-
    Scratch, Schnitt ins Studio]" -> a record scratch where the take reaches it)."""
    if suggester is None or not script_text:
        return ()
    words = _timeline_words(section_words(view, transcript))
    if len(words) < 2:
        return ()
    timed = tuple(
        TimedWord(w, float(t), float(words[i + 1][1]) if i + 1 < len(words) else float(t) + 0.3)
        for i, (w, t) in enumerate(words)
    )
    result = suggester.suggest(
        SuggestCommand("edit", timed, script_text=script_text, sponsored=sponsored)
    )
    return tuple(
        SyncEvent(
            event_id=f"direction:{n}:{category}",
            source=EventSource.EDIT,
            kind=f"direction_{category}",
            timeline_at=rat(Fraction(str(at))),
            strength=0.9,
        )
        for n, (at, category) in enumerate(result.sounds)
    )


def opportunity_orders(
    heard: Mapping[str, _Heard],
    suggester: OpportunitySuggester | None,
    script_text: str,
    *,
    sponsored: bool,
) -> tuple[GraphicOrder, ...]:
    """The Opportunity Engine's graphics for the words of this edit, as orders. Needs the owner's
    whole script (the number truth): without it nothing is suggested, never a guess."""
    if suggester is None or not script_text:
        return ()
    words = _timeline_words(heard)
    if len(words) < 2:
        return ()
    timed = tuple(
        TimedWord(w, float(t), float(words[i + 1][1]) if i + 1 < len(words) else float(t) + 0.3)
        for i, (w, t) in enumerate(words)
    )
    result = suggester.suggest(
        SuggestCommand("edit", timed, script_text=script_text, sponsored=sponsored)
    )
    orders = (_order(g, n) for n, g in enumerate(result.suggestions.graphics))
    return tuple(o for o in orders if o is not None)


def _order(g: GraphicSuggestion, n: int) -> GraphicOrder | None:
    slots: dict[str, SlotValue]
    sl = g.slots
    if g.kind == "chart" and "value" in sl:
        slots = {"title": sl.get("title", ""), "values": ((sl.get("title", ""), sl["value"]),)}
    elif g.kind == "rank_card" and sl.get("rank", "").isdigit():
        slots = {"rank": int(sl["rank"])}
    elif g.kind == "url_card" and "url" in sl:
        slots = {"url": sl["url"]}
    elif g.kind == "deadline_chip" and "date" in sl:
        slots = {"label": "NUR BIS", "date": sl["date"]}
    elif g.kind == "price_tag" and sl.get("price", "").isdigit():
        slots = {
            "price": int(sl["price"]),
            "product": sl.get("product", ""),
            "label": sl.get("label", ""),
        }
    elif g.kind == "callout" and "text" in sl:
        slots = {"text": sl["text"], "label": sl.get("label", "")}
    else:
        return None
    return GraphicOrder(
        kind=GraphicKind(g.kind),
        at=rat(Fraction(str(g.at)) + Fraction(3, 25)),
        slots=slots,
        variant=g.variant,
        duration=rat(Fraction(str(g.duration))) if g.duration > 0 else None,
        request_id=f"opp:{n}:{g.request_id}",
        priority=0.7,
        reason=g.reason or "the opportunity plan",
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class GraphicWish:
    """A graphic the owner's brief asks for over named speech: fully in (``offset`` s after)
    when the ``occurrence``-th time ``say`` is spoken in the edit."""

    kind: str
    say: str
    slots: tuple[tuple[str, SlotValue], ...] = ()
    variant: str = ""
    occurrence: int = 1
    offset: float = 0.0
    duration: float | None = None
    zone: str = ""
    #: 0 small .. 2 large (``None``: the preset's default).
    emphasis: int | None = None
    #: Why it is asked for (the automatic brief names its rule); "" = the owner's brief.
    reason: str = ""


def _timeline_words(heard: Mapping[str, _Heard]) -> list[tuple[str, Fraction]]:
    return sorted((w for words in heard.values() for w in words), key=lambda w: w[1])


def _bare_word(text: str) -> str:
    return re.sub(r"\W+", "", text.casefold())


#: A figure is said within this long of where its request was placed (before, after).
_SAID_BEFORE = Fraction(3)
_SAID_AFTER = Fraction(40)


def _said_at(
    words: Sequence[tuple[str, Fraction]], concept: str, near: Rational | None
) -> Rational | None:
    """When the figure a request names is spoken: the time of its number in the first part of
    ``concept`` ("Brenndauer von 140 Sekunden" -> when "140" is said), the occurrence closest after
    the request's own time. ``None`` when the words do not carry it (the request time stays)."""
    phrase = [b for b in (_bare_word(w) for w in concept.split(", ")[0].split()) if b]
    if not phrase or near is None or not any(ch.isdigit() for b in phrase for ch in b):
        return None
    bare = [_bare_word(w) for w, _ in words]
    anchor = next(i for i, b in enumerate(phrase) if any(ch.isdigit() for ch in b))
    at = fr(near)
    hits = [
        words[i + anchor][1]
        for i in range(len(bare) - len(phrase) + 1)
        if bare[i : i + len(phrase)] == phrase
        and at - _SAID_BEFORE <= words[i + anchor][1] <= at + _SAID_AFTER
    ]
    return rat(min(hits, key=lambda t: abs(t - at))) if hits else None


def wished(heard: Mapping[str, _Heard], wishes: Sequence[GraphicWish]) -> tuple[GraphicOrder, ...]:
    """Each wish at the time its phrase is spoken (a phrase that is not in the edit is skipped:
    that speech was cut)."""
    words = _timeline_words(heard)
    bare = [_bare_word(w) for w, _ in words]
    out: list[GraphicOrder] = []
    for n, wish in enumerate(wishes):
        phrase = [b for b in (_bare_word(w) for w in wish.say.split()) if b]
        hits = [
            i
            for i in range(len(bare) - len(phrase) + 1)
            if phrase and bare[i : i + len(phrase)] == phrase
        ]
        if len(hits) < wish.occurrence:
            continue
        at = words[hits[wish.occurrence - 1]][1] + Fraction(str(wish.offset))
        out.append(
            GraphicOrder(
                kind=GraphicKind(wish.kind),
                at=rat(max(Fraction(0), at)),
                slots=dict(wish.slots),
                variant=wish.variant,
                emphasis=wish.emphasis,
                duration=None if wish.duration is None else rat(Fraction(str(wish.duration))),
                request_id=f"wish:{n}:{wish.kind}",
                zone=wish.zone,
                priority=0.8,
                reason=wish.reason or f"the brief asks for it over '{wish.say}'",
            )
        )
    return tuple(out)


#: A product's full-screen intro (its name, picture and place) when it is first named, then its
#: data card (the facts of the brief's table) once its price is said.
_INTRO = (GraphicKind.RANK_CARD, "intro")
_INTRO_SECONDS = Fraction(13, 5)
_SHOWCASE_SECONDS = Fraction(5)
#: The facts a data card shows, in this order, under these labels (table headers vary).
_CARD_FACTS = (
    ("schuss", "Schuss"),
    ("effekthöhe", "Höhe"),
    ("höhe", "Höhe"),
    ("brenndauer", "Brenndauer"),
    ("effektmenge", "Effektmenge"),
)
_PRICE = re.compile(r"(\d{1,3}(?:\.\d{3})*),(\d{2})")
_RANK = re.compile(r"^(\d+)\s*/\s*(\d+)$")


def card_orders(
    heard: Mapping[str, _Heard],
    cards: Sequence[tuple[str, str, tuple[tuple[str, str], ...]]],
    products: Sequence[ProductFacts],
) -> tuple[GraphicOrder, ...]:
    """Every product the brief names (name, prepared cut-out, its table facts) gets the same two
    full-screen cards: an intro where it is first named, a data card where its price is said (or
    right after the intro)."""
    words = _timeline_words(heard)
    bare = [_bare_word(w) for w, _ in words]
    out: list[GraphicOrder] = []
    for n, (name, cutout, facts) in enumerate(cards):
        phrase = [b for b in (_bare_word(w) for w in name.split()) if b]
        at = next(
            (
                words[i][1]
                for i in range(len(bare) - len(phrase) + 1)
                if phrase and bare[i : i + len(phrase)] == phrase
            ),
            None,
        )
        if at is None:
            continue  # never named in the edit
        table = {label.casefold(): value for label, value in facts}
        place = next((m for v in table.values() if (m := _RANK.match(v))), None)
        rank = int(place.group(1)) if place else n + 1
        label = f"BATTERIE {place.group(0).replace(' ', '')}" if place else f"NR. {rank}"
        price = next(
            (
                int(m.group(1).replace(".", "")) * 100 + int(m.group(2))
                for key, v in table.items()
                if key.startswith("preis") and (m := _PRICE.search(v))
            ),
            None,
        )
        spoken = next((p for p in products if p.name == name and p.timeline_at is not None), None)
        if price is None and spoken is not None:
            price = spoken.price_cents
        intro: dict[str, SlotValue] = {
            "rank": rank,
            "label": label,
            "product": name,
            "image": cutout,
        }
        if price is not None:
            intro["price"] = price
        out.append(
            GraphicOrder(
                kind=_INTRO[0],
                at=rat(at),
                slots=intro,
                variant=_INTRO[1],
                duration=rat(_INTRO_SECONDS),
                request_id=f"card:{n}:intro",
                priority=0.9,
                reason=f"{name} is introduced",
            )
        )
        rows: list[tuple[str, str]] = []
        for key, fact in _CARD_FACTS:
            value = table.get(key, "").replace("ca.", "").strip().strip('"„“')
            if value and len(value) <= 12 and all(fact != have for have, _ in rows):
                rows.append((fact, value))
        if len(rows) < 2:
            continue
        show = at + _INTRO_SECONDS + Fraction(4, 5)
        if spoken is not None and spoken.timeline_at is not None:
            show = max(show, fr(spoken.timeline_at))
        slots: dict[str, SlotValue] = {
            "product": name,
            "label": label,
            "facts": tuple(rows[:4]),
            "image": cutout,
        }
        if price is not None:
            slots["price"] = price
        out.append(
            GraphicOrder(
                kind=GraphicKind.SPEC_CARD,
                at=rat(show),
                slots=slots,
                variant="showcase",
                duration=rat(_SHOWCASE_SECONDS),
                request_id=f"card:{n}:data",
                priority=0.9,
                reason=f"the facts of {name}",
            )
        )
    return tuple(out)


_DOMAIN = re.compile(r"^[a-z0-9-]+\.(de|com|net|org|eu|at|ch)$")
_JOINERS = {"slash": "/", "schrägstrich": "/", "minus": "-", "bindestrich": "-", "punkt": "."}


def _known_urls(orders: Sequence[GraphicOrder], known: Sequence[str]) -> tuple[GraphicOrder, ...]:
    """Every address a graphic shows, in the spelling of the known address with the same letters
    (whoever composed it: a URL card, a typed search, an address bar)."""
    if not known:
        return tuple(orders)

    def walk(value: object) -> object:
        if isinstance(value, dict):
            return {
                k: _written_as_known(v, known)
                if k in ("url", "query") and isinstance(v, str)
                else walk(v)
                for k, v in value.items()
            }
        return [walk(v) for v in value] if isinstance(value, list) else value

    out: list[GraphicOrder] = []
    for o in orders:
        slots = dict(o.slots)
        if o.kind is GraphicKind.URL_CARD and isinstance(slots.get("url"), str):
            slots["url"] = _written_as_known(str(slots["url"]), known)
        elif o.kind is GraphicKind.SCENE and isinstance(slots.get("spec"), str):
            try:
                spec = json.loads(str(slots["spec"]))
            except ValueError:
                spec = None
            if isinstance(spec, dict):
                slots["spec"] = json.dumps(walk(spec), ensure_ascii=False, sort_keys=True)
        out.append(dataclasses.replace(o, slots=slots))
    return tuple(out)


def _written_as_known(url: str, known: Sequence[str]) -> str:
    """``url`` in the spelling of the known address with the same letters, else unchanged."""

    def squash(text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", text.casefold())

    host, slash, rest = url.partition("/")
    for k in known:
        k_host = (
            k.strip().casefold().removeprefix("https://").removeprefix("www.").partition("/")[0]
        )
        if k_host and squash(k_host) == squash(host):
            return k_host + slash + rest
    return url


def spoken_urls(heard: Mapping[str, _Heard], known: Sequence[str] = ()) -> tuple[GraphicOrder, ...]:
    """An address read out ("lidl.de slash feuerwerk minus vorbestellung") is typed in on a
    URL card while it is said. A recogniser spells a name its own way ("pyro-team-store.de"): an
    address whose letters and digits are those of a ``known`` one is shown as that one is written
    ("pyroteam-store.de")."""
    words = _timeline_words(heard)
    out: list[GraphicOrder] = []
    i = 0
    while i < len(words):
        token = words[i][0].casefold().strip(".,!?;:")
        if not _DOMAIN.match(token):
            i += 1
            continue
        url, j = token, i + 1
        if "/" in words[i][0]:
            url = words[i][0].casefold().strip(".,!?;:")
        while j + 1 < len(words) and words[j][0].casefold().strip(".,!?;:") in _JOINERS:
            url += _JOINERS[words[j][0].casefold().strip(".,!?;:")]
            url += words[j + 1][0].casefold().strip(".,!?;:")
            j += 2
        url = _written_as_known(url, known)
        if url != token or "/" in url:
            out.append(
                GraphicOrder(
                    kind=GraphicKind.URL_CARD,
                    at=rat(words[i][1]),
                    slots={"url": url},
                    variant="typing",
                    emphasis=2,
                    request_id=f"url:{len(out)}",
                    priority=0.9,
                    reason=f"the address {url} is read out",
                )
            )
        i = j
    return tuple(out)


# --- caption_engine ---------------------------------------------------------------------------
def caption_timeline(view: EditView, *, width: int, height: int) -> CaptionTimeline:
    """Every placement; its sound is captioned only where the edit plays it (the audio track,
    else the main picture), so a picture and its linked sound clip are never captioned twice."""
    heard = _sound_ids(view)
    return CaptionTimeline(
        edit=_edit(view, CaptionEditRef),
        project_id=view.project_id,
        frame_rate=view.frame_rate,
        width=width,
        height=height,
        clips=tuple(
            CaptionClip(
                clip_id=c.clip_id,
                asset_id=c.asset_id,
                source_start=c.source_start,
                source_end=c.source_end,
                timeline_start=c.timeline_start,
                picture=c.picture,
                audio=c.clip_id in heard,
                section_id=c.section_id,
                beat_function=c.beat_function,
            )
            for c in view.clips
        ),
        story_format=view.story_format,
        frame_rate_assumed=view.frame_rate_assumed,
    )


# --- transition_engine ------------------------------------------------------------------------
def transition_sequence(view: EditView, graphics: GraphicsPlan | None = None) -> TransitionSequence:
    """The picture clips (ids = placement ids, as continuity's), sections, TRANSITION requests,
    J/L bridges, and the brand bookends the graphics plan places (end screen, membership plug)."""
    return TransitionSequence(
        edit=_edit(view, TransitionEditRef),
        project_id=view.project_id,
        frame_rate=view.frame_rate,
        clips=tuple(
            TransitionClip(
                clip_id=c.clip_id,
                asset_id=c.asset_id,
                source_start=c.source_start,
                source_end=c.source_end,
                timeline_start=c.timeline_start,
                layer=c.layer,
                section_id=c.section_id,
                beat_id=c.beat_id,
                beat_function=c.beat_function,
            )
            for c in view.picture()
        ),
        sections=tuple(
            SectionMark(section_id=s.section_id, order=s.order, label=s.label, purpose=s.purpose)
            for s in view.sections
        ),
        requests=tuple(
            TransitionRequest(
                request_id=e.request_id,
                timeline_at=e.timeline_at,
                section_id=e.section_id,
                priority=e.priority,
                reason=e.reason,
                decision_id=e.decision_id,
            )
            for e in view.effects_of("transition")
        ),
        bridges=tuple(
            AudioBridgeMark(
                bridge_id=b.bridge_id,
                kind=b.kind,
                audio_changes_at=b.audio_at,
                picture_changes_at=b.picture_at,
            )
            for b in view.bridges
        ),
        bookends=_bookends(graphics),
        format=view.story_format,
        frame_rate_assumed=view.frame_rate_assumed,
    )


def _bookends(graphics: GraphicsPlan | None) -> tuple[Bookend, ...]:
    kinds = {
        GraphicKind.END_SCREEN: BookendKind.END_SCREEN,
        GraphicKind.MEMBERSHIP_PLUG: BookendKind.MEMBERSHIP_PLUG,
    }
    if graphics is None:
        return ()
    found = [
        Bookend(kind=kinds[g.request.kind], timeline_at=g.request.timing.timeline_start)
        for g in graphics.graphics
        if g.request.kind in kinds
        and g.status in _PLANNED
        and g.request.timing.timeline_start is not None
    ]
    return tuple(sorted(found, key=lambda b: fr(b.timeline_at)))


# --- vfx_engine -------------------------------------------------------------------------------
def vfx_shots(
    view: EditView,
    *,
    width: int,
    height: int,
    transcript: Transcripts = None,
) -> VfxShots:
    """The picture clips with the speech they carry (so retiming never breaks lip sync), and the
    REFRAME (emphasis) and MUSIC_CUE (reveal) requests."""
    return VfxShots(
        edit=_edit(view, VfxEditRef),
        project_id=view.project_id,
        frame_rate=view.frame_rate,
        output_width=width,
        output_height=height,
        clips=tuple(
            VfxClip(
                clip_id=c.clip_id,
                asset_id=c.asset_id,
                source_start=c.source_start,
                source_end=c.source_end,
                timeline_start=c.timeline_start,
                layer=c.layer,
                section_id=c.section_id,
                beat_id=c.beat_id,
                audio=VfxClipAudio(c.audio),
                speech=_speech(c, _by_asset(view, transcript).get(c.asset_id)),
            )
            for c in view.picture()
        ),
        requests=tuple(
            VfxRequest(
                request_id=e.request_id,
                kind=_VFX_REQUESTS[e.kind],
                timeline_at=e.timeline_at,
                duration=e.duration,
                priority=e.priority,
                reason=e.reason,
                section_id=e.section_id,
                decision_id=e.decision_id,
            )
            for e in view.effects_of(*_VFX_REQUESTS)
        ),
        format=view.story_format,
        frame_rate_assumed=view.frame_rate_assumed,
    )


def _speech(clip: ViewClip, transcript: AudioIntelligenceTimeline | None) -> tuple[SourceSpan, ...]:
    """Transcript segments (of the clip's own recording) inside its source range (clamped)."""
    if transcript is None:
        return ()
    low, high = fr(clip.source_start), fr(clip.source_end)
    spans = []
    for segment in transcript.segments_between(float(low), float(high)):
        start, end = max(low, seconds(segment.start)), min(high, seconds(segment.end))
        if end > start:
            spans.append(SourceSpan(source_start=rat(start), source_end=rat(end)))
    return tuple(spans)


# --- music_and_sound_design -------------------------------------------------------------------
def soundtrack_timeline(
    view: EditView, events: tuple[SyncEvent, ...] = (), appended_until: Rational | None = None
) -> SoundtrackTimeline:
    """The clips whose sound the edit plays, sections, J/L bridges, every sync event and the end
    of the end screen appended after the content (graphics' ``timeline_end_with_bookends``).
    Speech, loud original moments and pacing cues are left empty on purpose: the planner reads
    them from the stored analyses (handed in memory by the task) and maps them through these
    clips."""
    return SoundtrackTimeline(
        edit=_edit(view, SoundEditRef),
        project_id=view.project_id,
        frame_rate=view.frame_rate,
        frame_rate_assumed=view.frame_rate_assumed,
        clips=tuple(
            TimelineClip(
                clip_id=c.clip_id,
                asset_id=c.asset_id,
                source_start=c.source_start,
                source_end=c.source_end,
                timeline_start=c.timeline_start,
                audio=ClipAudio(c.audio),
                section_id=c.section_id,
                layer=c.layer,
                bookend=c.bookend,
            )
            for c in view.sound()
        ),
        sections=tuple(
            TimelineSection(
                section_id=s.section_id,
                timeline_start=s.timeline_start,
                timeline_end=s.timeline_end,
                label=s.label,
                beat_functions=s.beat_functions,
            )
            for s in view.sections
        ),
        bridges=tuple(
            AudioBridge(
                bridge_id=b.bridge_id,
                kind=BridgeKind(b.kind),
                timeline_audio_at=b.audio_at,
                timeline_picture_at=b.picture_at,
            )
            for b in view.bridges
        ),
        events=events,
        story_format=view.story_format,
        appended_until=appended_until,
    )


def sync_events(
    view: EditView,
    *,
    graphics: GraphicsPlan | None = None,
    transitions: TransitionPlan | None = None,
    captions: CaptionPlan | None = None,
    extra: Sequence[SyncEvent] = (),
) -> tuple[SyncEvent, ...]:
    """Every visual moment of the other Layer 4 plans (and the edit's own cue requests) in music's
    event vocabulary, in timeline order. Music decides which ones get a sound (with restraint)."""
    found: list[SyncEvent] = [
        SyncEvent(
            event_id=e.request_id,
            source=EventSource.EDIT,
            kind=_EDIT_SOUND_EVENTS[e.kind],
            timeline_at=e.timeline_at,
            strength=e.priority,
        )
        for e in view.effects_of(*_EDIT_SOUND_EVENTS)
    ]
    found.extend(extra)
    if graphics is not None:
        found.extend(_graphic_events(graphics))
    if transitions is not None:
        found.extend(
            SyncEvent(
                event_id=t.transition_id,
                source=EventSource.TRANSITION,
                kind=t.kind.value,
                timeline_at=t.timeline_at,
                strength=t.strength,
            )
            for t in transitions.events
        )
    if captions is not None:
        found.extend(_caption_events(captions))
    return tuple(sorted(found, key=lambda e: (fr(e.timeline_at), e.event_id)))


def _graphic_events(plan: GraphicsPlan) -> Iterable[SyncEvent]:
    """Unified visual-to-audio event emission for graphics: synchronized entrances, clamped
    peaks, product card landings, price starbursts, emphasis beats, and subtle fast exits."""
    items = {g.graphic_id: g for g in plan.graphics if g.status in _PLANNED}
    starts = {e.graphic_id: e.timeline_at for e in plan.events if e.kind is EventKind.ENTER_START}
    exits = {e.graphic_id: e.timeline_at for e in plan.events if e.kind is EventKind.EXIT_START}
    for index, event in enumerate(plan.events):
        item = items.get(event.graphic_id)
        if item is None or event.timeline_at is None:
            continue
        start = starts.get(event.graphic_id)
        frames = getattr(item, "frames", None)
        timing = getattr(item.request, "timing", None)
        dur_rat = (
            frames.duration
            if frames is not None and getattr(frames, "duration", None) is not None
            else (
                timing.local_duration
                if timing is not None and getattr(timing, "local_duration", None) is not None
                else None
            )
        )
        item_dur = fr(dur_rat) if dur_rat is not None else Fraction(0)
        kind: str | None = None
        is_mandatory = False
        mix_profile = ""
        ctx_label = getattr(item.request.content, "headline", "") or item.request.kind.value
        if event.kind is EventKind.EMPHASIS:
            kind = "highlight"
            mix_profile = "UI_CLICK"
        elif event.kind is EventKind.EXIT_START:
            # Fast card/panel exits earn a very subtle reverse/exit whoosh
            req = item.request
            part = req.content.headline if req.kind is GraphicKind.SCENE else ""
            if (
                req.kind in _EXIT_SOUND_KINDS
                or (req.kind is GraphicKind.SCENE and part not in _SILENT_EXIT_PARTS)
            ) and item_dur >= Fraction(3, 5):
                exit_motion = item.animation.motion.exit if item.animation else ""
                if exit_motion in {"pop_out", "slide_out", "wipe_out", "zoom_out", "fade_out"}:
                    kind = (
                        "wipe_out" if exit_motion in {"wipe_out", "slide_out"} else "graphic_exit"
                    )
                    mix_profile = "SUBTLE_TRANSITION"
                    is_mandatory = False
        elif event.kind is EventKind.ENTER_PEAK:
            request = item.request
            is_mandatory = True
            if request.kind is GraphicKind.CHART and request.content.chart is ChartKind.COUNTER:
                kind = "counter"
                mix_profile = "UI_CLICK"
            elif request.kind is GraphicKind.SCENE:
                part = request.content.headline
                # Check explicit _SCENE_SOUNDS FIRST before falling back to "showcase"
                # (fixes dead-code bug on Shorts Stage.FULL parts like calendar_flip).
                if part in _SCENE_SOUNDS:
                    kind = _SCENE_SOUNDS[part]
                elif request.content.variant == "full":
                    kind = "showcase"
                else:
                    kind = "fly_in"
                if kind is None:
                    continue
                begun = starts.get(event.graphic_id)
                if begun is not None:
                    # Match scene_kit.js: inAt = max(0, imp - 0.42), imp clamped to 45% of duration
                    raw_imp = fr(event.timeline_at) - fr(begun)
                    clamped_imp = (
                        min(raw_imp, item_dur * Fraction(9, 20)) if item_dur > 0 else raw_imp
                    )
                    in_at = fr(begun) + max(Fraction(0), clamped_imp - Fraction(42, 100))
                    # a recap's cues are timed from its start, every other part's from its entry
                    origin = fr(begun) if part == "part_recap" else in_at
                    for offset, follow in _follow_ups(part, request.content.scene):
                        yield SyncEvent(
                            event_id=f"{event.graphic_id}:{follow}:{index}",
                            source=EventSource.GRAPHICS,
                            kind=follow,
                            timeline_at=rat(origin + offset),
                            strength=max(event.strength, item.request.priority),
                            is_mandatory=True,
                            context_text=f"{part}:{follow}",
                        )
            else:
                entry = item.animation.motion.entry if item.animation else ""
                kind = _GRAPHIC_REVEALS.get(request.kind) or _ENTRY_EVENTS.get(entry, entry)
                if request.content.variant in ("showcase", "gallery"):
                    kind = "showcase"
        if kind:
            at = event.timeline_at
            # Match skins.py / kit.js / scene_kit.js impact clamping (at most 45% of duration)
            if event.kind is EventKind.ENTER_PEAK and start is not None and item_dur > 0:
                span = fr(at) - fr(start)
                max_imp = max(Fraction(12, 100), item_dur * Fraction(9, 20))
                clamped_span = min(span, max_imp)
                if kind in _APPEARS:
                    at = rat(
                        fr(start) + clamped_span * Fraction(_APPEARS[kind]).limit_denominator(100)
                    )
                else:
                    at = rat(fr(start) + clamped_span)
            elif event.kind is EventKind.ENTER_PEAK and start is not None and kind in _APPEARS:
                span = fr(at) - fr(start)
                at = rat(fr(start) + span * Fraction(_APPEARS[kind]).limit_denominator(100))

            if (
                event.kind is EventKind.ENTER_PEAK
                and item.request.kind is GraphicKind.PRODUCT_STICKER
                and item.request.content.variant in ("hero", "hero_fire")
            ):
                # Clamped visual landing timestamp matching product_sticker.js (`S = T.imp`)
                land_at = (
                    fr(start)
                    + min(
                        fr(event.timeline_at) - fr(start),
                        max(Fraction(12, 100), item_dur * Fraction(9, 20)),
                    )
                    if start is not None and item_dur > 0
                    else fr(event.timeline_at)
                )
                yield SyncEvent(
                    event_id=f"{event.graphic_id}:land:{index}",
                    source=EventSource.GRAPHICS,
                    kind="drop",
                    timeline_at=rat(land_at),
                    strength=0.8,
                    is_mandatory=True,
                    mix_profile="SOFT_IMPACT",
                    context_text=f"product_card_land:{ctx_label}",
                )
                if item.request.content.price_cents is not None:
                    # Match product_sticker.js:74 clamp: min(S + 1.1, max(S + 0.4, exitAt - 1.0))
                    exit_ref = exits.get(event.graphic_id)
                    exit_at = (
                        fr(exit_ref)
                        if exit_ref is not None
                        else (
                            fr(start) + item_dur - Fraction(2, 5)
                            if start is not None and item_dur > 0
                            else land_at + _PRICE_AFTER_CARD + Fraction(1)
                        )
                    )
                    starburst = min(
                        land_at + _PRICE_AFTER_CARD,
                        max(land_at + Fraction(2, 5), exit_at - Fraction(1)),
                    )
                    yield SyncEvent(
                        event_id=f"{event.graphic_id}:price:{index}",
                        source=EventSource.GRAPHICS,
                        kind="price_reveal",
                        timeline_at=rat(max(Fraction(0), starburst)),
                        strength=1.0,
                        is_mandatory=True,
                        mix_profile="MEDIUM_ACCENT",
                        context_text=f"price:{ctx_label}",
                    )
            reveal = event.kind is EventKind.ENTER_PEAK and (
                kind in _GRAPHIC_REVEALS.values()
                or kind == "showcase"
                or item.request.kind is GraphicKind.SCENE
            )
            yield SyncEvent(
                event_id=f"{event.graphic_id}:{event.kind.value}:{index}",
                source=EventSource.GRAPHICS,
                kind=kind,
                timeline_at=at,
                strength=max(event.strength, _REVEAL_STRENGTH)
                if reveal
                else max(event.strength, item.request.priority)
                if event.kind is EventKind.ENTER_PEAK
                else event.strength,
                duration=dur_rat,
                is_mandatory=is_mandatory,
                mix_profile=mix_profile,
                context_text=ctx_label,
            )


def _caption_events(plan: CaptionPlan) -> Iterable[SyncEvent]:
    """Emphasised words (``keyword``) and ultra-subtle emoji pops synchronized to visual arrival."""
    for segment in plan.segments:
        if segment.render.status not in _SHOWN:
            continue
        for word in segment.words:
            strength = _EMPHASIS_STRENGTH.get(word.emphasis)
            if strength is not None:
                yield SyncEvent(
                    event_id=word.word_id,
                    source=EventSource.CAPTION,
                    kind="keyword",
                    timeline_at=word.timeline_start,
                    strength=strength,
                    mix_profile="UI_CLICK",
                    context_text=word.text,
                )
        for emoji in segment.emojis:
            if emoji.render not in _SHOWN:
                continue
            # Emoji physics starts invisible (opacity=0) at timeline_start and lands/pops ~90 ms
            # later; synchronize the subtle pop to the actual visible arrival, clamped to span.
            start = fr(emoji.timeline_start)
            end = fr(emoji.timeline_end)
            arrive = min(start + _EMOJI_ARRIVAL_OFFSET, start + (end - start) * Fraction(1, 3))
            yield SyncEvent(
                event_id=emoji.emoji_id,
                source=EventSource.CAPTION,
                kind="emoji",
                timeline_at=rat(max(Fraction(0), arrive)),
                strength=1.0,
                duration=rat(max(Fraction(0), end - start)),
                is_mandatory=True,
                mix_profile="EMOJI_POP",
                context_text=getattr(emoji, "emoji", "") or "emoji",
            )


def _edit[R](view: EditView, make: Callable[..., R]) -> R | None:
    """The module's own ``EditRef`` (each module owns one with the same two fields)."""
    if view.edit_plan_id is None or view.plan_version is None:
        return None
    return make(edit_plan_id=view.edit_plan_id, plan_version=view.plan_version)


__all__ = [
    "caption_timeline",
    "graphics_brief",
    "section_text",
    "soundtrack_timeline",
    "sync_events",
    "transition_sequence",
    "vfx_shots",
]


def screen_click_events(
    view: EditView, clicks: Sequence[tuple[str, float]]
) -> tuple[SyncEvent, ...]:
    """A click on the recorded screen (a product put into the cart) as a sound event, wherever
    the edit shows that second of the recording (main picture or cover)."""
    out: list[SyncEvent] = []
    for clip in view.clips:
        if not clip.picture:
            continue
        a, b = fr(clip.source_start), fr(clip.source_end)
        for asset_id, second in clicks:
            at = Fraction(second).limit_denominator(1000)
            if asset_id == clip.asset_id and a <= at < b:
                out.append(
                    SyncEvent(
                        event_id=f"click:{clip.clip_id}:{second:.2f}",
                        source=EventSource.EDIT,
                        kind="ui_click",
                        timeline_at=rat(fr(clip.timeline_start) + at - a),
                        strength=0.8,
                        is_mandatory=True,
                        mix_profile="UI_CLICK",
                        context_text="screen_click",
                    )
                )
    return tuple(out)

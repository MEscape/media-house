"""Catalog scene parts: process family. Each part: skin ``sc_<name>.js`` on ``scene_kit.js``."""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

_BEATS = ("beats", "optional local seconds when the speech reaches item 1, 2, 3 ...")

PARTS: tuple[ScenePart, ...] = (
    part(
        "checklist",
        Stage.SIDE,
        ("items",),
        "a list whose items tick off in green one by one",
        use="The speaker runs through conditions or requirements that are met (or not) one by one.",
        fields=(
            ("items", "1-8 entries: text, or {text, done?}; done: false stays an open ring"),
            ("title", "optional small heading, e.g. 'Vor dem Kauf prüfen'"),
            _BEATS,
        ),
        catalog=("map_checklist_ticks",),
    ),
    part(
        "pictograms",
        Stage.SIDE,
        ("items",),
        "clean line pictograms that draw themselves; one item = a single icon pop",
        use=(
            "The speaker names concrete things or ideas (product types, delivery, price, warning)"
            " or stresses one word that a simple symbol can stand for."
        ),
        fields=(
            (
                "items",
                "1-6 entries {icon, label?} or an icon key; icons: rocket, battery, fountain,"
                " calendar, cart, tag, truck, warning, check, cross, clock, store, box, euro,"
                " percent, star, shield, user, volume, flame, pin, bolt, home, globe, lock,"
                " search, info, plus, arrow",
            ),
            ("title", "optional small heading"),
            _BEATS,
        ),
        catalog=("map_animated_pictograms", "ext_line_art_draw_on", "cre_animated_emoji_icons"),
    ),
    part(
        "days_left",
        Stage.SIDE,
        ("days",),
        "live-style 'noch X Tage' countdown that ticks down and lands on the word",
        use="The speaker says how many days remain until a date (sale start, deadline, New Year).",
        fields=(
            ("days", "the remaining count (whole number); only true on the publish date"),
            ("from", "optional count the ticker starts at (default a few more)"),
            ("unit", "optional unit word (default 'Tage' / 'Tag')"),
            ("prefix", "optional word before the number (default 'noch')"),
            ("label", "optional what the deadline is, e.g. 'bis zum Verkaufsstart'"),
            ("date", "optional date line, e.g. '28.12.2026'"),
            ("beats", "optional local second at which the count lands"),
        ),
        catalog=("map_days_left_ticker",),
    ),
    part(
        "calendar_tear",
        Stage.SIDE,
        ("pages",),
        "tear-off calendar whose day sheets fall away to show time passing",
        use="The speaker walks through consecutive days or says that days pass until something.",
        fields=(
            ("pages", "2-10 days in order: {day, month?, weekday?} or text like 'Sa 28. Dez'"),
            ("label", "optional small heading, e.g. 'Verkaufstage'"),
            ("beats", "optional local seconds when the speech reaches page 2, 3 ..."),
        ),
        catalog=("map_calendar_page_tear",),
    ),
    part(
        "step_tracker",
        Stage.BAND,
        ("steps",),
        "generic step tracker; a progress line runs node to node",
        use=(
            "The speaker describes stages of a process in order"
            " (Bestellt, Unterwegs, Geliefert or Vitrine, Prospekt, Verkauf)."
        ),
        fields=(
            ("steps", "2-6 entries: label or {label, sub?}"),
            ("current", "optional 1-based step reached (default the last); later steps stay open"),
            ("title", "optional small heading"),
            _BEATS,
        ),
        catalog=("map_parcel_tracking_steps",),
    ),
    part(
        "route",
        Stage.FULL,
        ("stops",),
        "a glowing route line draws itself from stop to stop (trim path)",
        use="The speaker traces a way something travels: from factory to warehouse to store.",
        fields=(
            ("stops", "2-6 entries: label or {label, sub?, x?, y?}; x, y 0..1 place a stop"),
            ("title", "optional headline"),
            ("eyebrow", "optional small label above the headline"),
            ("beats", "optional local seconds when the route reaches stop 1, 2, 3 ..."),
        ),
        catalog=("map_trim_path_route_line", "ext_route_trace"),
    ),
    part(
        "iso_blocks",
        Stage.SIDE,
        ("items",),
        "quantities as isometric columns; small whole numbers as stacked unit cubes",
        use=(
            "The speaker compares amounts or counts of a few things"
            " (pallets, shots, grams) where a solid volume reads better than a bar."
        ),
        fields=(
            ("items", "1-6 entries {label, value, current?}; current is set in the accent"),
            ("title", "optional small heading"),
            ("unit", "optional unit chip, e.g. 'Schuss'"),
            ("approx", "optional true: values are estimates (≈)"),
            _BEATS,
        ),
        catalog=("ext_isometric_diagram",),
    ),
    part(
        "blueprint",
        Stage.FULL,
        ("width", "height"),
        "technical line drawing of a box with dimension lines from the numbers",
        use="The speaker gives the size of an object (Maße, Abmessungen: breit, hoch, tief).",
        fields=(
            ("width", "width as a number or '22,5'"),
            ("height", "height as a number"),
            ("depth", "optional depth; without it a flat front view"),
            ("unit", "optional unit, e.g. 'cm'"),
            ("title", "optional object name"),
            ("eyebrow", "optional small label, e.g. 'Abmessungen'"),
            ("notes", "optional up to 6 [label, value] rows (weight, category ...)"),
            ("beats", "optional local seconds when width, height, depth are spoken"),
        ),
        catalog=("dat_blueprint_schematic",),
    ),
    part(
        "blob_morph",
        Stage.SIDE,
        ("before", "after"),
        "two states in one card; a subtle accent shape morphs as the state turns",
        use="The speaker contrasts two states: before and after, then and now, old and new.",
        fields=(
            ("before", "the first state (a short line or a value)"),
            ("after", "the second state"),
            ("before_label", "optional small label of the first state, e.g. 'Letztes Jahr'"),
            ("after_label", "optional small label of the second state"),
            ("eyebrow", "optional small heading"),
            ("beats", "optional local second of the turn"),
        ),
        catalog=("ext_blob_morph",),
    ),
    part(
        "bubble",
        Stage.SIDE,
        ("text",),
        "clean speech or thought bubble beside the speaker, words appear one by one",
        use="The speaker quotes someone or voices a thought ('Reicht das?', the customer says).",
        fields=(
            ("text", "the quoted or thought line (up to ~25 words)"),
            ("kind", "optional 'speech' (default) or 'thought'"),
            ("who", "optional small label of who speaks or thinks"),
            ("beats", "optional local seconds of word groups"),
        ),
        catalog=("cre_speech_thought_bubbles",),
    ),
)

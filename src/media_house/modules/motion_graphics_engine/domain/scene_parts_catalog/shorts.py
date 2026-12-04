# ruff: noqa: E501, RUF001
"""Catalog scene parts: the Shorts family (9:16). The punchy techniques of the best hand-cut Shorts as
reusable parts: slam-ins with overshoot, a decaying screen shake, flying cards, a calendar that flips,
a form that is crossed out. Skins ``sc_<name>.js`` use ``short_kit.js`` (the comic motion) and the
channel's own palette, faces and grid ground. Every text is the speaker's or the brief's exact words.

The first three replace the quieter look of a part with the same spec in a Short
(``SHORTS_LOOK``: ``date_chip`` -> ``calendar_flip`` ...), so the planners need not know the look.
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

B, F = Stage.BAND, Stage.FULL

#: In a portrait Short a part with this name is drawn by the part it maps to (same spec fields).
SHORTS_LOOK: dict[str, str] = {
    "photo_focus": "brochure_page",
    "date_chip": "calendar_flip",
    "stamp": "stamp_slam",
    "keyword": "keyword_slam",
}

PARTS: tuple[ScenePart, ...] = (
    part(
        "calendar_flip",
        F,
        ("date",),
        "a calendar page: the month flips, the day number drops in, a chip names the occasion",
        use="A date the viewer must remember is spoken (start of sale, deadline, an event day).",
        fields=(
            ("date", "the date as spoken: '3. Dezember' or '3.12.'"),
            ("label", "optional chip text: the occasion, e.g. 'Verkaufsstart'; default the long date"),
            ("sub", "optional: replaces the chip text"),
        ),
    ),
    part(
        "stamp_slam",
        B,
        ("text",),
        "a huge stamp slammed over the speaker with a screen shake",
        use="A rule, a limit or a verdict is stated once and should hit hard: 'ab 18', 'Kategorie F2', "
        "'ausverkauft', 'verboten'.",
        fields=(
            ("text", "the stamp's words, exact wording, short"),
            ("sub", "optional smaller line under it"),
            ("tone", "'good' (green), 'bad' (red, default) or 'neutral' (yellow)"),
        ),
    ),
    part(
        "keyword_slam",
        B,
        ("text",),
        "the keyword huge over the speaker: every word slams in on its spoken moment",
        use="The sentence has ONE punchline or label that carries it ('der lauteste Single Shot', "
        "'Vorsicht', 'falsch', 'der absolute Hammer'): up to six of the spoken words.",
        fields=(
            ("text", "the exact spoken words (at most six)"),
            ("accent", "optional: one of the words, set in yellow"),
            ("beats", "optional: one local second per word, the moment it is spoken"),
        ),
    ),
    part(
        "facts_board",
        F,
        ("items",),
        "the facts of one product as chips that pop on the spoken numbers",
        images=(0, 1),
        use="Two to four measures of ONE product are named in a row (rohre, caliber, weight, "
        "shots, price class): each fact pops when it is spoken.",
        fields=(
            ("items", "2-4 objects {big: the number as spoken with its unit, small: what it is}"),
            ("title", "optional heading, e.g. 'Das steckt drin'"),
            ("beats", "optional: one local second per item, the moment it is spoken"),
        ),
    ),
    part(
        "cta_vote",
        F,
        ("lines",),
        "the closing question with the products as numbered cards to choose from",
        images=(0, 4),
        use="The Short ends on a question to the viewer ('welchen Artikel holst du dir?') and the "
        "products named before can be shown as the choices.",
        fields=(
            ("lines", "the question in 1-4 short lines, exact words"),
            ("hot", "optional: index of the line set in yellow (default the last)"),
            ("items", "optional: objects {name} of the choices, one picture each (order = pictures)"),
            ("chip", "optional: a call to action under the cards, e.g. 'Schreib es in die Kommentare'"),
        ),
    ),
    part(
        "doc_cross",
        F,
        ("title",),
        "a form that is crossed out, then a green banner with the good news",
        use="Something usually needed is NOT needed ('kein Schein nötig', 'ohne Anmeldung', "
        "'keine Lizenz'): the paper is crossed out, the banner says what replaces it.",
        fields=(
            ("title", "what the form is for, e.g. 'Erlaubnis für Sprengstoffe'"),
            ("banner", "the good news, e.g. 'Kein Schein nötig'"),
            ("beats", "optional [cross, banner]: local seconds"),
        ),
    ),
    part(
        "hero_lines",
        F,
        ("lines",),
        "the product slams in huge, three keyword lines land on the spoken words",
        images=(1, 1),
        use="A product is introduced with big claims in one breath ('der lauteste Single Shot "
        "Deutschlands'): its picture and up to four claim lines.",
        fields=(
            ("lines", "2-4 claim lines, exact spoken words; objects {text, color} or plain text"),
            ("beats", "optional: one local second per line, the moment it is spoken"),
        ),
    ),
    part(
        "ribbon_minis",
        B,
        ("text",),
        "a ribbon with a count or a name and the products as mini cards peeking up at the bottom",
        images=(0, 4),
        use="The speaker lists how many products come ('drei Artikel') or names the shop's range: "
        "a ribbon plus the pictures of the products to come.",
        fields=(
            ("text", "the ribbon, e.g. '3 ARTIKEL' or the shop's name"),
            ("items", "optional: objects {n} for the badge numbers (default 1..n)"),
        ),
    ),
    part(
        "brochure_page",
        F,
        ("hl",),
        "a printed brochure page swings in, the offer is circled in red and zoomed",
        images=(1, 1),
        use="A brochure, flyer or ad page is shown or talked about ('im Prospekt', 'ab Donnerstag "
        "bei Aldi'): the supplied page with the offer marked.",
        fields=(
            ("chip", "optional top chip: the shop and the date, exact wording"),
            ("label", "optional red label at the bottom: what is on offer"),
            ("hl", "[x, y, w, h] of the circled block as 0-1 fractions of the page"),
            ("zoom", "optional zoom into the block (default 1.6)"),
        ),
    ),
    part(
        "wipe_slab",
        Stage.OVERLAY,
        ("cut",),
        "the Shorts' scene change: a yellow slab sweeps over the tall frame, a dark one follows",
        use="Between two full-screen scenes of a Short (placed by the pipeline, never by a sentence).",
        fields=(
            ("cut", "local second at which the frame is fully covered (the next scene starts there)"),
            ("direction", "'right' (default) or 'left'"),
        ),
    ),
    part(
        "logo_pop",
        Stage.OVERLAY,
        ("corner",),
        "a brand's logo slapped on as a sticker when the brand is named",
        images=(1, 1),
        use="A shop or brand with a supplied logo is named (placed by the pipeline from the "
        "show pictures, never by a sentence).",
        fields=(("corner", "'right' (default) or 'left'"),),
    ),
    part(
        "class_mosaic",
        F,
        ("tiles", "focus"),
        "one article per class as a mosaic of soft cards; the spoken class un-blurs and takes the focus",
        images=(0, 4),
        use="Classes or levels are named one after the other (the F1 to F4 classes of fireworks, tiers) "
        "and each has an article to show: the mosaic opens blurred and the focus moves on with the speaker.",
        fields=(
            ("tiles", "the classes, lowest first: [{'label': 'F1', 'title': 'Kleinstfeuerwerk', 'pic': 0}, ...] "
             "(at most four; pic = index of its picture, -1 for none)"),
            ("focus", "index of the spoken class, -2 for the overview before the first one"),
            ("ribbon", "optional: the count for the overview, e.g. '4 Kategorien'"),
            ("chips", "optional: up to two rules said next, e.g. 'ab 18 Jahren'"),
            ("beats", "optional: one local second per chip"),
        ),
    ),
    part(
        "rules_board",
        F,
        ("rows",),
        "what is allowed and what is not: a tick or a cross per rule, each on the words that say it",
        use="The speaker states rules in a row: what may be bought or used, when, by whom, and what may "
        "not ('ab 18', 'das ganze Jahr', 'nicht als Silvesterfeuerwerk').",
        fields=(
            ("rows", "up to four rows [{'ok': true|false, 'text': the spoken words}]"),
            ("title", "optional: the class or topic as spoken, e.g. 'P1'"),
            ("beats", "optional: one local second per row"),
        ),
    ),
    part(
        "credit_tag",
        Stage.OVERLAY,
        ("text",),
        "the credit of a third-party clip, a small chip centred under the captions while it plays",
        use="A clip of somebody else plays (placed by the pipeline, never by a sentence): 'Video: <creator>'.",
        fields=(("text", "'Video: <creator>'"),),
    ),
)

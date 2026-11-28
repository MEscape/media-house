"""Catalog scene parts: paper family. Each part: skin ``sc_<name>.js`` on ``scene_kit.js``.

These parts present SUPPLIED STILLS (shelf and vitrine photos, brochure pages, news screenshots,
label close-ups, packshots) or paper-like notes; everything they show comes from the spec and the
pictures of the order.
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

S, B, F = Stage.SIDE, Stage.BAND, Stage.FULL

_BEATS = ("beats", "optional local seconds when the speech reaches each item")

PARTS: tuple[ScenePart, ...] = (
    part(
        "photo_focus",
        F,
        ("regions",),
        "a supplied photo, Ken-Burns move that ends zoomed onto marked regions",
        (1, 1),
        use="The speaker talks about something visible IN a supplied photo (a product in the"
        " vitrine,"
        " a line on a brochure page, a detail on a label): the photo fills the scene and the camera"
        " moves onto it.",
        fields=(
            (
                "regions",
                "list of {x, y, w, h, label?}: each region as a 0-1 share of the picture;"
                " the camera ends on region 1 and pans on to the next on each beat",
            ),
            ("credit", "optional source / photo credit chip, e.g. 'Foto: Forum-Anhang 2025'"),
            _BEATS,
        ),
        catalog=("pap_ken_burns", "tx_zoom_lens_spotlight"),
    ),
    part(
        "polaroid",
        S,
        ("caption",),
        "a supplied photo as an instant print with tape",
        (1, 1),
        use="A photo of a real place or thing is shown as evidence or memory (the shop, last year's"
        " product, the box at home) and named in a few words.",
        fields=(
            ("caption", "short caption on the print, e.g. 'ALDI Süd, Dezember 2025'"),
            ("sub", "optional second caption line"),
            ("credit", "optional photo credit under the print"),
            _BEATS,
        ),
        catalog=("pap_polaroid_print",),
    ),
    part(
        "sticky_notes",
        S,
        ("notes",),
        "1-6 short notes stuck on, each on its beat",
        use="The speaker lists short reminders, rules or pros/cons ('ab 18', 'nur 31.12.',"
        " 'Ausweis mitnehmen') that read like notes to self.",
        fields=(
            ("notes", "list of short texts (max ~6 words each), 1-6"),
            ("title", "optional small heading above the notes"),
            _BEATS,
        ),
        catalog=("pap_sticky_notes",),
    ),
    part(
        "torn_reveal",
        S,
        ("label",),
        "photo or line on torn paper, taped on",
        (0, 1),
        use="A product or picture is introduced with one strong name or claim, in a collage /"
        " flyer tone (e.g. a brochure picture, 'Neu im Prospekt').",
        fields=(
            ("label", "the line on the torn paper strip"),
            ("sub", "optional smaller second line"),
            ("credit", "optional picture source under the strip"),
            _BEATS,
        ),
        catalog=("pap_torn_paper_tape",),
    ),
    part(
        "news_clipping",
        S,
        ("headline",),
        "a clean newspaper clipping: masthead, headline, photo",
        (0, 1),
        use="The speaker quotes or paraphrases a press report and its headline matters (the story"
        " text is known, no screenshot needed).",
        fields=(
            ("headline", "the article headline (up to ~14 words)"),
            ("source", "optional publication name for the masthead"),
            ("date", "optional date, e.g. '31.07.2026'"),
            ("sub", "optional standfirst (two lines max)"),
            ("mark", "optional: true or a word of the headline; its line gets a highlighter"),
            _BEATS,
        ),
        catalog=("pap_halftone_newspaper",),
    ),
    part(
        "evidence_board",
        F,
        ("items",),
        "pinned prints with strings between related items",
        (0, 6),
        use="The speaker connects several facts, products or events to show they belong together"
        " (same maker, renamed product, one cause) — an investigation tone.",
        fields=(
            ("items", "list of {label, sub?}; item i shows picture i when supplied, 1-6"),
            ("links", "optional list of [a, b] item index pairs (0-based) joined by a string"),
            ("title", "optional small heading"),
            ("beats", "optional local seconds when each link is drawn"),
        ),
        catalog=("pap_detective_corkboard",),
    ),
    part(
        "headline_cutout",
        S,
        ("box", "source"),
        "a news screenshot's headline cut out, enlarged, highlighted",
        (1, 1),
        use="The speaker cites a news article and a screenshot of it is supplied: its headline is"
        " lifted out and shown with the source.",
        fields=(
            ("box", "{x, y, w, h}: the headline as a 0-1 share of the screenshot"),
            ("source", "the publication, e.g. 'NZZ'"),
            ("date", "optional date of the article"),
            ("mark", "optional false to skip the highlighter sweep"),
            ("beats", "optional local second of the highlighter sweep"),
        ),
        catalog=("ui_headline_cutout",),
    ),
    part(
        "case_file",
        S,
        ("title", "lines"),
        "a case-file sheet whose lines type themselves",
        use="The speaker lays out facts of a case one by one (dates, numbers, findings), like"
        " reading from a file.",
        fields=(
            ("title", "sheet title, e.g. 'Golden Phoenix: die Fakten'"),
            ("lines", "list of short fact lines, 1-7 (one line each, long ones shrink)"),
            ("tab", "optional file tab label, e.g. 'Akte 07'"),
            ("highlight", "optional list of 0-based line indices marked with a highlighter"),
            ("beats", "optional local seconds when each line starts typing"),
        ),
        catalog=("dat_typewriter_case_file",),
    ),
    part(
        "pen_reveal",
        B,
        ("text",),
        "a line that writes itself, then a pen stroke under a word",
        use="A personal note, conclusion or aside the speaker 'writes down' (a takeaway in one"
        " line), with one word to underline.",
        fields=(
            ("text", "the line (max ~10 words)"),
            ("emphasis", "optional word of the line that gets the pen stroke (default: last line)"),
            ("eyebrow", "optional small label above"),
            ("beats", "optional [writing starts, stroke draws] in local seconds"),
        ),
        catalog=("dat_handwriting_reveal",),
    ),
    part(
        "split_compare",
        F,
        ("left", "right"),
        "two pictures side by side, versus or before/after",
        (2, 2),
        use="Two things are compared directly (this year vs. last year, original vs. copy, ALDI vs."
        " Weco box, before vs. after) and a picture of each is supplied.",
        fields=(
            (
                "left",
                "{label, sub?, focus?: {x, y}}: picture 1's label; focus = point to keep in view",
            ),
            ("right", "{label, sub?, focus?: {x, y}}: picture 2's label"),
            ("mode", "optional 'versus' (VS disc, default) or 'before_after' (arrow disc)"),
            ("eyebrow", "optional heading above the pictures"),
            ("beats", "optional [left named, right named]: the named side comes up"),
        ),
        catalog=("cam_pip_split_screen", "pap_contrast_cut"),
    ),
    part(
        "card_carousel",
        F,
        ("items",),
        "pictures on a faux-3D carousel, front card on each beat",
        (2, 8),
        use="The speaker runs through several products or pictures one after another (a list"
        " enumeration) and each has a picture.",
        fields=(
            ("items", "list of {label, sub?}, one per picture (2-8)"),
            ("title", "optional heading"),
            ("eyebrow", "optional small label above the heading"),
            ("beats", "optional local seconds when each item is named (it turns to the front)"),
        ),
        catalog=("cam_card_carousel_3d",),
    ),
    part(
        "product_turn",
        S,
        ("name",),
        "a packshot card that turns, then flips to its facts",
        (1, 1),
        use="A product is introduced and its key facts (price, shots, duration) follow right"
        " after its name.",
        fields=(
            ("name", "product name"),
            ("price", "optional price, e.g. '19,99 €'"),
            ("facts", "optional list of [label, value] rows on the back, max 5"),
            ("eyebrow", "optional small label, e.g. 'Batterie'"),
            ("beats", "optional local second of the flip to the facts"),
        ),
        catalog=("cam_pseudo3d_product_turn",),
    ),
    part(
        "grid_sheet",
        F,
        ("items",),
        "items with values laid out on grid paper",
        (0, 6),
        use="A calculation or side-by-side tally of a few items is worked through (price per"
        " shot, totals), in a notebook / maths tone.",
        fields=(
            ("items", "list of {label, value?}; item i shows picture i when supplied, 1-6"),
            ("title", "optional heading"),
            ("eyebrow", "optional small label above the heading"),
            ("note", "optional footnote, e.g. 'Preise laut Prospekt'"),
            ("beats", "optional local seconds when each item lands"),
        ),
        catalog=("dat_grid_paper_background",),
    ),
)

"""Catalog scene parts: typography family. Each part: skin ``sc_<name>.js`` on ``scene_kit.js``.

Text parts carry the speaker's or the brief's exact words in ``text`` (never paraphrased); the
skins fit them into 1-3 lines (shrink, then wrap, an ellipsis only as the last resort).
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

S, B, F = Stage.SIDE, Stage.BAND, Stage.FULL

PARTS: tuple[ScenePart, ...] = (
    part(
        "lower_third",
        B,
        ("text",),
        "lower-third family: name, title and source bars in one look",
        use="A person or brand is named on screen (name + role), a topic is titled, or a claim "
        "is sourced and the source should stand as a bar.",
        fields=(
            ("text", "main line: the name, the topic title or the source, exact wording"),
            ("sub", "optional second line: role, place or detail"),
            ("label", "optional tiny eyebrow above, e.g. 'Quelle', 'Hintergrund'"),
            ("kind", "'name' (default, largest), 'title' (up to 2 lines) or 'source' (compact)"),
        ),
        catalog=("tx_lower_third", "ext_lower_third_family"),
    ),
    part(
        "quote_card",
        S,
        ("text",),
        "a pulled sentence set large on a plain card",
        use="Someone's exact sentence is quoted (an official, an expert, a customer, a document) "
        "and the words themselves should stay on screen.",
        fields=(
            ("text", "the exact quoted words (German quotes are added)"),
            ("by", "optional: who said it"),
            ("role", "optional: their role or where it was said"),
            ("beats", "optional: one local second per line to reveal it on the words"),
        ),
        catalog=("tx_quote_card",),
    ),
    part(
        "typewriter",
        B,
        ("text",),
        "a line typed letter by letter with an accent caret",
        use="A scene opens on a place, time or plain fact that is read out as if written down, "
        "or a message/note is being composed.",
        fields=(
            ("text", "the exact line to type (1-3 lines)"),
            ("label", "optional small eyebrow, e.g. 'Verkaufsstart'"),
            ("beats", "optional [start, end] local seconds of the typing"),
        ),
        catalog=("tx_typewriter_reveal",),
    ),
    part(
        "overlay_text",
        B,
        ("text",),
        "on-screen text system: reinforce, emphasis, info or reaction lines",
        use="A short phrase (3-5 words) the speaker says should stand on screen: repeated "
        "(reinforce), stressed (emphasis), extended with a fact not said (info) or commented "
        "(reaction); lines rise out of a mask.",
        fields=(
            ("text", "the exact words, ideally 3-5 (fitted into 1-3 lines)"),
            ("job", "'reinforce' (default), 'emphasis', 'info' or 'reaction'"),
            ("label", "optional chip text for job 'info', e.g. 'Gut zu wissen'"),
            ("beats", "optional: one local second per line"),
        ),
        catalog=("tx_slide_up_mask_reveal", "cam_text_overlay_system"),
    ),
    part(
        "marker_swipe",
        B,
        ("text", "mark"),
        "a key line with an accent marker swiped over one phrase",
        use="The speaker stresses one phrase inside a sentence (the key term, the verdict) and "
        "that phrase should be highlighted as it is said.",
        fields=(
            ("text", "the exact sentence (1-3 lines)"),
            ("mark", "the phrase inside text to highlight (word-exact, case-insensitive)"),
            ("label", "optional small eyebrow"),
            ("beats", "optional [local second the phrase is said]: the swipe lands then"),
        ),
        catalog=("tx_marker_highlight_swipe",),
    ),
    part(
        "location_stamp",
        B,
        ("place",),
        "a small stamped place-and-time label",
        use="A scene opens at a named place or time ('Mülheim, 29. Dezember, 7:58 Uhr') that "
        "orients the viewer.",
        fields=(
            ("place", "the location, set in tracked capitals"),
            ("time", "optional date or hour"),
            ("sub", "optional extra detail, joined to time with ' · '"),
            ("beats", "optional [local second the stamp starts typing]"),
        ),
        catalog=("ext_location_title_stamp",),
    ),
    part(
        "stack_headline",
        F,
        ("text",),
        "an oversized headline filling the frame in 2-3 heavy lines",
        use="A chapter or the video opens on a short, strong title phrase (best 2-8 words) that "
        "should own the whole frame.",
        fields=(
            ("text", "the exact headline words"),
            ("eyebrow", "optional small label above, e.g. 'Kapitel 3'"),
            ("accent", "optional: a word of text (or its 0-based index) set in the accent"),
            ("beats", "optional: one local second per line"),
        ),
        catalog=("cam_oversized_stacked_headline",),
    ),
    part(
        "glitch_text",
        B,
        ("text",),
        "a punchline that cuts in with a short channel split, then holds clean",
        use="A punchline or twist lands hard ('und dann war alles weg'); never when the brief "
        "or channel style forbids glitch effects, at most once per video.",
        fields=(
            ("text", "the exact punchline (1-2 lines)"),
            ("label", "optional small eyebrow"),
            ("beats", "optional [local second the punchline lands]"),
        ),
        catalog=("cam_glitch_rgb_text",),
    ),
    part(
        "dynamic_words",
        F,
        ("text",),
        "a phrase built word by word while the layout re-centres around it",
        use="A title phrase or claim is spoken word by word and the words should arrive with "
        "the speech (kinetic typography).",
        fields=(
            ("text", "the exact words (best 2-10)"),
            ("eyebrow", "optional small label above"),
            ("accent", "optional: a word of text (or its 0-based index) set in the accent"),
            ("beats", "optional: one local second per word"),
        ),
        catalog=("tx_dynamic_layout_text",),
    ),
    part(
        "fluid_type",
        B,
        ("to",),
        "letterforms changing in place: word-to-word morph or a per-letter weight wave",
        use="Two states are contrasted in one word ('teuer' to 'günstig', 'vorher' to "
        "'nachher'), or a single word gains weight as it is stressed.",
        fields=(
            ("to", "the (new) word or short phrase, exact wording"),
            ("from", "optional: the old word it morphs from; without it a weight wave runs"),
            ("beats", "optional [local second the change is said]"),
        ),
        catalog=("tx_fluid_typography", "ext_per_letter_variable_font"),
    ),
    part(
        "text_path",
        B,
        ("text",),
        "a line flowing along a gentle curve with a short trail",
        use="A phrase about movement, height, distance or a route ('bis zu 120 Meter hoch') "
        "should travel across the frame.",
        fields=(
            ("text", "the exact words (one line, best <= 8 words)"),
            ("label", "optional small eyebrow"),
            ("beats", "optional [local second the words should have settled]"),
        ),
        catalog=("ext_text_on_path",),
    ),
    part(
        "step_counter",
        B,
        ("index", "total"),
        "step n of N with a segmented progress bar",
        use="The speaker moves to the next item of a numbered sequence (step, product, chapter) "
        "and the viewer should see how far along the list they are.",
        fields=(
            ("index", "the current step, 1-based"),
            ("total", "how many steps there are (max 24)"),
            ("label", "optional: what is counted, e.g. 'Schritt', 'Batterie'"),
            ("steps", "optional list of step names, shown under the segments when they fit"),
            ("beats", "optional [local second the current step is named]"),
        ),
        catalog=("tx_progress_step_counter",),
    ),
    part(
        "extrude_text",
        F,
        ("text",),
        "a flagship title with 2D faux extrusion, cast shadow and one glint",
        use="A flagship title (the video's name, the winner, the big reveal) is announced and "
        "should feel solid and premium.",
        fields=(
            ("text", "the exact title (1-2 lines)"),
            ("sub", "optional quiet line under it"),
            ("eyebrow", "optional small label above"),
            ("beats", "optional [local second the title is said]: the glint passes then"),
        ),
        catalog=("cam_extruded_3d_text",),
    ),
)

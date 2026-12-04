"""Catalog scene parts: creator family. Each part: skin ``sc_<name>.js`` on ``scene_kit.js``.

Three kinds live here: brand pieces (logo sting, corner badge, disclosure label, end screen),
accent layers (transparent full-frame light/ember overlays on top of the footage) and short
transitions (0.4-0.8 s, full frame, transparent at start and end, covering the frame at the cut).
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

F, OV = Stage.FULL, Stage.OVERLAY

#: Every transition part shares this contract (said once, appended to each ``use``).
_TRANSITION = (
    " Length 0.4-0.8 s centred on the cut: transparent at its start and end, it fully covers the"
    " frame at `cut` (default: the middle), so the edit happens underneath. Planners must honour"
    " the brief's forbidden-transition list (e.g. no wipes, no glitch) and keep one transition"
    " style per video."
)
_CUT = ("cut", "optional local second when the frame is fully covered (default: half the duration)")
_ACCENT = " Transparent overlay on the footage (no ground); use sparingly, never under dense text."

PARTS: tuple[ScenePart, ...] = (
    part(
        "logo_sting",
        F,
        (),
        "supplied logo revealed on the ground with a light sweep; intro/outro bumper",
        (1, 1),
        use=(
            "An intro or outro names the channel or brand and the supplied logo should appear"
            " on its own: the logo is revealed as supplied, a light sweep crosses it once."
        ),
        fields=(
            ("eyebrow", "optional small label above the logo (e.g. 'Präsentiert von')"),
            ("tagline", "optional one line under the logo (e.g. 'Feuerwerk im Test')"),
            ("beats", "optional [local second] when the light sweep crosses the logo"),
        ),
        catalog=("ext_logo_sting", "cre_animated_logo_bumper"),
    ),
    part(
        "corner_badge",
        OV,
        (),
        "small corner badge: supplied logo (as supplied, on a white tile) and/or a short text",
        (0, 1),
        use=(
            "A brand, partner or channel is named while the footage keeps running: a small"
            " badge with its supplied logo or a short text sits in a corner. Transparent elsewhere;"
            " give it a logo or a text."
        ),
        fields=(
            (
                "text",
                "optional short text beside/instead of the logo (e.g. 'In Kooperation mit Weco')",
            ),
            ("corner", "optional 'tl' | 'tr' | 'bl' | 'br' (default 'tr')"),
        ),
        catalog=("trn_corner_badge",),
    ),
    part(
        "disclosure",
        OV,
        ("text",),
        "persistent disclosure label in a corner ('Werbung', 'Unabhängiges Video')",
        use=(
            "The video or segment must be labelled (paid placement, own purchase, independent"
            " test): a calm label stays in a corner for the whole part. Transparent elsewhere."
        ),
        fields=(
            ("text", "the label (e.g. 'Werbung', 'Unabhängiges Video')"),
            ("sub", "optional quiet second line (e.g. 'Selbst gekauft, nicht gesponsert')"),
            ("corner", "optional 'tl' | 'tr' | 'bl' | 'br' (default 'tl')"),
        ),
        catalog=("cam_disclosure_label",),
    ),
    part(
        "end_screen",
        F,
        ("cards",),
        "end-screen layout: two 16:9 video placeholders and a subscribe area, on the ground",
        use=(
            "The video ends and the speaker points to further videos or asks to subscribe:"
            " reserves the zones the platform's end-screen elements are placed on."
        ),
        fields=(
            ("cards", "1-2 labels for the video placeholders (e.g. ['Nächstes Video', 'Beliebt'])"),
            ("title", "optional headline (e.g. 'Danke fürs Zuschauen')"),
            ("eyebrow", "optional small label above the headline"),
            ("subscribe", "optional label on the subscribe pill (e.g. 'Abonnieren')"),
        ),
        catalog=("cre_end_screen_layout",),
    ),
    part(
        "accent_embers",
        OV,
        (),
        "transparent loop of soft rising embers with warm bloom; pulses on beats",
        use=(
            "A festive or flagship moment (a title, a big reveal, the finale is mentioned): soft"
            " warm embers drift up over the footage and the bloom swells on each hit." + _ACCENT
        ),
        fields=(
            ("amount", "optional 0..1 density (default 0.5)"),
            ("beats", "optional [local seconds] of hits where the bloom swells"),
        ),
        catalog=("cre_animated_background_loops", "ext_particle_light_accents"),
    ),
    part(
        "accent_leak",
        OV,
        (),
        "transparent warm light leak with a soft lens streak drifting across the frame",
        use=(
            "A warm, emotional or flagship moment (a title, the end call to action): a warm glow"
            " drifts across the footage, a lens streak flares on the beat." + _ACCENT
        ),
        fields=(
            ("from", "optional 'left' | 'right': edge the light enters from (default 'left')"),
            ("beats", "optional [local second] when the streak flares"),
        ),
        catalog=("pap_light_leaks",),
    ),
    part(
        "cinema_bars",
        OV,
        (),
        "cinematic letterbox: black bars close in top and bottom, hold, open again; optional label",
        use=(
            "A showpiece stretch starts (the complete assortment, a hero shot, a flashback): black"
            " cinematic bars close in for the whole stretch and a small label may name it."
            " Footage underneath is untouched; at most one stretch per video. Place it for the full"
            " length of the stretch, with the music switch at its start."
        ),
        fields=(
            ("ratio", "optional picture ratio 1.78..3 (default 2.39)"),
            ("label", "optional short label on the lower bar, e.g. 'Das komplette Sortiment'"),
        ),
        catalog=("cre_cinematic_letterbox",),
    ),
    part(
        "part_rewind",
        OV,
        (),
        "transition: VHS rewind into a sequel, '<< TEIL 1' badge with backwards timecode, then 'TEIL 2 >'",
        use=(
            "A sequel opens by looking back at the previous part ('in unserem letzten Video',"
            " 'Teil 1'): tape-tracking bands and a rewinding timecode cover the cut, the badge"
            " flips from the old part's name to the new one's." + _TRANSITION
        ),
        fields=(
            _CUT,
            ("from", "optional name of the previous part (default 'TEIL 1')"),
            ("to", "optional name of this part (default 'TEIL 2')"),
            ("span", "optional length of the previous part in seconds: the timecode runs back from it"),
        ),
        catalog=("cre_part_rewind_transition",),
    ),
    part(
        "part_recap",
        OV,
        (),
        "'previously' recap of a sequel: rewind, previous part's thumbnail beside its name, then a window onto its excerpt",
        (1, 1),
        use=(
            "A sequel opens by pointing back to the previous part ('in unserem letzten Video',"
            " 'Teil 1 ist hier verlinkt'): a VHS rewind covers the cut, the previous part's"
            " thumbnail slams in beside its name and a rewinding timeline, a rounded window opens on"
            " the recap clip (its excerpt, placed in that window), then the window grows past the"
            " frame and the new part's name slams in. Needs the thumbnail as the image; the recap"
            " clip plays beneath it from `ins` seconds on. At most once per video."
        ),
        fields=(
            ("from", "optional name of the previous part (default 'TEIL 1')"),
            ("to", "optional name of this part (default 'TEIL 2')"),
            ("title", "optional title of the previous part, e.g. '500 € - Reicht das?'"),
            ("sub", "optional line under the title"),
            ("span", "optional length of the previous part in seconds (the rewind timeline)"),
            ("ins", "optional seconds before the recap clip starts (default 1.0)"),
            ("thumb", "optional seconds the thumbnail shows before the window opens (default 3.2)"),
            ("tail", "optional seconds after the window has closed (default 1.4)"),
            ("dur", "optional total length of the graphic in seconds (its sound cues need it)"),
            ("marks", "optional [[seconds after the window opens, second of the previous part]]"),
            ("hole", "optional [x, y, width] of the window in 1920x1080 px (default [330, 110, 1260])"),
        ),
        catalog=("cre_part_recap_sequence",),
    ),
    part(
        "window_card",
        OV,
        (),
        "a recording shown small in a rounded window on the channel's black grid ground with sparks",
        (0, 1),
        use=(
            "A recording or clip is shown that should sit small on a designed background instead of"
            " filling the frame (the shop's website while the shop is named): the dark grid ground"
            " with rising sparks everywhere but a rounded window; above the window the logo and"
            " the address, below it a title. The clip beneath is placed in the window; at the end"
            " the window grows past the frame and hands the picture back."
        ),
        fields=(
            ("title", "optional line under the window, e.g. 'Der Shop'"),
            ("url", "optional address above the window, e.g. 'pyroteam-store.de'"),
            ("hole", "optional [x, y, w, h] of the window in 1920x1080 px (default [410, 190, 1100, 560])"),
            ("ins", "optional seconds the ground takes to come in (default 0.6)"),
            ("tail", "optional seconds after the window has grown away (default 0.9)"),
        ),
        catalog=("cre_window_card",),
    ),
    part(
        "trans_burn",
        OV,
        (),
        "transition: warm film-burn flash that blooms over the cut and fades",
        use="A flagship title or a new big chapter starts: a warm flash burns over the cut."
        + _TRANSITION,
        fields=(_CUT, ("from", "optional 'left' | 'right': edge the burn starts at")),
        catalog=("cre_film_burn_light_leak",),
    ),
    part(
        "trans_push",
        OV,
        (),
        "transition: a ground slab with an accent edge pushes across and off",
        use="The speaker moves on to the next topic or product." + _TRANSITION,
        fields=(_CUT, ("direction", "optional 'left' | 'right' | 'up' | 'down' (default 'left')")),
        catalog=("trn_slide_push",),
    ),
    part(
        "trans_pixels",
        OV,
        (),
        "transition: square blocks fill the frame in a seeded order, then clear",
        use="A scene or block ends (digital, technical tone)." + _TRANSITION,
        fields=(_CUT, ("size", "optional block size in px at 1080p (default 120, 60..240)")),
        catalog=("trn_pixel_dissolve",),
    ),
    part(
        "trans_tunnel",
        OV,
        (),
        "transition: frames zoom toward the centre, an iris closes and opens again",
        use="The speaker goes deeper into a topic ('schauen wir genauer hin')." + _TRANSITION,
        fields=(_CUT,),
        catalog=("trn_zoom_tunnel",),
    ),
    part(
        "trans_swipe",
        OV,
        (),
        "transition: slanted layered bands (accent first) swipe across",
        use="A quick topic shift with energy (next product, next round)." + _TRANSITION,
        fields=(
            _CUT,
            ("direction", "optional 'left' | 'right' (default 'right': moves left to right)"),
        ),
        catalog=("trn_dynamic_swipes_wipes",),
    ),
    part(
        "trans_shape",
        OV,
        (),
        "transition: a shape grows from a point to cover, then opens from the same point",
        use="The speaker turns to one detail or a new subject." + _TRANSITION,
        fields=(
            _CUT,
            ("shape", "optional 'circle' | 'square' (default 'circle')"),
            ("origin", "optional [x, y] in 0..1 of the frame where it grows (default centre)"),
        ),
        catalog=("trn_shape_mask_wipe",),
    ),
    part(
        "trans_liquid",
        OV,
        (),
        "transition: a smooth wave-edged band flows up through the frame",
        use="A soft topic shift (calmer chapter, mood change)." + _TRANSITION,
        fields=(_CUT,),
        catalog=("trn_liquid_morph",),
    ),
    part(
        "trans_radial",
        OV,
        (),
        "transition: clock-hand radial sweep covers, then uncovers (tasteful star/spiral wipe)",
        use="Time passes or a countdown section ends ('eine Stunde später')." + _TRANSITION,
        fields=(_CUT,),
        catalog=("cre_star_wipes_spirals",),
    ),
    part(
        "trans_ink",
        OV,
        (),
        "transition: organic ink blots spread to cover, then wash away",
        use=(
            "A reflective or artistic chapter starts; avoid in sober tests and comparisons"
            " (tone risk)." + _TRANSITION
        ),
        fields=(_CUT,),
        catalog=("cre_ink_wash_reveal",),
    ),
)

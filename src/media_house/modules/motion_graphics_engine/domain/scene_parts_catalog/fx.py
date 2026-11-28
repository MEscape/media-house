"""Catalog scene parts: VFX overlay family (stage ``overlay``). Skins ``sc_fx_<name>.js`` on
``scene_kit.js`` + ``fx_kit.js``.

An overlay part is a TRANSPARENT full-frame layer over the footage: particles, light and marker
accents drawn procedurally (no stock file, no keying, licence: own work). It never hides the
speaker, so it is not a full-screen card; one overlay at a time (its own planner lane). WHICH
overlay goes WHERE is decided by ``vfx_engine``'s effect decisions (context, semantic query,
scores, budget); this module only knows how each is drawn and what its spec takes.
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

OV = Stage.OVERLAY

_AMOUNT = ("amount", "optional 0..1 density / strength (default about 0.5)")
_X = ("x", "optional 0..1 horizontal anchor in the frame")
_Y = ("y", "optional 0..1 vertical anchor in the frame")
_BEATS = ("beats", "optional [local seconds] of the hits (default: the impact)")
_PALETTE = ("palette", "optional [css colours] overriding the default colours")
_TARGET = (_X, _Y, ("w", "optional 0..1 target width"), ("h", "optional 0..1 target height"))

PARTS: tuple[ScenePart, ...] = (
    part(
        "fx_delivery",
        OV,
        (),
        "a delivery van races along the floor band, drops a parcel, a doorbell rings above it",
        use="The speaker says the order is delivered / arrives at the door (not when the screen"
        " already shows the delivery).",
        fields=(
            _Y,
            ("from", "optional 'left' | 'right' (where the van comes from)"),
            ("bell", "optional false: no doorbell"),
        ),
    ),
    part(
        "fx_money_rain",
        OV,
        (),
        "banknotes rain over the footage (generic notes, 3 depth layers, 3D tumble)",
        use="A large sum, high costs or 'so much money' is said with weight.",
        fields=(
            _AMOUNT,
            ("denominations", "optional note values, e.g. [50, 100]"),
            ("currency", "optional currency sign (default €)"),
            ("side", "optional 'both' | 'left' | 'right'"),
        ),
    ),
    part(
        "fx_coin_burst",
        OV,
        (),
        "gold coins burst from a point, spin and fall",
        use="A bargain, a saving, a jackpot, a sum that adds up.",
        fields=(_AMOUNT, _X, _Y, ("currency", "optional sign on the coins (default €)")),
    ),
    part(
        "fx_confetti",
        OV,
        (),
        "confetti cannons from the lower corners",
        use="A celebration: a finale, a goal reached, a winner, a big yes.",
        fields=(_AMOUNT, _PALETTE, ("from", "optional 'both' | 'left' | 'right'")),
    ),
    part(
        "fx_sparks",
        OV,
        (),
        "hot sparks burst (or a steady gerb) with light trails",
        use="A bang, something hot or energetic, a product that sprays sparks.",
        fields=(_AMOUNT, _X, _Y, _BEATS, _PALETTE, ("mode", "optional 'burst' | 'fountain'")),
    ),
    part(
        "fx_firework",
        OV,
        (),
        "aerial shells rise and burst in the upper frame",
        use="A finale, the biggest item, 'it goes off', the show itself is named.",
        fields=(
            _AMOUNT,
            _BEATS,
            _PALETTE,
            ("shells", "optional 1..6 number of shells"),
            ("style", "optional 'peony' | 'willow' | 'crackle'"),
        ),
    ),
    part(
        "fx_shockwave",
        OV,
        (),
        "impact flash, expanding rings, dust and debris",
        use="A heavy hit: a loud bang, a massive item, a hard statement lands.",
        fields=(_AMOUNT, _X, _Y, _BEATS, _PALETTE),
    ),
    part(
        "fx_lightning",
        OV,
        (),
        "electric bolts strike the anchor, flicker and decay",
        use="Lightning or flash effects are named ('Blitz'), raw energy, a shock.",
        fields=(_AMOUNT, _X, _Y, _BEATS, _PALETTE),
    ),
    part(
        "fx_smoke",
        OV,
        (),
        "soft coloured smoke rolls in from the bottom or a point",
        use="Smoke products, a mysterious line, a soft transition into a reveal.",
        fields=(_AMOUNT, _X, _Y, _PALETTE, ("from", "optional 'bottom' | 'point'")),
    ),
    part(
        "fx_lens_flare",
        OV,
        (),
        "anamorphic lens flare sweeps across the upper frame",
        use="Something new, premium or shiny is introduced; a title moment.",
        fields=(_Y, _PALETTE, ("from", "optional 'left' | 'right'")),
    ),
    part(
        "fx_spotlight",
        OV,
        (),
        "the frame dims except a soft ellipse on a target",
        use="'Look here' at a detail: a price on a page, a product in the hand.",
        fields=(*_TARGET, ("dim", "optional 0..0.9 darkness"), ("label", "optional short label")),
    ),
    part(
        "fx_arrow",
        OV,
        (),
        "a marker arrow draws itself onto a target",
        use="A detail is pointed out ('hier', 'genau dieser Preis').",
        fields=(_X, _Y, ("label", "optional label at the tail"), ("from", "optional side")),
    ),
    part(
        "fx_glyphs",
        OV,
        (),
        "reaction symbols (? ! €) pop up and float around the speaker",
        use="Doubt (?), surprise (!), money talk (€) in a humorous line.",
        fields=(_AMOUNT, _X, _Y, ("glyph", "'?' | '!' | '€' | '%'")),
    ),
    part(
        "fx_speed_lines",
        OV,
        (),
        "radial comic speed lines rush to the centre",
        use="A short comic surprise or punch moment.",
        fields=(_AMOUNT, _X, _Y),
    ),
    part(
        "fx_glint",
        OV,
        (),
        "four-point star glints twinkle on a target",
        use="Something new, clean or shiny; a product is shown off.",
        fields=(*_TARGET, _AMOUNT),
    ),
)

"""Catalog scene parts: charts family. Each part: skin ``sc_<name>.js`` on ``scene_kit.js``.

Specs carry only data a planner can lift from a facts table (one row per product, one column per
measure: Schuss, Kaliber mm, Brenndauer s, Effekthöhe m, Gewicht g, Preis EUR) or from spoken
numbers. Values may be numbers or German strings ("19,99 €", "1.183 g"); ``beats`` are local
seconds when the speech reaches item 1, 2, 3 ...
"""

from media_house.modules.motion_graphics_engine.domain.scene_part_model import (
    ScenePart,
    Stage,
    part,
)

S, F = Stage.SIDE, Stage.FULL

_BEATS = ("beats", "local seconds when the speech reaches item 1, 2, 3 (optional)")
_TITLE = ("title", "small caps headline, e.g. the measure ('Effekthöhe')")
_UNIT = ("unit", "unit of the values ('m', 's', '€'); default: the values' own suffix")
_APPROX = ("approx", "true when the values are rounded or estimated (shown with ≈)")
_NOTE = ("note", "short footnote, e.g. the source")
_HEAD = ("title", "full-screen headline (optional)")
_EYEBROW = ("eyebrow", "accent kicker above the title (optional)")
_TABLE = (
    ("columns", "measure headers, optionally led by the name header (like matrix)"),
    ("rows", "[[name, v1, v2, ...]] one row per product, values as in the facts table"),
)

PARTS: tuple[ScenePart, ...] = (
    part(
        "columns", S, ("columns",), "vertical columns of one measure, values on the marks",
        use="One measure is named for several products and their sizes are compared "
        "('30 Meter gegen 25 und 18'); the vertical twin of bars, best for 2-8 short names.",
        fields=(
            _TITLE, _UNIT,
            ("columns", "[{label, value, current?}] one column per product; current is lit"),
            _APPROX, _NOTE, _BEATS,
        ),
        catalog=("dat_animated_bar_chart",),
    ),
    part(
        "donut", S, ("slices",), "parts of a whole as a donut with a legend and shares",
        use="A whole is split into parts and the shares are said ('60 Prozent gehen für "
        "Batterien drauf', budget per category, assortment per brand).",
        fields=(
            ("title", "small caps headline (optional)"), _UNIT,
            ("slices", "[{label, value, current?}] the parts (more than 6: smallest summed)"),
            ("center", "{value?, label?} centre text; default: current share or the total"),
            _BEATS,
        ),
        catalog=("dat_pie_donut",),
    ),
    part(
        "line_chart", S, ("points",), "a series over time, glowing value tag rides the line end",
        use="A value changes over time and the speaker walks through it ('2022 noch 24,99, "
        "heute 19,99'): price history, sales per hour, a trend.",
        fields=(
            _TITLE, _UNIT,
            ("points", "[{label, value}] in time order; label is the time ('2023', '18 Uhr')"),
            ("callout", "short word over the final tag ('heute')"),
            _APPROX, _NOTE, ("beats", "local seconds when the line reaches point 1, 2, 3"),
        ),
        catalog=("dat_line_chart_glow",),
    ),
    part(
        "dot_plot", S, ("items",), "one dot per item on a shared axis that spans the data",
        use="Several products' values of one measure are close together and the spread "
        "matters ('alle zwischen 19 und 30 Millimeter Kaliber').",
        fields=(
            _TITLE, _UNIT,
            ("items", "[{label, value, current?}] up to 8 rows"),
            _APPROX, _NOTE, _BEATS,
        ),
        catalog=("ext_dot_plot",),
    ),
    part(
        "slope_chart", S, ("items",), "two values per item joined by a line (before -> after)",
        use="Each product has a before and an after, or two sources disagree ('im Prospekt "
        "24,99, am 31. nur noch 19,99'; Schuss laut Packung vs. gezählt).",
        fields=(
            ("title", "small caps headline (optional)"), _UNIT,
            ("left_label", "header of the first value column ('Prospekt', 'vorher')"),
            ("right_label", "header of the second value column ('31.12.', 'nachher')"),
            ("items", "[{label, from, to, current?}] up to 8"),
            _APPROX, _BEATS,
        ),
        catalog=("ext_slope_chart",),
    ),
    part(
        "treemap", S, ("items",), "shares of a whole as squarified tiles",
        use="Many parts of one whole are named and their relative size matters more than "
        "exact numbers (assortment per brand, budget across 5-12 items).",
        fields=(
            ("title", "small caps headline (optional)"), _UNIT,
            ("items", "[{label, value, current?}] up to 12; small tiles drop their text"),
            ("beats", "local seconds per item in spec order (optional)"),
        ),
        catalog=("ext_treemap",),
    ),
    part(
        "sparklines", S, ("rows",), "word-sized trend lines or histograms, one row per item",
        use="A course over time or a distribution is mentioned in passing for one or a few "
        "items ('der Preis fiel den ganzen Dezember', 'das Finale feuert am dichtesten').",
        fields=(
            ("title", "small caps headline (optional)"),
            ("kind", "'line' (trend, default) or 'bars' (histogram / events per interval)"),
            ("rows", "[{label, series: [numbers], value?, unit?, current?}] up to 6"),
            _BEATS,
        ),
        catalog=("ext_sparkline_histogram",),
    ),
    part(
        "receipt", S, ("items",), "a generic paper ticket printing line by line to the total",
        use="Prices of several bought items add up to a total ('19,99 plus zweimal 9,99 ... "
        "macht zusammen'); never a real shop's receipt layout, logo or tax data.",
        fields=(
            ("title", "header line on the slip (optional, no shop branding)"),
            ("items", "[{name, price, qty?}] up to 10, price in euro"),
            ("total", "{label?, value?} label default 'Summe'; value default sum of qty x price"),
            ("note", "small line under the total ('Beispielrechnung')"),
            ("beats", "local seconds per item line, then one for the total"),
        ),
        catalog=("dat_receipt_strip",),
    ),
    part(
        "venn", S, ("sets", "overlap"), "two or three overlapping sets and what they share",
        use="Two or three things are compared by what they have in common ('beide haben ... ', "
        "'gibt es bei ALDI und Lidl').",
        fields=(
            ("title", "small caps headline (optional)"),
            ("sets", "[{label, sub?}] 2 or 3 sets"),
            ("overlap", "what they share, set below the accent intersection"),
            ("beats", "local seconds per set, then one for the overlap"),
        ),
        catalog=("dat_venn_flowchart",),
    ),
    part(
        "flowchart", F, (), "steps, a yes/no question and its branches as linked cards",
        use="A procedure or a rule with a condition is explained ('erst die Kategorie prüfen; "
        "wenn F2, dann nur an Silvester'). Needs steps, a question or branches.",
        fields=(
            _HEAD, _EYEBROW,
            ("steps", "[text, ...] up to 4 numbered steps in order"),
            ("question", "the condition card the steps lead to (optional)"),
            ("branches", "[{label, text, current?}] up to 3 outcomes; label = the answer"),
            ("beats", "local seconds per card: steps, question, branches"),
        ),
        catalog=("dat_venn_flowchart",),
    ),
    part(
        "bump_chart", F, ("stages", "items"), "how the order of items changes across stages",
        use="Products are ranked in several categories in turn and the speaker follows who "
        "wins where ('bei Schuss vorn, beim Preis nur Dritter').",
        fields=(
            _HEAD, _EYEBROW,
            ("stages", "[label, ...] 2-7 categories or rounds (facts table columns)"),
            ("items", "[{name, ranks?: [..], values?: [..], current?}] ranks given or from values"),
            ("lower_wins", "stages where less is better (a price): ranks ascend"),
            ("beats", "local seconds per stage"),
        ),
        catalog=("ext_bump_chart",),
    ),
    part(
        "heatmap", F, ("columns", "rows"), "products x measures as a colour grid by strength",
        use="A whole facts table is summed up at once and the pattern matters more than each "
        "number ('wer ist wo stark'); 3-10 products, 2-6 measures.",
        fields=(
            *_TABLE,
            ("lower_wins", "columns where less is better (price): strongest tile = lowest"),
            _HEAD, _EYEBROW, ("beats", "local seconds per column"),
        ),
        catalog=("ext_heatmap",),
    ),
    part(
        "small_multiples", F, ("columns", "rows"), "one mini bar chart per measure, one grid",
        use="One product is followed across every measure of the facts table against the "
        "others ('und so schlägt sich der Phoenix überall').",
        fields=(
            *_TABLE,
            ("current", "row index or product name to light in every panel"),
            _HEAD, _EYEBROW, ("beats", "local seconds per measure panel"),
        ),
        catalog=("ext_small_multiples",),
    ),
    part(
        "sankey", F, ("flows",), "quantities flowing between stages, band width = amount",
        use="An amount is split and passed on ('von 240 € Budget gehen 120 zu ALDI, davon 60 in "
        "die Batterie'): budget -> shops -> products.",
        fields=(
            ("flows", "[{from, to, value}] node labels; columns follow the chain depth"),
            _UNIT,
            ("current", "a node label: its flows are lit"),
            _HEAD, _EYEBROW, ("beats", "local seconds per column"),
        ),
        catalog=("ext_sankey",),
    ),
    part(
        "versus", F, ("left", "right"), "two options head to head with butterfly rows",
        (0, 2),
        use="Exactly two products are compared directly ('Phoenix gegen Inferno'); optional "
        "cut-out pictures (left, right) and their facts as rows.",
        fields=(
            ("left", "{name, sub?, price?} first option (sub: shop or note)"),
            ("right", "{name, sub?, price?} second option"),
            ("rows", "[{label, left, right, win?}] win: 'left'|'right'|'high'|'low'"),
            ("title", "small headline above (optional)"),
            ("beats", "local seconds per row"),
        ),
        catalog=("dat_versus_split",),
    ),
)  # fmt: skip

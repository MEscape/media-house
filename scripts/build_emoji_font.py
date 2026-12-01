"""Build a colour-bitmap (CBDT/CBLC) emoji font from the Fluent Emoji 3D PNG pack.

    uv run python scripts/build_emoji_font.py [--pack DIR] [--out FILE] [--strike 160]

The pack is ``MediaHouseAssets/emoji`` (``index.json`` + ``fluent3d/<codepoint>.png``). The pinned
headless Chrome draws CBDT like it draws Noto's, so the font drops into the caption engine's emoji
slot. Single-codepoint emoji only (no ZWJ sequences, no skin tones, no flags). The picked groups
and keywords below are the ones a Short can use; widen ``KEYWORDS`` to add more.
"""

import argparse
import io
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from PIL import Image

PACK = Path.home() / "Documents" / "MediaHouseAssets" / "emoji"
GROUPS = ("Smileys & Emotion", "People & Body")
KEYWORDS = re.compile(
    r"fire|collision|firecracker|fireworks|sparkler|money|dollar|euro|banknote|coin|trophy|medal|"
    r"speaker|loudspeaker|megaphone|warning|cross mark|check mark|prohibited|no entry|stop|bomb|"
    r"rocket|high voltage|eyes|light bulb|package|wrapped gift|party popper|confetti|stopwatch|"
    r"alarm clock|racing car|star|sparkles|hundred|exclamation|question|shopping|label|hourglass|"
    r"bell|camera|phone|police car light|crown|gem|ear|brain|muscle|skull|ghost|alien|robot|hot|"
    r"cold|sun|moon|lightning|chart|magnifying|key|lock|bank|gift|balloon|candle|dynamite|tada|"
    r"clapper|microphone|headphone|handshake|clap|thumbs|pray|victory|ok hand|pointing|raised|"
    r"waving|folded|writing|flexed|heart",
    re.IGNORECASE,
)
UPEM = 2048
EM_ADVANCE = 1.2  # glyph width in em (Noto's bitmaps are 1.25)


def pick(pack: Path) -> list[dict]:
    rows = json.loads((pack / "index.json").read_text(encoding="utf-8"))["emojis"]
    single = [e for e in rows if "-" not in e["code"]]
    groups = ("Objects", "Symbols", "Activities", "Travel & Places")
    return [
        e
        for e in single
        if e["group"] in GROUPS or (e["group"] in groups and KEYWORDS.search(e["name"]))
    ]


def build(pack: Path, out: Path, strike: int) -> int:
    emojis = pick(pack)
    names = [".notdef", *(f"u{e['code'].upper()}" for e in emojis)]
    advance = round(UPEM * EM_ADVANCE)
    fb = FontBuilder(UPEM, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({int(e["code"], 16): f"u{e['code'].upper()}" for e in emojis})
    empty = TTGlyphPen(None).glyph()
    fb.setupGlyf(dict.fromkeys(names, empty))
    fb.setupHorizontalMetrics(dict.fromkeys(names, (advance, 0)))
    fb.setupHorizontalHeader(ascent=round(UPEM * 0.93), descent=-round(UPEM * 0.27))
    fb.setupNameTable({"familyName": "Fluent Emoji 3D", "styleName": "Regular"})
    fb.setupOS2(
        sTypoAscender=round(UPEM * 0.93),
        sTypoDescender=-round(UPEM * 0.27),
        usWinAscent=round(UPEM * 0.93),
        usWinDescent=round(UPEM * 0.27),
    )
    fb.setupPost()
    tmp = out.with_suffix(".base.ttf")
    fb.save(tmp)

    ppem = round(strike * 5 / 6)  # bitmap = 1.2 em wide
    if round(ppem * 0.93) > 127:  # SmallGlyphMetrics.BearingY is a signed byte
        raise SystemExit("strike too large: 160 px is the maximum for CBDT small metrics")
    bearing_y = round(ppem * 0.93)
    line = (
        '<sbitLineMetrics direction="{d}"><ascender value="{a}"/><descender value="{b}"/>'
        '<widthMax value="{w}"/><caretSlopeNumerator value="0"/><caretSlopeDenominator value="0"/>'
        '<caretOffset value="0"/><minOriginSB value="0"/><minAdvanceSB value="0"/>'
        '<maxBeforeBL value="0"/><minAfterBL value="0"/><pad1 value="0"/><pad2 value="0"/>'
        "</sbitLineMetrics>"
    )
    a, b = bearing_y, bearing_y - strike
    data, locs = [], []
    for i, e in enumerate(emojis, start=1):
        img = Image.open(pack / "fluent3d" / f"{e['code']}.png").convert("RGBA")
        img = img.resize((strike, strike), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        gname = names[i]
        data.append(
            f"<cbdt_bitmap_format_17 name={quoteattr(gname)}><SmallGlyphMetrics>"
            f'<height value="{strike}"/><width value="{strike}"/><BearingX value="0"/>'
            f'<BearingY value="{bearing_y}"/><Advance value="{strike}"/></SmallGlyphMetrics>'
            f"<rawimagedata>{buf.getvalue().hex()}</rawimagedata></cbdt_bitmap_format_17>"
        )
        locs.append(f"<glyphLoc name={quoteattr(gname)}/>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><ttFont>'
        f'<CBDT><header version="3.0"/><strikedata index="0">{"".join(data)}</strikedata></CBDT>'
        f'<CBLC><header version="3.0"/><strike index="0"><bitmapSizeTable>'
        f"{line.format(d='hori', a=a, b=b, w=strike)}{line.format(d='vert', a=a, b=b, w=strike)}"
        f'<colorRef value="0"/><startGlyphIndex value="1"/><endGlyphIndex value="{len(emojis)}"/>'
        f'<ppemX value="{ppem}"/><ppemY value="{ppem}"/><bitDepth value="32"/><flags value="1"/>'
        "</bitmapSizeTable>"
        f'<eblc_index_sub_table_1 imageFormat="17" firstGlyphIndex="1" '
        f'lastGlyphIndex="{len(emojis)}">'
        f"{''.join(locs)}</eblc_index_sub_table_1></strike></CBLC></ttFont>"
    )
    xml_path = out.with_suffix(".tables.ttx")
    xml_path.write_text(xml, encoding="ascii")
    font = TTFont(tmp)
    font.importXML(str(xml_path))
    font.save(out)
    tmp.unlink()
    xml_path.unlink()
    return len(emojis)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", type=Path, default=PACK)
    ap.add_argument("--out", type=Path, default=PACK / "FluentEmoji3D.ttf")
    ap.add_argument("--strike", type=int, default=160)
    args = ap.parse_args(argv)
    n = build(args.pack, args.out, args.strike)
    print(f"{n} emoji -> {args.out} ({args.out.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

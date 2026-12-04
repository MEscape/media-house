"""The recap picks the lines that carry the story, apart from each other, in the order said."""

from itertools import pairwise

from media_house.modules.vfx_engine.domain.highlights import Line, pick_highlights, score_line
from media_house.modules.vfx_engine.domain.montage import Moment, cut_list


def test_money_the_shop_and_questions_outscore_chatter() -> None:
    chatter = score_line("Also ich sage mal so wie das halt immer ist bei uns")
    assert score_line("Insgesamt 36 Artikel im Warenkorb für 512 Euro") > chatter
    assert score_line("Lohnt sich da der Aufpreis?") > chatter
    assert score_line("Krass") == 0.0  # too short to be a line


def test_a_long_rambling_sentence_is_not_a_punchy_line() -> None:
    long = "Wir haben dann noch " + "und noch einiges andere " * 6 + "Euro"
    assert score_line("Das sind 36 Euro") > score_line(long)


def _lines() -> list[Line]:
    texts = [
        (0.0, "Reichen 500 Euro für einen perfekten Silvesterabend?"),
        (6.0, "Das Finale von Albert hat es richtig in sich"),
        (9.0, "Wir haben 36 Artikel im Warenkorb"),
        (60.0, "Und das Finale kommt gleich zweimal"),
        (120.0, "Insgesamt 512 Euro im Warenkorb"),
    ]
    return [Line(t, t + 3, x) for t, x in texts]


def test_picks_are_apart_from_each_other_and_in_the_order_said() -> None:
    moments = pick_highlights(_lines(), count=3, min_apart=20.0)

    starts = [m.start for m in moments]
    assert starts == sorted(starts)
    assert all(b - a >= 20.0 for a, b in pairwise(starts))
    assert 0.0 in starts  # the hook of the earlier video counts
    assert max(m.score for m in moments) == 1.0


def test_cuts_in_time_order_tell_the_recap_in_order() -> None:
    moments = [Moment(start=s, length=1.4, score=sc) for s, sc in ((10, 0.9), (40, 0.2), (90, 0.6))]

    cuts = cut_list(moments, bpm=105, stages=((2.0, 2),), hold_beats=2.0, order="time")

    assert [c.start for c in cuts[:3]] == [10, 40, 90]

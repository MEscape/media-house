"""Products said in a take, found again in the long recordings."""

from media_house.modules.vfx_engine.domain.product_reel import (
    Hit,
    distinct_words,
    find_phrase,
    find_product,
    find_products,
    frequent,
    product_lines,
    spread,
    tokens,
)


def _words(text: str, step: float = 0.4, t0: float = 0.0) -> list[tuple[str, float, float]]:
    return [(w, t0 + i * step, t0 + i * step + 0.3) for i, w in enumerate(text.split())]


def test_a_price_ends_a_product_line() -> None:
    words = _words(
        "Funke Honey Badger 5 Euro. Argento Shell Rockets 38mm. 15,08 Euro. Insgesamt Quatsch."
    )
    lines = product_lines(words)
    assert [ln.name for ln in lines] == ["Funke Honey Badger", "Argento Shell Rockets 38mm"]
    assert lines[0].start == 0.0 and lines[0].end > lines[0].start


def test_counts_and_fillers_are_not_part_of_the_name() -> None:
    assert tokens("Zweimal die Argento Medusa 26,81") == ["argento", "medusa"]


def test_a_spelled_differently_name_is_found() -> None:
    takes = {"a": _words("das ist jetzt der Honey Badger ein Hammer", t0=30.0)}
    hit = find_product("Funke Honey Badger", takes)
    assert hit is not None and hit.take == "a" and 30.0 <= hit.at <= 31.5


def test_an_unknown_product_is_not_guessed() -> None:
    takes = {"a": _words("das ist ein ganz anderes Ding mit Raketen")}
    assert find_product("Funke Honey Badger", takes) is None


def test_the_best_recording_wins() -> None:
    takes = {
        "a": _words("Honey Rocket Badger"),
        "b": _words("Funke Honey Badger", t0=10.0),
    }
    hit = find_product("Funke Honey Badger", takes)
    assert hit is not None and hit.take == "b"


def test_the_same_second_is_not_shown_twice() -> None:
    hits = [Hit("a", 10.0, 1.0), Hit("a", 10.4, 0.9), Hit("b", 10.0, 1.0)]
    assert spread(hits) == [hits[0], hits[2]]


def test_a_bare_count_is_not_a_price_and_a_price_sentence_of_its_own_joins_its_name() -> None:
    words = _words(
        "Funke Superbeller 2 Tiger Bomb kompletter Schinken. 62,98 Euro. Honey Badger 5 Euro."
    )
    lines = product_lines(words)
    assert [ln.name for ln in lines] == [
        "Funke Superbeller 2 Tiger Bomb kompletter Schinken",
        "Honey Badger",
    ]
    assert lines[0].start == 0.0 and lines[0].end > lines[1].start - 1.0


def test_a_line_knows_where_its_name_is_said() -> None:
    words = _words("Funke Honey Badger 5 Euro. Argento Shell Rockets. 15,08 Euro.")
    first, second = product_lines(words)
    assert (first.name_start, first.name_end) == (words[0][1], words[2][2])
    assert (second.name_start, second.name_end) == (words[5][1], words[7][2])


def test_a_phrase_is_found_by_its_words() -> None:
    words = _words("Wir kommen auf 416 Euro und 40 Cent. Mit Steuern.")
    assert find_phrase(words, "auf 416 euro") == (words[2][1], words[4][2])
    assert find_phrase(words, "nicht da") is None


def test_the_make_and_the_count_are_not_said_for_a_product() -> None:
    words = _words(
        "Zweimal Smaragd von Argento 5 Euro. Argento Medusa 6 Euro. Argento Orchid 7 Euro. "
        "Funke Honey Badger 8 Euro."
    )
    lines = product_lines(words)
    makes = frequent(lines)
    assert "argento" in makes and "smaragd" not in makes
    assert [w[0] for w in distinct_words(lines[0], makes)] == ["Smaragd"]
    assert [w[0] for w in distinct_words(lines[3], makes)] == ["Funke", "Honey", "Badger"]


def test_a_long_name_is_cut_to_its_head() -> None:
    words = _words("Eins Zwei Drei Vier Fuenf Sechs 5 Euro.", step=0.5)
    line = product_lines(words)[0]
    # "Drei" ends at 1.3 s, more than 1.0 s after "Eins" began
    assert [w[0] for w in distinct_words(line, frozenset(), longest=1.0)] == ["Eins", "Zwei"]


def test_two_spoken_words_can_be_one_written_name() -> None:
    takes = {"a": _words("jetzt Tape Match von Black Box", t0=10.0)}
    assert find_product("Tapematch", takes) is not None
    assert find_product("Tiger Bomb", {"a": _words("Super Tigerbomb Funke")}) is not None


def test_every_place_a_product_is_named_is_a_candidate_best_first() -> None:
    takes = {
        "a": _words("das ist Medusa hier", t0=10.0) + _words("nochmal Medusa", t0=30.0),
        "b": _words("und Medusa dazu", t0=5.0),
    }
    hits = find_products("Medusa", takes)
    assert sorted((h.take, int(h.at // 10)) for h in hits) == [("a", 1), ("a", 3), ("b", 0)]


def test_the_same_breath_is_one_candidate() -> None:
    takes = {"a": _words("Medusa Medusa Medusa", t0=10.0)}
    assert len(find_products("Medusa", takes)) == 1

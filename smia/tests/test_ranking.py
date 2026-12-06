"""Unit tests for `adapters/_ranking.py` (examples-api tasks 4.4-4.7, 7.6,
7.7) — pure-Python, no database needed."""

from __future__ import annotations

from adapters._ranking import rank_candidates, rank_rows


def test_short_complete_sentence_outranks_long_one():
    rows = [
        (1, "news_2013", "Ælvespeilet i Porsgrunn har adoptert disse to kalvene som ble født i vinter.", 12),
        (2, "news_2013", "Kalven på bildet er to timer gammel.", 7),
    ]
    result = rank_candidates(rows, "kalv", limit=2)
    assert result[0]["text"] == "Kalven på bildet er to timer gammel."


def test_timestamp_prefixed_sentence_ranks_below_clean_one():
    rows = [
        (1, "news_2013", "01 mai 2013 10:38 Lettvin blir tungt for mange å forstå nå.", 9),
        (2, "news_2013", "Kalven ble født i natt.", 5),
    ]
    result = rank_candidates(rows, "kalv", limit=2)
    assert result[0]["text"] == "Kalven ble født i natt."


def test_multi_sentence_line_is_excluded():
    rows = [
        (1, "wikipedia_2014", "Kalven ble født i mai. Bonden var glad.", 8),
    ]
    assert rank_candidates(rows, "kalv", limit=10) == []


def test_url_bearing_line_is_excluded():
    rows = [
        (1, "web_2020", "Se mer om kalven på https://example.com/kalv her.", 8),
    ]
    assert rank_candidates(rows, "kalv", limit=10) == []


def test_no_alphabetical_bias_in_tie_breaking():
    # Equal-rank, equal-length candidates whose text happens to be
    # alphabetically ordered (A, B, C, D, E, ...) by row order/id — a
    # row-order tie-break would always return the "A..." set first.
    letters = "ABCDEFGHIJ"
    rows = [(i, "web_2020", f"{letter} kalv er fin i dag her.", 6) for i, letter in enumerate(letters)]
    result = rank_candidates(rows, "kalv", limit=3)
    initials = {c["text"][0] for c in result}
    assert initials != {"A"}


def test_ranking_is_reproducible():
    rows = [(i, "web_2020", f"Kalv nummer {i} er fin i dag.", 6) for i in range(20)]
    first = rank_candidates(rows, "kalv", limit=5)
    second = rank_candidates(rows, "kalv", limit=5)
    assert first == second


def test_limit_is_respected():
    rows = [(i, "tatoeba", f"Kalven løper fort i dag {i}.", 5) for i in range(10)]
    result = rank_candidates(rows, "kalv", limit=3)
    assert len(result) == 3


def test_prefer_short_puts_a_very_short_complete_sentence_first():
    """The spec's ranking requirement reads "strongly preferring short
    ones", with the scenario "a short complete sentence outranks a long
    one". The symmetric length curve inverted that below five words:
    `Du har rett.` scored -15 and came 54th of 89 live for `rett`,
    behind every eight-word sentence (acceptance T01)."""
    rows = [
        (1, "tatoeba", "Jeg skal begynne å jobbe rett etter skolen.", 8),
        (2, "tatoeba", "Du har rett.", 3),
    ]
    ranked = rank_rows(rows, "rett", {"rett"}, prefer_short=True)
    assert [r[2] for r in ranked][0] == "Du har rett."
    # The default is unchanged — a scraped corpus's short lines are
    # fragments and captions, not sentences.
    ranked = rank_rows(rows, "rett", {"rett"})
    assert [r[2] for r in ranked][0] == "Jeg skal begynne å jobbe rett etter skolen."


def test_prefer_short_still_rejects_junk_and_still_demotes_long_lines():
    rows = [
        (1, "tatoeba", "Du har rett.", 3),
        (2, "tatoeba", "Foto: Du har rett.", 4),
        (3, "tatoeba", "Han hadde rett i at det ikke var mulig å gjøre noe som helst med saken nå.", 18),
    ]
    ranked = [r[2] for r in rank_rows(rows, "rett", {"rett"}, prefer_short=True)]
    assert ranked[0] == "Du har rett."
    assert "Foto: Du har rett." not in ranked
    assert ranked[-1].startswith("Han hadde rett")


def test_the_exact_form_still_leads_whatever_the_length():
    """T03: no sentence lacking the whole word precedes one containing it,
    and the short-sentence bonus must not overturn that."""
    rows = [
        (1, "tatoeba", "Rettene var gode.", 3),
        (2, "tatoeba", "Jeg hadde rett til å si det.", 7),
    ]
    ranked = [r[2] for r in rank_rows(rows, "rett", {"rett"}, prefer_short=True)]
    assert ranked[0] == "Jeg hadde rett til å si det."

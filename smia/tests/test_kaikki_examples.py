"""Tests for the `kaikki` `/examples` adapter, rebuilt on design K1-K5
against the derived `kaikki_example` table (requires
`python -m scripts.import_kaikki` then `… import_kaikki_examples`)."""

from __future__ import annotations

import pytest

from adapters.kaikki_examples import KaikkiExamplesAdapter, form_match
from scripts.import_kaikki_examples import is_citation, is_morphology, looks_english, repair


@pytest.fixture
def adapter():
    return KaikkiExamplesAdapter()


def test_an_inflected_query_now_finds_the_lemmas_examples(adapter):
    # K1 — the old lookup was an exact headword match, so `mannen`
    # returned [].
    result = adapter.lookup({"query": "mannen", "lang": "nb", "limit": 5})
    assert result["candidates"]


def test_own_list_hits_carry_pos_and_full_text_hits_do_not(adapter):
    result = adapter.lookup({"query": "stille", "lang": "nb", "limit": 10})
    assert any("pos" in c for c in result["candidates"])
    assert all(c["type"] in ("example", "quotation") for c in result["candidates"])


def test_the_english_translation_is_reported_as_translations_en(adapter):
    result = adapter.lookup({"query": "mannen", "lang": "nb", "limit": 5})
    with_translation = [c for c in result["candidates"] if "translations" in c]
    assert with_translation
    for candidate in with_translation:
        assert set(candidate["translations"]) <= {"en", "de"}
        assert "translation" not in candidate


def test_every_candidate_carries_the_example_field_and_a_type(adapter):
    result = adapter.lookup({"query": "stille", "lang": "nb", "limit": 5})
    for candidate in result["candidates"]:
        assert candidate["example"]
        assert "text" not in candidate
        assert candidate["type"] in ("example", "quotation")


def test_unknown_word_is_empty_not_error(adapter):
    assert adapter.lookup({"query": "qzxnotaword999", "lang": "nb", "limit": 3}) == {"candidates": []}


# --- the source repairs (K3) and the English heuristic (K4) ----------------


def test_swapped_fields_are_repaired():
    # K3.1 — no translation, a non-year `ref` ending in `(Source)`.
    assert repair({"text": "the bus is late", "ref": "bussen er forsinket (Aftenposten)"}) == (
        "bussen er forsinket", "the bus is late",
    )


def test_a_year_ref_is_not_mistaken_for_a_swapped_field():
    assert repair({"text": "han kom hjem", "ref": "1992, Noen Forfatter (Boka)"})[0] == "han kom hjem"


def test_an_inline_dash_translation_is_split():
    assert repair({"text": "enpuklet kamel — dromedary"}) == ("enpuklet kamel", "dromedary")


def test_citations_and_morphology_fragments_are_dropped():
    assert is_citation("se https://example.org")
    assert is_morphology("hus → huset")
    assert is_morphology("hus + et")
    assert is_morphology("huset")
    assert repair({"text": "hus → huset"}) is None


def test_the_english_heuristic_runs_last_and_counts_only_unambiguous_words():
    assert looks_english("The man is here and that was with you")
    assert not looks_english("Mannen er her og det var med deg")
    # Ambiguous words are counted for neither language.
    assert not looks_english("to i a for in on man")


def test_form_match_is_word_boundary_and_case_insensitive():
    assert form_match("Stille vann har dypest grunn.", {"stille"})
    assert not form_match("Framstille noe.", {"stille"})

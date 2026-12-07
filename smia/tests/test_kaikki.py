"""Tests for the `kaikki` /inflections adapter against the real imported
dump (requires `python -m scripts.import_kaikki`), rebuilt on IF4-IF7."""

from __future__ import annotations

import pytest

from adapters.kaikki import KaikkiAdapter


@pytest.fixture
def adapter():
    return KaikkiAdapter()


def _lookup(adapter, query):
    return adapter.lookup({"query": query, "lang": "nb"})


def _of_pos(result, pos):
    return [c for c in result["candidates"] if c.get("pos") == pos]


def test_inflected_surface_form_matches_headword_entry(adapter):
    # "fablet" is listed only inside "fable"'s forms[], never as its own
    # kaikki_entry.word — exercises the headword-OR-forms[] reverse lookup.
    assert any(c["headword"] == "å fable" for c in _of_pos(_lookup(adapter, "fablet"), "verb"))


def test_presens_no_longer_swallows_the_present_participle(adapter):
    # IF7: it used to report `kaster / kastende`.
    verb = _of_pos(_lookup(adapter, "kaste"), "verb")[0]
    assert verb["paradigm"]["presens"] == "kaster"
    assert verb["paradigm"]["presens_partisipp"] == "kastende"


def test_adjective_flertall_is_the_plural_not_every_definite_form(adapter):
    # IF7: it used to report `lille / vesle / små / minste` for `liten`.
    adjective = _of_pos(_lookup(adapter, "liten"), "adjektiv")[0]
    assert adjective["paradigm"]["flertall"] == "små"
    assert adjective["paradigm"]["superlativ"] == "minst"


def test_a_single_past_participle_does_not_fill_the_neuter_and_plural_slots(adapter):
    verb = _of_pos(_lookup(adapter, "kaste"), "verb")[0]
    assert "perfektum_partisipp" in verb["paradigm"]
    assert "perfektum_partisipp_nøytrum" not in verb["paradigm"]
    assert "perfektum_partisipp_flertall" not in verb["paradigm"]


def test_a_noun_with_no_gender_column_is_either_article(adapter):
    # IF7: kaikki's `f or m`, not the `en` fallback.
    noun = _of_pos(_lookup(adapter, "bok"), "substantiv")[0]
    assert noun["paradigm"]["article"] == "en/ei"
    assert noun["headword"] == "en/ei bok"


def test_a_form_of_entry_is_redirected_to_its_lemma(adapter):
    # IF7: `lita` is "feminine singular of liten"; there is no `lita`
    # candidate of its own.
    candidates = _lookup(adapter, "lita")["candidates"]
    assert candidates
    assert all(c["headword"] != "lita" for c in candidates)
    assert any(c["headword"] == "liten" for c in candidates)


def test_an_alternative_form_entry_is_redirected(adapter):
    # One of the two `bok` nouns is "alternative form of bøk".
    lemmas = {c["headword"] for c in _lookup(adapter, "bok")["candidates"]}
    assert "en bøk" in lemmas


def test_multiple_forms_sharing_one_tag_set_are_all_kept(adapter):
    noun = _of_pos(_lookup(adapter, "hus"), "substantiv")[0]
    assert noun["paradigm"]["pl_def"] == "husa/husene"


def test_citation_form_resolves_bare_noun(adapter):
    assert any(c["headword"] == "en/ei bok" for c in _lookup(adapter, "ei bok")["candidates"])


def test_citation_form_resolves_via_forms_containment_arm(adapter):
    assert any("skinne" in c["headword"] for c in _lookup(adapter, "en skinner")["candidates"])


def test_unknown_word_is_empty_not_error(adapter):
    assert _lookup(adapter, "qzxnotaword999")["candidates"] == []


def test_capitalised_word_still_resolves(adapter):
    result = _lookup(adapter, "Mali")
    assert result["candidates"]
    assert all("Mali" in c["headword"] for c in result["candidates"])


def test_infinitiv_carries_a_and_perfektum_carries_har(adapter):
    paradigm = _of_pos(_lookup(adapter, "kaste"), "verb")[0]["paradigm"]
    assert paradigm["infinitiv"].startswith("å ")
    assert paradigm["perfektum"].startswith("har ")
    assert not paradigm["perfektum_partisipp"].startswith("har ")


def test_kaikkis_own_multi_word_headword_keeps_its_own_forms(adapter):
    # AF14: `ta opp` is a kaikki entry — no `<form> opp` built by suffixing.
    first = _lookup(adapter, "ta opp")["candidates"][0]
    assert first["headword"] == "å ta opp"
    assert first["paradigm"]["infinitiv"] == "å ta opp"


def test_the_adjective_headword_has_no_prefix(adapter):
    adjectives = _of_pos(_lookup(adapter, "liten"), "adjektiv")
    assert "liten" in [c["headword"] for c in adjectives]

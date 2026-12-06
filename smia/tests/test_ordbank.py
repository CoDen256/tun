"""Tests for the `ordbank` /inflections adapter against the real imported
data (requires `python -m scripts.import_ordbank`), rebuilt on design
IF4-IF7."""

from __future__ import annotations

import pytest

from adapters.ordbank import OrdbankAdapter


@pytest.fixture
def adapter():
    return OrdbankAdapter()


def _lookup(adapter, query):
    return adapter.lookup({"query": query, "lang": "nb"})


def _of_pos(result, pos):
    return [c for c in result["candidates"] if c.get("pos") == [pos]]


def test_every_candidate_carries_pos_as_a_list(adapter):
    for candidate in _lookup(adapter, "skinner")["candidates"]:
        assert isinstance(candidate["pos"], list)


def test_ambiguous_word_returns_multiple_candidates(adapter):
    candidates = _lookup(adapter, "skinner")["candidates"]
    poses = {p for c in candidates for p in c.get("pos", [])}
    assert {"verb", "substantiv"} <= poses


def test_the_verb_shape_grew_participles(adapter):
    verbs = _of_pos(_lookup(adapter, "kaste"), "verb")
    assert verbs
    paradigm = verbs[0]["paradigm"]
    assert paradigm["presens_partisipp"] == "kastende"
    assert paradigm["perfektum_partisipp"]
    assert paradigm["perfektum_partisipp_nøytrum"]
    assert paradigm["perfektum_partisipp_flertall"]


def test_variants_are_merged_into_the_slot_with_the_et_form_first(adapter):
    verbs = _of_pos(_lookup(adapter, "kaste"), "verb")
    assert verbs[0]["paradigm"]["preteritum"] == "kastet/kasta"


def test_a_lemmas_masculine_and_feminine_paradigms_merge(adapter):
    nouns = _of_pos(_lookup(adapter, "bok"), "substantiv")
    assert nouns
    assert nouns[0]["gender"] == ["en/ei"]
    assert nouns[0]["lemma"] == "en/ei bok"
    assert nouns[0]["paradigm"]["sg_def"] == "boken/boka"


def test_a_noun_lemma_is_its_article_plus_the_indefinite_singular(adapter):
    nouns = _of_pos(_lookup(adapter, "hus"), "substantiv")
    assert nouns[0]["lemma"] == "et hus"
    assert nouns[0]["gender"] == ["et"]
    assert nouns[0]["paradigm"]["sg_indef"] == "hus"


def test_the_noun_shape_is_exactly_the_five_slots(adapter):
    for candidate in _of_pos(_lookup(adapter, "hus"), "substantiv"):
        assert set(candidate["paradigm"]) == {"article", "sg_indef", "sg_def", "pl_indef", "pl_def"}


def test_a_degree_inflecting_adverb(adapter):
    adverbs = _of_pos(_lookup(adapter, "ofte"), "adverb")
    assert adverbs
    assert set(adverbs[0]["paradigm"]) == {"form", "komparativ", "superlativ"}


def test_a_non_core_word_class_gets_its_canonical_name_and_an_empty_paradigm(adapter):
    candidates = _lookup(adapter, "han")["candidates"]
    pronouns = [c for c in candidates if c.get("pos") == ["pronomen"]]
    assert pronouns
    assert pronouns[0]["paradigm"] == {}


def test_a_particle_verb_carries_its_particle_through_every_form(adapter):
    verbs = _of_pos(_lookup(adapter, "ta på"), "verb")
    assert verbs
    assert verbs[0]["lemma"] == "ta på"
    paradigm = verbs[0]["paradigm"]
    assert paradigm["infinitiv"] == "ta på"
    assert paradigm["presens"] == "tar på"
    assert paradigm["preteritum"] == "tok på"


def test_detected_reads_the_text(adapter):
    assert _lookup(adapter, "å stille")["detected"]["pos"] == "verb"
    assert _lookup(adapter, "ei jente")["detected"]["pos"] == "substantiv"
    assert _lookup(adapter, "ta (på)")["detected"]["lemma"] == "ta"
    assert "gender" not in _lookup(adapter, "ei jente")["detected"]


def test_unknown_word_is_empty_not_error(adapter):
    result = _lookup(adapter, "qzxnotaword999")
    assert result["candidates"] == []


def test_capitalised_word_still_resolves(adapter):
    result = _lookup(adapter, "Åbo")
    assert result["candidates"]
    assert all("Åbo" in c["lemma"] for c in result["candidates"])

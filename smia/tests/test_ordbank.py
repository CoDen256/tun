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
    return [c for c in result["candidates"] if c.get("pos") == pos]


def test_every_candidate_is_headword_pos_paradigm_with_a_scalar_pos(adapter):
    # AF1-AF4: no `lemma`, no `gender`, `pos` a string.
    for candidate in _lookup(adapter, "skinner")["candidates"]:
        assert list(candidate) == ["headword", "pos", "paradigm"]
        assert isinstance(candidate["pos"], str)


def test_ambiguous_word_returns_multiple_candidates(adapter):
    candidates = _lookup(adapter, "skinner")["candidates"]
    poses = {c["pos"] for c in candidates}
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
    assert nouns[0]["paradigm"]["article"] == "en/ei"
    assert nouns[0]["headword"] == "en/ei bok"
    assert nouns[0]["paradigm"]["sg_def"] == "boken/boka"


def test_a_noun_lemma_is_its_article_plus_the_indefinite_singular(adapter):
    nouns = _of_pos(_lookup(adapter, "hus"), "substantiv")
    assert nouns[0]["headword"] == "et hus"
    assert nouns[0]["paradigm"]["article"] == "et"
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
    pronouns = [c for c in candidates if c.get("pos") == "pronomen"]
    assert pronouns
    assert pronouns[0]["paradigm"] == {}


def test_a_particle_verb_carries_its_particle_through_the_finite_forms_only(adapter):
    # AF6: infinitiv/presens/preteritum/perfektum, and NO participle slot.
    verbs = _of_pos(_lookup(adapter, "ta opp"), "verb")
    assert verbs
    assert verbs[0]["headword"] == "å ta opp"
    paradigm = verbs[0]["paradigm"]
    assert paradigm == {
        "infinitiv": "å ta opp",
        "presens": "tar opp",
        "preteritum": "tok opp",
        "perfektum": "har tatt opp",
    }


def test_the_particle_comes_last_once_after_joined_variants():
    from adapters._paradigms import ParadigmBuilder

    b = ParadigmBuilder("glede", "verb")
    b.slots["infinitiv"] = ["glede"]
    b.slots["perfektum"] = ["gleda", "gledet", "gledd"]
    para = b.paradigm("seg")
    assert para["perfektum"] == "har gledet/gleda/gledd seg"
    assert para["infinitiv"] == "å glede seg"


def test_a_reflexive_particle_is_carried_and_the_complement_is_not(adapter):
    verb = _of_pos(_lookup(adapter, "å glede seg (over)"), "verb")[0]
    assert verb["paradigm"]["presens"] == "gleder seg"
    assert not any("over" in v for v in verb["paradigm"].values())
    assert "perfektum_partisipp" not in verb["paradigm"]


def test_infinitiv_carries_a_and_perfektum_carries_har(adapter):
    paradigm = _of_pos(_lookup(adapter, "kaste"), "verb")[0]["paradigm"]
    assert paradigm["infinitiv"] == "å kaste"
    assert paradigm["perfektum"].startswith("har ") and "kastet" in paradigm["perfektum"]
    assert paradigm["presens"] == "kaster" and not paradigm["preteritum"].startswith(("å ", "har "))
    assert not paradigm["perfektum_partisipp"].startswith("har ")


def test_verb_slots_come_in_the_canonical_order(adapter):
    paradigm = _of_pos(_lookup(adapter, "kaste"), "verb")[0]["paradigm"]
    assert list(paradigm) == [
        "infinitiv", "presens", "preteritum", "perfektum", "presens_partisipp",
        "perfektum_partisipp", "perfektum_partisipp_nøytrum", "perfektum_partisipp_flertall",
    ]


def test_identical_candidates_collapse_but_differing_homographs_stay(adapter):
    stille = _lookup(adapter, "stille")["candidates"]
    # `stille` is the form of adjective `still` AND the lemma `stille`:
    # distinct headwords, so two adjectives; the repeats among the
    # provider's paradigms are what collapse.
    adjectives = _of_pos({"candidates": stille}, "adjektiv")
    assert len({a["headword"] for a in adjectives}) == len(adjectives)
    verbs = _of_pos({"candidates": stille}, "verb")
    assert len(verbs) >= 2 and len({str(v["paradigm"]) for v in verbs}) == len(verbs)
    assert all(a != b for i, a in enumerate(stille) for b in stille[i + 1:])
    assert len(_of_pos(_lookup(adapter, "bok"), "substantiv")) == 2


@pytest.mark.parametrize("query,detected", [
    ("å stille opp (med)", {"pos": "verb", "lemma": "stille", "particle": "opp", "complement": "med"}),
    ("å legge seg ned", {"pos": "verb", "lemma": "legge", "particle": "seg ned"}),
    ("glede seg (over)", {"pos": "verb", "lemma": "glede", "particle": "seg", "complement": "over"}),
    ("ta opp", {"pos": "verb", "lemma": "ta", "particle": "opp"}),
    ("ei bok", {"pos": "substantiv", "lemma": "bok", "article": "ei"}),
    ("en/ei bok", {"pos": "substantiv", "lemma": "bok", "article": "en/ei"}),
    ("glad (i)", {"lemma": "glad", "complement": "i"}),
    ("kastet", {"lemma": "kastet"}),
])
def test_detected_reads_the_text_and_nothing_else(adapter, query, detected):
    assert _lookup(adapter, query)["detected"] == detected


def test_unknown_word_is_empty_not_error(adapter):
    result = _lookup(adapter, "qzxnotaword999")
    assert result["candidates"] == []


def test_capitalised_word_still_resolves(adapter):
    result = _lookup(adapter, "Åbo")
    assert result["candidates"]
    assert all("Åbo" in c["headword"] for c in result["candidates"])


def test_collapse_keeps_the_first_position_and_differing_paradigms():
    from adapters._paradigms import collapse_candidates

    a = {"headword": "stille", "pos": "adjektiv", "paradigm": {"positiv": "stille"}}
    b = {"headword": "å stille", "pos": "verb", "paradigm": {"infinitiv": "å stille", "preteritum": "stilte"}}
    c = {"headword": "å stille", "pos": "verb", "paradigm": {"infinitiv": "å stille", "preteritum": "stilet"}}
    assert collapse_candidates([a, b, dict(a), c, dict(b)]) == [a, b, c]

"""The `kaikki` /definitions and /expressions adapters (`senses-and-expressions`
SE11/SE12) against the real imported dump — requires `python -m
scripts.import_kaikki` on the current importer, same convention as
test_kaikki.py."""

from __future__ import annotations

import pytest

from adapters.kaikki_definitions import (
    KaikkiDefinitionsAdapter,
    KaikkiExpressionsAdapter,
    _labels,
)
from cache import UnsupportedPairError


def _defs(query):
    return KaikkiDefinitionsAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


def _exprs(query):
    return KaikkiExpressionsAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


def test_senses_are_items_with_aligned_english_examples():
    # SX26.
    candidates = _defs("rett")
    adjektiv = next(c for c in candidates if c["pos"] == "adjektiv")
    glosses = [v for i in adjektiv["definitions"] for v in i["definition"]["en"]]
    assert "right" in glosses and "straight" in glosses
    noun = next(c for c in candidates if c["pos"] == "substantiv")
    assert noun["gender"] == "en"
    assert {
        "definition": {"en": ["dish", "course (part of a meal)"]},
        "examples": [{"nb": "tre retters middag", "en": "three-course meal"}],
    } in noun["definitions"]


def test_form_of_senses_are_not_senses():
    # `rett` the verb is "imperative of rette" — no verb candidate at all.
    candidates = _defs("rett")
    assert not any(c["pos"] == "verb" for c in candidates)
    for c in candidates:
        for item in c["definitions"]:
            assert "imperative of" not in item["definition"]["en"]


def test_no_full_text_hit_can_appear():
    for c in _defs("rett"):
        for item in c["definitions"]:
            for example in item.get("examples", ()):
                assert "Kunden har alltid rett" not in example["nb"]


def test_etymologies_merge_and_labels_are_kaikkis_own():
    # SX27: two `stille` verb etymologies are one candidate; labels in
    # kaikki's own order; gender and inflection-only tags never labels.
    verbs = [c for c in _defs("stille") if c["pos"] == "verb"]
    assert len(verbs) == 1
    assert {
        "definition": {"en": ["to calm", "to still"]},
        "labels": ["transitive", "archaic", "medicine"],
        "examples": [{"nb": "han stillet det blødende såret", "en": "he stilled the bleeding wound"}],
    } in verbs[0]["definitions"]
    for c in _defs("stille"):
        for item in c["definitions"]:
            assert not {"indeclinable", "masculine"} & set(item.get("labels", ()))


def test_labels_fall_back_to_tags_and_topics_without_a_prefix():
    assert _labels({"tags": ["masculine", "colloquial"], "topics": ["sports"]}) == ["colloquial", "sports"]
    assert _labels({"raw_glosses": ["(transitive, archaic, medicine) to calm"], "tags": ["x"]}) == [
        "transitive", "archaic", "medicine",
    ]


def test_only_nb_is_supported():
    with pytest.raises(UnsupportedPairError):
        KaikkiDefinitionsAdapter().lookup({"query": "rett", "lang": "de"})
    with pytest.raises(UnsupportedPairError):
        KaikkiExpressionsAdapter().lookup({"query": "rett", "lang": "en"})


def test_expressions_are_the_derived_terms():
    # SX28: an expression that is an entry is filled; compounds are bare;
    # nothing outside the word's own derived lists is searched.
    by_text = {c["expression"]: c for c in _exprs("rett")}
    rett_og_slett = by_text["rett og slett"]
    assert rett_og_slett["pos"] == "adverb"
    assert any(
        i["definition"]["en"] == ["plainly and simply", "quite simply"]
        for i in rett_og_slett["definitions"]
    )
    assert by_text["loddrett"] == {"expression": "loddrett"}
    assert by_text["vannrett"] == {"expression": "vannrett"}
    assert "holde tunga rett i munnen" not in by_text


def test_expressions_of_ta():
    # SX29.
    by_text = {c["expression"]: c for c in _exprs("ta")}
    assert by_text["ta vare på"]["definitions"]
    assert by_text["ta knekken på"]["definitions"]
    assert by_text["godta"] == {"expression": "godta"}
    assert "ta det rolig" not in by_text


def test_english_glosses_leaking_into_derived_are_not_expressions():
    # `sense-synonym-lists` SY4, design.md's `falle` example: kaikki's own
    # `derived` list mixes genuine derived terms with stray English glosses
    # and context words that contain no form of the headword at all.
    by_text = {c["expression"]: c for c in _exprs("falle")}
    for stray in (
        "fall", "fallen", "ramshackle", "noen", "be discontinued",
        "break down", "tumble down", "fall down", "coincide with",
        "settle down", "cease to apply", "turn out well",
    ):
        assert stray not in by_text, stray
    for kept in ("forfalle", "overfalle", "falle bort", "falle sammen"):
        assert kept in by_text, kept
    assert "falleferdig" in by_text
    assert "falleferdig = tumbledown" not in by_text

"""Tests for the `dictcc_static` adapter (tasks 3.4-3.5) against the real
imported data — requires `python -m scripts.import_dictcc_static` to have
been run against the test database first, same convention as
test_ordbank.py/test_kaikki.py."""

from __future__ import annotations

import pytest

from adapters.dictcc_static import DictccStaticAdapter, UnsupportedPairError
from scripts.import_dictcc_static import _clean


@pytest.fixture
def adapter():
    return DictccStaticAdapter()


def test_clean_strips_leading_infinitive_marker_for_verbs():
    assert _clean("å komme") == "komme"
    assert _clean("å komme over") == "komme over"


def test_clean_strips_trailing_annotation_and_leading_marker_together():
    assert _clean("å være {verb} [aux.]") == "være"


def test_clean_leaves_non_verb_terms_unaffected():
    assert _clean("Haus {n}") == "Haus"
    assert _clean("hus") == "hus"


def test_lookup_finds_verb_by_bare_infinitive_without_marker(adapter):
    # "komme" is stored as "å komme" in the raw dump (task 4) — the query
    # must match the bare infinitive, same as dictcc_api already does.
    result = adapter.lookup({"query": "komme", "lang_from": "nb", "lang_to": "en"})
    assert any("come" in c["text"].lower() for c in result["candidates"])


def test_lookup_strips_grammar_annotation_from_query_but_not_answer(adapter):
    # "Haus" is stored as "Haus {n}" in the raw dump — the query must match
    # the bare lemma while the returned answer keeps its own annotation.
    result = adapter.lookup({"query": "Haus", "lang_from": "de", "lang_to": "en"})
    assert result["candidates"]
    assert all(c["text"] != "" for c in result["candidates"])
    assert any("context" in c for c in result["candidates"])


def test_lookup_both_directions_of_a_pair(adapter):
    forward = adapter.lookup({"query": "hus", "lang_from": "nb", "lang_to": "en"})
    assert any(c["text"].lower() == "house" for c in forward["candidates"])
    backward = adapter.lookup({"query": "house", "lang_from": "en", "lang_to": "nb"})
    assert backward["candidates"]


def test_unknown_word_returns_empty_candidates(adapter):
    result = adapter.lookup({"query": "qzxnotaword999", "lang_from": "nb", "lang_to": "en"})
    assert result == {"candidates": []}


def test_unsupported_pair_raises(adapter):
    with pytest.raises(UnsupportedPairError):
        adapter.lookup({"query": "hus", "lang_from": "nb", "lang_to": "fr"})


def test_citation_form_resolves_bare_noun(adapter):
    # norwegian-input-normalization task 6.3: "et hus" resolves to the
    # translations filed under "hus" via the `= ANY(:variants)` predicate.
    result = adapter.lookup({"query": "et hus", "lang_from": "nb", "lang_to": "en"})
    assert any(c["text"].lower() == "house" for c in result["candidates"])


def test_capitalised_word_still_resolves(adapter):
    # norwegian-input-normalization task 6.4: case folding is additive,
    # never a replacement — a capitalised headword still resolves on its
    # as-given variant.
    result = adapter.lookup({"query": "Aage", "lang_from": "nb", "lang_to": "en"})
    assert result["candidates"]


# --- ST1-ST4: the shared parser, dump order, word classes, subject tags ----


def test_only_the_exact_headword_survives(adapter):
    # ST1 feeds the dump rows through dictcc_api's T1 filter: compounds
    # (`e-bok`, `grønt lys`) and sentences are dropped.
    result = adapter.lookup({"query": "lys", "lang_from": "nb", "lang_to": "en"})
    assert [c["text"] for c in result["candidates"]] == ["bright", "fair [om farge]", "light"]


def test_pos_is_a_list_and_gender_is_a_list_of_articles(adapter):
    result = adapter.lookup({"query": "fyr", "lang_from": "nb", "lang_to": "de"})
    assert all(isinstance(c["pos"], list) for c in result["candidates"])
    assert all(isinstance(c["gender"], list) for c in result["candidates"] if "gender" in c)
    assert {tuple(c.get("gender") or ()) for c in result["candidates"]} == {("en",), ("et",)}
    for candidate in result["candidates"]:
        for article in candidate.get("gender") or ():
            assert article in ("en", "ei", "et", "en/ei")


def test_pos_gender_groups_are_contiguous(adapter):
    result = adapter.lookup({"query": "fyr", "lang_from": "nb", "lang_to": "de"})
    keys = [(tuple(c.get("pos") or ()), tuple(c.get("gender") or ())) for c in result["candidates"]]
    runs = [k for i, k in enumerate(keys) if i == 0 or keys[i - 1] != k]
    assert len(runs) == len(set(runs)), "a (pos, gender) group must be contiguous"


def test_subject_tags_go_to_context_and_never_to_the_text(adapter):
    # ST4: `[naut.]` is a subject area, not a sense.
    result = adapter.lookup({"query": "fyr", "lang_from": "nb", "lang_to": "en"})
    lighthouse = next(c for c in result["candidates"] if c["text"] == "lighthouse")
    assert "naut." in lighthouse["context"]
    assert "naut." not in lighthouse["text"]


def test_annotations_never_reach_the_text(adapter):
    result = adapter.lookup({"query": "fyr", "lang_from": "nb", "lang_to": "de"})
    for candidate in result["candidates"]:
        assert "{" not in candidate["text"] and "[ugs.]" not in candidate["text"]


def test_an_adj_adv_row_counts_for_both_parts_of_speech(adapter):
    # ST3: so a `pos: adverb` hint finds it as well as `pos: adjektiv`.
    from adapters._dictcc_terms import entry_pos_list

    assert entry_pos_list("adj adv") == ["adjektiv", "adverb"]
    assert entry_pos_list("adj past-p") == ["adjektiv"]
    # ST3 again: the BARE participles are `adjektiv` too, so a participle
    # row is promotable by a `pos: adjektiv` hint.
    assert entry_pos_list("past-p") == ["adjektiv"]
    assert entry_pos_list("pres-p") == ["adjektiv"]
    assert entry_pos_list("") == []

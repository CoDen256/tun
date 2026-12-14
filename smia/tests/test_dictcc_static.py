"""Tests for the `dictcc_static` adapter against the real
imported data — requires `python -m scripts.import_dictcc_static` to have
been run against the test database first, same convention as
test_ordbank.py/test_kaikki.py."""

from __future__ import annotations

import pytest

from adapters.dictcc_static import DictccStaticAdapter, DictccStaticExpressionsAdapter
from cache import UnsupportedPairError
from scripts.import_dictcc_static import _clean


@pytest.fixture
def adapter():
    return DictccStaticAdapter()


def _words(result, lang="en"):
    """Every `definition.<lang>` entry across a /definitions result (SE2
    shape; SY1: the field is a list, never a joined string)."""
    return [
        value
        for c in result["candidates"]
        for item in c["definitions"]
        if lang in item.get("definition", {})
        for value in item["definition"][lang]
    ]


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
    result = adapter.lookup({"query": "komme", "lang": "nb"})
    assert any("come" in w.lower() for w in _words(result))


def test_both_norwegian_pairs_are_read(adapter):
    # SE14: `lang: nb` reads NO-EN and NO-DE. SE15 (amended 2026-12-09): a
    # candidate with exactly one word per language has ONE `{en, de}` item;
    # otherwise every item holds one language.
    result = adapter.lookup({"query": "hus", "lang": "nb"})
    assert "house" in [w.lower() for w in _words(result, "en")]
    assert "Haus" in _words(result, "de")
    for c in result["candidates"]:
        defs = [item["definition"] for item in c["definitions"]]
        if any(len(d) == 2 for d in defs):
            assert len(defs) == 1
        else:
            assert all(len(d) == 1 for d in defs)


def test_unknown_word_returns_empty_candidates(adapter):
    result = adapter.lookup({"query": "qzxnotaword999", "lang": "nb"})
    assert result == {"candidates": []}


def test_only_nb_is_supported(adapter):
    with pytest.raises(UnsupportedPairError):
        adapter.lookup({"query": "Haus", "lang": "de"})


def test_citation_form_resolves_bare_noun(adapter):
    # norwegian-input-normalization task 6.3: "et hus" resolves to the
    # translations filed under "hus" via the `= ANY(:variants)` predicate.
    result = adapter.lookup({"query": "et hus", "lang": "nb"})
    assert "house" in [w.lower() for w in _words(result)]


def test_capitalised_word_still_resolves(adapter):
    # norwegian-input-normalization task 6.4: case folding is additive,
    # never a replacement — a capitalised headword still resolves on its
    # as-given variant.
    result = adapter.lookup({"query": "Aage", "lang": "nb"})
    assert result["candidates"]


def test_gender_is_a_candidate_field_and_labels_are_plain(adapter):
    # SE2 / SX05: `fyr {m} [mann] [uform.]` -> gender `en` + plain labels.
    result = adapter.lookup({"query": "fyr", "lang": "nb"})
    en = [c for c in result["candidates"] if c.get("gender") == "en"]
    assert en and en[0]["pos"] == "substantiv"
    # The `[mann]` bracket is a gloss now (SE17), so it is a definition
    # value, not a label; guy/Typ/Kerl/Bursche share it and merge.
    guy = next(i for i in en[0]["definitions"] if i["definition"].get("en") == ["guy"])
    assert guy["labels"] == ["uform.", "coll.", "ugs."]
    assert "mann" in guy["definition"]["nb"]
    for c in result["candidates"]:
        for item in c["definitions"]:
            for label in item.get("labels", []):
                assert not set(label) & set("[]{}")


def test_expressions_are_multi_word_entries_written_as_dictcc_writes_them():
    # SE15 / SX33: one item merging en+de, never `audio` (the dump has none).
    result = DictccStaticExpressionsAdapter().lookup({"query": "stille", "lang": "nb"})
    by_text = {c["expression"]: c for c in result["candidates"]}
    assert by_text["Sitt stille!"]["definitions"] == [
        {"definition": {"en": ["Sit still!"], "de": ["Sitz still!"]}}
    ]
    assert "Stille vann har dypest grunn." in by_text
    assert "stille" not in by_text and "å stille" not in by_text
    assert all("audio" not in c for c in result["candidates"])
    # At most one UNcomplemented item per expression; since
    # `dictionary-adapter-afterfixes` AF2 a stripped object slot adds an
    # item of its own (`å stille opp` + `complement: "noe"`).
    assert all(
        len([i for i in c.get("definitions", []) if not i.get("complement")]) <= 1
        for c in result["candidates"]
    )


# --- ST1-ST4: the shared parser, dump order, word classes, subject tags ----
#
# The candidate SHAPE these produce is `/definitions`' now
# (`definitions-split` DF1) and is asserted in tests/test_definitions.py.
# What stays here is what belongs to this adapter alone.


def test_only_the_exact_headword_survives(adapter):
    # ST1 feeds the dump rows through the shared exact-headword filter:
    # compounds (`e-bok`, `grønt lys`) and sentences are dropped.
    result = adapter.lookup({"query": "lys", "lang": "nb"})
    # `fair [pale]`: the gloss is a definition value of its own word (SE17),
    # a list entry beside `fair`, never joined (SY3).
    assert sorted(_words(result)) == ["bright", "fair", "light", "pale"]
    assert all(c["entry"] == "lys" for c in result["candidates"])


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

"""Tests for the `ordbokene` `/examples` adapter, rebuilt on design
O1-O7. `_resolve`/`_walk` are pure functions tested directly; the live
round trip mirrors the network-skip pattern used elsewhere."""

from __future__ import annotations

import pytest

from adapters._examples import EXAMPLE, EXPRESSION
from adapters.ordbokene_examples import OrdbokeneExamplesAdapter, _resolve, _walk
from cache import ProviderLookupError


def test_placeholder_resolved_from_single_item():
    assert _resolve("slakte en $", [{"text": "kalv"}]) == "slakte en kalv"


def test_no_placeholder_is_verbatim():
    assert _resolve("både kua og kalven står i fjøset", []) == "både kua og kalven står i fjøset"


def test_multiple_placeholders_resolved_in_order():
    assert _resolve("om folk: $, $", [{"text": "flink"}, {"text": "rask"}]) == "om folk: flink, rask"


def test_mismatched_placeholder_count_is_skipped():
    assert _resolve("slakte en $", []) is None
    assert _resolve("om folk: $, $", [{"text": "flink"}]) is None


def test_an_entity_placeholder_is_expanded():
    # O2: `$` with an `entity` item is the word class, not a lemma.
    assert _resolve("brukt som $:", [{"type_": "entity", "id": "adv"}]) == "brukt som adverb:"


def test_all_explanations_of_a_definition_join_into_the_sense():
    elements = [
        {"type_": "explanation", "content": "stanse"},
        {"type_": "explanation", "content": "stagge"},
        {"type_": "example", "quote": {"content": "stille sulten", "items": []}},
    ]
    out = []
    _walk(elements, None, "verb", out)
    assert out == [("stille sulten", [], "stanse; stagge", "verb")]


def test_a_pos_switch_note_becomes_the_examples_pos_not_their_sense():
    # O3 — `brukt som adverb:` is not sense text.
    elements = [
        {"type_": "explanation", "content": "rask"},
        {
            "type_": "definition",
            "elements": [
                {"type_": "explanation", "content": "brukt som adverb:"},
                {"type_": "example", "quote": {"content": "han løp fort", "items": []}},
            ],
        },
    ]
    out = []
    _walk(elements, None, "adjektiv", out)
    assert out == [("han løp fort", [], "rask", "adverb")]


def test_an_explanation_that_is_only_an_unresolvable_placeholder_is_dropped():
    elements = [
        {"type_": "explanation", "content": "$", "items": []},
        {"type_": "example", "quote": {"content": "en kalv", "items": []}},
    ]
    out = []
    _walk(elements, "outer", None, out)
    assert out == [("en kalv", [], "outer", None)]


def test_nested_sub_definition_example_inherits_the_nearest_sense():
    elements = [
        {"type_": "explanation", "content": "outer sense"},
        {
            "type_": "definition",
            "elements": [
                {"type_": "explanation", "content": "inner sense"},
                {"type_": "example", "quote": {"content": "en kalv", "items": []}},
            ],
        },
    ]
    out = []
    _walk(elements, None, None, out)
    assert out == [("en kalv", [], "inner sense", None)]


def _live(query, limit=10):
    try:
        return OrdbokeneExamplesAdapter().lookup({"query": query, "lang": "nb", "limit": limit})
    except ProviderLookupError:
        pytest.skip("ord.uib.no not reachable")


def test_live_lookup_carries_pos_type_and_sense():
    result = _live("kalv")
    assert result["candidates"]
    for candidate in result["candidates"]:
        assert candidate["type"] in (EXAMPLE, EXPRESSION)
        assert "text" not in candidate
        assert candidate["example"]
    assert any(c.get("pos") == ["substantiv"] for c in result["candidates"])


def test_live_sub_articles_become_expressions_that_lead():
    result = _live("stille")
    expressions = [c for c in result["candidates"] if c["type"] == EXPRESSION]
    assert expressions, "ordbokene files `stille seg`, `gå stille i dørene` … as sub-articles"
    assert result["candidates"][0]["type"] == EXPRESSION
    with_examples = [c for c in expressions if c.get("expression_examples")]
    assert with_examples, "a sub-article's own examples travel with it, not as candidates"


def test_live_no_sense_is_a_bare_placeholder():
    for candidate in _live("stille")["candidates"]:
        assert candidate.get("sense") != "$"

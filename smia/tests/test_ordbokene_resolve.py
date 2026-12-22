"""`adapters/_ordbokene.resolve` — placeholder resolution shared by the
ordbokene `/definitions` and `/expressions` adapters. Ported from the
deleted `test_ordbokene_examples.py` (senses-and-expressions task 1.3)."""

from __future__ import annotations

import json
import pathlib

import pytest

from adapters import _ordbokene
from adapters._ordbokene import resolve

_CONCEPTS = pathlib.Path(__file__).parent / "fixtures" / "ordbokene" / "concepts_bm.json"


@pytest.fixture(autouse=True)
def seeded_concepts(monkeypatch):
    """`ordbokene-definitions` OB9 — abbreviation expansion now comes from
    ordbokene's published concepts table instead of a 12-entry map written
    by hand here. Seeding it from a recording keeps these pure-function
    tests offline, as they were when the map was local."""
    table = json.loads(_CONCEPTS.read_text())["concepts"]
    monkeypatch.setitem(_ordbokene._CONCEPTS, "bm", table)


def test_placeholder_resolved_from_single_item():
    assert resolve("slakte en $", [{"text": "kalv"}]) == "slakte en kalv"


def test_no_placeholder_is_verbatim():
    assert resolve("både kua og kalven står i fjøset", []) == "både kua og kalven står i fjøset"


def test_multiple_placeholders_resolved_in_order():
    assert resolve("om folk: $, $", [{"text": "flink"}, {"text": "rask"}]) == "om folk: flink, rask"


def test_mismatched_placeholder_count_is_skipped():
    assert resolve("slakte en $", []) is None
    assert resolve("om folk: $, $", [{"text": "flink"}]) is None


def test_an_entity_placeholder_is_expanded():
    # O2: `$` with an `entity` item is the word class, not a lemma.
    assert resolve("brukt som $:", [{"type_": "entity", "id": "adv"}]) == "brukt som adverb:"


def test_abbreviations_outside_the_old_hand_map_are_expanded():
    # The defect `ordbokene-definitions` OB9 fixes: the map this adapter used
    # to carry held the 12 part-of-speech ids and fell back to the RAW ID on
    # a miss, so sense text read `t_forsk_f` and `e_l` literally.
    assert resolve("$", [{"type_": "entity", "id": "t_forsk_f"}]) == "til forskjell fra"
    assert resolve("$", [{"type_": "entity", "id": "e_l"}]) == "eller lignende"
    assert resolve("$", [{"type_": "entity", "id": "overf"}]) == "i overført betydning"


def test_an_unknown_abbreviation_still_degrades_to_the_id():
    # A visible gap, never a guess — and never a failed lookup.
    assert resolve("$", [{"type_": "entity", "id": "zzz_not_a_concept"}]) == "zzz_not_a_concept"


def test_an_article_reference_resolves_to_the_lemma_alone():
    # The `hgno`/`definition_order` fields ordbokene publishes beside a
    # reference are never read (OB2) — on either kind.
    item = {"type_": "article_ref", "article_id": 1, "definition_order": 2,
            "lemmas": [{"type_": "lemma", "hgno": 2, "lemma": "stanse"}]}
    assert resolve("$", [item]) == "stanse"


@pytest.mark.parametrize("type_", ["grammar", "domain", "something_new"])
def test_any_id_only_item_expands_by_id(type_):
    # `ordbokene-sense-splitting` OS6
    assert resolve("brukt som $", [{"type_": type_, "id": "adv"}]) == "brukt som adverb"

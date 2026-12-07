"""The cross-kind contract (provider-contract-unify D2/D2b/D2c/D3/D4):
one request vocabulary, `pos` as a canonical list, gender as an article,
and a `pos` hint that orders without filtering and without re-hitting the
provider."""

from __future__ import annotations

import pytest
from flask import Flask
from pyservice.auth import register_auth

from gender import article_for, gender_matches, merge_articles
from norwegian import parse_query
from ordering import order_candidates
from pos import CANONICAL_POS, InvalidPosHintError, canonical_pos, canonical_pos_list, parse_pos_hint
from registry import registry
from routes.generic import register_lookup_routes

AUTH = {"Authorization": "Bearer test-token"}


def test_the_vocabulary_is_the_thirteen_values():
    assert CANONICAL_POS == (
        "substantiv", "verb", "adjektiv", "adverb", "preposisjon",
        "konjunksjon", "subjunksjon", "pronomen", "determinativ",
        "interjeksjon", "egennavn", "tallord", "uttrykk",
    )


def test_the_either_article_class_pairs_with_both_articles():
    """`en/ei` is ONE class a noun belongs to, not a third article: a noun
    marked `en/ei` is taken by `en` and by `ei`, and a hint of `en/ei`
    (a query written `en/ei bok`) is satisfied by either. Both directions,
    because `lexin`'s `bok` is `["en/ei"]` while the query says `ei`."""
    assert gender_matches("en", ["en/ei"])
    assert gender_matches("ei", ["en/ei"])
    assert gender_matches("en/ei", ["en"])
    assert gender_matches("en/ei", ["ei"])
    assert gender_matches("en/ei", ["en/ei"])
    # `et` is its own class in both directions.
    assert not gender_matches("et", ["en/ei"])
    assert not gender_matches("en/ei", ["et"])


@pytest.mark.parametrize(
    "tag,expected",
    [
        ("noun", "substantiv"), ("NOUN", "substantiv"), ("subst", "substantiv"),
        ("verb_no_partisipp", "verb"), ("VB", "verb"), ("adj", "adjektiv"),
        ("adv", "adverb"), ("CCONJ", "konjunksjon"), ("SCONJ", "subjunksjon"),
        ("pron", "pronomen"), ("det", "determinativ"), ("intj", "interjeksjon"),
        ("name", "egennavn"), ("num", "tallord"), ("phrase", "uttrykk"),
        ("prefix", None), ("symbol", None), ("", None), (None, None),
    ],
)
def test_source_tags_map_onto_the_vocabulary(tag, expected):
    assert canonical_pos(tag) == expected


def test_a_multi_value_tag_can_yield_both_values():
    assert canonical_pos_list("adj adv") == ["adjektiv", "adverb"]
    assert canonical_pos("adj adv") == "adjektiv"


def test_pos_hint_accepts_a_value_or_a_list_and_rejects_anything_else():
    assert parse_pos_hint("verb") == ["verb"]
    assert parse_pos_hint(["verb", "substantiv"]) == ["verb", "substantiv"]
    assert parse_pos_hint(None) == []
    with pytest.raises(InvalidPosHintError):
        parse_pos_hint("noun")


def test_gender_is_an_article():
    assert article_for("{m}") == "en"
    assert article_for("f") == "ei"
    assert article_for("n") == "et"
    assert article_for("m/f") == "en/ei"
    assert merge_articles(["en", "ei"]) == "en/ei"
    assert gender_matches("en", "en/ei")
    assert gender_matches("ei", "en/ei")
    assert not gender_matches("et", "en")
    assert not gender_matches(None, "en")
    # A candidate's `gender` is a LIST of articles (candidate-contract,
    # amended 2026-12-06), so the hint matches against the list and never
    # against a pre-joined string like `"en / et"` — which is what made
    # the gender tiebreak silently never fire.
    assert gender_matches("en", ["en"])
    assert gender_matches("et", ["en", "et"])
    assert gender_matches("ei", ["en/ei"])
    assert not gender_matches("ei", ["en", "et"])
    assert not gender_matches("en", ["en / et"])


@pytest.mark.parametrize(
    "query,base,article,pos,particle,complement",
    [
        ("ta (på)", "ta", None, None, None, "på"),
        ("å stille", "stille", None, "verb", None, None),
        ("ei jente", "jente", "ei", "substantiv", None, None),
        ("en/ei bok", "bok", "en/ei", "substantiv", None, None),
        ("et ting", "ting", "et", "substantiv", None, None),
        ("stille om", "stille om", None, "verb", "om", None),
        ("glede seg", "glede seg", None, "verb", "seg", None),
        ("å legge seg ned", "legge seg ned", None, "verb", "seg ned", None),
        ("å stille opp (med)", "stille opp", None, "verb", "opp", "med"),
        ("glad (i)", "glad", None, None, None, "i"),
        # a particle outside the old TRAILING_PARTICLES list still reads
        ("stikke innom", "stikke innom", None, "verb", "innom", None),
        ("kastet", "kastet", None, None, None, None),
    ],
)
def test_parse_query_reads_the_note_text(query, base, article, pos, particle, complement):
    parsed = parse_query(query)
    assert (parsed.base, parsed.article, parsed.pos, parsed.particle, parsed.complement) == (
        base, article, pos, particle, complement,
    )


def _cands():
    return [
        {"text": "guy", "pos": ["substantiv"], "gender": ["en"]},
        {"text": "lighthouse", "pos": ["substantiv"], "gender": ["et"]},
        {"text": "to light", "pos": ["verb"]},
    ]


def test_the_hint_orders_and_never_filters():
    ordered = order_candidates(_cands(), ["verb"], None)
    assert [c["text"] for c in ordered] == ["to light", "guy", "lighthouse"]
    assert len(ordered) == len(_cands())


def test_the_article_orders_within_a_pos():
    ordered = order_candidates(_cands(), [], "et")
    assert [c["text"] for c in ordered] == ["lighthouse", "guy", "to light"]


def test_groups_stay_contiguous():
    cands = [
        {"text": "a", "pos": ["substantiv"], "gender": ["en"]},
        {"text": "b", "pos": ["substantiv"], "gender": ["en"]},
        {"text": "c", "pos": ["verb"]},
    ]
    ordered = order_candidates(cands, ["verb"], None)
    assert [c["text"] for c in ordered] == ["c", "a", "b"]


def test_no_hint_is_the_providers_own_order():
    assert order_candidates(_cands(), [], None) == _cands()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    app = Flask(__name__)
    register_auth(app)

    def extract_input(body):
        if "gender" in body:
            raise ValueError("unknown field: gender")
        if "query" not in body:
            raise ValueError("query is required")
        return {"query": body["query"]}

    register_lookup_routes(app, "testkind", extract_input)
    return app.test_client()


class _Counting:
    def __init__(self):
        self.calls = 0

    def lookup(self, input_dict):
        self.calls += 1
        return {"candidates": [
            {"text": "en", "pos": ["substantiv"]},
            {"text": "to", "pos": ["verb"]},
        ]}


def test_the_hint_is_not_part_of_the_cache_identity(client):
    adapter = _Counting()
    registry.register("testkind", "p", adapter)

    first = client.post("/testkind", json={"query": "stille", "provider": "p", "pos": "substantiv"}, headers=AUTH)
    second = client.post("/testkind", json={"query": "stille", "provider": "p", "pos": "verb"}, headers=AUTH)

    assert adapter.calls == 1, "a different hint must not re-hit the provider"
    assert [c["text"] for c in first.get_json()["candidates"]] == ["en", "to"]
    assert [c["text"] for c in second.get_json()["candidates"]] == ["to", "en"]


def test_an_unknown_pos_hint_is_rejected(client):
    registry.register("testkind", "p", _Counting())
    resp = client.post("/testkind", json={"query": "stille", "provider": "p", "pos": "noun"}, headers=AUTH)
    assert resp.status_code == 400


def test_no_kind_accepts_a_gender_field(client):
    registry.register("testkind", "p", _Counting())
    resp = client.post("/testkind", json={"query": "fyr", "provider": "p", "gender": "m"}, headers=AUTH)
    assert resp.status_code == 400


def test_the_article_in_query_is_the_gender_hint(client):
    class Nouns:
        def lookup(self, input_dict):
            return {"candidates": [
                {"text": "guy", "pos": ["substantiv"], "gender": ["en"]},
                {"text": "lighthouse", "pos": ["substantiv"], "gender": ["et"]},
            ]}

    registry.register("testkind", "n", Nouns())
    resp = client.post("/testkind", json={"query": "et fyr", "provider": "n"}, headers=AUTH)
    assert [c["text"] for c in resp.get_json()["candidates"]] == ["lighthouse", "guy"]

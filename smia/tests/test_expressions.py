"""`POST /expressions` (`senses-and-expressions` SE4, SE5) — the kind, its
ordering and `limit`. Provider-specific content is tested with each
provider (test_lexin.py, test_ordbokene_definitions.py,
test_kaikki_definitions.py, test_definitions.py for dict.cc)."""

from __future__ import annotations

import pytest

from app import app as real_app
from ordering import order_expressions_payload
from registry import registry

AUTH = {"Authorization": "Bearer test-token"}

PAYLOAD = {
    "provider": "lexin",
    "headword": "stille",
    "candidates": [
        {"expression": "stillestående"},
        {"expression": "stille seg bak et forslag", "definitions": [{"definition": {"nb": "støtte"}}]},
        {"expression": "framstille", "pos": "verb",
         "definitions": [{"definition": {"nb": "lage"}, "examples": [{"nb": "framstille noe"}]}]},
        {"expression": "stille som en mus", "pos": "adverb", "definitions": [{"definition": {"nb": "x"}}]},
        {"expression": "ti stille!", "definitions": [{"definition": {"nb": "vær stille!"}}]},
    ],
}


def _order(pos=None, **body):
    return [c["expression"] for c in order_expressions_payload(PAYLOAD, [pos] if pos else [], None, body)["candidates"]]


def test_without_a_hint_richness_then_length_then_source_order():
    assert _order() == [
        "framstille",                    # examples
        "ti stille!",                    # definitions, 1 extra word
        "stille som en mus",             # definitions, 3 extra words
        "stille seg bak et forslag",     # definitions, 4 extra words
        "stillestående",                 # bare, last
    ]


def test_with_a_hint_matching_then_none_then_other_pos():
    order = _order("verb")
    assert order[0] == "framstille"
    assert order.index("stillestående") < order.index("stille som en mus")
    assert order[-1] == "stille som en mus"


def test_the_hint_never_filters():
    assert sorted(_order("verb")) == sorted(_order())


def test_limit_applies_after_ordering():
    assert _order(limit=2) == _order()[:2]


def test_key_order_is_reimposed():
    shuffled = {"candidates": [{"definitions": [{"examples": [{"nb": "a"}], "definition": {"nb": "b"}}],
                                "audio": True, "pos": "verb", "expression": "x y"}],
                "headword": "x", "provider": "p"}
    out = order_expressions_payload(shuffled, [], None, {})
    assert list(out) == ["provider", "headword", "candidates"]
    assert list(out["candidates"][0]) == ["expression", "pos", "audio", "definitions"]
    assert list(out["candidates"][0]["definitions"][0]) == ["definition", "examples"]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    return real_app.test_client()


def test_the_kind_is_registered_and_examples_is_gone(client):
    assert registry.providers_for("expressions") == [
        "dictcc_api", "dictcc_static", "kaikki", "lexin", "ordbokene",
    ]
    catalog = client.get("/providers", headers=AUTH).get_json()
    assert "examples" not in catalog
    assert client.post("/examples", json={"query": "x", "provider": "lexin"}, headers=AUTH).status_code == 404


def test_an_unknown_provider_is_named(client):
    resp = client.post("/expressions", json={"query": "ta", "provider": "bing"}, headers=AUTH)
    assert resp.status_code == 400
    assert "bing" in resp.get_json()["error"]


@pytest.mark.parametrize("body", [
    {"query": "ta", "provider": "dictcc_static", "lang": "en"},
    {"query": "ta", "provider": "dictcc_static", "lang_from": "nb"},
    {"query": "ta", "provider": "dictcc_static", "limit": 0},
])
def test_bad_requests_are_400(client, body):
    assert client.post("/expressions", json=body, headers=AUTH).status_code == 400


def test_dump_expressions_end_to_end(client):
    resp = client.post("/expressions", json={"query": "stille", "provider": "dictcc_static", "limit": 3},
                       headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert list(body) == ["provider", "headword", "candidates"]
    assert body["headword"] == "stille"
    assert len(body["candidates"]) == 3
    again = client.get(resp.headers["Location"], headers=AUTH)
    assert again.status_code == 200

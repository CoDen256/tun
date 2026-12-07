"""`/inflections` as a whole: the one request vocabulary, `detected`, and
the IF3 ladder applied after the cache read."""

from __future__ import annotations

import json

import pytest

from app import app as real_app

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    return real_app.test_client()


def _post(client, **body):
    body.setdefault("lang", "nb")
    body.setdefault("provider", "ordbank")
    return client.post("/inflections", json=body, headers=AUTH)


def test_the_old_word_field_is_rejected(client):
    resp = client.post(
        "/inflections", json={"word": "hus", "lang": "nb", "provider": "ordbank"}, headers=AUTH
    )
    assert resp.status_code == 400


def test_detected_is_the_text_only(client):
    body = _post(client, query="en bil").get_json()
    assert body["detected"] == {"pos": "substantiv", "lemma": "bil", "article": "en"}
    assert _post(client, query="kastet").get_json()["detected"] == {"lemma": "kastet"}


def test_a_hint_never_reaches_detected(client):
    body = _post(client, query="kastet", pos="verb").get_json()
    assert body["detected"] == {"lemma": "kastet"}
    assert body["candidates"][0]["headword"] == "å kaste"


def test_a_candidate_is_headword_pos_paradigm_only(client):
    for candidate in _post(client, query="bil").get_json()["candidates"]:
        assert list(candidate) == ["headword", "pos", "paradigm"]
        assert isinstance(candidate["pos"], str)


def test_the_pos_hint_beats_the_text_and_only_orders(client):
    plain = _post(client, query="skinner").get_json()
    verb = _post(client, query="skinner", pos="verb").get_json()
    noun = _post(client, query="skinner", pos="substantiv").get_json()

    def as_set(body):
        return sorted(json.dumps(c, sort_keys=True) for c in body["candidates"])

    assert as_set(plain) == as_set(verb) == as_set(noun)
    assert verb["candidates"][0]["pos"] == "verb"
    assert noun["candidates"][0]["pos"] == "substantiv"


def test_the_article_in_the_query_orders_the_gender(client):
    neuter = _post(client, query="et fort").get_json()
    assert neuter["candidates"][0]["paradigm"]["article"] == "et"


def test_the_ladder_puts_the_lemma_before_a_mere_form(client):
    body = _post(client, query="kastet", pos="verb").get_json()
    verbs = [c for c in body["candidates"] if c.get("pos") == "verb"]
    assert verbs
    assert verbs[0]["headword"] == "å kaste"


def _keys_in_raw_order(raw: bytes, query: str, pos: str):
    """Key order of the first `pos` candidate's paradigm AS SENT: parsed
    with an order-preserving hook, not via a dict a test could re-sort."""
    pairs = json.loads(raw, object_pairs_hook=lambda p: p)
    candidates = dict(pairs)["candidates"]
    for cand in candidates:
        cand = dict(cand)
        if cand["pos"] == pos:
            return [k for k, _v in cand["paradigm"]]
    raise AssertionError("no candidate of that pos")


VERB_ORDER = [
    "infinitiv", "presens", "preteritum", "perfektum", "presens_partisipp",
    "perfektum_partisipp", "perfektum_partisipp_nøytrum", "perfektum_partisipp_flertall",
]


@pytest.mark.parametrize("query,pos,order", [
    ("kaste", "verb", VERB_ORDER),
    ("bok", "substantiv", ["article", "sg_indef", "sg_def", "pl_indef", "pl_def"]),
    ("liten", "adjektiv", ["positiv", "nøytrum", "flertall", "komparativ", "superlativ"]),
])
def test_paradigm_key_order_is_canonical_on_the_raw_bytes_cold_and_cached(client, query, pos, order):
    cold = _post(client, query=query)
    cached = _post(client, query=query)  # served from the JSONB cache row
    for resp in (cold, cached):
        keys = _keys_in_raw_order(resp.get_data(), query, pos)
        assert keys == [k for k in order if k in keys]
        assert keys  # not vacuous


def test_the_cache_row_loses_key_order_but_the_response_restores_it(client):
    """The mechanism behind AF7, pinned: a payload with scrambled paradigm
    keys (what JSONB hands back) leaves the route in canonical order."""
    from ordering import order_inflections_payload

    scrambled = {
        "provider": "ordbank",
        "detected": {"lemma": "kaste", "pos": "verb"},
        "candidates": [{"paradigm": {"perfektum_partisipp": "kastet", "presens": "kaster",
                                      "perfektum": "har kastet", "infinitiv": "å kaste",
                                      "presens_partisipp": "kastende"},
                        "pos": "verb", "headword": "å kaste"}],
    }
    out = order_inflections_payload(scrambled, [], None)
    assert list(out["candidates"][0]) == ["headword", "pos", "paradigm"]
    assert list(out["candidates"][0]["paradigm"]) == [
        "infinitiv", "presens", "perfektum", "presens_partisipp", "perfektum_partisipp"
    ]
    assert list(out["detected"]) == ["pos", "lemma"]


def test_flask_does_not_sort_keys(client):
    assert real_app.json.sort_keys is False
    raw = _post(client, query="bil").get_data(as_text=True)
    assert raw.index('"headword"') < raw.index('"pos"') < raw.index('"paradigm"')


def test_pre_change_cache_rows_are_not_served(client):
    """AF9: the cache identity carries a version, so a row written under the
    old (lemma/gender/list-pos) shape is unreachable."""
    from app import INFLECTIONS_CACHE_VERSION, _extract_inflections_input
    from cache import input_hash

    new = _extract_inflections_input({"query": "bil", "lang": "nb"})
    assert new["v"] == INFLECTIONS_CACHE_VERSION
    assert input_hash(new) != input_hash({"query": "bil", "lang": "nb"})


def test_a_gender_request_field_is_rejected(client):
    assert _post(client, query="bil", gender="m").status_code == 400


def test_dictcc_is_no_longer_an_inflections_provider(client):
    resp = client.get("/providers", headers=AUTH)
    assert sorted(resp.get_json()["inflections"]) == ["kaikki", "ordbank"]

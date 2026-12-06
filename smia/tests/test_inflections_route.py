"""`/inflections` as a whole: the one request vocabulary, `detected`, and
the IF3 ladder applied after the cache read."""

from __future__ import annotations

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


def test_detected_carries_pos_and_lemma_and_no_gender(client):
    body = _post(client, query="en bil").get_json()
    assert set(body["detected"]) == {"pos", "lemma"}
    assert body["detected"]["pos"] == "substantiv"
    # A noun's detected lemma carries its article.
    assert body["detected"]["lemma"] == "en bil"


def test_the_pos_hint_beats_the_text_and_only_orders(client):
    plain = _post(client, query="skinner").get_json()
    verb = _post(client, query="skinner", pos="verb").get_json()
    noun = _post(client, query="skinner", pos="substantiv").get_json()

    assert len(plain["candidates"]) == len(verb["candidates"]) == len(noun["candidates"])
    assert verb["detected"]["pos"] == "verb"
    assert verb["candidates"][0]["pos"] == ["verb"]
    assert noun["candidates"][0]["pos"] == ["substantiv"]


def test_the_article_in_the_query_orders_the_gender(client):
    neuter = _post(client, query="et fort").get_json()
    assert neuter["candidates"][0]["gender"] == ["et"]


def test_the_ladder_puts_the_lemma_before_a_mere_form(client):
    body = _post(client, query="kastet", pos="verb").get_json()
    verbs = [c for c in body["candidates"] if c.get("pos") == ["verb"]]
    assert verbs
    assert verbs[0]["lemma"] == "kaste"


def test_a_gender_request_field_is_rejected(client):
    assert _post(client, query="bil", gender="m").status_code == 400


def test_dictcc_is_no_longer_an_inflections_provider(client):
    resp = client.get("/providers", headers=AUTH)
    assert sorted(resp.get_json()["inflections"]) == ["kaikki", "ordbank"]

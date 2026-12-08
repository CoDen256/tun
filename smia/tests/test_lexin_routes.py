"""End-to-end tests for `provider=lexin` through the real app (lexin-provider
task 6.8; the dictionary kind is `/definitions` since `definitions-split`).
LEXIN's HTTP layer is mocked; like the other route tests these need
the migrated database."""

from __future__ import annotations

import json
import pathlib

import pytest

from adapters import _lexin
from app import app as real_app

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "lexin"
AUTH = {"Authorization": "Bearer test-token"}


class _Resp:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    monkeypatch.setenv("LEXIN_MIN_INTERVAL_SECONDS", "0")
    return real_app.test_client()


@pytest.fixture
def serve(monkeypatch):
    def _serve(name):
        body = json.loads((FIXTURES / name).read_text())
        calls = []

        def fake_get(url, params=None, headers=None, timeout=None):
            calls.append(params)
            return _Resp(body)

        monkeypatch.setattr(_lexin.requests, "get", fake_get)
        return calls

    return _serve


def test_definitions_nb_nb(client, serve):
    serve("nb_nb_avlyse.json")
    resp = client.post("/definitions", json={"query": "avlyse", "lang_from": "nb", "lang_to": "nb", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["provider"] == "lexin"
    assert body["headword"] == "avlyse"
    # LX2: only the queried headword's own definitions survive, each with
    # its canonical scalar `pos` (DF3).
    assert {
        "entry": "avlyse",
        "definition": "innstille, stanse, stoppe, skrinlegge",
        "pos": "verb",
    } in body["candidates"]
    assert all(c.get("pos") in (None, "verb") for c in body["candidates"])


def test_definitions_nb_en_is_gone(client, serve):
    # LX1 — the English dictionary is not a translation of the Norwegian
    # entry, so the pair is the ordinary unsupported-pair error: a 4xx
    # (acceptance 23), NOT the 502 this asserted until 2026-12-06. A 5xx
    # says "lexin is down" — hover-translate's SmiaClient maps >= 500 to a
    # transport failure and falls back locally — when lexin is fine and the
    # request is the thing that cannot be served.
    serve("nb_en_hand.json")
    resp = client.post("/definitions", json={"query": "hånd", "lang_from": "nb", "lang_to": "en", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 400
    assert "pair" in resp.get_json()["error"]


def test_definitions_unsupported_pair_is_a_client_error(client, serve):
    serve("nb_nb_avlyse.json")
    resp = client.post("/definitions", json={"query": "avlyse", "lang_from": "nb", "lang_to": "de", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 400


def test_an_unsupported_pair_is_not_recorded_as_a_provider_failure(client, serve):
    """It is a caller error: `GET /providers` must still show lexin
    healthy, and `/health` must not count a failure against it."""
    serve("nb_en_hand.json")
    client.post("/definitions", json={"query": "hånd", "lang_from": "nb", "lang_to": "en", "provider": "lexin"}, headers=AUTH)
    assert "lexin" in client.get("/providers", headers=AUTH).get_json()["definitions"]
    health = client.get("/health", headers=AUTH).get_json()
    rows = [r for r in health if r.get("provider") == "lexin"]
    assert all(r["failureCount"] == 0 and r["lastFailureMessage"] is None for r in rows), health


def test_examples(client, serve):
    serve("nb_nb_avlyse.json")
    resp = client.post("/examples", json={"query": "avlyse", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["provider"] == "lexin"
    # L1: only the queried headword's own examples survive — the other
    # entries LEXIN returns merely mention `avlyse` in their definitions.
    assert len(body["candidates"]) == 1
    # Normalised at the response boundary (examples-sentence-normalisation):
    # lexin stores the fragment lower-case and unterminated.
    assert body["candidates"][0]["example"] == "Konserten ble avlyst."


@pytest.mark.parametrize(
    "path, payload",
    [
        ("/definitions", {"query": "avlyse", "lang_from": "nb", "lang_to": "nb", "provider": "lexin"}),
        ("/examples", {"query": "avlyse", "provider": "lexin"}),
    ],
)
def test_a_refused_lookup_is_a_gateway_error_and_is_not_cached(client, serve, path, payload):
    serve("access_denied.json")
    assert client.post(path, json=payload, headers=AUTH).status_code == 502

    # LEXIN recovers: the same request must reach LEXIN again, not hit a cached "empty" answer.
    calls = serve("nb_nb_avlyse.json")
    resp = client.post(path, json=payload, headers=AUTH)
    assert resp.status_code == 200
    assert calls, "the second request should have gone to LEXIN, not been served from cache"
    assert resp.get_json()["candidates"]

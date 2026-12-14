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


def test_definitions_nb(client, serve):
    serve("nb_nb_avlyse.json")
    resp = client.post("/definitions", json={"query": "avlyse", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["provider"] == "lexin"
    assert body["headword"] == "avlyse"
    # LX2: only the queried headword's own entry survives; SE9: its
    # example sits on the item, as the source writes it (SE6).
    assert body["candidates"] == [{
        "entry": "avlyse",
        "pos": "verb",
        "definitions": [{
            "definition": {"nb": ["innstille", "stanse", "stoppe", "skrinlegge"]},
            "examples": [{"nb": "konserten ble avlyst"}],
        }],
    }]


def test_definitions_en_is_an_unsupported_language(client, serve):
    # LX1 — the English dictionary is not a translation of the Norwegian
    # entry, so `lang: en` is the ordinary unsupported-language error: a 4xx
    # (acceptance 23), never a 502 ("lexin is down").
    serve("nb_en_hand.json")
    resp = client.post("/definitions", json={"query": "hånd", "lang": "en", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 400
    assert "language" in resp.get_json()["error"]


def test_an_unsupported_language_is_not_recorded_as_a_provider_failure(client, serve):
    """It is a caller error: `GET /providers` must still show lexin
    healthy, and `/health` must not count a failure against it."""
    serve("nb_en_hand.json")
    client.post("/definitions", json={"query": "hånd", "lang": "en", "provider": "lexin"}, headers=AUTH)
    assert "lexin" in client.get("/providers", headers=AUTH).get_json()["definitions"]
    health = client.get("/health", headers=AUTH).get_json()
    rows = [r for r in health if r.get("provider") == "lexin"]
    assert all(r["failureCount"] == 0 and r["lastFailureMessage"] is None for r in rows), health


def test_examples_is_gone(client, serve):
    # senses-and-expressions SE1.
    serve("nb_nb_avlyse.json")
    resp = client.post("/examples", json={"query": "avlyse", "provider": "lexin"}, headers=AUTH)
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "path, payload",
    [
        ("/definitions", {"query": "avlyse", "provider": "lexin"}),
        ("/expressions", {"query": "avlyse", "provider": "lexin"}),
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
    if path == "/definitions":
        assert resp.get_json()["candidates"]

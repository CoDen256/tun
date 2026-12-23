"""The `kvern` `/links` provider (`kvern-link-provider`), against a fake
kvern on a real local socket — so the timeout and the refused connection are
the real ones."""

from __future__ import annotations

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

import cache
from adapters.kvern_link import KvernLinkAdapter
from db.models import LookupCache, ProviderHealth
from db.session import get_sessionmaker
from registry import registry

PUBLIC = "https://tun.example.net/kvern/?q=hygge"
HIT = {"q": "hygge", "total": 3, "search_url": PUBLIC, "links": []}
MISS = {**HIT, "total": 0}


class FakeKvern:
    def __init__(self):
        self.status, self.body, self.delay = 200, HIT, 0.0
        self.requests: list[tuple[str, dict, str]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                fake.requests.append(
                    (url.path, parse_qs(url.query), self.headers.get("Authorization"))
                )
                time.sleep(fake.delay)
                raw = fake.body if isinstance(fake.body, bytes) else json.dumps(fake.body).encode()
                try:
                    self.send_response(fake.status)
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                except OSError:
                    pass  # the client gave up

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def kvern(monkeypatch):
    fake = FakeKvern()
    monkeypatch.setenv("KVERN_BASE_URL", fake.url)
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


@pytest.fixture
def client():
    from app import app

    return app.test_client()


def look_up(query="hygge", lang="nb"):
    return KvernLinkAdapter().lookup({"query": query, "lang": lang})


def post_links(client, query="hygge", lang="nb"):
    resp = client.post(
        "/links",
        json={"query": query, "lang": lang},
        headers={"Authorization": "Bearer test-token"},
    )
    assert resp.status_code == 200
    return {link["provider"]: link["url"] for link in resp.get_json()["links"]}


def kvern_health():
    with get_sessionmaker()() as db:
        return db.query(ProviderHealth).filter_by(kind="links", provider="kvern").one()


def closed_port() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{s.getsockname()[1]}"


# --- the adapter -----------------------------------------------------------


def test_hits_give_kvern_s_own_address(kvern):
    assert look_up() == {"url": PUBLIC}
    assert kvern.requests == [
        ("/api/links", {"q": ["hygge"], "limit": ["1"]}, "Bearer test-token")
    ]


def test_no_hits_is_nothing_and_not_a_failure(kvern):
    kvern.body = MISS
    assert look_up() == {}


@pytest.mark.parametrize(
    "status, body",
    [
        (401, {"error": "unauthorized"}),
        (503, {"error": "search unavailable"}),
        (302, HIT),
        (200, b"<html>not json</html>"),
        (200, ["not", "an", "object"]),
        (200, {"search_url": PUBLIC}),
        (200, {**HIT, "search_url": "/?q=hygge"}),
        (200, {**HIT, "search_url": "/kvern/?q=hygge"}),
    ],
)
def test_an_unusable_answer_is_a_failure(kvern, status, body):
    kvern.status, kvern.body = status, body
    with pytest.raises(cache.ProviderLookupError):
        look_up()


def test_a_stuck_kvern_costs_one_second_and_one_request(kvern):
    kvern.delay = 3
    started = time.monotonic()
    with pytest.raises(cache.ProviderLookupError):
        look_up()
    assert time.monotonic() - started < 1.5
    assert len(kvern.requests) == 1


def test_a_refused_connection_is_a_failure(monkeypatch):
    monkeypatch.setenv("KVERN_BASE_URL", closed_port())
    with pytest.raises(cache.ProviderLookupError):
        look_up()


def test_another_language_makes_no_request(kvern):
    assert look_up("Haus", "de") == {}
    assert kvern.requests == []


def test_the_phrase_arrives_bare_and_unquoted(kvern):
    look_up("å ta farvel (med noen/noe)")
    assert kvern.requests[0][1]["q"] == ["ta farvel"]


# --- /links ----------------------------------------------------------------


def test_the_link_is_the_last_of_the_answer(kvern, client):
    links = post_links(client)
    assert links["kvern"] == PUBLIC
    assert list(links)[-1] == "kvern"


def test_a_failing_kvern_leaves_the_others_untouched(kvern, client):
    kvern.status = 503
    links = post_links(client)
    assert set(links) == {"forvo", "filmot"}
    assert kvern_health().failure_count == 1


def test_no_hits_records_a_success(kvern, client):
    kvern.body = MISS
    assert "kvern" not in post_links(client)
    health = kvern_health()
    assert (health.success_count, health.failure_count) == (1, 0)


def test_a_miss_then_a_hit_and_back_without_a_forced_refresh(kvern, client):
    kvern.body = MISS
    assert "kvern" not in post_links(client)
    kvern.body = HIT
    assert post_links(client)["kvern"] == PUBLIC
    kvern.body = MISS
    assert "kvern" not in post_links(client)
    assert len(kvern.requests) == 3
    with get_sessionmaker()() as db:
        rows = db.query(LookupCache.provider).filter_by(kind="links").all()
    assert sorted(p for (p,) in rows) == ["filmot", "filmot_channels", "forvo"]


@pytest.mark.parametrize("query", ["a|b", "gå*", '"gå', "-gå", "|", "*", '"', "-"])
def test_operator_characters_never_fail(kvern, client, query):
    kvern.status = 503
    assert {"forvo", "filmot"} <= set(post_links(client, query))


def test_listed_only_when_configured(monkeypatch, client):
    auth = {"Authorization": "Bearer test-token"}
    monkeypatch.delenv("KVERN_BASE_URL", raising=False)
    assert "kvern" not in registry.providers_for("links")
    assert "kvern" not in post_links(client)

    monkeypatch.setenv("KVERN_BASE_URL", "http://kvern-backend:5059")
    body = client.get("/providers", headers=auth).get_json()
    assert [kind for kind, names in body.items() if kind != "counts" and "kvern" in names] == ["links"]

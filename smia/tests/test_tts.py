"""Tests for /tts wiring (tasks 5.1, 5.7) and the manual-link adapters
(provider-tokens-and-manual-link-fallback tasks 4.1-4.2)."""

from __future__ import annotations

import pytest

from adapters.manual_link import ManualLinkAdapter, _filmot_url, _forvo_url
from app import app as real_app
from audio_cache import fetch, store
from db.session import get_sessionmaker


def test_audio_cache_round_trip():
    Session = get_sessionmaker()
    with Session() as db:
        sha = store(db, b"fake-mp3-bytes", "audio/mpeg")
    with Session() as db:
        data, content_type = fetch(db, sha)
    assert data == b"fake-mp3-bytes"
    assert content_type == "audio/mpeg"


def test_audio_cache_is_idempotent_on_identical_bytes():
    Session = get_sessionmaker()
    with Session() as db:
        sha1 = store(db, b"same-bytes", "audio/mpeg")
        sha2 = store(db, b"same-bytes", "audio/mpeg")
    assert sha1 == sha2


def test_fetch_unknown_sha_returns_none():
    Session = get_sessionmaker()
    with Session() as db:
        assert fetch(db, "deadbeef") is None


def test_forvo_url_maps_nb_to_forvos_own_code():
    # Forvo's own code for Norwegian is "no", not "nb"; the real
    # shareable per-language link fragment is the bare code, not
    # "#language-no" (user-corrected, see adapters/manual_link.py).
    assert _forvo_url("hygge", "nb") == "https://forvo.com/word/hygge/#no"


def test_forvo_url_passes_through_other_codes():
    assert _forvo_url("Haus", "de") == "https://forvo.com/word/Haus/#de"
    assert _forvo_url("house", "en") == "https://forvo.com/word/house/#en"


def test_forvo_url_encodes_special_characters():
    assert _forvo_url("på", "nb") == "https://forvo.com/word/p%C3%A5/#no"


def test_filmot_url_construction():
    # A single word is NOT quoted — this URL is unchanged by
    # dictcc-parsing-fixes. `hideDeleted=1` IS present: `link-providers` D7
    # reverses dictcc-parsing-fixes D4, which had read the parameter as
    # incidental to a pasted URL. The operator confirmed on 2026-12-15 that
    # it is intentional — a deleted video is a dead result.
    assert (
        _filmot_url("hus", "nb")
        == "https://filmot.com/search/hus/1?gridView=1&lang=no&hideDeleted=1"
    )
    assert '"' not in _filmot_url("hus", "nb")
    assert "%22" not in _filmot_url("hus", "nb")


def test_filmot_url_quotes_multi_word_query_as_a_phrase():
    # dictcc-parsing-fixes: two or more whitespace-separated tokens are
    # wrapped in literal double quotes before percent-encoding, so filmot
    # searches the phrase rather than its separate words.
    assert (
        _filmot_url("jeg er norsk", "nb")
        == "https://filmot.com/search/%22jeg+er+norsk%22/1?gridView=1&lang=no&hideDeleted=1"
    )


def test_filmot_url_phrase_carries_percent22_at_both_ends():
    url = _filmot_url("fastsatt av", "nb")
    path = url.split("/search/", 1)[1].split("/1?", 1)[0]
    assert path.startswith("%22")
    assert path.endswith("%22")
    # hideDeleted IS added now (link-providers D7, reversing D4).
    assert url.endswith("&hideDeleted=1")


def test_manual_link_adapter_returns_only_a_url():
    """TA13: a link provider returns a URL, not candidates. It never could
    return audio, which is why it is no longer a `/tts` provider."""
    adapter = ManualLinkAdapter(lambda text, lang: f"https://example.com/{text}/{lang}")
    result = adapter.lookup({"query": "hus", "lang": "nb"})
    assert result == {"url": "https://example.com/hus/nb"}


def test_filmot_is_a_links_provider_not_tts(monkeypatch):
    """TA13: `/tts` means 'audio bytes exist', so its empty `candidates` is
    a real answer about a real word rather than a permanent property of the
    provider."""
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    # forvo is on `/tts` only with an API key, whatever this machine's .env has.
    monkeypatch.setenv("FORVO_TOKEN", "test-token")
    resp = real_app.test_client().get("/providers", headers={"Authorization": "Bearer test-token"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert {"forvo", "filmot", "filmot_channels"} <= set(body["links"])
    # `forvo` outgrew TA13 (`link-providers` D1): it now has an API that
    # returns bytes, so it is a `/tts` provider AND a `links` one. Both
    # filmot providers stay link-only, which is the rule TA13 illustrated.
    assert not ({"filmot", "filmot_channels"} & set(body["tts"]))
    assert set(body["tts"]) == {"dictcc_api", "forvo", "kaikki", "pygmalion"}


def test_links_answers_for_every_provider_at_once(monkeypatch):
    """TA13: the ONE kind that takes no `provider` — it returns places to
    look, not an answer to choose between."""
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    client = real_app.test_client()
    resp = client.post(
        "/links", json={"query": "hygge", "lang": "nb"},
        headers={"Authorization": "Bearer test-token"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    by_provider = {link["provider"]: link["url"] for link in body["links"]}
    assert by_provider["forvo"] == "https://forvo.com/word/hygge/#no"
    assert (
        by_provider["filmot"]
        == "https://filmot.com/search/hygge/1?gridView=1&lang=no&hideDeleted=1"
    )


def test_links_rejects_a_provider_field(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    resp = real_app.test_client().post(
        "/links", json={"query": "hygge", "lang": "nb", "provider": "forvo"},
        headers={"Authorization": "Bearer test-token"},
    )
    assert resp.status_code == 400
    assert "provider" in resp.get_json()["error"]


@pytest.mark.parametrize("provider", ["filmot", "filmot_channels"])
def test_tts_refuses_a_link_provider(monkeypatch, provider):
    # `forvo` used to be the case here; it is a /tts provider now
    # (`link-providers` D1), so the rule is shown with the providers it
    # still holds for — the ones that can only ever hand back a URL.
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    resp = real_app.test_client().post(
        "/tts", json={"query": "hygge", "lang": "nb", "provider": provider},
        headers={"Authorization": "Bearer test-token"},
    )
    assert resp.status_code == 400
    # TT04: the refusal NAMES the provider — "unknown provider" alone makes
    # the caller guess which field was wrong.
    assert provider in resp.get_json()["error"]

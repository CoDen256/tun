"""Tests for `/ipa`'s flat, dialect-named response and its phrase
assembly (routes/ipa.py, design P1-P4), against the real imported `nst`
and `kaikki` data.

Replaces test_ipa_multiword.py, which was written against the removed
`mode` / `tokens` / `joined` shapes and the removed `ipadict` provider.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text as sql_text

from app import app as real_app
from db.session import get_sessionmaker
from ipa_dialects import DIALECTS
from registry import registry

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    return real_app.test_client()


def _lookup_cache_row_count() -> int:
    Session = get_sessionmaker()
    with Session() as db:
        return db.execute(sql_text("SELECT count(*) FROM lookup_cache")).scalar()


def _post(client, **body):
    body.setdefault("lang", "nb")
    body.setdefault("provider", "nst")
    return client.post("/ipa", json=body, headers=AUTH)


# --- the response shape (P1, as amended to a flat list) --------------------


def test_the_response_is_a_flat_candidate_list_with_a_dialect_on_each(client):
    body = _post(client, query="hus").get_json()
    assert set(body) == {"provider", "query", "candidates"}
    assert "groups" not in body and "mode" not in body and "tokens" not in body
    assert body["candidates"]
    for candidate in body["candidates"]:
        assert candidate["dialect"] in DIALECTS
        assert "variety" not in candidate
        assert "best" not in candidate and "pick" not in candidate


def test_candidates_appear_in_the_fixed_dialect_order(client):
    body = _post(client, query="hus").get_json()
    seen = [c["dialect"] for c in body["candidates"]]
    ranks = [DIALECTS.index(d) for d in seen]
    assert ranks == sorted(ranks)


def test_a_dialect_with_no_transcription_contributes_no_candidate(client):
    body = _post(client, query="hus", provider="kaikki").get_json()
    # kaikki has only standard-tagged sounds for `hus`; there are no empty
    # placeholders for the other five dialects.
    assert {c["dialect"] for c in body["candidates"]} == {"standard"}


def test_identical_transcriptions_merge_inside_a_dialect(client):
    body = _post(client, query="hus").get_json()
    standard = [c for c in body["candidates"] if c["dialect"] == "standard"]
    assert len({c["ipa"] for c in standard}) == len(standard)


def test_unknown_word_is_an_empty_candidate_list_not_an_error(client):
    resp = _post(client, query="qzxnotaword999")
    assert resp.status_code == 200
    assert resp.get_json()["candidates"] == []


# --- the pos hint orders, never filters (X3/P2) ----------------------------


def test_the_pos_hint_reorders_inside_a_dialect_without_filtering(client):
    without = _post(client, query="vatnet", provider="kaikki").get_json()["candidates"]
    noun = _post(client, query="vatnet", provider="kaikki", pos="substantiv").get_json()["candidates"]
    verb = _post(client, query="vatnet", provider="kaikki", pos="verb").get_json()["candidates"]

    assert len(noun) == len(verb) == len(without)
    assert {c["ipa"] for c in noun} == {c["ipa"] for c in verb}
    assert "substantiv" in noun[0]["pos"]
    assert "verb" in verb[0]["pos"]


def test_the_hint_is_applied_after_the_cache_read(client):
    calls = []

    class Counting:
        def lookup(self, input_dict):
            calls.append(input_dict["query"])
            return {"candidates": [
                {"ipa": "a", "dialect": "standard", "notation": "phonemic", "pos": ["substantiv"]},
                {"ipa": "b", "dialect": "standard", "notation": "phonemic", "pos": ["verb"]},
            ]}

    registry.register("ipa", "counting", Counting())
    os.environ["INTERNAL_TOKEN"] = "test-token"
    local = real_app.test_client()

    first = local.post("/ipa", json={"query": "zz", "lang": "nb", "provider": "counting", "pos": "substantiv"}, headers=AUTH)
    second = local.post("/ipa", json={"query": "zz", "lang": "nb", "provider": "counting", "pos": "verb"}, headers=AUTH)

    assert len(calls) == 1, "a different hint must not re-hit the provider"
    assert first.get_json()["candidates"][0]["ipa"] == "a"
    assert second.get_json()["candidates"][0]["ipa"] == "b"

    # The two assertions above hold even when the cache is poisoned: both
    # orders of these two candidates are reachable from a hint-ordered row.
    # What the contract actually says is that the ROW is the provider's own
    # unordered answer — "Ordering SHALL be applied after the lookup cache
    # is read" — so the stored payload must equal the hint-free response,
    # even though the row was written by a request carrying `pos`.
    rid = first.headers["Location"].rsplit("/", 1)[-1]
    Session = get_sessionmaker()
    with Session() as db:
        stored = db.execute(
            sql_text("SELECT payload FROM lookup_cache WHERE id = :id"), {"id": rid}
        ).scalar()
    hint_free = local.post(
        "/ipa", json={"query": "zz", "lang": "nb", "provider": "counting"}, headers=AUTH
    ).get_json()
    assert len(calls) == 1
    assert stored == hint_free, "the cached payload must be the provider's own order"
    assert [c["ipa"] for c in stored["candidates"]] == ["a", "b"]


def test_an_unknown_pos_hint_is_rejected(client):
    assert _post(client, query="hus", pos="noun").status_code == 400


def test_a_gender_request_field_is_rejected(client):
    assert _post(client, query="hus", gender="n").status_code == 400


def test_the_old_text_field_is_rejected(client):
    resp = client.post("/ipa", json={"text": "hus", "lang": "nb", "provider": "nst"}, headers=AUTH)
    assert resp.status_code == 400


# --- phrase assembly (P3) ---------------------------------------------------


def test_a_phrase_is_assembled_per_dialect_with_a_token_breakdown(client):
    body = _post(client, query="god morgen").get_json()
    assert body["candidates"]
    for candidate in body["candidates"]:
        assert [t["text"] for t in candidate["tokens"]] == ["god", "morgen"]
        assert candidate["ipa"] == " ".join(t["ipa"] for t in candidate["tokens"])
    # One assembled candidate per dialect, never the cartesian product.
    dialects = [c["dialect"] for c in body["candidates"]]
    assert len(dialects) == len(set(dialects))


def test_a_word_in_parentheses_is_rendered_in_parentheses_and_unstressed(client):
    body = _post(client, query="ta (på)").get_json()
    standard = next(c for c in body["candidates"] if c["dialect"] == "standard")
    assert standard["tokens"][1]["ipa"].startswith("(")
    assert "'" not in standard["tokens"][1]["ipa"]
    assert '"' not in standard["tokens"][1]["ipa"]
    # Outside the parentheses every word keeps its dictionary stress.
    assert standard["tokens"][0]["ipa"][0] in ("'", '"', "ˈ")


def test_a_bare_particle_keeps_its_dictionary_stress(client):
    body = _post(client, query="ta på").get_json()
    standard = next(c for c in body["candidates"] if c["dialect"] == "standard")
    assert standard["tokens"][1]["ipa"][0] in ("'", '"', "ˈ")


def test_a_missing_word_makes_the_candidate_partial(client):
    body = _post(client, query="god qzxnotaword999").get_json()
    assert body["candidates"]
    for candidate in body["candidates"]:
        assert candidate["partial"] is True
        assert "…" in candidate["ipa"]


def test_a_partial_candidate_is_flagged_and_keeps_its_dialect_slot():
    # P3.6 says a partial candidate "sorts after every non-partial" and P1
    # (as amended to a flat list) fixes the dialect order. The dialect order
    # wins — it is what the caller indexes by — and `partial: true` is what
    # stops it being auto-picked. Inside one dialect there is only ever one
    # assembled candidate, so the two rules only ever meet across dialects.
    class Patchy:
        def lookup(self, input_dict):
            if input_dict["query"] == "aa":
                return {"candidates": [
                    {"ipa": "x", "dialect": "standard", "notation": "phonemic"},
                    {"ipa": "y", "dialect": "east", "notation": "phonemic"},
                ]}
            if input_dict["query"] == "bb":
                return {"candidates": [{"ipa": "z", "dialect": "east", "notation": "phonemic"}]}
            return {"candidates": []}

    registry.register("ipa", "patchy", Patchy())
    os.environ["INTERNAL_TOKEN"] = "test-token"
    local = real_app.test_client()
    body = local.post("/ipa", json={"query": "aa bb", "lang": "nb", "provider": "patchy"}, headers=AUTH).get_json()

    assert [c["dialect"] for c in body["candidates"]] == ["standard", "east"]
    standard = body["candidates"][0]
    east = body["candidates"][1]
    assert standard["partial"] is True and "…" in standard["ipa"]
    assert east.get("partial") is None


def test_a_whole_phrase_entry_is_used_as_is_and_nothing_is_assembled():
    class Phrasal:
        def lookup(self, input_dict):
            if input_dict["query"] == "i dag":
                return {"candidates": [{"ipa": "ɪ 'dɑːɡ", "dialect": "standard", "notation": "phonemic"}]}
            return {"candidates": [{"ipa": "WORD", "dialect": "standard", "notation": "phonemic"}]}

    registry.register("ipa", "phrasal", Phrasal())
    os.environ["INTERNAL_TOKEN"] = "test-token"
    local = real_app.test_client()
    body = local.post("/ipa", json={"query": "i dag", "lang": "nb", "provider": "phrasal"}, headers=AUTH).get_json()

    assert body["candidates"] == [{"ipa": "ɪ 'dɑːɡ", "dialect": "standard", "notation": "phonemic"}]
    assert "tokens" not in body["candidates"][0]


# --- caching ----------------------------------------------------------------


def test_each_word_of_a_phrase_is_its_own_reusable_cache_row(client):
    _post(client, query="god morgen")
    before = _lookup_cache_row_count()
    resp = _post(client, query="god")
    assert resp.status_code == 200
    assert _lookup_cache_row_count() == before


def test_a_word_row_written_by_a_phrase_is_the_canonical_single_word_row(client):
    """Reuse is only correct if the row the phrase path wrote is the SAME
    row a direct lookup writes: merged (no `ipa` twice inside a dialect,
    KI01), ordered, and carrying `query`. Before the fix the phrase loop
    stored the raw adapter answer under the single word's own resource id,
    and the next direct lookup served it unmerged."""
    phrase = _post(client, query="tømmer noe", forceRefresh=True)
    assert phrase.status_code == 200

    body = _post(client, query="tømmer").get_json()
    assert body["query"] == "tømmer"
    for dialect in {c["dialect"] for c in body["candidates"]}:
        in_dialect = [c for c in body["candidates"] if c["dialect"] == dialect]
        assert len({c["ipa"] for c in in_dialect}) == len(in_dialect), "KI01: no duplicate ipa"
    ranks = [DIALECTS.index(c["dialect"]) for c in body["candidates"]]
    assert ranks == sorted(ranks)

    # ... and it is byte-for-byte what a forced, provider-fresh lookup of
    # the bare word produces.
    fresh = _post(client, query="tømmer", forceRefresh=True).get_json()
    assert body == fresh


def test_location_and_get_round_trip_the_assembled_payload(client):
    resp = _post(client, query="god morgen")
    rid = resp.headers["Location"].rsplit("/", 1)[-1]
    get_resp = client.get(f"/ipa/{rid}", headers=AUTH)
    assert get_resp.status_code == 200
    assert get_resp.get_json() == resp.get_json()


def test_force_refresh_reinvokes_the_provider_for_every_word():
    calls = []

    class Counting:
        def lookup(self, input_dict):
            calls.append(input_dict["query"])
            return {"candidates": []}

    registry.register("ipa", "counting2", Counting())
    os.environ["INTERNAL_TOKEN"] = "test-token"
    local = real_app.test_client()

    local.post("/ipa", json={"query": "foo bar", "lang": "nb", "provider": "counting2"}, headers=AUTH)
    first = len(calls)
    assert first > 0
    local.post(
        "/ipa",
        json={"query": "foo bar", "lang": "nb", "provider": "counting2", "forceRefresh": True},
        headers=AUTH,
    )
    assert len(calls) > first


# --- POST /ipa/normalize (task 13.1) ----------------------------------------


def test_normalize_exposes_the_same_normaliser(client):
    resp = client.post("/ipa/normalize", json={"ipa": "/¹ʋatnə/"}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json() == {"ipa": "'ʋatnə"}


def test_normalize_without_an_ipa_field_is_a_400(client):
    assert client.post("/ipa/normalize", json={}, headers=AUTH).status_code == 400


def test_normalize_creates_no_cache_row(client):
    before = _lookup_cache_row_count()
    client.post("/ipa/normalize", json={"ipa": "[ˈʋàtnə]"}, headers=AUTH)
    assert _lookup_cache_row_count() == before

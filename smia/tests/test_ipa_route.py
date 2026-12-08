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


def test_a_phrase_is_assembled_once_per_dialect_without_tokens(client):
    body = _post(client, query="god morgen").get_json()
    assert body["candidates"]
    for candidate in body["candidates"]:
        # PA6: `tokens` duplicated the joined string and is gone.
        assert "tokens" not in candidate
        assert " " in candidate["ipa"]
    # One assembled candidate per dialect, never the cartesian product.
    dialects = [c["dialect"] for c in body["candidates"]]
    assert len(dialects) == len(set(dialects))


def test_a_parenthesised_complement_is_absent_from_the_transcription(client):
    """PA5: the complement is dropped entirely, not rendered unstressed in
    parentheses. `ta (på)` transcribes the bare head."""
    body = _post(client, query="ta (på)", pos="verb").get_json()
    standard = next(c for c in body["candidates"] if c["dialect"] == "standard")
    assert standard["ipa"] == "¹tɑː"
    assert "(" not in standard["ipa"] and ")" not in standard["ipa"]
    # A dropped complement is not a gap.
    assert "partial" not in standard


def test_a_particle_verb_differs_from_a_verb_with_a_complement(client):
    """PA3: the distinction this package exists for. `ta opp` is one
    prosodic word with compound accent; `ta (på)` is the bare verb."""
    particle = _post(client, query="ta opp", pos="verb").get_json()
    complement = _post(client, query="ta (på)", pos="verb").get_json()

    def standard(body):
        return next(c for c in body["candidates"] if c["dialect"] == "standard")["ipa"]

    assert standard(particle) == "²tɑː ɔpː"
    assert standard(complement) == "¹tɑː"
    assert standard(particle) != standard(complement)


def test_the_phrase_accent_follows_the_dialect(client):
    """PA3: samansetjingsaksent in the lavtone dialects (² on the head),
    partikkelaksent in the høytone ones (ˈ on the particle). Exactly one
    accent mark either way — never a concatenation of citation accents."""
    body = _post(client, query="ta opp", pos="verb").get_json()
    by_dialect = {c["dialect"]: c["ipa"] for c in body["candidates"]}
    for dialect in ("standard", "east", "central"):
        assert by_dialect[dialect] == "²tɑː ɔpː", dialect
    for dialect in ("west", "southwest", "north"):
        assert by_dialect[dialect] == "tɑː ˈɔpː", dialect
    for ipa in by_dialect.values():
        assert sum(ipa.count(m) for m in ("¹", "²", "ˈ", "ˌ")) == 1, ipa


def test_the_pos_hint_reaches_the_head_only(client):
    """PA4: a `verb` hint applied per word made `seg` resolve to nst's
    verb-tagged row (`¹seːg`) instead of the pronoun (`¹sæ͡ɪ`)."""
    body = _post(client, query="glede seg", pos="verb").get_json()
    standard = next(c for c in body["candidates"] if c["dialect"] == "standard")
    assert standard["ipa"] == "²gleːdə sæ͡ɪ"
    assert "seːg" not in standard["ipa"]
    # PA4: the head's pos becomes the phrase's.
    assert standard["pos"] == ["verb"]


def test_a_reflexive_never_carries_the_particle_accent(client):
    """PA3: `seg` is a clitic. `glede seg` is a reflexive verb, not a
    particle verb, so the head keeps its own lexical accent in EVERY
    dialect — including the høytone ones."""
    body = _post(client, query="glede seg", pos="verb").get_json()
    for candidate in body["candidates"]:
        assert "ˈsæ͡ɪ" not in candidate["ipa"]
        assert candidate["ipa"].startswith("²")


def test_the_accent_lands_on_the_last_non_reflexive_particle_word(client):
    body = _post(client, query="legge seg ned", pos="verb").get_json()
    by_dialect = {c["dialect"]: c["ipa"] for c in body["candidates"]}
    assert by_dialect["standard"] == "²lɛgːə sæ͡ɪ neː"
    # høytone: the accent is on `ned`, never on the reflexive.
    assert by_dialect["west"] == "lɛgːɑ sæ͡ɪ ˈneː"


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
    assert resp.get_json() == {"ipa": "¹ʋatnə"}


def test_normalize_without_an_ipa_field_is_a_400(client):
    assert client.post("/ipa/normalize", json={}, headers=AUTH).status_code == 400


def test_normalize_creates_no_cache_row(client):
    before = _lookup_cache_row_count()
    client.post("/ipa/normalize", json={"ipa": "[ˈʋàtnə]"}, headers=AUTH)
    assert _lookup_cache_row_count() == before


def test_pre_change_cache_rows_are_not_served(client):
    """PA11: the cache identity carries a version, so a row written under
    the old (`'`/`"`, `tokens`) shape is unreachable — including the
    per-word rows a phrase is assembled from, which hold the old marks."""
    from routes.ipa import IPA_CACHE_VERSION, _cache_input
    from cache import input_hash

    current = _cache_input("ta opp", "nb")
    assert current["v"] == IPA_CACHE_VERSION
    assert input_hash(current) != input_hash({"query": "ta opp", "lang": "nb"})


def test_a_lemma_request_field_is_rejected(client):
    """PA8: no lemma filter exists; accepting it silently would let a caller
    believe it had narrowed the answer."""
    resp = _post(client, query="tanken", lemma="tanke")
    assert resp.status_code == 400
    assert "lemma" in resp.get_json()["error"]


def test_nst_proper_names_keep_their_part_of_speech(client):
    """PA7: ~58 000 rows carry `PM|person|SUR`-style compound tags."""
    body = _post(client, query="Agersborg").get_json()
    standard = next(c for c in body["candidates"] if c["dialect"] == "standard")
    assert standard["pos"] == ["egennavn"]


def test_a_blank_provider_pos_is_omitted_not_empty(client):
    """PA7: NST's own `pos` column is empty on 2 640 rows. `stillet` is one;
    `pos` is omitted, never `[]` (candidate-contract)."""
    body = _post(client, query="stillet").get_json()
    standard = [c for c in body["candidates"] if c["dialect"] == "standard"]
    assert any("pos" not in c for c in standard)
    assert all(c.get("pos") != [] for c in body["candidates"])


def test_a_compound_the_provider_lacks_is_not_decomposed(client):
    """PA9: deriving a compound's toneme from its elements is unreliable
    (`brannbil` is tone 1, `fjellrev` tone 2 from the same shape)."""
    assert _post(client, query="bokhyllestativ").get_json()["candidates"] == []


# --- found in review, 2026-12-08 ---------------------------------------


def test_a_repeat_call_returns_the_same_phrase(client):
    """The cache round-trip must not change the answer. A stored assembly
    is hint-free (D3), but which candidate each word contributes depends on
    the hint (PA4) — so an assembled phrase is re-assembled per request
    instead of being served from its own row."""
    def central(body):
        return next(c for c in body["candidates"] if c["dialect"] == "central")["ipa"]

    cold = _post(client, query="glede seg", pos="verb", forceRefresh=True).get_json()
    assert central(cold) == "²gleːd sæ͡ɪ"
    for _ in range(3):
        again = _post(client, query="glede seg", pos="verb").get_json()
        assert central(again) == "²gleːd sæ͡ɪ"


def test_the_whole_phrase_probe_does_not_poison_the_request_row(client):
    """smia's own assembly and the provider's (empty) whole-phrase answer
    for the same string are different artifacts and must not share a cache
    id — a `å ta opp` refresh used to leave an empty row that every later
    `ta opp` call was served from."""
    a = _post(client, query="å ta opp", forceRefresh=True).get_json()
    b = _post(client, query="ta opp", pos="verb").get_json()
    assert a["candidates"] == b["candidates"]
    assert b["candidates"], "the phrase row was poisoned by the whole-phrase probe"


def test_secondary_stress_survives_the_phrase_accent(client):
    """PA1: `ˌ` is NOFABET-derived data about the word's own structure, not
    the phrase accent, and is never stripped by the assembly step."""
    from routes.ipa import _deaccent, _place_accent

    assert _place_accent("²vɑskəmɑˌʃɪːn", "²") == "²vɑskəmɑˌʃɪːn"
    assert _deaccent("²vɑskəmɑˌʃɪːn") == "vɑskəmɑˌʃɪːn"
    body = _post(client, query="vaskemaskin").get_json()
    assert "ˌ" in body["candidates"][0]["ipa"]


def test_a_query_that_is_not_a_particle_verb_gets_no_computed_accent(client):
    """PA3 is a rule about particle verbs. `en stor bil` is not one, so no
    phrase prosody is asserted and no word is deaccented."""
    from routes.ipa import _phrase_words

    assert _phrase_words("en stor bil") == (["stor", "bil"], None)
    body = _post(client, query="en stor bil").get_json()
    ipa = next(c for c in body["candidates"] if c["dialect"] == "standard")["ipa"]
    assert sum(ipa.count(m) for m in ("¹", "²", "ˈ")) == 2, ipa


def test_no_accent_is_asserted_when_the_bearer_word_is_missing(client):
    """The mark is never moved onto another word to fill the gap."""
    from routes.ipa import _assemble

    head_only = [
        ("tulle", [{"ipa": "²tʉlːə", "dialect": "west", "notation": "phonemic"}]),
        ("qzxnotaword999", []),
    ]
    candidate = _assemble(head_only, [], 1)[0]
    assert candidate["partial"] is True
    assert "…" in candidate["ipa"]
    assert "ˈ" not in candidate["ipa"]


def test_a_reciprocal_is_never_the_accent_bearer(client):
    """`hverandre` is a reciprocal pronoun, not a particle (PA3)."""
    from routes.ipa import _phrase_words

    assert _phrase_words("hjelpe hverandre") == (["hjelpe", "hverandre"], 0)
    assert _phrase_words("ta med seg") == (["ta", "med", "seg"], 1)


def test_a_missing_particle_affects_only_the_dialects_that_accent_it(client):
    """PI35: the rule is about the accent BEARER, not the particle. In the
    høytone dialects the particle IS the bearer, so a missing one leaves no
    mark; in the lavtone dialects the bearer is the head, which is present,
    so the computed compound accent is still placed."""
    body = _post(client, query="ta blurfz", pos="verb").get_json()
    by_dialect = {c["dialect"]: c for c in body["candidates"]}
    for dialect in ("west", "southwest", "north"):
        candidate = by_dialect[dialect]
        assert candidate["partial"] is True
        assert "…" in candidate["ipa"]
        assert sum(candidate["ipa"].count(m) for m in ("¹", "²", "ˈ")) == 0, candidate
    for dialect in ("standard", "east", "central"):
        candidate = by_dialect[dialect]
        assert candidate["partial"] is True
        assert candidate["ipa"].startswith("²"), candidate

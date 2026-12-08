"""The `pygmalion` /tts adapter, on the `tts-afterfixes` contract: one
`{sha256, source, transcript, dialect, place}` candidate per recording, in the
fixed DIALECT order (TA1/TA2/TA4) with every take kept. `voice` means the
SPEAKER, which this corpus does not name, so it is never emitted. Matching is
containment (TA7): the exact/`match_key` tiers find the rows, and a transcript
that is a SUBSET of the query is dropped — the old tier 3, which answered
`stille opp` with a recording of `stille`, is gone.
Seeds `pygmalion_audio` itself, so no real corpus is required; the end-to-end
tests go through the real app."""

from __future__ import annotations

import hashlib

import pytest

from adapters.pygmalion_tts import PygmalionTtsAdapter
from app import app as real_app
from audio_cache import store
from db.models import PygmalionAudio, TtsAudio
from db.session import get_sessionmaker
from norwegian import normalize_match_key

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture(autouse=True)
def _clean_pygmalion():
    Session = get_sessionmaker()
    with Session() as db:
        db.query(PygmalionAudio).delete()
        db.query(TtsAudio).delete()
        db.commit()
    yield


def _seed(*entries):
    """entries: (word as the corpus spells it, dialect, take, audio_bytes),
    stored the way `import_pygmalion` stores them. Returns the sha256s in order."""
    shas = []
    with get_sessionmaker()() as db:
        for word, dialect, take, data in entries:
            sha = store(db, data, "audio/mpeg")
            db.add(PygmalionAudio(
                word=word.casefold(), dialect=dialect, take=take, sha256=sha,
                match_key=normalize_match_key(word), text=word,
            ))
            shas.append(sha)
        db.commit()
    return shas


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _lookup(text, lang="nb"):
    return PygmalionTtsAdapter().lookup({"query": text, "lang": lang})["candidates"]


def test_one_candidate_per_recording_in_dialect_order_with_exact_keys():
    o0, o1, b0 = _seed(
        ("led", "Oslo", 0, b"o0"), ("led", "Oslo", 1, b"o1"), ("led", "Bergen", 0, b"b0")
    )
    cands = _lookup("led")
    # TA2: east before west, and BOTH Oslo takes are kept.
    assert [(c["place"], c["sha256"]) for c in cands] == [
        ("Oslo", o0), ("Oslo", o1), ("Bergen", b0),
    ]
    assert [c["dialect"] for c in cands] == ["east", "east", "west"]
    for c in cands:
        # TA1: no `voice` — the corpus names no speaker. TA4: `transcript`
        # is always present.
        assert set(c) == {"sha256", "source", "transcript", "dialect", "place"}
        assert c["source"] == "human" and c["transcript"] == "led"


def test_the_fixed_dialect_order_is_used_not_the_place_name():
    _seed(("hus", "Trondheim", 0, b"c"), ("hus", "Oslo", 0, b"o"),
          ("hus", "Tromsø", 0, b"n"), ("hus", "Stavanger", 0, b"sw"))
    # TA2: DIALECTS order — east, southwest, west, central, north — not
    # alphabetical and not Oslo-first-then-arbitrary.
    assert [c["dialect"] for c in _lookup("hus")] == ["east", "southwest", "central", "north"]
    assert [c["place"] for c in _lookup("hus")] == ["Oslo", "Stavanger", "Trondheim", "Tromsø"]


def test_recordings_within_a_dialect_keep_take_order():
    _seed(("hus", "Oslo", 2, b"c"), ("hus", "Oslo", 0, b"a"), ("hus", "Oslo", 1, b"b"))
    assert [x["sha256"] for x in _lookup("hus")] == [_sha(b"a"), _sha(b"b"), _sha(b"c")]


def test_casefold_and_surrounding_whitespace_are_ignored():
    _seed(("led", "Oslo", 0, b"x"))
    assert _lookup("  Led ") == _lookup("led") != []


def test_phrases_match_exactly_or_not_at_all():
    _seed(("la du", "Oslo", 0, b"x"))
    assert len(_lookup("la du")) == 1
    assert _lookup("la deg") == []


def test_unknown_word_is_empty_not_an_error():
    assert PygmalionTtsAdapter().lookup({"query": "qzxnotaword", "lang": "nb"}) == {"candidates": []}


def test_count_function_reports_recordings_live():
    from adapters.pygmalion_tts import pygmalion_audio_count
    with get_sessionmaker()() as db:
        assert pygmalion_audio_count(db) == 0
    _seed(("led", "Oslo", 0, b"a"), ("led", "Bergen", 0, b"b"), ("ledd", "Oslo", 0, b"c"))
    with get_sessionmaker()() as db:
        assert pygmalion_audio_count(db) == 3


def test_registered_as_a_tts_provider_with_a_count_source():
    from registry import registry
    assert "pygmalion" in registry.providers_for("tts")
    _seed(("led", "Oslo", 0, b"a"), ("led", "Oslo", 1, b"b"))
    with get_sessionmaker()() as db:
        assert registry.counts_for(db, "tts")["pygmalion"] == 2


def test_other_languages_get_no_candidates():
    _seed(("led", "Oslo", 0, b"x"))
    assert _lookup("led", lang="en") == []


# ───────────── fuzzy tiers (tts-candidate-matching spec scenarios) ─────────────

def test_article_stored_word_found_by_its_bare_form():
    # TA7: `normalize_match_key` ignores the article on both sides, so
    # `avis` finding `ei avis` is an EXACT match, not a subset.
    o, b = _seed(("ei avis", "Oslo", 0, b"o"), ("ei avis", "Bergen", 0, b"b"))
    assert _lookup("avis") == [
        {"sha256": o, "source": "human", "transcript": "ei avis",
         "dialect": "east", "place": "Oslo"},
        {"sha256": b, "source": "human", "transcript": "ei avis",
         "dialect": "west", "place": "Bergen"},
    ]
    assert _lookup("ei avis") == _lookup("avis")


def test_article_in_the_query():
    # X1: smia reduces `query` to its base form before the provider sees
    # it, so an article in the query is an exact hit of the stored word and
    # the two queries answer identically.
    (sha,) = _seed(("bil", "Oslo", 0, b"x"))
    expected = [{"sha256": sha, "source": "human", "transcript": "bil",
                 "dialect": "east", "place": "Oslo"}]
    assert _lookup("en bil") == expected
    assert _lookup("bil") == expected


def test_infinitive_marker_in_the_query():
    (sha,) = _seed(("stille", "Oslo", 0, b"x"))
    expected = [{"sha256": sha, "source": "human", "transcript": "stille",
                 "dialect": "east", "place": "Oslo"}]
    assert _lookup("å stille") == expected
    assert _lookup("stille") == expected


def test_compound_written_with_plus():
    _seed(("bok + handel", "Oslo", 0, b"x"), ("flagg  + stang", "Oslo", 0, b"y"))
    assert [c["transcript"] for c in _lookup("bokhandel")] == ["bok + handel"]
    assert [c["transcript"] for c in _lookup("flaggstang")] == ["flagg  + stang"]


def test_punctuation_and_case_transcript_is_verbatim():
    _seed(("Hallo!", "Oslo", 0, b"x"), ("Hva heter du?", "Oslo", 0, b"y"))
    assert [c["transcript"] for c in _lookup("hallo")] == ["Hallo!"]
    assert [c["transcript"] for c in _lookup("Hva heter du")] == ["Hva heter du?"]


def test_an_exact_hit_carries_its_transcript_too():
    # TA4: `transcript` is ALWAYS present, even when it equals the query.
    _seed(("Hallo!", "Oslo", 0, b"x"))
    assert _lookup("hallo!")[0]["transcript"] == "Hallo!"


def test_a_subset_recording_is_never_offered():
    """TA7, replacing the old tier 3: `stille opp` answered with a
    recording of `stille` is the WRONG word, not a last resort."""
    _seed(("stille", "Oslo", 0, b"x"))
    assert _lookup("stille opp") == []
    assert _lookup("stille på") == []
    assert _lookup("roe seg") == []  # `roe` not stored


def test_a_superset_recording_is_listed_without_its_sha256():
    """TA7 is not only a filter — it WIDENS: a recording whose transcript
    contains the headword is offered, for every provider. TA8 then lists it
    rather than handing the bytes over, so one candidate shape holds
    everywhere."""
    (exact, _phrase) = _seed(("heter", "Oslo", 0, b"bare"),
                             ("Hva heter du?", "Oslo", 0, b"phrase"))
    cands = _lookup("heter")
    assert [c["transcript"] for c in cands] == ["heter", "Hva heter du?"]
    assert cands[0]["sha256"] == exact and "audio" not in cands[0]
    assert cands[1]["audio"] is True and "sha256" not in cands[1]


def test_containment_is_whole_word_only():
    """`stillas` contains the letters of `stille` and is a different
    word — `LIKE` is only the pre-filter, never the decision."""
    _seed(("stillas", "Oslo", 0, b"x"))
    assert _lookup("stille") == []


def test_a_phrase_recording_answers_its_own_query():
    # The stored phrase is an exact match for the phrase query; the bare
    # `stille` recording is a subset and is not mixed in.
    _seed(("å stille opp", "Oslo", 0, b"phrase"), ("stille", "Oslo", 0, b"bare"))
    assert [(c["sha256"], c["transcript"]) for c in _lookup("stille opp")] == [
        (_sha(b"phrase"), "å stille opp"),
    ]


def test_exact_hit_is_not_diluted():
    (exact,) = _seed(("avis", "Oslo", 0, b"exact"))
    _seed(("ei avis", "Oslo", 0, b"fuzzy"))
    assert _lookup("avis") == [{"sha256": exact, "source": "human",
                                "transcript": "avis", "dialect": "east",
                                "place": "Oslo"}]


def test_lone_article_is_not_stripped_to_nothing():
    _seed(("en", "Oslo", 0, b"x"))
    assert [c["transcript"] for c in _lookup("en")] == ["en"]
    assert _lookup("å") == []


def test_rows_without_verbatim_text_fall_back_to_word_as_transcript():
    # Rows migrated before the re-import have match_key but no text.
    with get_sessionmaker()() as db:
        sha = store(db, b"x", "audio/mpeg")
        db.add(PygmalionAudio(word="ei avis", dialect="Oslo", take=0, sha256=sha,
                              match_key="avis", text=None))
        db.commit()
    assert [c["transcript"] for c in _lookup("avis")] == ["ei avis"]


def test_identical_audio_is_deduplicated_by_sha256():
    _seed(("led", "Oslo", 0, b"same"), ("led", "Bergen", 0, b"same"))
    cands = _lookup("led")
    assert len(cands) == 1 and cands[0]["place"] == "Oslo"


def test_an_unmapped_place_still_answers_without_a_dialect():
    """TA1 never guesses: a town outside the shared place table carries no
    `dialect` key rather than a made-up one, and sorts last."""
    _seed(("led", "Oslo", 0, b"o"), ("led", "Narvik", 0, b"n"))
    cands = _lookup("led")
    assert [c["place"] for c in cands] == ["Oslo", "Narvik"]
    assert "dialect" not in cands[1]


# ───────────────────────── through the real app ─────────────────────────

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    return real_app.test_client()


def test_post_tts_returns_candidates_and_get_serves_the_bytes(client):
    (sha,) = _seed(("led", "Oslo", 0, b"ID3-fake-mp3"))
    resp = client.post("/tts", json={"query": "led", "lang": "nb", "provider": "pygmalion"}, headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["provider"] == "pygmalion"
    assert body["candidates"] == [{
        "sha256": sha, "source": "human", "transcript": "led",
        "dialect": "east", "place": "Oslo",
    }]

    audio = client.get(f"/tts/{sha}", headers=AUTH)
    assert audio.status_code == 200
    assert audio.data == b"ID3-fake-mp3" and audio.headers["Content-Type"].startswith("audio/mpeg")


def test_post_tts_miss_is_a_successful_empty_response(client):
    resp = client.post("/tts", json={"query": "qzxnotaword", "lang": "nb", "provider": "pygmalion"}, headers=AUTH)
    assert resp.status_code == 200 and resp.get_json()["candidates"] == []


def test_providers_lists_pygmalion_with_a_live_count(client):
    first = client.get("/providers", headers=AUTH).get_json()
    assert "pygmalion" in first["tts"]
    assert first["counts"]["tts"]["pygmalion"] == 0

    _seed(("led", "Oslo", 0, b"a"), ("led", "Oslo", 1, b"b"))
    second = client.get("/providers", headers=AUTH).get_json()
    assert second["counts"]["tts"]["pygmalion"] == 2  # live, no restart

"""`forvo` on `/tts` (`link-providers` L1), against fixtures taken from the
live API on 2026-12-15 — the same measurements the change's design rests on.

Nothing here calls Forvo: `_search` / `_pronunciations` are patched, and
audio is a short byte string, so the containment rule, the country filter
and the exact/superset split are what is under test.
"""

from __future__ import annotations

from unittest.mock import patch

from adapters.forvo import ForvoTtsAdapter
from registry import registry


# --- the measured data -----------------------------------------------------
#
# `words-search` answers, verbatim in shape: `original` is the entry as
# written, `num_pronunciations` is a STRING in the real responses.
SEARCH = {
    "overraske": [
        {"original": "overraske", "num_pronunciations": "0"},
        {"original": "å overraske", "num_pronunciations": "1"},
    ],
    "vilje": [
        {"original": "vilje", "num_pronunciations": "0"},
        {"original": "med vilje", "num_pronunciations": "1"},
        {"original": "en vilje", "num_pronunciations": "0"},
        {"original": "med vitende og vilje", "num_pronunciations": "0"},
    ],
    "hus": [
        {"original": "hus", "num_pronunciations": "1"},
        {"original": "Kunsternes Hus", "num_pronunciations": "1"},
        {"original": "små hus", "num_pronunciations": "0"},
        {"original": "okkupert hus", "num_pronunciations": "1"},
        {"original": "Representantenes hus", "num_pronunciations": "1"},
        {"original": "et lite hus", "num_pronunciations": "1"},
        {"original": "okkupere et hus", "num_pronunciations": "0"},
        {"original": "et hus", "num_pronunciations": "1"},
        {"original": "jeg vil kjøpe et stort hus", "num_pronunciations": "0"},
    ],
    "hygge": [{"original": "hygge", "num_pronunciations": "4"}],
    "med vilje": [{"original": "med vilje", "num_pronunciations": "1"}],
}


def _rec(rec_id, user, country="Norway", rate=0, votes=0, hits=0):
    return {
        "id": rec_id, "username": user, "country": country, "sex": "m",
        "rate": rate, "num_positive_votes": votes, "hits": hits,
        "pathmp3": f"https://apifree.forvo.com/audio/{rec_id}",
    }


PRONUNCIATIONS = {
    "å overraske": [_rec(1, "alexanderen18")],
    "med vilje": [_rec(351591, "andrewh1112", hits=1403)],
    "hus": [_rec(10, "Angelhead")],
    "et hus": [_rec(11, "mabo3")],
    "et lite hus": [_rec(12, "FredrikMH")],
    "okkupert hus": [_rec(13, "kytrinyx")],
    "Kunsternes Hus": [_rec(14, "vikungen1")],
    "Representantenes hus": [_rec(15, "FredrikMH")],
    # The measured `hygge` list, including the German contributor.
    "hygge": [
        _rec(4705740, "LilBlossom78", rate=1, votes=1, hits=59038),
        _rec(5608453, "MartinSalthe", country="Germany", rate=1, votes=1, hits=19549),
        _rec(5615632, "astarkvedja", rate=2, votes=2, hits=65040),
        _rec(8101094, "Voitk", rate=0, votes=0, hits=1556),
    ],
}


class _Audio:
    headers = {"Content-Type": "audio/mpeg"}

    def __init__(self, url):
        self.content = url.encode()

    def raise_for_status(self):
        pass


def _lookup(query: str):
    with patch("adapters.forvo._search", side_effect=lambda term, code: SEARCH[term]), \
         patch("adapters.forvo._pronunciations",
               side_effect=lambda text, code: PRONUNCIATIONS.get(text, [])), \
         patch("adapters.forvo.requests.get", side_effect=lambda url, **kw: _Audio(url)):
        return ForvoTtsAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


def _by_transcript(candidates):
    return {c["transcript"]: c for c in candidates}


# --- L1.2 / L1.3: the literal index ---------------------------------------

def test_the_bare_form_has_nothing_and_the_infinitive_does():
    # The whole reason the adapter searches instead of looking one form up:
    # Forvo holds 0 recordings of `overraske` and 1 of `å overraske`.
    candidates = _lookup("overraske")
    assert [c["transcript"] for c in candidates] == ["å overraske"]
    assert candidates[0]["voice"] == "alexanderen18"
    # `å overraske` is the same HEADWORD as the query, so it is exact.
    assert "sha256" in candidates[0]


def test_the_same_candidate_answers_the_marked_infinitive():
    assert _lookup("å overraske") == _lookup("overraske")


# --- L1.4 / L1.5 / L1.6: containment ---------------------------------------

def test_the_article_does_not_split_the_answer():
    for query in ("et hus", "hus"):
        exact = [c for c in _lookup(query) if "sha256" in c]
        assert [(c["transcript"], c["voice"]) for c in exact] == [
            ("hus", "Angelhead"), ("et hus", "mabo3"),
        ], query


def test_a_longer_entry_is_listed_not_downloaded():
    listed = _by_transcript([c for c in _lookup("hus") if "sha256" not in c])
    assert set(listed) == {
        "et lite hus", "okkupert hus", "Kunsternes Hus", "Representantenes hus",
    }
    for candidate in listed.values():
        assert candidate["audio"] is True


def test_an_entry_with_no_recording_is_dropped():
    assert "små hus" not in _by_transcript(_lookup("hus"))
    transcripts = set(_by_transcript(_lookup("vilje")))
    assert transcripts == {"med vilje"}


def test_a_superset_carries_the_word_when_the_word_has_nothing():
    candidate = _by_transcript(_lookup("vilje"))["med vilje"]
    assert candidate["audio"] is True and "sha256" not in candidate


def test_fetching_the_listed_superset_directly_downloads_it():
    candidates = _lookup("med vilje")
    assert len(candidates) == 1 and "sha256" in candidates[0]


# --- L1.9 / L1.10: contributors --------------------------------------------

def test_a_foreign_contributor_is_excluded_and_every_recording_is_offered():
    candidates = _lookup("hygge")
    # All four Norwegian-language recordings minus the German contributor,
    # ordered by rate, then positive votes, then hits.
    assert [c["voice"] for c in candidates] == ["astarkvedja", "LilBlossom78", "Voitk"]
    assert "MartinSalthe" not in {c["voice"] for c in candidates}


def test_every_candidate_is_human_named_and_genderless():
    for candidate in _lookup("hygge") + _lookup("hus"):
        assert candidate["source"] == "human"
        assert candidate["voice"]
        assert "gender" not in candidate


# --- L1.11: the token is the availability precondition ---------------------

def test_forvo_is_absent_from_tts_without_its_token(monkeypatch):
    # `monkeypatch`, not a hand-rolled save/restore: the real token comes
    # from smia/.env in the dev container, and leaking its removal would
    # silently change what every LATER test module sees in /providers.
    monkeypatch.delenv("FORVO_TOKEN", raising=False)
    assert "forvo" not in registry.providers_for("tts")
    # ... and still a link provider either way.
    assert "forvo" in registry.providers_for("links")


def test_forvo_is_present_with_its_token(monkeypatch):
    monkeypatch.setenv("FORVO_TOKEN", "test-token")
    assert "forvo" in registry.providers_for("tts")

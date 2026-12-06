"""`/tts` for kaikki (design KT1-KT4), against the real imported dump."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import text

from adapters.kaikki_tts import KaikkiTtsAdapter, _voice_for
from db.session import session_scope


def _audio(url, **kwargs):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.content = url.encode()
    return resp


def _lookup(query):
    with patch("adapters.kaikki_tts.requests.get", side_effect=_audio) as mock_get:
        result = KaikkiTtsAdapter().lookup({"query": query, "lang": "nb"})
    return result, mock_get


def _urls_for(word: str) -> list[str]:
    with session_scope() as db:
        rows = db.execute(
            text("SELECT sounds FROM kaikki_entry WHERE lower(word) = lower(:w)"), {"w": word}
        ).all()
    urls = []
    for (sounds,) in rows:
        for sound in sounds or ():
            if sound.get("mp3_url"):
                urls.append(sound["mp3_url"])
    return urls


def test_one_candidate_per_distinct_url_across_the_words_pos_rows():
    # KT1: kaikki stores the SAME sounds array on every PoS row of a word
    # (`akt` is filed under several PoS rows), and the old adapter returned one candidate per
    # row — downloading the same recording twice.
    urls = _urls_for("akt")
    if not urls:
        pytest.skip("no kaikki recording for `akt` in this import")
    assert len(urls) > len(set(urls)), "the duplication this test is about"

    result, mock_get = _lookup("akt")
    assert len(result["candidates"]) == len(set(urls))
    assert mock_get.call_count == len(set(urls))


def test_candidates_carry_no_pos_and_no_gender():
    # KT2: a kaikki recording is word-level by construction.
    result, _ = _lookup("akt")
    for candidate in result["candidates"]:
        assert "pos" not in candidate
        assert "gender" not in candidate


def test_every_candidate_carries_source_human():
    result, _ = _lookup("akt")
    assert result["candidates"]
    assert all(c["source"] == "human" for c in result["candidates"])


def test_the_lookup_is_case_insensitive():
    lower, _ = _lookup("akt")
    upper, _ = _lookup("Akt")
    assert lower == upper


def test_an_inflected_form_is_not_resolved_to_its_lemma():
    # X1: `husene` must find no recording rather than playing `hus`. The
    # lookup is on the base form only, with no form resolution at all.
    result, mock_get = _lookup("husene")
    assert result == {"candidates": []}
    assert mock_get.call_count == 0


def test_voice_comes_from_a_dialect_tag_then_an_ll_filename_then_nothing():
    assert _voice_for({"tags": ["Fredrikstad", "dialectal"]}, "x.mp3") == "Fredrikstad"
    assert _voice_for({}, "https://x/LL-Q9043 (nor)-Jorunn-akt.wav.mp3") == "Jorunn"
    assert _voice_for({}, "https://x/NB - Pronunciation of Norwegian Bokm%C3%A5l %C2%ABabort%C2%BB.ogg.mp3") is None

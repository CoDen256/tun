"""`/tts` for dict.cc, rebuilt on design DT1-DT5.

The payloads mirror what was measured live during the design session:
`rett` is one recording filed under eight entries spanning `adv`, `adj`,
`adj adv` and `noun {m}` in BOTH pairs, surrounded by nineteen phrase
recordings that must never be fetched.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from adapters.dictcc_api import DictccApiTtsAdapter, UnsupportedPairError
from cache import ProviderLookupError

# One shared recording id for every `rett` entry — dict.cc really does
# file one take under all of them.
_RETT_REC = "1332731"

_RETT_ENTRIES = [
    {"id": 1, "term1": "right", "term2": "rett [riktig]", "entry_type": "adj",
     "vt_usage": 9, "sort_num": 12},
    {"id": 2, "term1": "straight", "term2": "rett [direkte]", "entry_type": "adj adv",
     "vt_usage": 5, "sort_num": 12},
    {"id": 3, "term1": "court", "term2": "rett {m} [domstol]", "entry_type": "noun",
     "vt_usage": 20, "sort_num": 16},
    # Everything below is a PHRASE: DT1 drops it before any audio fetch.
    {"id": 4, "term1": "plain and simple", "term2": "rett og slett", "entry_type": "",
     "vt_usage": 0, "sort_num": 32},
    {"id": 5, "term1": "to be right", "term2": "å ha rett", "entry_type": "verb",
     "vt_usage": 0, "sort_num": 34},
    {"id": 6, "term1": "right angle", "term2": "rett vinkel", "entry_type": "noun",
     "vt_usage": 0, "sort_num": 26},
    {"id": 7, "term1": "The customer is always right.", "term2": "Kunden har alltid rett.",
     "entry_type": "", "vt_usage": 0, "sort_num": 52},
]

_STILLE_ENTRIES = [
    {"id": 11, "term1": "quiet", "term2": "stille", "entry_type": "adj",
     "vt_usage": 7, "sort_num": 12},
    {"id": 12, "term1": "to change to sth.", "term2": "å stille om", "entry_type": "verb",
     "vt_usage": 0, "sort_num": 24},
    {"id": 13, "term1": "to feature", "term2": "å stille ut", "entry_type": "verb",
     "vt_usage": 0, "sort_num": 24},
    {"id": 14, "term1": "Sit still!", "term2": "Sitt stille!", "entry_type": "",
     "vt_usage": 0, "sort_num": 22},
]

_RECORDINGS = {
    1: [_RETT_REC], 2: [_RETT_REC], 3: [_RETT_REC],
    4: ["9001"], 5: ["9002"], 6: ["9003"], 7: ["9004"],
    11: ["2001"], 12: ["2002"], 13: ["2003"], 14: ["2004"],
}


def _json(entries):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {
        "translations": entries, "dir": 2,
        "inflections": "", "inflections_repl": "", "inflections_info": "",
    }
    return resp


def _recordings(params, calls):
    ids = [int(x) for x in params["id_str"].split(" ")[1:]]
    calls.append(ids)
    tokens = ["0"]
    for entry_id in ids:
        recs = _RECORDINGS.get(entry_id, [])
        tokens.append("|".join(f"{r}_mtbboy1993_xx_lid81_v" for r in recs) or "0")
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.text = " ".join(tokens) + " "
    return resp


def _audio(content):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.headers = {"Content-Type": "audio/mpeg"}
    resp.content = content
    return resp


class _Backend:
    """dict.cc, as far as this adapter can see it — including the fact
    that one recording id serves two different byte streams (DT3)."""

    def __init__(self, entries, alternate_encodings=True):
        self.entries = entries
        self.alternate_encodings = alternate_encodings
        self.audio_ids = []
        self.recording_calls = []
        self._toggle = {}

    def get(self, url, **kwargs):
        params = kwargs.get("params") or {}
        if "ajax_get_audiorecordings" in url:
            return _recordings(params, self.recording_calls)
        if "app_translations" in url:
            return _json(self.entries)
        rec_id = params["id"]
        self.audio_ids.append(rec_id)
        if self.alternate_encodings:
            flip = self._toggle[rec_id] = not self._toggle.get(rec_id, False)
            return _audio(b"take-A-" + rec_id.encode() if flip else b"take-B-" + rec_id.encode())
        return _audio(b"take-" + rec_id.encode())


def _lookup(backend, query="rett", lang="nb"):
    with patch("adapters.dictcc_api.requests.get", side_effect=backend.get):
        return DictccApiTtsAdapter().lookup({"query": query, "lang": lang})


def test_only_the_exact_headword_is_fetched():
    """TA8, keeping DT1's win while TA7 reverses DT1's rule: `rett` offers
    its four containing phrases but still downloads exactly one clip."""
    backend = _Backend(_RETT_ENTRIES)
    result = _lookup(backend)
    assert len(result["candidates"]) == 5
    assert backend.audio_ids == [_RETT_REC]


def test_a_superset_is_listed_without_its_audio():
    """TA7/TA8: a transcript CONTAINING the query's headword is offered as
    metadata — `audio: true`, no `sha256`, nothing downloaded."""
    candidates = _lookup(_Backend(_RETT_ENTRIES))["candidates"]
    by_transcript = {c["transcript"]: c for c in candidates}
    assert set(by_transcript) == {
        "rett", "rett og slett", "å ha rett", "rett vinkel",
        "Kunden har alltid rett.",
    }
    exact = by_transcript["rett"]
    assert exact["sha256"] and "audio" not in exact
    for phrase in ("rett og slett", "å ha rett", "rett vinkel", "Kunden har alltid rett."):
        assert by_transcript[phrase]["audio"] is True
        assert "sha256" not in by_transcript[phrase]


def test_a_subset_is_never_offered():
    """TA7's other half: `rett vinkel` must not be answered with `rett`."""
    candidates = _lookup(_Backend(_RETT_ENTRIES), query="rett vinkel")["candidates"]
    assert [c["transcript"] for c in candidates] == ["rett vinkel"]


def test_one_candidate_carries_every_part_of_speech_it_reads_for():
    # DT4 — the `rett` adjective/adverb bug: a recording is of a SOUND.
    candidate = _lookup(_Backend(_RETT_ENTRIES))["candidates"][0]
    assert set(candidate["pos"]) == {"substantiv", "adverb", "adjektiv"}
    assert candidate["pos"][0] == "substantiv"  # highest vt_usage first
    assert candidate["source"] == "human"
    assert candidate["voice"] == "mtbboy1993"
    # TA6: no `gender` field anywhere on /tts — it is readable from the
    # `{article}` marks inside `senses`.
    assert "gender" not in candidate and "sense" not in candidate
    # TA5: one member per distinct gender, the genderless entries merged
    # into one and the masculine one mapped to its ARTICLE (D2b holds).
    assert candidate["senses"] == ["[riktig / direkte]", "[domstol] {en}"]


def test_a_candidate_with_neither_sense_nor_gender_omits_senses():
    """TA5: never `senses: []` — the key is absent (candidate-contract)."""
    candidates = _lookup(_Backend(_STILLE_ENTRIES), query="stille")["candidates"]
    phrase = next(c for c in candidates if c["transcript"] == "å stille ut")
    assert "senses" not in phrase


def test_the_recording_id_is_the_identity_not_the_content_hash():
    # DT3 — dict.cc serves two encodings of one take, so a second lookup
    # must return the SAME sha256, not a second blob.
    backend = _Backend(_RETT_ENTRIES)
    first = _lookup(backend)["candidates"][0]["sha256"]
    second = _lookup(backend)["candidates"][0]["sha256"]
    assert first == second


def test_the_memo_never_hands_out_a_hash_whose_bytes_are_gone():
    """DT3's memo is only good while the BYTES are good. `tts_audio` is a
    disposable cache (the backup service prunes it) while
    `dictcc_recording` is not, so the memo must verify the blob and
    re-fetch when it is gone — otherwise `/tts` answers with a `sha256`
    that `GET /tts/{sha256}` cannot serve."""
    from sqlalchemy import text as sql_text

    from db.session import get_sessionmaker

    backend = _Backend(_RETT_ENTRIES)
    first = _lookup(backend)["candidates"][0]["sha256"]
    assert backend.audio_ids == [_RETT_REC]

    Session = get_sessionmaker()
    with Session() as db:
        db.execute(sql_text("DELETE FROM tts_audio WHERE sha256 = :s"), {"s": first})
        db.commit()

    second = _lookup(backend)["candidates"][0]["sha256"]
    assert backend.audio_ids == [_RETT_REC, _RETT_REC], "the gone blob must be re-fetched"
    with Session() as db:
        assert db.execute(
            sql_text("SELECT 1 FROM tts_audio WHERE sha256 = :s"), {"s": second}
        ).first() is not None, "the hash handed out must have bytes behind it"
        # ... and the memo now points at the bytes that exist.
        assert db.execute(
            sql_text("SELECT sha256 FROM dictcc_recording WHERE rec_id = :r"), {"r": _RETT_REC}
        ).scalar() == second

    # The memo is still consulted while the blob is there: a third lookup
    # downloads nothing.
    third = _lookup(backend)["candidates"][0]["sha256"]
    assert third == second
    assert backend.audio_ids == [_RETT_REC, _RETT_REC]


def test_one_recording_shared_by_several_entries_is_fetched_once():
    backend = _Backend(_RETT_ENTRIES)
    _lookup(backend)
    assert backend.audio_ids.count(_RETT_REC) == 1


def test_a_particle_verb_query_matches_the_particle_entry():
    # X1: the base form keeps a trailing particle, so `stille om` finds
    # `å stille om` — and only that one.
    result = _lookup(_Backend(_STILLE_ENTRIES), query="stille om")
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["transcript"] == "å stille om"
    # TA7: the bare `stille` recording is a SUBSET and is never offered.
    assert "stille" not in [c["transcript"] for c in result["candidates"][1:]]


def test_an_infinitive_marker_in_the_query_changes_nothing():
    bare = _lookup(_Backend(_STILLE_ENTRIES), query="stille")["candidates"]
    marked = _lookup(_Backend(_STILLE_ENTRIES), query="å stille")["candidates"]
    # TA7: `å` is ignored on both sides, so the two queries are one query —
    # the exact hit plus every recording containing it.
    assert [c["transcript"] for c in bare] == [c["transcript"] for c in marked] == [
        "stille", "å stille om", "å stille ut", "Sitt stille!",
    ]


def test_an_inflected_form_is_never_resolved_to_its_lemma():
    assert _lookup(_Backend(_RETT_ENTRIES), query="retten")["candidates"] == []


def test_the_recordings_endpoint_is_called_once_per_pair():
    backend = _Backend(_RETT_ENTRIES)
    _lookup(backend)
    # Two self-lookup pairs for `nb` (DENO, ENNO); one batched call each,
    # never one per entry.
    assert len(backend.recording_calls) == 2


def test_an_unsupported_language_raises():
    with pytest.raises(UnsupportedPairError):
        DictccApiTtsAdapter().lookup({"query": "chat", "lang": "fr"})


def test_a_text_error_for_the_only_recording_raises_rather_than_empty():
    class TextError(_Backend):
        def get(self, url, **kwargs):
            params = kwargs.get("params") or {}
            if "ajax_get_audiorecordings" in url or "app_translations" in url:
                return super().get(url, **kwargs)
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.headers = {"Content-Type": "text/plain"}
            resp.content = b"Error: Bot detected!"
            return resp

    with pytest.raises(ProviderLookupError):
        _lookup(TextError(_RETT_ENTRIES))

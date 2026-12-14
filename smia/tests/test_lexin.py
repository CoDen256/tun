"""Tests for the `lexin` provider (lexin-provider tasks 6.1-6.7): the shared
client and the /definitions and /expressions adapters. All network is
mocked with trimmed real responses from `tests/fixtures/lexin/`."""

from __future__ import annotations

import json
import pathlib

import pytest
import requests

from adapters import _lexin
from adapters.lexin_definitions import LexinDefinitionsAdapter, LexinExpressionsAdapter, split_idiom
from cache import UnsupportedPairError
from cache import ProviderLookupError
from registry import registry

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "lexin"


class _Resp:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")

    def json(self):
        return self.body


@pytest.fixture(autouse=True)
def no_pacing(monkeypatch):
    monkeypatch.setenv("LEXIN_MIN_INTERVAL_SECONDS", "0")
    monkeypatch.setattr(_lexin, "_last_call", None)


@pytest.fixture
def serve(monkeypatch):
    """serve("nb_nb_avlyse.json") makes every LEXIN call return that fixture and
    returns the list of recorded `(params, headers)` calls."""

    def _serve(name, status=200):
        body = json.loads((FIXTURES / name).read_text())
        calls = []

        def fake_get(url, params=None, headers=None, timeout=None):
            calls.append({"url": url, "params": params, "headers": headers})
            return _Resp(body, status)

        monkeypatch.setattr(_lexin.requests, "get", fake_get)
        return calls

    return _serve


# --- 6.1 prepare_query -----------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Avlyse", "avlyse"),
        ("  avlyse  ", "avlyse"),
        ("av og til", "av og til"),
        ("hund (dyr)", "hund dyr"),
        ("a|b;c/d,e", "a b c d e"),
        ('"hund"', "hund"),
        ("", ""),
    ],
)
def test_prepare_query(raw, expected):
    assert _lexin.prepare_query(raw) == expected


def test_empty_query_makes_no_request(serve):
    calls = serve("nb_nb_avlyse.json")
    assert _lexin.find("  ", "bokmål") == []
    assert calls == []


# --- 6.2 client ------------------------------------------------------------


def test_origin_header_and_params_are_sent(serve):
    calls = serve("nb_nb_avlyse.json")
    _lexin.find("Avlyse", "bokmål")
    assert calls[0]["headers"]["Origin"] == "https://lexin.oslomet.no"
    assert calls[0]["params"] == {
        "searchWord": "avlyse",
        "lang": "bokmål",
        "page": 1,
        "selectLang": "bokmål",
        "includeEngLang": 0,
    }


def test_access_denied_body_is_a_provider_failure_not_an_empty_result(serve):
    serve("access_denied.json")
    with pytest.raises(ProviderLookupError, match="Access denied"):
        _lexin.find("avlyse", "bokmål")


def test_http_403_is_a_provider_failure(serve):
    serve("nb_nb_avlyse.json", status=403)
    with pytest.raises(ProviderLookupError):
        _lexin.find("avlyse", "bokmål")


def test_network_error_is_wrapped(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(_lexin.requests, "get", boom)
    with pytest.raises(ProviderLookupError):
        _lexin.find("avlyse", "bokmål")


def test_non_json_body_is_a_provider_failure(monkeypatch):
    class _Bad(_Resp):
        def json(self):
            raise ValueError("not json")

    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Bad(None))
    with pytest.raises(ProviderLookupError):
        _lexin.find("avlyse", "bokmål")


def test_empty_result_is_a_valid_empty_answer(monkeypatch):
    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp({"result": [[]], "resArray": []}))
    assert _lexin.find("xyzzy", "bokmål") == []


def test_non_contiguous_rows_group_into_one_entry_and_markers_are_stripped(serve):
    serve("nb_nb_avlyse.json")
    entries = {e.id: e for e in _lexin.find("avlyse", "bokmål")}
    # 18211's `E-lem` row arrives after other entries' rows in the response.
    assert entries[18211].lemma == "ut~gå"
    assert entries[18211].headword == "utgå"
    assert entries[18211].definitions == ["gå ut, stryke, kansellere, avlyse"]
    assert entries[18211].pronunciations == ["u:tgå"]
    assert len(entries) == 4


def test_empty_text_rows_are_dropped(serve):
    serve("nb_nb_avlyse.json")
    entries = {e.id: e for e in _lexin.find("avlyse", "bokmål")}
    assert entries[47897].examples == ["flyvningen ble kansellert på grunn av tekniske feil", "kansellere en avtale"]
    assert "" not in entries[47897].definitions


def test_inflected_forms_expand_compound_shorthand_and_drop_noise(serve):
    serve("nb_nb_avlyse.json")
    entries = {e.id: e for e in _lexin.find("avlyse", "bokmål")}
    assert "utgår" in _lexin.inflected_forms(entries[18211])  # `-går` of ut~gå
    assert "utgikk" in _lexin.inflected_forms(entries[18211])
    forms = _lexin.inflected_forms(entries[26805])
    assert {"avlyse", "avlyser", "avlyste", "avlyst"} <= forms
    assert "å" not in forms and "har" not in forms


# --- 6.3 rate limiter ------------------------------------------------------


def test_second_call_within_the_interval_waits(serve, monkeypatch):
    serve("nb_nb_avlyse.json")
    monkeypatch.setenv("LEXIN_MIN_INTERVAL_SECONDS", "0.5")
    clock = {"t": 100.0}
    slept = []
    monkeypatch.setattr(_lexin, "_now", lambda: clock["t"])
    monkeypatch.setattr(_lexin, "_sleep", lambda s: (slept.append(s), clock.__setitem__("t", clock["t"] + s)))

    _lexin.find("avlyse", "bokmål")
    assert slept == []  # first call never waits
    clock["t"] += 0.2
    _lexin.find("avlyse", "bokmål")
    assert slept == [pytest.approx(0.3)]


def test_a_call_after_the_interval_does_not_wait(serve, monkeypatch):
    serve("nb_nb_avlyse.json")
    monkeypatch.setenv("LEXIN_MIN_INTERVAL_SECONDS", "0.5")
    clock = {"t": 100.0}
    slept = []
    monkeypatch.setattr(_lexin, "_now", lambda: clock["t"])
    monkeypatch.setattr(_lexin, "_sleep", slept.append)

    _lexin.find("avlyse", "bokmål")
    clock["t"] += 2
    _lexin.find("avlyse", "bokmål")
    assert slept == []


def test_zero_interval_never_sleeps(serve, monkeypatch):
    serve("nb_nb_avlyse.json")
    slept = []
    monkeypatch.setattr(_lexin, "_sleep", slept.append)
    _lexin.find("avlyse", "bokmål")
    _lexin.find("avlyse", "bokmål")
    assert slept == []


def test_default_interval_is_one_second(monkeypatch):
    monkeypatch.delenv("LEXIN_MIN_INTERVAL_SECONDS", raising=False)
    assert _lexin._min_interval() == 1.0



RAW = pathlib.Path(__file__).parent / "fixtures" / "lexin_raw"


@pytest.fixture
def serve_raw(monkeypatch):
    """Serve one of the raw payloads captured live during design
    (`fixtures/lexin_raw/<word>_<dict>.json`)."""

    def _serve(name):
        body = json.loads((RAW / name).read_text())
        monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp(body))

    return _serve


# --- 6.4 definitions: MOVED (definitions-split DF1) -----------------------
#
# `lexin` left `/translations` for the new `/definitions` kind, and its
# adapter tests moved with it, to tests/test_definitions.py.


# --- 6.5 ipa: REMOVED (design P10) ----------------------------------------
#
# LEXIN's `utt` is a learner respelling (`gar'a:sje`, `sji:`), not IPA, with
# no tone, and it is stored once per entry so an inflected form gets its
# lemma's pronunciation. `lexin` is no longer an /ipa provider; it remains a
# /definitions and /examples one.


# --- 6.6 examples: REMOVED (senses-and-expressions SE1) ------------------
#
# Usage examples now live inside the sense they illustrate on /definitions;
# idioms, related entries and compounds are /expressions.


def _definitions(text, **extra):
    return LexinDefinitionsAdapter().lookup({"query": text, "lang": "nb", **extra})["candidates"]


def _expressions(text, **extra):
    return LexinExpressionsAdapter().lookup({"query": text, "lang": "nb", **extra})["candidates"]


def test_an_entry_is_one_item_with_its_examples(serve):
    # SE9: `def` -> definition.nb, `eks` -> examples, on the same item.
    serve("nb_nb_avlyse.json")
    candidates = _definitions("avlyse")
    assert candidates == [{
        "entry": "avlyse",
        "pos": "verb",
        "definitions": [{
            "definition": {"nb": ["innstille", "stanse", "stoppe", "skrinlegge"]},
            "examples": [{"nb": "konserten ble avlyst"}],
        }],
    }]


def test_entries_group_by_pos_and_grammar_notes_stay_labels(serve_raw):
    # SX13: two candidates, adjektiv (2 items) and verb (3 items); "brukes
    # også som adverb" is a label, never an adverb candidate.
    serve_raw("stille_bokmål.json")
    candidates = _definitions("stille")
    assert [(c["pos"], len(c["definitions"])) for c in candidates] == [("adjektiv", 2), ("verb", 3)]
    verb = candidates[1]["definitions"]
    assert {"definition": {"nb": ["framføre", "rette"]},
            "examples": [{"nb": "stille et spørsmål"}, {"nb": "stille krav"}]} in verb
    assert candidates[0]["definitions"][0]["labels"] == ["brukes også som adverb"]


def test_a_parenthesised_complement_moves_to_the_item(serve_raw):
    # SE3 / SX14: `stille opp (for)` joins `stille opp` as a second item.
    serve_raw("stille_bokmål.json")
    candidates = _definitions("å stille opp")
    assert len(candidates) == 1 and candidates[0]["entry"] == "stille opp"
    assert candidates[0]["definitions"][1] == {
        "definition": {"nb": ["være til hjelp og støtte for noen"]},
        "complement": "for",
        "examples": [{"nb": "stille opp for vennene sine"}],
    }


def test_a_leading_usage_note_becomes_a_label(monkeypatch):
    rows = [
        {"id": 1, "sub_id": 1, "type": "E-lem", "text": "ta"},
        {"id": 1, "sub_id": 2, "type": "E-kat", "text": "verb"},
        {"id": 1, "sub_id": 3, "type": "E-def", "text": "(om tid:) vare, pågå"},
        {"id": 1, "sub_id": 4, "type": "E-eks", "text": "reisen tar 20 minutter"},
        {"id": 1, "sub_id": 5, "type": "N-kom", "text": "pol-2"},
    ]
    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp({"result": [rows]}))
    assert _definitions("ta")[0]["definitions"] == [{
        "definition": {"nb": ["vare", "pågå"]},
        "labels": ["om tid"],
        "examples": [{"nb": "reisen tar 20 minutter"}],
    }]


def test_an_entry_without_definition_keeps_its_examples(monkeypatch):
    rows = [
        {"id": 1, "sub_id": 1, "type": "N-lem", "text": "foo"},
        {"id": 1, "sub_id": 2, "type": "N-eks", "text": "et eksempel"},
    ]
    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp({"result": [rows]}))
    assert _definitions("foo") == [{"entry": "foo", "definitions": [{"examples": [{"nb": "et eksempel"}]}]}]


def test_only_nb_is_supported(serve):
    calls = serve("nb_nb_avlyse.json")
    for adapter in (LexinDefinitionsAdapter(), LexinExpressionsAdapter()):
        with pytest.raises(UnsupportedPairError):
            adapter.lookup({"query": "avlyse", "lang": "en"})
    assert calls == []


def test_cross_reference_carets_are_stripped_and_the_word_kept(monkeypatch):
    rows = [
        {"id": 1, "sub_id": 1, "type": "E-lem", "text": "glad"},
        {"id": 1, "sub_id": 2, "type": "E-kat", "text": "adjektiv"},
        {"id": 1, "sub_id": 3, "type": "E-def", "text": "tilfreds, lykkelig; motsatt av ^trist^"},
        {"id": 1, "sub_id": 4, "type": "E-eks", "text": "en ^glad^ nyhet"},
        {"id": 1, "sub_id": 5, "type": "E-idi", "text": "være ^glad^ i (like)"},
    ]
    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp({"result": [rows]}))
    item = _definitions("glad")[0]["definitions"][0]
    assert item["definition"]["nb"] == ["tilfreds", "lykkelig", "motsatt av trist"]
    assert item["examples"] == [{"nb": "en glad nyhet"}]
    assert _expressions("glad") == [{"expression": "være glad i", "definitions": [{"definition": {"nb": ["like"]}}]}]


def test_split_idiom_takes_the_final_balanced_group():
    assert split_idiom("ti stille! (vær stille!)") == ("ti stille!", "vær stille!")
    assert split_idiom("stille seg (tvilende) (være (tvilende))") == ("stille seg (tvilende)", "være (tvilende)")
    assert split_idiom("ta det som det kommer") == ("ta det som det kommer", None)


def test_expressions_related_entries_idioms_and_compounds(serve_raw):
    # SE10 / SX20.
    serve_raw("stille_bokmål.json")
    by_text = {c["expression"]: c for c in _expressions("stille")}
    assert by_text["stille opp"]["pos"] == "verb"
    assert len(by_text["stille opp"]["definitions"]) == 2
    assert by_text["stille opp"]["definitions"][1]["complement"] == "for"
    assert by_text["framstille"]["pos"] == "verb"
    assert by_text["ti stille!"] == {"expression": "ti stille!", "definitions": [{"definition": {"nb": ["vær stille!"]}}]}
    for bare in ("stillestående", "stilletiende", "stillbilde"):
        assert by_text[bare] == {"expression": bare}
    assert not any("~" in text for text in by_text)
    assert "stille" not in by_text


# --- 6.7 registry --------------------------------------------------------------


@pytest.mark.parametrize("kind", ["definitions", "expressions"])
def test_lexin_is_registered_for_its_two_kinds(kind):
    assert "lexin" in registry.providers_for(kind)


def test_lexin_left_translations():
    # definitions-split DF1: dictionary lookup is its own kind, so lexin is
    # not a provider of the one that takes free text.
    assert "lexin" not in registry.providers_for("translations")


@pytest.mark.parametrize("kind", ["tts", "inflections"])
def test_lexin_is_not_registered_for_tts_or_inflections(kind):
    assert "lexin" not in registry.providers_for(kind)

"""Tests for the `lexin` provider (lexin-provider tasks 6.1-6.7): the shared
client and the /translations, /ipa and /examples adapters. All network is
mocked with trimmed real responses from `tests/fixtures/lexin/`."""

from __future__ import annotations

import json
import pathlib

import pytest
import requests

from adapters import _lexin
from adapters.lexin_examples import LexinExamplesAdapter
from adapters.lexin_translate import LexinTranslateAdapter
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


# --- 6.4 translations --------------------------------------------------------


def _translate(frm, to, text):
    return LexinTranslateAdapter().lookup({"query": text, "lang_from": frm, "lang_to": to})


RAW = pathlib.Path(__file__).parent / "fixtures" / "lexin_raw"


@pytest.fixture
def serve_raw(monkeypatch):
    """Serve one of the raw payloads captured live during design
    (`fixtures/lexin_raw/<word>_<dict>.json`)."""

    def _serve(name):
        body = json.loads((RAW / name).read_text())
        monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp(body))

    return _serve


def test_nb_nb_keeps_only_the_queried_headword(serve_raw):
    # LX2, reversing "fuzzy hits SHALL NOT be filtered out": LEXIN answers
    # `fyr` with `brann`, `fyre`, `fyrstikk`, `ildsfarlig` … — entries whose
    # definition merely mentions the word.
    serve_raw("fyr_bokmål.json")
    candidates = _translate("nb", "nb", "en fyr")["candidates"]
    assert [c["text"] for c in candidates] == [
        "en mann, en kar",
        "flamme, ild; et brennende materiale",
        "et lysende tårn som skal vise vei for trafikken (til sjøs)",
    ]


def test_nb_nb_carries_pos_and_an_article_gender(serve_raw):
    serve_raw("fyr_bokmål.json")
    candidates = _translate("nb", "nb", "en fyr")["candidates"]
    assert all(c["pos"] == ["substantiv"] for c in candidates)
    assert [c["gender"] for c in candidates] == [["en"], ["en"], ["et"]]
    assert "uformelt" in candidates[0]["context"]


def test_nb_nb_groups_are_contiguous(serve_raw):
    # LX4/D4: the two `en` senses stay together, before the `et` one, in
    # LEXIN's own order.
    serve_raw("stille_bokmål.json")
    candidates = _translate("nb", "nb", "stille")["candidates"]
    genders_and_pos = [(tuple(c.get("pos") or ()), tuple(c.get("gender") or ())) for c in candidates]
    seen = []
    for key in genders_and_pos:
        if not seen or seen[-1] != key:
            assert key not in seen, "a (pos, gender) group must be contiguous"
            seen.append(key)
    assert any(c["pos"] == ["adjektiv"] for c in candidates)
    assert any(c["pos"] == ["verb"] for c in candidates)
    assert not any("framstille" in c["text"] for c in candidates)


def test_the_article_in_the_query_is_never_searched_for(monkeypatch):
    """D2b: the article is a HINT smia strips itself. LEXIN's search is
    literal, so sending `et fyr` made LEXIN itself answer with one entry
    of three and `ei bok` with none — the hint FILTERED, which X3 forbids.
    Both kinds that call LEXIN search the base form."""
    body = json.loads((RAW / "fyr_bokmål.json").read_text())
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(params)
        return _Resp(body)

    monkeypatch.setattr(_lexin.requests, "get", fake_get)

    _translate("nb", "nb", "et fyr")
    _translate("nb", "nb", "å stille")
    LexinExamplesAdapter().lookup({"query": "ei bok", "lang": "nb"})
    assert [c["searchWord"] for c in calls] == ["fyr", "stille", "bok"]


def test_the_article_orders_the_senses_and_never_drops_one(serve_raw):
    """LX4/X3 and acceptance 19: `et fyr` leads with the neuter sense and
    still returns all three, rather than returning only the neuter one."""
    from gender import gender_matches
    from ordering import order_candidates

    serve_raw("fyr_bokmål.json")
    plain = _translate("nb", "nb", "fyr")["candidates"]
    masc = _translate("nb", "nb", "en fyr")["candidates"]
    neuter = _translate("nb", "nb", "et fyr")["candidates"]
    assert len(plain) == len(masc) == len(neuter) == 3

    ordered = order_candidates(neuter, [], "et")
    assert len(ordered) == 3
    assert ordered[0]["gender"] == ["et"]
    assert {c["text"] for c in ordered} == {c["text"] for c in plain}

    # An `en/ei` noun is taken by EITHER article, in both directions.
    assert gender_matches("en", ["en/ei"]) and gender_matches("ei", ["en/ei"])
    assert gender_matches("en/ei", ["en"]) and gender_matches("en/ei", ["ei"])


def test_verb_no_partisipp_maps_onto_verb(serve_raw):
    serve_raw("stille_bokmål.json")
    for candidate in _translate("nb", "nb", "stille")["candidates"]:
        assert candidate["pos"][0] in ("verb", "adjektiv", "substantiv", "adverb")


def test_nb_nb_sends_selectlang_bokmaal(serve):
    calls = serve("nb_nb_avlyse.json")
    _translate("nb", "nb", "avlyse")
    assert calls[0]["params"]["selectLang"] == "bokmål"


def test_the_nb_en_pair_is_gone(serve):
    # LX1: LEXIN's "engelsk" dictionary is a separate English monolingual
    # dictionary searched by the query string, not a translation of the
    # Norwegian entry.
    calls = serve("nb_en_hand.json")
    with pytest.raises(_lexin.UnsupportedPairError):
        _translate("nb", "en", "hånd")
    assert calls == []


@pytest.mark.parametrize("frm, to", [("nb", "de"), ("en", "nb"), ("nb", "uk"), ("de", "nb"), ("nb", "en")])
def test_unsupported_pairs_fail_and_do_not_call_out(serve, frm, to):
    calls = serve("nb_nb_avlyse.json")
    with pytest.raises(_lexin.UnsupportedPairError):
        _translate(frm, to, "avlyse")
    assert calls == []


def test_unsupported_pair_is_a_provider_lookup_error():
    assert issubclass(_lexin.UnsupportedPairError, ProviderLookupError)


def test_translate_no_match_is_empty_not_an_error(monkeypatch):
    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp({"result": [[]]}))
    assert _translate("nb", "nb", "xyzzy") == {"candidates": []}


# --- 6.5 ipa: REMOVED (design P10) ----------------------------------------
#
# LEXIN's `utt` is a learner respelling (`gar'a:sje`, `sji:`), not IPA, with
# no tone, and it is stored once per entry so an inflected form gets its
# lemma's pronunciation. `lexin` is no longer an /ipa provider; it remains a
# /translations and /examples one.


# --- 6.6 examples ------------------------------------------------------------


def _examples(text, **extra):
    return LexinExamplesAdapter().lookup({"query": text, "limit": 10, **extra})["candidates"]


def test_examples_carry_the_entry_definition_as_sense(serve):
    serve("nb_nb_avlyse.json")
    assert {
        "example": "konserten ble avlyst",
        "type": "example",
        "pos": ["verb"],
        "sense": "innstille, stanse, stoppe, skrinlegge",
    } in _examples("avlyse")


def test_only_the_queried_headwords_examples_survive(serve):
    # L1, reversing "entries LEXIN returns because they merely contain the
    # query SHALL NOT be filtered out": `utgå`, `avblåse` and `kansellere`
    # are other headwords whose definitions mention `avlyse`.
    serve("nb_nb_avlyse.json")
    assert [c["example"] for c in _examples("avlyse")] == ["konserten ble avlyst"]


def test_an_idiom_becomes_an_expression_with_its_meaning_as_sense(serve_raw):
    serve_raw("stille_bokmål.json")
    candidates = _examples("stille")
    expressions = [c for c in candidates if c["type"] == "expression"]
    assert expressions
    assert candidates[0]["type"] == "expression", "expressions lead (L5)"
    assert {"example": "ti stille!", "type": "expression", "pos": ["adjektiv"],
            "sense": "vær stille!"} in expressions
    assert all("expression_examples" not in c for c in expressions)


def test_examples_never_carry_a_translation_field(serve):
    serve("nb_nb_avlyse.json")
    assert all(set(c) <= {"example", "type", "pos", "sense"} for c in _examples("avlyse"))


def test_the_limit_counts_non_expression_candidates_only(serve_raw):
    # E5: expressions come back in full (capped at 10) so a small limit
    # cannot be filled by them alone.
    serve_raw("stille_bokmål.json")
    candidates = LexinExamplesAdapter().lookup({"query": "stille", "limit": 2})["candidates"]
    expressions = [c for c in candidates if c["type"] == "expression"]
    others = [c for c in candidates if c["type"] != "expression"]
    assert len(others) == 2
    assert len(expressions) > 2


def test_examples_entry_without_definition_keeps_its_examples_without_sense(monkeypatch):
    rows = [
        {"id": 1, "sub_id": 1, "type": "N-lem", "text": "foo"},
        {"id": 1, "sub_id": 2, "type": "N-eks", "text": "et eksempel"},
    ]
    monkeypatch.setattr(_lexin.requests, "get", lambda *a, **k: _Resp({"result": [rows]}))
    assert _examples("foo") == [{"example": "et eksempel", "type": "example"}]


def test_examples_non_nb_lang_is_empty(serve):
    calls = serve("nb_nb_avlyse.json")
    assert _examples("avlyse", lang="en") == []
    assert calls == []


# --- 6.7 registry --------------------------------------------------------------


@pytest.mark.parametrize("kind", ["translations", "examples"])
def test_lexin_is_registered_for_the_three_kinds(kind):
    assert "lexin" in registry.providers_for(kind)


@pytest.mark.parametrize("kind", ["tts", "inflections"])
def test_lexin_is_not_registered_for_tts_or_inflections(kind):
    assert "lexin" not in registry.providers_for(kind)

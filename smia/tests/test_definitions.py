"""`POST /definitions` — the dictionary half of the old `/translations`
(`definitions-split`).

The dict.cc and lexin adapter tests moved here with their providers
(test_dictcc_api.py / test_lexin.py kept the kinds those providers still
answer). `dictcc_static` runs against the REAL imported dump, same
convention as test_dictcc_static.py; `dictcc_api`, `lexin` and `google`
run against captured payloads.

The `fixtures/google/` payloads are built from the shapes recorded live on
2026-12-08 in the change's design.md (DF8) — the probe that withdrew this
adapter's "dict[]'s pos describes the target word" claim.
"""

from __future__ import annotations

import json
import pathlib

from unittest.mock import MagicMock, patch

import pytest

from adapters import _lexin
from adapters.dictcc_api import DictccApiDefinitionsAdapter, UnsupportedPairError
from adapters.dictcc_static import DictccStaticAdapter
from adapters.google_translate import GoogleDefinitionsAdapter
from adapters.lexin_definitions import LexinDefinitionsAdapter
from app import app as real_app

AUTH = {"Authorization": "Bearer test-token"}

DICTCC_RAW = pathlib.Path(__file__).parent / "fixtures" / "dictcc_raw"
LEXIN_RAW = pathlib.Path(__file__).parent / "fixtures" / "lexin_raw"
GOOGLE = pathlib.Path(__file__).parent / "fixtures" / "google"


def _mock_response(json_data):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = json_data
    return resp


# --- dictcc_api: exact headword, (pos, definition) merge -------------------


def _api(name, query, lang_to="en"):
    payload = json.loads((DICTCC_RAW / name).read_text())
    with patch("adapters.dictcc_api.requests.get", return_value=_mock_response(payload)):
        return DictccApiDefinitionsAdapter().lookup(
            {"query": query, "lang_from": "nb", "lang_to": lang_to}
        )["candidates"]


def test_only_the_exact_headword_contributes():
    # DF6, carrying T1 over: sentences, phrasal verbs and compounds are
    # dropped. `å stille ut`, `Sitt stille!`, `å stille klokka` and `å stå
    # stille i lufta` are all gone — and this is deliberately NOT /tts's
    # containment rule (TA7), which would offer every one of them.
    candidates = _api("ENNO_stille.json", "stille")
    assert [c["definition"] for c in candidates] == ["quiet", "still", "silent", "to ask"]
    assert {c["entry"] for c in candidates} == {"stille", "å stille"}


def test_a_candidate_carries_entry_definition_scalar_pos_and_senses():
    candidates = _api("ENNO_fyr.json", "en fyr")
    assert candidates == [
        {"entry": "fyr", "definition": "guy", "pos": "substantiv",
         "senses": ["[mann / uform. / coll.] {en}"]},
        {"entry": "fyr", "definition": "lighthouse", "pos": "substantiv", "senses": ["{et}"]},
    ]
    for candidate in candidates:
        assert isinstance(candidate["pos"], str), "pos is a SCALAR on this kind (DF3)"
        assert not {"text", "gender", "context", "sense", "synonyms", "best", "pick"} & set(candidate)


def test_one_equivalent_per_candidate_never_a_slash_joined_string():
    # DF4: the `/`-joined text is gone. Each target word is its own
    # candidate, so no caller ever splits a string again.
    candidates = _api("ENNO_rense.json", "å rense")
    assert candidates == [
        {"entry": "å rense", "definition": "to clean", "pos": "verb"},
        {"entry": "å rense", "definition": "to purify", "pos": "verb"},
    ]


def test_senses_absorb_register_labels_and_subject_notes():
    # DF5, reversing /tts TA5's "register labels are dropped" for this kind
    # only: on /definitions a register is how you tell `guy` from `fellow`.
    candidates = _api("DENO_fyr.json", "fyr", lang_to="de")
    by_word = {c["definition"]: c for c in candidates}
    assert by_word["Typ"]["senses"] == ["[mann / uform. / Kerl, Bursche / ugs.] {en}"]
    assert by_word["Leuchtturm"]["senses"] == ["{et}"]
    for candidate in candidates:
        assert "{" not in candidate["definition"] and "[" not in candidate["definition"]


def test_an_either_article_noun_keeps_one_article_class():
    candidates = _api("DENO_bok.json", "ei bok", lang_to="de")
    assert candidates[0] == {
        "entry": "bok", "definition": "Buch", "pos": "substantiv", "senses": ["{en/ei}"],
    }
    assert not any("E-Book" in c["definition"] for c in candidates)


def test_a_candidate_with_nothing_to_say_omits_senses():
    # Never `[]` (candidate-contract).
    candidates = _api("ENNO_stille.json", "stille")
    assert all("senses" not in c for c in candidates if c["pos"] == "adjektiv")


def test_no_sense_string_spells_a_source_gender_mark():
    for name, query, lang_to in [("ENNO_fyr.json", "fyr", "en"), ("DENO_bok.json", "bok", "de")]:
        for candidate in _api(name, query, lang_to=lang_to):
            for member in candidate.get("senses") or ():
                assert not any(m in member for m in ("{m}", "{f}", "{n}", "{m/f}"))


def test_pos_blocks_are_contiguous_and_gender_never_defines_a_block():
    candidates = _api("ENNO_lys.json", "lys")
    blocks = [c["pos"] for c in candidates]
    runs = [p for i, p in enumerate(blocks) if i == 0 or blocks[i - 1] != p]
    assert len(runs) == len(set(runs))


def test_unsupported_pair_raises():
    with pytest.raises(UnsupportedPairError):
        DictccApiDefinitionsAdapter().lookup({"query": "hus", "lang_from": "nb", "lang_to": "fr"})


def test_no_match_returns_empty_candidates():
    with patch("adapters.dictcc_api.requests.get", return_value=_mock_response({"translations": []})):
        result = DictccApiDefinitionsAdapter().lookup(
            {"query": "zzz", "lang_from": "nb", "lang_to": "en"}
        )
    assert result == {"candidates": []}


def test_no_variant_fan_out_when_norwegian_is_not_the_source_side():
    # `query_variants` only applies when Norwegian is the queried side —
    # no English/German article-stripping rule is established.
    payload = json.loads((DICTCC_RAW / "DENO_fyr.json").read_text())
    seen = []

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.append(params["s"])
        return _mock_response(payload)

    with patch("adapters.dictcc_api.requests.get", side_effect=fake_get):
        DictccApiDefinitionsAdapter().lookup(
            {"query": "Feuer", "lang_from": "de", "lang_to": "nb"}
        )
    assert seen == ["Feuer"]


def test_entries_are_deduped_across_query_variants():
    payload = json.loads((DICTCC_RAW / "ENNO_fyr.json").read_text())
    with patch("adapters.dictcc_api.requests.get", return_value=_mock_response(payload)) as mock_get:
        candidates = DictccApiDefinitionsAdapter().lookup(
            {"query": "en fyr", "lang_from": "nb", "lang_to": "en"}
        )["candidates"]
    assert mock_get.call_count == 2
    assert [c["definition"] for c in candidates] == ["guy", "lighthouse"]


# --- dictcc_static: the merge, against the real dump -----------------------


@pytest.fixture
def static():
    return DictccStaticAdapter()


def _static(adapter, query, lang_to="en"):
    return adapter.lookup({"query": query, "lang_from": "nb", "lang_to": lang_to})["candidates"]


def test_same_word_two_genders_is_one_candidate(static):
    # DF4, finishing the never-built backlog item: `engelsk` used to answer
    # with TWO candidates that both said `English`, distinguishable only by
    # a bracket inside the text string.
    english = [c for c in _static(static, "engelsk") if c["definition"] == "English"]
    assert len(english) == 1
    assert english[0]["senses"] == ["[ling.] {en}", "[ubøy. / ling.] {et}"]


def test_same_word_two_senses_is_one_candidate(static):
    candidates = _static(static, "ball")
    ball = [c for c in candidates if c["definition"] == "ball"]
    assert len(ball) == 1
    assert ball[0]["senses"] == ["[kule] {en}", "[dans] {et}"]
    assert all("[" not in c["definition"] for c in candidates)


def test_different_words_stay_apart(static):
    assert _static(static, "rett") == [
        {"entry": "rett", "definition": "right", "pos": "adjektiv"},
        {"entry": "rett", "definition": "straight", "pos": "adjektiv"},
        {"entry": "rett", "definition": "dish", "pos": "substantiv", "senses": ["[gastr.] {en}"]},
    ]


def test_the_subject_tag_column_is_a_label_inside_the_bracket(static):
    # ST4 under DF5: `[naut.]` is a subject area, and it now lands in
    # `senses` rather than a dropped `context`.
    lighthouse = next(c for c in _static(static, "fyr") if c["definition"] == "lighthouse")
    assert lighthouse["senses"] == ["[naut.] {et}"]


def test_gender_alone_still_makes_a_sense_member(static):
    assert _static(static, "bok") == [
        {"entry": "bok", "definition": "book", "pos": "substantiv", "senses": ["{en/ei}"]},
    ]


def test_dictcc_static_does_not_offer_supersets(static):
    # DF6, the regression task 2.5 asks for: `/tts` offers `stille om` for
    # `stille`; `/definitions` must not.
    for candidate in _static(static, "stille"):
        assert candidate["entry"] in ("stille", "å stille")


# --- lexin -----------------------------------------------------------------


class _Resp:
    status_code = 200

    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


@pytest.fixture(autouse=True)
def no_pacing(monkeypatch):
    monkeypatch.setenv("LEXIN_MIN_INTERVAL_SECONDS", "0")
    monkeypatch.setattr(_lexin, "_last_call", None)


@pytest.fixture
def serve_lexin(monkeypatch):
    def _serve(name):
        body = json.loads((LEXIN_RAW / name).read_text())
        calls = []

        def fake_get(url, params=None, headers=None, timeout=None):
            calls.append(params)
            return _Resp(body)

        monkeypatch.setattr(_lexin.requests, "get", fake_get)
        return calls

    return _serve


def _lexin_lookup(text, frm="nb", to="nb"):
    return LexinDefinitionsAdapter().lookup(
        {"query": text, "lang_from": frm, "lang_to": to}
    )["candidates"]


def test_lexin_keeps_only_the_queried_headword(serve_lexin):
    # LX2: LEXIN's search is fuzzy — it answers `fyr` with `brann`, `fyre`,
    # `fyrstikk`, `ildsfarlig`, entries that merely MENTION the word.
    serve_lexin("fyr_bokmål.json")
    candidates = _lexin_lookup("en fyr")
    assert {c["entry"] for c in candidates} == {"fyr"}
    assert [c["definition"] for c in candidates] == [
        "en mann, en kar",
        "et lysende tårn som skal vise vei for trafikken (til sjøs)",
        "flamme, ild; et brennende materiale",
    ]


def test_lexin_writes_the_article_and_register_into_senses(serve_lexin):
    serve_lexin("fyr_bokmål.json")
    candidates = _lexin_lookup("en fyr")
    assert all(c["pos"] == "substantiv" for c in candidates)
    assert candidates[0]["senses"] == ["[uformelt] {en}"]
    assert all("gender" not in c and "context" not in c for c in candidates)


def test_lexin_drops_the_polysemy_index_note(serve_lexin):
    # LEXIN's `kom` field doubles as a homograph/polysemy bookkeeping key
    # (`pol-2`, `hom-1`). It went unnoticed inside `context`; it must not
    # surface as a sense label.
    serve_lexin("stille_bokmål.json")
    for candidate in _lexin_lookup("stille"):
        for member in candidate.get("senses") or ():
            assert "pol-" not in member and "hom-" not in member


def test_lexin_matches_an_oppslagsord_with_a_parenthesised_complement(serve_lexin):
    # DF7: `stille opp (for)` answers `å stille opp`. The parentheses are
    # removed from the PROVIDER's side for the comparison only — `entry`
    # keeps them, which is what makes the match auditable.
    serve_lexin("stille_bokmål.json")
    entries = [c["entry"] for c in _lexin_lookup("å stille opp")]
    assert entries
    assert "stille opp (for)" in entries
    assert all(e.startswith("stille opp") for e in entries)
    assert "stille" not in entries


def test_lexin_introduces_no_other_partial_match(serve_lexin):
    serve_lexin("stille_bokmål.json")
    entries = [c["entry"] for c in _lexin_lookup("å stille opp")]
    assert entries, "an empty answer would pass the next assertion vacuously"
    assert not any(e.replace(" (for)", "").strip() not in ("stille opp",) for e in entries)
    # the particle is still significant in the other direction, too
    assert all(c["entry"] == "stille" for c in _lexin_lookup("stille"))


def test_the_article_in_the_query_is_never_searched_for(serve_lexin):
    """D2b/X3: the article (and `å`) is a HINT smia strips itself. LEXIN's
    search is literal, so sending `et fyr` through made LEXIN ITSELF answer
    with one entry of three and `ei bok` with none — the hint FILTERED,
    which X3 forbids ("orders, never filters")."""
    calls = serve_lexin("fyr_bokmål.json")
    _lexin_lookup("et fyr")
    _lexin_lookup("å stille")
    _lexin_lookup("ei bok")
    assert [c["searchWord"] for c in calls] == ["fyr", "stille", "bok"]


def test_lexin_pos_blocks_are_contiguous(serve_lexin):
    serve_lexin("rett_bokmål.json")
    blocks = [c["pos"] for c in _lexin_lookup("rett")]
    runs = [p for i, p in enumerate(blocks) if i == 0 or blocks[i - 1] != p]
    assert len(runs) == len(set(runs))


def test_lexin_rejects_every_pair_but_nb_nb(serve_lexin):
    calls = serve_lexin("fyr_bokmål.json")
    for frm, to in [("nb", "en"), ("nb", "de"), ("en", "nb")]:
        with pytest.raises(_lexin.UnsupportedPairError):
            _lexin_lookup("fyr", frm, to)
    assert calls == [], "an unsupported pair must not call out"


# --- google ----------------------------------------------------------------


def _google(name, query, lang_from="nb", lang_to="en"):
    payload = json.loads((GOOGLE / name).read_text())
    with patch("adapters.google_translate.requests.get", return_value=_mock_response(payload)) as get:
        result = GoogleDefinitionsAdapter().lookup(
            {"query": query, "lang_from": lang_from, "lang_to": lang_to}
        )
    return result["candidates"], get


def test_google_reads_its_dictionary_surface_on_one_call():
    candidates, get = _google("lys_nb_en.json", "lys")
    assert get.call_count == 1
    params = dict(get.call_args.kwargs["params"]) if isinstance(
        get.call_args.kwargs["params"], dict
    ) else get.call_args.kwargs["params"]
    assert ("dt", "bd") in params and ("dt", "ss") in params
    # `hl` is the SOURCE language — that is what makes the labels Norwegian.
    assert ("hl", "nb") in params
    assert candidates == [
        {"entry": "lys", "definition": "light", "pos": "adjektiv", "senses": ["[← lys / lett]"]},
        {"entry": "lys", "definition": "bright", "pos": "adjektiv", "senses": ["[← lys]"]},
        {"entry": "lys", "definition": "light", "pos": "substantiv", "senses": ["[← lys]"]},
        {"entry": "lys", "definition": "candle", "pos": "substantiv", "senses": ["[← lys]"]},
    ]
    assert all("synonyms" not in c for c in candidates)


def test_google_pos_comes_from_the_source_word_with_no_mapping_table():
    # DF8's correction: `dict[]` groups by the SOURCE word's part of speech,
    # already in smia's canonical vocabulary. The old docstring claim that
    # it describes the English word is withdrawn as factually wrong.
    candidates, _ = _google("rett_nb_en.json", "rett")
    assert {c["pos"] for c in candidates} == {"substantiv", "adjektiv", "adverb"}


def test_google_without_a_dictionary_entry_returns_zero_candidates():
    # Not a 502, and never a fallback to the machine rendering `dude`.
    candidates, _ = _google("fyr_nb_en.json", "fyr")
    assert candidates == []


def test_google_answers_the_monolingual_pair_from_synsets():
    candidates, _ = _google("rett_nb_nb.json", "rett", lang_to="nb")
    assert candidates == [
        {"entry": "rett", "definition": "rettighet", "pos": "substantiv"},
        {"entry": "rett", "definition": "matrett", "pos": "substantiv"},
    ]
    assert all("senses" not in c for c in candidates)


def test_google_joins_a_synset_group_with_one_separator():
    candidates, _ = _google("hus_nb_nb.json", "hus", lang_to="nb")
    assert len(candidates) == 4
    assert candidates[1]["definition"] == "heimstad / bustad / heim / hytte"


def test_google_dedupes_synonyms_within_a_group():
    candidates, _ = _google("lys_nb_nb.json", "lys", lang_to="nb")
    assert [c["definition"] for c in candidates] == ["stearinlys"]


def test_google_carries_no_norwegian_synonyms_on_a_cross_language_pair():
    # A Norwegian synonym is not an English equivalent. The nb->en payload
    # HAS a synsets block; it must not reach the response.
    candidates, _ = _google("lys_nb_en.json", "lys")
    assert all(c["definition"] != "stearinlys" for c in candidates)


# --- the kind, end to end --------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    # `deepl` is registered with an availability callable, so the catalog
    # hides it when no token is configured. The deployment has one; the
    # test environment does not, and these assertions are about which KIND
    # a provider answers, not about which credentials happen to be set.
    monkeypatch.setenv("DEEPL_TOKEN", "test-token")
    return real_app.test_client()


def _post(client, body):
    return client.post("/definitions", json=body, headers=AUTH)


def test_the_response_carries_provider_headword_and_candidates(client):
    resp = _post(client, {"query": "en fyr", "lang_from": "nb", "lang_to": "en",
                          "provider": "dictcc_static"})
    assert resp.status_code == 200
    assert resp.headers["Location"].startswith("/definitions/")
    body = resp.get_json()
    assert list(body) == ["provider", "headword", "candidates"]
    assert body["headword"] == "fyr"

    # DS02: the recorded lookup answers with the same body — which is why
    # `headword` is stamped into the row and not derived per response.
    again = client.get(resp.headers["Location"], headers=AUTH)
    assert again.get_json() == body


def test_a_cached_replay_is_byte_identical_to_the_cold_call(client):
    """The cache column is JSONB and keeps no key order, so without an
    out-path canonicaliser a warm response carries the same data with its
    keys shuffled — invisible to any test that compares parsed dicts, and
    exactly the shape drift acceptance.md checks on the RAW BYTES."""
    body = {"query": "en fyr", "lang_from": "nb", "lang_to": "en",
            "provider": "dictcc_static", "forceRefresh": True}
    cold = client.post("/definitions", json=body, headers=AUTH)
    warm = client.post("/definitions", json={k: v for k, v in body.items()
                                             if k != "forceRefresh"}, headers=AUTH)
    recorded = client.get(cold.headers["Location"], headers=AUTH)
    assert cold.get_data(as_text=True) == warm.get_data(as_text=True)
    assert cold.get_data(as_text=True) == recorded.get_data(as_text=True)


@pytest.mark.parametrize(
    "query, headword",
    [("en fyr", "fyr"), ("å stille opp", "stille opp"), ("et hus", "hus"), ("zzzqqq", "zzzqqq")],
)
def test_headword_is_what_smia_actually_looked_up(client, query, headword):
    body = _post(client, {"query": query, "lang_from": "nb", "lang_to": "en",
                          "provider": "dictcc_static"}).get_json()
    assert body["headword"] == headword


def test_an_empty_answer_is_a_200_with_the_headword_still_present(client):
    body = _post(client, {"query": "zzzqqq", "lang_from": "nb", "lang_to": "en",
                          "provider": "dictcc_static"}).get_json()
    assert body["candidates"] == []
    assert body["headword"] == "zzzqqq"


def test_a_machine_translation_provider_is_not_a_definitions_provider(client):
    resp = _post(client, {"query": "fyr", "lang_from": "nb", "lang_to": "en", "provider": "bing"})
    assert resp.status_code == 400
    body = resp.get_json()
    assert "bing" in body["error"]
    assert body["available"] == ["dictcc_api", "dictcc_static", "google", "lexin", "ordbokene"]


def test_a_dictionary_provider_is_not_a_translations_provider(client):
    resp = client.post(
        "/translations",
        json={"query": "fyr", "lang_from": "nb", "lang_to": "en", "provider": "dictcc_api"},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert resp.get_json()["available"] == ["bing", "deepl", "google"]


def test_translations_refuses_the_pos_hint(client):
    resp = client.post(
        "/translations",
        json={"query": "fyr", "lang_from": "nb", "lang_to": "en", "provider": "google",
              "pos": "verb"},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert "pos" in resp.get_json()["error"]


def test_the_catalog_lists_both_kinds_and_google_under_each(client):
    catalog = client.get("/providers", headers=AUTH).get_json()
    assert catalog["definitions"] == ["dictcc_api", "dictcc_static", "google", "lexin", "ordbokene"]
    assert catalog["translations"] == ["bing", "deepl", "google"]


# --- ordering (DF9) --------------------------------------------------------


def test_the_hint_promotes_a_pos_block_and_drops_nothing(client):
    base = {"query": "stille", "lang_from": "nb", "lang_to": "en", "provider": "dictcc_static"}
    plain = _post(client, base).get_json()["candidates"]
    hinted = _post(client, {**base, "pos": "verb"}).get_json()["candidates"]
    assert hinted[0]["pos"] == "verb"
    assert len(hinted) == len(plain)
    assert {c["definition"] for c in hinted} == {c["definition"] for c in plain}
    assert any(c["pos"] == "adjektiv" for c in hinted)


def test_the_texts_own_pos_signal_is_read_when_no_hint_is_given(client):
    body = _post(client, {"query": "å stille", "lang_from": "nb", "lang_to": "en",
                          "provider": "dictcc_static"}).get_json()
    assert body["candidates"][0]["pos"] == "verb"


def test_the_article_in_the_query_orders_within_a_pos_block(client):
    neuter = _post(client, {"query": "et fyr", "lang_from": "nb", "lang_to": "en",
                            "provider": "dictcc_static"}).get_json()["candidates"]
    common = _post(client, {"query": "en fyr", "lang_from": "nb", "lang_to": "en",
                            "provider": "dictcc_static"}).get_json()["candidates"]
    assert neuter[0]["definition"] == "lighthouse"
    assert common[0]["definition"] == "guy"
    assert len(neuter) == len(common) == 2


def test_the_hint_is_not_part_of_the_cache_identity(client):
    base = {"query": "stille", "lang_from": "nb", "lang_to": "en", "provider": "dictcc_static"}
    first = _post(client, base)
    second = _post(client, {**base, "pos": "verb"})
    assert first.headers["Location"] == second.headers["Location"]


def test_no_candidate_carries_a_best_or_pick_field(client):
    body = _post(client, {"query": "rett", "lang_from": "nb", "lang_to": "en",
                          "provider": "dictcc_static"}).get_json()
    assert all("best" not in c and "pick" not in c for c in body["candidates"])

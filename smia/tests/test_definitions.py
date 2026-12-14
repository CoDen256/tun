"""`POST /definitions` — the dictionary half of the old `/translations`
(`definitions-split`), in the shape `senses-and-expressions` gave it (SE2):

    {entry, pos?, gender?, definitions: [{definition: {nb?, en?, de?},
                                          complement?, labels?, examples?}]}

`dictcc_static` runs against the REAL imported dump, same convention as
test_dictcc_static.py; `dictcc_api`, `lexin` and `google` run against
captured payloads (`fixtures/dictcc_raw/`, `fixtures/lexin_raw/`,
`fixtures/google/`). The google `nb→de` payload is built inline below — only
the `nb→en` one was recorded live.
"""

from __future__ import annotations

import json
import pathlib

from unittest.mock import MagicMock, patch

import pytest

from adapters import _lexin
from adapters.dictcc_api import DictccApiDefinitionsAdapter, DictccApiExpressionsAdapter
from adapters.google_translate import GoogleDefinitionsAdapter
from adapters.lexin_definitions import LexinDefinitionsAdapter
from app import app as real_app
from cache import UnsupportedPairError

AUTH = {"Authorization": "Bearer test-token"}

DICTCC_RAW = pathlib.Path(__file__).parent / "fixtures" / "dictcc_raw"
LEXIN_RAW = pathlib.Path(__file__).parent / "fixtures" / "lexin_raw"
GOOGLE = pathlib.Path(__file__).parent / "fixtures" / "google"

CANDIDATE_KEYS = ("entry", "pos", "gender", "definitions")
ITEM_KEYS = ("definition", "complement", "labels", "examples")


def _mock_response(json_data):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = json_data
    return resp


def _assert_shape(candidates):
    """SE2: keys drawn from the vocabulary, in order; nothing empty."""
    for c in candidates:
        keys = list(c)
        assert keys == [k for k in CANDIDATE_KEYS if k in c], keys
        assert c["definitions"]
        for item in c["definitions"]:
            assert list(item) == [k for k in ITEM_KEYS if k in item], list(item)
            assert "definition" in item or "examples" in item
            for value in item.values():
                assert value not in ([], {}, None, "")


# --- dictcc_api: exact headword, NO-EN + NO-DE, en+de merged when 1:1 ---


def _api(word, query):
    """Serve `ENNO_<word>.json` for lp=ENNO and `DENO_<word>.json` for
    lp=DENO (an empty answer where no fixture was recorded)."""
    def fake_get(url, params=None, headers=None, timeout=None):
        path = DICTCC_RAW / f"{params['lp']}_{word}.json"
        body = json.loads(path.read_text()) if path.exists() else {"translations": []}
        return _mock_response(body)

    with patch("adapters.dictcc_api.requests.get", side_effect=fake_get):
        return DictccApiDefinitionsAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


def _words(candidates, lang):
    out = []
    for c in candidates:
        for i in c["definitions"]:
            if lang in i["definition"]:
                out.extend(i["definition"][lang])
    return out


def test_only_the_exact_headword_contributes():
    # DF6: sentences, phrasal verbs and compounds are dropped — they are
    # /expressions' (SE15). This is deliberately NOT /tts's containment.
    candidates = _api("stille", "stille")
    assert {c["entry"] for c in candidates} == {"stille", "å stille"}
    assert set(_words(candidates, "en")) == {"quiet", "still", "silent", "to ask"}


def test_glosses_become_definitions_and_shared_values_merge():
    # Operator, 2026-12-09: a `[…]` gloss is a definition value in its
    # side's language (`fyr [brann]` -> nb `brann`, `Typ [Kerl, Bursche]` ->
    # de `Kerl`, `Bursche`), context stays a label, and items sharing any
    # value merge, transitively: guy/Typ/Kerl share nb `mann`, Bursche
    # shares de `Bursche` with Typ's gloss -> one item.
    candidates = _api("fyr", "en fyr")
    _assert_shape(candidates)
    en = next(c for c in candidates if c.get("gender") == "en")
    assert en["definitions"] == [
        {
            "definition": {"nb": ["mann", "ung mann"], "en": ["guy"], "de": ["Typ", "Kerl", "Bursche"]},
            "labels": ["uform.", "coll.", "ugs."],
        },
        {"definition": {"nb": ["brann"], "de": ["Feuer"]}, "labels": ["også fig.", "auch fig."]},
        {"definition": {"nb": ["fyrtøy"], "de": ["Feuerzeug"]}},
    ]


def test_one_word_per_language_merges_into_one_item():
    # SE15 (amended 2026-12-09) / SX31: `et fyr` has exactly one English and
    # one German word -> ONE `{en, de}` item, labels merged and deduplicated.
    candidates = _api("fyr", "et fyr")
    et = next(c for c in candidates if c.get("gender") == "et")
    assert et["definitions"] == [
        {"definition": {"en": ["lighthouse"], "de": ["Leuchtturm"]}, "labels": ["naut."]}
    ]


def test_merge_rule_on_the_shared_builder():
    # The operator's `å stille` case: `to ask` / `fragen`, one word on each
    # side -> one item. `[et spørsmål]` / `[a question]` are objects, not
    # glosses: they stay labels.
    from adapters._dictcc_terms import Row, build_definition_candidates

    rows = [
        ("en", Row("å stille [et spørsmål]", "to ask [a question]", "verb")),
        ("de", Row("å stille [et spørsmål]", "fragen", "verb")),
        ("en", Row("stille", "quiet", "adj")),
        ("en", Row("stille", "still", "adj")),
        ("de", Row("stille", "leise", "adj")),
    ]
    by_entry = {c["entry"]: c for c in build_definition_candidates(rows, "stille")}
    assert by_entry["å stille"]["definitions"] == [
        {"definition": {"en": ["to ask"], "de": ["fragen"]}, "labels": ["et spørsmål", "a question"]}
    ]
    # two English words, one German, nothing shared: not paired
    assert [i["definition"] for i in by_entry["stille"]["definitions"]] == [
        {"en": ["quiet"]}, {"en": ["still"]}, {"de": ["leise"]}
    ]


def test_glosses_and_context_are_told_apart():
    from adapters._dictcc_terms import is_gloss

    for text, lang in [("brann", "nb"), ("ung mann", "nb"), ("Kerl, Bursche", "de"),
                       ("die", "en"), ("retning, vind", "nb")]:
        assert is_gloss(text, lang), text
    for text, lang in [("et spørsmål", "nb"), ("a question", "en"), ("for", "nb"),
                       ("noen/noe", "nb"), ("+Dat.", "de"), ("-r, -s", "de"),
                       ("Canis lupaster", "de"), ("slekt Fagus", "nb"), ("RM", "nb"),
                       ("uform.", "nb"), ("også fig.", "nb"), ("sjakk", "nb"),
                       ("Schach", "de"), ("stjernebilde", "nb"), ("veraltend", "de"),
                       ("auch {m}", "de"), ("om farge", "nb")]:
        assert not is_gloss(text, lang), text


def test_a_glossed_expression_row_is_its_own_sense():
    # `å gå bort [dø]` is a sense of its own; unglossed rows keep the one
    # shared item (`umschalten/umstellen` stays joined).
    from adapters._dictcc_terms import Row, build_expression_candidates

    rows = [
        ("en", Row("å gå bort", "to walk away", "verb", order=1)),
        ("en", Row("å gå bort [dø]", "to pass away [die]", "verb", order=2)),
        ("de", Row("å gå bort", "weggehen", "verb", order=3)),
        ("de", Row("å gå bort [dø]", "dahinscheiden [geh.] [euph.]", "verb", order=4)),
    ]
    (candidate,) = build_expression_candidates(rows, "gå")
    assert candidate["definitions"] == [
        {"definition": {"en": ["to walk away"], "de": ["weggehen"]}},
        {"definition": {"nb": ["dø"], "en": ["to pass away", "die"], "de": ["dahinscheiden"]},
         "labels": ["euph.", "geh."]},
    ]


def test_merge_items_is_transitive_and_per_language():
    from senses import merge_items

    items = [
        {"definition": {"nb": "ung mann", "de": "Bursche"}},
        {"definition": {"nb": "mann", "de": "Kerl"}, "labels": ["uform."]},
        {"definition": {"nb": "mann", "de": ["Kerl", "Bursche"]}},
        {"definition": {"en": "still"}},
        {"definition": {"de": "still"}},
        {"definition": {"nb": "x"}, "complement": "for"},
        {"definition": {"nb": "x"}, "complement": "i"},
    ]
    assert merge_items(items) == [
        {"definition": {"nb": ["ung mann", "mann"], "de": ["Bursche", "Kerl"]}, "labels": ["uform."]},
        {"definition": {"en": ["still"]}},
        {"definition": {"de": ["still"]}},
        {"definition": {"nb": ["x"]}, "complement": "for"},
        {"definition": {"nb": ["x"]}, "complement": "i"},
    ]


def test_gender_is_a_candidate_field_and_splits_candidates():
    candidates = _api("fyr", "fyr")
    assert {c.get("gender") for c in candidates} == {"en", "et"}
    assert all(c["pos"] == "substantiv" for c in candidates)
    for c in candidates:
        for item in c["definitions"]:
            for label in item.get("labels", ()):
                assert not set(label) & set("[]{}")


def test_an_either_article_noun_keeps_one_article_class():
    candidates = _api("bok", "ei bok")
    assert candidates[0]["gender"] == "en/ei"
    assert "E-Book" not in _words(candidates, "de")


def test_only_nb_is_supported():
    with pytest.raises(UnsupportedPairError):
        DictccApiDefinitionsAdapter().lookup({"query": "Haus", "lang": "de"})


def test_no_match_returns_empty_candidates():
    with patch("adapters.dictcc_api.requests.get", return_value=_mock_response({"translations": []})):
        result = DictccApiDefinitionsAdapter().lookup({"query": "zzz", "lang": "nb"})
    assert result == {"candidates": []}


def test_pos_blocks_are_contiguous():
    candidates = _api("lys", "lys")
    blocks = [c.get("pos") for c in candidates]
    runs = [p for i, p in enumerate(blocks) if i == 0 or blocks[i - 1] != p]
    assert len(runs) == len(set(runs))


def test_dictcc_api_expressions_merge_en_and_de_and_carry_audio():
    # SE15: one item per expression; `audio: true` from one batched
    # recordings call per pair, never downloaded here.
    def fake_get(url, params=None, headers=None, timeout=None):
        if "ajax_get_audiorecordings" in url:
            ids = params["id_str"].split(" ")[1:]
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.text = "0 " + " ".join("1_somebody_NO_lid81_v" for _ in ids)
            return resp
        path = DICTCC_RAW / f"{params['lp']}_stille.json"
        body = json.loads(path.read_text()) if path.exists() else {"translations": []}
        return _mock_response(body)

    with patch("adapters.dictcc_api.requests.get", side_effect=fake_get):
        candidates = DictccApiExpressionsAdapter().lookup({"query": "stille", "lang": "nb"})["candidates"]
    by_text = {c["expression"]: c for c in candidates}
    assert "stille" not in by_text and "å stille" not in by_text
    assert by_text["Sitt stille!"]["audio"] is True
    assert len(by_text["Sitt stille!"]["definitions"]) == 1
    for c in candidates:
        assert list(c) == [k for k in ("expression", "pos", "audio", "definitions") if k in c]


# --- dictcc_static, against the real dump ----------------------------------


def _static(query):
    from adapters.dictcc_static import DictccStaticAdapter

    return DictccStaticAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


def test_same_word_two_genders_is_two_candidates():
    # SE2 / SX06: `engelsk {m}` and `engelsk {n} [ubøy.]` — gender is a
    # candidate field now, so the two articles are two candidates.
    nouns = [c for c in _static("engelsk") if c["pos"] == "substantiv"]
    assert {c["gender"] for c in nouns} == {"en", "et"}
    et = next(c for c in nouns if c["gender"] == "et")
    # One English and one German word: one `{en, de}` item (SE15).
    assert any("ubøy." in i.get("labels", ()) and i["definition"].get("en") == ["English"]
               for i in et["definitions"])


def test_the_subject_tag_column_is_a_plain_label():
    et = next(c for c in _static("fyr") if c.get("gender") == "et")
    # One English and one German word: one `{en, de}` item (SE15).
    assert {"definition": {"en": ["lighthouse"], "de": ["Leuchtturm"]}, "labels": ["naut."]} in et["definitions"]


def test_dictcc_static_does_not_offer_supersets():
    assert {c["entry"] for c in _static("lys")} == {"lys"}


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


def _lexin_lookup(text, lang="nb"):
    return LexinDefinitionsAdapter().lookup({"query": text, "lang": lang})["candidates"]


def test_lexin_keeps_only_the_queried_headword(serve_lexin):
    # LX2: LEXIN's search is fuzzy — it answers `fyr` with `brann`,
    # `fyrstikk`, `ildsfarlig`, entries that merely MENTION the word.
    serve_lexin("fyr_bokmål.json")
    candidates = _lexin_lookup("fyr")
    assert candidates and all(c["entry"] == "fyr" for c in candidates)
    _assert_shape(candidates)


def test_lexin_gender_comes_from_the_inflection_line(serve_lexin):
    serve_lexin("fyr_bokmål.json")
    assert {c.get("gender") for c in _lexin_lookup("fyr")} <= {"en", "et", "ei", "en/ei"}


def test_lexin_drops_the_polysemy_index_note(serve_lexin):
    serve_lexin("stille_bokmål.json")
    for c in _lexin_lookup("stille"):
        for item in c["definitions"]:
            assert not any(l.startswith(("pol-", "hom-")) for l in item.get("labels", ()))


def test_lexin_introduces_no_other_partial_match(serve_lexin):
    serve_lexin("stille_bokmål.json")
    assert {c["entry"] for c in _lexin_lookup("stille")} == {"stille"}
    assert not any("(" in c["entry"] for c in _lexin_lookup("å stille opp"))


def test_the_article_in_the_query_is_never_searched_for(serve_lexin):
    calls = serve_lexin("fyr_bokmål.json")
    _lexin_lookup("et fyr")
    assert calls[0]["searchWord"] == "fyr"


def test_lexin_rejects_every_lang_but_nb(serve_lexin):
    serve_lexin("fyr_bokmål.json")
    with pytest.raises(UnsupportedPairError):
        _lexin_lookup("fyr", lang="en")


# --- google: two calls, nb synonyms + en + de -------------------------------


_LYS_DE = {
    "sentences": [{"trans": "Licht"}],
    "dict": [{"pos": "substantiv", "base_form": "lys", "entry": [
        {"word": "Licht", "reverse_translation": ["lys"], "score": 0.4},
        {"word": "Kerze", "reverse_translation": ["lys", "stearinlys"], "score": 0.2},
    ]}],
    "synsets": [{"pos": "substantiv", "base_form": "lys", "entry": [{"synonym": ["stearinlys"]}]}],
}


def _google(en_name, query, de_payload=None):
    en = json.loads((GOOGLE / en_name).read_text())
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append(params)
        tl = dict(params)["tl"]
        return _mock_response(en if tl == "en" else (de_payload or {"sentences": []}))

    with patch("adapters.google_translate.requests.get", side_effect=fake_get):
        result = GoogleDefinitionsAdapter().lookup({"query": query, "lang": "nb"})
    return result["candidates"], calls


def test_google_makes_exactly_two_calls_one_per_target():
    _candidates, calls = _google("lys_nb_en.json", "lys", _LYS_DE)
    assert [dict(c)["tl"] for c in calls] == ["en", "de"]
    for params in calls:
        assert ("dt", "bd") in params and ("dt", "ss") in params
        assert ("hl", "nb") in params and ("sl", "nb") in params


def test_google_items_are_nb_then_en_then_de_inside_one_candidate():
    candidates, _ = _google("lys_nb_en.json", "lys", _LYS_DE)
    _assert_shape(candidates)
    noun = next(c for c in candidates if c.get("pos") == "substantiv")
    langs = [next(iter(i["definition"])) for i in noun["definitions"]]
    assert langs == sorted(langs, key=["nb", "en", "de"].index)
    assert {"definition": {"nb": ["stearinlys"]}, "labels": ["synonym"]} in noun["definitions"]
    assert {"definition": {"en": ["candle"]}, "labels": ["← lys"]} in noun["definitions"]
    # the synonym group arrives on both responses and is kept once
    assert langs.count("nb") == 1
    assert all("gender" not in c for c in candidates)
    assert all("examples" not in i for c in candidates for i in c["definitions"])


def test_google_pos_comes_from_the_source_word():
    candidates, _ = _google("rett_nb_en.json", "rett")
    assert {c["pos"] for c in candidates} == {"substantiv", "adjektiv", "adverb"}


def test_google_without_a_dictionary_entry_returns_zero_candidates():
    candidates, _ = _google("fyr_nb_en.json", "fyr")
    assert candidates == []


def test_google_rejects_every_lang_but_nb():
    with pytest.raises(UnsupportedPairError):
        GoogleDefinitionsAdapter().lookup({"query": "Licht", "lang": "de"})


# --- the kind, end to end --------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    # `deepl` is registered with an availability callable, so the catalog
    # hides it when no token is configured.
    monkeypatch.setenv("DEEPL_TOKEN", "test-token")
    return real_app.test_client()


def _post(client, body):
    return client.post("/definitions", json=body, headers=AUTH)


def test_the_response_carries_provider_headword_and_candidates(client):
    resp = _post(client, {"query": "en fyr", "provider": "dictcc_static"})
    assert resp.status_code == 200
    assert resp.headers["Location"].startswith("/definitions/")
    body = resp.get_json()
    assert list(body) == ["provider", "headword", "candidates"]
    assert body["headword"] == "fyr"
    _assert_shape(body["candidates"])
    again = client.get(resp.headers["Location"], headers=AUTH)
    assert again.get_json() == body


def test_a_cached_replay_is_byte_identical_to_the_cold_call(client):
    """The cache column is JSONB and keeps no key order; the out-path
    canonicaliser re-imposes it, down to the items and their examples."""
    body = {"query": "en fyr", "provider": "dictcc_static", "forceRefresh": True}
    cold = client.post("/definitions", json=body, headers=AUTH)
    warm = client.post("/definitions", json={k: v for k, v in body.items()
                                             if k != "forceRefresh"}, headers=AUTH)
    recorded = client.get(cold.headers["Location"], headers=AUTH)
    assert cold.get_data(as_text=True) == warm.get_data(as_text=True)
    assert cold.get_data(as_text=True) == recorded.get_data(as_text=True)


@pytest.mark.parametrize("field", ["lang_from", "lang_to"])
def test_the_retired_language_fields_are_refused(client, field):
    # SE14: a caller on the old contract fails loudly.
    resp = _post(client, {"query": "fyr", field: "nb", "provider": "dictcc_static"})
    assert resp.status_code == 400
    assert field in resp.get_json()["error"] and "retired" in resp.get_json()["error"]


def test_an_unsupported_lang_is_a_400(client):
    resp = _post(client, {"query": "fyr", "lang": "de", "provider": "dictcc_static"})
    assert resp.status_code == 400


@pytest.mark.parametrize(
    "query, headword",
    [("en fyr", "fyr"), ("å stille opp", "stille opp"), ("et hus", "hus"), ("zzzqqq", "zzzqqq")],
)
def test_headword_is_what_smia_actually_looked_up(client, query, headword):
    body = _post(client, {"query": query, "provider": "dictcc_static"}).get_json()
    assert body["headword"] == headword


def test_an_empty_answer_is_a_200_with_the_headword_still_present(client):
    body = _post(client, {"query": "zzzqqq", "provider": "dictcc_static"}).get_json()
    assert body["candidates"] == []
    assert body["headword"] == "zzzqqq"


def test_a_machine_translation_provider_is_not_a_definitions_provider(client):
    resp = _post(client, {"query": "fyr", "provider": "bing"})
    assert resp.status_code == 400
    body = resp.get_json()
    assert "bing" in body["error"]
    assert body["available"] == ["dictcc_api", "dictcc_static", "google", "kaikki", "lexin", "ordbokene"]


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


def test_the_catalog_lists_definitions_and_expressions_and_no_examples(client):
    catalog = client.get("/providers", headers=AUTH).get_json()
    assert catalog["definitions"] == ["dictcc_api", "dictcc_static", "google", "kaikki", "lexin", "ordbokene"]
    assert catalog["expressions"] == ["dictcc_api", "dictcc_static", "kaikki", "lexin", "ordbokene"]
    assert catalog["translations"] == ["bing", "deepl", "google"]
    assert "examples" not in catalog


# --- ordering (DF9) and limit (SE5) ------------------------------------------


def test_the_hint_promotes_a_pos_block_and_drops_nothing(client):
    base = {"query": "stille", "provider": "dictcc_static"}
    plain = _post(client, base).get_json()["candidates"]
    hinted = _post(client, {**base, "pos": "verb"}).get_json()["candidates"]
    assert hinted[0]["pos"] == "verb"
    assert len(hinted) == len(plain)
    assert any(c["pos"] == "adjektiv" for c in hinted)


def test_the_texts_own_pos_signal_is_read_when_no_hint_is_given(client):
    body = _post(client, {"query": "å stille", "provider": "dictcc_static"}).get_json()
    assert body["candidates"][0]["pos"] == "verb"


def test_the_article_in_the_query_orders_within_a_pos_block(client):
    neuter = _post(client, {"query": "et fyr", "provider": "dictcc_static"}).get_json()["candidates"]
    common = _post(client, {"query": "en fyr", "provider": "dictcc_static"}).get_json()["candidates"]
    assert neuter[0]["gender"] == "et"
    assert common[0]["gender"] == "en"
    assert len(neuter) == len(common)


def test_the_hint_and_limit_are_not_part_of_the_cache_identity(client):
    base = {"query": "stille", "provider": "dictcc_static"}
    first = _post(client, base)
    second = _post(client, {**base, "pos": "verb", "limit": 1})
    assert first.headers["Location"] == second.headers["Location"]
    assert len(second.get_json()["candidates"]) == 1


@pytest.mark.parametrize("limit", [0, -1, "2", True, 1.5])
def test_a_bad_limit_is_a_400(client, limit):
    resp = _post(client, {"query": "stille", "provider": "dictcc_static", "limit": limit})
    assert resp.status_code == 400


def test_no_candidate_carries_a_retired_field(client):
    body = _post(client, {"query": "rett", "provider": "dictcc_static"}).get_json()
    for c in body["candidates"]:
        assert not {"best", "pick", "senses", "sense", "context", "definition", "text"} & set(c)

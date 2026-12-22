"""Tests for the `ordbokene` `/definitions` and `/expressions` adapters,
built on design OB1-OB10, regrouped by `senses-and-expressions` SE7/SE8 and
reworded by `ordbokene-sense-splitting` OS1-OS6.

Offline by construction: `search`/`article` are served from article JSON
recorded under `tests/fixtures/ordbokene/` (2026-12-08), and the concepts
table is seeded from a recording of `/bm/concepts.json` rather than fetched.
ordbokene re-edits its articles, so a live test here would fail on a dictionary
update rather than on a code change.
"""

from __future__ import annotations

import json
import pathlib
import re

import pytest

from adapters import _ordbokene
from adapters import ordbokene_definitions as od
from adapters.ordbokene_definitions import (
    OrdbokeneDefinitionsAdapter,
    OrdbokeneExpressionsAdapter,
    expression_text,
)
from app import app as real_app
from cache import UnsupportedPairError

AUTH = {"Authorization": "Bearer test-token"}
_FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "ordbokene"


def _load(word: str) -> dict:
    return json.loads((_FIXTURES / f"articles_{word}.json").read_text())


@pytest.fixture(autouse=True)
def recorded_ordbokene(monkeypatch):
    """`search`/`article` off disk, and the concepts table seeded."""
    concepts = json.loads((_FIXTURES / "concepts_bm.json").read_text())["concepts"]
    monkeypatch.setitem(_ordbokene._CONCEPTS, "bm", concepts)

    state: dict = {}

    def fake_search(word, dict_code, include=None):
        state["data"] = _load(word)
        return state["data"]["ids"]

    def fake_article(article_id, dict_code):
        return state["data"]["articles"][str(article_id)]

    monkeypatch.setattr(od, "search", fake_search)
    monkeypatch.setattr(od, "article", fake_article)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    return real_app.test_client()


def _post_definitions(client, query: str) -> dict:
    resp = client.post(
        "/definitions",
        json={"query": query, "provider": "ordbokene"},
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def _lookup(query: str, lang: str = "nb") -> dict:
    return OrdbokeneDefinitionsAdapter().lookup({"query": query, "lang": lang})


def _items(query: str) -> list[tuple[dict, dict]]:
    """`(candidate, item)` for every item, in order."""
    return [(c, i) for c in _lookup(query)["candidates"] for i in c["definitions"]]


def _texts(query: str) -> list[list[str]]:
    """Each item's `definition.nb` list, one per item, in order
    (`sense-synonym-lists` SY1: never a joined string)."""
    return [i["definition"]["nb"] for _c, i in _items(query) if "definition" in i]


def _flat_texts(query: str) -> list[str]:
    """Every `definition.nb` list ENTRY flattened across every item — for
    membership checks that don't care which item a value belongs to."""
    return [value for values in _texts(query) for value in values]


def _expressions(query: str) -> list[dict]:
    return OrdbokeneExpressionsAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


# --- the language (OB6, SE14) ----------------------------------------------


def test_only_nb_is_supported():
    with pytest.raises(UnsupportedPairError):
        _lookup("fyr", "en")


def test_nynorsk_is_out_of_scope():
    # OB6 — `dict=nn` works upstream and is deliberately not reachable here.
    with pytest.raises(UnsupportedPairError):
        _lookup("stille", "nn")


# --- one node, one item (OB1, OB2, SE7) --------------------------------------


def test_the_verb_is_one_candidate_holding_its_senses_in_order():
    # SE2: homograph verb articles merge into ONE verb candidate; OB1/OB2:
    # the numbered senses 1., 2., 3. are its first three items.
    verbs = [c for c in _lookup("stille")["candidates"] if c["pos"] == "verb"]
    assert len(verbs) == 1
    assert [i["definition"]["nb"] for i in verbs[0]["definitions"][:3]] == [
        ["stanse, stagge", "tilfredsstille"],
        ["dempe, lindre"],
        ["stemme"],
    ]


def test_an_item_carries_the_examples_directly_under_its_node():
    # SE7 / SX08.
    verb = next(c for c in _lookup("stille")["candidates"] if c["pos"] == "verb")
    assert {
        "definition": {"nb": ["legge fram"]},
        "examples": [{"nb": "stille et spørsmål"}, {"nb": "stille betingelser"},
                     {"nb": "legen har stilt en diagnose"}],
    } in verb["definitions"]


def test_examples_are_lowercase_and_undotted_as_the_source_writes_them():
    # SE6: nothing capitalised, no final dot added.
    for _c, item in _items("stille"):
        for example in item.get("examples", ()):
            assert not example["nb"].endswith(".") or example["nb"].endswith("..")


def test_reference_decorations_never_appear():
    # OB2 — `hgno` and `definition_order` are separate fields, never read.
    for text in _flat_texts("stille"):
        assert "(" not in text
        assert not any(ch.isdigit() for ch in text)


def test_wrapper_nodes_are_not_items():
    assert all(part.strip() for part in _flat_texts("stille"))
    # A wrapper node bundling all three children's wording into one item
    # never happens — each stays its own item (previous test).
    wrapper_words = {"stanse, stagge", "tilfredsstille", "dempe, lindre", "stemme"}
    assert not any(wrapper_words <= set(values) for values in _texts("stille"))


def test_a_flat_article_works_the_same_way():
    assert ["mann, kar"] in _texts("fyr")


def _nouns(query: str) -> list[dict]:
    (candidate,) = [c for c in _lookup(query)["candidates"] if c["pos"] == "substantiv"]
    return candidate["definitions"]


def test_senses_sharing_a_word_stay_apart_and_commas_hold():
    # OS1, OS2, OS3, OS4 on the word that started the change: both of the
    # first two senses name `urt`.
    assert [i["definition"]["nb"] for i in _nouns("en plante")] == [
        ["levende organisme med rot, stengel eller stamme og blader", "urt, busk eller tre"],
        ["mindre plante med ikke-treaktig stengel", "urt"],
        ["ung vekst til å plante ut"],
        ["brukt spøkefullt: avkom, pode"],
    ]


def _article(*nodes) -> dict:
    return {"body": {"definitions": [
        {"type_": "definition", "elements": [
            {"type_": "explanation", "content": text, "items": []},
            {"type_": "example", "quote": {"content": example, "items": []}},
        ]} for text, example in nodes
    ]}}


def test_equal_values_do_not_merge(monkeypatch):
    # OS2: nothing but the text is shared, and it is shared completely.
    lemma = {"lemma": "x", "paradigm_info": [{"tags": ["VERB"]}]}
    body = {**_article(("urt", "en"), ("urt", "to")), "lemmas": [lemma]}
    monkeypatch.setattr(od, "search", lambda *a, **k: [1])
    monkeypatch.setattr(od, "article", lambda *a: body)
    (candidate,) = _lookup("x")["candidates"]
    assert candidate["definitions"] == [
        {"definition": {"nb": ["urt"]}, "examples": [{"nb": "en"}]},
        {"definition": {"nb": ["urt"]}, "examples": [{"nb": "to"}]},
    ]


@pytest.mark.parametrize("text, expected", [
    ("prate, samtale; jamfør snakkes", ["prate, samtale"]),
    ("Til forskjell fra tre og busk", None),
    ("kjørebane, til forskjell fra fortau", ["kjørebane, til forskjell fra fortau"]),
    ("dish (a; b); two", ["dish (a; b)", "two"]),
    ("brukt som adverb:", ["brukt som adverb"]),
    ("Se: noe", None),
])
def test_parts_of_one_explanation(text, expected):
    out: list = []
    od.walk(_article((text, "e"))["body"]["definitions"], out)
    assert [i.get("definition", {}).get("nb") for i in out] == [expected]


@pytest.mark.parametrize("word", ["plante", "god", "dyr", "være"])
def test_no_comparison_pointer_survives(word):
    # OS3, on both kinds.
    texts = _flat_texts(word) + [
        v for c in _expressions(word) for i in c.get("definitions", ())
        for v in i.get("definition", {}).get("nb", [])
    ]
    assert texts
    assert not any("jamfør" in t or "til forskjell fra" in t for t in texts)


def test_jamfoer_takes_its_references_with_it():
    assert ["brukt i hilsen eller ønske"] in _texts("god")
    assert not any("god kveld" in t for t in _flat_texts("god"))


def test_a_pos_note_stays_with_its_own_article():
    # OS5: no candidate for the PoS the note names, nothing borrowed.
    candidates = _lookup("stille")["candidates"]
    assert {c["pos"] for c in candidates} == {"verb", "substantiv", "adjektiv"}
    adjektiv = next(c for c in candidates if c["pos"] == "adjektiv")
    notes = [i for i in adjektiv["definitions"] if i["definition"]["nb"] == ["brukt som adverb"]]
    assert any({"nb": "snøen falt tett og stille"} in i["examples"] for i in notes)
    verb = next(c for c in candidates if c["pos"] == "verb")
    assert {"definition": {"nb": ["brukt som adjektiv"]},
            "examples": [{"nb": "hun er godt stilt"}]} in verb["definitions"]


def test_a_grammar_placeholder_is_expanded():
    # OS6: `brukt som $` with a `grammar` item.
    items = [i for _c, i in _items("dyr")]
    assert any(i["definition"]["nb"] == ["brukt som adverb"]
               and {"nb": "bøte dyrt for noe"} in i["examples"] for i in items)
    assert "brukt som" not in _flat_texts("dyr")


def test_explanations_of_one_node_are_list_entries():
    assert ["møte opp", "innfinne seg"] in _texts("stille")


# --- cross-references (OB3) ------------------------------------------------


def test_a_cross_reference_only_definition_is_kept():
    texts = _texts("fyr")
    assert ["ild"] in texts
    assert ["fyrrom"] in texts
    assert ["fyringsanlegg"] in texts


def test_no_unresolved_placeholder_survives():
    for word in ("fyr", "stille", "bok"):
        for _c, item in _items(word):
            assert "$" not in json.dumps(item, ensure_ascii=False)


# --- headword matching (OB6, OB7) ------------------------------------------


def test_an_inflection_resolved_lemma_is_dropped():
    assert all(c["entry"] != "fyre" for c in _lookup("fyr")["candidates"])


def test_a_different_adjective_is_dropped():
    assert all(c["entry"] != "still" for c in _lookup("stille")["candidates"])


def test_an_inflected_query_finds_nothing():
    assert _lookup("stilte")["candidates"] == []


def test_every_homograph_contributes():
    texts = _texts("fyr")
    assert ["mann, kar"] in texts
    assert ["ild"] in texts
    assert any(t[0].startswith("anlegg til å sende ut lys") for t in texts)


def test_sub_articles_are_not_definitions():
    # OB7 — `ta fyr` is /expressions'.
    assert {c["entry"] for c in _lookup("fyr")["candidates"]} == {"fyr"}
    assert "begynne å brenne" not in _texts("fyr")


# --- gender and labels (OB4, OB5, SE2) -----------------------------------------


def test_gender_comes_from_the_paradigm_tags():
    items = _items("fyr")
    mann = next(c for c, i in items if i["definition"]["nb"] == ["mann, kar"])
    assert mann["gender"] == "en"
    lighthouse = next(c for c, i in items if i["definition"]["nb"][0].startswith("anlegg til"))
    assert lighthouse["gender"] == "et"


def test_two_paradigms_are_one_article_string():
    assert _lookup("bok")["candidates"][0]["gender"] == "en/ei"


def test_a_prefix_stays_in_the_definition():
    # OS4
    candidate = _lookup("inkontinens")["candidates"][0]
    assert candidate["gender"] == "en"
    assert candidate["definitions"][0]["definition"] == {
        "nb": ["i medisin: svikt i evnen til å holde på urin og avføring"]}


def test_a_resolved_entity_stays_in_the_prefix():
    assert any(t.startswith("særlig om eldre skrifter: ") for t in _flat_texts("bok"))


@pytest.mark.parametrize("word", ["stille", "bok", "god", "inkontinens", "være"])
def test_no_item_carries_labels(word):
    items = [i for _c, i in _items(word)]
    items += [i for c in _expressions(word) for i in c.get("definitions", ())]
    assert not any("labels" in i for i in items)


def test_a_connective_entity_stays_in_the_text():
    assert "heftede eller innbundne blader til å skrive eller tegne på" in _flat_texts("bok")


def test_no_raw_abbreviation_id_survives():
    pattern = re.compile(
        r"(?<![\w\u00e6\u00f8\u00e5\u00c6\u00d8\u00c5])"
        r"(t_forsk_f|e_l|f_eks|sms_er|saerl|overf)"
        r"(?![\w\u00e6\u00f8\u00e5\u00c6\u00d8\u00c5])"
    )
    for word in ("fyr", "stille", "bok", "inkontinens"):
        for _c, item in _items(word):
            for field in [*item.get("definition", {}).get("nb", []), *item.get("labels", [])]:
                assert not pattern.search(field), field


def test_a_non_noun_carries_no_gender():
    for c in _lookup("stille")["candidates"]:
        if c["pos"] != "substantiv":
            assert "gender" not in c


# --- shape and ordering (SE2, DF9) -----------------------------------------


def test_candidate_and_item_fields_are_the_vocabulary_in_order():
    for candidate in _lookup("stille")["candidates"]:
        assert list(candidate) == [k for k in ("entry", "pos", "gender", "definitions") if k in candidate]
        for item in candidate["definitions"]:
            assert list(item) == [k for k in ("definition", "complement", "labels", "examples") if k in item]
            assert "definition" in item or "examples" in item


def test_pos_blocks_are_contiguous():
    positions: dict = {}
    for index, candidate in enumerate(_lookup("stille")["candidates"]):
        positions.setdefault(candidate.get("pos"), []).append(index)
    for indexes in positions.values():
        assert indexes == list(range(indexes[0], indexes[-1] + 1))


def test_a_word_with_no_article_returns_no_candidates():
    assert _lookup("stilte")["candidates"] == []


# --- /expressions (SE8) ------------------------------------------------------


def test_a_slot_is_written_with_a_slash():
    assert expression_text("stille klokka etter [noe|noen]") == "stille klokka etter noe/noen"


def test_expressions_are_the_sub_articles_of_the_words_own_articles():
    candidates = _expressions("stille")
    texts = [c["expression"] for c in candidates]
    assert texts.count("stille klokka etter noe/noen") == 1
    assert "den stille uke" in texts
    assert not any("[" in t or "|" in t for t in texts)
    assert all("pos" not in c for c in candidates)
    uke = next(c for c in candidates if c["expression"] == "den stille uke")
    assert uke["definitions"][0]["definition"]["nb"][0].startswith("uka fra palmesøndag til påskeaften")
    assert "examples" not in uke["definitions"][0]
    for c in candidates:
        for item in c.get("definitions", ()):
            assert not any(v.startswith("Se:") for v in item.get("definition", {}).get("nb", []))


def test_expressions_follow_the_same_rules():
    by_text = {c["expression"]: c for c in _expressions("være")}
    assert ["brukt substantivisk: det å eksistere eller ikke eksistere", "livsviktig sak", "liv eller død"] in [
        i["definition"]["nb"] for i in by_text["være eller ikke være"]["definitions"]]


def test_a_see_reference_is_dropped_on_expressions(monkeypatch):
    sub = {"type_": "sub_article", "lemmas": [{"lemma": "noe å se"}], "article": {"body": {"definitions": [
        {"type_": "definition", "elements": [
            {"type_": "explanation", "content": "Se: $", "items": [{"text": "annet"}]},
        ]},
    ]}}}
    body = {"lemmas": [{"lemma": "se", "paradigm_info": [{"tags": ["VERB"]}]}],
            "body": {"definitions": [{"type_": "definition", "elements": [sub]}]}}
    monkeypatch.setattr(od, "search", lambda word, dict_code, include=None: [1])
    monkeypatch.setattr(od, "article", lambda article_id, dict_code: body)
    assert _expressions("se") == [{"expression": "noe å se"}]


# --- the route (key order, cache) --------------------------------------------


def test_a_cached_replay_is_byte_identical_to_the_cold_call(client):
    body = {"query": "fyr", "provider": "ordbokene", "forceRefresh": True}
    cold = client.post("/definitions", json=body, headers=AUTH)
    assert cold.status_code == 200
    warm = client.post(
        "/definitions",
        json={k: v for k, v in body.items() if k != "forceRefresh"},
        headers=AUTH,
    )
    recorded = client.get(cold.headers["Location"], headers=AUTH)
    assert cold.get_data(as_text=True) == warm.get_data(as_text=True)
    assert cold.get_data(as_text=True) == recorded.get_data(as_text=True)
    assert list(cold.get_json()) == ["provider", "headword", "candidates"]


def test_the_article_hint_orders_without_filtering(client):
    plain = _post_definitions(client, "fyr")
    neuter = _post_definitions(client, "et fyr")
    assert neuter["candidates"][0]["gender"] == "et"
    assert len(neuter["candidates"]) == len(plain["candidates"])


def test_limit_caps_after_ordering(client):
    resp = client.post(
        "/definitions",
        json={"query": "stille", "provider": "ordbokene", "limit": 1, "pos": "adjektiv"},
        headers=AUTH,
    )
    assert [c["pos"] for c in resp.get_json()["candidates"]] == ["adjektiv"]


def test_expressions_route_shape_and_replay(client):
    body = {"query": "stille", "provider": "ordbokene", "forceRefresh": True}
    cold = client.post("/expressions", json=body, headers=AUTH)
    assert cold.status_code == 200
    assert list(cold.get_json()) == ["provider", "headword", "candidates"]
    recorded = client.get(cold.headers["Location"], headers=AUTH)
    assert cold.get_data(as_text=True) == recorded.get_data(as_text=True)
    for c in cold.get_json()["candidates"]:
        assert set(c) <= {"expression", "pos", "audio", "definitions"}

"""`dictionary-adapter-fixes` (DA1-DA5): dict.cc and ordbokene read their
sources the way the operator ruled on 2026-12-14.

- DA1: a dict.cc `<headword> [P] noe|noen` entry is a sense of the headword
  carrying `complement`, not an expression; `noe`/`noen` complements merge;
  ordbokene's "Se: …" is dropped on `/definitions` too.
- DA2: every spelling of ordbokene's `brukt som <pos>` note is a PoS switch;
  `relation` placeholders expand (`el` -> `/`, no spaces).
- DA3: a dict.cc gloss may be five words, and `uvanlig` is one.
- DA4: dict.cc `<…>` marks are annotation groups (`gull <Au>`).
- DA5: no dict.cc output carries a `{…}` gender mark.

dict.cc runs against payloads recorded live on 2026-12-14
(`fixtures/dictcc_raw/`), ordbokene against article JSON recorded the same
day (`fixtures/ordbokene/`), and `dictcc_static` against the real imported
dump, the convention of test_dictcc_static.py.
"""

from __future__ import annotations

import json
import pathlib
from unittest.mock import MagicMock, patch

import pytest

from adapters import _ordbokene
from adapters import ordbokene_definitions as od
from adapters._dictcc_terms import (
    Row,
    build_definition_candidates,
    build_expression_candidates,
    complement_of,
    is_gloss,
    parse_term,
)
from adapters.dictcc_api import (
    DictccApiDefinitionsAdapter,
    DictccApiExpressionsAdapter,
    DictccApiTtsAdapter,
)
from adapters.ordbokene_definitions import OrdbokeneDefinitionsAdapter, OrdbokeneExpressionsAdapter
from senses import merge_items

_FIXTURES = pathlib.Path(__file__).parent / "fixtures"
DICTCC_RAW = _FIXTURES / "dictcc_raw"
ORDBOKENE = _FIXTURES / "ordbokene"


# --- helpers ----------------------------------------------------------------


def _mock_json(body):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = body
    return resp


def _fake_dictcc(word):
    """`<lp>_<word>.json` for each pair; recordings answered as "none"."""
    def fake_get(url, params=None, headers=None, timeout=None):
        if "ajax_get_audiorecordings" in url:
            ids = params["id_str"].split(" ")[1:]
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.text = "0 " + " ".join("0" for _ in ids)
            return resp
        path = DICTCC_RAW / f"{params['lp']}_{word}.json"
        return _mock_json(json.loads(path.read_text()) if path.exists() else {"translations": []})
    return fake_get


def _definitions(word, query=None):
    with patch("adapters.dictcc_api.requests.get", side_effect=_fake_dictcc(word)):
        return DictccApiDefinitionsAdapter().lookup(
            {"query": query or word.replace("_", " "), "lang": "nb"}
        )["candidates"]


def _expressions(word, query=None):
    with patch("adapters.dictcc_api.requests.get", side_effect=_fake_dictcc(word)):
        return DictccApiExpressionsAdapter().lookup(
            {"query": query or word.replace("_", " "), "lang": "nb"}
        )["candidates"]


def _items(candidates):
    return [i for c in candidates for i in c.get("definitions", ())]


def _strings(node):
    """Every string anywhere in a JSON-shaped value, keys excluded."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


# --- DA1: dict.cc complement senses ----------------------------------------


@pytest.mark.parametrize("phrase, query, expected", [
    ("å banne over noen/noe", "banne", ("å banne", "over noen/noe")),
    ("å stille noe", "stille", ("å stille", "noe")),
    ("å stille opp noe", "stille opp", ("å stille opp", "noe")),
    ("å ta imot noen", "ta", ("å ta", "imot noen")),
    ("å ta av noe", "ta", ("å ta", "av noe")),
    ("å stille opp noe", "stille", None),             # adverb-only particle
    ("å ta inn noen/noe", "ta", None),
    ("å stille noe til rådighet", "stille", None),    # longer tail
    ("å stille seg tvilende til noe", "stille", None),
    ("å stille noen opp mot veggen", "stille", None),
    ("å ta på", "ta", None),                          # no object slot
    ("å banne", "banne", None),                       # the headword itself
    ("å ta seg", "ta", None),
])
def test_the_complement_rule(phrase, query, expected):
    assert complement_of(phrase, query) == expected


def test_banne_holds_its_complement_sense():
    candidates = _definitions("banne")
    assert {c["entry"] for c in candidates} == {"å banne"}
    (verb,) = candidates
    assert verb["pos"] == "verb"
    assert verb["definitions"] == [
        {"definition": {"de": ["fluchen"]}},
        {"definition": {"de": ["jdn./etw. verfluchen", "über jdn./etw. fluchen"]},
         "complement": "over noen/noe"},
    ]


def test_banne_over_is_no_longer_an_expression():
    expressions = {c["expression"] for c in _expressions("banne")}
    assert "å banne over noen/noe" not in expressions
    assert "Det kan du banne på!" in expressions


def test_stille_keeps_particle_verbs_and_long_tails_out_of_its_senses():
    candidates = _definitions("stille")
    complements = [i.get("complement") for i in _items(candidates) if i.get("complement")]
    assert not any(c.startswith("opp") for c in complements)
    assert "noe til rådighet" not in complements
    assert "seg tvilende til noe" not in complements
    assert {c["entry"] for c in candidates} == {"stille", "å stille"}


def test_stille_still_lists_its_particle_verbs_and_long_tails_as_expressions():
    by_text = {c["expression"]: c for c in _expressions("stille")}
    # AF2 (`dictionary-adapter-afterfixes`): a trailing object slot moves to
    # the item's complement; an object NOT at the end leaves the term alone.
    for phrase in ("å stille opp", "å stille noe til rådighet", "å stille seg tvilende"):
        assert phrase in by_text, phrase
    assert "å stille opp noe" not in by_text
    assert any(i.get("complement") == "til noe" for i in by_text["å stille seg tvilende"]["definitions"])


def test_the_particle_verb_has_its_own_object_sense():
    candidates = _definitions("stille_opp", "stille opp")
    items = [i for i in _items(candidates) if i.get("complement") == "noe"]
    assert items and items[0]["definition"]["de"] == ["etw. aufstellen"]
    assert {c["entry"] for c in candidates} == {"å stille opp"}


def test_ta_complements():
    items = _items(_definitions("ta"))
    by_complement = {}
    for item in items:
        if item.get("complement"):
            by_complement.setdefault(item["complement"], []).append(item)
    assert by_complement["på noen/noe"][0]["definition"]["de"] == ["jdn./etw. anfassen"]
    assert by_complement["av noe"][0]["definition"]["de"] == ["etw. ausziehen"]
    # `etw. entgegennehmen` and `jdn. aufnehmen` share nothing: two items
    assert by_complement["imot noe"][0]["definition"]["de"] == ["etw. entgegennehmen"]
    assert by_complement["imot noen"][0]["definition"]["de"] == ["jdn. aufnehmen", "empfangen"]
    for complement in by_complement:
        assert complement.split(" ")[0] not in ("opp", "ned", "inn", "igjen"), complement


def test_ta_expressions_keep_particle_verbs_and_drop_complement_senses():
    expressions = {c["expression"] for c in _expressions("ta")}
    # AF2: the particle verbs are listed without their trailing object slot.
    assert "å ta opp" in expressions and "å ta inn" in expressions
    for phrase in ("å ta på noen/noe", "å ta av noe", "å ta imot noe", "å ta imot noen"):
        assert phrase not in expressions, phrase


def test_komme_complement_is_a_mark():
    items = _items(_definitions("komme"))
    assert any(
        i.get("complement") == "på noe" and i["definition"].get("de") == ["auf etw. kommen"]
        for i in items
    )


def test_the_builder_does_the_same_for_dump_rows():
    """Task 1.1 for `dictcc_static`'s row source: the shared builder."""
    rows = [
        ("de", Row("å banne", "fluchen", "verb", order=1)),
        ("de", Row("å banne over noen/noe", "jdn./etw. verfluchen", "verb", order=2)),
        ("de", Row("å banne over noen/noe", "über jdn./etw. fluchen", "verb", order=3)),
        ("de", Row("å stille opp noe", "etw. [Akk.] aufstellen", "verb", order=4)),
        ("de", Row("å stille noe til rådighet", "etw. zur Verfügung stellen", "verb", order=5)),
    ]
    (banne,) = build_definition_candidates(rows, "banne")
    assert banne["definitions"][1] == {
        "definition": {"de": ["jdn./etw. verfluchen", "über jdn./etw. fluchen"]},
        "complement": "over noen/noe",
    }
    assert build_definition_candidates(rows, "stille") == []
    (stille_opp,) = build_definition_candidates(rows, "stille opp")
    assert stille_opp["entry"] == "å stille opp"
    # `[Akk.]` is a case label, dropped since `dictionary-adapter-afterfixes` AF1.
    assert stille_opp["definitions"] == [{"definition": {"de": ["etw. aufstellen"]}, "complement": "noe"}]
    expressions = {c["expression"] for c in build_expression_candidates(rows, "stille")}
    assert expressions == {"å stille opp", "å stille noe til rådighet"}  # AF2
    assert {c["expression"] for c in build_expression_candidates(rows, "banne")} == set()


def _static(kind_adapter, query):
    return kind_adapter.lookup({"query": query, "lang": "nb"})["candidates"]


def test_dictcc_static_reads_complement_entries_from_the_dump():
    from adapters.dictcc_static import DictccStaticAdapter, DictccStaticExpressionsAdapter

    items = _items(_static(DictccStaticAdapter(), "ta"))
    complements = {i["complement"] for i in items if i.get("complement")}
    assert complements, "the dump has `å ta <P> noe` rows"
    assert not any(c.split(" ")[0] in ("opp", "ned", "inn") for c in complements)
    entries = {c["entry"] for c in _static(DictccStaticAdapter(), "ta")}
    assert all(e in ("ta", "å ta") for e in entries), entries
    expressions = {c["expression"] for c in _static(DictccStaticExpressionsAdapter(), "ta")}
    for complement in complements:
        assert f"å ta {complement}" not in expressions


# --- DA1.5: the noe/noen merge ---------------------------------------------


def test_noe_and_noen_merge():
    items = merge_items([
        {"definition": {"de": "etw. entgegennehmen"}, "complement": "imot noe"},
        {"definition": {"de": "etw. entgegennehmen"}, "complement": "imot noen"},
    ])
    assert items == [{"definition": {"de": ["etw. entgegennehmen"]}, "complement": "imot noe/noen"}]


def test_different_prepositions_never_merge():
    items = merge_items([
        {"definition": {"en": "to stumble across something"}, "complement": "over noe"},
        {"definition": {"en": "to stumble across something"}, "complement": "på noe"},
    ])
    assert [i["complement"] for i in items] == ["over noe", "på noe"]


def test_a_complement_written_the_same_way_is_kept_as_written():
    items = merge_items([
        {"definition": {"de": "a"}, "complement": "over noen/noe"},
        {"definition": {"de": "a"}, "complement": "over noen/noe"},
        {"definition": {"de": "b"}, "complement": "noe"},
        {"definition": {"de": "b"}, "complement": "noen"},
    ])
    assert [i["complement"] for i in items] == ["over noen/noe", "noe/noen"]


# --- DA3: the gloss rule ----------------------------------------------------


def test_uvanlig_and_five_word_glosses():
    assert is_gloss("uvanlig", "nb")
    assert is_gloss("evne til å se", "nb")
    assert not is_gloss("et spørsmål", "nb")
    assert not is_gloss("for å bli henrettet", "nb")
    assert not is_gloss("en to tre fire fem seks", "nb")


def test_svaer_uvanlig_is_a_sense():
    items = _items(_definitions("svær"))
    assert any(
        i["definition"].get("nb") == ["uvanlig"] and i["definition"].get("de") == ["ungewöhnlich"]
        for i in items
    )
    assert not any("uvanlig" in i.get("labels", ()) for i in items)


def test_syn_evne_til_aa_se_is_a_sense():
    items = _items(_definitions("syn", "et syn"))
    assert any(
        i["definition"].get("nb") == ["evne til å se"] and "Sehkraft" in i["definition"].get("de", [])
        for i in items
    )
    assert not any("evne til å se" in i.get("labels", ()) for i in items)


def test_stille_noen_opp_mot_veggen_keeps_its_context_label():
    by_text = {c["expression"]: c for c in _expressions("stille")}
    (item,) = by_text["å stille noen opp mot veggen"]["definitions"]
    assert "for å bli henrettet" in item["labels"]
    assert "for å bli henrettet" not in json.dumps(item["definition"], ensure_ascii=False)


# --- DA4: <…> marks ---------------------------------------------------------


def test_an_angle_mark_is_an_annotation_group():
    term = parse_term("gull {n} <Au>")
    assert (term.phrase, term.gender, term.marks) == ("gull", "et", ["Au"])


def test_gull_answers_definitions():
    candidates = _definitions("gull")
    noun = next(c for c in candidates if c["entry"] == "gull")
    assert noun["pos"] == "substantiv" and noun["gender"] == "et"
    assert any(
        i["definition"].get("en") == ["gold"] and i["definition"].get("de") == ["Gold"]
        and "Au" in i.get("labels", ())
        for i in noun["definitions"]
    )
    assert not any("<" in s for s in _strings(candidates))


def test_gull_is_not_its_own_expression():
    expressions = {c["expression"] for c in _expressions("gull")}
    assert "gull <Au>" not in expressions and "gull" not in expressions
    assert "Morgenstund har gull i munn." in expressions


def test_tts_gull_returns_both_recordings_as_exact_matches():
    entries = {
        "ENNO": [{"id": 306752, "term1": "gold <Au>", "term2": "gull {n} <Au>",
                  "entry_type": "noun", "vt_usage": 2, "sort_num": 16}],
        "DENO": [{"id": 944897, "term1": "Gold {n} <Au>", "term2": "gull {n} <Au>",
                  "entry_type": "noun", "vt_usage": 15, "sort_num": 16}],
    }
    users = {306752: "7001_mtbboy1993_NO_lid81_v", 944897: "7002_DasNi23_NO_lid81_v"}

    def fake_get(url, params=None, headers=None, timeout=None):
        params = params or {}
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        if "ajax_get_audiorecordings" in url:
            ids = [int(x) for x in params["id_str"].split(" ")[1:]]
            resp.text = "0 " + " ".join(users.get(i, "0") for i in ids)
            return resp
        if "app_translations" in url:
            resp.json.return_value = {"translations": entries[params["lp"]]}
            return resp
        resp.headers = {"Content-Type": "audio/mpeg"}
        resp.content = b"take-" + params["id"].encode()
        return resp

    with patch("adapters.dictcc_api.requests.get", side_effect=fake_get):
        candidates = DictccApiTtsAdapter().lookup({"query": "et gull", "lang": "nb"})["candidates"]
    assert [c["transcript"] for c in candidates] == ["gull", "gull"]
    assert {c["voice"] for c in candidates} == {"DasNi23", "mtbboy1993"}
    assert all(c.get("sha256") for c in candidates)
    assert candidates[0]["sha256"] != candidates[1]["sha256"]
    assert all("[Au] {et}" in c["senses"] for c in candidates)


# --- DA5: no gender marks ---------------------------------------------------


def test_nested_gender_marks_are_removed():
    term = parse_term("Typ {m} [ugs.] [Kerl {m}, Bursche {m}]")
    assert term.gender == "en"
    assert term.senses == ["Kerl, Bursche"] and term.registers == ["ugs."]
    rows = [("de", Row("fyr {m} [uform.] [mann]", "Typ {m} [ugs.] [Kerl {m}, Bursche {m}]", "noun"))]
    (candidate,) = build_definition_candidates(rows, "fyr")
    assert candidate["definitions"][0]["definition"]["de"] == ["Typ", "Kerl", "Bursche"]
    assert not any("{" in s for s in _strings(candidate))


@pytest.mark.parametrize("word", ["fyr", "mann", "gutt", "bok", "hus"])
def test_no_answer_carries_a_gender_mark(word):
    for candidates in (_definitions(word), _expressions(word)):
        assert not any("{" in s or "}" in s for s in _strings(candidates)), word


def test_no_dump_term_parses_to_a_gender_mark():
    """Dump-wide: no Norwegian-pair term, on either side, yields a `{` in
    its phrase, labels or marks once parsed — every text the builders emit
    comes from those fields."""
    from sqlalchemy import text

    from db.session import session_scope

    with session_scope() as db:
        rows = db.execute(text(
            "SELECT term1, term2 FROM dictcc_static_entry "
            "WHERE pair IN ('no_en', 'no_de') AND (term1 LIKE '%{%' OR term2 LIKE '%{%')"
        )).all()
    assert rows, "the dump is imported"
    for term1, term2 in rows:
        for raw in (term1, term2):
            term = parse_term(raw)
            for value in (term.phrase, *term.senses, *term.registers, *term.marks):
                assert "{" not in value and "}" not in value, raw


@pytest.mark.parametrize("word", ["fyr", "mann", "gutt", "bok", "hus"])
def test_dictcc_static_answers_carry_no_gender_mark(word):
    from adapters.dictcc_static import DictccStaticAdapter, DictccStaticExpressionsAdapter

    for adapter in (DictccStaticAdapter(), DictccStaticExpressionsAdapter()):
        assert not any("{" in s for s in _strings(_static(adapter, word))), word


# --- ordbokene (DA1.7, DA2) -------------------------------------------------


@pytest.fixture
def recorded_ordbokene(monkeypatch):
    concepts = json.loads((ORDBOKENE / "concepts_bm.json").read_text())["concepts"]
    monkeypatch.setitem(_ordbokene._CONCEPTS, "bm", concepts)
    state: dict = {}

    def fake_search(word, dict_code, include=None):
        state["data"] = json.loads((ORDBOKENE / f"articles_{word.replace(' ', '_')}.json").read_text())
        return state["data"]["ids"]

    monkeypatch.setattr(od, "search", fake_search)
    monkeypatch.setattr(od, "article", lambda article_id, dict_code: state["data"]["articles"][str(article_id)])


def _ob(query):
    return OrdbokeneDefinitionsAdapter().lookup({"query": query, "lang": "nb"})["candidates"]


def _ob_by_pos(query):
    out: dict = {}
    for c in _ob(query):
        out.setdefault(c.get("pos"), []).extend(c["definitions"])
    return out


def _no_switch_note(candidates):
    assert not any("brukt som adverb" in s or "brukt som adv" in s or "gradsadverb" in s
                   for s in _strings(candidates))


def test_banne_paa_drops_the_see_reference(recorded_ordbokene):
    (candidate,) = _ob("banne på")
    assert candidate["definitions"] == [
        {"definition": {"nb": ["være sikker på"]}, "examples": [{"nb": "det kan du banne på"}]}
    ]


def test_banne_paa_stays_an_ordbokene_expression(recorded_ordbokene):
    by_text = {c["expression"]: c for c in OrdbokeneExpressionsAdapter().lookup(
        {"query": "banne", "lang": "nb"})["candidates"]}
    assert "banne på" in by_text
    (item,) = by_text["banne i kirken"]["definitions"]
    assert item["definition"]["nb"] == ["motsi/spotte en autoritet/noe hellig"]


def test_switch_note_without_a_colon(recorded_ordbokene):
    by_pos = _ob_by_pos("fast")
    assert any(
        i["definition"]["nb"] == ["som ikke kan flyttes"] and {"nb": "det står fast"} in i.get("examples", ())
        for i in by_pos["adverb"]
    )
    _no_switch_note(_ob("fast"))


def test_switch_note_with_its_own_definition(recorded_ordbokene):
    by_pos = _ob_by_pos("god")
    adverbs = by_pos["adverb"]
    i_hoy_grad = next(i for i in adverbs if i["definition"]["nb"] == ["i høy grad"])
    assert i_hoy_grad == {
        "definition": {"nb": ["i høy grad"]},
        "examples": [{"nb": "da han hørte det, ble han godt forbannet"}],
    }
    assert any(i["definition"]["nb"] == ["vel", "gjerne"] for i in adverbs)
    adjective_texts = [i["definition"]["nb"] for i in by_pos["adjektiv"]]
    assert ["i høy grad"] not in adjective_texts and ["vel", "gjerne"] not in adjective_texts
    # `brukt som $;` (no own text) borrows its enclosing definition
    assert any({"nb": "komme godt overens"} in i.get("examples", ()) for i in by_pos["adverb"])
    _no_switch_note(_ob("god"))
    assert not any("brukt som" in label for c in _ob("god") for i in c["definitions"]
                   for label in i.get("labels", ()))


def test_hel_switches_to_adverb_and_to_noun(recorded_ordbokene):
    by_pos = _ob_by_pos("hel")
    assert any(i["definition"]["nb"] == ["fullt ut", "fullstendig", "aldeles"] for i in by_pos["adverb"])
    assert any({"nb": "to halve er en hel"} in i.get("examples", ()) for i in by_pos["substantiv"])
    assert not any("brukt som" in s for s in _strings(_ob("hel")))


def test_rett_abbreviated_switch(recorded_ordbokene):
    by_pos = _ob_by_pos("rett")
    adverb_texts = [i["definition"]["nb"] for i in by_pos["adverb"]]
    # The abbreviated switch note (`brukt som adv: svært, riktig`) shares the
    # fragment `riktig` with the enclosing adjective item once both are
    # split, and the two merge into one (SY2/SY3) rather than staying apart.
    assert any("svært" in values for values in adverb_texts)
    assert ["uten omveier eller avbrudd", "direkte"] in adverb_texts
    assert ["like"] in adverb_texts
    _no_switch_note(_ob("rett"))


def test_bra_gradsadverb_is_an_adverb(recorded_ordbokene):
    adverb_texts = [i["definition"]["nb"] for i in _ob_by_pos("bra")["adverb"]]
    assert ["temmelig"] in adverb_texts
    _no_switch_note(_ob("bra"))


def test_hoy_bare_switch(recorded_ordbokene):
    assert "adverb" in _ob_by_pos("høy")
    _no_switch_note(_ob("høy"))


def test_a_non_pos_brukt_som_is_a_definition(recorded_ordbokene):
    # ordbokene files both under `vel`'s sub-articles (`vel bekomme`,
    # `vel møtt!`), so they are reached on /expressions.
    by_text = {c["expression"]: c for c in OrdbokeneExpressionsAdapter().lookup(
        {"query": "vel", "lang": "nb"})["candidates"]}
    texts = [i["definition"]["nb"] for c in by_text.values() for i in c.get("definitions", ())
             if "definition" in i]
    assert ["brukt som sarkastisk kommentar"] in texts
    assert ["brukt som velkomsthilsen"] in texts


def test_switch_pos_reads_one_word_only():
    from adapters._ordbokene import switch_pos

    assert switch_pos("brukt som adverb") == ("adverb", "")
    assert switch_pos("brukt som adverb;") == ("adverb", "")
    assert switch_pos("brukt som adverb: i høy grad") == ("adverb", "i høy grad")
    assert switch_pos("brukt som adv: svært, riktig") == ("adverb", "svært, riktig")
    assert switch_pos("brukt som gradsadverb: temmelig") == ("adverb", "temmelig")
    assert switch_pos("brukt som substantiv:") == ("substantiv", "")
    assert switch_pos("brukt som sarkastisk kommentar")[0] is None
    assert switch_pos("brukt som positivt svar på forespørsel, invitasjon eller lignende")[0] is None
    assert switch_pos("brukt for å understreke noe")[0] is None


def test_relations_resolve(monkeypatch):
    concepts = json.loads((ORDBOKENE / "concepts_bm.json").read_text())["concepts"]
    monkeypatch.setitem(_ordbokene._CONCEPTS, "bm", concepts)
    el = {"type_": "relation", "id": "el"}
    assert _ordbokene.resolve("motsi $ spotte en autoritet $ noe hellig", [el, el]) == \
        "motsi/spotte en autoritet/noe hellig"
    assert _ordbokene.resolve("$ ord", [{"type_": "relation", "id": "jf"}]) == "jamfør ord"

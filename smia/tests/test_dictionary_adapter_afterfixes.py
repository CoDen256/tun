"""`dictionary-adapter-afterfixes` (AF1-AF4): the operator's follow-ups to
`dictionary-adapter-fixes`, 2026-12-14.

- AF1: German labels made only of case markers (`Akk.`, `+Dat.`, `Gen., ugs.
  auch Dat.`) are dropped, on every dict.cc kind.
- AF2: a dict.cc expression ending in a complement tail carries the tail as
  its item's `complement` (`å ta opp noe` -> `å ta opp` + `noe`).
- AF3: no gloss word cap.
- AF4: the complement rule detects PREPOSITIONS from a closed list; any other
  word before the object is a particle. A tail may end in one parenthesised
  group (`noe (med noen)`).

dict.cc runs against the payloads recorded live (`fixtures/dictcc_raw/`) and
fake dump rows; `dictcc_static` additionally against the real imported dump,
the convention of test_dictcc_static.py.
"""

from __future__ import annotations

import pytest

from adapters._dictcc_terms import (
    Row,
    build_definition_candidates,
    build_expression_candidates,
    complement_of,
    expression_split,
    is_case_label,
    is_gloss,
    parse_term,
    split_complement_tail,
)
from adapters.dictcc_static import DictccStaticAdapter, DictccStaticExpressionsAdapter
from tests.test_dictionary_adapter_fixes import _definitions, _expressions, _items

# The live dump row the operator named (NO-DE), verbatim.
_TA_OPP_ROWS = [
    ("de", Row("å ta opp noe (med noen) [bringe frem noe til drøfting]",
               "etw. [Akk.] (jdm. gegenüber) ansprechen [thematisieren]", "verb", order=1)),
    ("de", Row("å ta opp noe", "etw. [Akk.] aufnehmen", "verb", order=2)),
    ("de", Row("å ta igjen", "nachholen", "verb", order=3)),
    ("de", Row("å ta igjen noe", "etw. aufholen", "verb", order=4)),
    ("de", Row("å ta seg av noe", "sich etw. [Gen.] annehmen", "verb", order=5)),
    ("de", Row("å ta seg av noen/noe", "sich um jdn./etw. kümmern", "verb", order=6)),
    ("de", Row("å ta", "nehmen", "verb", order=7)),
    ("de", Row("å ta på noen/noe", "jdn./etw. anfassen", "verb", order=8)),
    ("de", Row("å stille noe til rådighet", "etw. zur Verfügung stellen", "verb", order=9)),
]

_OPP_ITEMS = [
    {"definition": {"nb": ["bringe frem noe til drøfting"],
                    "de": ["etw. (jdm. gegenüber) ansprechen", "thematisieren"]},
     "complement": "noe (med noen)"},
    {"definition": {"de": ["etw. aufnehmen"]}, "complement": "noe"},
]


def _static(adapter, query):
    return adapter.lookup({"query": query, "lang": "nb"})["candidates"]


# --- AF4: the complement tail ------------------------------------------------


@pytest.mark.parametrize("phrase, expected", [
    ("å ta opp noe (med noen)", ("å ta opp", "noe (med noen)")),
    ("å ta opp noe", ("å ta opp", "noe")),
    ("å ta seg av noe", ("å ta seg", "av noe")),
    ("å banne over noen/noe", ("å banne", "over noen/noe")),
    ("å stille opp noe", ("å stille opp", "noe")),       # `opp` is no preposition
    ("å stille noe til rådighet", None),                 # object not at the end
    ("å ta på", None),
    ("noe", None),
    ("å ta noe (med", None),
    ("å gjøre noe (for noen) (i dag)", None),            # only ONE group
])
def test_the_complement_tail(phrase, expected):
    assert split_complement_tail(phrase) == expected


@pytest.mark.parametrize("phrase, query, expected", [
    ("å ta opp noe (med noen)", "ta opp", ("å ta opp", "noe (med noen)")),
    ("å banne over noen/noe", "banne", ("å banne", "over noen/noe")),
    ("å ta imot noen", "ta", ("å ta", "imot noen")),
    ("å stille opp noe", "stille", None),
    ("å ta igjen noe", "ta", None),
    ("å ta bort noe", "ta", None),
    ("å ta seg av noe", "ta", None),
])
def test_prepositions_not_adverbs(phrase, query, expected):
    assert complement_of(phrase, query) == expected


def test_ta_opp_definitions_from_dump_rows():
    (candidate,) = build_definition_candidates(_TA_OPP_ROWS, "ta opp")
    assert candidate["entry"] == "å ta opp"
    assert candidate["definitions"] == _OPP_ITEMS


def test_ta_opp_definitions_from_the_real_dump():
    candidates = _static(DictccStaticAdapter(), "ta opp")
    items = _items(candidates)
    by_complement = {i.get("complement"): i for i in items}
    assert by_complement["noe"]["definition"]["de"] == ["etw. aufnehmen"]
    assert by_complement["noe (med noen)"]["definition"] == _OPP_ITEMS[0]["definition"]


def test_stille_and_banne_keep_their_rules():
    complements = [i.get("complement") or "" for i in _items(_definitions("stille"))]
    assert not any(c.startswith("opp") for c in complements)
    banne = [i.get("complement") for i in _items(_definitions("banne"))]
    assert "over noen/noe" in banne
    ta = {i.get("complement") for i in _items(_definitions("ta")) if i.get("complement")}
    assert {"på noen/noe", "av noe"} <= ta
    assert not any(c.split(" ")[0] in ("opp", "ned", "inn", "ut", "igjen", "bort") for c in ta)


# --- AF2: the object slot of an expression is its complement ----------------


def test_expression_split():
    assert expression_split("å ta opp noe", "ta") == ("å ta opp", "noe")
    assert expression_split("å ta seg av noe", "ta") == ("å ta seg", "av noe")
    assert expression_split("å ta på noen/noe", "ta") == ("å ta på noen/noe", None)
    assert expression_split("å stille noe til rådighet", "stille") == ("å stille noe til rådighet", None)
    # the stripped expression must still mention the word looked up
    assert expression_split("å ta seg av noe", "av") == ("å ta seg av noe", None)


def test_ta_expressions_from_dump_rows():
    by_text = {c["expression"]: c for c in build_expression_candidates(_TA_OPP_ROWS, "ta")}
    assert "å ta opp noe" not in by_text and "å ta opp noe (med noen)" not in by_text
    assert by_text["å ta opp"]["definitions"] == _OPP_ITEMS
    assert by_text["å ta igjen"]["definitions"] == [
        {"definition": {"de": ["nachholen"]}},
        {"definition": {"de": ["etw. aufholen"]}, "complement": "noe"},
    ]
    seg = by_text["å ta seg"]["definitions"]
    assert {i.get("complement") for i in seg} == {"av noe", "av noen/noe"}
    assert "å ta på noen/noe" not in by_text  # a complement sense of `ta`
    stille = {c["expression"] for c in build_expression_candidates(_TA_OPP_ROWS, "stille")}
    assert stille == {"å stille noe til rådighet"}


def test_ta_expressions_from_the_real_dump():
    by_text = {c["expression"]: c for c in _static(DictccStaticExpressionsAdapter(), "ta")}
    assert not any(e.startswith("å ta opp noe") for e in by_text)
    opp = {i.get("complement"): i for i in by_text["å ta opp"]["definitions"]}
    assert opp["noe"]["definition"]["de"] == ["etw. aufnehmen"]
    assert opp["noe (med noen)"]["definition"] == _OPP_ITEMS[0]["definition"]
    assert any(i.get("complement") == "av noe" for i in by_text["å ta seg"]["definitions"])
    # the dump writes `å ta igjen noen [nå igjen]`, the object as dict.cc wrote it
    assert any(i.get("complement") in ("noe", "noen") for i in by_text["å ta igjen"]["definitions"])


def test_stille_api_expressions():
    by_text = {c["expression"]: c for c in _expressions("stille")}
    assert "å stille noe til rådighet" in by_text
    assert {"definition": {"de": ["etw. aufstellen"]}, "complement": "noe"} in by_text["å stille opp"]["definitions"]


# --- AF1: German case labels ---------------------------------------------------


@pytest.mark.parametrize("label", [
    "Akk.", "Dat.", "Gen.", "Nom.", "+Dat.", "+ Akk.", "Gen., ugs. auch Dat.",
    "Dat., selten Akk.", "meist +Gen., ugs. auch +Dat.", "+Gen., +Dat.; im Pl. meist mit Gen.",
    "+Dat. od. +Akk.",
])
def test_case_labels_are_dropped(label):
    assert is_case_label(label)
    term = parse_term(f"etw. [{label}] aufnehmen")
    assert term.phrase == "etw. aufnehmen" and term.senses == [] and term.registers == []


@pytest.mark.parametrize("label", [
    "in einer Schlange", "ugs.", "auf +Akk.", "österr., schweiz.: +Dat.", "auch", "",
])
def test_other_labels_are_kept(label):
    assert not is_case_label(label)


@pytest.mark.parametrize("word, query", [
    ("stille", None), ("ta", None), ("stille_opp", "stille opp"), ("banne", None),
])
def test_no_dictcc_answer_carries_a_case_label(word, query):
    query = query or word.replace("_", " ")
    answers = [
        _definitions(word, query), _expressions(word, query),
        _static(DictccStaticAdapter(), query), _static(DictccStaticExpressionsAdapter(), query),
    ]
    for candidates in answers:
        for item in _items(candidates):
            for label in item.get("labels", ()):
                assert not is_case_label(label), (word, label)


def test_in_einer_schlange_is_still_a_label():
    items = [i for c in _static(DictccStaticExpressionsAdapter(), "stille")
             if c["expression"] == "å stille seg i kø" for i in c["definitions"]]
    assert any("in einer Schlange" in i.get("labels", ()) for i in items)


# --- AF3: no gloss word cap -----------------------------------------------------


def test_a_long_explanation_is_a_gloss():
    text = "person som leder husholdningen ved et hoff eller i et herskapelig hus"
    assert is_gloss(text, "nb")
    rows = [("de", Row(f"hovmester [{text}]", "Hofmeister {m}", "substantiv", order=1))]
    (candidate,) = build_definition_candidates(rows, "hovmester")
    (item,) = candidate["definitions"]
    assert item["definition"]["nb"] == [text]
    assert text not in item.get("labels", ())


def test_muggen_long_gloss_from_the_real_dump():
    items = _items(_static(DictccStaticAdapter(), "muggen"))
    assert any(i["definition"].get("nb") == ["dekket av mugg eller som lukter mugg"] for i in items)
    assert not any("dekket av mugg eller som lukter mugg" in i.get("labels", ()) for i in items)

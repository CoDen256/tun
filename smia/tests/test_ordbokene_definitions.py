"""Tests for the `ordbokene` `/definitions` adapter, built on design
OB1-OB10.

Offline by construction: `search`/`article` are served from article JSON
recorded under `tests/fixtures/ordbokene/` (2026-12-08), and the concepts
table is seeded from a recording of `/bm/concepts.json` rather than fetched.
ordbokene re-edits its articles, so a live test here would fail on a dictionary
update rather than on a code change — the live round trip stays in
`test_ordbokene_examples.py`, where it is one skip-on-unreachable call.
"""

from __future__ import annotations

import json
import pathlib
import re

import pytest

from adapters import _ordbokene
from adapters import ordbokene_definitions as od
from adapters.ordbokene_definitions import OrdbokeneDefinitionsAdapter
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
        json={"query": query, "lang_from": "nb", "lang_to": "nb", "provider": "ordbokene"},
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def _lookup(query: str, lang_from: str = "nb", lang_to: str = "nb") -> dict:
    return OrdbokeneDefinitionsAdapter().lookup(
        {"query": query, "lang_from": lang_from, "lang_to": lang_to}
    )


# --- the pair (OB6) --------------------------------------------------------


def test_only_the_monolingual_pair_is_supported():
    with pytest.raises(UnsupportedPairError):
        _lookup("fyr", "nb", "en")


def test_nynorsk_is_out_of_scope():
    # OB6 — `dict=nn` works upstream and is deliberately not reachable here.
    with pytest.raises(UnsupportedPairError):
        _lookup("stille", "nn", "nn")


# --- one bruk, one candidate (OB1, OB2) ------------------------------------


def test_the_three_verb_senses_are_three_candidates_in_order():
    # OB1/OB2 — the operator's own reading of the ordbokene page: the verb
    # article's numbered senses 1., 2., 3.
    verbs = [c for c in _lookup("stille")["candidates"] if c["pos"] == "verb"]
    assert [c["definition"] for c in verbs[:3]] == [
        "stanse, stagge; tilfredsstille",
        "dempe, lindre",
        "stemme",
    ]


def test_reference_decorations_never_appear():
    # OB2 — ordbokene's page renders the first of those as
    # `stanse (2II, 2), stagge (2); tilfredsstille`. `hgno` and
    # `definition_order` are separate fields and are never read.
    for candidate in _lookup("stille")["candidates"]:
        assert "(" not in candidate["definition"]
        assert not any(ch.isdigit() for ch in candidate["definition"])


def test_wrapper_nodes_are_not_candidates():
    # OB1 — the empty parent holding the three senses yields nothing, and
    # the senses are not concatenated into one.
    for candidate in _lookup("stille")["candidates"]:
        assert candidate["definition"].strip()
    definitions = [c["definition"] for c in _lookup("stille")["candidates"]]
    assert "stanse, stagge; tilfredsstille; dempe, lindre; stemme" not in definitions


def test_a_flat_article_works_the_same_way():
    # OB1 — `fyr¹` puts its explanation straight under the body, no wrapper.
    assert any(c["definition"] == "mann, kar" for c in _lookup("fyr")["candidates"])


def test_a_pos_switch_sub_definition_yields_nothing():
    # OB1 — `brukt som adverb:` is a note, so that node has no explanations
    # left and is not emitted.
    for candidate in _lookup("stille")["candidates"]:
        assert not candidate["definition"].startswith("brukt")


def test_explanations_of_one_node_join_with_a_semicolon():
    assert any(
        c["definition"] == "møte opp; innfinne seg" for c in _lookup("stille")["candidates"]
    )


# --- cross-references (OB3) ------------------------------------------------


def test_a_cross_reference_only_definition_is_kept():
    # OB3 — `fyr²` defines all three of its senses purely by reference.
    # Dropping them would lose the whole "fire" reading of the word.
    definitions = [c["definition"] for c in _lookup("fyr")["candidates"]]
    assert "ild" in definitions
    assert "fyrrom" in definitions
    assert "fyringsanlegg" in definitions


def test_no_unresolved_placeholder_survives():
    for word in ("fyr", "stille", "bok"):
        for candidate in _lookup(word)["candidates"]:
            assert "$" not in candidate["definition"]
            assert all("$" not in s for s in candidate.get("senses", []))


# --- headword matching (OB6, OB7) ------------------------------------------


def test_an_inflection_resolved_lemma_is_dropped():
    # ordbokene answers `w=fyr` with the article for `fyre` too — `fyr` is
    # its imperative. A different word, so the lexin LX2 rule drops it.
    assert all(c["entry"] != "fyre" for c in _lookup("fyr")["candidates"])


def test_a_different_adjective_is_dropped():
    assert all(c["entry"] != "still" for c in _lookup("stille")["candidates"])


def test_an_inflected_query_finds_nothing():
    # OB6's accepted cost: ordbokene would answer, but `/definitions` takes a
    # citation form by contract.
    assert _lookup("stilte")["candidates"] == []


def test_every_homograph_contributes():
    # `fyr¹` (mann), `fyr²` (ild) and `fyr³` (lighthouse) are all literally
    # `fyr`, so all three articles answer.
    definitions = [c["definition"] for c in _lookup("fyr")["candidates"]]
    assert "mann, kar" in definitions
    assert "ild" in definitions
    assert any(d.startswith("anlegg til å sende ut lys") for d in definitions)


def test_sub_articles_are_not_candidates():
    # OB7 — `ta fyr` is a superset of `fyr`, which DF6 forbids on this kind.
    entries = {c["entry"] for c in _lookup("fyr")["candidates"]}
    assert entries == {"fyr"}
    definitions = [c["definition"] for c in _lookup("fyr")["candidates"]]
    assert "begynne å brenne" not in definitions  # `ta fyr`'s own definition


# --- the article and labels (OB4, OB5) -------------------------------------


def test_gender_comes_from_the_paradigm_tags():
    by_definition = {c["definition"]: c for c in _lookup("fyr")["candidates"]}
    assert by_definition["mann, kar"]["senses"] == ["{en}"]
    lighthouse = next(d for d in by_definition if d.startswith("anlegg til"))
    assert by_definition[lighthouse]["senses"] == ["{et}"]


def test_two_paradigms_are_one_article_string():
    # OB5 — `bok` carries a `Fem` and a `Masc` paradigm.
    assert _lookup("bok")["candidates"][0]["senses"] == ["{en/ei}"]


def test_a_domain_label_is_lifted_out_of_the_definition():
    # OB4 — the colon prefix is the label, split after `$` resolution.
    candidate = _lookup("inkontinens")["candidates"][0]
    assert candidate["definition"] == "svikt i evnen til å holde på urin og avføring"
    assert candidate["senses"] == ["[i medisin] {en}"]


def test_a_resolved_entity_can_form_the_label():
    # `særlig om eldre skrifter:` — the `særlig` arrives as an entity
    # placeholder, so the split has to happen after resolution.
    senses = [s for c in _lookup("bok")["candidates"] for s in c.get("senses", [])]
    assert "[særlig om eldre skrifter] {en/ei}" in senses


def test_a_connective_entity_stays_in_the_text():
    # `el` ("eller") is class `relation`, not a label.
    definitions = [c["definition"] for c in _lookup("bok")["candidates"]]
    assert "heftede eller innbundne blader til å skrive eller tegne på" in definitions


def test_no_raw_abbreviation_id_survives():
    # Whole-token matching, not `in`: several ids are substrings of their own
    # expansion (`overf` sits inside `i overført betydning`), so a plain
    # containment check reports a failure that is not one.
    pattern = re.compile(
        r"(?<![\w\u00e6\u00f8\u00e5\u00c6\u00d8\u00c5])"
        r"(t_forsk_f|e_l|f_eks|sms_er|saerl|overf)"
        r"(?![\w\u00e6\u00f8\u00e5\u00c6\u00d8\u00c5])"
    )
    for word in ("fyr", "stille", "bok", "inkontinens"):
        for candidate in _lookup(word)["candidates"]:
            for field in [candidate["definition"], *candidate.get("senses", [])]:
                assert not pattern.search(field), field


def test_senses_is_omitted_when_there_is_nothing_to_say():
    verbs = [c for c in _lookup("stille")["candidates"] if c["pos"] == "verb"]
    assert verbs and all("senses" not in c for c in verbs)


def test_the_homograph_index_is_absent():
    for candidate in _lookup("fyr")["candidates"]:
        assert candidate["entry"] == "fyr"
        assert set(candidate) <= {"entry", "definition", "pos", "senses"}


# --- shape and ordering (OB8, DF3) -----------------------------------------


def test_candidate_fields_are_the_definitions_vocabulary():
    for candidate in _lookup("stille")["candidates"]:
        assert list(candidate) == [
            k for k in ("entry", "definition", "pos", "senses") if k in candidate
        ]
        for forbidden in ("gender", "context", "text", "sense", "synonyms", "best", "pick"):
            assert forbidden not in candidate


def test_pos_blocks_are_contiguous():
    positions: dict = {}
    for index, candidate in enumerate(_lookup("stille")["candidates"]):
        positions.setdefault(candidate.get("pos"), []).append(index)
    for indexes in positions.values():
        assert indexes == list(range(indexes[0], indexes[-1] + 1))


def test_a_word_with_no_article_returns_no_candidates():
    assert _lookup("stilte")["candidates"] == []


# --- the route (DF3 key order, OD25/OD28 at unit level) --------------------


def test_a_cached_replay_is_byte_identical_to_the_cold_call(client):
    """The kind's out-path canonicaliser is provider-independent, but a new
    provider is exactly where a payload shape drifts — the cache column is
    JSONB and keeps no key order, so this compares the RAW BYTES of the cold
    call, the warm replay and `GET /definitions/{id}`."""
    body = {"query": "fyr", "lang_from": "nb", "lang_to": "nb",
            "provider": "ordbokene", "forceRefresh": True}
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
    """OB8 — nothing new in `ordering.py`: a scalar `pos` and an `{article}`
    inside `senses` are all the orderer needs."""
    plain = _post_definitions(client, "fyr")
    neuter = _post_definitions(client, "et fyr")
    assert neuter["candidates"][0]["definition"].startswith("anlegg til å sende ut lys")
    assert len(neuter["candidates"]) == len(plain["candidates"])

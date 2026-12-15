"""`query-forms-and-spellings` (QF1-QF4), the smia half of the
`additional features` package (batch `stabbur-ui-review`, 2026-12-15).

- QF1: every `/`-joined combination of `en`/`ei`/`et` is an article — a
  gender hint, never part of a lookup; forvo/filmot link the bare form.
- QF2: dict.cc's `<headword> (<prep> <object>)` is a sense of the headword
  carrying the parenthesised complement.
- QF3 (D174): a one-word, one-nucleus transcription with no toneme is `¹`.
- QF4: ordbokene candidates name the article's other lemmas as `variants`.

Offline by construction. The provider audit (QF1.6) replaces every
provider's outbound seam — HTTP call or database session — with a recorder
and checks what the provider would have ASKED its source for; ordbokene runs
on articles recorded under `tests/fixtures/ordbokene/` (2026-12-15).
"""

from __future__ import annotations

import contextlib
import json
import pathlib

import pytest

from adapters import _ordbokene
from adapters import dictcc_api, dictcc_static, forvo, google_translate, kaikki, kaikki_definitions
from adapters import kaikki_ipa, kaikki_tts, lexin_definitions, nst, ordbank, pygmalion_tts
from adapters import ordbokene_definitions as od
from adapters._dictcc_terms import (
    Row,
    build_definition_candidates,
    build_expression_candidates,
    complement_of,
    expression_split,
    split_complement_tail,
)
from adapters.manual_link import ManualLinkAdapter, _filmot_url, _forvo_url, bare_form
from app import app as real_app
from gender import gender_matches
from ipa_notation import normalise, nucleus_count
from norwegian import (
    is_article,
    lookup_variants,
    normalise_phrase,
    normalize_match_key,
    parse_query,
    query_variants,
    strip_article_prefix,
)
from senses import merge_items

AUTH = {"Authorization": "Bearer test-token"}


# --- QF1: the article set ---------------------------------------------------


@pytest.mark.parametrize("token", [
    "en", "ei", "et", "EN", "en/ei", "ei/en", "en/et", "et/en", "ei/et", "en/ei/et", "Ei/En",
])
def test_bare_and_slash_joined_articles_are_articles(token):
    assert is_article(token)


@pytest.mark.parametrize("token", ["å", "ein", "en/", "/en", "en/å", "en/ei/x", "", "eller"])
def test_other_tokens_are_not_articles(token):
    assert not is_article(token)


def test_en_ei_gains_a_bare_noun_variant():
    assert "utfordring" in query_variants("en/ei utfordring")
    parsed = parse_query("en/ei utfordring")
    assert (parsed.article, parsed.base, parsed.pos) == ("en/ei", "utfordring", "substantiv")


@pytest.mark.parametrize("query,article,base", [
    ("ei/en utfordring", "ei/en", "utfordring"),
    ("en/et skrik", "en/et", "skrik"),
    ("en/ei/et ting", "en/ei/et", "ting"),
])
def test_reversed_and_other_slash_articles_parse_as_articles(query, article, base):
    parsed = parse_query(query)
    assert parsed.article == article
    assert parsed.base == base
    assert parsed.pos == "substantiv"
    assert parsed.particle is None


def test_a_lone_slash_article_is_not_stripped():
    assert query_variants("en/ei") == ["en/ei"]
    assert strip_article_prefix("en/ei") is None
    assert parse_query("en/ei").article is None


def test_the_comparison_forms_drop_a_slash_article():
    assert normalise_phrase("ei/en utfordring") == "utfordring"
    assert normalize_match_key("en/et skrik") == "skrik"
    # `ein`/`eit` stay in the match key, as before (QF1.2).
    assert normalize_match_key("eit hus") == "hus"


def test_lookup_variants_never_carry_the_article():
    assert lookup_variants("en/ei utfordring") == ["utfordring"]
    assert lookup_variants("en Kalv") == ["Kalv", "kalv"]
    # `å` is not an article: unchanged.
    assert lookup_variants("å komme") == ["å komme", "komme"]
    assert lookup_variants("en") == ["en"]


@pytest.mark.parametrize("hint,value,expected", [
    ("ei/en", "en", True), ("ei/en", "en/ei", True), ("en/et", "et", True),
    ("en/et", "ei", False), ("en", "en/ei", True), ("et", "en/ei", False),
    ("en/ei", "et", False),
])
def test_a_slash_article_hint_matches_its_parts(hint, value, expected):
    assert gender_matches(hint, value) is expected


# --- QF1.5: links are built from the bare form ------------------------------


def _links(query):
    return {
        name: ManualLinkAdapter(fn).lookup({"query": query, "lang": "nb"})["url"]
        for name, fn in (("forvo", _forvo_url), ("filmot", _filmot_url))
    }


def test_links_for_a_slash_article_noun():
    urls = _links("en/ei utfordring")
    assert urls["forvo"] == "https://forvo.com/word/utfordring/#no"
    assert "/search/utfordring/1" in urls["filmot"]
    assert "%22" not in urls["filmot"] and "en%2Fei" not in urls["filmot"]


def test_links_for_an_infinitive_with_a_complement():
    urls = _links("å ta farvel (med noen/noe)")
    assert urls["forvo"].endswith("/word/ta%20farvel/#no")
    assert "/search/%22ta+farvel%22/1" in urls["filmot"]


def test_links_for_a_bare_article_are_the_word_itself():
    assert _links("en")["forvo"] == "https://forvo.com/word/en/#no"
    assert bare_form("å", "nb") == "å"


def test_links_in_another_language_only_drop_parentheses():
    assert bare_form("en route (fr.)", "en") == "en route"


# --- QF1.6: the provider audit -----------------------------------------------


class _Result:
    def all(self):
        return []

    def first(self):
        return None

    def scalar(self):
        return None

    def __iter__(self):
        return iter(())


class _RecordingSession:
    def __init__(self, sent):
        self.sent = sent

    def execute(self, _sql, params=None):
        self.sent.append(params)
        return _Result()


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, (list, tuple, set)):
        for v in value:
            yield from _strings(v)


@pytest.fixture
def sent(monkeypatch):
    """Everything any provider sends to its source, recorded and answered
    with nothing."""
    out: list = []

    @contextlib.contextmanager
    def fake_scope():
        yield _RecordingSession(out)

    for module in (dictcc_static, kaikki, kaikki_definitions, kaikki_ipa, kaikki_tts, nst,
                   ordbank, pygmalion_tts, dictcc_api):
        monkeypatch.setattr(module, "session_scope", fake_scope)

    monkeypatch.setattr(dictcc_api, "_get_json", lambda params: out.append(params) or {})
    # forvo's one discovery call is the seam: what it SEARCHES for is what
    # must never carry the article.
    monkeypatch.setattr(forvo, "_search", lambda term, code: out.append(term) or [])
    monkeypatch.setattr(forvo, "_pronunciations", lambda text, code: [])
    monkeypatch.setattr(dictcc_api, "_fetch_recordings", lambda lp, ids: {})
    monkeypatch.setattr(dictcc_static, "_rows", lambda sql, params: out.append(params) or [])
    monkeypatch.setattr(google_translate, "_get", lambda params: out.append(params) or {})
    monkeypatch.setattr(lexin_definitions, "find", lambda word, lang: out.append(word) or [])
    monkeypatch.setattr(od, "search", lambda word, code: out.append(word) or [])
    # pygmalion builds ORM statements, so its two query helpers are the seam.
    monkeypatch.setattr(pygmalion_tts, "_rows", lambda db, column, value: out.append(value) or [])
    monkeypatch.setattr(pygmalion_tts, "_contains_rows", lambda db, key: out.append(key) or [])
    return out


def _assert_bare(sent, noun):
    strings = list(_strings(sent))
    assert any(noun in s for s in strings), strings
    assert not any("en/et" in s or "ei/en" in s for s in strings), strings


_AUDIT = [
    ("definitions", "dictcc_api", dictcc_api.DictccApiDefinitionsAdapter),
    ("definitions", "dictcc_static", dictcc_static.DictccStaticAdapter),
    ("definitions", "google", google_translate.GoogleDefinitionsAdapter),
    ("definitions", "kaikki", kaikki_definitions.KaikkiDefinitionsAdapter),
    ("definitions", "lexin", lexin_definitions.LexinDefinitionsAdapter),
    ("definitions", "ordbokene", od.OrdbokeneDefinitionsAdapter),
    ("expressions", "dictcc_api", dictcc_api.DictccApiExpressionsAdapter),
    ("expressions", "dictcc_static", dictcc_static.DictccStaticExpressionsAdapter),
    ("expressions", "kaikki", kaikki_definitions.KaikkiExpressionsAdapter),
    ("expressions", "lexin", lexin_definitions.LexinExpressionsAdapter),
    ("expressions", "ordbokene", od.OrdbokeneExpressionsAdapter),
    ("tts", "dictcc_api", dictcc_api.DictccApiTtsAdapter),
    ("tts", "forvo", forvo.ForvoTtsAdapter),
    ("tts", "kaikki", kaikki_tts.KaikkiTtsAdapter),
    ("tts", "pygmalion", pygmalion_tts.PygmalionTtsAdapter),
    ("inflections", "kaikki", kaikki.KaikkiAdapter),
    ("inflections", "ordbank", ordbank.OrdbankAdapter),
]


@pytest.mark.parametrize("kind,provider,adapter_cls", _AUDIT, ids=[f"{k}-{p}" for k, p, _ in _AUDIT])
@pytest.mark.parametrize("article", ["ei/en", "en/et"])
def test_no_provider_sends_the_article(sent, kind, provider, adapter_cls, article):
    adapter_cls().lookup({"query": f"{article} skrik", "lang": "nb"})
    _assert_bare(sent, "skrik")


@pytest.mark.parametrize("provider", ["nst", "kaikki"])
@pytest.mark.parametrize("article", ["ei/en", "en/et"])
def test_no_ipa_provider_is_asked_for_the_article(sent, provider, article):
    resp = real_app.test_client().post(
        "/ipa", json={"query": f"{article} skrik", "lang": "nb", "provider": provider},
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    _assert_bare(sent, "skrik")


def test_every_registered_provider_of_the_audited_kinds_is_covered():
    from registry import registry

    covered = {(k, p) for k, p, _ in _AUDIT} | {("ipa", "nst"), ("ipa", "kaikki")}
    # `links` is deliberately NOT audited here: its providers are covered
    # by `bare_form` directly (see the QF1.5 cases above and test_tts.py).
    for kind in ("definitions", "expressions", "tts", "ipa", "inflections"):
        for provider in registry.providers_for(kind):
            assert (kind, provider) in covered, (kind, provider)


# --- QF2: an optional complement in parentheses ------------------------------


def test_a_two_slot_frame_is_one_complement_of_the_verb():
    """`anklage noen for noe` is ONE complement frame of `anklage`, not a
    complement `for noe` of an expression `anklage noen`.

    Reported live 2026-12-15: `anklage` showed no complement sense at all
    and an expression `å anklage noen` in its place, because the tail
    stopped at the preposition. dict.cc writes exactly one term here,
    `å anklage noen for noe`."""
    assert split_complement_tail("å anklage noen for noe") == ("å anklage", "noen for noe")
    assert complement_of("å anklage noen for noe", "anklage") == ("å anklage", "noen for noe")
    # ... and it is therefore NOT an expression of `anklage`: expression_split
    # returns the phrase unchanged with no complement, which is how a
    # complement sense is recognised and dropped from /expressions.
    assert expression_split("å anklage noen for noe", "anklage") == ("å anklage noen for noe", None)
    # The same frame without a preposition between the two slots.
    assert split_complement_tail("å gi noen noe") == ("å gi", "noen noe")


def test_a_reflexive_does_not_extend_the_complement_tail():
    # `seg` is not an object slot, so the two-slot rule must not reach over
    # it — `å ta seg av noe` keeps splitting where it always did.
    assert split_complement_tail("å ta seg av noe") == ("å ta seg", "av noe")
    assert split_complement_tail("å forsone seg (med noen/noe)") == (
        "å forsone seg", "(med noen/noe)"
    )


def test_split_complement_tail_reads_an_optional_complement():
    assert split_complement_tail("å ta farvel (med noen/noe)") == ("å ta farvel", "(med noen/noe)")
    assert complement_of("å holde tett (med noe)", "holde tett") == ("å holde tett", "(med noe)")
    # unchanged: the group after an object slot, and a non-complement group
    assert split_complement_tail("å ta opp noe (med noen)") == ("å ta opp", "noe (med noen)")
    assert split_complement_tail("å ta (seg) en lur") is None
    assert split_complement_tail("å vaske (seg)") is None
    assert complement_of("å forsone seg (med noen/noe)", "forsone seg") == (
        "å forsone seg", "(med noen/noe)"
    )


_FARVEL = [
    ("de", Row("å ta farvel (med noen/noe)", "sich [Akk.] (von jdm./etw.) verabschieden",
               "verb", order=1)),
    ("de", Row("å ta farvel", "Abschied nehmen", "verb", order=2)),
    ("de", Row("å ta farvel med noen/noe", "von jdm./etw. Abschied nehmen", "verb", order=3)),
    ("de", Row("å ta farvel med noen", "jdm. auf Wiedersehen sagen", "verb", order=4)),
]


def test_ta_farvel_carries_the_optional_and_the_obligatory_complement_apart():
    [candidate] = build_definition_candidates(_FARVEL, "ta farvel")
    assert candidate["entry"] == "å ta farvel"
    by_complement = {i.get("complement"): i for i in candidate["definitions"]}
    assert "verabschieden" in " ".join(by_complement["(med noen/noe)"]["definition"]["de"])
    assert by_complement["med noen/noe"]["definition"]["de"] == ["von jdm./etw. Abschied nehmen"]
    assert None in by_complement


def test_an_optional_complement_never_merges_with_the_obligatory_one():
    items = merge_items([
        {"definition": {"de": "x"}, "complement": "(med noen/noe)"},
        {"definition": {"de": "x"}, "complement": "med noen/noe"},
    ])
    assert len(items) == 2


@pytest.mark.parametrize("term,headword,complement", [
    ("å forsone seg (med noen/noe)", "forsone seg", "(med noen/noe)"),
    ("å holde tett (med noe)", "holde tett", "(med noe)"),
])
def test_forsone_seg_and_holde_tett(term, headword, complement):
    [candidate] = build_definition_candidates([("de", Row(term, "etwas", "verb"))], headword)
    assert [i.get("complement") for i in candidate["definitions"]] == [complement]


def test_a_non_complement_parenthesis_is_unchanged():
    rows = [("de", Row("å vaske (seg)", "sich waschen", "verb"))]
    assert build_definition_candidates(rows, "vaske") == []
    assert [c["expression"] for c in build_expression_candidates(
        [("de", Row("å ta (seg) en lur", "ein Nickerchen machen", "verb"))], "ta"
    )] == ["å ta (seg) en lur"]


def test_the_optional_complement_leaves_the_expression():
    candidates = build_expression_candidates(_FARVEL, "ta")
    assert [c["expression"] for c in candidates] == ["å ta farvel"]
    complements = [i.get("complement") for i in candidates[0]["definitions"]]
    assert "(med noen/noe)" in complements


# --- QF3 (D174): a toneless monosyllable is toneme 1 -------------------------


@pytest.mark.parametrize("given,expected", [
    ("/ˈkɑːlv/", "¹kɑːlv"),
    ("kɑːlv", "¹kɑːlv"),
    ("ˈhæɪ", "¹hæɪ"),
    ("[ˈkɑːlv]", "¹kɑːlv"),
    ("ˈhæ͡ɪ", "¹hæ͡ɪ"),
    ("ˈfɔrː", "¹fɔrː"),
])
def test_a_toneless_monosyllable_gains_toneme_1(given, expected):
    assert normalise(given) == expected


@pytest.mark.parametrize("given,expected", [
    ("aˈbrɔdːənə", "aˈbrɔdːənə"),     # polysyllable: the tone really is unknown
    ("²suːl", "²suːl"),               # the circumflex survives
    ('"suːl', "²suːl"),
    ("¹vɑnː", "¹vɑnː"),
    ("ˈtɑː ˈfɑrʋəl", "ˈtɑː ˈfɑrʋəl"),  # a phrase is never touched
    ("tɑː fɑrʋəl", "tɑː fɑrʋəl"),
    ("ˈbɔtn̩", "ˈbɔtn̩"),              # a syllabic consonant is a nucleus
    ("ˈbiː.ɔ", "ˈbiːɔ"),              # a syllable dot separates two nuclei
])
def test_everything_else_keeps_its_marks(given, expected):
    assert normalise(given) == expected


@pytest.mark.parametrize("ipa,count", [
    ("kɑːlv", 1), ("hæɪ", 1), ("œʏ", 1), ("ɑʉ", 1), ("hæ͡ɪ", 1), ("ɪ̯a", 1),
    ("bɔtn̩", 2), ("aˈbrɔdːənə", 4), ("", 0), ("ʂ", 0),
])
def test_nucleus_count(ipa, count):
    assert nucleus_count(ipa) == count


def test_ipa_normalize_route_applies_the_rule():
    client = real_app.test_client()
    for given, expected in (("/ˈkɑːlv/", "¹kɑːlv"), ("aˈbrɔdːənə", "aˈbrɔdːənə")):
        resp = client.post("/ipa/normalize", json={"ipa": given}, headers=AUTH)
        assert resp.get_json() == {"ipa": expected}


# --- QF4: ordbokene spelling variants -----------------------------------------

_FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "ordbokene"


@pytest.fixture
def recorded_ordbokene(monkeypatch):
    concepts = json.loads((_FIXTURES / "concepts_bm.json").read_text())["concepts"]
    monkeypatch.setitem(_ordbokene._CONCEPTS, "bm", concepts)
    state: dict = {}

    def fake_search(word, dict_code, include=None):
        state["data"] = json.loads((_FIXTURES / f"articles_{word}.json").read_text())
        return state["data"]["ids"]

    monkeypatch.setattr(od, "search", fake_search)
    monkeypatch.setattr(od, "article", lambda i, code: state["data"]["articles"][str(i)])


def _ob_candidates(word):
    return od.OrdbokeneDefinitionsAdapter().lookup({"query": word, "lang": "nb"})["candidates"]


def _verb(word):
    [verb] = [c for c in _ob_candidates(word) if c.get("pos") == "verb"]
    return verb


def test_lyve_names_its_spelling_variants(recorded_ordbokene):
    assert _verb("lyve")["variants"] == ["juge", "ljuge", "lyge"]


def test_querying_a_variant_names_the_others(recorded_ordbokene):
    assert _verb("lyge")["variants"] == ["lyve", "juge", "ljuge"]


def test_skaare_names_score(recorded_ordbokene):
    assert "score" in _verb("skåre")["variants"]


def test_a_linked_article_is_not_a_variant(recorded_ordbokene):
    for candidate in _ob_candidates("vedlegge"):
        assert "legge ved" not in candidate.get("variants", [])


def test_a_one_lemma_article_has_no_variants_key(recorded_ordbokene):
    candidates = _ob_candidates("kalv")
    assert candidates
    assert all("variants" not in c for c in candidates)


def test_variants_sit_before_definitions_in_the_served_payload(recorded_ordbokene):
    from senses import canonical_definition_candidate

    assert list(canonical_definition_candidate(_verb("lyve"))) == [
        "entry", "pos", "variants", "definitions",
    ]

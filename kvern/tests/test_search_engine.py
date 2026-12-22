"""
The ranking, against the lines the operator approved.

Every expectation here is read off `acceptance.md` and the mockup's own
corpus, not off this implementation: criterion 5 (14 lines in 10 shows,
"Da får jeg gå på trynet, da." first), criterion 13 (ignoring Kveldsrunden
leaves 13 in 9), criterion 34 (News at the top of "Order in results" puts
Kveldsrunden first), and the operator table in the mockup's `?` list.
"""

from __future__ import annotations

import pytest

from search import schema as S
from search.engine import Context, Engine, Filters
from search.index_store import IndexWriter, SearchIndex

# The ten categories, in the mockup's own order.
CATS = ["Drama", "Humour", "Entertainment", "Documentary", "Lifestyle",
        "Nature", "Culture", "Sport", "Children", "News"]

# Every line of the mockup's corpus that contains a form of "gå" with
# "trynet", plus a handful of neighbours for the other operators. show, cat,
# year, episode, text, translated, expired.
CORPUS = [
    ("nattskiftet", "Drama", 2019, 2, "Du kan ikke fortsette sånn. Før eller siden går du på trynet."),
    ("nattskiftet", "Drama", 2019, 2, "Da får jeg gå på trynet, da."),
    ("nattskiftet", "Drama", 2019, 4, "Vi har gått på trynet før, vi to. Vi kom oss opp igjen."),
    ("nattskiftet", "Drama", 2021, 1, "De sa at du gikk på trynet i avhøret."),
    ("sisteferje", "Drama", 2023, 1, "Rolig. Hvis vi stresser nå, går vi rett på trynet."),
    ("rekka", "Humour", 2009, 5, "Jeg gikk på trynet sist jeg satte meg på noe du hadde skrudd."),
    ("akutt", "Documentary", 2021, 3, "Hun gikk rett på trynet på isen utenfor butikken."),
    ("kvelden", "News", 2024, 9, "Regjeringen kan gå på trynet med dette forslaget."),
    ("bjorn", "Children", 2018, 7, "Men Bjørn, da kan du jo gå på trynet!"),
    ("isbanen", "Sport", 2006, 3, "Å! Der går han på trynet i siste sving!"),
    ("bordet", "Lifestyle", 2020, 1, "Første gang jeg prøvde, gikk jeg helt på trynet."),
    ("orkester", "Culture", 2004, 3, "Kritikerne skrev at vi hadde gått på trynet med stil."),
    ("fjellgarden", "Lifestyle", 2017, 4, "Første hausten gjekk eg på trynet i myra kvar einaste dag."),
    ("fjellgarden", "Lifestyle", 2017, 4, "No går eg berre på trynet til jul."),
    # Not a hit for the phrase, but the neighbours the other operators need.
    ("nordlys", "Nature", 2017, 4, "Laksefisket begynner når isen går."),
    ("nattskiftet", "Drama", 2019, 2, "Det er bare hunden til naboen."),
    ("kystvakt", "Documentary", 2016, 1, "To mann og en hund."),
    ("sisteferje", "Drama", 2023, 1, "Kanskje han glemte noe."),
    ("rekka", "Humour", 2011, 1, "Det har vært en lang sommer."),
    ("bordet", "Lifestyle", 2023, 2, "Man kan fryse alt unntatt en krangel."),
    ("fjellgarden", "Lifestyle", 2017, 4, "Hunden veit kvar sauene er før eg gjer det."),
]

# The mockup's own form table, which is what the real Ordbank must also give.
FORMS = {
    "gå": ["gå", "går", "gikk", "gått", "gående", "gjekk"],
    "trynet": ["tryne", "trynet", "tryner", "trynene"],
    "hund": ["hund", "hunden", "hunder", "hundene", "hundar"],
    "hunden": ["hund", "hunden", "hunder", "hundene", "hundar"],
    "naboen": ["nabo", "naboen", "naboer"],
    "sauene": ["sau", "sauen", "sauer", "sauene"],
}

NYNORSK_SHOWS = {"fjellgarden"}


@pytest.fixture
def engine(index_dir):
    writer = IndexWriter(index_dir)
    by_prog: dict[str, list] = {}
    for show, cat, year, episode, text in CORPUS:
        prog = f"{show}-{year}-{episode}"
        by_prog.setdefault(prog, []).append((show, cat, year, episode, text))
    for prog, lines in by_prog.items():
        docs = []
        for i, (show, cat, year, episode, text) in enumerate(lines):
            docs.append(
                S.LineDoc(
                    prog=prog, show=show, cat=cat, year=year,
                    ord=S.sort_ord(year, 6, 1, episode),
                    nn=show in NYNORSK_SHOWS, tr=False, expired=False,
                    ms=(i + 1) * 30_000, i=i, text=text,
                )
            )
        writer.replace_programme(prog, docs)
    writer.commit()
    return Engine(SearchIndex(index_dir))


def ctx(order=None, on=None, ignored_shows=()):
    order = order or CATS
    return Context(
        cat_order=list(order),
        cat_on=set(on if on is not None else order),
        ignored_shows=set(ignored_shows),
    )


def forms(words):
    return {w: FORMS.get(w, [w]) for w in words}


def run(engine, q, f=None, c=None, **kw):
    parsed = engine.parse(forms, q, kw.pop("off", None))
    return parsed, engine.search(parsed, f or Filters(), c or ctx(), **kw)


def test_criterion_5_fourteen_lines_in_ten_shows(engine):
    _, out = run(engine, "gå på trynet")
    assert out["total"] == 14
    assert out["shows"] == 10
    assert out["rows"][0].text == "Da får jeg gå på trynet, da."
    assert out["rows"][0].tier == 1


def test_criterion_5_order_is_tier_then_category(engine):
    _, out = run(engine, "gå på trynet")
    assert [r.show for r in out["rows"][:3]] == ["nattskiftet", "bjorn", "kvelden"]


def test_criterion_11_nattskiftet_has_three_more(engine):
    _, out = run(engine, "gå på trynet")
    first = next(r for r in out["rows"] if r.show == "nattskiftet")
    assert first.count == 4


def test_criterion_13_ignoring_kveldsrunden(engine):
    _, out = run(engine, "gå på trynet", c=ctx(ignored_shows={"kvelden"}))
    assert (out["total"], out["shows"]) == (13, 9)
    assert all(r.show != "kvelden" for r in out["rows"])


def test_criterion_34_news_first_in_results_order(engine):
    order = ["News"] + [c for c in CATS if c != "News"]
    _, out = run(engine, "gå på trynet", c=ctx(order))
    assert out["rows"][0].show == "kvelden"


def test_criterion_34_children_switched_off(engine):
    on = [c for c in CATS if c != "Children"]
    _, out = run(engine, "gå på trynet", c=ctx(CATS, on))
    assert all(r.show != "bjorn" for r in out["rows"])
    assert out["total"] == 13


def test_quotes_are_exact_only(engine):
    _, out = run(engine, '"gå på trynet"')
    assert out["total"] == 3
    assert {r.show for r in out["rows"]} == {"nattskiftet", "kvelden", "bjorn"}


def test_wildcard_counts_as_exact(engine):
    _, out = run(engine, "*fisk*")
    assert out["total"] == 1
    assert out["rows"][0].tier == 1
    assert "Laksefisket" in out["rows"][0].text


def test_exclusion_removes_every_form(engine):
    _, out = run(engine, "hund -naboen", group=False)
    texts = [r.text for r in out["rows"]]
    assert all("nabo" not in t.lower() for t in texts)
    assert any("To mann og en hund" in t for t in texts)


def test_either_side_of_a_pipe(engine):
    _, out = run(engine, "kanskje | sommer", group=False)
    assert {r.show for r in out["rows"]} == {"sisteferje", "rekka"}


def test_words_apart_rank_after_words_together(engine):
    _, out = run(engine, "gå trynet", group=False, limit=40)
    tiers = [r.tier for r in out["rows"]]
    assert tiers == sorted(tiers)


def test_dropping_a_form(engine):
    _, before = run(engine, "gå på trynet", group=False, limit=40)
    _, after = run(engine, "gå på trynet", off={"gikk"}, group=False, limit=40)
    # The four lines that reach the phrase only through `gikk`.
    assert before["total"] - after["total"] == 4
    assert all("gikk" not in r.text.lower() for r in after["rows"])


def test_years_histogram_ignores_the_year_filter(engine):
    _, out = run(engine, "gå på trynet", f=Filters(y=(2018, 2023)))
    assert out["total"] == 8
    assert sum(y["n"] for y in out["years"]) == 14


def test_criterion_14_no_hits_offers_only_what_would_work(engine):
    f = Filters(y=(2018, 2023))
    parsed = engine.parse(forms, "sauene")
    out = engine.search(parsed, f, ctx())
    assert out["total"] == 0
    ways = engine.suggestions(parsed, f, ctx())
    assert {"label": "Search all years", "key": "y", "n": 1} in ways
    assert all(w["n"] > 0 for w in ways)


def test_newest_ignores_category_order(engine):
    _, out = run(engine, "gå på trynet", sort="newest", group=False, limit=40)
    assert out["rows"][0].show == "kvelden"
    assert [r.ord for r in out["rows"]] == sorted((r.ord for r in out["rows"]), reverse=True)


def test_oldest_is_the_mirror(engine):
    _, out = run(engine, "gå på trynet", sort="oldest", group=False, limit=40)
    assert out["rows"][0].show == "orkester"


def test_shuffle_is_stable_for_a_seed_and_changes_with_it(engine):
    _, a = run(engine, "gå på trynet", sort="shuffle", group=False, limit=40)
    _, b = run(engine, "gå på trynet", sort="shuffle", group=False, limit=40)
    _, c = run(engine, "gå på trynet", c=ctx(), sort="shuffle", group=False, limit=40)
    assert [r.text for r in a["rows"]] == [r.text for r in b["rows"]]
    other = Context(cat_order=CATS, cat_on=set(CATS), shuffle_seed=9)
    parsed = engine.parse(forms, "gå på trynet")
    d = engine.search(parsed, Filters(), other, sort="shuffle", group=False, limit=40)
    assert [r.text for r in a["rows"]] != [r.text for r in d["rows"]]
    assert sorted(r.text for r in a["rows"]) == sorted(r.text for r in d["rows"])


def test_language_filter_uses_the_programme(engine):
    _, out = run(engine, "gå på trynet", f=Filters(lang="nn"), group=False, limit=40)
    assert {r.show for r in out["rows"]} == {"fjellgarden"}


def test_facet_counts_respect_the_other_filters(engine):
    parsed = engine.parse(forms, "gå på trynet")
    f = Filters(y=(2018, 2023))
    facets = engine.facets(parsed, f, ctx())
    by_cat = {c["k"]: c["n"] for c in facets["cat"]}
    # Every Drama hit happens to fall inside 2018-2023.
    assert by_cat["Drama"] == 5
    assert sum(by_cat.values()) == 8


def test_new_since_counts_only_fresh_lines(engine):
    parsed = engine.parse(forms, "gå på trynet")
    assert engine.new_since(parsed, Filters(), ctx(), 0) == 14
    assert engine.new_since(parsed, Filters(), ctx(), 2 ** 40) == 0


def test_a_query_of_only_noise_is_not_a_search(engine):
    parsed = engine.parse(forms, '   "   ')
    assert parsed.is_empty()
    out = engine.search(parsed, Filters(), ctx())
    assert out["total"] == 0 and out["rows"] == []


def test_the_three_tokenisers_split_a_line_in_the_same_place(index_dir):
    """The browser, this process and the index each tokenise, and a mark
    lands on the wrong word the moment two of them disagree. `²` and `½` are
    the ones that caught it: Rust's `is_alphanumeric` keeps them, JavaScript's
    `[\\p{L}\\d]` does not."""
    from subs.vtt import tokens as py_tokens

    line = "Det er 1½ time på 20 m² i kjelleren"
    writer = IndexWriter(index_dir)
    writer.replace_programme(
        "x-1-1",
        [S.LineDoc(prog="x-1-1", show="x", cat="Drama", year=2020, ord=S.sort_ord(2020, 1, 1, 1),
                   nn=False, tr=False, expired=False, ms=0, i=0, text=line)],
    )
    writer.commit()
    searcher = SearchIndex(index_dir).searcher()

    # What this process thinks the words are.
    assert py_tokens(line) == ["det", "er", "1", "time", "på", "20", "m", "i", "kjelleren"]
    # What the index thinks they are.
    for word in py_tokens(line):
        assert searcher.doc_freq(S.TEXT, word) == 1, word
    for stray in ("1½", "m²", "½", "²"):
        assert searcher.doc_freq(S.TEXT, stray) == 0, stray


def test_a_leading_wildcard_is_resolved_to_terms_not_rescanned(engine):
    """`*fisk*` has no prefix, so Tantivy walks the whole term dictionary for
    it — and "Best match" runs one query per tier and category plus the
    counts and aggregations, about fifty executions. Measured before the fix:
    1.22 s against 27 ms for every other query shape, on 1,441 lines. The
    wildcard is resolved to its terms ONCE per request instead.

    Asserted structurally rather than by a stopwatch: a timing test on a
    shared machine is a flaky test, but "the terms were resolved" is the
    property that makes it fast and it is exactly checkable.
    """
    parsed = engine.parse(forms, "*fisk*")
    term = parsed.groups[0].must[0].w[0]
    assert term.re is not None
    assert term.terms == ["laksefisket"]

    # Cached per (index generation, pattern), so typing it again is free.
    before = dict(engine._wildcards)
    engine.parse(forms, "*fisk*")
    assert engine._wildcards == before

    out = engine.search(parsed, Filters(), ctx())
    assert out["total"] == 1 and out["rows"][0].tier == 1


def test_a_wildcard_that_matches_nothing_is_an_empty_query(engine):
    parsed = engine.parse(forms, "*zzzz*")
    assert parsed.groups[0].must[0].w[0].terms == []
    assert engine.search(parsed, Filters(), ctx())["total"] == 0

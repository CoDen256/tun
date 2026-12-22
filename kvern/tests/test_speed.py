"""
Task 3.7 — the speed of a search on a corpus the size of the real one.

The spec's budget: "On the full corpus, the first results of a typical query
of one to four words SHALL be ready within 300 ms on the server."
`design.md` measured 1.5 million synthetic lines before the build; the real
NRK corpus is an estimated 20-30 times larger, so this generates THIRTY
MILLION and measures the same queries plus the two shapes that did not exist
when that table was written (a wildcard, and the facet counts).

MARKED SLOW, and run by hand: generating and indexing 30 M lines takes
minutes and some gigabytes. `bin/test`-style quick runs skip it.

    cd kvern && PYTHONPATH=. python -m pytest tests/test_speed.py -m slow -s
    KVERN_SPEED_LINES=3000000 ... (a smaller run, honestly labelled)

THE CORPUS IS BUILT FROM THE REAL ONE. Words are sampled from the fixture's
own 1,441 subtitle lines, so the term-frequency distribution is a real
Norwegian one rather than a uniform draw — which is the whole of what makes
"a common word" expensive. A uniform corpus would make every query look
fast and prove nothing.
"""

from __future__ import annotations

import json
import os
import random
import statistics
import time

import pytest

from search import schema as S
from search.engine import Context, Engine, Filters
from search.index_store import IndexWriter, SearchIndex
from tests.standin import FIXTURE_PATH

pytestmark = pytest.mark.slow

LINES = int(os.environ.get("KVERN_SPEED_LINES", 30_000_000))
CATS = ["Drama", "Humour", "Entertainment", "Documentary", "Lifestyle",
        "Nature", "Culture", "Sport", "Children", "News"]
#: One show per ~6,000 lines, which is roughly NRK's own shape: about 12,000
#: titles over an estimated 30 M lines.
SHOWS = max(200, LINES // 6_000)
YEARS = list(range(1998, 2027))
BUDGET_MS = 300

FORMS = {
    "gå": ["gå", "går", "gikk", "gått", "gjekk"],
    "hjem": ["hjem", "heim"],
    "det": ["det"],
    "er": ["er", "var", "vere", "vore", "være"],
    "en": ["en", "ein", "ei", "et"],
}


def _vocabulary():
    data = json.loads(open(FIXTURE_PATH, encoding="utf-8").read())
    words = []
    for episode in data["episodes"]:
        for line in episode["lines"]:
            words.extend(w.lower() for w in line["t"].split() if w.strip(".,!?-"))
    return [w.strip(".,!?:;\"'-") for w in words if w.strip(".,!?:;\"'-")]


def _build(path, total: int):
    """One writer, committing every 250,000 lines — large enough that the
    commit is not the cost, small enough that a failure does not lose the
    whole run."""
    words = _vocabulary()
    rnd = random.Random(20261222)
    writer = IndexWriter(path)
    started = time.time()
    batch = 0
    for i in range(total):
        length = rnd.randint(4, 14)
        text = " ".join(rnd.choice(words) for _ in range(length))
        show = f"show{rnd.randrange(SHOWS)}"
        year = rnd.choice(YEARS)
        doc = S.LineDoc(
            prog=f"{show}-{i // 40}", show=show, cat=rnd.choice(CATS), year=year,
            ord=S.sort_ord(year, rnd.randint(1, 12), rnd.randint(1, 28), i % 40),
            nn=rnd.random() < 0.08, tr=rnd.random() < 0.05, expired=rnd.random() < 0.1,
            ms=(i % 40) * 30_000, i=i % 40, text=text,
        )
        writer.writer.add_document(S.to_document(doc, 1_700_000_000))
        batch += 1
        if batch >= 250_000:
            writer.commit()
            batch = 0
            print(f"  …{i + 1:,} lines, {time.time() - started:.0f}s", flush=True)
    writer.commit()
    writer.close()
    return time.time() - started


def _time(fn, repeats=5):
    """The MEDIAN of several runs, and the worst one reported beside it. A
    single timing on a shared machine measures the machine."""
    taken = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        taken.append((time.perf_counter() - start) * 1000)
    return statistics.median(taken), max(taken)


def test_the_first_page_is_ready_within_the_budget(tmp_path):
    path = tmp_path / "index"
    print(f"\nbuilding {LINES:,} lines in {path}", flush=True)
    build_seconds = _build(path, LINES)
    store = SearchIndex(path)
    engine = Engine(store)
    searcher = store.searcher()
    print(f"built in {build_seconds / 60:.1f} min, {searcher.num_docs:,} documents", flush=True)

    ctx = Context(cat_order=CATS, cat_on=set(CATS))
    forms = lambda ws: {w: FORMS.get(w, [w]) for w in ws}

    measured = []
    worst_rows = 0.0
    for label, query, years in [
        ("det (a very common word)", "det", None),
        ("gå, all forms", "gå", None),
        ("det er en, all forms", "det er en", None),
        ("gikk hjem, all forms", "gikk hjem", None),
        ("*fisk* (a leading wildcard)", "*fisk*", None),
        ("det, within six years", "det", (2018, 2023)),
    ]:
        f = Filters(y=years)
        rows_ms, _ = _time(lambda q=query, f=f: engine.search(
            engine.parse(forms, q), f, ctx, limit=40, with_counts=False))
        counts_ms, counts = _time(lambda q=query, f=f: engine.counts(engine.parse(forms, q), f, ctx))
        facets_ms, _ = _time(lambda q=query, f=f: engine.facets(engine.parse(forms, q), f, ctx))
        worst_rows = max(worst_rows, rows_ms)
        measured.append((label, counts["total"], rows_ms, counts_ms, facets_ms))

    print(f"\n{'query':<34}{'hits':>13}{'rows':>9}{'counts':>9}{'facets':>9}")
    for label, total, rows_ms, counts_ms, facets_ms in measured:
        print(f"{label:<34}{total:>13,}{rows_ms:>7.0f}ms{counts_ms:>7.0f}ms{facets_ms:>7.0f}ms")

    # THE SPEC'S BUDGET IS ABOUT THE RESULTS. "the first results of a typical
    # query of one to four words SHALL be ready within 300 ms on the server"
    # — the counts beside them are design.md's own "results are shown first
    # and counts follow", and the page fills them in when they land. They are
    # printed above so a regression in either is visible, but only the rows
    # are a promise.
    assert worst_rows < BUDGET_MS, (
        f"the slowest first page took {worst_rows:.0f} ms, past the spec's {BUDGET_MS} ms budget"
    )

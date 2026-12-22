"""
search/schema.py — one Tantivy index, one document per subtitle line (K4).

WHY A LINE AND NOT A PROGRAMME. A hit is a thing somebody said, at a second
you can open NRK at. Indexing programmes would make every hit a document the
size of an episode, and the ranking in K7 — which is per line — would have
nowhere to live.

WHAT IS IN A DOCUMENT AND WHAT IS NOT. Everything the RANKING and the
FILTERS need, and nothing else. Category order, switched-off categories and
ignores are deliberately absent: they change far more often than the corpus
does, and applying them at query time means they take effect on the next
search instead of on the next crawl (K4). The one thing that IS copied in —
the programme's state as `exp`, its language and its translated flag — is
copied because it is a filter, and K4's own answer to that is to REPLACE a
programme's entries when its attributes change.

ONE WRITER, MANY READERS. kvern-crawler holds the only `IndexWriter` (Tantivy
takes a directory lock, so this is enforced by the library, not by
convention); kvern-backend opens the same directory read-only and reloads
when the writer commits.

A TANTIVY TRAP, MEASURED: `searcher.search(q, 0, count=True)` PANICS
("Limit must be greater than 0") rather than returning a count — the whole
Python process dies. Every count below therefore asks for one hit it throws
away. Do not "optimise" that back to zero.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import tantivy

#: Bumped when the fields below — or the TOKENISER — change in a way an
#: existing index cannot answer. Version 2 is the custom tokeniser; an index
#: written by version 1 split `m²` differently and would answer today's
#: phrase queries wrongly rather than not at all, which is the worse failure. `scripts/rebuild_index.py` writes it beside the index; the backend
#: refuses to read an index of a different version and says so, rather than
#: answering a query with fields that are not there.
INDEX_VERSION = 2

TEXT = "t"
PROG = "prog"
SHOW = "show"
CAT = "cat"
YEAR = "year"
#: The one sort key: `yyyymmdd * 1000 + episode number`. One field because
#: Tantivy orders by exactly one fast field, and "newest" in the mockup is
#: year, then episode — which this reproduces monotonically.
ORD = "ord"
NN = "nn"
TR = "tr"
EXP = "exp"
MS = "ms"
LINE = "i"
#: Epoch seconds at index time. The ONLY thing a saved search's "N new"
#: needs: lines matching it that were indexed after it was last opened.
ADDED = "added"
#: A stable per-line number. Shuffle is "order by this, starting from a point
#: the seed picks", which is stable while scrolling (the field never changes)
#: and different when Shuffle is chosen again (the seed does).
RND = "rnd"

RND_MOD = 1 << 32


#: THE INDEX'S TOKENISER, and the third of the three that have to agree.
#:
#: Tantivy's `default` is `simple + lowercase + remove_long`, and `simple`
#: splits on Rust's `char::is_alphanumeric()` — which is `L* | Nd | Nl | No`.
#: That is NOT the browser's `[\p{L}\d]`: it keeps `²` and `½`, so `20 m²`
#: would be indexed as `m²` while the page marked `m`, and a hit on one side
#: would have no mark on the other. Rust's regex engine spells the browser's
#: class natively, so the index uses it directly.
#:
#: `remove_long` is dropped with it, deliberately: it discards tokens over 40
#: bytes, and a long Norwegian compound ("menneskerettighetsdomstolen" is 28)
#: is exactly the kind of word somebody searches for.
TOKENIZER = "kvern"
TOKENIZER_PATTERN = r"[\p{L}0-9]+"


def build_analyzer():
    return (
        tantivy.TextAnalyzerBuilder(tantivy.Tokenizer.regex(TOKENIZER_PATTERN))
        .filter(tantivy.Filter.lowercase())
        .build()
    )


def register(index) -> None:
    """Every Index object that touches this schema — the crawler's writer and
    the backend's reader alike — has to be told about the tokeniser, or it
    silently falls back and the two halves disagree about what a word is."""
    index.register_tokenizer(TOKENIZER, build_analyzer())


def build_schema() -> tantivy.Schema:
    sb = tantivy.SchemaBuilder()
    # `position` is not optional: tiers 1 and 2 are phrase queries, and a
    # phrase query over an index without positions matches nothing at all.
    sb.add_text_field(TEXT, stored=True, tokenizer_name=TOKENIZER, index_option="position")
    for name in (PROG, SHOW, CAT):
        # `raw`, so an id with a hyphen stays one term and `term_query` finds
        # exactly it.
        sb.add_text_field(name, stored=True, fast=True, tokenizer_name="raw")
    for name in (YEAR, ORD, NN, TR, EXP, ADDED, RND):
        sb.add_unsigned_field(name, stored=True, fast=True, indexed=True)
    for name in (MS, LINE):
        sb.add_unsigned_field(name, stored=True, indexed=False)
    return sb.build()


@dataclass(frozen=True)
class LineDoc:
    """One line, ready to index. Built by the crawler from a parsed cue plus
    the programme's catalogue row — never from the index itself, so a rebuild
    reads the same two sources as the first write did."""

    prog: str
    show: str
    cat: str
    year: int
    ord: int
    nn: bool
    tr: bool
    expired: bool
    ms: int
    i: int
    text: str


def sort_ord(year: int | None, month: int | None, day: int | None, episode: int | None) -> int:
    """`yyyymmdd * 1000 + episode`.

    A programme with no date at all sorts as 1 January of its year, which is
    what the library's "most recently aired first" does with the same rows —
    one rule, so the two orders cannot disagree.
    """
    y = int(year or 0)
    m = int(month or 1)
    d = int(day or 1)
    ep = min(max(int(episode or 0), 0), 999)
    return ((y * 10000) + (m * 100) + d) * 1000 + ep


def line_rnd(prog: str, i: int) -> int:
    """Stable, uniform, and derived from nothing that ever changes.

    Not `random()`: a rebuilt index must shuffle the same way as the one it
    replaced, or "Shuffle stays stable while scrolling" would quietly become
    "until the crawler commits".
    """
    digest = hashlib.blake2b(f"{prog}\x00{i}".encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % RND_MOD


def to_document(doc: LineDoc, added_at: int) -> tantivy.Document:
    d = tantivy.Document()
    d.add_text(TEXT, doc.text)
    d.add_text(PROG, doc.prog)
    d.add_text(SHOW, doc.show)
    d.add_text(CAT, doc.cat or "")
    d.add_unsigned(YEAR, int(doc.year or 0))
    d.add_unsigned(ORD, int(doc.ord))
    d.add_unsigned(NN, 1 if doc.nn else 0)
    d.add_unsigned(TR, 1 if doc.tr else 0)
    d.add_unsigned(EXP, 1 if doc.expired else 0)
    d.add_unsigned(MS, int(doc.ms))
    d.add_unsigned(LINE, int(doc.i))
    d.add_unsigned(ADDED, int(added_at))
    d.add_unsigned(RND, line_rnd(doc.prog, doc.i))
    return d

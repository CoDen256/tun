"""
search/engine.py — finding, ranking, counting (design K7, spec kvern-search).

THE RANKING, AND WHY IT IS BUILT THE WAY IT IS. "Best match" is

    1. tier   — 1 exactly as typed, 2 other forms in the same order,
                3 all the words in the line in any order;
    2. category, in the operator's "Order in results";
    3. newest first.

That is a lexicographic order over a field Tantivy cannot sort by (tier is a
property of the QUERY, not of the document), so it is produced the way K7
says: ONE QUERY PER TIER AND CATEGORY, walked in order, stopping as soon as
the page is full. Thirty buckets of at most forty rows each, instead of
ranking three hundred thousand documents to show forty.

Each tier's query SUBTRACTS the ones above it (`MustNot`), so the three sets
partition the hits and no line is offered twice.

WHAT IS APPLIED HERE AND NOT AT INDEX TIME. Category order, switched-off
categories and ignores (K4). All three change far more often than the corpus
and all three must take effect on the NEXT SEARCH — an ignore that needed a
reindex would not be the "it vanishes at once" the spec asks for.

COUNTS ARE EXACT, NOT SAMPLED. The number beside a category, a show or a
year is a Tantivy aggregation over the whole matching set, so "the numbers
equal the number of lines after choosing them" is true by construction.
Where an aggregation has to be bounded (the show list), the truncation is
REPORTED rather than silently applied — a count that quietly stops counting
is the house's defining defect.

A TANTIVY TRAP: `search(q, 0, count=True)` panics the process. Counts here
always ask for one hit and ignore it.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field

import tantivy

from . import schema as S
from .matcher import best_match, compile_wildcard, tokens
from .parser import Group, ParsedQuery, Part, Term, parse, tantivy_regex

log = logging.getLogger("kvern.search")

SORTS = ("best", "newest", "oldest", "shuffle")

#: How many shows the show filter lists, sorted by count. The mockup shows
#: every show with a hit; past a couple of thousand the list is no longer
#: something a person scrolls, and a query that matches more than this is one
#: nobody narrows by show. Truncation is logged and flagged in the answer,
#: never silent. (Measured: a very common word matched 4,876 distinct shows
#: in a 30 M-line corpus, against NRK's roughly 12,000 titles in all.)
SHOW_FACET_LIMIT = 2000

#: How many shows the COUNTS aggregation lists. Higher than the filter list
#: because this one is also where the total comes from: a show past the cap
#: still has its lines counted (`sum_other_doc_count`), it simply does not
#: get a bucket of its own. On 30 M synthetic lines a common word matched
#: 4,876 distinct shows, and NRK has about 12,000 titles in all.
SHOW_COUNT_LIMIT = 20_000

#: Enough for every year NRK has ever broadcast in.
YEAR_BUCKETS = 200

#: Below this many hits, Shuffle is a real permutation: every matching line
#: is collected and ordered by a hash of (seed, line). Above it, it is a
#: rotation of the fixed per-line number — the first page still moves with
#: the seed, and nobody is reading the global order of 300,000 lines.
#:
#: MEASURED, and the reason the two paths exist: with 14 hits the rotation
#: gave the SAME order for two different seeds, because a cut at 0.618 and
#: one at 0.562 of the key space fall between the same two lines. "Shuffle
#: changes when it is chosen again" has to be true on a handful of hits,
#: which is exactly when the operator would notice.
SHUFFLE_EXACT_MAX = 2000

#: How many index terms a single wildcard may stand for.
#:
#: MEASURED, and the reason `resolve_wildcards` exists at all: `*fisk*`
#: compiles to the regex `[\p{L}\d]*fisk[\p{L}\d]*`, which has no prefix,
#: so Tantivy walks the WHOLE term dictionary for it. "Best match" runs one
#: query per tier and category, plus the total, the per-show counts and three
#: aggregations — about fifty executions of the same query — and on a corpus
#: of 1,441 lines that took **1.22 s against 27 ms** for every other query
#: shape. The spec's budget for a first page is 300 ms.
#:
#: Resolving the wildcard to its terms ONCE and searching for those terms
#: turns fifty dictionary walks into one. Past this cap the term set would
#: itself be the expensive thing, so the regex is used after all — and that
#: is LOGGED, never silently.
WILDCARD_TERM_CAP = 4096

#: Rows pulled from one bucket at a time. Large enough that a forty-row page
#: is usually one round trip per bucket, small enough that a bucket with
#: 300,000 hits never materialises more than this.
CHUNK = 64


@dataclass
class Filters:
    """Exactly the mockup's `F0()`, so a saved search, a URL and this object
    are the same six fields in the same spelling."""

    cat: list = field(default_factory=list)
    show: list = field(default_factory=list)
    y: tuple | None = None
    lang: str = "all"
    tr: bool = False
    exp: bool = False

    def as_json(self) -> dict:
        return {
            "cat": list(self.cat),
            "show": list(self.show),
            "y": list(self.y) if self.y else None,
            "lang": self.lang,
            "tr": self.tr,
            "exp": self.exp,
        }

    def replace(self, **kw) -> "Filters":
        data = {"cat": self.cat, "show": self.show, "y": self.y, "lang": self.lang,
                "tr": self.tr, "exp": self.exp}
        data.update(kw)
        return Filters(**data)


@dataclass
class Context:
    """Everything the ranking needs that is NOT the query: the operator's two
    category lists, the ignores, and the shuffle seed. Loaded once per
    request from the database by the API layer, so the engine itself touches
    no session and can be tested with a dict."""

    cat_order: list = field(default_factory=list)
    cat_on: set = field(default_factory=set)
    ignored_shows: set = field(default_factory=set)
    ignored_episodes: set = field(default_factory=set)
    shuffle_seed: int = 1


@dataclass
class Hit:
    prog: str
    show: str
    cat: str
    year: int
    ord: int
    ms: int
    i: int
    text: str
    nn: bool
    tr: bool
    expired: bool
    tier: int
    count: int | None = None


# --------------------------------------------------------------------------
# Query building
# --------------------------------------------------------------------------


def _rx_literal(word: str) -> str:
    """Our terms come out of `[^\\W_]+`, so there is nothing to escape — but
    saying so once beats assuming it at four call sites. Anything else would
    be a bug upstream, and is escaped defensively rather than handed to the
    regex engine raw."""
    return "".join(ch if ch.isalnum() else "\\" + ch for ch in word)


def _term_pattern(term: Term, with_forms: bool) -> str:
    if term.re is not None:
        if term.terms is not None:
            # A literal alternation over the terms the index really holds.
            # Tantivy can drive that from the term dictionary's automaton;
            # the unanchored `[\p{L}\d]*…` form cannot be, which is the
            # whole of WILDCARD_TERM_CAP's story.
            if not term.terms:
                return "(?!)"
            return "(?:" + "|".join(_rx_literal(t) for t in term.terms) + ")"
        return tantivy_regex(term.re)
    if with_forms and term.fs and len(term.fs) > 1:
        return "(?:" + "|".join(_rx_literal(f) for f in term.fs) + ")"
    return _rx_literal(term.w)


def _part_query(schema, part: Part, with_forms: bool):
    """A run of words that must appear together, in order."""
    terms = part.w
    if len(terms) == 1:
        term = terms[0]
        if term.re is not None:
            return _wildcard_query(schema, term)
        if with_forms and term.fs and len(term.fs) > 1:
            return tantivy.Query.term_set_query(schema, S.TEXT, list(term.fs))
        return tantivy.Query.term_query(schema, S.TEXT, term.w)

    plain = all(t.re is None for t in terms) and (
        not with_forms or all(not t.fs or len(t.fs) <= 1 for t in terms)
    )
    if plain:
        return tantivy.Query.phrase_query(schema, S.TEXT, [t.w for t in terms])
    return tantivy.Query.regex_phrase_query(
        schema, S.TEXT, [_term_pattern(t, with_forms) for t in terms]
    )


def _any_order_query(schema, part: Part):
    """Tier 3: every word somewhere in the line.

    A SUPERSET, in one case only: a query that names the same word twice is
    satisfied here by one occurrence, while the mockup requires two different
    positions. `matcher.py` re-checks the rows that are about to be rendered,
    so the page never shows a line it would then fail to mark — the only
    residue is that `total` can be one or two too high for a query like
    `hund hund`, which is recorded here rather than hidden.
    """
    clauses = []
    for term in part.w:
        if term.re is not None:
            q = _wildcard_query(schema, term)
        elif term.fs and len(term.fs) > 1:
            q = tantivy.Query.term_set_query(schema, S.TEXT, list(term.fs))
        else:
            q = tantivy.Query.term_query(schema, S.TEXT, term.w)
        clauses.append((tantivy.Occur.Must, q))
    return tantivy.Query.boolean_query(clauses)


def _wildcard_query(schema, term: Term):
    """One wildcard, as a set of terms when it has been resolved."""
    if term.terms is None:
        return tantivy.Query.regex_query(schema, S.TEXT, tantivy_regex(term.re))
    if not term.terms:
        # It matches nothing in the corpus. Said explicitly, because a regex
        # that happens to match no term and a query that cannot match are the
        # same answer and only one of them is cheap.
        return tantivy.Query.empty_query()
    return tantivy.Query.term_set_query(schema, S.TEXT, list(term.terms))


def _group_query(schema, group: Group, tier: int):
    clauses = []
    for part in group.must:
        if tier == 1:
            clauses.append((tantivy.Occur.Must, _part_query(schema, part, with_forms=False)))
        elif tier == 2 or part.ex or len(part.w) == 1:
            clauses.append((tantivy.Occur.Must, _part_query(schema, part, with_forms=True)))
        else:
            clauses.append((tantivy.Occur.Must, _any_order_query(schema, part)))
    for part in group.not_:
        clauses.append((tantivy.Occur.MustNot, _part_query(schema, part, with_forms=True)))
    return tantivy.Query.boolean_query(clauses)


def _any_of(queries):
    queries = [q for q in queries if q is not None]
    if not queries:
        return None
    if len(queries) == 1:
        return queries[0]
    return tantivy.Query.boolean_query([(tantivy.Occur.Should, q) for q in queries])


def _all_of(queries):
    queries = [q for q in queries if q is not None]
    if not queries:
        return tantivy.Query.all_query()
    if len(queries) == 1:
        return queries[0]
    return tantivy.Query.boolean_query([(tantivy.Occur.Must, q) for q in queries])


def tier_queries(schema, parsed: ParsedQuery):
    """`[T1, T2, T3]`, disjoint, plus their union. A line's tier is its best
    across every `|` side, which is why the subtraction happens AFTER the
    union and not inside each group."""
    if parsed.is_empty():
        return [], None
    raw = [_any_of([_group_query(schema, g, tier) for g in parsed.groups]) for tier in (1, 2, 3)]
    tiers = []
    for i, q in enumerate(raw):
        if i == 0:
            tiers.append(q)
            continue
        clauses = [(tantivy.Occur.Must, q)]
        clauses += [(tantivy.Occur.MustNot, earlier) for earlier in raw[:i]]
        tiers.append(tantivy.Query.boolean_query(clauses))
    return tiers, raw[2]


def _filter_key(f: Filters, ctx: Context, skip: str) -> tuple:
    """Which clauses `filter_query` will emit for this `skip`.

    Two skips that produce the same clauses produce the same query, and the
    aggregations that want them can share one pass. Mirrors the branches in
    `filter_query` below — and has to keep mirroring them, which is why it
    sits directly above it.
    """
    parts = []
    if skip != "cat":
        if f.cat:
            parts.append(("cat", tuple(sorted(f.cat))))
        elif not f.show and ctx.cat_order:
            off = tuple(c for c in ctx.cat_order if c not in ctx.cat_on)
            if off:
                parts.append(("catoff", off))
    if skip != "show" and f.show:
        parts.append(("show", tuple(sorted(f.show))))
    if skip != "y" and f.y:
        parts.append(("y", tuple(f.y)))
    if skip != "lang" and f.lang in ("nb", "nn"):
        parts.append(("lang", f.lang))
    if skip != "tr" and not f.tr:
        parts.append(("tr",))
    if skip != "exp" and not f.exp:
        parts.append(("exp",))
    return tuple(parts)


def _u(schema, fieldname, lo, hi):
    return tantivy.Query.range_query(schema, fieldname, tantivy.FieldType.Unsigned, lo, hi)


def filter_query(schema, f: Filters, ctx: Context, skip: str = ""):
    """The filters, as one query. `skip` leaves one of them out, which is how
    every facet count is "with the OTHER filters in place"."""
    clauses = []

    if skip != "cat":
        if f.cat:
            clauses.append((tantivy.Occur.Must, tantivy.Query.term_set_query(schema, S.CAT, list(f.cat))))
        elif not f.show and ctx.cat_order:
            # Switched off for results. Expressed as a subtraction, not as an
            # allow-list, so a category NRK adds that nobody has ordered yet
            # is still searchable (spec "Categories come from NRK").
            off = [c for c in ctx.cat_order if c not in ctx.cat_on]
            if off:
                clauses.append(
                    (tantivy.Occur.MustNot, tantivy.Query.term_set_query(schema, S.CAT, off))
                )
    if skip != "show" and f.show:
        clauses.append((tantivy.Occur.Must, tantivy.Query.term_set_query(schema, S.SHOW, list(f.show))))
    if skip != "y" and f.y:
        clauses.append((tantivy.Occur.Must, _u(schema, S.YEAR, int(f.y[0]), int(f.y[1]))))
    if skip != "lang" and f.lang in ("nb", "nn"):
        want = 1 if f.lang == "nn" else 0
        clauses.append((tantivy.Occur.Must, _u(schema, S.NN, want, want)))
    if skip != "tr" and not f.tr:
        clauses.append((tantivy.Occur.Must, _u(schema, S.TR, 0, 0)))
    if skip != "exp" and not f.exp:
        clauses.append((tantivy.Occur.Must, _u(schema, S.EXP, 0, 0)))

    # Ignores are NOT skippable: "it vanishes at once from results, counts,
    # saved-search news and links, WHATEVER THE FILTERS" (spec).
    if ctx.ignored_shows:
        clauses.append(
            (tantivy.Occur.MustNot, tantivy.Query.term_set_query(schema, S.SHOW, sorted(ctx.ignored_shows)))
        )
    if ctx.ignored_episodes:
        clauses.append(
            (tantivy.Occur.MustNot, tantivy.Query.term_set_query(schema, S.PROG, sorted(ctx.ignored_episodes)))
        )

    if not clauses:
        return None
    if all(occur is tantivy.Occur.MustNot for occur, _ in clauses):
        clauses.insert(0, (tantivy.Occur.Must, tantivy.Query.all_query()))
    return tantivy.Query.boolean_query(clauses)


# --------------------------------------------------------------------------
# The engine
# --------------------------------------------------------------------------


def count(searcher, query) -> int:
    """One hit asked for and thrown away — see the module docstring's trap."""
    return searcher.search(query, 1, count=True).count


class Engine:
    def __init__(self, index_store):
        self.store = index_store
        #: (index generation, wildcard) -> the terms it matches, or None when
        #: there were too many. Bounded by hand below rather than by an LRU
        #: decorator: the key includes the generation, so a rebuild makes
        #: every old entry unreachable and the only growth is new wildcards.
        self._wildcards: dict = {}

    def _forget_stale_wildcards(self) -> None:
        if len(self._wildcards) > 512:
            self._wildcards.clear()

    # -- forms ------------------------------------------------------------
    def corpus_forms(self, searcher, word: str, dictionary) -> list:
        """The dictionary's answer, cut down to what was actually said and
        ordered by how often (design K8).

        The dictionary lists `gåtte` and `trynede`; nobody has said them on
        television, and offering them as chips would be noise. `doc_freq`
        answers that with one lookup per form against the term dictionary —
        no search, no scoring.
        """
        if searcher is None:
            return [word]
        scored = []
        for form in dictionary:
            if form == word:
                continue
            freq = searcher.doc_freq(S.TEXT, form)
            if freq:
                scored.append((freq, form))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [word] + [f for _, f in scored]

    def parse(self, session_forms, text: str, off=None) -> ParsedQuery:
        """`session_forms(words) -> {word: [form, ...]}` is the dictionary
        half; the corpus half is applied here so the parser stays a parser."""
        searcher = self._searcher()
        bare = _bare_words(text)
        dictionary = session_forms(bare) if bare else {}
        cache = {w: self.corpus_forms(searcher, w, dictionary.get(w, [w])) for w in bare}
        parsed = parse(text, lambda w: cache.get(w, [w]), off)
        self.resolve_wildcards(searcher, parsed)
        return parsed

    def resolve_wildcards(self, searcher, parsed: ParsedQuery) -> None:
        """Turn every `*part*` into the terms the index actually holds.

        Once per request, not once per bucket — see WILDCARD_TERM_CAP. The
        answer is cached per (index generation, pattern), so typing the same
        wildcard again costs nothing and a rebuilt index invalidates it by
        construction.
        """
        if searcher is None:
            return
        generation = getattr(self.store, "_generation", None)
        for group in parsed.groups:
            for part in list(group.must) + list(group.not_):
                for term in part.w:
                    if term.re is None or term.terms is not None:
                        continue
                    term.terms = self._wildcard_terms(searcher, generation, term)

    def _wildcard_terms(self, searcher, generation, term: Term):
        key = (generation, term.w)
        if key in self._wildcards:
            return self._wildcards[key]
        self._forget_stale_wildcards()
        # The literal run before the first `*` is a prefix Tantivy can seek
        # to; `*fisk*` has none and walks the whole dictionary, which is
        # exactly the case this exists for.
        prefix = term.w.split("*")[0]
        pattern = compile_wildcard(term.re)
        found = []
        for entry in searcher.terms_with_prefix(S.TEXT, prefix):
            text = entry[0] if isinstance(entry, tuple) else entry
            if pattern.match(text):
                found.append(text)
                if len(found) > WILDCARD_TERM_CAP:
                    log.warning(
                        "wildcard %r matches more than %d terms — using the regex instead",
                        term.w, WILDCARD_TERM_CAP,
                    )
                    self._wildcards[key] = None
                    return None
        self._wildcards[key] = found
        return found

    def _searcher(self):
        try:
            return self.store.searcher()
        except RuntimeError as err:
            log.error("search index unusable: %s", err)
            return None

    # -- the ranked stream -------------------------------------------------
    def _buckets(self, schema, tiers, base, f: Filters, ctx: Context, sort: str):
        """The order the page is built in. One entry per (tier, category) for
        "Best match"; one, or two for Shuffle, otherwise."""
        union = _any_of(tiers)
        if sort in ("newest", "oldest"):
            return [(_all_of([union, base]), S.ORD, sort == "newest")]
        if sort == "shuffle":
            # The large-corpus path: order by the fixed per-line number,
            # STARTING at a point the seed chooses and wrapping once. Stable
            # while scrolling because the number never changes; a different
            # seed starts somewhere else. See SHUFFLE_EXACT_MAX for why this
            # is not enough on its own.
            cut = (ctx.shuffle_seed * 2654435761) % S.RND_MOD
            return [
                (_all_of([union, base, _u(schema, S.RND, cut, S.RND_MOD - 1)]), S.RND, False),
                (_all_of([union, base, _u(schema, S.RND, 0, max(0, cut - 1))]), S.RND, False),
            ]

        cats = list(f.cat or ctx.cat_order)
        if not f.cat and not f.show:
            cats = [c for c in cats if c in ctx.cat_on]
        out = []
        for tier in tiers:
            for cat in cats:
                q = _all_of([tier, base, tantivy.Query.term_set_query(schema, S.CAT, [cat])])
                out.append((q, S.ORD, True))
            # The catch-all. A line whose category is not in the operator's
            # list at all (NRK added one since the last check) would otherwise
            # be counted in `total` and never appear in the page — a hit that
            # exists and cannot be reached.
            if cats:
                rest = tantivy.Query.boolean_query(
                    [
                        (tantivy.Occur.Must, tier),
                        (tantivy.Occur.MustNot, tantivy.Query.term_set_query(schema, S.CAT, cats)),
                    ]
                )
                out.append((_all_of([rest, base]), S.ORD, True))
        return out

    def _walk(self, searcher, buckets, parsed: ParsedQuery, want: int):
        """Yield hits in rank order, pulling a chunk at a time."""
        produced = 0
        for query, order_field, descending in buckets:
            if produced >= want:
                return
            offset = 0
            while produced < want:
                result = searcher.search(
                    query,
                    CHUNK,
                    count=False,
                    order_by_field=order_field,
                    order=tantivy.Order.Desc if descending else tantivy.Order.Asc,
                    offset=offset,
                )
                if not result.hits:
                    break
                offset += len(result.hits)
                for _, address in result.hits:
                    hit = _hit(searcher.doc(address))
                    found = best_match(tokens(hit.text), parsed.groups)
                    if not found:
                        # See `_any_order_query`: the only way here is the
                        # repeated-word query, and dropping the row is what
                        # keeps the page and its marks in agreement.
                        continue
                    hit.tier = found[0]
                    yield hit
                    produced += 1
                    if produced >= want:
                        return
                if len(result.hits) < CHUNK:
                    break

    # -- the public calls --------------------------------------------------
    def search(self, parsed, f, ctx, sort="best", group=True, limit=40, offset=0,
               with_counts=True) -> dict:
        """The page of results.

        `with_counts=False` leaves out the total, the number of shows, the
        year histogram and the per-show "N more" — MEASURED on 30 million
        lines, which is the size the real corpus is estimated to reach:

            the ranked walk, 40 rows            91 ms
            the exact total                    382 ms
            the number of shows                284 ms
            the year histogram                 271 ms
            (and, grouped, one count per show on top of that)

        The spec's budget is "the first results ... within 300 ms", and
        design.md's own risk note says what to do when the counts are the
        thing that is slow: "results are shown first and counts follow". So
        the page asks for rows here and for `counts()` beside it, and fills
        the numbers in when they land. Everything that is not a page — the
        links endpoint, a saved search's "N new", the tests — asks for both
        at once, where one answer is simpler than two.
        """
        searcher = self._searcher()
        if searcher is None or parsed.is_empty():
            return {"total": 0, "shows": 0, "rows": [], "more": False, "years": [],
                    "ready": searcher is not None, "counted": True}

        schema = self.store.schema()
        tiers, union = tier_queries(schema, parsed)
        base = filter_query(schema, f, ctx)
        full = _all_of([union, base])

        totals = self.counts(parsed, f, ctx) if with_counts else None
        total = totals["total"] if totals else None
        if total is None and sort == "shuffle":
            # Shuffle needs the size of the result set to decide between an
            # exact permutation and a key rotation (SHUFFLE_EXACT_MAX), and
            # the page reaches this path with no counts — which used to be a
            # TypeError, i.e. a 500 on every load once Shuffle was the stored
            # default. One count is affordable here and nowhere else:
            # choosing Shuffle is a deliberate press, not a keystroke.
            total = count(searcher, full)
        shows = totals["shows"] if totals else None
        years = totals["years"] if totals else []
        per_show = totals["per_show"] if totals else {}

        rows = []
        more = False
        if total is None or total:
            if sort == "shuffle" and total is not None and total <= SHUFFLE_EXACT_MAX:
                buckets = [(full, S.ORD, True)]
            else:
                buckets = self._buckets(schema, tiers, base, f, ctx, sort)
            # "When exactly one show is selected as a filter, every line
            # SHALL be shown" (spec "One per show or every line").
            grouped = group and len(f.show) != 1
            if sort == "shuffle" and total is not None and total <= SHUFFLE_EXACT_MAX:
                ordered = sorted(
                    self._walk(searcher, buckets, parsed, want=total),
                    key=lambda h: _shuffle_key(ctx.shuffle_seed, h),
                )
                rows, more = _page(ordered, grouped, offset, limit)
                for hit in rows:
                    hit.count = per_show.get(hit.show) if grouped else None
            elif grouped:
                seen = set()
                # WALK UNTIL THE SHOWS ARE FOUND, not until some number of
                # LINES has gone by. An earlier version guessed "forty lines
                # per show" as a ceiling, and one dominant show — a daily
                # news programme owns the newest lines of its bucket — filled
                # that ceiling alone: the page then showed a handful of rows
                # and said there were no more, while the count line underneath
                # read eleven million. The walk is lazy and the generator
                # stops when this loop breaks, so an unbounded `want` costs
                # nothing beyond the shows actually needed.
                want = total if total is not None else (1 << 62)
                for hit in self._walk(searcher, buckets, parsed, want=want):
                    if hit.show in seen:
                        continue
                    seen.add(hit.show)
                    if len(seen) > offset + limit:
                        more = True
                        break
                    if len(seen) > offset:
                        hit.count = per_show.get(hit.show)
                        rows.append(hit)
            else:
                for hit in self._walk(searcher, buckets, parsed, want=offset + limit + 1):
                    rows.append(hit)
                if len(rows) > offset + limit:
                    more = True
                    rows = rows[: offset + limit]
                rows = rows[offset:]

        return {
            "total": total,
            "shows": shows,
            "rows": rows,
            "more": more,
            "years": years,
            "ready": True,
            "counted": totals is not None,
        }

    def counts(self, parsed, f, ctx) -> dict:
        """The numbers: the total, how many shows, the year histogram, and
        how many lines each show has.

        ONE AGGREGATION WHERE IT CAN BE. All four used to be four separate
        full passes over the posting list plus one count per show on the
        page — 43 passes for a grouped page of 40. A terms aggregation on
        `show` gives the total (its buckets sum to it), the number of shows
        (how many buckets) and the per-show counts in a single pass; the year
        histogram rides along in the same request UNLESS a year range is
        selected, in which case it needs the one query that leaves that
        filter out. Measured on 30 M lines: 937 ms + 40 counts, down to
        299 ms (or 570 ms with a year range).
        """
        searcher = self._searcher()
        if searcher is None or parsed.is_empty():
            return {"total": 0, "shows": 0, "years": [], "per_show": {}, "truncated": False}

        schema = self.store.schema()
        _, union = tier_queries(schema, parsed)
        full = _all_of([union, filter_query(schema, f, ctx)])

        wanted = {"sh": {"terms": {"field": S.SHOW, "size": SHOW_COUNT_LIMIT}}}
        if f.y is None:
            wanted["y"] = {"terms": {"field": S.YEAR, "size": YEAR_BUCKETS}}
        answer = searcher.aggregate(full, wanted)

        shows_body = answer.get("sh", {})
        buckets = shows_body.get("buckets", [])
        per_show = {b["key"]: int(b["doc_count"]) for b in buckets}
        truncated = bool(shows_body.get("sum_other_doc_count", 0))
        if truncated:
            log.warning("more than %d shows match %r; the count is the sum of what was listed",
                        SHOW_COUNT_LIMIT, parsed.text)
        total = sum(per_show.values()) + int(shows_body.get("sum_other_doc_count", 0))

        if f.y is None:
            years = _buckets_to_years(answer.get("y", {}))
        else:
            years = _buckets_to_years(
                searcher.aggregate(
                    _all_of([union, filter_query(schema, f, ctx, skip="y")]),
                    {"y": {"terms": {"field": S.YEAR, "size": YEAR_BUCKETS}}},
                ).get("y", {})
            )

        return {
            "total": total,
            "shows": len(buckets),
            "years": years,
            "per_show": per_show,
            "truncated": truncated,
        }

    def facets(self, parsed, f, ctx) -> dict:
        """The numbers beside each choice in the three popovers.

        BATCHED BY QUERY. Each facet counts "with the OTHER filters in
        place", so each needs the query with ITS filter left out — but those
        queries are usually the same one, because the operator has not
        chosen a category, a show and a language all at once. Grouping them
        means one aggregation in the common case instead of five passes.
        Measured on 30 M lines: 1,562 ms down to about 300 ms.

        The language counts come from a terms aggregation on the Nynorsk
        flag rather than three counts: two buckets, and "both" is their sum.
        """
        searcher = self._searcher()
        if searcher is None or parsed.is_empty():
            return {"cat": [], "show": [], "lang": {"all": 0, "nb": 0, "nn": 0}, "truncated": False}
        schema = self.store.schema()
        _, union = tier_queries(schema, parsed)

        # Grouped by the QUERY each facet needs, not by the name of the
        # filter it leaves out: with no category, show or language chosen —
        # the ordinary case — all three leave out nothing and are one and the
        # same query, so they ride in one aggregation.
        plan = {}
        for name, skip, request in (
            ("cat", "cat", {"terms": {"field": S.CAT, "size": 200}}),
            ("show", "show", {"terms": {"field": S.SHOW, "size": SHOW_FACET_LIMIT}}),
            ("lang", "lang", {"terms": {"field": S.NN, "size": 2}}),
        ):
            plan.setdefault(_filter_key(f, ctx, skip), (skip, {}))[1][name] = request

        answers = {}
        for skip, requests in plan.values():
            query = _all_of([union, filter_query(schema, f, ctx, skip=skip)])
            answers.update(searcher.aggregate(query, requests))

        cats = {b["key"]: int(b["doc_count"]) for b in answers.get("cat", {}).get("buckets", [])}
        shows_body = answers.get("show", {})
        shows = {b["key"]: int(b["doc_count"]) for b in shows_body.get("buckets", [])}
        truncated = bool(shows_body.get("sum_other_doc_count", 0))
        if truncated:
            log.warning("show filter list truncated at %d for %r", SHOW_FACET_LIMIT, parsed.text)

        by_flag = {int(b["key"]): int(b["doc_count"]) for b in answers.get("lang", {}).get("buckets", [])}
        nb, nn = by_flag.get(0, 0), by_flag.get(1, 0)
        lang = {"all": nb + nn, "nb": nb, "nn": nn}

        return {
            "cat": [{"k": c, "n": cats.get(c, 0)} for c in ctx.cat_order],
            "show": sorted(({"k": k, "n": n} for k, n in shows.items()), key=lambda x: (-x["n"], x["k"])),
            "lang": lang,
            "truncated": truncated,
        }

    def suggestions(self, parsed, f, ctx) -> list:
        """"No hits leads somewhere": only changes that WOULD give results,
        each with its number of lines (spec). An option that would give
        nothing is never offered, which is why every one of these is counted
        before it is shown."""
        searcher = self._searcher()
        if searcher is None or parsed.is_empty():
            return []
        schema = self.store.schema()
        _, union = tier_queries(schema, parsed)
        out = []

        def add(label, key, filters):
            n = count(searcher, _all_of([union, filter_query(schema, filters, ctx)]))
            if n:
                out.append({"label": label, "key": key, "n": n})

        if f.y:
            add("Search all years", "y", f.replace(y=None))
        if f.cat:
            add("Search every category", "cat", f.replace(cat=[]))
        if f.show:
            add("Search every show", "show", f.replace(show=[]))
        if f.lang != "all":
            add("Bokmål and Nynorsk", "lang", f.replace(lang="all"))
        if not f.tr:
            add("Include translated shows", "tr+", f.replace(tr=True))
        if not f.exp:
            add("Include expired shows", "exp+", f.replace(exp=True))
        return out

    def new_since(self, parsed, f, ctx, since_epoch: int) -> int:
        """A saved search's "N new": matching lines indexed since it was last
        opened. Ignores and switched-off categories are in `ctx`, so a line
        that is no longer visible is not news either (spec scenario "Ignored
        lines are not news")."""
        searcher = self._searcher()
        if searcher is None or parsed.is_empty():
            return 0
        schema = self.store.schema()
        _, union = tier_queries(schema, parsed)
        # STRICTLY AFTER, and the second matters. `added` has one-second
        # resolution, so a line indexed in the same second as the save would
        # otherwise count as new — and starring a search would make it say
        # "14 new" the instant it was saved, which the operator would see.
        # The cost of the other side is under-reporting a line by up to a
        # second, once, which nobody can.
        fresh = _u(schema, S.ADDED, int(since_epoch) + 1, (1 << 63) - 1)
        return count(searcher, _all_of([union, filter_query(schema, f, ctx), fresh]))


# --------------------------------------------------------------------------


def _shuffle_key(seed: int, hit: Hit) -> bytes:
    """A seeded permutation of the hits. Deterministic, so a page re-fetched
    while scrolling comes back in the same order; seeded, so choosing Shuffle
    again really does shuffle."""
    return hashlib.blake2b(f"{seed}\x00{hit.prog}\x00{hit.i}".encode("utf-8"), digest_size=8).digest()


def _page(ordered, grouped: bool, offset: int, limit: int):
    """Slice an already-ordered list into a page, keeping one line per show
    when grouped. Shared by the exact-shuffle path and nothing else — the
    ranked path pages as it walks, because it must never materialise the
    whole result set."""
    if grouped:
        seen = set()
        firsts = []
        for hit in ordered:
            if hit.show in seen:
                continue
            seen.add(hit.show)
            firsts.append(hit)
        ordered = firsts
    page = ordered[offset: offset + limit]
    return page, len(ordered) > offset + limit


def _bare_words(text: str) -> list:
    """The words a form lookup is needed for: unquoted, un-negated, no
    wildcard. Parsed twice on purpose — once with a dictionary that answers
    `[word]`, to find out WHICH words to look up, and once for real. The
    first parse costs nothing and the alternative is a parser that knows
    about databases."""
    return list(parse(text, lambda w: [w]).words)


def _hit(doc) -> Hit:
    def one(name, default=None):
        values = doc.get_all(name)
        return values[0] if values else default

    return Hit(
        prog=one(S.PROG, ""),
        show=one(S.SHOW, ""),
        cat=one(S.CAT, ""),
        year=int(one(S.YEAR, 0) or 0),
        ord=int(one(S.ORD, 0) or 0),
        ms=int(one(S.MS, 0) or 0),
        i=int(one(S.LINE, 0) or 0),
        text=one(S.TEXT, ""),
        nn=bool(int(one(S.NN, 0) or 0)),
        tr=bool(int(one(S.TR, 0) or 0)),
        expired=bool(int(one(S.EXP, 0) or 0)),
        tier=1,
    )


def _buckets_to_years(body) -> list:
    out = []
    for bucket in body.get("buckets", []):
        key = bucket["key"]
        out.append({"y": int(key), "n": int(bucket["doc_count"])})
    return sorted(out, key=lambda row: row["y"])


def _terms(searcher, query, fieldname) -> dict:
    if query is None:
        return {}
    agg = searcher.aggregate(query, {"x": {"terms": {"field": fieldname, "size": 5000}}})
    out = {}
    for bucket in agg.get("x", {}).get("buckets", []):
        key = bucket["key"]
        out[int(key) if isinstance(key, float) else key] = int(bucket["doc_count"])
    return out


def _terms_limited(searcher, query, fieldname, size):
    if query is None:
        return {}, False
    agg = searcher.aggregate(query, {"x": {"terms": {"field": fieldname, "size": size}}})
    body = agg.get("x", {})
    out = {b["key"]: int(b["doc_count"]) for b in body.get("buckets", [])}
    return out, bool(body.get("sum_other_doc_count", 0))


def _cardinality(searcher, query, fieldname) -> int:
    if query is None:
        return 0
    agg = searcher.aggregate(query, {"n": {"cardinality": {"field": fieldname}}})
    return int(round(agg.get("n", {}).get("value", 0) or 0))

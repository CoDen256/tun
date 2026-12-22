"""
search/forms.py — the dictionary layer of design K8: which words are forms of
the same word.

THIS LAYER IS THE DICTIONARY ALONE. It answers "what does Norsk Ordbank say
`gikk` belongs to", and nothing else. It deliberately does **not** filter by
what occurs in the subtitles, although K8's user-visible rule is "only forms
that occur in the subtitles are shown and searched, most frequent first".
That filtering needs the corpus, and the corpus is the Tantivy index — so it
belongs to the search layer, which has the index open and can ask it for
counts in the same breath as it asks for hits. Doing it here would mean this
module held a second, slower, always-slightly-stale idea of what the corpus
contains, and `gåtte` would reappear the moment the two disagreed.

So: `forms_of("gå")` returns `gåtte` too. The search layer drops it because
it has zero hits, and keeps the order by frequency that only it can know.

ONE QUERY PER QUERY, NOT PER WORD. `forms_for` exists because the search box
runs on every keystroke: a four-word query must cost one round trip, not
four. `forms_of` is the one-word convenience built on it.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable

from sqlalchemy import select

from db.models import WordForm

__all__ = ["CACHE_SIZE", "forms_of", "forms_for", "invalidate", "cache_info"]

#: Words kept in the in-process cache.
#:
#: 4096 is chosen against what is actually asked for, not against the
#: dictionary's size: the operator is one person typing Norwegian, and the
#: same few hundred words recur across a session's searches, its saved
#: searches and its "search this word" clicks. Each entry is a word and its
#: forms — on the order of 20 strings — so a full cache is roughly 1 MB,
#: which is nothing beside the index and comfortably inside the 2 GB
#: container. The cache is per process, and both kvern-backend and
#: kvern-crawler keep their own; it is a round-trip saver, never a source of
#: truth.
CACHE_SIZE = 4096

#: word -> its forms, most recently used last.
_CACHE: "OrderedDict[str, tuple[str, ...]]" = OrderedDict()


def invalidate() -> None:
    """Forget everything cached.

    `scripts/import_ordbank.py` calls this after it replaces a standard's
    rows: in a process that has already answered searches, a cached `gjekk ->
    [gjekk]` from before the Nynorsk file arrived would otherwise outlive the
    import that fixed it.
    """
    _CACHE.clear()


def cache_info() -> dict[str, int]:
    """For the health endpoint and for tests that assert a query was saved."""
    return {"size": len(_CACHE), "capacity": CACHE_SIZE}


def _remember(word: str, forms: tuple[str, ...]) -> None:
    _CACHE[word] = forms
    _CACHE.move_to_end(word)
    while len(_CACHE) > CACHE_SIZE:
        _CACHE.popitem(last=False)


def forms_of(session, word: str) -> list[str]:
    """Every form of every paradigm `word` belongs to.

    The typed word comes first and the rest follow in a stable order, so a
    saved search that switched a form off still means the same thing a month
    later.

    A word Ordbank has never heard of returns `[word]` — a query for a name,
    a loan word or a typo still searches for exactly what was typed.

    Several words can share a spelling, and then all of their forms come
    back: `var` is the preterite of `være` AND the noun `var`, so it brings
    both `er` and `varer`. The search layer ranks the exact match first (K7
    tier 1) and the operator can drop a form with one click.
    """
    return forms_for(session, [word])[word]


def forms_for(session, words: Iterable[str]) -> dict[str, list[str]]:
    """`forms_of` for a whole query's worth of words, in ONE query.

    Keyed by the word as it was passed in, so the caller can look its own
    tokens up again; the forms themselves are always lowercased, because
    that is how Ordbank is stored and how the index is tokenised.
    """
    wanted = list(words)
    if not wanted:
        return {}

    # The same word twice in a query ("det er det") is one lookup.
    needed = {w.lower() for w in wanted}
    missing = sorted(needed - _CACHE.keys())

    if missing:
        seed = WordForm.__table__.alias("seed")
        other = WordForm.__table__.alias("other")
        rows = session.execute(
            select(seed.c.form, other.c.form)
            .select_from(seed.join(other, other.c.paradigm == seed.c.paradigm))
            .where(seed.c.form.in_(missing))
        ).all()

        found: dict[str, set[str]] = {}
        for seed_form, other_form in rows:
            found.setdefault(seed_form, set()).add(other_form)

        for word in missing:
            group = found.get(word)
            if not group:
                # Not in the dictionary. Cached too — an unknown word is
                # asked about on every keystroke that extends it.
                _remember(word, (word,))
                continue
            # Sorted in Python, not by the database: Postgres' Norwegian
            # collation and SQLite's byte order disagree about æ, ø and å,
            # and the order of a form list is visible in the UI and stored
            # in saved searches. One order, decided here, everywhere.
            rest = sorted(form for form in group if form != word)
            _remember(word, (word, *rest))

    return {w: list(_CACHE[w.lower()]) for w in wanted}

"""
crawl/states.py — what a programme is, what a show is, and what goes in the
index (design K11, spec "Each episode has exactly one state").

ONE PLACE, THREE READERS. The crawl writes these values, the nightly check
rewrites them, and `scripts/rebuild_index.py` re-derives the index documents
from the same rows. If any of the three had its own copy of "a show with one
Norway-only episode among seven subtitled ones is Subtitled", the library
would disagree with the crawler after a rebuild and nothing would say which
was right.

THE STATE IS DERIVED FROM FACTS kvern ALREADY HAS. `episode_state` is given
either a catalogue entry (`shapes.EpisodeInfo`) or a playback manifest
(`shapes.Manifest`) and answers from it alone — which is what makes design
K5's "Norway-only and expired episodes cost no further request" true: the
answer for those comes from the season listing that was going to be fetched
anyway, and the manifest is never asked for.

`ignored` IS NOT A STATE AND IS NEVER WRITTEN HERE. It is a flag that
overrides the state in the UI (`api/common.py` prints `"ign"`), so that
un-ignoring restores the derived state without recomputing anything. Nothing
in this module reads or writes `Show.ignored` or `Programme.ignored`, and
`recompute_show` must never clobber them.

WHY `waiting` AND `failed` ARE EXCLUDED FROM THE SHOW ROLLUP. K11's rule is
written in terms of what the episodes ARE. "Not fetched yet" and "could not
be fetched" are not states an episode is in at NRK, they are states kvern is
in, and letting them vote would paint a half-crawled show No subtitles and
then change it an hour later. A show all of whose episodes are unknown is
`waiting`, which is the honest answer and the one the library's Waiting
count is for.
"""

from __future__ import annotations

from collections import Counter

from nrk import shapes
from search.schema import LineDoc, sort_ord

__all__ = [
    "catalogue_state",
    "manifest_state",
    "episode_state",
    "show_state",
    "rollup_language",
    "rollup_translated",
    "recompute_show",
    "line_docs",
]

#: `shapes.AVAILABILITY` in the database's vocabulary (`EPISODE_STATES`).
#: `available` is deliberately absent: it is the ONE answer the catalogue
#: cannot give, because "available" says nothing about whether subtitles
#: exist. It maps to None and means "ask the manifest".
_FROM_AVAILABILITY = {
    "geo": "geo",
    "expired": "expired",
    "upcoming": "upcoming",
    "none": "none",
    "available": None,
}


def catalogue_state(episode: shapes.EpisodeInfo) -> str | None:
    """What the season or series listing already settles, or None.

    Design K5: "Norway-only and expired episodes are recognised in the
    catalogue and cost no further request." This function is that sentence.
    """
    try:
        return _FROM_AVAILABILITY[episode.availability]
    except KeyError:
        raise shapes.ShapeError(
            f"unknown availability {episode.availability!r}"
        ) from None


def manifest_state(manifest: shapes.Manifest) -> str:
    """What the playback manifest settles.

    `subtitled` here means "NRK offers a track kvern wants" — the OFFER, not
    the file. The runner downgrades it to `failed` if the file then cannot be
    read, because a programme whose subtitles kvern does not hold must never
    be searchable as a subtitled one.
    """
    if not manifest.playable:
        # `parse_manifest` has already refused to guess at an unknown reason,
        # so anything that arrives here is one of the four mapped ones.
        return _FROM_AVAILABILITY.get(manifest.reason or "none") or "none"
    return "subtitled" if shapes.choose_track(manifest.tracks) is not None else "none"


def episode_state(programme, facts) -> str:
    """The state `programme` should be left in, given what was just learnt.

    `facts` is whichever of the two kvern happens to have: an `EpisodeInfo`
    from a listing, or a `Manifest`. Dispatching here rather than at the call
    sites is what keeps "a catalogue answer and a manifest answer can never
    contradict each other" a property of one function.

    THE ONE PLACE A PREVIOUS ANSWER STILL COUNTS: an expired programme keeps
    its subtitles (spec "An expired programme keeps its subtitles"), so the
    state becomes `expired` while `line_count`, the stored file and the index
    entries stay exactly as they were. That is handled by returning
    `expired` and touching nothing else — the caller never clears them.
    """
    if isinstance(facts, shapes.Manifest):
        return manifest_state(facts)
    if isinstance(facts, shapes.EpisodeInfo):
        settled = catalogue_state(facts)
        if settled is not None:
            return settled
        # Available, and nothing has been asked yet. A programme that already
        # holds subtitles stays subtitled — re-reading a season listing must
        # not undo a finished download.
        if getattr(programme, "line_count", 0):
            return "subtitled"
        return "waiting"
    raise TypeError(f"episode_state cannot read {type(facts).__name__}")


# --- K11: the state of a show ----------------------------------------------

#: The programme states that say nothing about NRK — see the module docstring.
_UNKNOWN = ("waiting", "failed")


def show_state(states) -> str:
    """K11, in its own words and in its own order.

    Pure, and tested exhaustively on its own, because every branch of it is a
    row in the library with a count beside it and the only way to be sure the
    counts add up is to enumerate the inputs.
    """
    known = [s for s in states if s not in _UNKNOWN]
    if not known:
        return "waiting"
    # 1. "Upcoming if all are upcoming."
    if all(s == "upcoming" for s in known):
        return "soon"
    # 2. "Expired if everything that aired has expired." Aired = not upcoming.
    aired = [s for s in known if s != "upcoming"]
    if aired and all(s == "expired" for s in aired):
        return "exp"
    # 3. "Otherwise subtitled if any available episode has subtitles."
    if any(s == "subtitled" for s in known):
        return "sub"
    # 4. "Otherwise Norway only if any is."
    if any(s == "geo" for s in known):
        return "geo"
    # 5. "Otherwise no subtitles."
    return "none"


def rollup_language(values: Counter) -> str | None:
    """A show's written standard is the commonest among its subtitled
    episodes (K10, one level up).

    Ties break by name so two runs over the same data give the same answer: a
    show that is half Bokmål and half Nynorsk must not flicker in the library
    every time anything recomputes it.
    """
    if not values:
        return None
    return min(values.items(), key=lambda item: (-item[1], item[0]))[0]


def rollup_translated(values) -> str:
    """`yes` only when nothing says `no` (K9's "a wrong guess never hides an
    unknown", one level up).

    Only `yes` hides anything from a default search, so one episode with an
    all-speech track is enough to keep the whole show visible.
    """
    values = set(values)
    if "no" in values:
        return "no"
    if "yes" in values:
        return "yes"
    return "unknown"


def recompute_show(session, show) -> bool:
    """Re-derive `state`, `language`, `translated` and the year range of one
    show from its programmes. Returns whether anything changed.

    One query, not one per episode: `db/models.py` says these columns are
    stored precisely to keep the library's seven counts off a correlated
    subquery, and recomputing them with one would put it straight back.

    NEVER TOUCHES `ignored`. See the module docstring.
    """
    from sqlalchemy import select

    from db.models import Programme

    rows = session.execute(
        select(
            Programme.state,
            Programme.language,
            Programme.translated,
            Programme.year,
        ).where(Programme.show_id == show.id)
    ).all()

    states = [r[0] for r in rows]
    languages: Counter = Counter()
    translations = set()
    years = [r[3] for r in rows if r[3]]
    for state, language, translated, _year in rows:
        if state != "subtitled":
            continue
        if language:
            languages[language] += 1
        translations.add(translated or "unknown")

    new_state = show_state(states)
    new_language = rollup_language(languages)
    new_translated = rollup_translated(translations)
    year_from = min(years) if years else None
    year_to = max(years) if years else None

    changed = False
    for column, value in (
        ("state", new_state),
        # A show with no subtitled episode yet keeps whatever language it had
        # rather than being cleared: None here means "nothing to go on", not
        # "not Nynorsk" (the same distinction `scripts/reclassify.py` makes).
        ("language", new_language if new_language is not None else show.language),
        ("translated", new_translated),
        ("year_from", year_from if year_from is not None else show.year_from),
        ("year_to", year_to if year_to is not None else show.year_to),
    ):
        if getattr(show, column) != value:
            setattr(show, column, value)
            changed = True
    return changed


# --- what goes into the index ----------------------------------------------


def line_docs(programme, show, cues) -> list[LineDoc]:
    """One `LineDoc` per cue (K4), built from the catalogue row and the
    stored file.

    HERE AND NOT IN THE CRAWLER because `scripts/rebuild_index.py` has to
    build byte-identical documents from the same two sources months later.
    A rebuild that derived `ord` or `exp` even slightly differently would
    change the order of results without changing a single subtitle, and the
    spec's "the same query gives the same results before and after a
    rebuild" would be false in a way no test of the crawler could catch.
    """
    aired = programme.aired_on
    ordinal = sort_ord(
        programme.year,
        aired.month if aired else None,
        aired.day if aired else None,
        programme.episode_number,
    )
    category = (show.category_id if show is not None else None) or ""
    nn = programme.language == "nn"
    tr = programme.translated == "yes"
    expired = programme.state == "expired"
    return [
        LineDoc(
            prog=programme.id,
            show=programme.show_id,
            cat=category,
            year=int(programme.year or 0),
            ord=ordinal,
            nn=nn,
            tr=tr,
            expired=expired,
            ms=cue.start_ms,
            i=i,
            text=cue.text,
        )
        for i, cue in enumerate(cues)
    ]

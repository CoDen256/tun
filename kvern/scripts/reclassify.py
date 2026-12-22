"""
scripts/reclassify.py — re-apply K9 and K10 to everything already on disk.

    python -m scripts.reclassify [--dry-run] [--show N]

WHY THIS COMMAND EXISTS AT ALL. The spec requires that language and
translation "SHALL be computed from stored originals, so a changed rule is
applied without contacting NRK", and design K9 promises the rule "can be
changed later without fetching anything again". This is that promise, made
executable: it reads only `paths.ORIGINALS_DIR` and `paths.TRACKS_DIR`,
recomputes both columns, rolls the answers up to the shows, and prints what
moved. **It makes no network call of any kind** — there is no HTTP client
imported in this file, which is the cheapest way to keep that true.

Task 8.2 will almost certainly change the thresholds in `subs/classify.py`
once the trial's 200 real programmes have been looked at. The cost of that
correction is one run of this command, not a second crawl of 150,000
programmes.

SAFE TO RUN WHILE THE CRAWLER IS RUNNING. The work is one short transaction
per programme, and a programme is written only when its answer actually
changed — so a run that changes nothing takes no write locks at all and
cannot hold up a crawl. Where this and the crawler touch the same row, the
later write wins, and both are writing a value derived from the same stored
file, so they agree anyway.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections import Counter, defaultdict

from sqlalchemy import func, select

import paths
from db.models import Programme, Show
from db.session import get_sessionmaker
from subs.classify import tracks_from_raw, translation_state, written_standard
from subs.vtt import SubtitleError, line_texts, parse_vtt


def _read_original(programme_id: str) -> list[str] | None:
    """The stored subtitle file as lines, or None when there is none.

    Decoding is forgiving (`errors="replace"`) because one bad byte in one
    programme must not stop a run over the whole catalogue — a replacement
    character costs that line a word, while an exception would cost every
    programme after it.
    """
    path = paths.original_path(programme_id)
    if not path.exists():
        return None
    with gzip.open(path, "rb") as handle:
        text = handle.read().decode("utf-8", errors="replace")
    return line_texts(parse_vtt(text))


def _read_tracks(programme_id: str):
    path = paths.tracks_path(programme_id)
    if not path.exists():
        return None
    with gzip.open(path, "rb") as handle:
        return tracks_from_raw(json.loads(handle.read().decode("utf-8")), programme_id)


def _classify(programme: Programme, show: Show | None) -> tuple[dict[str, str | None], str | None]:
    """The columns this programme's stored files settle, plus a problem.

    A column ABSENT from the returned dict means "no stored evidence, leave
    it alone"; a column present with the value None means "the file says
    nothing either way, store NULL". The two must not be conflated: a
    missing file would otherwise clear a classification that is still
    correct, and an ambiguous file would otherwise keep a stale one that the
    changed rule has just rejected.
    """
    new: dict[str, str | None] = {}

    try:
        lines = _read_original(programme.id)
    except SubtitleError as exc:
        return new, f"unreadable subtitles: {exc}"
    except OSError as exc:
        return new, f"unreadable subtitles: {exc}"
    if lines is not None:
        new["language"] = written_standard(lines)

    try:
        tracks = _read_tracks(programme.id)
    except (OSError, ValueError) as exc:
        return new, f"unreadable track list: {exc}"
    if tracks is not None:
        # K9 weighs the ORIGINAL title against the Norwegian one, so the two
        # have to come from the same level. NRK puts `originalTitle` on the
        # episode for a dubbed series and on the series for a foreign film,
        # so an episode-level original is compared with the episode title and
        # a series-level one with the series title. Comparing across levels
        # would make every episode of every Norwegian series look translated,
        # because "Episode 4" never equals the series name.
        if programme.original_title:
            original, title = programme.original_title, programme.title
        elif show is not None:
            original, title = show.original_title, show.title
        else:
            original, title = None, programme.title
        new["translated"] = translation_state(tracks, original, title)

    return new, (None if new else "nothing stored")


def _rollup_language(values: Counter) -> str | None:
    """A show's language is the commonest among its subtitled episodes.

    Ties are broken by name so that two runs over the same data give the same
    answer — a show that is half Bokmål and half Nynorsk must not flicker in
    the library every time this is run.
    """
    if not values:
        return None
    return min(values.items(), key=lambda item: (-item[1], item[0]))[0]


def _rollup_translated(values: set[str]) -> str:
    """`yes` only when nothing says `no` (K9's "a wrong guess never hides an
    unknown", applied one level up)."""
    if "no" in values:
        return "no"
    if "yes" in values:
        return "yes"
    return "unknown"


def run(dry_run: bool = False, show_changes: int = 50, log=print) -> dict[str, object]:
    session = get_sessionmaker()()
    moved: Counter = Counter()
    problems: Counter = Counter()
    changed = 0
    printed = 0
    #: Which programmes moved. `language` and `translated` are INDEXED filter
    #: fields, so the rows are only half the correction — see `_reindex`.
    touched: list[str] = []

    try:
        ids = [row[0] for row in session.execute(select(Programme.id).order_by(Programme.id))]
        log(f"[reclassify] {len(ids):,} programmes to look at")

        for programme_id in ids:
            # One short transaction each. The row is re-read inside it, so a
            # programme the crawler finished since the id list was taken is
            # classified from its new file, not its old one.
            programme = session.get(Programme, programme_id)
            if programme is None:
                session.rollback()
                continue
            show = session.get(Show, programme.show_id) if programme.show_id else None

            new, problem = _classify(programme, show)
            if problem:
                problems[problem.split(":")[0]] += 1

            updates = []
            for column in ("language", "translated"):
                if column not in new:
                    continue
                value = new[column]
                if column == "translated" and value is None:
                    value = "unknown"  # the column is NOT NULL (K9's three states)
                old = getattr(programme, column)
                if value == old:
                    continue
                label = f"{column} {old or '-'} -> {value or '-'}"
                moved[label] += 1
                updates.append(label)
                setattr(programme, column, value)

            if not updates:
                session.rollback()  # took no locks, held nothing
                continue

            changed += 1
            touched.append(programme_id)
            if printed < show_changes:
                log(f"  {programme_id}: {', '.join(updates)}")
                printed += 1
            elif printed == show_changes:
                log("  …")
                printed += 1

            if dry_run:
                session.rollback()
            else:
                session.commit()

        shows_changed = _rollup(session, dry_run, log)
    finally:
        session.close()

    if changed > show_changes:
        log(f"  ({changed - show_changes:,} more programmes changed)")
    log(f"[reclassify] {changed:,} programmes changed, {shows_changed:,} shows changed")
    for label, count in sorted(moved.items()):
        log(f"    {count:>8,}  {label}")
    for label, count in sorted(problems.items()):
        log(f"    {count:>8,}  skipped: {label}")
    if dry_run:
        log("[reclassify] --dry-run: nothing was written")

    # THE SECOND HALF OF THE CORRECTION. Without it a programme newly called
    # translated keeps appearing in default results and a newly Nynorsk one
    # is missed by the Nynorsk filter — this command's whole purpose, done to
    # the rows and not to the index anybody searches.
    reindexed = 0 if dry_run else _reindex(touched, log)

    return {
        "programmes_changed": changed,
        "shows_changed": shows_changed,
        "reindexed": reindexed,
        "moved": dict(moved),
        "problems": dict(problems),
    }


def _rollup(session, dry_run: bool, log) -> int:
    """Push the per-programme answers up to the shows (K11's shape, for the
    two derived columns the library and the filters read).

    One grouped query, because a correlated subquery per show is the thing
    `db/models.py` says these stored columns exist to avoid.

    Under `--dry-run` this reads the programme values that are still in the
    database, not the ones the run would have written, so the show counts it
    reports are the rollup of the OLD classification. That is the honest
    thing for a command that has deliberately written nothing.
    """
    rows = session.execute(
        select(
            Programme.show_id,
            Programme.language,
            Programme.translated,
            func.count(),
        )
        .where(Programme.state == "subtitled")
        .group_by(Programme.show_id, Programme.language, Programme.translated)
    ).all()
    session.rollback()

    languages: dict[str, Counter] = defaultdict(Counter)
    translations: dict[str, set[str]] = defaultdict(set)
    for show_id, language, translated, count in rows:
        if language:
            languages[show_id][language] += count
        translations[show_id].add(translated)

    changed = 0
    for show_id in sorted(set(languages) | set(translations)):
        show = session.get(Show, show_id)
        if show is None:
            session.rollback()
            continue
        language = _rollup_language(languages.get(show_id, Counter()))
        translated = _rollup_translated(translations.get(show_id, set()))

        if (language is not None and language != show.language) or translated != show.translated:
            changed += 1
            if language is not None:
                show.language = language
            show.translated = translated
            if dry_run:
                session.rollback()
            else:
                session.commit()
        else:
            session.rollback()
    return changed



def _reindex(changed, log) -> int:
    """Put the changed programmes back into the search index.

    `language` and `translated` are INDEXED FILTER FIELDS (`search/schema.py`
    NN and TR, written by `crawl/states.py:line_docs`). Rewriting the rows
    without the index left a programme newly called `translated` still in
    default results, and one newly called Nynorsk missed by the Nynorsk
    filter and wrongly returned by the Bokmål one — this command's whole
    purpose, silently half-done. `crawl/runner.py` reindexes for exactly this
    reason when a programme expires or changes category.

    Refuses while the crawler is running, for the reason
    `scripts/rebuild_index.py` spells out: it holds the only writer.
    """
    if not changed:
        return 0
    if not paths.INDEX_DIR.exists():
        # Nothing to put back. Reclassifying before the first crawl is a
        # perfectly ordinary thing to do — the rules are being tuned against
        # whatever is on disk — and creating an empty index here would make
        # the backend report "ready" over nothing.
        log("[reclassify] no search index yet — nothing to reindex")
        return 0
    from datetime import datetime, timedelta, timezone

    from db.models import Programme, Setting, Show
    from search.index_store import IndexWriter
    from subs import store as subs_store
    from subs.vtt import parse_vtt
    from crawl.states import line_docs

    try:
        with get_sessionmaker()() as session:
            row = session.get(Setting, 1)
            beat = getattr(row, "crawler_heartbeat_at", None) if row else None
    except Exception:  # noqa: BLE001
        # No settings row to read means no crawler to collide with: this is a
        # database built table-by-table for a test, never a real kvern, where
        # the first migration makes the row. The dangerous case — swapping a
        # whole index out from under a live writer — is guarded separately
        # and strictly in `scripts/rebuild_index.py`.
        beat = None
    if beat is not None:
        if beat.tzinfo is None:
            beat = beat.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - beat < timedelta(seconds=30):
            log("[reclassify] the crawler is running and holds the index writer — "
                "the rows are updated but the INDEX IS NOT. Stop kvern-crawler and "
                "run `python -m scripts.rebuild_index`, or the language and "
                "translated filters will disagree with the catalogue.")
            return 0

    writer = IndexWriter(paths.INDEX_DIR)
    done = 0
    with get_sessionmaker()() as session:
        for programme_id in changed:
            programme = session.get(Programme, programme_id)
            if programme is None or not programme.line_count:
                continue
            show = session.get(Show, programme.show_id)
            data = subs_store.read_original(programme.id)
            if data is None:
                continue
            cues = parse_vtt(data.decode("utf-8", "replace"))
            writer.replace_programme(programme.id, line_docs(programme, show, cues))
            done += 1
    writer.commit()
    writer.close()
    log(f"[reclassify] reindexed {done} programme(s)")
    return done

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Recompute language and translation from stored files. Makes no network call."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="report what would change, write nothing"
    )
    parser.add_argument(
        "--show", type=int, default=50, metavar="N", help="individual changes to print (default 50)"
    )
    args = parser.parse_args()
    run(dry_run=args.dry_run, show_changes=args.show)
    return 0


if __name__ == "__main__":
    sys.exit(main())

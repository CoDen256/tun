"""
scripts/rebuild_index.py — `python -m scripts.rebuild_index`.

THE INDEX IS DISPOSABLE (design K2): "One command rebuilds it from the other
two." This is that command. It reads the ORIGINAL subtitle files on
`kvern_data` and the catalogue rows in Postgres, and nothing else.

**IT MAKES NO REQUEST TO NRK.** There is no HTTP client imported in this
file, which is the cheapest way to keep that true — the same guard
`scripts/reclassify.py` uses.

THE OLD INDEX ANSWERS THROUGHOUT (spec "The search index can be rebuilt
offline"). The new one is built in `paths.INDEX_BUILD_DIR` — a different
directory, so a different Tantivy lock, so the backend's reader never
notices — and is moved into place by `index_store.swap_in` only when it is
complete. `swap_in` then bumps the generation file, which is what makes the
running backend re-open: a reader cannot see a directory renamed underneath
its open handles and would otherwise serve the index it opened for ever.

WHY THIS COMMITS IN BATCHES AND THE CRAWLER DOES NOT. The crawler commits per
programme because a kill must not lose index entries for a programme the
database already calls finished, and because its 115 ms is 5% of a
rate-limited programme (`crawl/runner.py`, `_finish`). A rebuild has neither
property: nothing is waiting for a half-built index, and it is not waiting on
NRK — so it commits every `COMMIT_EVERY` programmes, measured at 11 ms per
programme against 115 ms, and a kill simply means running it again.

ONE DEFINITION OF A DOCUMENT. The documents come from `crawl.states.line_docs`
— the same function the crawler uses — so "the same query gives the same
results before and after a rebuild" is true by construction rather than by
two implementations agreeing.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

import paths  # noqa: E402
from crawl.states import line_docs  # noqa: E402
from db.models import Programme, Show  # noqa: E402
from db.session import get_sessionmaker  # noqa: E402
from search.index_store import IndexWriter, swap_in  # noqa: E402
from subs import store  # noqa: E402
from subs.vtt import SubtitleError, parse_vtt  # noqa: E402

#: Programmes per commit. See the module docstring for the two measurements.
COMMIT_EVERY = 50

#: Rows read from Postgres at a time. The catalogue is up to ~200,000 rows
#: and each one is small, but holding them all plus their cues at once is the
#: one way a rebuild could need more memory than the container has.
BATCH = 500


#: A crawler whose heartbeat is younger than this is RUNNING, and the swap
#: below would pull the index out from under its open writer — see
#: `_refuse_if_the_crawler_is_writing`. Taken from the crawler page rather
#: than restated: "is the crawler alive" has to have one answer.
from api.crawler_api import HEARTBEAT_GRACE  # noqa: E402


def _refuse_if_the_crawler_is_writing(force: bool, log) -> None:
    """A rebuild while the crawler is crawling LOSES ITS WORK, silently.

    `swap_in` moves the live directory aside and deletes it. The crawler's
    `IndexWriter` is still holding file descriptors into that directory, so
    on Linux it carries on writing into unlinked files: its commits appear to
    succeed, and every programme it indexes after the swap is gone. That is
    the house's defining defect — success reported, nothing produced — so it
    is refused rather than documented.

    `--force` exists for the one case the check cannot see: a crawler that
    died without clearing its heartbeat.
    """
    from db.models import Setting

    with get_sessionmaker()() as session:
        row = session.get(Setting, 1)
        beat = getattr(row, "crawler_heartbeat_at", None) if row else None
    if beat is None:
        return
    if beat.tzinfo is None:
        beat = beat.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - beat
    if age >= HEARTBEAT_GRACE:
        return
    if force:
        log(f"[rebuild-index] the crawler beat {age.total_seconds():.0f}s ago — "
            "continuing because --force was given; anything it indexes from now "
            "until it is restarted will be LOST")
        return
    raise SystemExit(
        f"rebuild-index: the crawler is running (it beat {age.total_seconds():.0f}s ago).\n"
        "Swapping a new index in underneath it would silently lose everything it\n"
        "indexes afterwards. Pause the crawl and stop kvern-crawler first:\n"
        "    docker compose stop kvern-crawler\n"
        "    docker compose run --rm kvern-crawler python -m scripts.rebuild_index\n"
        "    docker compose start kvern-crawler\n"
        "(--force overrides this, for a crawler that died without clearing its beat.)"
    )


def run(build_dir: Path | None = None, live_dir: Path | None = None, log=print,
        force: bool = False) -> dict:
    build_dir = Path(build_dir or paths.INDEX_BUILD_DIR)
    live_dir = Path(live_dir or paths.INDEX_DIR)
    _refuse_if_the_crawler_is_writing(force, log)

    # A half-finished build from an earlier interrupted run is not a starting
    # point: it has no record of which programmes it already holds, and
    # adding to it would leave duplicates of everything before the kill.
    shutil.rmtree(build_dir, ignore_errors=True)
    writer = IndexWriter(build_dir)

    started = time.perf_counter()
    programmes = 0
    lines = 0
    missing = 0
    unreadable = 0
    session = get_sessionmaker()()
    try:
        ids = [
            row[0]
            for row in session.execute(
                select(Programme.id).where(Programme.line_count > 0).order_by(Programme.id)
            )
        ]
        log(f"[rebuild-index] {len(ids):,} programmes with subtitles")
        shows: dict[str, Show] = {}

        for start in range(0, len(ids), BATCH):
            chunk = ids[start : start + BATCH]
            rows = list(session.scalars(select(Programme).where(Programme.id.in_(chunk))))
            for programme in rows:
                show = shows.get(programme.show_id)
                if show is None:
                    show = session.get(Show, programme.show_id)
                    shows[programme.show_id] = show
                data = store.read_original(programme.id)
                if data is None:
                    # The row says it has lines and the file is gone. Counted
                    # and reported rather than guessed at: the yearly archives
                    # are what restores it (K14), and a silent zero here would
                    # be a programme that quietly left search.
                    missing += 1
                    continue
                try:
                    cues = parse_vtt(data.decode("utf-8", "replace"))
                except SubtitleError:
                    unreadable += 1
                    continue
                lines += writer.replace_programme(
                    programme.id, line_docs(programme, show, cues)
                )
                programmes += 1
                if programmes % COMMIT_EVERY == 0:
                    writer.commit()
                if programmes % 5000 == 0:
                    log(f"[rebuild-index] {programmes:,} programmes, {lines:,} lines")
            session.expunge_all()
    finally:
        session.close()

    writer.commit()
    writer.close()
    elapsed = time.perf_counter() - started
    log(
        f"[rebuild-index] built {programmes:,} programmes, {lines:,} lines "
        f"in {elapsed:.1f} s"
    )
    if missing:
        log(f"[rebuild-index] {missing:,} programmes have a line count but no stored file")
    if unreadable:
        log(f"[rebuild-index] {unreadable:,} stored files could not be parsed")

    # The swap is the last thing, and it is atomic enough that a crash leaves
    # either the old index or the new one in place, never neither.
    swap_in(build_dir, live_dir)
    log(f"[rebuild-index] swapped into {live_dir}")
    return {
        "programmes": programmes,
        "lines": lines,
        "missing": missing,
        "unreadable": unreadable,
        "seconds": elapsed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Rebuild the whole search index from the stored subtitle files and "
            "the catalogue. Makes no network call; the old index keeps answering "
            "until the new one is complete."
        )
    )
    parser.add_argument("--build-dir", default=None, help="where to build (default index.new)")
    parser.add_argument("--live-dir", default=None, help="where to swap it in (default index)")
    parser.add_argument(
        "--force", action="store_true",
        help="rebuild even though the crawler looks alive (see the refusal message)",
    )
    args = parser.parse_args()
    run(build_dir=args.build_dir, live_dir=args.live_dir, force=args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())

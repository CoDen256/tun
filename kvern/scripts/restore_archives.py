"""
scripts/restore_archives.py — put an empty kvern back from the yearly
archives (spec "Yearly archives", scenario "Restore").

    python -m scripts.restore_archives [--dir PATH] [--skip-index]

WHAT IT DOES, IN ORDER

  1. Reads every `kvern-*.tar.gz` in the folder, oldest year first, and puts
     back the catalogue rows and the original files each one holds.
  2. Re-applies the `ignores` table to the restored rows.
  3. Rebuilds the search index.

**NO REQUEST IS MADE TO NRK.** Nothing here imports an HTTP client, which is
the cheapest way to keep that true — and it is the point of the whole
spec: everything NRK ever served is in the archives, and everything else is
derived from it.

THE OTHER HALF OF THE RESTORE IS THE DAILY DUMP. `kvern.sql` carries the
operator's own data — the settings, both category lists with their order and
switches, saved and recent searches, the ignores and the crawl history — and
deliberately not the catalogue, which is what these archives are. Restore the
dump first and the archives second: step 2 then finds the ignores and the
spec's "ignored shows are still ignored" holds. Run it the other way round
and the ignores are applied by the next run of this command, or by the UI the
first time anything is ignored.

SAFE TO RUN TWICE. Every row is an upsert keyed by NRK's own id, every file
is rewritten with identical bytes, and the index rebuild starts from scratch
anyway. Running it again after adding one archive costs one more pass and
changes nothing else.

A SHOW APPEARS IN EVERY YEAR IT RAN. Each archive carries its own copy of
the show row as it stood when that year was last written, so the copy with
the newest `updated_at` wins — which is how a show restored from thirty
archives ends up with the title it had most recently (see `archive/yearly.py`
on what the digest covers).
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import inspect
import subprocess
import sys
from pathlib import Path

from sqlalchemy import select

import paths
from archive import yearly
from db.models import Category, Ignore, Programme, Season, Show
from db.session import get_sessionmaker
from subs import store as subs_store

#: The documented rebuild command (`search/index_store.py` prints it in its
#: own error message). See `_rebuild_index`.
REBUILD_MODULE = "scripts.rebuild_index"


def _upsert(session, model, fields, data: dict, key: str = "id"):
    """Write exactly the archived columns onto the row, creating it if need be.

    NOT `session.merge`: merge copies every mapped attribute of the instance
    it is given, so a partial row would quietly reset the columns the archive
    deliberately does not carry — `ignored`, the crawl's bookkeeping, the
    programme's `fail_count`. Setting only the fields that were archived is
    what makes "restore the dump, then the archives" leave the dump's data
    alone.
    """
    identity = data.get(key)
    row = session.get(model, identity)
    created = row is None
    if created:
        row = model(**{key: identity})
        session.add(row)
    for field in fields:
        if field == key or field not in data:
            continue
        setattr(row, field, yearly.restore_value(model, field, data[field]))
    return row, created


def _restore_catalogue(session, catalogue: dict, counts: dict) -> dict[str, str | None]:
    """The rows of one archive. Returns the programme ids with the sha256 the
    archive claims for each, so the files can be checked as they come out."""
    for data in catalogue.get("categories", []):
        # INSERT IF MISSING, NEVER UPDATE. A category row carries the
        # operator's position in two lists and two switches, and those come
        # from the daily dump. The archive only knows the name, and only so
        # that a show's foreign key has somewhere to land in a kvern that was
        # restored without a dump at all.
        if session.get(Category, data["id"]) is None:
            session.add(Category(id=data["id"], name=data.get("name") or data["id"]))
            counts["categories"] += 1

    for data in catalogue.get("shows", []):
        existing = session.get(Show, data["id"])
        if existing is not None:
            archived = yearly.restore_value(Show, "updated_at", data.get("updated_at"))
            if archived is not None and existing.updated_at is not None:
                # Compare naive against naive: SQLite hands back naive
                # datetimes for a `timezone=True` column, Postgres does not,
                # and a restore must not depend on which answered.
                if _naive(archived) <= _naive(existing.updated_at):
                    counts["shows_kept"] += 1
                    continue
        _upsert(session, Show, yearly.SHOW_FIELDS, data)
        counts["shows"] += 1

    for data in catalogue.get("seasons", []):
        _upsert(session, Season, yearly.SEASON_FIELDS, data)
        counts["seasons"] += 1

    expected: dict[str, str | None] = {}
    for data in catalogue.get("programmes", []):
        _upsert(session, Programme, yearly.PROGRAMME_FIELDS, data)
        counts["programmes"] += 1
        expected[data["id"]] = data.get("subtitle_sha256")
    return expected


def _naive(value):
    return value.replace(tzinfo=None) if value.tzinfo else value


def _apply_ignores(session, log) -> int:
    """Put `shows.ignored` / `programmes.ignored` back in step with `ignores`.

    THIS IS THE SPEC'S "ignored shows are still ignored". The flags are
    mirrors kept beside the real table so the library and the search filters
    are one join lighter (`db/models.py`), and the archives carry neither —
    so after a restore they are false, and the operator's ignores, which came
    from the daily dump, would have no effect until something touched them.

    It also clears a flag with no ignore behind it, so restoring a dump taken
    after an un-ignore does the right thing too.
    """
    rows = list(session.scalars(select(Ignore)))
    wanted = {"show": {r.nrk_id for r in rows if r.scope == "show"},
              "episode": {r.nrk_id for r in rows if r.scope == "episode"}}
    changed = 0
    for model, ids in ((Show, wanted["show"]), (Programme, wanted["episode"])):
        for identity in sorted(ids):
            row = session.get(model, identity)
            if row is not None and not row.ignored:
                row.ignored = True
                changed += 1
        # Materialised before anything is written: iterating a live result
        # while the same session flushes an update to the same table is how a
        # loop like this silently skips rows.
        flagged = list(session.scalars(select(model.id).where(model.ignored.is_(True))))
        for identity in flagged:
            if identity not in ids:
                session.get(model, identity).ignored = False
                changed += 1
    if changed:
        log(f"[restore] {changed} ignore flag(s) re-applied from the `ignores` table")
    return changed


def _rebuild_index(log) -> str:
    """Rebuild the search index, in process if that is possible.

    THE COUPLING, STATED. `scripts/rebuild_index.py` is not this file's; its
    documented interface is the COMMAND `python -m scripts.rebuild_index`,
    which `search/index_store.py` already prints in its own error message. So
    that command is what is relied on, and it is the fallback here.

    If the module exposes a `run()` or `main()` that needs no arguments, it is
    called directly instead — same process, same engine, same configuration,
    and the failure comes back as an exception rather than an exit code. A
    signature that needs arguments this file cannot guess is not guessed at;
    the command is used.
    """
    try:
        spec = importlib.util.find_spec(REBUILD_MODULE)
    except (ImportError, ValueError):
        spec = None
    if spec is not None:
        module = importlib.import_module(REBUILD_MODULE)
        for name in ("run", "main"):
            fn = getattr(module, name, None)
            if not callable(fn):
                continue
            try:
                needs = [
                    p for p in inspect.signature(fn).parameters.values()
                    if p.default is inspect.Parameter.empty
                    and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)
                ]
            except (TypeError, ValueError):
                needs = [1]
            if needs:
                continue
            log(f"[restore] rebuilding the index with {REBUILD_MODULE}.{name}()")
            fn()
            return f"{REBUILD_MODULE}.{name}()"

    log(f"[restore] rebuilding the index with `python -m {REBUILD_MODULE}`")
    done = subprocess.run([sys.executable, "-m", REBUILD_MODULE], check=False)
    if done.returncode != 0:
        raise RuntimeError(
            f"`python -m {REBUILD_MODULE}` exited {done.returncode} — the catalogue and the "
            "files are restored, the index is not; run it again once that command works"
        )
    return f"python -m {REBUILD_MODULE}"


def run(directory=None, log=print, rebuild: bool = True, session=None) -> dict:
    """Import every archive in the folder. Returns what it did."""
    directory = yearly.archive_dir(directory)
    archives = yearly.existing(directory)
    paths.ensure_dirs()

    own_session = session is None
    session = session or get_sessionmaker()()
    counts = {
        "archives": 0, "categories": 0, "shows": 0, "shows_kept": 0, "seasons": 0,
        "programmes": 0, "originals": 0, "tracks": 0,
    }
    problems: list[str] = []
    try:
        log(f"[restore] {len(archives)} archive(s) in {directory}")
        for path in archives:
            try:
                _one(session, path, counts, problems, log)
            except yearly.ArchiveError as exc:
                # One damaged archive must not cost the other twenty-nine.
                session.rollback()
                problems.append(str(exc))
                log(f"[restore] FAILED {path.name}: {exc}")
                continue
            counts["archives"] += 1

        _apply_ignores(session, log)
        session.commit()

        index = None
        if rebuild:
            try:
                index = _rebuild_index(log)
            except Exception as exc:  # noqa: BLE001 — reported, never swallowed
                problems.append(f"index rebuild failed: {type(exc).__name__}: {exc}")
                log(f"[restore] FAILED to rebuild the index: {exc}")
    finally:
        if own_session:
            session.close()

    result = dict(counts)
    result["problems"] = problems
    result["index"] = index if rebuild else "skipped"
    result["ok"] = not problems
    result["dir"] = str(directory)
    log(
        f"[restore] {counts['archives']} archive(s): {counts['programmes']:,} programmes, "
        f"{counts['shows']:,} shows, {counts['originals']:,} original files, "
        f"{counts['tracks']:,} track lists"
        + (f" — {len(problems)} PROBLEM(S)" if problems else "")
    )
    return result


def _one(session, path: Path, counts: dict, problems: list[str], log) -> None:
    with yearly.open_archive(path) as reader:
        expected = _restore_catalogue(session, reader.catalogue, counts)
        # Committed before the files: a row without its file is a programme
        # that shows no transcript, which the next run fixes. A file without
        # its row is a file nothing will ever look at again.
        session.commit()
        for kind, programme_id, data in reader.files():
            if kind == "originals":
                if programme_id not in expected:
                    problems.append(f"{path.name}: {programme_id}.vtt has no catalogue row")
                    continue
                stored = subs_store.store_original(programme_id, data)
                counts["originals"] += 1
                want = expected[programme_id]
                if want and stored != want:
                    # Loud. The file is byte for byte what the archive holds,
                    # so if that does not match the row's hash the archive is
                    # damaged and the lines indexed from it would be wrong.
                    problems.append(
                        f"{path.name}: {programme_id} restored to sha256 {stored[:12]} "
                        f"but its row says {want[:12]}"
                    )
            else:
                yearly.write_tracks_bytes(programme_id, data)
                counts["tracks"] += 1
    log(f"[restore] {path.name}: year {reader.manifest.get('year')}, "
        f"{reader.manifest.get('programmes')} programmes")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Restore kvern's catalogue and original files from the yearly archives. "
                    "Makes no network call."
    )
    parser.add_argument(
        "--dir", metavar="PATH", default=None,
        help="read from this folder instead of KVERN_ARCHIVE_DIR (a copy from another mount)",
    )
    parser.add_argument(
        "--skip-index", action="store_true",
        help=f"do not rebuild the search index; run `python -m {REBUILD_MODULE}` yourself",
    )
    args = parser.parse_args()
    result = run(directory=args.dir, rebuild=not args.skip_index)
    for problem in result["problems"]:
        print(f"  PROBLEM {problem}", file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

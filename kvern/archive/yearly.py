"""
archive/yearly.py — one compressed archive per programme year (design K14,
spec "Yearly archives").

WHAT IS IN ONE ARCHIVE

    kvern-2014/manifest.json          format, year, digest, counts
    kvern-2014/catalogue.json         the categories, shows, seasons and
                                      programmes needed to put that year back
    kvern-2014/originals/<id>.vtt     EXACTLY the bytes NRK served
    kvern-2014/tracks/<id>.json       the track list it was chosen from

WHY `.tar.gz` AND NOT A ZIP. Both are ordinary files a person can open with
the tools already on any machine, which the spec requires ("when a stored
file is unpacked, it is byte for byte what NRK served" has to be checkable by
hand). The difference is the shape of the data: a year is thousands of SMALL
text files that share almost all of their vocabulary. A zip compresses each
member on its own and cannot see that; a tar is one stream, so gzip's window
carries from one subtitle file into the next.

Measured on the 130 subtitle files of `tests/standin/fixture.json`
(100 242 bytes raw, 771 bytes average):

    tar.gz                      29 561 bytes   (0.295)
    zip, deflate level 6        71 417 bytes   (0.712)
    tar.gz of the stored .vtt.gz 58 390 bytes  (0.582)

So: tar.gz, 2.4x smaller than a zip here. Real episodes are larger than the
fixture's (a 45-minute programme is tens of kilobytes), so the real gap is
smaller than 2.4x — but it is in the same direction for the same reason, and
nothing about zip's per-member compression improves with scale.

The third line is why the files go in UNCOMPRESSED even though they are
stored gzipped on the volume: re-compressing an already-compressed member
only adds a header, and it would force whoever checks an original against NRK
to gunzip twice.

THE ARCHIVE IS BYTE-DETERMINISTIC. No timestamp is written into it — not in
the manifest, not in the tar headers, not in the gzip header. The same
content therefore always produces the same bytes, which is what lets an
off-host copy be deduplicated, lets two archives be compared with `cmp`, and
lets the "nothing changed, nothing rewritten" test check content rather than
only mtime. The time an archive was written lives in `ArchiveYear.written_at`
and in the file's own mtime, where it belongs.

WHAT THE DIGEST COVERS, AND WHY NOT MORE. `ArchiveYear.content_digest` is
computed over the year's PROGRAMME rows — the archived fields and no others,
which includes `subtitle_sha256` and therefore the content of every stored
file. It deliberately does NOT cover `last_checked_at`, `next_check_at`,
`updated_at`, `subtitle_fetched_at`, `fail_count`, `fail_reason`,
`recheck_*`, `last_run_id` or `refetch_after`: a nightly check touches those
on programmes whose content has not changed by one byte, and the spec
requires that such a check leave the 2014 archive alone. Those columns are
crawl bookkeeping, they are in neither the archive nor the digest, and the
crawl recreates them.

`ignored` is also absent, from the digest AND from the archive: it is a
mirror of the `ignores` table, which is in the daily dump (K14, "Ignores are
keyed by NRK's own ids, so they survive a rebuild"). Archiving it would make
"ignore one show" rewrite up to thirty archives, and
`scripts/restore_archives.py` re-applies the ignores from the table anyway.

The show, season and category rows ride along as CONTEXT and are not in the
digest, for the same churn reason: a show's derived state changes when any of
its episodes changes, and digesting it would rewrite every year that show
ever ran. The consequence is honest and worth writing down — the show row in
an archive is the row as it stood the last time THAT YEAR changed, so a
restore takes each show from the archive with the newest `updated_at`.

The one thing the digest cannot see is a track list that changed while the
subtitle file stayed byte-identical. Covering it would mean reading and
hashing every stored `tracks/*.json.gz` on every "Back up now" — around
200,000 gzip reads for a full catalogue — to catch a case NRK produces
roughly never. The cost was judged not worth paying; the stale track list
corrects itself the next time anything in that year changes.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import itertools
import json
import os
import tarfile
import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterator

from sqlalchemy import func, select

import paths
import settings as settings_mod
from db.models import ArchiveYear, Category, Programme, Season, Show
from subs import store as subs_store

#: Bumped when the layout inside the archive changes in a way an older
#: reader cannot handle. It is part of the digest, so raising it rewrites
#: every archive once — which is the point.
FORMAT = 1

PREFIX = "kvern-"
SUFFIX = ".tar.gz"

#: A programme with no year at all still has to be archivable, or it would be
#: the one row a restore could not bring back. It goes in year 0, whose file
#: sorts first in the folder and reads as "no year" to a person looking at
#: `kvern-0000.tar.gz`.
NO_YEAR = 0

#: EXACTLY the programme columns that go into the archive and into the
#: digest. See the module docstring for everything deliberately left out.
PROGRAMME_FIELDS = (
    "id", "show_id", "season_id", "title", "original_title",
    "season_number", "episode_number", "dated", "aired_on", "year",
    "duration_seconds", "state", "geo_blocked", "available_from",
    "available_to", "subtitle_url", "subtitle_label", "subtitle_sha256",
    "line_count", "language", "translated",
)

#: Context rows. `updated_at` is carried because it is the tiebreak when the
#: same show appears in thirty archives written at thirty different times.
SHOW_FIELDS = (
    "id", "title", "category_id", "description", "image_url",
    "original_title", "kind", "series_type", "year_from", "year_to",
    "state", "language", "translated", "seasons_pending", "updated_at",
)
SEASON_FIELDS = ("id", "show_id", "nrk_id", "title", "number", "sort_index", "fetched")
#: Only enough for a show's foreign key to land. The operator's two orders and
#: two switches are their own data and come from the daily dump; a restore
#: creates a missing category and never touches one that is already there.
CATEGORY_FIELDS = ("id", "name")


class ArchiveError(RuntimeError):
    """A broken or unreadable archive. Raised rather than returning a partial
    answer, because a half-read archive silently restoring half a year is the
    exact failure this whole file exists to prevent."""


# --------------------------------------------------------------------------
# Where the files are
# --------------------------------------------------------------------------


def archive_dir(directory=None) -> Path:
    """The folder, created if it is not there.

    ONE WAY TO CONFIGURE IT: `KVERN_ARCHIVE_DIR`, read in `paths.py` (D151).
    The `directory` argument is not a second setting — it is how a caller
    points one RUN somewhere else, which is what `restore_archives --dir`
    does when the archives have been copied off the server.
    """
    path = Path(directory) if directory is not None else paths.ARCHIVE_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def archive_path(year: int, directory=None) -> Path:
    return archive_dir(directory) / f"{PREFIX}{int(year):04d}{SUFFIX}"


def _tmp_path(year: int, directory=None) -> Path:
    """Beside the real file, so the `os.replace` at the end is atomic — a
    rename across filesystems is a copy, and a copy can be interrupted.

    The leading dot keeps a half-written archive out of `kvern-*.tar.gz`, so
    nothing counts it, reads it or copies it off the server. The pid keeps
    two processes from writing the same temporary file; there should only
    ever be one (the crawler), and this makes a second one fail on its own
    file rather than corrupt the first one's.
    """
    return archive_dir(directory) / f".{PREFIX}{int(year):04d}{SUFFIX}.{os.getpid()}.tmp"


def existing(directory=None) -> list[Path]:
    """Every finished archive in the folder, oldest year first."""
    return sorted(archive_dir(directory).glob(f"{PREFIX}*{SUFFIX}"))


def year_of(path: Path) -> int | None:
    name = Path(path).name
    if not (name.startswith(PREFIX) and name.endswith(SUFFIX)):
        return None
    try:
        return int(name[len(PREFIX):-len(SUFFIX)])
    except ValueError:
        return None


def _measure(directory=None) -> tuple[int, int]:
    """What is REALLY on disk, by stat — not what this run thinks it wrote.

    The Settings page prints these two numbers, and a run that half-fails
    must make them smaller, not report the total it was aiming for. Reading
    the folder is also what makes a hand-deleted archive visible.
    """
    files = existing(directory)
    return len(files), sum(f.stat().st_size for f in files)


# --------------------------------------------------------------------------
# Rows in, JSON out
# --------------------------------------------------------------------------


def _plain(value):
    """A column value as JSON can hold it, losslessly.

    Dates and datetimes become ISO strings; everything else in the archived
    field sets is already a string, an int, a bool or None.
    """
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def restore_value(model, field: str, value):
    """The inverse of `_plain`, driven by the column's own type rather than
    by a list of field names kept in step by hand."""
    if value is None:
        return None
    column = model.__table__.columns[field]
    kind = column.type.__class__.__name__
    if kind == "DateTime":
        parsed = datetime.fromisoformat(value)
        # A dump taken before timezone awareness, or SQLite, can hand back a
        # naive value. The columns are `timezone=True`, so it is UTC.
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    if kind == "Date":
        return date.fromisoformat(value)
    return value


def _select(model, fields):
    return select(*[getattr(model, f) for f in fields])


def _as_dicts(session, model, fields, statement) -> list[dict]:
    return [
        {f: _plain(v) for f, v in zip(fields, row)}
        for row in session.execute(statement).all()
    ]


def _programmes_of(session, year: int) -> list[dict]:
    """One year's programme rows, in the one order the digest is defined on.

    `coalesce(year, 0)` rather than `ORDER BY year` because Postgres sorts
    NULLs last and SQLite sorts them first, and the digest must not depend on
    which database answered.
    """
    statement = (
        _select(Programme, PROGRAMME_FIELDS)
        .where(func.coalesce(Programme.year, NO_YEAR) == year)
        .order_by(Programme.id)
    )
    return _as_dicts(session, Programme, PROGRAMME_FIELDS, statement)


def digest_of(year: int, programmes: list[dict]) -> str:
    """The fingerprint a year is rewritten on. See the module docstring."""
    payload = json.dumps(
        {"format": FORMAT, "year": int(year), "programmes": programmes},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Planning
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class YearPlan:
    year: int
    digest: str
    programmes: int
    #: The digest recorded for the archive that is on disk, or None when
    #: there is no record of one.
    stored: str | None
    exists: bool
    #: Empty when there is nothing to do; otherwise the reason, in the words
    #: the log and the history use.
    reason: str

    @property
    def needs_write(self) -> bool:
        return bool(self.reason)


def plan(session, directory=None) -> list[YearPlan]:
    """What a backup run would do, without doing any of it.

    THE FILE IS CHECKED, NOT ONLY THE DIGEST. A year whose digest matches but
    whose archive is not on disk is rewritten — otherwise deleting the folder,
    or pointing `KVERN_ARCHIVE_DIR` at an empty mount, would leave kvern
    reporting that everything is backed up while nothing is.
    """
    directory = archive_dir(directory)
    recorded = {row.year: row.content_digest for row in session.scalars(select(ArchiveYear))}

    statement = (
        _select(Programme, PROGRAMME_FIELDS)
        .order_by(func.coalesce(Programme.year, NO_YEAR), Programme.id)
    )
    rows = (
        {f: _plain(v) for f, v in zip(PROGRAMME_FIELDS, row)}
        for row in session.execute(statement).yield_per(1000)
    )

    out: list[YearPlan] = []
    # Streamed a year at a time: a full catalogue is ~200,000 programmes, and
    # holding every one of them in memory to decide what to skip would make
    # the cheapest possible run (nothing changed) the most expensive.
    for year, group in itertools.groupby(rows, key=lambda r: int(r["year"] or NO_YEAR)):
        programmes = list(group)
        digest = digest_of(year, programmes)
        stored = recorded.get(year)
        exists = archive_path(year, directory).is_file()
        if not exists:
            reason = "no archive on disk" if stored is None else "archive is missing"
        elif stored != digest:
            reason = "new or changed programmes" if stored else "never recorded"
        else:
            reason = ""
        out.append(YearPlan(year, digest, len(programmes), stored, exists, reason))
    return out


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------


def _member(name: str, data: bytes) -> tarfile.TarInfo:
    """A tar header with nothing variable in it. See "byte-deterministic"."""
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = 0
    info.mode = 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    return info


def _read_gz(path: Path) -> bytes:
    with gzip.open(path, "rb") as handle:
        return handle.read()


def write_tracks_bytes(programme_id: str, data: bytes) -> None:
    """Put a track list back on the volume as the BYTES the archive holds.

    Not `subs.store.store_tracks`, which takes a dict and re-serialises it:
    a restore that re-serialised would put a different file on disk from the
    one that was archived, and the next backup would see a changed year that
    had not changed. The atomic write is store.py's, for store.py's reason.
    """
    path = paths.tracks_path(programme_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as gz:
            gz.write(data)
    os.replace(tmp, path)


def write_year(session, year: int, directory=None) -> ArchiveYear:
    """Write one year's archive and record it. Returns the `ArchiveYear` row.

    A FAILED WRITE LEAVES THE PREVIOUS ARCHIVE INTACT (spec). Everything goes
    into a temporary file beside the real one, and the real name only ever
    changes by one `os.replace` after the stream has been closed — so the file
    under `kvern-2014.tar.gz` is always a complete archive, at every instant,
    including during a write and after a kill in the middle of one. A failure
    removes the temporary file and raises; nothing is recorded, so the next
    run plans the same year again.

    The caller commits. The row is flushed but not committed here so that
    "the archive is on disk" and "the archive is recorded" land in one
    transaction with whatever else the caller is doing.
    """
    year = int(year)
    directory = archive_dir(directory)
    programmes = _programmes_of(session, year)
    if not programmes:
        raise ArchiveError(f"no programmes in year {year} — nothing to archive")

    digest = digest_of(year, programmes)
    show_ids = sorted({p["show_id"] for p in programmes if p["show_id"]})
    season_ids = sorted({p["season_id"] for p in programmes if p["season_id"]})

    shows = _as_dicts(
        session, Show, SHOW_FIELDS,
        _select(Show, SHOW_FIELDS).where(Show.id.in_(show_ids)).order_by(Show.id),
    ) if show_ids else []
    seasons = _as_dicts(
        session, Season, SEASON_FIELDS,
        _select(Season, SEASON_FIELDS).where(Season.id.in_(season_ids)).order_by(Season.id),
    ) if season_ids else []
    category_ids = sorted({s["category_id"] for s in shows if s["category_id"]})
    categories = _as_dicts(
        session, Category, CATEGORY_FIELDS,
        _select(Category, CATEGORY_FIELDS).where(Category.id.in_(category_ids)).order_by(Category.id),
    ) if category_ids else []

    # Stat'ed BEFORE the manifest is written, because the manifest states the
    # counts and a manifest that overstates what follows is a lie an operator
    # would only find out about during a restore.
    with_original = [p["id"] for p in programmes if paths.original_path(p["id"]).is_file()]
    with_tracks = [p["id"] for p in programmes if paths.tracks_path(p["id"]).is_file()]

    manifest = {
        "format": FORMAT,
        "project": "kvern",
        "year": year,
        "content_digest": digest,
        "programmes": len(programmes),
        "originals": len(with_original),
        "tracks": len(with_tracks),
    }
    catalogue = {
        "categories": categories,
        "shows": shows,
        "seasons": seasons,
        "programmes": programmes,
    }

    root = f"{PREFIX}{year:04d}"
    tmp = _tmp_path(year, directory)
    final = archive_path(year, directory)
    try:
        with open(tmp, "wb") as raw:
            # `filename=""` and `mtime=0`: the gzip header otherwise carries
            # the temporary file's name and the time of day, and the archive
            # would differ from one run to the next for identical content.
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as gz:
                # A STREAM (`w|`), not a seekable tar: a year can be gigabytes
                # and there is nothing to go back and patch.
                with tarfile.open(fileobj=gz, mode="w|") as tar:
                    # These two first, and in this order: the reader is a
                    # single forward pass, because seeking inside a gzip
                    # stream re-decompresses from the beginning every time.
                    for name, payload in (("manifest.json", manifest), ("catalogue.json", catalogue)):
                        data = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1).encode("utf-8")
                        tar.addfile(_member(f"{root}/{name}", data), io.BytesIO(data))
                    for programme_id in with_original:
                        data = subs_store.read_original(programme_id)
                        if data is None:
                            raise ArchiveError(
                                f"{programme_id}: the stored original vanished while {year} was being written"
                            )
                        tar.addfile(_member(f"{root}/originals/{programme_id}.vtt", data), io.BytesIO(data))
                    for programme_id in with_tracks:
                        # The stored BYTES, not `read_tracks()`'s parsed dict:
                        # re-serialising JSON would change what comes back out
                        # of the archive, and "unchanged" is this file's whole
                        # promise.
                        data = _read_gz(paths.tracks_path(programme_id))
                        tar.addfile(_member(f"{root}/tracks/{programme_id}.json", data), io.BytesIO(data))
            raw.flush()
            os.fsync(raw.fileno())
        size = tmp.stat().st_size
        os.replace(tmp, final)
    except BaseException:
        # Including KeyboardInterrupt and SystemExit: a half-written archive
        # left in the folder under any circumstances would be copied off the
        # server as if it were one.
        tmp.unlink(missing_ok=True)
        raise

    row = session.get(ArchiveYear, year)
    if row is None:
        row = ArchiveYear(year=year)
        session.add(row)
    row.content_digest = digest
    row.programmes = len(programmes)
    row.size_bytes = size
    row.written_at = _utcnow()
    session.flush()
    return row


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------


class Reader:
    """One forward pass over an archive.

    `manifest` and `catalogue` are read on entry; `files()` continues the same
    stream from where they left off. There is no random access on purpose —
    see `write_year` for why the gzip stream is read once or not at all.
    """

    def __init__(self, path: Path, tar: tarfile.TarFile):
        self.path = Path(path)
        self._tar = tar
        self.manifest: dict = {}
        self.catalogue: dict = {}

    def _head(self) -> None:
        for name, attribute in (("manifest.json", "manifest"), ("catalogue.json", "catalogue")):
            member = self._tar.next()
            if member is None or not member.name.endswith("/" + name):
                raise ArchiveError(f"{self.path.name}: expected {name} but found {member and member.name}")
            handle = self._tar.extractfile(member)
            if handle is None:
                raise ArchiveError(f"{self.path.name}: {name} is not a file")
            try:
                setattr(self, attribute, json.loads(handle.read().decode("utf-8")))
            except ValueError as exc:
                raise ArchiveError(f"{self.path.name}: {name} is not JSON ({exc})") from exc
        if self.manifest.get("format") != FORMAT:
            raise ArchiveError(
                f"{self.path.name} is format {self.manifest.get('format')}, this build reads {FORMAT}"
            )

    def files(self) -> Iterator[tuple[str, str, bytes]]:
        """`("originals" | "tracks", programme id, bytes)`, in archive order.

        The member name is SPLIT, never used as a path. Nothing here extracts
        anything: the caller writes through `paths`, which validates the
        programme id, so a tampered archive cannot name a file outside the
        volume.
        """
        while True:
            member = self._tar.next()
            if member is None:
                return
            if not member.isfile():
                continue
            parts = member.name.split("/")
            if len(parts) != 3 or parts[1] not in ("originals", "tracks"):
                continue
            kind = parts[1]
            name = parts[2]
            programme_id = name.rsplit(".", 1)[0]
            handle = self._tar.extractfile(member)
            if handle is None:
                continue
            yield kind, programme_id, handle.read()


@contextmanager
def open_archive(path) -> Iterator[Reader]:
    path = Path(path)
    try:
        tar = tarfile.open(path, mode="r|gz")
    except (OSError, tarfile.TarError) as exc:
        raise ArchiveError(f"{path.name} cannot be opened: {exc}") from exc
    try:
        reader = Reader(path, tar)
        reader._head()
        yield reader
    except tarfile.TarError as exc:
        raise ArchiveError(f"{path.name} is damaged: {exc}") from exc
    finally:
        tar.close()


def read_manifest(path) -> dict:
    with open_archive(path) as reader:
        return reader.manifest


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------


def _human(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f} GB"
    if n >= 1_000_000:
        return f"{round(n / 1_000_000)} MB"
    if n >= 1_000:
        return f"{round(n / 1_000)} kB"
    return f"{n} B"


def summary_line(result: dict) -> str:
    """The one line the history and the log get. Says what happened, never
    "up to date" when something failed."""
    files, size = result["files"], _human(result["bytes"])
    if result["failed"]:
        years = ", ".join(str(f["year"]) for f in result["failed"])
        return f"Backup FAILED for {len(result['failed'])} year(s) ({years}) — {files} archives on disk, {size}"
    if result["written"]:
        years = ", ".join(str(w["year"]) for w in result["written"])
        return f"Backup wrote {len(result['written'])} year(s) ({years}) — {files} archives, {size}"
    return f"Backup: nothing changed — {files} archives, {size}"


def run_backup(session, directory=None, log=print) -> dict:
    """Plan, write the years that changed, record what happened. The one
    entry point: `scripts/backup.py` and the crawler both call this.

    CLAIMS THE REQUEST AT THE START. `Setting.backup_requested_at` is cleared
    before the first archive is written, not after the last one — so a second
    "Back up now" pressed DURING a long run is a new request that the next
    tick honours, instead of being swallowed by this one's cleanup. It also
    means a run that dies halfway is not repeated forever by a request that
    was never taken up.

    ALWAYS ENDS AT `idle`, AND NEVER REPORTS A SUCCESS IT DID NOT HAVE. Three
    separate things make that true, because this is the house's recurring
    defect:

      * `archive_state` is reset in a `finally`, so a crash cannot leave the
        Settings page's button disabled for ever;
      * `archive_files` and `archive_bytes` are measured off the FOLDER, so a
        year that failed is simply not counted;
      * `archive_at` — the "last updated" the Settings page prints — is
        advanced only when NOTHING failed. After a half-failed run it still
        reads the last time the archives were genuinely complete.

    Returns a summary; raises nothing. A crawler whose backup hook threw
    would stop crawling, and the operator's record of a failed backup belongs
    in the history, which is what the returned `note` is for.
    """
    directory = archive_dir(directory)
    row = settings_mod.get_settings(session)
    row.archive_state = "working"
    row.backup_requested_at = None
    session.commit()

    written: list[dict] = []
    skipped: list[int] = []
    failed: list[dict] = []
    try:
        plans = plan(session, directory)
        log(f"[archive] {len(plans)} year(s), {sum(1 for p in plans if p.needs_write)} to write")
        for item in plans:
            if not item.needs_write:
                skipped.append(item.year)
                continue
            try:
                record = write_year(session, item.year, directory)
                session.commit()
            except Exception as exc:  # noqa: BLE001 — one bad year must not cost the rest
                session.rollback()
                failed.append({"year": item.year, "error": f"{type(exc).__name__}: {exc}"})
                log(f"[archive] FAILED {item.year}: {type(exc).__name__}: {exc}")
                log(traceback.format_exc())
                continue
            written.append({
                "year": item.year,
                "programmes": record.programmes,
                "bytes": record.size_bytes,
                "why": item.reason,
            })
            log(f"[archive] {item.year}: {record.programmes} programmes, "
                f"{_human(record.size_bytes)} ({item.reason})")
    except Exception as exc:  # noqa: BLE001 — see the docstring: never raise
        session.rollback()
        failed.append({"year": None, "error": f"{type(exc).__name__}: {exc}"})
        log(f"[archive] FAILED before any year could be written: {type(exc).__name__}: {exc}")
        log(traceback.format_exc())
    finally:
        # The folder first, because it needs no database — if the cluster is
        # the thing that went down, these two numbers are still the truth.
        files, total = _measure(directory)
        try:
            row = settings_mod.get_settings(session)
            row.archive_files = files
            row.archive_bytes = total
            if not failed:
                # A run in which nothing needed rewriting still answers the
                # operator's actual question — "are my archives current?" —
                # with yes, as of now. A run that failed answers it with the
                # last date on which they genuinely were.
                row.archive_at = _utcnow()
            row.archive_state = "idle"
            session.commit()
        except Exception as exc:  # noqa: BLE001 — the promise is a summary, never a raise
            session.rollback()
            failed.append({"year": None, "error": f"settings not updated: {type(exc).__name__}: {exc}"})
            log(f"[archive] FAILED to record the run: {type(exc).__name__}: {exc}")

    result = {
        "ok": not failed,
        "written": written,
        "skipped": skipped,
        "failed": failed,
        "files": files,
        "bytes": total,
        "dir": str(directory),
    }
    result["note"] = summary_line(result)
    log(f"[archive] {result['note']}")
    return result

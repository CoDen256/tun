"""
scripts/import_ordbank.py — fill `word_forms` from Norsk Ordbank (design K8).

    python -m scripts.import_ordbank [--force] [--quiet]

TWO FILES, ONE TABLE, AND NEITHER IS REQUIRED. Bokmål and Nynorsk arrive as
two separate Språkbanken exports on the read-only `smia/providers/nbno`
mount (D170's pattern, as ore reads smia's CALST corpus). Each is imported
independently and a MISSING one is reported, never raised: kvern must not
fail to boot because a provider archive is absent. That exact defect class
— a service whose data silently rested on a file nobody had checked was
there — is why `bin/_check_backup_sources.py` exists, and the lesson is
cheap to apply here: without the Nynorsk file, `gjekk` simply finds nothing
and every Bokmål search still works.

IDS CANNOT COLLIDE. Both exports number their lemmas from 1, so `nb:33946`
and `nn:33946` are different words. The prefix is what `paradigm` stores.

RUNS IN THE BOOT PATH, SO IT IS MEASURED, NOT ASSUMED. On the real exports
(1,143,887 Bokmål rows + 584,298 Nynorsk rows), postgres:17 in a container
on this host, 2026-12-22:

    first import, empty table      642,650 + 439,586 = 1,082,236 forms, 14.6 s
    --force over existing rows     the same, 18.0 s (the indexes are there now)
    ordinary boot, nothing to do   0.05 s
    peak RSS of the whole process  77 MB

The last two numbers are the ones that matter. The table is left alone when
it already holds a standard's rows, so the 14.6 s is paid once per
deployment and every later boot costs two `COUNT`s. And memory stays flat
because the tarball members are STREAMED: reading them whole, and
de-duplicating the 1.08 million pairs in a Python set, peaked at 451 MB
instead — which a crawler sharing a 2 GB container with the index cannot
spend. De-duplication is therefore Postgres' job (`SELECT DISTINCT` over a
temporary table it has just `COPY`-ed), not Python's.
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import tarfile
from pathlib import Path

import paths
from db.models import WordForm
from db.session import get_engine
from search import forms as forms_cache

#: Which export belongs to which written standard. Globbed rather than
#: spelled out, so the day Språkbanken publishes a newer dated export it is
#: picked up by dropping the file in — the date is not a constant anywhere in
#: kvern.
STANDARDS = {
    "nb": "*norsk_ordbank_nob*.tar.gz",
    "nn": "*norsk_ordbank_nno*.tar.gz",
}

#: The Bokmål export calls it `fullformsliste.txt`, the Nynorsk one
#: `fullformer_2012.txt`. Same nine tab-separated columns, same header, same
#: Latin-1 encoding — only the member name differs.
_FULLFORM_MEMBER = re.compile(r"(^|/)fullform")

#: A form is kept when it is words and hyphens. Ordbank also lists multi-word
#: entries and abbreviations with full stops, which the tokeniser could never
#: produce from a subtitle line, so they would be dead rows. Measured: this
#: drops 2,265 Bokmål and 2,893 Nynorsk forms.
_NOT_A_FORM = re.compile(r"[^\w-]|_")

#: Rows per `COPY` / `executemany`. Large enough that the per-statement cost
#: disappears, small enough that the buffer stays a few MB.
_CHUNK = 100_000


def _find(directory: Path, pattern: str) -> Path | None:
    matches = sorted(directory.glob(pattern)) if directory.is_dir() else []
    # Newest last: every export is named with its date first, so sorting by
    # name sorts by date.
    return matches[-1] if matches else None


def _pairs(archive: Path, standard: str):
    """Stream `(form, paradigm)` out of one export.

    The member is streamed rather than read whole: `fullformsliste.txt` is
    102 MB of text and the crawler shares a 2 GB container with the index.
    """
    with tarfile.open(archive, "r:gz") as tar:
        member = next((m for m in tar.getmembers() if _FULLFORM_MEMBER.search(m.name)), None)
        if member is None:
            raise FileNotFoundError(f"{archive.name} holds no fullform list")
        handle = tar.extractfile(member)
        if handle is None:
            raise FileNotFoundError(f"{archive.name}:{member.name} is not a file")

        # newline="" so the export's CRLF line endings survive to be stripped
        # here rather than splitting rows in the middle.
        stream = io.TextIOWrapper(handle, encoding="latin-1", newline="")
        header = stream.readline().rstrip("\r\n").split("\t")
        try:
            form_at, lemma_at = header.index("OPPSLAG"), header.index("LEMMA_ID")
        except ValueError:
            raise FileNotFoundError(
                f"{archive.name}:{member.name} is not a Norsk Ordbank full-form list"
            ) from None

        for line in stream:
            line = line.rstrip("\r\n")
            if not line:
                continue
            columns = line.split("\t")
            if len(columns) <= max(form_at, lemma_at):
                continue
            form = columns[form_at].lower()
            if not form or _NOT_A_FORM.search(form):
                continue
            yield form, f"{standard}:{columns[lemma_at]}"


def _load_postgres(connection, standard: str, rows) -> int:
    """`COPY` into a temporary table, then one de-duplicating insert.

    The duplicates are real and numerous — Ordbank lists a form once per
    paradigm and inflection number, so 1,143,887 Bokmål rows carry 642,650
    distinct `(form, paradigm)` pairs. De-duplicating in Python costs a
    1 million entry set; letting Postgres do it costs nothing extra on top of
    the sort it is already good at.
    """
    with connection.cursor() as cur:
        cur.execute(
            "CREATE TEMP TABLE _ordbank_in (form text, paradigm text) ON COMMIT DROP"
        )
        total = 0
        buffer = io.StringIO()
        held = 0
        for form, paradigm in rows:
            # No escaping table: the forms are letters and hyphens by now,
            # and the paradigm is a prefix plus digits. Neither can contain
            # a tab, a newline or a backslash.
            buffer.write(f"{form}\t{paradigm}\n")
            held += 1
            if held >= _CHUNK:
                buffer.seek(0)
                cur.copy_expert("COPY _ordbank_in FROM STDIN", buffer)
                total += held
                buffer, held = io.StringIO(), 0
        if held:
            buffer.seek(0)
            cur.copy_expert("COPY _ordbank_in FROM STDIN", buffer)
            total += held

        cur.execute("DELETE FROM word_forms WHERE paradigm LIKE %s", (f"{standard}:%",))
        cur.execute(
            "INSERT INTO word_forms (form, paradigm) "
            "SELECT DISTINCT form, paradigm FROM _ordbank_in"
        )
        return cur.rowcount


def _load_generic(engine, standard: str, rows) -> int:
    """Everything that is not Postgres — which in practice is the SQLite file
    the tests use.

    `INSERT OR IGNORE`-style de-duplication is left to the unique constraint,
    and the primary key is supplied explicitly because SQLite only
    auto-increments a column declared exactly `INTEGER PRIMARY KEY`, and
    `word_forms.id` is a `BIGINT`.
    """
    from sqlalchemy import delete, func, insert, select

    table = WordForm.__table__
    inserted = 0
    with engine.begin() as connection:
        connection.execute(delete(table).where(table.c.paradigm.like(f"{standard}:%")))
        next_id = (connection.execute(select(func.max(table.c.id))).scalar() or 0) + 1

        statement = insert(table).prefix_with("OR IGNORE")
        batch: list[dict] = []
        for form, paradigm in rows:
            batch.append({"id": next_id, "form": form, "paradigm": paradigm})
            next_id += 1
            if len(batch) >= _CHUNK:
                connection.execute(statement, batch)
                batch = []
        if batch:
            connection.execute(statement, batch)

        inserted = connection.execute(
            select(func.count()).select_from(table).where(table.c.paradigm.like(f"{standard}:%"))
        ).scalar_one()
    return inserted


def _existing(engine, standard: str) -> int:
    from sqlalchemy import func, select

    table = WordForm.__table__
    with engine.connect() as connection:
        return connection.execute(
            select(func.count()).select_from(table).where(table.c.paradigm.like(f"{standard}:%"))
        ).scalar_one()


def run(directory: Path | None = None, force: bool = False, log=print) -> dict[str, object]:
    """Import every export present. Returns what happened, per standard.

    Idempotent in the cheapest possible way: a standard whose rows are
    already in the table is left completely alone unless `--force`. That is
    what makes this safe to call on every boot.
    """
    directory = Path(directory) if directory is not None else paths.ORDBANK_DIR
    engine = get_engine()
    WordForm.__table__.create(engine, checkfirst=True)

    result: dict[str, object] = {"imported": [], "skipped": [], "missing": [], "rows": {}}

    for standard, pattern in STANDARDS.items():
        archive = _find(directory, pattern)
        if archive is None:
            # NOT an error. See the module docstring.
            result["missing"].append(standard)
            log(f"[ordbank] {standard}: no export in {directory} — skipping")
            continue

        held = _existing(engine, standard)
        if held and not force:
            result["skipped"].append(standard)
            result["rows"][standard] = held
            log(f"[ordbank] {standard}: already imported, {held:,} forms — leaving it alone")
            continue

        rows = _pairs(archive, standard)
        if engine.dialect.name == "postgresql":
            connection = engine.raw_connection()
            try:
                count = _load_postgres(connection, standard, rows)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            finally:
                connection.close()
        else:
            count = _load_generic(engine, standard, rows)

        result["imported"].append(standard)
        result["rows"][standard] = count
        log(f"[ordbank] {standard}: {count:,} forms from {archive.name}")

    # A process that has already answered a search holds forms from before
    # this import. Dropping them is cheaper than reasoning about which are
    # still right.
    forms_cache.invalidate()

    done = result["imported"] or result["skipped"]
    log(
        "[ordbank] word forms available for: "
        + (", ".join(sorted(done)) if done else "NOTHING — no export found")
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Import Norsk Ordbank into kvern's word_forms.")
    parser.add_argument(
        "--dir", default=None, help=f"where the exports live (default {paths.ORDBANK_DIR})"
    )
    parser.add_argument(
        "--force", action="store_true", help="re-import a standard that is already in the table"
    )
    parser.add_argument("--quiet", action="store_true", help="say nothing on success")
    args = parser.parse_args()

    result = run(args.dir, force=args.force, log=(lambda *a: None) if args.quiet else print)
    # Nothing at all to search with is worth a non-zero exit for a human
    # running this by hand; the boot path calls run() and ignores it.
    return 0 if (result["imported"] or result["skipped"]) else 1


if __name__ == "__main__":
    sys.exit(main())

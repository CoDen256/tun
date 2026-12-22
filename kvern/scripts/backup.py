"""
scripts/backup.py — write the yearly archives.

    python -m scripts.backup [--dir PATH] [--plan]

ONE IMPLEMENTATION, TWO CALLERS. This is a command line around
`archive.yearly.run_backup(session)` and nothing else. The crawler calls the
same function when it sees `Setting.backup_requested_at` — design K14 gives
the archives one writer (`kvern-crawler`, the only process that touches the
`kvern_data` volume), and a second copy of the logic here would be a second
writer with different ideas about what "unchanged" means.

So the "Back up now" button and this command do exactly the same work, and
the rule that only changed years are rewritten holds whichever one ran.

EXIT CODE 1 WHEN ANY YEAR FAILED. A backup command that prints a problem and
exits 0 is the failure-reports-success shape this ecosystem keeps finding;
anything scripting this (cron, an operator's `&&`) has to be able to tell.

**It makes no network call.** Nothing here imports an HTTP client, which is
the cheapest way to keep that true — the archives are built from the database
and the stored files, which is the same reason a restore needs no request to
NRK either.
"""

from __future__ import annotations

import argparse
import sys

from archive import yearly
from db.session import get_sessionmaker


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Write one compressed archive per programme year. Makes no network call."
    )
    parser.add_argument(
        "--dir", metavar="PATH", default=None,
        help="write to this folder instead of KVERN_ARCHIVE_DIR (for a copy on another mount)",
    )
    parser.add_argument(
        "--plan", action="store_true",
        help="print what would be written and write nothing",
    )
    args = parser.parse_args()

    session = get_sessionmaker()()
    try:
        if args.plan:
            directory = yearly.archive_dir(args.dir)
            plans = yearly.plan(session, directory)
            print(f"[backup] {directory}")
            for item in plans:
                mark = item.reason or "unchanged"
                print(f"  {item.year:>4}  {item.programmes:>7,} programmes  {mark}")
            todo = [p for p in plans if p.needs_write]
            print(f"[backup] {len(todo)} of {len(plans)} year(s) would be written")
            return 0

        result = yearly.run_backup(session, args.dir)
    finally:
        session.close()

    for item in result["written"]:
        print(f"  wrote {item['year']}: {item['programmes']:,} programmes ({item['why']})")
    for item in result["failed"]:
        print(f"  FAILED {item['year']}: {item['error']}", file=sys.stderr)
    print(f"[backup] {result['note']}")
    print(f"[backup] {len(result['skipped'])} year(s) were already up to date")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

"""
`python -m tests.seed_world` — the mockup's world, into a running kvern.

A thin command around `tests.fixtures.seed`, so `bin/seed-mockup-world` has
something to call and there is still only one definition of what that world
is. It writes; it never reads NRK.
"""

from __future__ import annotations

import argparse
import sys

from db.session import get_sessionmaker
from tests.fixtures import seed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--art-base",
        default="",
        help="where the stand-in serves the pictures; empty leaves plain tiles",
    )
    args = parser.parse_args()
    with get_sessionmaker()() as session:
        summary = seed(session, art_base=args.art_base)
    print(f"[seed] {summary['shows']} shows, {summary['programmes']} programmes, "
          f"{summary['lines']} lines indexed", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

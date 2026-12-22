"""
scripts/bootstrap.py — kvern-backend's entrypoint (`CMD` in the Dockerfile).

SERVE BEFORE YOU MIGRATE (D157, libs/pyservice/bootstrap.py): bind the port
first, run `alembic upgrade head` in a background thread with retry, and let
every page load throughout. A database outage degrades kvern to "search is
unavailable" on a page that still renders — it does not take the zone away,
which is what the crash-looping alternative did to two zones before D157.

THE WORD-FORM TABLE comes up with the schema, in the same background thread
and after it: it is read from a read-only provider mount, it takes a few
seconds, and until it is there a search still works — it simply finds fewer
forms. So it is NOT part of readiness. A missing provider archive must never
be the reason kvern will not start; that is the exact defect class
`bin/_check_backup_sources.py` exists for.

THE CRAWLER IS A DIFFERENT PROCESS (design K1) and has its own entrypoint,
`scripts/crawler.py`. Nothing here ever contacts NRK.
"""

from __future__ import annotations

import os
import sys
import threading

from flask import jsonify
from pyservice.bootstrap import create_bootstrap, health_payload, make_db_check, register_db_guard
from pyservice.migrate import upgrade_head
from sqlalchemy.exc import OperationalError

import paths
from app import app
from db.session import get_engine

PORT = 5059


def _import_word_forms() -> None:
    """Best effort, loudly. Logged either way, so "why does `gikk` not find
    `gå`" has an answer in the service log rather than in a shrug."""
    try:
        from scripts.import_ordbank import run as import_ordbank

        summary = import_ordbank(log=lambda line: print(line, file=sys.stderr, flush=True))
        print(f"[kvern-backend] word forms: {summary}", file=sys.stderr, flush=True)
    except BaseException as err:  # noqa: BLE001 — never fatal, see the docstring
        print(f"[kvern-backend] word forms unavailable: {err}", file=sys.stderr, flush=True)


def main() -> None:
    paths.ensure_dirs()

    def on_ready():
        # Fires once per transition into readiness, so the import is attempted
        # when the schema first exists and again only after an outage — not
        # four times a minute, which is the trap libs/pyservice/bootstrap.py
        # records smia falling into.
        threading.Thread(target=_import_word_forms, name="kvern-wordforms", daemon=True).start()

    boot = create_bootstrap(
        name="kvern-backend",
        prepare=upgrade_head,
        check=make_db_check(get_engine),
        on_ready=on_ready,
    )
    boot.start()

    engine = app.extensions["kvern"]["engine"]

    @app.route("/_health")
    def _health():
        # Ask the database NOW rather than report the last poll: the
        # bootstrap re-checks every 15 s, and a lost cluster would otherwise
        # read "ready" here while every API route already answered 503.
        if boot.db_ready():
            err = boot.probe()
            if err is not None:
                boot.mark_degraded(err)
        body = health_payload(boot)
        # Reported, never part of readiness: an empty index is the state
        # before the first crawl, which is a thing kvern says on the page
        # (design, "States the mockup does not show"), not a fault.
        body["index"] = engine.store.ready()
        body["lines"] = engine.store.num_docs()
        return jsonify(body), (200 if boot.db_ready() else 503)

    # GUARD THE API, NOT THE PAGE. Everything under /api/ needs the database;
    # the page, its assets, the manifest and the icon do not, and the spec
    # requires them to load and say so in one line.
    register_db_guard(app, boot, protect=("/api/",), db_errors=(OperationalError,))

    print(f"kvern — HTTP :{PORT}", flush=True)
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=PORT, threaded=True, debug=debug, use_reloader=False)


if __name__ == "__main__":
    main()

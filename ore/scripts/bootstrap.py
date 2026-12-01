"""
scripts/bootstrap.py — ore-backend's entrypoint (`CMD` in the Dockerfile),
the same mechanism as every Python service (libs/pyservice/bootstrap.py,
D157): bind the port first, then do the slow things in the background.

Two background jobs, two readiness halves:

  CATALOGUE  built once from the read-only corpus mount (catalogue.py). Until
             it exists, /api/v1/catalogue answers 503 "loading" and the page
             shows its skeleton.
  SCHEMA     `alembic upgrade head` for the `ore` database, with retry. Until
             it is ready, the guarded routes below answer 503 and the page
             says results are not being saved — drills still play, because
             the catalogue and the audio never touch the database.

/_health is 200 only when BOTH are ready; anything else is degraded (503).

THE GUARD protects exactly the three database-backed prefixes. Everything
else — the page, its assets, the catalogue, the takes, the audio — is
file-backed and must survive a cluster outage (spec "Database outage").
"""

from __future__ import annotations

import os

from flask import jsonify
from pyservice.bootstrap import create_bootstrap, health_payload, make_db_check, register_db_guard
from pyservice.migrate import upgrade_head
from sqlalchemy.exc import OperationalError

from app import LOADER, app
from db.session import get_engine


def main() -> None:
    LOADER.start()

    boot = create_bootstrap(name="ore-backend", prepare=upgrade_head, check=make_db_check(get_engine))
    boot.start()

    @app.route("/_health")
    def _health():
        # Ask the database NOW rather than report the last poll: the
        # bootstrap's own re-check runs every 15 s, so a lost cluster used to
        # read "ready" here for up to that long while the guarded APIs were
        # already answering 503. One `SELECT 1` (connect timeout 3 s).
        if boot.db_ready():
            err = boot.probe()
            if err is not None:
                boot.mark_degraded(err)
        body = health_payload(boot)
        body["catalogue"] = LOADER.ready()
        if LOADER.ready():
            body["exercises"] = len(LOADER.catalogue.exercises)
        elif LOADER.error is not None:
            body["catalogue_error"] = "the catalogue could not be built; see the service log"
        ok = boot.db_ready() and LOADER.ready()
        if not ok:
            body["status"] = "degraded"
        return jsonify(body), (200 if ok else 503)

    register_db_guard(
        app,
        boot,
        protect=("/api/v1/settings", "/api/v1/answers", "/api/v1/progress",
                 "/api/v1/mastery", "/api/v1/pairs/", "/api/v1/mixed-round"),
        db_errors=(OperationalError,),
    )

    print("ore — HTTP :5058", flush=True)
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=5058, threaded=True, debug=debug, use_reloader=False)


if __name__ == "__main__":
    main()

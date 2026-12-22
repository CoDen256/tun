"""
scripts/crawler.py — `python -m scripts.crawler`, the writing half of kvern.

    kvern-backend   serves the API and the UI, read-only          (port 5059)
    kvern-crawler   THIS: NRK, the files, the database, the index (port 5060)

SERVE BEFORE YOU MIGRATE (D157), in the crawler's own shape. The backend's
version of that rule is "bind the port, then bring the schema up in the
background, and let pages degrade"; a crawler has no pages, so the shape here
is:

  1. BIND THE HEALTH PORT FIRST. With Postgres unreachable, `alembic upgrade
     head` exits non-zero — and a container that dies before binding anything
     is a container `restart: unless-stopped` turns into a crash loop
     (measured for mjolnir during the monorepo merge: RestartCount 0 to 9 in
     60 s). Binding first turns a database outage into a visibly DEGRADED
     crawler that recovers on its own.
  2. THE SCHEMA IN A BACKGROUND THREAD, through `libs/pyservice/bootstrap.py`
     — the same `create_bootstrap` + `make_db_check` every other service in
     the tun uses, so there is one predicate for "is this service well"
     across the stack and not a bespoke one here.
  3. THE LOOP, once the schema is ready, in the main thread.

NO AUTH ON THIS PORT, DELIBERATELY. `libs/pyservice/auth.py` is what guards a
service a human can reach; nothing can reach this one. kvern-crawler
publishes no port at all (`kvern/compose.yaml` has no `ports:` for it and
`compose.override.yaml` publishes only the backend), so the only client
`/_health` has ever had is the container's own health check running inside
the container — which cannot carry a credential anyway. Adding the gate here
would protect nothing and would break the probe.

/_health IS 200 ONLY WHEN BOTH HALVES ARE TRUE: the schema is ready AND the
loop has gone round recently. A crawler whose thread has died or is wedged
inside a request must not read as healthy — that is precisely the quietly
wrong state `docs/08-pitfalls.md` keeps recording, and here it would mean a
crawl that silently stopped two days ago.

ONE GRACEFUL STOP. SIGTERM sets the stop event; the limiter raises out of any
wait it is in (including a 600 s throttle), the loop finishes at the next
programme boundary, and the open runs are closed. Whatever was in flight is
`waiting` in the database and is simply done again — which is what "progress
is the row" buys.
"""

from __future__ import annotations

import os
import signal
import sys
import threading
import time
from pathlib import Path

# `/libs` on PYTHONPATH in the container; the parent directory's `libs/` in a
# native run (`PYTHONPATH=.:../libs`). Same arrangement as every other
# pyservice user.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flask import Flask, jsonify  # noqa: E402

import paths  # noqa: E402
from pyservice import bootstrap as pyboot  # noqa: E402
from pyservice.migrate import upgrade_head  # noqa: E402

SERVICE = "kvern-crawler"

#: Its own port, so the container health check is the same predicate every
#: other service uses rather than a bespoke one. Never published.
HEALTH_PORT = int(os.environ.get("KVERN_CRAWLER_PORT", "5060"))

#: A loop that has not come round in this long is wedged. Generous, because
#: one unit of work can legitimately be a 600 s throttle plus a 20 s timeout
#: plus a retry; anything beyond it is not a slow request.
LOOP_GRACE = 900.0

#: How long the loop sleeps when there is nothing to do (paused, not started,
#: or the catalogue is finished). Short enough that pressing Start feels
#: immediate, long enough that an idle crawler is not a busy loop on the
#: settings row.
IDLE_SECONDS = 2.0


class Beat:
    """The loop's own liveness, in this process.

    NOT the database's `crawler_heartbeat_at`: that one is for the UI and
    stops being written the moment the database goes away, which is exactly
    when the health check must still be able to say "the loop is alive, the
    database is not". Two facts, two places, neither standing in for the
    other.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._at = time.monotonic()
        self.last = "starting"

    def touch(self, what: str | None = None) -> None:
        with self._lock:
            self._at = time.monotonic()
            if what:
                self.last = what

    def age(self) -> float:
        with self._lock:
            return time.monotonic() - self._at

    def what(self) -> str:
        with self._lock:
            return self.last


def build_app(boot, beat: Beat, stop: threading.Event) -> Flask:
    app = Flask(SERVICE)

    @app.get("/_health")
    def health():
        body = pyboot.health_payload(boot)
        age = beat.age()
        alive = (not stop.is_set()) and age < LOOP_GRACE
        body.update({"alive": alive, "beat_age": round(age, 1), "doing": beat.what()})
        if not alive:
            body["detail"] = (
                "the crawl loop has not come round for "
                f"{age:.0f} s — the crawler is not working"
            )
        return jsonify(body), (200 if (boot.db_ready() and alive) else 503)

    return app


def make_crawler(stop: threading.Event):
    """Everything the loop needs, wired together once.

    Imported here and not at module scope so that binding the health port
    cannot be delayed by importing Tantivy, SQLAlchemy and `requests` — the
    whole point of step 1 above.
    """
    from crawl.runner import Crawler
    from nrk.client import NrkClient
    from nrk.limiter import Limiter, settings_state

    paths.ensure_dirs()
    limiter = Limiter(settings_state(), stop=stop)
    client = NrkClient(
        base_url=os.environ.get("KVERN_NRK_BASE", "https://psapi.nrk.no"),
        limiter=limiter,
    )
    crawler = Crawler(client, stop=stop, log=_log, on_backup_requested=_write_archives)
    # The 429 hook: the settings row every request waits on, and the history
    # row the operator reads (spec "NRK asks to slow down").
    client.on_throttle = crawler.note_throttle
    return crawler


def _write_archives(requested_at) -> str:
    """"Back up now" (design K14), granted HERE because this is the one
    process allowed to write to `kvern_data` — the archives and the subtitle
    files must never have two writers (design K2).

    `run_backup` claims the request and owns `archive_state`, so nothing is
    cleared here; a failure is logged and the loop carries on, because a
    crawl must not stop because an archive could not be written.
    """
    from archive.yearly import run_backup
    from db.session import session_scope

    try:
        with session_scope() as session:
            summary = run_backup(session, log=_log)
    except BaseException as err:  # noqa: BLE001 — see the docstring
        _log(f"[kvern-crawler] the archive run failed: {err}")
        return "backup failed"
    failed = summary.get("failed") or []
    written = summary.get("written") or []
    if failed:
        # `archive/yearly.py` is careful about this — it refuses to advance
        # "last updated" after a half-failed run and its `note` says what
        # went wrong. Dropping that note here turned three-of-five into
        # "backed up 3 year(s)", and nothing-at-all into "already up to
        # date": the house's defining defect, one function away from code
        # written specifically to avoid it.
        _log(f"[kvern-crawler] the archive run failed for {len(failed)} year(s): "
             + ", ".join(str(f.get("year", f)) for f in failed[:5]))
        return f"backed up {len(written)} year(s), {len(failed)} failed"
    return f"backed up {len(written)} year(s)" if written else "archives already up to date"


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def loop(crawler, beat: Beat, stop: threading.Event, boot) -> None:
    # `adopt()` closes runs a SIGKILL left open, and it needs the database —
    # so it waits for readiness like everything else. Running it at the top of
    # this function, before the readiness check, made a crawler started
    # against a down database exit 1 with a psycopg2 traceback instead of
    # serving degraded, which is the whole thing D157 exists to prevent.
    adopted = False
    while not stop.is_set():
        if not boot.db_ready():
            # Degraded, not dead: the health check says so and the loop waits
            # for the schema rather than exiting and being restarted into the
            # same outage.
            beat.touch("waiting for the database")
            stop.wait(IDLE_SECONDS)
            continue
        if not adopted:
            try:
                crawler.adopt()
            except Exception as exc:  # noqa: BLE001
                _log(f"[{SERVICE}] could not adopt the open runs: {exc!r}")
                beat.touch("recovering")
                stop.wait(IDLE_SECONDS)
                continue
            adopted = True
        try:
            did = crawler.step()
        except Exception as exc:  # noqa: BLE001 — the backstop, see runner.py
            _log(f"[{SERVICE}] step failed: {exc!r}")
            beat.touch("recovering")
            stop.wait(IDLE_SECONDS * 5)
            continue
        beat.touch(did or "idle")
        if did is None:
            stop.wait(IDLE_SECONDS)
        else:
            _log(f"[{SERVICE}] {did}")


def main() -> int:
    stop = threading.Event()

    # 1. BIND FIRST. `make_server` binds in its constructor, so by the time
    #    the next line runs the port is answering — before alembic, before
    #    the first connection attempt, before anything that can fail.
    from werkzeug.serving import make_server

    from db.session import get_engine

    beat = Beat()
    boot = pyboot.create_bootstrap(
        SERVICE,
        prepare=upgrade_head,
        check=pyboot.make_db_check(get_engine),
    )
    app = build_app(boot, beat, stop)
    server = make_server("0.0.0.0", HEALTH_PORT, app, threaded=True)
    threading.Thread(target=server.serve_forever, name="kvern-crawler-health", daemon=True).start()
    _log(f"[{SERVICE}] health on :{HEALTH_PORT}")

    # 2. THE SCHEMA, in the background, with retry.
    boot.start()

    def shutdown(signum, _frame):
        _log(f"[{SERVICE}] signal {signum}: finishing the programme in progress")
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    # 3. THE LOOP.
    crawler = make_crawler(stop)
    try:
        loop(crawler, beat, stop, boot)
    finally:
        try:
            crawler.close()
        finally:
            server.shutdown()
    _log(f"[{SERVICE}] stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())

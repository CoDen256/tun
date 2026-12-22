"""Shared fixtures. Nothing here talks to NRK or to the real database unless
the test says so: the stand-in and a throwaway index are the default world."""

from __future__ import annotations

import ipaddress
import os
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for path in (ROOT, ROOT.parent / "libs"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# `libs/pyservice/auth.py` refuses to start a service without this (P55), so
# it is set before anything imports `app`.
os.environ.setdefault("INTERNAL_TOKEN", "test")
AUTH = {"Authorization": "Bearer " + os.environ["INTERNAL_TOKEN"]}


@pytest.fixture
def index_dir(tmp_path, monkeypatch):
    """A Tantivy index of its own per test. `KVERN_DATA_DIR` is set too, so a
    module that reaches for `paths.*` cannot touch the real volume."""
    monkeypatch.setenv("KVERN_DATA_DIR", str(tmp_path))
    return tmp_path / "index"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """kvern's Flask app, with its own empty data directory.

    No database and no index: the routes this exercises are the ones that
    must work WITHOUT either (the page, the manifest, the worker, the mark),
    which is the same set the spec requires to survive an outage.
    """
    monkeypatch.setenv("KVERN_DATA_DIR", str(tmp_path))
    import importlib

    import paths

    importlib.reload(paths)
    import app as app_module

    importlib.reload(app_module)
    app_module.app.config.update(TESTING=True)
    return app_module.app.test_client()


@pytest.fixture
def seeded(tmp_path, monkeypatch):
    """A kvern holding the mockup's world, on SQLite and a throwaway index.

    For the tests that are ABOUT something else — the API's shapes, the links
    endpoint — where a Postgres cluster would be a dependency and not a
    subject. The schema comes from `db.models.Base`, never from a second
    definition, and the data from the same `tests/standin/fixture.json` the
    crawler tests use.
    """
    monkeypatch.setenv("KVERN_DATA_DIR", str(tmp_path))
    url = f"sqlite:///{tmp_path / 'kvern.db'}"
    monkeypatch.setenv("DATABASE_URL", url)

    import importlib

    import paths

    importlib.reload(paths)
    import db.session as session_mod

    importlib.reload(session_mod)
    from db.models import Base

    Base.metadata.create_all(session_mod.get_engine())
    from db.models import Setting

    import app as app_module

    importlib.reload(app_module)
    app_module.app.config.update(TESTING=True)

    from tests.fixtures import seed

    with session_mod.get_sessionmaker()() as session:
        session.add(Setting(id=1))
        session.commit()
        summary = seed(session, art_base="http://nrk.example/img")

    client = app_module.app.test_client()
    client.summary = summary
    yield client
    session_mod.reset_engine()


# ---------------------------------------------------------------------------
# NOTHING IN THE TEST SUITE TALKS TO NRK.
#
# It never did — every test points the client at `tests/standin/` — but
# nothing ENFORCED it, and the default in `scripts/crawler.py` is
# `https://psapi.nrk.no`. One forgotten `KVERN_NRK_BASE` in one test, and a
# routine `pytest` run would start crawling a public broadcaster from
# whatever machine it was on. The operator's permission covers kvern
# crawling politely at one request a second; it does not cover a test suite.
#
# So the suite is sealed: a connection to anything that is not this machine
# or the compose network fails, loudly, naming the host. A test that really
# needs the outside world says so with `@pytest.mark.network`, and there is
# no such test today.
# ---------------------------------------------------------------------------

_REAL_CONNECT = socket.socket.connect
_REAL_GETADDRINFO = socket.getaddrinfo


def _is_local(host: str) -> bool:
    if host in ("localhost", "", None):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        # A NAME, not an address. Resolving it to decide would itself be a
        # DNS request to the outside, so a name is simply not local.
        return False
    # Loopback, and the private ranges Docker's own networks live in.
    return address.is_loopback or address.is_private or address.is_link_local


def _refusal(host: str) -> str:
    return (
        f"this test tried to reach {host!r}. The suite never talks to the outside "
        "world — point the NRK client at tests/standin/, or mark the test "
        "@pytest.mark.network if it genuinely must."
    )


@pytest.fixture(autouse=True)
def _no_requests_to_the_world(request, monkeypatch):
    if request.node.get_closest_marker("network"):
        return

    def guarded_lookup(host, port, *args, **kwargs):
        # Caught at the NAME, before the DNS query goes out — which is itself
        # a request to the outside, and which is the only point where the
        # hostname is still known. By `connect` time there is just an IP, and
        # "tried to reach 95.101.171.140" tells nobody anything.
        if isinstance(host, (bytes, bytearray)):
            host = host.decode("utf-8", "replace")
        if isinstance(host, str) and not _is_local(host):
            raise RuntimeError(_refusal(host))
        return _REAL_GETADDRINFO(host, port, *args, **kwargs)

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if isinstance(host, (bytes, bytearray)):
            host = host.decode("utf-8", "replace")
        if isinstance(host, str) and not _is_local(host):
            raise RuntimeError(_refusal(host))
        return _REAL_CONNECT(self, address)

    # Both doors: the name and the address. An IP typed straight into a URL
    # never reaches `getaddrinfo`.
    monkeypatch.setattr(socket, "getaddrinfo", guarded_lookup)
    monkeypatch.setattr(socket.socket, "connect", guarded)

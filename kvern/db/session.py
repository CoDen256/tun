"""
db/session.py — engine/session factory for the `kvern` database.

DATABASE_URL is derived in compose.yaml from POSTGRES_PASSWORD and typed
nowhere (D151/D155): postgresql+psycopg2://kvern:<pw>_kvern@postgres:5432/kvern.
The default below is for a native run against a loopback cluster only.
Same shape as ore/db/session.py.
"""

from __future__ import annotations

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg2://kvern:kvern@localhost:5432/kvern")

_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        # A short connect timeout: with the cluster down, a request that
        # touches the database must fail fast and let the guard answer 503,
        # not hang a search page that could have said so in one line.
        args = {"connect_timeout": 3} if DATABASE_URL.startswith("postgresql") else {}
        _engine = create_engine(DATABASE_URL, future=True, pool_pre_ping=True, connect_args=args)
    return _engine


def get_sessionmaker():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False, class_=Session)
    return _SessionLocal


@contextmanager
def session_scope():
    """A transaction. The crawler writes a programme's result and its state in
    one of these (design K5), which is what makes "neither loses nor repeats
    finished work" true across a kill at any instant."""
    s = get_sessionmaker()()
    try:
        yield s
        s.commit()
    except BaseException:
        s.rollback()
        raise
    finally:
        s.close()


def reset_engine() -> None:
    """Tests point DATABASE_URL at a throwaway database between modules."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None

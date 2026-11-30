"""
db/session.py — engine/session factory for the `ore` database.

DATABASE_URL is derived in compose.yaml from POSTGRES_PASSWORD and typed
nowhere (D151/D155): postgresql+psycopg2://ore:<pw>_ore@postgres:5432/ore.
The default below is for a native run against a loopback cluster only.
Same shape as shadow/db/session.py.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg2://ore:ore@localhost:5432/ore")

_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        # A short connect timeout: with the cluster down, a request that
        # touches the database must fail fast and let the guard answer 503,
        # not hang the drill that was only trying to store one answer.
        args = {"connect_timeout": 3} if DATABASE_URL.startswith("postgresql") else {}
        _engine = create_engine(DATABASE_URL, future=True, pool_pre_ping=True, connect_args=args)
    return _engine


def get_sessionmaker():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False, class_=Session)
    return _SessionLocal

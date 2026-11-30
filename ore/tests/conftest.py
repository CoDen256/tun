"""
Shared fixtures. The catalogue is built ONCE per test session from the real
corpus in the repository (../smia/providers) — the counts the spec names are
facts about that data, so a fixture copy would prove nothing.

The results API runs against SQLite (db/models.py keeps JSON portable), so
no cluster is needed:

    cd ore && python -m pytest        (with ../libs on PYTHONPATH)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "libs"))

os.environ.setdefault("INTERNAL_TOKEN", "test")
AUTH = {"Authorization": "Bearer " + os.environ["INTERNAL_TOKEN"]}


@pytest.fixture(scope="session")
def cat():
    import catalogue
    return catalogue.build(log=lambda m: None, **catalogue.default_paths())


@pytest.fixture()
def db_url(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'ore.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    import db.session as session
    monkeypatch.setattr(session, "DATABASE_URL", url)
    monkeypatch.setattr(session, "_engine", None)
    monkeypatch.setattr(session, "_SessionLocal", None)
    from db.models import Base
    Base.metadata.create_all(session.get_engine())
    return url


@pytest.fixture()
def client(cat, db_url, monkeypatch):
    import app as app_mod
    monkeypatch.setattr(app_mod.LOADER, "catalogue", cat)
    return app_mod.app.test_client()

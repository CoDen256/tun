"""senses-editor-rehaul SR2 / notes-schema "Stored definitions are split
into pills exactly once": the definition-pills migration (a3f9c2d7e1b4), run
for real through alembic against a throwaway database, same pattern as
test_migration_slash_translations.py.

`5b8e2c7d1f43` (the senses model) is the revision right before it — every
note here is seeded already in the post-senses-model shape (`senses`,
`unsorted_examples`, `headword`), with `definition[lang]` still the old
joined string."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

STABBUR_DIR = Path(__file__).resolve().parent.parent
PRE_REVISION = "5b8e2c7d1f43"
REVISION = "a3f9c2d7e1b4"


def _alembic(url: str, *args: str):
    env = dict(os.environ, DATABASE_URL=url)
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=STABBUR_DIR, env=env, capture_output=True, text=True
    )


def _alembic_ok(url: str, *args: str) -> None:
    result = _alembic(url, *args)
    assert result.returncode == 0, result.stderr + result.stdout


@pytest.fixture
def migration_db_url():
    base = make_url(os.environ["DATABASE_URL"])
    name = base.database[: -len("_test")] + "_definition_pills_migration_test"
    url = base.set(database=name)
    maintenance = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with maintenance.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    yield url.render_as_string(hide_password=False)
    with maintenance.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    maintenance.dispose()


def _seed(conn, note_id, type_, senses, rule=None):
    conn.execute(
        text(
            "INSERT INTO notes (id, origin, type, source_lang, text, senses, translations, inflections, "
            "grammar_rule_id, status) VALUES (:id, 'manual', :type, 'no', :id, CAST(:senses AS jsonb), "
            "'[]'::jsonb, '{}'::jsonb, :rule, 'draft')"
        ),
        {"id": note_id, "type": type_, "senses": json.dumps(senses), "rule": rule},
    )


def _note(conn, note_id) -> dict:
    return dict(conn.execute(text("SELECT * FROM notes WHERE id = :id"), {"id": note_id}).mappings().one())


def test_definitions_are_split_into_pills(migration_db_url):
    _alembic_ok(migration_db_url, "upgrade", PRE_REVISION)
    engine = create_engine(migration_db_url)
    with engine.begin() as conn:
        rule = conn.execute(text("INSERT INTO grammar_rule (title, html) VALUES ('r', '<p>r</p>') RETURNING id")).scalar()
        # notes-schema "A migrated D172 sense".
        _seed(conn, "bil", "word", [{
            "definition": {"en": "car / automobile", "de": "jdn./etw. mitnehmen"},
            "examples": [],
        }])
        # Only " / " is split — a bare comma/semicolon/slash survives.
        _seed(conn, "riktig", "word", [{"definition": {"nb": "riktig, korrekt"}, "examples": []}])
        # A pill equal to one already kept (SR1: `a duck` = `duck`) is
        # dropped, case-insensitively, ignoring one leading article/"to".
        _seed(conn, "and", "word", [{"definition": {"en": "a duck / Duck / goose"}, "examples": []}])
        # A hidden value (a grammar note has no senses field in use, SM7)
        # still migrates — this is a sweep over every row, not filtered by type.
        _seed(conn, "regel", "grammar", [{"definition": {"en": "rule / law"}, "examples": []}], rule=rule)
        # A note with no senses at all is untouched.
        _seed(conn, "tom", "word", [])
        before = conn.execute(text("SELECT count(*) FROM notes")).scalar()

    _alembic_ok(migration_db_url, "upgrade", "head")

    with engine.begin() as conn:
        bil = _note(conn, "bil")
        assert bil["senses"] == [{
            "definition": {"en": ["car", "automobile"], "de": ["jdn./etw. mitnehmen"]},
            "examples": [],
        }]
        assert _note(conn, "riktig")["senses"] == [{"definition": {"nb": ["riktig, korrekt"]}, "examples": []}]
        assert _note(conn, "and")["senses"] == [{"definition": {"en": ["a duck", "goose"]}, "examples": []}]
        assert _note(conn, "regel")["senses"] == [{"definition": {"en": ["rule", "law"]}, "examples": []}]
        assert _note(conn, "tom")["senses"] == []
        assert conn.execute(text("SELECT count(*) FROM notes")).scalar() == before
    engine.dispose()


def test_downgrade_joins_the_pills_back(migration_db_url):
    _alembic_ok(migration_db_url, "upgrade", PRE_REVISION)
    engine = create_engine(migration_db_url)
    with engine.begin() as conn:
        _seed(conn, "bil", "word", [{"definition": {"en": "car / automobile"}, "examples": []}])
    _alembic_ok(migration_db_url, "upgrade", REVISION)

    result = _alembic(migration_db_url, "downgrade", "-1")
    assert result.returncode == 0, result.stderr + result.stdout
    with engine.connect() as conn:
        assert _note(conn, "bil")["senses"] == [{"definition": {"en": "car / automobile"}, "examples": []}]
    engine.dispose()


def test_pill_key_ignores_case_and_one_leading_article():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "definition_pills_unit", STABBUR_DIR / "alembic" / "versions" / f"{REVISION}_definition_pills.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.pill_key("A Duck") == module.pill_key("duck") == "duck"
    assert module.pill_key("to turn up") == module.pill_key("Turn up") == "turn up"
    # only ONE leading article is dropped
    assert module.pill_key("the a word") == "a word"
    assert module.split_definition_value("car / automobile") == (["car", "automobile"], True)
    assert module.split_definition_value("jdn./etw. mitnehmen") == (["jdn./etw. mitnehmen"], True)
    assert module.split_definition_value(["already", "a list"]) == (["already", "a list"], False)

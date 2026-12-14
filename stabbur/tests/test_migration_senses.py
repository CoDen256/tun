"""stabbur-senses-model task 1.2 / SM-A01..A06: the senses migration
(5b8e2c7d1f43), run for real through alembic against a throwaway database —
the same pattern as test_migration_examples.py. The database is migrated to
the revision before it, seeded the way the pre-migration schema stored notes
(that is the only reason `lemma` and `examples` appear here), migrated to
head, and checked against the notes-schema scenarios."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

STABBUR_DIR = Path(__file__).resolve().parent.parent
PRE_REVISION = "4a7d9e1c2b36"
REVISION = "5b8e2c7d1f43"


def _alembic(url: str, *args: str) -> subprocess.CompletedProcess:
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
    name = base.database[: -len("_test")] + "_senses_migration_test"
    url = base.set(database=name)
    maintenance = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with maintenance.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    yield url.render_as_string(hide_password=False)
    with maintenance.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    maintenance.dispose()


def _seed(conn, note_id, type_, translations=(), examples=(), lemma=None, rule=None):
    conn.execute(
        text(
            "INSERT INTO notes (id, origin, type, source_lang, text, translations, inflections, examples, "
            "lemma, grammar_rule_id, status) VALUES (:id, 'manual', :type, 'no', :id, CAST(:tr AS jsonb), "
            "'{}'::jsonb, CAST(:ex AS jsonb), :lemma, :rule, 'draft')"
        ),
        {
            "id": note_id,
            "type": type_,
            "tr": json.dumps(list(translations)),
            "ex": json.dumps(list(examples)),
            "lemma": lemma,
            "rule": rule,
        },
    )


def _note(conn, note_id) -> dict:
    return dict(conn.execute(text("SELECT * FROM notes WHERE id = :id"), {"id": note_id}).mappings().one())


def test_senses_migration_folds_exactly_once(migration_db_url):
    _alembic_ok(migration_db_url, "upgrade", PRE_REVISION)
    engine = create_engine(migration_db_url)
    with engine.begin() as conn:
        rule = conn.execute(text("INSERT INTO grammar_rule (title, html) VALUES ('r', '<p>r</p>') RETURNING id")).scalar()
        # SM-A01
        _seed(conn, "bil", "word",
              [{"lang": "en", "text": "car"}, {"lang": "en", "text": "automobile"}, {"lang": "de", "text": "Auto"}],
              ["Bilen er rød.", "Jeg kjører bil."])
        # SM-A02
        _seed(conn, "i det hele tatt", "expression", [{"lang": "en", "text": "at all"}])
        # SM-A03
        _seed(conn, "tom", "word")
        # SM-A04
        _seed(conn, "hei", "listening", [{"lang": "en", "text": "hello"}], ["Hei!"])
        _seed(conn, "uttale", "pronunciation", [{"lang": "de", "text": "Aussprache"}], ["Si det høyt."])
        _seed(conn, "regel", "grammar", [{"lang": "en", "text": "a rule"}], ["Jeg har ikke tid."], rule=rule)
        # SM-A05
        _seed(conn, "kaste", "word", lemma="kaste")
        # Examples but no translation: still exactly one sense (SM10).
        _seed(conn, "bare eksempel", "word", examples=["Bare et eksempel."])
        before = conn.execute(text("SELECT count(*) FROM notes")).scalar()

    _alembic_ok(migration_db_url, "upgrade", REVISION)

    with engine.begin() as conn:
        columns = {r[0] for r in conn.execute(text(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'notes'"
        ))}
        assert {"headword", "senses", "unsorted_examples"} <= columns
        assert not {"lemma", "examples"} & columns

        bil = _note(conn, "bil")
        assert bil["senses"] == [{
            "definition": {"en": "car / automobile", "de": "Auto"},
            "examples": [{"nb": "Bilen er rød."}, {"nb": "Jeg kjører bil."}],
        }]
        assert bil["translations"] == []
        assert bil["unsorted_examples"] == []

        expr = _note(conn, "i det hele tatt")
        assert expr["senses"] == [{"definition": {"en": "at all"}, "examples": []}]
        assert expr["translations"] == []

        assert _note(conn, "tom")["senses"] == []

        hei = _note(conn, "hei")
        assert hei["translations"] == [{"lang": "en", "text": "hello"}]
        assert hei["senses"] == [] and hei["unsorted_examples"] == []
        assert "Hei!" not in json.dumps(hei, default=str)
        assert _note(conn, "uttale")["translations"] == [{"lang": "de", "text": "Aussprache"}]
        regel = _note(conn, "regel")
        assert regel["translations"] == [{"lang": "en", "text": "a rule"}]
        assert "Jeg har ikke tid." not in json.dumps(regel, default=str)

        assert _note(conn, "kaste")["headword"] == "kaste"

        assert _note(conn, "bare eksempel")["senses"] == [
            {"definition": {}, "examples": [{"nb": "Bare et eksempel."}]}
        ]

        # SM-A06: nothing deleted.
        assert conn.execute(text("SELECT count(*) FROM notes")).scalar() == before
    engine.dispose()


def test_senses_migration_downgrade_refuses_and_changes_nothing(migration_db_url):
    _alembic_ok(migration_db_url, "upgrade", PRE_REVISION)
    engine = create_engine(migration_db_url)
    with engine.begin() as conn:
        _seed(conn, "bil", "word", [{"lang": "en", "text": "car"}], ["Bilen er rød."], lemma="bil")
    _alembic_ok(migration_db_url, "upgrade", REVISION)
    with engine.connect() as conn:
        snapshot = _note(conn, "bil")

    result = _alembic(migration_db_url, "downgrade", "-1")
    assert result.returncode != 0
    assert "one-way" in (result.stderr + result.stdout)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REVISION
        assert _note(conn, "bil") == snapshot
    engine.dispose()


def test_fold_is_the_sm10_rule():
    spec = importlib.util.spec_from_file_location(
        "senses_migration", STABBUR_DIR / "alembic" / "versions" / f"{REVISION}_senses_model.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fold = module.fold_into_sense
    assert fold([], []) is None
    assert fold([{"lang": "en", "text": "  "}], ["  "]) is None
    assert fold([{"lang": "en", "text": "a"}, {"lang": "de", "text": "b"}, {"lang": "en", "text": "c"}], []) == {
        "definition": {"en": "a / c", "de": "b"},
        "examples": [],
    }
    # a language code is lowercased and trimmed: `EN` and `en` are one key
    assert fold([{"lang": "EN ", "text": "a"}, {"lang": "en", "text": "b"}, {"lang": " Fr", "text": "c"}], []) == {
        "definition": {"en": "a / b", "fr": "c"},
        "examples": [],
    }


def test_settings_migration_carries_prefill_timing(migration_db_url):
    """4a7d9e1c2b36: Triage's old `prefill_timing` becomes
    prefill_prefs.on_open.triage; the examples settings are dropped."""
    _alembic_ok(migration_db_url, "upgrade", "d94c7e2b5a81")
    engine = create_engine(migration_db_url)
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO settings (id, provider_prefs, prefill_timing, examples_count) VALUES (1, '{}'::jsonb, 'on_demand', 4)"
        ))
    _alembic_ok(migration_db_url, "upgrade", PRE_REVISION)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT * FROM settings")).mappings().one()
        assert row["prefill_prefs"] == {"on_open": {"triage": False}}
        assert "prefill_timing" not in row and "examples_count" not in row
    _alembic_ok(migration_db_url, "downgrade", "d94c7e2b5a81")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT prefill_timing FROM settings")).scalar() == "on_demand"
    engine.dispose()

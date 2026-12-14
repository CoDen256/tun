"""The logic that exists once in Python and once in ui.js, held to ONE set of
test vectors (stabbur-senses-model fix #12). Each JS copy is cut out of
ui.js and run under node, so a drift in either file fails here.

Skipped when `node` is not on PATH (the backend image has none; run from the
host, as the rest of the suite is)."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import settings_store
import similarity
from db.models import NOTE_TYPE_FIELDS

STABBUR_DIR = Path(__file__).resolve().parents[1]
UI_JS = (STABBUR_DIR / "ui" / "ui.js").read_text()

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _run_node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _cut(start_marker: str, end_marker: str) -> str:
    i = UI_JS.index(start_marker)
    j = UI_JS.index(end_marker, i)
    return UI_JS[i:j]


IDENTITY_VECTORS = [
    "et hus", "Huset", "å vaske", "vaske seg", "å glede seg", "Det går bra!", "  en   stol. ",
    "den", "", "å", "ei bok", "Å Stille Opp", "ta opp", "en tank", "hva... heter du?", "snø_mann",
    "æøå ÆØÅ", "det", "seg", "å seg",
]


@needs_node
def test_identity_key_matches_the_python_rule_on_every_vector():
    js = _cut("function identityKey(v) {", "const X = {") + "\nconsole.log(JSON.stringify(%s.map(identityKey)));" % json.dumps(IDENTITY_VECTORS)
    assert _run_node(js) == [similarity.identity_key(v) for v in IDENTITY_VECTORS]


@needs_node
def test_type_fields_equal_note_type_fields():
    js = _cut("const TYPE_FIELDS = {", "// A note's one-line gloss") + "\nconsole.log(JSON.stringify(TYPE_FIELDS));"
    assert _run_node(js) == {t: list(f) for t, f in NOTE_TYPE_FIELDS.items()}


@needs_node
def test_default_settings_sections_equal_section_defaults():
    js = _cut("const DEFAULT_SETTINGS = {", "const settings = () =>") + "\nconsole.log(JSON.stringify(DEFAULT_SETTINGS));"
    ui = _run_node(js)
    for section, expected in settings_store.SECTION_DEFAULTS.items():
        got = ui[section]
        if section == "definitions":
            # the per-provider languages are filled at read time on the server
            assert got["languages"] == {}
            got = {**got, "languages": expected["languages"]}
        assert got == expected, section


def _load_migration(filename: str, name: str):
    path = STABBUR_DIR / "alembic" / "versions" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _migration_fold():
    return _load_migration("5b8e2c7d1f43_senses_model.py", "senses_migration_vec").fold_into_sense


def test_import_fold_is_the_migrations_fold():
    """scripts/import/push.py loads the migration's own function, then
    splits the fold's " / " join into pills the same way the
    definition-pills migration (a3f9c2d7e1b4) splits a pre-existing note
    (senses-editor-rehaul SR1/SR2) — an imported note looks like a migrated
    one either way."""
    import sys

    sys.path.insert(0, str(STABBUR_DIR / "scripts" / "import"))
    try:
        import push
    finally:
        sys.path.pop(0)
    fold = _migration_fold()
    split_senses = _load_migration("a3f9c2d7e1b4_definition_pills.py", "definition_pills_vec").split_senses
    vectors = [
        ([{"lang": "en", "text": "a"}, {"lang": "EN ", "text": "b"}, {"lang": "de", "text": "c"}], ["Hei.", " ", 3]),
        ([], []),
        ([{"lang": "", "text": "x"}], []),
    ]
    for translations, examples in vectors:
        sense = fold(translations, examples)
        expected, _changed = split_senses([sense] if sense else [])
        assert push._fold_meaning("word", translations, examples)["senses"] == expected


def test_definition_languages_validation_is_per_provider():
    import settings_store

    ok = {"languages": {"dictcc_api": ["en"], "google": ["nb", "de"]}}
    assert settings_store.validate_section("definitions", ok) is None
    assert "unknown provider" in settings_store.validate_section("definitions", {"languages": {"x": ["en"]}})
    assert "unknown language" in settings_store.validate_section("definitions", {"languages": {"google": ["fr"]}})
    assert "unknown language" in settings_store.validate_section("definitions", {"languages": {"kaikki": ["de"]}})

"""
tests/test_forms.py — task 3.1's "Verify: `gikk` gives `gå`, `gått` and
`gjekk`; `hunden` gives `hunder` and `hundar`".

AGAINST THE REAL ORDBANK, NOT A FIXTURE. Design K8's examples are claims
about what Norsk Ordbank actually contains — that `gikk` and `gå` share a
lemma, that `var` is two different words at once. A hand-made fixture would
prove only that the fixture was written to agree with the design, which is
exactly the claim in doubt. So this module imports the real Språkbanken
exports from `smia/providers/nbno` through the real importer.

THE DATABASE IS A THROWAWAY SQLITE FILE. `db/models.py` is the single schema
definition and is imported as such — only `word_forms` is created from it,
because the catalogue tables use `JSONB`, which SQLite cannot render. That
is a property of the OTHER tables, not of this one.

Measured: the whole module, including importing 642,650 Bokmål and 439,586
Nynorsk forms into SQLite, takes about 9 s.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import db.session as db_session
import paths
from db.models import WordForm
from scripts import import_ordbank
from search import forms as forms_module
from search.forms import forms_for, forms_of

#: Where the read-only provider mount is in a container (`paths.ORDBANK_DIR`,
#: `/providers/nbno`) and where it is in the working tree. Tests run natively,
#: so they fall back to the tree rather than hard-coding either.
_TREE = Path(__file__).resolve().parent.parent.parent / "smia" / "providers" / "nbno"
ORDBANK_DIR = paths.ORDBANK_DIR if paths.ORDBANK_DIR.is_dir() else _TREE


def _has(standard: str) -> bool:
    return ORDBANK_DIR.is_dir() and bool(list(ORDBANK_DIR.glob(import_ordbank.STANDARDS[standard])))


HAS_BOKMAL = _has("nb")
HAS_NYNORSK = _has("nn")

needs_bokmal = pytest.mark.skipif(
    not HAS_BOKMAL,
    reason=f"no Bokmål Norsk Ordbank export in {ORDBANK_DIR} — design K8 cannot be checked",
)
needs_nynorsk = pytest.mark.skipif(
    not HAS_NYNORSK,
    reason=(
        f"no Nynorsk Norsk Ordbank export in {ORDBANK_DIR} — kvern works without it, "
        "but K8's Nynorsk examples cannot be checked"
    ),
)


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    """One throwaway SQLite file for the whole module.

    `db/session.py` reads DATABASE_URL at import time into a module global,
    so it is re-pointed here and the engine reset — the same hook
    `reset_engine()` exists for.
    """
    path = tmp_path_factory.mktemp("forms") / "kvern-test.db"
    previous = db_session.DATABASE_URL
    db_session.DATABASE_URL = f"sqlite:///{path}"
    db_session.reset_engine()
    forms_module.invalidate()

    WordForm.__table__.create(db_session.get_engine(), checkfirst=True)
    if HAS_BOKMAL or HAS_NYNORSK:
        import_ordbank.run(ORDBANK_DIR, force=True, log=lambda *a: None)

    s = db_session.get_sessionmaker()()
    try:
        yield s
    finally:
        s.close()
        db_session.DATABASE_URL = previous
        db_session.reset_engine()
        forms_module.invalidate()


@pytest.fixture(autouse=True)
def _clear_cache():
    """Each test starts cold, so no test can pass on another's cached answer."""
    forms_module.invalidate()
    yield


# --- the importer ----------------------------------------------------------


@needs_bokmal
def test_the_import_filled_the_table(session):
    from sqlalchemy import func, select

    table = WordForm.__table__
    bokmal = session.execute(
        select(func.count()).select_from(table).where(table.c.paradigm.like("nb:%"))
    ).scalar_one()
    # Measured against the 2022-02-01 export: 642,650 distinct (form,
    # paradigm) pairs out of 1,143,887 rows. Asserted as a floor, not an
    # equality, so a newer Språkbanken export does not fail the suite.
    assert bokmal > 500_000


@needs_bokmal
def test_paradigms_are_prefixed_so_the_two_exports_cannot_collide(session):
    """Both exports number their lemmas from 1, so `nb:33946` and `nn:33946`
    are different words."""
    forms = forms_of(session, "gikk")
    rows = session.execute(
        WordForm.__table__.select().where(WordForm.__table__.c.form == "gikk")
    ).all()
    assert rows and all(row.paradigm.startswith(("nb:", "nn:")) for row in rows)
    assert forms[0] == "gikk"


@needs_bokmal
def test_a_second_import_changes_nothing(session):
    """Idempotent, which is what makes it safe in the boot path."""
    before = forms_of(session, "gikk")
    result = import_ordbank.run(ORDBANK_DIR, log=lambda *a: None)
    assert result["imported"] == []
    assert sorted(result["skipped"]) == sorted(s for s in ("nb", "nn") if _present(s))
    forms_module.invalidate()
    assert forms_of(session, "gikk") == before


def _present(standard: str) -> bool:
    return HAS_BOKMAL if standard == "nb" else HAS_NYNORSK


def test_the_importer_survives_a_missing_export(tmp_path):
    """kvern must not fail to boot because a provider archive is absent —
    the defect class `bin/_check_backup_sources.py` exists to catch."""
    result = import_ordbank.run(tmp_path, log=lambda *a: None)
    assert sorted(result["missing"]) == ["nb", "nn"]
    assert result["imported"] == [] and result["skipped"] == []


# --- design K8's own examples ----------------------------------------------


@needs_bokmal
def test_gikk_gives_gaa_and_gaatt(session):
    """Design K8, first example. A stemmer cannot do this, which is the whole
    reason Ordbank is here."""
    forms = forms_of(session, "gikk")
    assert "gå" in forms and "gått" in forms
    assert "går" in forms


@needs_bokmal
def test_the_dictionary_layer_does_not_drop_noise(session):
    """K8 says `gåtte` "would only be noise" and must not be shown — but that
    filtering needs the corpus, so it belongs to the search layer. This layer
    is the dictionary alone and returns it."""
    assert "gåtte" in forms_of(session, "gå")


@needs_bokmal
def test_hunden_gives_hunder(session):
    assert "hunder" in forms_of(session, "hunden")


@needs_bokmal
def test_var_brings_both_er_and_varer(session):
    """K8's third example: a spelling shared by several words brings all
    their forms. `var` is the preterite of `være` AND the noun `var`."""
    forms = forms_of(session, "var")
    assert "er" in forms, "var is the preterite of være"
    assert "varer" in forms, "var is also a noun"


@needs_nynorsk
def test_gjekk_gives_gaa_and_gaatt(session):
    forms = forms_of(session, "gjekk")
    assert "gå" in forms and "gått" in forms


@needs_nynorsk
def test_hundar_and_hundane_are_forms_of_the_same_word(session):
    assert "hundane" in forms_of(session, "hundar")
    assert "hundar" in forms_of(session, "hundane")


@needs_nynorsk
def test_hunden_reaches_the_nynorsk_forms_too(session):
    """`hunden` is a form in BOTH standards, so it belongs to a Bokmål
    paradigm and a Nynorsk one, and brings the forms of each."""
    forms = forms_of(session, "hunden")
    assert "hunder" in forms and "hundar" in forms


# --- the contract of the two functions -------------------------------------


@needs_bokmal
def test_the_typed_word_comes_first_and_the_rest_are_stable(session):
    forms = forms_of(session, "gikk")
    assert forms[0] == "gikk"
    assert forms[1:] == sorted(forms[1:])
    forms_module.invalidate()
    assert forms_of(session, "gikk") == forms


@needs_bokmal
def test_an_unknown_word_returns_only_itself(session):
    assert forms_of(session, "kvernkvern") == ["kvernkvern"]
    assert forms_of(session, "Nrk-Super") == ["nrk-super"]


@needs_bokmal
def test_everything_comes_back_lowercased(session):
    assert forms_of(session, "GIKK") == forms_of(session, "gikk")


@needs_bokmal
def test_forms_for_is_one_query_for_a_whole_query(session):
    """A four-word query must not be four round trips — the search box runs
    on every keystroke."""
    words = ["gikk", "hunden", "var", "kvernkvern"]
    counted = _count_queries(session, lambda: forms_for(session, words))
    assert counted == 1


@needs_bokmal
def test_forms_for_agrees_with_forms_of(session):
    words = ["gikk", "hunden", "var"]
    together = forms_for(session, words)
    forms_module.invalidate()
    assert together == {w: forms_of(session, w) for w in words}


@needs_bokmal
def test_forms_for_keys_by_the_word_as_passed(session):
    assert set(forms_for(session, ["GIKK", "gikk"])) == {"GIKK", "gikk"}
    assert forms_for(session, ["GIKK"])["GIKK"][0] == "gikk"


def test_forms_for_handles_nothing(session):
    assert forms_for(session, []) == {}


# --- the cache -------------------------------------------------------------


@needs_bokmal
def test_a_repeated_word_costs_no_second_query(session):
    forms_of(session, "gikk")
    assert _count_queries(session, lambda: forms_of(session, "gikk")) == 0


@needs_bokmal
def test_an_unknown_word_is_cached_too(session):
    """It is asked about on every keystroke that extends it."""
    forms_of(session, "kvernkvern")
    assert _count_queries(session, lambda: forms_of(session, "kvernkvern")) == 0


@needs_bokmal
def test_invalidate_empties_the_cache(session):
    forms_of(session, "gikk")
    assert forms_module.cache_info()["size"] > 0
    forms_module.invalidate()
    assert forms_module.cache_info()["size"] == 0
    assert _count_queries(session, lambda: forms_of(session, "gikk")) == 1


@needs_bokmal
def test_the_cache_does_not_grow_past_its_size(session):
    """A documented bound, so a long session cannot grow without limit."""
    original = forms_module.CACHE_SIZE
    forms_module.CACHE_SIZE = 10
    try:
        forms_module.invalidate()
        for n in range(40):
            forms_of(session, f"ordsomikkjefinst{n}")
        assert forms_module.cache_info()["size"] == 10
    finally:
        forms_module.CACHE_SIZE = original
        forms_module.invalidate()


def _count_queries(session, work) -> int:
    """How many statements `work()` sends. The point of `forms_for`."""
    from sqlalchemy import event

    engine = session.get_bind()
    seen = []

    def before(conn, cursor, statement, *args):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", before)
    try:
        work()
    finally:
        event.remove(engine, "before_cursor_execute", before)
    return len(seen)

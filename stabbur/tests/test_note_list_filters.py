"""note-list-filters NL2, NL4 and NL5 — date ranges, per-column sorts in
either direction, and values-only scoped search with best-match ranking.
Presence filters, paging and the older filter dimensions are already
covered by `test_notes_authoring_paging.py`; this file covers only what
this change added to `/api/notes/authoring`."""

from __future__ import annotations

import datetime

from sqlalchemy import update

from db.models import Note
from db.session import get_sessionmaker
from tests.conftest import AUTH, make_capture


def _create(client, **overrides):
    payload = {"type": "word", "source_lang": "no", "text": "hus"}
    payload.update(overrides)
    resp = client.post("/api/notes", json=payload, headers=AUTH)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _get(client, query=""):
    resp = client.get(f"/api/notes/authoring{query}", headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _texts(body):
    return [n["text"] for n in body["notes"]]


def _set_timestamps(note_id, created_at=None, updated_at=None):
    Session = get_sessionmaker()
    with Session() as db:
        values = {}
        if created_at is not None:
            values["created_at"] = created_at
        if updated_at is not None:
            values["updated_at"] = updated_at
        db.execute(update(Note).where(Note.id == note_id).values(**values))
        db.commit()


# ------------------------------------------------------- NL2: date ranges --

def test_created_from_and_to_are_an_inclusive_day_range(client):
    early = _create(client, text="early")
    mid = _create(client, text="mid")
    late = _create(client, text="late")
    _set_timestamps(early["id"], created_at=datetime.datetime(2026, 11, 1, 23, 0))
    _set_timestamps(mid["id"], created_at=datetime.datetime(2026, 11, 15, 12, 0))
    _set_timestamps(late["id"], created_at=datetime.datetime(2026, 11, 30, 0, 30))

    assert set(_texts(_get(client, "?created_from=2026-11-01&created_to=2026-11-30"))) == {"early", "mid", "late"}
    assert set(_texts(_get(client, "?created_from=2026-11-02&created_to=2026-11-29"))) == {"mid"}
    # `to` is inclusive of the whole day, so the 23:00 timestamp on the 1st
    # still matches `to=2026-11-01`.
    assert set(_texts(_get(client, "?created_to=2026-11-01"))) == {"early"}
    assert set(_texts(_get(client, "?created_from=2026-11-30"))) == {"late"}


def test_updated_range_is_independent_of_created_range(client):
    n = _create(client, text="n")
    _set_timestamps(n["id"], created_at=datetime.datetime(2026, 1, 1), updated_at=datetime.datetime(2026, 12, 1))
    assert _texts(_get(client, "?updated_from=2026-12-01&updated_to=2026-12-01")) == ["n"]
    assert _texts(_get(client, "?updated_from=2026-12-02")) == []
    assert _texts(_get(client, "?created_from=2026-01-01&created_to=2026-01-01")) == ["n"]


def test_a_malformed_date_is_a_400(client):
    resp = client.get("/api/notes/authoring?created_from=not-a-date", headers=AUTH)
    assert resp.status_code == 400


# -------------------------------------------------- NL4: per-column sort --

def test_every_column_sorts_both_directions(client):
    a = _create(client, text="alpha", type="word", pos="substantiv", origin="manual", status="draft")
    cap_id = make_capture("cap-nlf-1")
    b = _create(client, text="beta", type="expression", pos="", origin="capture", status="ready", capture_id=cap_id)
    _set_timestamps(a["id"], created_at=datetime.datetime(2026, 1, 1), updated_at=datetime.datetime(2026, 1, 1))
    _set_timestamps(b["id"], created_at=datetime.datetime(2026, 6, 1), updated_at=datetime.datetime(2026, 6, 1))

    assert _texts(_get(client, "?sort=text_asc")) == ["alpha", "beta"]
    assert _texts(_get(client, "?sort=text_desc")) == ["beta", "alpha"]
    assert _texts(_get(client, "?sort=type_asc")) == ["beta", "alpha"]  # expression < word
    assert _texts(_get(client, "?sort=origin_asc")) == ["beta", "alpha"]  # capture < manual
    assert _texts(_get(client, "?sort=status_asc")) == ["alpha", "beta"]  # draft < ready
    assert _texts(_get(client, "?sort=created_asc")) == ["alpha", "beta"]
    assert _texts(_get(client, "?sort=created_desc")) == ["beta", "alpha"]
    assert _texts(_get(client, "?sort=updated_desc")) == ["beta", "alpha"]


def test_an_unrecognised_sort_is_a_400(client):
    resp = client.get("/api/notes/authoring?sort=bogus_asc", headers=AUTH)
    assert resp.status_code == 400


# ------------------------------------------------------------- NL5: search --

def test_search_is_scoped_by_the_scope_param(client):
    _create(client, text="fyr", senses=[{"definition": {"en": ["a guy"]}, "examples": []}])
    _create(client, text="unrelated", translations=[{"lang": "en", "text": "mentions fyr"}], type="expression")

    # Default (no scope param): every scope, so both match.
    assert set(_texts(_get(client, "?q=fyr"))) == {"fyr", "unrelated"}
    # Restricted to text: only the note whose TEXT contains it.
    assert _texts(_get(client, "?q=fyr&scope=text")) == ["fyr"]
    # Restricted to translations: only the other one.
    assert _texts(_get(client, "?q=fyr&scope=translations")) == ["unrelated"]


def test_search_never_matches_a_stored_key_name(client):
    # "definition" is a key of every sense object, never a value — search
    # must look at string VALUES only (NL5).
    _create(client, text="no-match", senses=[{"definition": {"en": ["hello"]}, "examples": []}])
    assert _texts(_get(client, "?q=definition&scope=senses")) == []


def test_an_unknown_scope_is_a_400(client):
    resp = client.get("/api/notes/authoring?q=x&scope=bogus", headers=AUTH)
    assert resp.status_code == 400


def test_best_match_ranks_exact_then_prefix_then_contains(client):
    _create(client, text="ta fyr")
    _create(client, text="fyre")
    _create(client, text="fyr")
    assert _texts(_get(client, "?q=fyr&sort=best")) == ["fyr", "fyre", "ta fyr"]


def test_best_match_is_the_implicit_default_with_no_sort_param(client):
    _create(client, text="ta fyr")
    _create(client, text="fyr")
    assert _texts(_get(client, "?q=fyr")) == ["fyr", "ta fyr"]

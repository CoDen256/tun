"""stabbur-editor-redesign tasks 1.3, 2.1 and 2.3: examples on the authoring
API, the duplicate endpoint (D11), and the notes browser's filters and
sorts (notes-browser delta)."""

from __future__ import annotations

import datetime

from sqlalchemy import update

from db.models import Note
from db.session import get_sessionmaker
from tests.conftest import AUTH, make_capture

VERB_PARADIGM = {"infinitiv": "gå", "presens": "går", "preteritum": "gikk", "perfektum": "gått"}


def _create(client, **overrides):
    payload = {"type": "word", "source_lang": "no", "text": "hus"}
    payload.update(overrides)
    resp = client.post("/api/notes", json=payload, headers=AUTH)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _list(client, query=""):
    resp = client.get(f"/api/notes/authoring{query}", headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _texts(body):
    return {n["text"] for n in body["notes"]}


# ------------------------------- senses (stabbur-senses-model, was 1.3) --

SENSE = {
    "definition": {"nb": ["møte fram"], "en": ["to turn up"]},
    "complement": "for",
    "examples": [{"nb": "hun stilte opp for laget"}],
}


def test_senses_and_tray_are_stored_exactly_as_given(client):
    # notes-schema "A sense with its own examples" / "Two senses, different complements".
    second = {"definition": {"nb": ["stille seg opp"]}, "examples": []}
    note = _create(client, text="stille opp", senses=[SENSE, second], unsorted_examples=[{"nb": "Hun stilte opp i går."}])
    assert note["senses"] == [SENSE, second]
    assert "complement" not in note["senses"][1]
    assert note["unsorted_examples"] == [{"nb": "Hun stilte opp i går."}]
    Session = get_sessionmaker()
    with Session() as db:
        assert db.get(Note, note["id"]).senses == [SENSE, second]

    resp = client.patch(f"/api/notes/{note['id']}", json={"senses": [second]}, headers=AUTH)
    assert resp.status_code == 200
    assert client.get(f"/api/notes/{note['id']}", headers=AUTH).get_json()["senses"] == [second]


def test_senses_default_to_empty_lists(client):
    note = _create(client)
    assert note["senses"] == [] and note["unsorted_examples"] == []
    assert "examples" not in note and "lemma" not in note


def test_headword_is_stored_as_given(client):
    # notes-schema "A verb's headword": stored as smia writes it.
    note = _create(client, text="ta opp", headword="å ta opp", pos="verb")
    assert note["headword"] == "å ta opp"
    assert "lemma" not in note


def test_sense_normalisation(client):
    """An empty complement/provider is ABSENT (SM-C10), a language whose
    pills are all empty is dropped, a pill equal to one already kept is
    dropped (SR1), and smia's labels are never stored (SM24)."""
    note = _create(client, senses=[{
        "definition": {"nb": ["rett", " Rett ", "  "], "en": ["  "]},
        "complement": "  ",
        "provider": "",
        "labels": ["overført"],
        "examples": [{"nb": "Det er rett.", "de": ""}],
    }])
    assert note["senses"] == [{"definition": {"nb": ["rett"]}, "examples": [{"nb": "Det er rett."}]}]


def test_retired_fields_are_refused(client):
    note = _create(client)
    for body in ({"lemma": "x"}, {"examples": ["E."]}):
        resp = client.post("/api/notes", json={"type": "word", "source_lang": "no", "text": "x", **body}, headers=AUTH)
        assert resp.status_code == 400, body
        assert client.patch(f"/api/notes/{note['id']}", json=body, headers=AUTH).status_code == 400


def test_invalid_senses_are_rejected_on_create_and_patch(client):
    note = _create(client)
    bad_values = (
        {"senses": "one string"},
        {"senses": [1]},
        {"senses": [{"definition": "x"}]},
        {"senses": [{"definition": {"nb": 1}}]},
        # senses-editor-rehaul SR1: a bare joined string is the retired
        # D172 shape — a definition language must be a list of pills.
        {"senses": [{"definition": {"nb": "x"}}]},
        {"senses": [{"definition": {"nb": ["x", 1]}}]},
        {"senses": [{"definition": {"nb": ["x"]}, "examples": ["plain string"]}]},
        {"senses": [{"definition": {"nb": ["x"]}, "examples": [{"en": "no nb"}]}]},
        {"senses": [{"definition": {"nb": ["x"]}, "gender": "en"}]},
        {"unsorted_examples": ["plain string"]},
        {"unsorted_examples": [{"nb": "  "}]},
    )
    for bad in bad_values:
        resp = client.post("/api/notes", json={"type": "word", "source_lang": "no", "text": "x", **bad}, headers=AUTH)
        assert resp.status_code == 400, bad
        resp = client.patch(f"/api/notes/{note['id']}", json=bad, headers=AUTH)
        assert resp.status_code == 400, bad
    assert client.get(f"/api/notes/{note['id']}", headers=AUTH).get_json()["senses"] == []


def test_type_change_round_trip_keeps_every_value(client):
    """SM7 / SM-A13: a type change hides fields and never deletes them."""
    senses = [SENSE, {"definition": {"en": ["to line up"]}, "examples": []}]
    note = _create(client, text="stille opp", headword="å stille opp", pos="verb", senses=senses)
    before = client.get(f"/api/notes/{note['id']}", headers=AUTH).get_json()
    assert client.patch(f"/api/notes/{note['id']}", json={"type": "listening"}, headers=AUTH).status_code == 200
    assert client.patch(f"/api/notes/{note['id']}", json={"type": "word"}, headers=AUTH).status_code == 200
    after = client.get(f"/api/notes/{note['id']}", headers=AUTH).get_json()
    assert after["senses"] == before["senses"] == senses
    assert after["headword"] == "å stille opp"


# ------------------------------------------------------ duplicate (2.1) --

def test_duplicating_a_ready_captured_note_with_audio(client):
    # C07.
    make_capture("cap-dup")
    original = _create(
        client,
        text="bil",
        status="ready",
        origin="capture",
        capture_id="cap-dup",
        pos="verb",
        headword="bil",
        transcription="biːl",
        translations=[{"lang": "en", "text": "car"}, {"lang": "en", "text": "automobile"}],
        senses=[{"definition": {"en": ["car"]}, "examples": [{"nb": "Bilen er rød."}]}],
        unsorted_examples=[{"nb": "Bilen står ute."}],
        inflections=VERB_PARADIGM,
        audio_blob="a" * 64,
        audio_sel_ms=[120, 840],
    )
    before = client.get(f"/api/notes/{original['id']}", headers=AUTH).get_json()

    resp = client.post(f"/api/notes/{original['id']}/duplicate", headers=AUTH)
    assert resp.status_code == 201, resp.get_json()
    copy = resp.get_json()

    assert copy["id"] != original["id"]
    assert copy["duplicated_from"] == original["id"]
    assert copy["status"] == "draft"
    assert copy["origin"] == "manual"
    assert copy["capture_id"] is None
    assert copy["import_ref"] is None
    for field in (
        "type", "source_lang", "text", "translations", "transcription", "pos", "headword",
        "inflections", "senses", "unsorted_examples", "audio_blob", "audio_sel_ms", "grammar_rule_id",
    ):
        assert copy[field] == before[field], field

    after = client.get(f"/api/notes/{original['id']}", headers=AUTH).get_json()
    assert after == before

    Session = get_sessionmaker()
    with Session() as db:
        row = db.get(Note, copy["id"])
        assert row.status == "draft" and row.origin == "manual" and row.capture_id is None
        assert row.audio_blob == "a" * 64


def test_duplicating_an_imported_note_drops_the_import_ref(client):
    original = _create(
        client, origin="import", import_ref={"source": "ntnu", "source_note_id": "1", "run_id": 1}
    )
    copy = client.post(f"/api/notes/{original['id']}/duplicate", headers=AUTH).get_json()
    assert copy["origin"] == "manual" and copy["import_ref"] is None


def test_duplicating_a_grammar_note_keeps_its_rule(client):
    rule = client.post("/api/grammar_rules", json={"title": "V2", "html": "<p>x</p>"}, headers=AUTH).get_json()
    original = _create(client, type="grammar", grammar_rule_id=rule["id"])
    copy = client.post(f"/api/notes/{original['id']}/duplicate", headers=AUTH).get_json()
    assert copy["grammar_rule_id"] == rule["id"]


def test_duplicating_an_unknown_note_is_404(client):
    assert client.post("/api/notes/nope/duplicate", headers=AUTH).status_code == 404


def test_duplicating_a_tombstoned_note_is_404(client):
    note = _create(client, status="ready")
    assert client.delete(f"/api/notes/{note['id']}", headers=AUTH).status_code == 200  # ready -> tombstone
    assert client.post(f"/api/notes/{note['id']}/duplicate", headers=AUTH).status_code == 404


# ----------------------------------------------- notes browser (2.3) --

def test_pos_and_audio_filters_combine(client):
    # C10.
    _create(client, text="fin", pos="adjektiv")
    _create(client, text="stor", pos="adjektiv")
    _create(client, text="rød", pos="adjektiv", audio_blob="b" * 64)
    _create(client, text="gå", pos="verb")
    body = _list(client, "?pos=adjektiv&audio=none")
    assert _texts(body) == {"fin", "stor"}
    assert body["total"] == 2

    assert _texts(_list(client, "?pos=adjektiv&audio=has")) == {"rød"}
    assert _texts(_list(client, "?audio=any")) == {"fin", "stor", "rød", "gå"}


def test_multi_value_filters_accept_comma_lists_and_repeats(client):
    _create(client, text="fin", pos="adjektiv")
    _create(client, text="gå", pos="verb")
    _create(client, text="hus", pos="substantiv")
    _create(client, text="heia", type="expression")
    assert _texts(_list(client, "?pos=adjektiv,verb")) == {"fin", "gå"}
    assert _texts(_list(client, "?pos=adjektiv&pos=substantiv")) == {"fin", "hus"}
    assert _texts(_list(client, "?type=expression")) == {"heia"}
    assert _texts(_list(client, "?type=word,expression")) == {"fin", "gå", "hus", "heia"}


def test_origin_filter_is_multi(client):
    make_capture("cap-o")
    _create(client, text="m")
    _create(client, text="c", origin="capture", capture_id="cap-o")
    _create(client, text="i", origin="import", import_ref={"source": "s", "source_note_id": "1", "run_id": 1})
    assert _texts(_list(client, "?origin=manual,import")) == {"m", "i"}
    assert _texts(_list(client, "?origin=capture")) == {"c"}


def test_status_filter(client):
    _create(client, text="d")
    _create(client, text="r", status="ready")
    assert _texts(_list(client, "?status=ready")) == {"r"}
    assert _texts(_list(client, "?status=draft")) == {"d"}


def test_missing_filters_are_anded(client):
    _create(client, text="bare")
    _create(client, text="ipa", transcription="x")
    _create(client, text="tr", translations=[{"lang": "en", "text": "t"}])
    _create(client, text="ex", senses=[{"definition": {"en": ["e"]}, "examples": []}])
    _create(client, text="lem", headword="l")
    _create(client, text="lem-empty", headword="")
    assert _texts(_list(client, "?missing=ipa")) == {"bare", "tr", "ex", "lem", "lem-empty"}
    assert _texts(_list(client, "?missing=translations")) == {"bare", "ipa", "ex", "lem", "lem-empty"}
    # `examples`/`lemma` are the pre-rename aliases of `senses`/`headword`.
    for senses in ("senses", "examples"):
        assert _texts(_list(client, f"?missing={senses}")) == {"bare", "ipa", "tr", "lem", "lem-empty"}
    for headword in ("headword", "lemma"):
        assert _texts(_list(client, f"?missing={headword}")) == {"bare", "ipa", "tr", "ex", "lem-empty"}
    body = _list(client, "?missing=ipa,translations,senses,headword")
    assert _texts(body) == {"bare", "lem-empty"}
    assert body["total"] == 2


def test_updated_within(client):
    recent = _create(client, text="recent")
    old = _create(client, text="old")
    older = _create(client, text="older")
    now = datetime.datetime.now(datetime.timezone.utc)
    Session = get_sessionmaker()
    with Session() as db:
        db.execute(update(Note).where(Note.id == old["id"]).values(updated_at=now - datetime.timedelta(days=3)))
        db.execute(update(Note).where(Note.id == older["id"]).values(updated_at=now - datetime.timedelta(days=20)))
        db.commit()
    assert _texts(_list(client, "?updated_within=today")) == {"recent"}
    assert _texts(_list(client, "?updated_within=week")) == {"recent", "old"}
    assert _texts(_list(client, "?updated_within=month")) == {"recent", "old", "older"}
    assert _texts(_list(client, "?updated_within=any")) == {"recent", "old", "older"}
    assert recent


def test_bad_filter_values_are_400(client):
    for query in (
        "?type=word,nope", "?pos=", "?origin=elsewhere", "?audio=maybe", "?missing=ipa,audio",
        "?updated_within=year", "?sort=complete",
    ):
        resp = client.get(f"/api/notes/authoring{query}", headers=AUTH)
        if query == "?pos=":
            assert resp.status_code == 200  # an empty list is no filter
        else:
            assert resp.status_code == 400, query


def _set_times(note_id, created, updated):
    Session = get_sessionmaker()
    with Session() as db:
        db.execute(update(Note).where(Note.id == note_id).values(created_at=created, updated_at=updated))
        db.commit()


def test_sorts_updated_created_and_text(client):
    now = datetime.datetime.now(datetime.timezone.utc)
    a = _create(client, text="b-word")
    b = _create(client, text="a-word")
    c = _create(client, text="c-word")
    # created: a < b < c ; updated: c < a < b
    _set_times(a["id"], now - datetime.timedelta(days=3), now - datetime.timedelta(days=2))
    _set_times(b["id"], now - datetime.timedelta(days=2), now - datetime.timedelta(days=1))
    _set_times(c["id"], now - datetime.timedelta(days=1), now - datetime.timedelta(days=4))

    def order(sort):
        return [n["text"] for n in _list(client, f"?sort={sort}")["notes"]]

    assert order("updated_desc") == ["a-word", "b-word", "c-word"]
    assert order("created_desc") == ["c-word", "a-word", "b-word"]
    assert order("text_asc") == ["a-word", "b-word", "c-word"]


def _complete_word(client, text, **overrides):
    fields = dict(
        text=text,
        pos="verb",
        headword=text,
        inflections=VERB_PARADIGM,
        audio_blob="c" * 64,
        transcription="ɡoː",
        translations=[{"lang": "en", "text": "go"}],
        senses=[{"definition": {"en": ["go"]}, "examples": [{"nb": "Vi går."}]}],
    )
    fields.update(overrides)
    return _create(client, **fields)


# note-list-filters NL6: the Complete column, its bar and its sorts are
# retired from the list — `completeness` is no longer on a row, and
# `complete_asc`/`complete_desc` read as Updated, newest first (so a
# bookmarked or stored sort never 400s), exactly the `notes-browser` spec
# delta's "Least complete first" scenario.
def test_complete_sorts_retired_read_as_updated_desc(client):
    Session = get_sessionmaker()
    older = _complete_word(client, "older")
    newer = _complete_word(client, "newer", senses=[])
    with Session() as db:
        db.execute(update(Note).where(Note.id == older["id"]).values(updated_at=datetime.datetime(2020, 1, 1)))
        db.execute(update(Note).where(Note.id == newer["id"]).values(updated_at=datetime.datetime(2020, 1, 2)))
        db.commit()
    for sort in ("complete_asc", "complete_desc"):
        body = _list(client, f"?sort={sort}")
        assert [n["text"] for n in body["notes"]] == ["newer", "older"]
        assert "completeness" not in body["notes"][0]


def test_sort_choices_do_not_offer_completeness(client):
    from routes.notes import AUTHORING_SORTS

    # `complete_asc`/`complete_desc` are still ACCEPTED (never a 400, for a
    # stale bookmark or an unmigrated queue) but alias straight to
    # `updated_desc` — no sort of their own is offered any more.
    assert AUTHORING_SORTS["complete_asc"] is AUTHORING_SORTS["updated_desc"]
    assert AUTHORING_SORTS["complete_desc"] is AUTHORING_SORTS["updated_desc"]
    _complete_word(client, "plain")
    body = _list(client)
    assert "completeness" not in body["notes"][0]


def test_filters_page_and_total_together(client):
    for i in range(5):
        _create(client, text=f"adj{i}", pos="adjektiv")
    _create(client, text="verb", pos="verb")
    body = _list(client, "?pos=adjektiv&limit=2&offset=2&sort=text_asc")
    assert [n["text"] for n in body["notes"]] == ["adj2", "adj3"]
    assert body["total"] == 5

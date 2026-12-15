"""Task 4.3 — the read API: filters, draft exclusion under every filter
combination, and the exact D-N4 response shape (task 4.1/4.4)."""

from __future__ import annotations

import datetime
import urllib.parse

from tests.conftest import AUTH, tombstone

READ_API_FIELDS = {
    "id",
    "created_at",
    "capture_id",
    "type",
    "source_lang",
    "text",
    "translations",
    "transcription",
    "pos",
    "headword",
    "inflections",
    # notes-additional-features NA5 / D175: a word note's spellings.
    "variants",
    "senses",
    "unsorted_examples",
    "audio_blob",
    "audio_sel_ms",
    "grammar_rule_id",
    "status",
}


def _create(client, **overrides):
    payload = {"type": "word", "source_lang": "no", "text": "hus", "status": "ready"}
    payload.update(overrides)
    resp = client.post("/api/notes", json=payload, headers=AUTH)
    assert resp.status_code == 201
    return resp.get_json()


def test_draft_notes_never_appear(client):
    _create(client, status="draft")
    _create(client, status="ready")

    for query in ("", "?status=ready", "?status=draft", "?source_lang=no"):
        resp = client.get(f"/api/notes{query}", headers=AUTH)
        statuses = {n["status"] for n in resp.get_json()}
        assert "draft" not in statuses


def test_filters_by_source_lang(client):
    _create(client, source_lang="no", text="hus")
    _create(client, source_lang="de", text="Haus")

    resp = client.get("/api/notes?source_lang=no", headers=AUTH)
    notes = resp.get_json()
    assert all(n["source_lang"] == "no" for n in notes)
    assert any(n["text"] == "hus" for n in notes)
    assert not any(n["text"] == "Haus" for n in notes)


def test_since_filter_catches_edits_to_already_ready_notes(client):
    note = _create(client, text="hus")
    note_id = note["id"]

    cutoff = urllib.parse.quote(datetime.datetime.now(datetime.timezone.utc).isoformat())

    # No edits yet since cutoff -> excluded.
    resp = client.get(f"/api/notes?since={cutoff}", headers=AUTH)
    assert note_id not in [n["id"] for n in resp.get_json()]

    client.patch(f"/api/notes/{note_id}", json={"text": "huset"}, headers=AUTH)

    resp = client.get(f"/api/notes?since={cutoff}", headers=AUTH)
    assert note_id in [n["id"] for n in resp.get_json()]


def test_tombstoned_notes_are_excluded(client):
    note = _create(client)
    note_id = note["id"]
    tombstone(note_id)

    resp = client.get("/api/notes", headers=AUTH)
    assert note_id not in [n["id"] for n in resp.get_json()]


def test_response_shape_matches_documented_contract_exactly(client):
    """SM-A07 / SM11: headword, senses and unsorted_examples; no lemma,
    examples or context_text; a word note's translations are empty.
    senses-editor-rehaul D173 / notes-read-api "A consumer built against
    the documented shape": `definition[lang]` is an array of strings, never
    one string."""
    sense = {"definition": {"nb": ["bygning"], "en": ["house"]}, "complement": "for",
             "examples": [{"nb": "Jeg bor i et hus.", "en": "I live in a house."}], "provider": "ordbokene"}
    _create(
        client,
        type="word",
        pos="substantiv",
        headword="hus",
        # Stored (a type change hides, never deletes), but not served.
        translations=[{"lang": "en", "text": "house"}],
        inflections={"article": "et", "sg_indef": "hus", "sg_def": "huset", "pl_indef": "hus", "pl_def": "husene"},
        senses=[sense],
        unsorted_examples=[{"nb": "Huset er gult."}],
    )
    _create(client, text="bil")
    _create(client, type="expression", text="i det hele tatt", translations=[{"lang": "en", "text": "at all"}])

    resp = client.get("/api/notes?source_lang=no&status=ready", headers=AUTH)
    notes = resp.get_json()
    assert len(notes) == 3
    for note in notes:
        assert set(note.keys()) == READ_API_FIELDS
        assert not {"context_text", "lemma", "examples"} & set(note)
        assert isinstance(note["senses"], list)
        assert isinstance(note["unsorted_examples"], list)
        for s in note["senses"]:
            for pills in s["definition"].values():
                assert isinstance(pills, list) and all(isinstance(p, str) for p in pills)
        if note["type"] == "word":
            assert note["translations"] == []
    by_text = {n["text"]: n for n in notes}
    assert by_text["hus"]["headword"] == "hus"
    assert by_text["hus"]["senses"] == [sense]
    assert by_text["hus"]["unsorted_examples"] == [{"nb": "Huset er gult."}]
    assert by_text["bil"]["senses"] == [] and by_text["bil"]["unsorted_examples"] == []
    assert by_text["i det hele tatt"]["translations"] == [{"lang": "en", "text": "at all"}]

    # The authoring API still returns what a word note stores.
    hus_id = by_text["hus"]["id"]
    assert client.get(f"/api/notes/{hus_id}", headers=AUTH).get_json()["translations"] == [
        {"lang": "en", "text": "house"}
    ]


def test_public_response_excludes_origin_and_import_ref(client):
    _create(client)

    resp = client.get("/api/notes?source_lang=no", headers=AUTH)
    notes = resp.get_json()
    assert len(notes) >= 1
    for note in notes:
        assert "origin" not in note
        assert "import_ref" not in note


def test_origin_query_parameter_has_no_effect_on_public_api(client):
    manual = _create(client, text="hus")
    imported = _create(
        client, text="katt", origin="import",
        import_ref={"source": "ntnu", "source_note_id": "1", "run_id": "r1"},
    )

    without_filter = {n["id"] for n in client.get("/api/notes?source_lang=no", headers=AUTH).get_json()}
    with_filter = {n["id"] for n in client.get("/api/notes?source_lang=no&origin=manual", headers=AUTH).get_json()}
    assert without_filter == with_filter
    assert manual["id"] in without_filter
    assert imported["id"] in without_filter


def test_no_acknowledgment_endpoint_exists(client):
    """D44/4.2: no mechanism to report back what was pulled."""
    for path in ("/api/notes/ack", "/api/notes/acknowledge", "/api/pulls"):
        resp = client.post(path, json={}, headers=AUTH)
        # 405 for "/api/notes/ack" (matches the /api/notes/<id> route, but
        # POST isn't a method it supports) or 404 for a path that doesn't
        # match any route at all — either way, no acknowledgment mechanism.
        assert resp.status_code in (404, 405)

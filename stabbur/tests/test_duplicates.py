"""Tests for `stabbur-duplicates`: the identical signal (tasks 1.1-1.3) and
the ready+ready merge by refill (tasks 2.1-2.2)."""

from __future__ import annotations

import similarity
from db.models import Note
from db.session import get_sessionmaker
from tests.conftest import AUTH, tombstone

HUS_INFL = {"article": "et", "sg_indef": "hus", "sg_def": "huset", "pl_indef": "hus", "pl_def": "husa"}


def _create(client, **overrides):
    body = {"type": "word", "source_lang": "no", "text": "x"}
    body.update(overrides)
    resp = client.post("/api/notes", json=body, headers=AUTH)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _get(client, note_id):
    return client.get(f"/api/notes/{note_id}", headers=AUTH)


def _identical(client, note_id):
    resp = client.get(f"/api/notes/{note_id}/identical", headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _ids(matches):
    return {m["id"] for m in matches}


# ------------------------------------------------------------- 1.1 key --

def test_identity_key_normalisation():
    assert similarity.identity_key("et hus") == "hus"
    assert similarity.identity_key("Huset") == "huset"
    assert similarity.identity_key("å vaske") == "vaske"
    assert similarity.identity_key("vaske seg") == "vaske"
    assert similarity.identity_key("å glede seg") == "glede"
    assert similarity.identity_key("Det går bra!") == "går bra"
    assert similarity.identity_key("  en   stol. ") == "stol"
    assert similarity.identity_key("den") == "den"  # a bare article is not stripped to nothing
    assert similarity.identity_key("") == ""


def test_article_and_infinitive_marker_ignored(client):
    a = _create(client, text="et hus")
    b = _create(client, text="hus")
    assert _ids(_identical(client, a["id"])) == {b["id"]}
    assert _ids(_identical(client, b["id"])) == {a["id"]}


def test_reflexive_particle_ignored(client):
    a = _create(client, text="å vaske")
    b = _create(client, text="vaske seg")
    assert _ids(_identical(client, b["id"])) == {a["id"]}


def test_inflected_form_of_another_note(client):
    hus = _create(client, text="hus", inflections=HUS_INFL)
    huset = _create(client, text="huset")
    assert _ids(_identical(client, huset["id"])) == {hus["id"]}
    assert _ids(_identical(client, hus["id"])) == {huset["id"]}


def test_different_type_is_not_identical(client):
    word = _create(client, text="hus", inflections=HUS_INFL)
    expr = _create(client, type="expression", text="hus")
    assert _identical(client, expr["id"]) == []
    assert expr["id"] not in _ids(_identical(client, word["id"]))


def test_article_inflection_entry_is_excluded(client):
    _create(client, text="hus", inflections=HUS_INFL)
    et = _create(client, text="et")  # "et" is only the article entry
    assert _identical(client, et["id"]) == []


def test_deleted_and_other_language_notes_excluded(client):
    a = _create(client, text="hus", status="ready")
    _create(client, text="hus", source_lang="sv")
    b = _create(client, text="et hus", status="ready")
    tombstone(b["id"])  # an existing tombstone (no API path creates one, D176)
    assert _identical(client, a["id"]) == []


# --------------------------------------------------------- 1.2 reasons --

def test_reason_same_text_vs_form_of(client):
    hus = _create(client, text="hus", inflections=HUS_INFL, status="ready", translations=[{"lang": "en", "text": "house"}])
    huset = _create(client, text="huset")
    ethus = _create(client, text="et hus")

    by_id = {m["id"]: m for m in _identical(client, ethus["id"])}
    assert by_id[hus["id"]]["reason"] == {"kind": "same_text", "key": "hus"}

    by_id = {m["id"]: m for m in _identical(client, huset["id"])}
    reason = by_id[hus["id"]]["reason"]
    assert reason == {"kind": "form_of", "form": "huset", "of": "hus", "slot": "sg_def"}
    match = by_id[hus["id"]]
    assert match["status"] == "ready"
    assert match["translations"] == [{"lang": "en", "text": "house"}]
    assert match["type"] == "word"


def test_identical_for_unsaved_values(client):
    a = _create(client, text="å vaske")
    resp = client.post("/api/notes/identical", json={"text": "vaske seg", "type": "word", "source_lang": "no"}, headers=AUTH)
    assert resp.status_code == 200
    assert _ids(resp.get_json()) == {a["id"]}

    resp = client.post("/api/notes/identical", json={"text": "", "type": "word"}, headers=AUTH)
    assert resp.get_json() == []

    # `id` excludes the note itself (the editor re-checks a stored note's
    # edited values).
    resp = client.post("/api/notes/identical", json={"text": "å vaske", "type": "word", "id": a["id"]}, headers=AUTH)
    assert resp.get_json() == []

    # Typed inflections count too.
    b = _create(client, text="huset")
    resp = client.post("/api/notes/identical", json={"text": "hus", "type": "word", "inflections": HUS_INFL}, headers=AUTH)
    assert _ids(resp.get_json()) == {b["id"]}


def test_identical_for_values_rejects_bad_type(client):
    resp = client.post("/api/notes/identical", json={"text": "hus", "type": "nope"}, headers=AUTH)
    assert resp.status_code == 400


# ---------------------------------------------------------- 1.3 groups --

def test_duplicate_groups_ready_first(client):
    hus = _create(client, text="hus", inflections=HUS_INFL, status="ready")
    huset = _create(client, text="huset", status="ready")
    ethus = _create(client, text="et hus")
    bok = _create(client, text="bok")
    boka = _create(client, text="boka", inflections={"article": "ei", "sg_indef": "bok", "sg_def": "boka"})
    _create(client, text="en stol")
    _create(client, type="expression", text="hus")

    resp = client.get("/api/notes/duplicates", headers=AUTH)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["group_count"] == 2
    assert body["ready_group_count"] == 1
    first, second = body["groups"]
    assert first["key"] == "hus" and first["type"] == "word"
    assert {n["id"] for n in first["notes"]} == {hus["id"], huset["id"], ethus["id"]}
    assert first["note_count"] == 3 and first["ready_count"] == 2
    assert [n["status"] for n in first["notes"]] == ["ready", "ready", "draft"]
    assert {n["id"] for n in second["notes"]} == {bok["id"], boka["id"]}
    assert second["ready_count"] == 0


def test_duplicate_groups_empty(client):
    _create(client, text="en stol")
    body = client.get("/api/notes/duplicates", headers=AUTH).get_json()
    assert body == {"groups": [], "group_count": 0, "ready_group_count": 0}


def test_group_disappears_after_merge(client):
    a = _create(client, text="å vaske")
    b = _create(client, text="vaske seg")
    assert client.get("/api/notes/duplicates", headers=AUTH).get_json()["group_count"] == 1
    resp = client.post("/api/notes/merge", json={"survivor_id": a["id"], "absorbed_ids": [b["id"]], "take": {}}, headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    assert client.get("/api/notes/duplicates", headers=AUTH).get_json()["group_count"] == 0


# ------------------------------------------------------- 2.1 rejections --

def _snapshot(client, *ids):
    out = {}
    for i in ids:
        r = _get(client, i)
        out[i] = r.get_json() if r.status_code == 200 else None
    return out


def _ready_pair(client):
    hus = _create(client, text="hus", status="ready", inflections=HUS_INFL, translations=[{"lang": "en", "text": "house"}])
    huset = _create(client, text="huset", status="ready", translations=[{"lang": "en", "text": "the house"}])
    return hus, huset


def test_ready_away_without_refill_rejected(client):
    hus, huset = _ready_pair(client)
    before = _snapshot(client, hus["id"], huset["id"])
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [huset["id"]], "take": {"translations": huset["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert _snapshot(client, hus["id"], huset["id"]) == before


def test_refill_of_another_type_keeps_the_ready_type(client):
    # refurbishing-fixes follow-up (operator 2026-12-21): any-type refill; the
    # ready note keeps its own type and takes the draft's content.
    hus, huset = _ready_pair(client)
    expr = _create(client, type="expression", text="ha det bra")
    resp = client.post(
        "/api/notes/merge",
        json={
            "survivor_id": hus["id"],
            "absorbed_ids": [huset["id"]],
            "take": {"translations": huset["id"]},
            "refill": {huset["id"]: expr["id"]},
        },
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    refilled = client.get(f"/api/notes/{huset['id']}", headers=AUTH).get_json()
    assert refilled["text"] == "ha det bra" and refilled["type"] == huset["type"] and refilled["status"] == "ready"
    assert client.get(f"/api/notes/{expr['id']}", headers=AUTH).status_code == 404


def test_refill_not_draft_rejected(client):
    hus, huset = _ready_pair(client)
    other = _create(client, text="bil", status="ready")
    before = _snapshot(client, hus["id"], huset["id"], other["id"])
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [huset["id"]], "take": {}, "refill": {huset["id"]: other["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert _snapshot(client, hus["id"], huset["id"], other["id"]) == before


def test_refill_that_is_a_merge_participant_rejected(client):
    draft_survivor = _create(client, text="et hus")
    huset = _create(client, text="huset", status="ready")
    before = _snapshot(client, draft_survivor["id"], huset["id"])
    resp = client.post(
        "/api/notes/merge",
        json={
            "survivor_id": draft_survivor["id"],
            "absorbed_ids": [huset["id"]],
            "take": {},
            "refill": {huset["id"]: draft_survivor["id"]},
        },
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert _snapshot(client, draft_survivor["id"], huset["id"]) == before


def test_refill_for_a_draft_absorbed_rejected(client):
    a = _create(client, text="hus", status="ready")
    b = _create(client, text="et hus")
    c = _create(client, text="en stol")
    before = _snapshot(client, a["id"], b["id"], c["id"])
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": a["id"], "absorbed_ids": [b["id"]], "take": {}, "refill": {b["id"]: c["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert _snapshot(client, a["id"], b["id"], c["id"]) == before


def test_refill_for_a_note_not_absorbed_rejected(client):
    hus, huset = _ready_pair(client)
    c = _create(client, text="å vaske")
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [huset["id"]], "take": {}, "refill": {c["id"]: c["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 400


# ----------------------------------------------------------- 2.2 refill --

def test_refill_rewrites_the_ready_note(client):
    hus, huset = _ready_pair(client)
    vaske = _create(
        client,
        text="å vaske",
        pos="verb",
        headword="vaske",
        transcription="ɔ ˈʋɑ̂skə",
        translations=[{"lang": "en", "text": "to wash"}],
        senses=[{"definition": {"en": ["to wash"]}, "examples": [{"nb": "Jeg må vaske bilen."}]}],
        unsorted_examples=[{"nb": "Vask hendene."}],
        inflections={"infinitiv": "vaske", "presens": "vasker"},
        audio_blob="a" * 64,
        audio_sel_ms=[10, 500],
    )
    Session = get_sessionmaker()
    with Session() as db:
        old_updated = {n.id: n.updated_at for n in db.query(Note).all()}

    resp = client.post(
        "/api/notes/merge",
        json={
            "survivor_id": hus["id"],
            "absorbed_ids": [huset["id"]],
            "take": {"translations": huset["id"]},
            "refill": {huset["id"]: vaske["id"]},
        },
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["id"] == hus["id"]
    assert body["refilled"] == {huset["id"]: vaske["id"]}
    assert body["deleted_ids"] == [vaske["id"]]
    # Takes read B BEFORE the refill: "the house", not "to wash".
    assert body["translations"] == [{"lang": "en", "text": "house"}, {"lang": "en", "text": "the house"}]

    refilled = _get(client, huset["id"]).get_json()
    assert refilled["id"] == huset["id"]
    assert refilled["seq"] == huset["seq"]
    assert refilled["type"] == "word"
    assert refilled["status"] == "ready"
    assert refilled["deleted_at"] is None
    assert refilled["text"] == "å vaske"
    assert refilled["pos"] == "verb"
    assert refilled["headword"] == "vaske"
    assert refilled["transcription"] == "ɔ ˈʋɑ̂skə"
    assert refilled["translations"] == [{"lang": "en", "text": "to wash"}]
    assert refilled["senses"] == [{"definition": {"en": ["to wash"]}, "examples": [{"nb": "Jeg må vaske bilen."}]}]
    assert refilled["unsorted_examples"] == [{"nb": "Vask hendene."}]
    assert refilled["inflections"] == {"infinitiv": "vaske", "presens": "vasker"}
    assert refilled["audio_blob"] == "a" * 64
    assert refilled["audio_sel_ms"] == [10, 500]
    assert refilled["origin"] == "manual"

    assert _get(client, vaske["id"]).status_code == 404  # hard-deleted, no tombstone

    with Session() as db:
        survivor = db.get(Note, hus["id"])
        b = db.get(Note, huset["id"])
        assert survivor.updated_at > old_updated[hus["id"]]
        assert b.updated_at > old_updated[huset["id"]]

    # Exactly one "å vaske" note now: the refilled one.
    listing = client.get("/api/notes/authoring?q=vaske", headers=AUTH).get_json()
    assert [n["id"] for n in listing["notes"]] == [huset["id"]]


def test_refill_with_a_submitted_status_still_ready(client):
    """The editor's reverse direction sends the open ready note's form as
    `absorbed_values`; the refilled note stays ready whatever it says."""
    hus, huset = _ready_pair(client)
    c = _create(client, text="en stol")
    resp = client.post(
        "/api/notes/merge",
        json={
            "survivor_id": hus["id"],
            "absorbed_ids": [huset["id"]],
            "take": {"text": huset["id"]},
            "absorbed_values": {huset["id"]: {"text": "huset!", "status": "draft"}},
            "refill": {huset["id"]: c["id"]},
        },
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    # the take read the submitted value, and joined it (stabbur-small-fixes D2)
    assert resp.get_json()["text"] == "hus / huset!"
    refilled = _get(client, huset["id"]).get_json()
    assert refilled["text"] == "en stol"
    assert refilled["status"] == "ready"


def test_refill_from_a_captured_draft_keeps_the_capture_attached(client):
    hus, huset = _ready_pair(client)
    create = client.post(
        "/api/captures",
        json={
            "id": "cap-refill",
            "selected_text": "å vaske",
            "source": {"web": "https://example.com"},
            "audio_blob": "c" * 64,
            "audio_sel_ms": [0, 900],
        },
        headers=AUTH,
    )
    assert create.status_code == 201, create.get_json()
    draft = create.get_json()["note"]
    cap = "cap-refill"
    assert draft["status"] == "draft" and draft["origin"] == "capture"

    unattached = client.get("/api/captures?unattached=true", headers=AUTH).get_json()
    assert cap not in {u["id"] for u in unattached}

    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [huset["id"]], "take": {}, "refill": {huset["id"]: draft["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    refilled = _get(client, huset["id"]).get_json()
    assert refilled["origin"] == "capture"
    assert refilled["capture_id"] == cap
    assert refilled["status"] == "ready"
    unattached = client.get("/api/captures?unattached=true", headers=AUTH).get_json()
    assert cap not in {u["id"] for u in unattached}


def test_draft_into_ready_merge_unchanged(client):
    """A3.11: the existing draft-into-ready merge needs no refill."""
    hus = _create(client, text="hus", status="ready")
    huset = _create(client, text="huset", translations=[{"lang": "en", "text": "the house"}])
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [huset["id"]], "take": {"translations": huset["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["deleted_ids"] == [huset["id"]]
    assert body["refilled"] == {}
    assert _get(client, huset["id"]).status_code == 404


# ------------------------------------------------------- fix round 1 --

def test_refill_of_another_language_rejected(client):
    hus, huset = _ready_pair(client)
    sv = _create(client, text="ett hus", source_lang="sv")
    before = _snapshot(client, hus["id"], huset["id"], sv["id"])
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [huset["id"]], "take": {}, "refill": {huset["id"]: sv["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert "same language" in resp.get_json()["error"]
    assert _snapshot(client, hus["id"], huset["id"], sv["id"]) == before


def test_refill_naming_a_tombstoned_note_says_so(client):
    hus = _create(client, text="hus", status="ready")
    gone = _create(client, text="huset", status="ready")
    tombstone(gone["id"])  # an existing tombstone (no API path creates one, D176)
    c = _create(client, text="en stol")
    resp = client.post(
        "/api/notes/merge",
        json={"survivor_id": hus["id"], "absorbed_ids": [gone["id"]], "take": {}, "refill": {gone["id"]: c["id"]}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert "tombstone" in resp.get_json()["error"]
    assert _get(client, c["id"]).status_code == 200


def test_groups_ignore_an_empty_key(client):
    # "!!!" normalises to "" — it must not join a group through its forms.
    _create(client, text="!!!", inflections={"sg_def": "huset"})
    _create(client, text="huset")
    assert client.get("/api/notes/duplicates", headers=AUTH).get_json()["group_count"] == 0


# ------------------------------------------------------- fix round 2 --

def test_authoring_list_filters_by_source_lang(client):
    """The refill picker's search: same type, draft, AND the ready note's
    language — a German draft is never offered for a Norwegian note."""
    no = _create(client, text="å vaske")
    _create(client, text="das Auto", source_lang="de")
    resp = client.get("/api/notes/authoring?status=draft&type=word&source_lang=no&limit=200", headers=AUTH)
    assert resp.status_code == 200
    assert [n["id"] for n in resp.get_json()["notes"]] == [no["id"]]
    every = client.get("/api/notes/authoring?status=draft&type=word&limit=200", headers=AUTH).get_json()
    assert every["total"] == 2  # unfiltered is unchanged


def test_similar_match_carries_source_lang(client):
    a = _create(client, text="å oppleve")
    b = _create(client, text="en opplevelse")
    match = next(m for m in client.get(f"/api/notes/{a['id']}/similar", headers=AUTH).get_json() if m["id"] == b["id"])
    assert match["source_lang"] == "no"


def test_b2_7_group_merge_with_refill_joins_the_text_take(client):
    """acceptance B2.7: the Duplicates group sheet's ready+ready refill flow
    is the same endpoint, so a text take joins there too."""
    hus, huset = _ready_pair(client)
    c = _create(client, text="en stol")
    resp = client.post(
        "/api/notes/merge",
        json={
            "survivor_id": hus["id"],
            "absorbed_ids": [huset["id"]],
            "take": {"text": huset["id"]},
            "refill": {huset["id"]: c["id"]},
        },
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["text"] == "hus / huset"


# ------------------------------------- stabbur-senses-model SM35/SM39 --

def test_identity_keys_lists_word_and_expression_notes(client):
    a = _create(client, text="å ta igjen")
    b = _create(client, type="expression", text="Ta det med ro!")
    _create(client, type="listening", text="ta opp")
    gone = _create(client, text="ta feil")
    client.delete(f"/api/notes/{gone['id']}", headers=AUTH)
    resp = client.get("/api/notes/identity_keys", headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    keys = {n["key"]: n for n in resp.get_json()}
    assert keys["ta igjen"]["id"] == a["id"]
    assert keys["ta det med ro"]["id"] == b["id"]
    assert keys["ta det med ro"]["type"] == "expression"
    assert "ta opp" not in keys  # listening notes are not candidates' notes
    assert "ta feil" not in keys  # deleted

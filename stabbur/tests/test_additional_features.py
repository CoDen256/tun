"""notes-additional-features (NA2-NA6): normalize-stored, the normalised
transcription on save, alternative spellings (D175), and "a ready note is
never deleted, only replaced" (D176)."""

from __future__ import annotations

import io

import pytest

import smia_client
from scripts import normalize_stored
from tests.conftest import AUTH


def _create(client, **overrides):
    payload = {"type": "word", "source_lang": "no", "text": "hus"}
    payload.update(overrides)
    resp = client.post("/api/notes", json=payload, headers=AUTH)
    assert resp.status_code == 201, resp.get_json()
    return resp.get_json()


def _get(client, note_id):
    return client.get(f"/api/notes/{note_id}", headers=AUTH)


# A stand-in for smia's /ipa/normalize with D174's behaviour on the values
# the tests use.
FAKE_IPA = {"/ˈkɑːlv/": "¹kɑːlv", "¹kɑːlv": "¹kɑːlv", "[ˈʋâtnə̌]": "²ʋatnə", "²ʋatnə": "²ʋatnə"}


@pytest.fixture
def smia_up(monkeypatch):
    calls = []

    def post(path, json, timeout=20.0):
        calls.append((path, json))
        assert path == "/ipa/normalize"
        return 200, {"ipa": FAKE_IPA.get(json["ipa"], json["ipa"])}

    monkeypatch.setattr(smia_client, "post", post)
    return calls


@pytest.fixture
def smia_down(monkeypatch):
    def post(path, json, timeout=20.0):
        raise smia_client.SmiaUnavailableError("connection refused")

    monkeypatch.setattr(smia_client, "post", post)


# ------------------------------------------------------------------ NA2 --


@pytest.mark.parametrize(
    "before, after",
    [
        ("Typ {m}", "Typ"),
        ("Kerl {m}, Typ {m}", "Kerl, Typ"),
        ("sich [Akk.] verabschieden", "sich verabschieden"),
        ("etw. [+Dat.] geben", "etw. geben"),
        ("etw. [auf +Akk.] hoffen", "etw. [auf +Akk.] hoffen"),
        ("etw. [ugs.] sagen", "etw. [ugs.] sagen"),
        ("{f}", ""),
    ],
)
def test_clean_pill(before, after):
    assert normalize_stored.clean_pill(before) == after


def test_only_pills_that_become_equal_collapse_and_empty_lists_stay():
    # equal before cleaning and untouched by it: both kept (NA2.1)
    assert normalize_stored.clean_pill_list(["Typ", "Typ"]) == (["Typ", "Typ"], 0)
    assert normalize_stored.clean_pill_list(["Typ", "Typ", "Typ {m}"]) == (["Typ", "Typ"], 1)
    senses = [{"definition": {"de": ["Typ", "Typ"], "en": []}, "examples": []}]
    cleaned, touched, _ = normalize_stored.clean_senses(senses)
    assert cleaned == senses and touched == 0
    # idempotent
    once, _ = normalize_stored.clean_pill_list(["Typ {m}", "Typ", "Kerl", "Kerl"])
    assert normalize_stored.clean_pill_list(once) == (once, 0)


def test_pills_that_become_equal_merge_and_empty_ones_drop():
    assert normalize_stored.clean_pill_list(["Typ {m}", "Typ"]) == (["Typ"], 2)
    assert normalize_stored.clean_pill_list(["{m}", "Kerl"]) == (["Kerl"], 1)
    assert normalize_stored.clean_pill_list(["Kerl", "Typ"]) == (["Kerl", "Typ"], 0)


def _seed_na2(client):
    return {
        "A": _create(client, text="fyr", senses=[{"definition": {"de": ["Kerl {m}", "Typ {m}"]}}]),
        "B": _create(client, text="å ta avskjed", senses=[{"definition": {"de": ["sich [Akk.] verabschieden"]}}]),
        "C": _create(client, text="typen", senses=[{"definition": {"de": ["Typ {m}", "Typ"]}}]),
        "AUF": _create(client, text="å håpe", senses=[{"definition": {"de": ["etw. [auf +Akk.] hoffen"]}}]),
        # F: a listening note — its type hides senses, the stored value is cleaned anyway.
        "F": _create(client, type="listening", text="fyren der", senses=[{"definition": {"de": ["Typ {m}"]}}]),
    }


def _set_ipa(note_id, value):
    # Straight into the row: a save through the API would normalise it.
    from db.models import Note
    from db.session import get_sessionmaker

    with get_sessionmaker()() as db:
        db.get(Note, note_id).transcription = value
        db.commit()


def test_normalize_stored_dry_run_apply_and_idempotent(client, smia_up):
    notes = _seed_na2(client)
    d = _create(client, text="kalv")
    e = _create(client, text="å vatne")
    _set_ipa(d["id"], "/ˈkɑːlv/")
    _set_ipa(e["id"], "[ˈʋâtnə̌]")
    before = {k: _get(client, n["id"]).get_json() for k, n in {**notes, "D": d, "E": e}.items()}

    out = io.StringIO()
    assert normalize_stored.run(apply=False, out=out) == 0
    report = out.getvalue()
    for key in ("A", "B", "C", "D", "E", "F"):
        assert before[key]["id"] in report
    assert "6 note(s) affected" in report
    assert '"/ˈkɑːlv/" -> "¹kɑːlv"' in report
    for key, note in before.items():
        assert _get(client, note["id"]).get_json() == note  # nothing written, updated_at included

    assert normalize_stored.run(apply=True, out=io.StringIO()) == 0
    after = {k: _get(client, n["id"]).get_json() for k, n in before.items()}
    assert after["A"]["senses"][0]["definition"]["de"] == ["Kerl", "Typ"]
    assert after["B"]["senses"][0]["definition"]["de"] == ["sich verabschieden"]
    assert after["C"]["senses"][0]["definition"]["de"] == ["Typ"]
    assert after["D"]["transcription"] == "¹kɑːlv"
    assert after["E"]["transcription"] == "²ʋatnə"
    assert after["F"]["senses"][0]["definition"]["de"] == ["Typ"]
    assert after["AUF"]["senses"][0]["definition"]["de"] == ["etw. [auf +Akk.] hoffen"]
    for key in ("A", "B", "C", "D", "E", "F"):
        assert after[key]["updated_at"] > before[key]["updated_at"]
    assert after["AUF"]["updated_at"] == before["AUF"]["updated_at"]

    out = io.StringIO()
    assert normalize_stored.run(apply=True, out=out) == 0
    assert "0 note(s) affected" in out.getvalue()


def test_normalize_stored_with_smia_down_fails_loudly_but_cleans_definitions(client, smia_down):
    a = _seed_na2(client)["A"]
    d = _create(client, text="kalv")
    _set_ipa(d["id"], "/ˈkɑːlv/")
    err = io.StringIO()
    assert normalize_stored.run(apply=True, out=io.StringIO(), err=err) == 2
    assert "IPA NORMALIZATION FAILED" in err.getvalue()
    assert _get(client, a["id"]).get_json()["senses"][0]["definition"]["de"] == ["Kerl", "Typ"]
    assert _get(client, d["id"]).get_json()["transcription"] == "/ˈkɑːlv/"


# ------------------------------------------------------------------ NA3 --


def test_saved_transcription_is_normalized(client, smia_up):
    note = _create(client, text="kalv")
    resp = client.patch(f"/api/notes/{note['id']}", json={"transcription": "/ˈkɑːlv/"}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json()["transcription"] == "¹kɑːlv"
    assert _get(client, note["id"]).get_json()["transcription"] == "¹kɑːlv"


def test_unchanged_transcription_asks_smia_nothing(client, smia_up):
    note = _create(client, text="kalv", transcription="/ˈkɑːlv/")
    assert note["transcription"] == "¹kɑːlv"
    smia_up.clear()
    client.patch(f"/api/notes/{note['id']}", json={"text": "kalven", "transcription": "¹kɑːlv"}, headers=AUTH)
    assert smia_up == []


def test_smia_down_saves_the_transcription_as_typed(client, smia_down):
    note = _create(client, text="kalv")
    resp = client.patch(f"/api/notes/{note['id']}", json={"transcription": "/ˈkɑːlv/"}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json()["transcription"] == "/ˈkɑːlv/"


# ------------------------------------------------------------------ NA5 --

LYGE = {"headword": "å lyge", "inflections": {"presens": "lyger", "preteritum": "løy", "perfektum": "har løyet"}}


def test_variants_round_trip_and_read_api(client):
    note = _create(client, text="å lyve", headword="å lyve", status="ready", variants=[LYGE])
    assert note["variants"] == [LYGE]
    served = {n["id"]: n for n in client.get("/api/notes", headers=AUTH).get_json()}
    assert served[note["id"]]["variants"] == [LYGE]
    plain = _create(client, text="bil", status="ready")
    served = {n["id"]: n for n in client.get("/api/notes", headers=AUTH).get_json()}
    assert served[plain["id"]]["variants"] == []


def test_variants_are_validated_and_blank_blocks_dropped(client):
    note = _create(client, text="å lyve")
    resp = client.patch(
        f"/api/notes/{note['id']}",
        json={"variants": [{"headword": "  å   lyge ", "inflections": {"presens": "lyger", "preteritum": ""}}, {"headword": "", "inflections": {}}]},
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert resp.get_json()["variants"] == [{"headword": "å lyge", "inflections": {"presens": "lyger"}}]
    bad = client.patch(f"/api/notes/{note['id']}", json={"variants": [{"headword": "", "inflections": {"presens": "x"}}]}, headers=AUTH)
    assert bad.status_code == 400
    bad = client.patch(f"/api/notes/{note['id']}", json={"variants": "å lyge"}, headers=AUTH)
    assert bad.status_code == 400


def test_type_change_hides_variants_and_never_deletes_them(client):
    # A ready note never changes type in place (D176), so the draft switches
    # type and is then marked ready.
    note = _create(client, text="å lyve", variants=[LYGE])
    client.patch(f"/api/notes/{note['id']}", json={"type": "expression"}, headers=AUTH)
    client.patch(f"/api/notes/{note['id']}", json={"type": "word"}, headers=AUTH)
    assert _get(client, note["id"]).get_json()["variants"] == [LYGE]
    client.patch(f"/api/notes/{note['id']}", json={"type": "expression", "status": "ready"}, headers=AUTH)
    served = {n["id"]: n for n in client.get("/api/notes", headers=AUTH).get_json()}
    assert served[note["id"]]["variants"] == []
    assert _get(client, note["id"]).get_json()["variants"] == [LYGE]


def test_search_matches_a_variant_headword_and_form(client):
    lyve = _create(client, text="å lyve", headword="å lyve", variants=[LYGE])
    _create(client, text="bil")
    for q in ("lyge", "lyger"):
        rows = client.get(f"/api/notes/authoring?q={q}", headers=AUTH).get_json()["notes"]
        assert [n["id"] for n in rows] == [lyve["id"]], q
    rows = client.get("/api/notes/authoring?q=lyge&scope=senses", headers=AUTH).get_json()["notes"]
    assert rows == []


def test_a_shared_spelling_relates_but_never_makes_identical(client):
    lyve = _create(client, text="å lyve", headword="å lyve", status="ready", variants=[LYGE])
    lyge = _create(client, text="å lyge", headword="å lyge")
    similar = client.get(f"/api/notes/{lyge['id']}/similar", headers=AUTH).get_json()
    match = next(m for m in similar if m["id"] == lyve["id"])
    assert "spelling variant" in [r["label"] for r in match["reasons"]]
    assert client.get(f"/api/notes/{lyge['id']}/identical", headers=AUTH).get_json() == []
    # and from the other side
    similar = client.get(f"/api/notes/{lyve['id']}/similar", headers=AUTH).get_json()
    assert lyge["id"] in [m["id"] for m in similar]


# ------------------------------------------------------------------ NA6 --


def test_delete_draft_still_hard_deletes(client):
    note = _create(client, text="å tørke")
    assert client.delete(f"/api/notes/{note['id']}", headers=AUTH).status_code == 204
    assert _get(client, note["id"]).status_code == 404


def test_replace_overwrites_the_ready_note_from_a_same_type_draft(client):
    ready = _create(client, text="å ta farvel", status="ready", senses=[{"definition": {"de": ["sich verabschieden"]}}])
    draft = _create(client, text="å skylle", senses=[{"definition": {"de": ["spülen"]}}])
    resp = client.post(f"/api/notes/{ready['id']}/replace", json={"draft_id": draft["id"]}, headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["id"] == ready["id"] and body["seq"] == ready["seq"]
    assert body["text"] == "å skylle" and body["status"] == "ready" and body["type"] == "word"
    assert body["senses"][0]["definition"]["de"] == ["spülen"]
    assert body["deleted_ids"] == [draft["id"]]
    assert _get(client, draft["id"]).status_code == 404
    pulled = client.get("/api/notes", query_string={"since": ready["updated_at"]}, headers=AUTH).get_json()
    assert ready["id"] in [n["id"] for n in pulled]


def test_replace_refuses_other_types_ready_notes_and_drafts(client):
    ready = _create(client, text="å ta farvel", status="ready")
    expr = _create(client, type="expression", text="ta det med ro")
    other_ready = _create(client, text="hus", status="ready")
    draft = _create(client, text="å skylle")
    assert client.post(f"/api/notes/{ready['id']}/replace", json={"draft_id": other_ready["id"]}, headers=AUTH).status_code == 400
    assert client.post(f"/api/notes/{ready['id']}/replace", json={}, headers=AUTH).status_code == 400
    assert client.post(f"/api/notes/{draft['id']}/replace", json={"draft_id": draft["id"]}, headers=AUTH).status_code == 400
    assert _get(client, ready["id"]).get_json()["text"] == "å ta farvel"
    # another type is accepted (refurbishing-fixes follow-up): the ready note keeps its type
    resp = client.post(f"/api/notes/{ready['id']}/replace", json={"draft_id": expr["id"]}, headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    body = _get(client, ready["id"]).get_json()
    assert body["text"] == "ta det med ro" and body["type"] == "word" and body["status"] == "ready"
    assert _get(client, expr["id"]).status_code == 404


def test_move_creates_a_draft_of_the_new_type_and_replaces_the_ready_note(client):
    sense = {"definition": {"de": ["sich verabschieden"]}, "complement": "(med noen/noe)", "examples": []}
    ready = _create(client, text="å ta farvel", headword="å ta farvel", pos="verb", status="ready", senses=[sense])
    draft = _create(client, text="å skylle")
    resp = client.post(
        f"/api/notes/{ready['id']}/move",
        json={"type": "expression", "draft_id": draft["id"], "values": {"text": "å ta farvel", "pos": "verb"}},
        headers=AUTH,
    )
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    moved, replaced = body["moved"], body["replaced"]
    assert moved["type"] == "expression" and moved["status"] == "draft" and moved["text"] == "å ta farvel"
    assert moved["senses"] == [sense]
    assert replaced["id"] == ready["id"] and replaced["text"] == "å skylle"
    assert replaced["type"] == "word" and replaced["status"] == "ready"
    assert _get(client, draft["id"]).status_code == 404


def test_move_with_unsaved_edits_and_refusals(client):
    ready = _create(client, text="å ta farvel", status="ready")
    draft = _create(client, text="å skylle")
    expr_draft = _create(client, type="expression", text="ta det med ro")
    # a draft of another type is a valid replacement now (refurbishing-fixes follow-up)
    assert expr_draft["type"] == "expression"
    # same type as now: accepted since stabbur-refurbishing-fixes (Back to
    # draft) — covered by the back-to-draft tests below, not here
    # a draft is not moved (it switches type in place)
    resp = client.post(f"/api/notes/{draft['id']}/move", json={"type": "expression", "draft_id": ready["id"]}, headers=AUTH)
    assert resp.status_code == 400
    resp = client.post(
        f"/api/notes/{ready['id']}/move",
        json={"type": "expression", "draft_id": draft["id"], "values": {"text": "å ta farvel med"}},
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert resp.get_json()["moved"]["text"] == "å ta farvel med"
    assert _get(client, ready["id"]).get_json()["text"] == "å skylle"


def _merge(client, **body):
    return client.post("/api/notes/merge", json=body, headers=AUTH)


def test_merge_matrix(client):
    # ready + ready: the merged-away one is replaced by a picked draft
    hus = _create(client, text="hus", status="ready")
    huset = _create(client, text="huset", status="ready")
    vaske = _create(client, text="å vaske", senses=[{"definition": {"en": ["to wash"]}}])
    assert _merge(client, survivor_id=hus["id"], absorbed_ids=[huset["id"]], take={}).status_code == 400
    resp = _merge(client, survivor_id=hus["id"], absorbed_ids=[huset["id"]], take={"senses": huset["id"]}, replace={huset["id"]: vaske["id"]})
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["replaced"] == {huset["id"]: vaske["id"]}
    assert _get(client, huset["id"]).get_json()["text"] == "å vaske"
    assert _get(client, vaske["id"]).status_code == 404

    # ready + draft, draft into ready: the draft is deleted
    rengjore = _create(client, text="å rengjøre", status="ready")
    d1 = _create(client, text="å vaske")
    assert _merge(client, survivor_id=rengjore["id"], absorbed_ids=[d1["id"]], take={}).status_code == 200
    assert _get(client, d1["id"]).status_code == 404

    # ready + draft, ready into draft: the ready one is replaced by another draft
    d2 = _create(client, text="å skylle")
    d3 = _create(client, text="å tørke")
    resp = _merge(client, survivor_id=d2["id"], absorbed_ids=[rengjore["id"]], take={}, replace={rengjore["id"]: d3["id"]})
    assert resp.status_code == 200, resp.get_json()
    assert _get(client, rengjore["id"]).get_json()["text"] == "å tørke"
    assert _get(client, rengjore["id"]).get_json()["status"] == "ready"

    # draft + draft: the merged-away one is deleted, no replace step
    d4 = _create(client, text="å lyve")
    assert _merge(client, survivor_id=d2["id"], absorbed_ids=[d4["id"]], take={}).status_code == 200
    assert _get(client, d4["id"]).status_code == 404


# ---------------------------------------------------- ready lock (D176) --


def test_a_ready_note_never_goes_back_to_draft_or_changes_type_in_place(client):
    ready = _create(client, text="å ta farvel", status="ready")
    for body in ({"status": "draft"}, {"type": "expression"}, {"status": "draft", "text": "x"}):
        resp = client.patch(f"/api/notes/{ready['id']}", json=body, headers=AUTH)
        assert resp.status_code == 409, body
    stored = _get(client, ready["id"]).get_json()
    assert stored["status"] == "ready" and stored["type"] == "word" and stored["text"] == "å ta farvel"
    # so DELETE still refuses it
    assert client.delete(f"/api/notes/{ready['id']}", headers=AUTH).status_code != 204
    # a round-trip with the same status/type, and draft -> ready, still work
    assert client.patch(f"/api/notes/{ready['id']}", json={"status": "ready", "type": "word", "text": "å ta farvel!"}, headers=AUTH).status_code == 200
    draft = _create(client, text="å skylle")
    resp = client.patch(f"/api/notes/{draft['id']}", json={"status": "ready", "type": "expression"}, headers=AUTH)
    assert resp.status_code == 200 and resp.get_json()["status"] == "ready"


def test_merge_survivor_values_cannot_unmark_or_retype_a_ready_survivor(client):
    ready = _create(client, text="hus", status="ready")
    for values in ({"status": "draft"}, {"type": "expression"}):
        d = _create(client, text="huset")
        resp = _merge(client, survivor_id=ready["id"], absorbed_ids=[d["id"]], take={}, survivor_values=values)
        assert resp.status_code == 409, values
        assert _get(client, d["id"]).status_code == 200
    assert _get(client, ready["id"]).get_json()["status"] == "ready"


def test_move_validates_values_as_the_new_type_and_keeps_the_language(client):
    ready = _create(client, text="å ta farvel", status="ready")
    draft = _create(client, text="å skylle")
    resp = client.post(
        f"/api/notes/{ready['id']}/move",
        json={"type": "expression", "draft_id": draft["id"], "values": {"source_lang": "de"}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    resp = client.post(
        f"/api/notes/{ready['id']}/move",
        json={"type": "expression", "draft_id": draft["id"], "values": {"senses": "nope"}},
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert _get(client, ready["id"]).get_json()["text"] == "å ta farvel"
    assert _get(client, draft["id"]).status_code == 200


# ------------------------------------------------------------- dev seed --


def test_seed_refuses_without_the_dev_override_marker(client, monkeypatch):
    from scripts import seed_additional_features as seed

    monkeypatch.delenv("STABBUR_DEV_SEED", raising=False)
    with pytest.raises(SystemExit) as exc:
        seed.main(["--dev"])
    assert "STABBUR_DEV_SEED" in str(exc.value.code)


def test_seed_rerun_never_deletes_a_ready_note(client, monkeypatch):
    from scripts import seed_additional_features as seed

    monkeypatch.setenv("STABBUR_DEV_SEED", "1")
    assert seed.main(["--dev"]) == 0
    rows = client.get("/api/notes/authoring", query_string={"status": "ready", "limit": 200}, headers=AUTH).get_json()["notes"]
    ready = {n["text"]: n["id"] for n in rows}
    drafts = client.get("/api/notes/authoring", query_string={"status": "draft", "q": "å vaske"}, headers=AUTH).get_json()["notes"]
    # an acceptance flow: replace a ready seed note from a seed draft
    resp = client.post(f"/api/notes/{ready['å rengjøre']}/replace", json={"draft_id": drafts[0]["id"]}, headers=AUTH)
    assert resp.status_code == 200
    assert seed.main(["--dev"]) == 0
    for note_id in ready.values():
        assert _get(client, note_id).get_json()["status"] == "ready"
    assert _get(client, ready["å rengjøre"]).get_json()["text"] == "å rengjøre"


# ------------------------------------------- refurbishing-fixes: item 8 --


def test_back_to_draft_spills_ready_content_into_a_new_draft(client):
    sense = {"definition": {"nb": ["sanke"]}, "examples": [{"nb": "Vi samler."}]}
    ready = _create(client, text="samle", headword="å samle", pos="verb", status="ready", senses=[sense])
    moved_texts = []
    for body_type in ({}, {"type": "word"}):
        draft = _create(client, text="å samle", headword="å samle")
        resp = client.post(
            f"/api/notes/{ready['id']}/move",
            json={**body_type, "draft_id": draft["id"], "values": {} if moved_texts else {"text": "samle!"}},
            headers=AUTH,
        )
        assert resp.status_code == 200, resp.get_json()
        body = resp.get_json()
        moved, replaced = body["moved"], body["replaced"]
        assert moved["status"] == "draft" and moved["type"] == "word" and moved["id"] != ready["id"]
        assert replaced["id"] == ready["id"] and replaced["status"] == "ready" and replaced["type"] == "word"
        assert replaced["text"] == "å samle"
        assert body["deleted_ids"] == [draft["id"]]
        assert _get(client, draft["id"]).status_code == 404
        assert _get(client, moved["id"]).get_json()["status"] == "draft"
        moved_texts.append(moved["text"])
    # first round: the stored content with the unsaved edit on top; second
    # round: what the first round put into the ready slot
    assert moved_texts == ["samle!", "å samle"]
    assert _get(client, ready["id"]).get_json()["senses"] == []


def test_back_to_draft_rejections_and_d176_guard(client):
    ready = _create(client, text="samle", status="ready")
    draft = _create(client, text="å samle")
    expr = _create(client, type="expression", text="samle seg")
    other_ready = _create(client, text="hus", status="ready")
    # (a tombstone replacement is the shared `_replacement_draft_error`
    # guard, covered by test_duplicates; no route creates one any more)
    for bad in (other_ready["id"], "no-such-id"):
        assert client.post(f"/api/notes/{ready['id']}/move", json={"draft_id": bad}, headers=AUTH).status_code in (400, 404)
    # a draft note is not the subject of a move
    assert client.post(f"/api/notes/{draft['id']}/move", json={"draft_id": draft["id"]}, headers=AUTH).status_code == 400
    # mismatched source_lang
    resp = client.post(f"/api/notes/{ready['id']}/move", json={"draft_id": draft["id"], "values": {"source_lang": "sv"}}, headers=AUTH)
    assert resp.status_code == 400
    assert _get(client, ready["id"]).get_json()["text"] == "samle"
    assert _get(client, draft["id"]).status_code == 200
    # D176 still armed
    assert client.patch(f"/api/notes/{ready['id']}", json={"status": "draft"}, headers=AUTH).status_code == 409
    assert _get(client, ready["id"]).get_json()["status"] == "ready"


# ------------------------------------------ refurbishing-fixes: item 16 --


def test_empty_senses_are_not_stored(client):
    keep = {"definition": {"nb": ["samles"]}, "examples": []}
    examples_only = {"definition": {}, "examples": [{"nb": "Vi samles."}, {"nb": "De samles."}]}
    note = _create(
        client,
        text="å samle",
        senses=[
            {"definition": {}, "examples": []},
            keep,
            {"definition": {"nb": ["  "]}, "examples": []},
            {"definition": {}, "complement": "seg", "examples": []},
            {"definition": {"en": [""]}, "provider": "ordbokene", "examples": []},
            examples_only,
        ],
    )
    got = _get(client, note["id"]).get_json()["senses"]
    assert got == [keep, examples_only]
    resp = client.patch(f"/api/notes/{note['id']}", json={"senses": [{"definition": {}, "examples": []}]}, headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    assert _get(client, note["id"]).get_json()["senses"] == []


def test_merge_carrying_an_empty_sense_stores_none(client):
    a = _create(client, text="hus", senses=[{"definition": {"nb": ["bolig"]}, "examples": []}])
    b = _create(client, text="huset")
    resp = _merge(
        client,
        survivor_id=a["id"],
        absorbed_ids=[b["id"]],
        take={"senses": b["id"]},
        survivor_values={"senses": [{"definition": {"nb": ["bolig"]}, "examples": []}, {"definition": {}, "complement": "seg", "examples": []}]},
    )
    assert resp.status_code == 200, resp.get_json()
    assert _get(client, a["id"]).get_json()["senses"] == [{"definition": {"nb": ["bolig"]}, "examples": []}]


def test_merge_sense_lists_drops_stored_empty_senses():
    from routes.notes import _merge_sense_lists

    keep = {"definition": {"nb": ["bolig"]}, "examples": []}
    ex_only = {"definition": {}, "examples": [{"nb": "Huset er stort."}]}
    empty = {"definition": {}, "examples": []}
    blank = {"definition": {"nb": ["  "]}, "complement": "seg", "examples": []}
    assert _merge_sense_lists([keep, empty], [blank, ex_only, empty]) == [keep, ex_only]


def test_back_to_draft_with_another_type_keeps_the_ready_type(client):
    ready = _create(client, text="samle", status="ready")
    expr = _create(client, type="expression", text="samle seg")
    resp = client.post(f"/api/notes/{ready['id']}/move", json={"draft_id": expr["id"]}, headers=AUTH)
    assert resp.status_code == 200, resp.get_json()
    body = resp.get_json()
    assert body["replaced"]["id"] == ready["id"] and body["replaced"]["type"] == "word"
    assert body["replaced"]["text"] == "samle seg" and body["replaced"]["status"] == "ready"
    assert body["moved"]["type"] == "word" and body["moved"]["text"] == "samle" and body["moved"]["status"] == "draft"

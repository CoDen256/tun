"""
scripts/seed_duplicates_acceptance.py — the seed data that
openspec/changes/stabbur-duplicates/acceptance.md is verified against, created
through the real HTTP API of a DEV stabbur (never a direct DB write).

Stdlib only, so it runs from the host with any python3:

    python3 stabbur/scripts/seed_duplicates_acceptance.py [base_url]

`base_url` defaults to http://127.0.0.1:5056 (the dev port published by
stabbur/compose.override.yaml). Only a loopback URL is accepted — this must
never seed a production database. Auth: `Authorization: Bearer
$INTERNAL_TOKEN` when INTERNAL_TOKEN is set, otherwise the gateway marker
header (accepted by the backend on its loopback-only dev port).

Idempotent per note: a note whose (type, text) already exists is left alone.

Creates (acceptance.md "Seed data"):
  word  hus          ready  substantiv, inflections incl. bestemt entall "huset", en "house"
  word  huset        ready  en "the house"
  word  et hus       draft
  word  å vaske      draft  verb, en "to wash"
  word  vaske seg    draft
  expr  hus          draft
  word  en stol      draft
  gram  Jeg har ikke tid    draft, rule "Ikke står etter det bøyde verbet"
  word  å glede seg  draft  verb, rule "Refleksive verb" linked
plus, for A3.10, a capture-promoted word draft "å lese" with a short audio
blob (its capture shows in GET /api/captures?unattached=true only if a note
stops carrying that audio).
"""

from __future__ import annotations

import io
import json
import math
import os
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5056").rstrip("/")
host = urllib.parse.urlparse(BASE).hostname
if host not in ("127.0.0.1", "localhost", "::1"):
    sys.exit(f"refusing to seed {BASE}: only a loopback dev stabbur may be seeded")


def _headers(extra=None):
    h = {}
    token = os.environ.get("INTERNAL_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    else:
        h["X-Tun-Operator"] = "1"
    h.update(extra or {})
    return h


def call(method, path, body=None, raw=None, content_type=None):
    data = raw
    headers = _headers()
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            text = resp.read().decode()
            return resp.status, (json.loads(text) if text else None)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


def tone_wav() -> bytes:
    """0.6 s of a soft 440 Hz tone — just something real to play."""
    buf = io.BytesIO()
    rate = 16000
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(6000 * math.sin(2 * math.pi * 440 * i / rate))) for i in range(int(rate * 0.6))
        )
        w.writeframes(frames)
    return buf.getvalue()


def upload_blob(data: bytes) -> str:
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"seed.wav\"\r\n"
        "Content-Type: audio/wav\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    status, resp = call("POST", "/blobs", raw=body, content_type=f"multipart/form-data; boundary={boundary}")
    assert status == 200, (status, resp)
    return resp["sha256"]


def existing():
    status, resp = call("GET", "/api/notes/authoring?limit=200")
    assert status == 200, (status, resp)
    return {(n["type"], n["text"]): n for n in resp["notes"]}


def rule(title, html):
    status, rules = call("GET", "/api/grammar_rules")
    assert status == 200, (status, rules)
    for r in rules:
        if r["title"] == title:
            return r["id"]
    status, resp = call("POST", "/api/grammar_rules", {"title": title, "html": html})
    assert status == 201, (status, resp)
    return resp["id"]


def main():
    have = existing()
    ikke = rule(
        "Ikke står etter det bøyde verbet",
        "<p>I en hovedsetning står <em>ikke</em> rett etter det bøyde verbet: Jeg <em>har ikke</em> tid.</p>",
    )
    refl = rule(
        "Refleksive verb",
        "<p>Et refleksivt verb har et refleksivt pronomen som viser tilbake på subjektet: "
        "jeg gleder <em>meg</em>, hun gleder <em>seg</em>.</p>",
    )
    notes = [
        dict(type="word", text="hus", status="ready", pos="substantiv", lemma="hus",
             inflections={"article": "et", "sg_indef": "hus", "sg_def": "huset", "pl_indef": "hus", "pl_def": "husa"},
             transcription="hʉːs", translations=[{"lang": "en", "text": "house"}],
             examples=["Vi bor i et rødt hus."]),
        dict(type="word", text="huset", status="ready", transcription="ˈhʉːsə",
             translations=[{"lang": "en", "text": "the house"}], examples=["Huset ligger ved sjøen."]),
        dict(type="word", text="et hus", status="draft", pos="substantiv",
             translations=[{"lang": "en", "text": "a house"}]),
        dict(type="word", text="å vaske", status="draft", pos="verb", lemma="vaske",
             inflections={"infinitiv": "vaske", "presens": "vasker", "preteritum": "vasket", "perfektum": "vasket"},
             translations=[{"lang": "en", "text": "to wash"}], examples=["Jeg må vaske bilen."]),
        dict(type="word", text="vaske seg", status="draft",
             translations=[{"lang": "en", "text": "to wash oneself"}]),
        dict(type="expression", text="hus", status="draft", translations=[{"lang": "en", "text": "house (expression)"}]),
        dict(type="word", text="en stol", status="draft", pos="substantiv", lemma="stol",
             inflections={"article": "en", "sg_indef": "stol", "sg_def": "stolen", "pl_indef": "stoler", "pl_def": "stolene"},
             transcription="stuːl", translations=[{"lang": "en", "text": "a chair"}], examples=["Sett deg på stolen."]),
        dict(type="grammar", text="Jeg har ikke tid", status="draft", grammar_rule_id=ikke,
             translations=[{"lang": "en", "text": "I don't have time"}]),
        dict(type="word", text="å glede seg", status="draft", pos="verb", lemma="glede seg", grammar_rule_id=refl,
             translations=[{"lang": "en", "text": "to look forward to"}]),
    ]
    for n in notes:
        key = (n["type"], n["text"])
        if key in have:
            print(f"exists   {key[0]:<10} {key[1]!r}  {have[key]['id']}")
            continue
        status, resp = call("POST", "/api/notes", dict(source_lang="no", **n))
        assert status == 201, (status, resp)
        print(f"created  {key[0]:<10} {key[1]!r}  {resp['id']}  ({resp['status']})")

    if ("word", "å lese") in have:
        print(f"exists   word       'å lese'  {have[('word', 'å lese')]['id']}")
    else:
        sha = upload_blob(tone_wav())
        status, resp = call(
            "POST",
            "/api/captures",
            {
                "id": f"seed-dup-{uuid.uuid4().hex[:8]}",
                "selected_text": "å lese",
                "source": {"web": "https://example.com/seed-duplicates"},
                "audio_blob": sha,
                "audio_sel_ms": [0, 600],
                "translations": [{"lang": "en", "text": "to read"}],
            },
        )
        assert status == 201, (status, resp)
        print(f"created  word       'å lese'  {resp['note']['id']}  (draft, from capture {resp['capture']['id']})")

    status, dups = call("GET", "/api/notes/duplicates")
    print(f"\nduplicates: {dups['group_count']} groups, {dups['ready_group_count']} with 2+ ready")
    for g in dups["groups"]:
        print(f"  {g['key']!r:<12} {g['type']:<10} " + ", ".join(f"{n['text']} ({n['status']})" for n in g["notes"]))


if __name__ == "__main__":
    main()

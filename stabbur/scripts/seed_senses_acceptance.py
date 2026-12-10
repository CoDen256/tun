"""
scripts/seed_senses_acceptance.py — the PRE-MIGRATION seed that
openspec/changes/stabbur-senses-model/acceptance.md (SM-A01..A06, SM-B05) is
verified against, created through the real HTTP API of a DEV stabbur that is
still at the revision BEFORE the senses migration (it posts `lemma` and
`examples`, which only the old API accepts). Run it, note the notes count it
prints, then rebuild stabbur-backend so the migration runs.

Stdlib only, so it runs from the host with any python3:

    python3 stabbur/scripts/seed_senses_acceptance.py [base_url]

`base_url` defaults to http://127.0.0.1:5056 (the dev port published by
stabbur/compose.override.yaml). Only a loopback URL is accepted — this must
never seed a production database. Auth: `Authorization: Bearer
$INTERNAL_TOKEN` when INTERNAL_TOKEN is set, otherwise the gateway marker
header (accepted by the backend on its loopback-only dev port).

Idempotent per note: a note whose (type, text) already exists is left alone.
Against a post-migration stabbur it refuses (the old fields no longer exist).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5056").rstrip("/")
host = urllib.parse.urlparse(BASE).hostname
if host not in ("127.0.0.1", "localhost", "::1"):
    sys.exit(f"refusing to seed {BASE}: only a loopback dev stabbur may be seeded")


def _headers():
    token = os.environ.get("INTERNAL_TOKEN")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {"X-Tun-Operator": "1"}


def call(method, path, body=None):
    headers = _headers()
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            text = resp.read().decode()
            return resp.status, (json.loads(text) if text else None)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


def all_notes():
    notes, offset = [], 0
    while True:
        status, resp = call("GET", f"/api/notes/authoring?limit=200&offset={offset}")
        assert status == 200, (status, resp)
        page = resp["notes"]
        notes += page
        if len(page) < 200:
            return notes
        offset += 200


NOTES = [
    # SM-A01
    dict(type="word", text="bil", translations=[
        {"lang": "en", "text": "car"}, {"lang": "en", "text": "automobile"}, {"lang": "de", "text": "Auto"}],
        examples=["Bilen er rød.", "Jeg kjører bil."]),
    # SM-A02
    dict(type="expression", text="i det hele tatt", translations=[{"lang": "en", "text": "at all"}]),
    # SM-A03
    dict(type="word", text="tom"),
    # SM-A04
    dict(type="listening", text="hei", translations=[{"lang": "en", "text": "hello"}], examples=["Hei!"]),
    # SM-A05
    dict(type="word", text="kaste", lemma="kaste"),
    # SM-B05
    dict(type="word", text="tanke", lemma="tanke", pos="substantiv"),
]


def main():
    before = all_notes()
    if before and "lemma" not in before[0]:
        sys.exit("this stabbur is already past the senses migration — the seed must run before it")
    have = {(n["type"], n["text"]): n for n in before}
    for n in NOTES:
        key = (n["type"], n["text"])
        if key in have:
            print(f"exists   {key[0]:<10} {key[1]!r}  {have[key]['id']}")
            continue
        status, resp = call("POST", "/api/notes", dict(source_lang="no", **n))
        assert status == 201, (status, resp)
        print(f"created  {key[0]:<10} {key[1]!r}  {resp['id']}")
    print(f"\nlive notes listed by /api/notes/authoring (pre-migration): {len(all_notes())}")


if __name__ == "__main__":
    main()

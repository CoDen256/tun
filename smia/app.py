"""
app.py — smia's Flask entrypoint. Registers auth (D-S6), imports every
adapter module so provider registration runs before the first request, and
mounts the provider-catalog routes (`/providers`, `/health`) plus each
kind's lookup routes once that kind has an adapter.

Run: `flask --app app run` (dev) with DATABASE_URL set. Auth is the shared
check (libs/pyservice/auth.py) — the gateway marker or INTERNAL_TOKEN.
"""

from __future__ import annotations

import base64
import hashlib
import os

from flask import Flask, Response, jsonify, request
from flask_cors import CORS
from pyservice.auth import register_auth
from pyservice.icon import register_icon
from pyservice.prefix import forwarded_prefix, render_page

import audio_cache
import cache
from ipa_dialects import DIALECTS
from example_text import normalise_examples_payload
from db.session import session_scope

# static_folder="ui" / static_url_path="/static" is what moves the UI to the
# prefix root (unified-auth 5.1, superseding D46's /ui convention): the page
# itself is served at `/` and Flask's own static handler serves ui/ under
# `/static/`. Behind the gateway that is `/smia/` and `/smia/static/`.
app = Flask(__name__, static_folder="ui", static_url_path="/static")
# flask-cors IS STILL LIVE HERE, AND THAT IS NOT WHAT THE SURROUNDING
# DOCUMENTATION USED TO SAY (corrected 2026-11-14, P57). `libs/pyservice/auth.py`
# claimed the service-side CORS answer had been removed in favour of the
# gateway's, and grind/caddy/Caddyfile reasons at length about "the gateway's
# `*` policy" as though it were the only one. Measured, with the stack up:
#
#   curl -H 'Origin: https://evil.example' .../smia/health
#       -> Access-Control-Allow-Origin: https://evil.example
#
# So there are TWO policies, in two places, and they disagree: the gateway
# answers the PREFLIGHT with `*`, and this line answers the ACTUAL request by
# REFLECTING whatever Origin asked.
#
# Kept, deliberately, until the extension lands (unified-auth 6.1/6.2). The
# gateway sets Access-Control-Allow-Origin on the preflight only — nothing in
# the Caddyfile adds it to a real response — so deleting this line would let
# a cross-origin preflight succeed and then have the browser discard the
# answer to the request it authorised. hover-translate (D154) is exactly that
# client and it is not in this repository, so the regression could not be
# caught here.
#
# Not exploitable as it stands: `Access-Control-Allow-Credentials` is never
# set, so a browser will not attach the operator cookie or basic credential to
# a cross-origin request, and a response read this way carries no authority
# the caller did not already have. It is a documentation defect, recorded
# rather than silently left: two CORS policies with a comment claiming one.
CORS(app)
app.json.sort_keys = False  # key order is part of /inflections' contract (AF7); jsonify sorted alphabetically
app.json.ensure_ascii = False  # IPA/Norwegian characters as literal UTF-8, not \uXXXX escapes
register_auth(app)

# The tab icon: libs/icons/smia.svg, served at this service's own
# /icon.svg (libs/pyservice/icon.py). The <head> link is in the page.
register_icon(app, "smia")

import adapters  # noqa: F401,E402  (imported for registration side-effects only)
from norwegian import parse_query  # noqa: E402
from ordering import (  # noqa: E402
    order_definitions_payload,
    order_examples_payload,
    order_inflections_payload,
    order_tts_payload,
)
from routes.generic import register_lookup_routes  # noqa: E402


# One request vocabulary for every kind (provider-contract-unify D2c):
# the identifying field is `query`, /translations names its languages
# `lang_from`/`lang_to`, and NO kind accepts a `gender` field — a gender
# hint is the article inside `query` (D2b). The old names (`text`, `word`,
# `from`, `to`) are REJECTED, never aliased: a caller still sending them
# would otherwise silently get a differently-shaped answer.
#
# The rename also key-versions the lookup cache for free: `input_hash`
# hashes the extracted input dict, so every pre-change row is unreachable
# under the new field names and no stale shape can be served.


def _reject_retired_fields(body: dict) -> None:
    if "gender" in body:
        raise ValueError(
            "unknown field: gender — a gender hint is the article inside query (en/ei/et)"
        )


def _require(body: dict, *fields: str) -> None:
    _reject_retired_fields(body)
    missing = [f for f in fields if f not in body]
    if missing:
        raise ValueError(f"{' and '.join(fields)} are required")


INFLECTIONS_CACHE_VERSION = 2  # 1 = smia-provider-unification's shape


def _extract_inflections_input(body: dict) -> dict:
    _require(body, "query", "lang")
    # `v` key-versions the cache (AF9, the same trick IF9 got for free from
    # the field rename): it is part of the hashed input, so every pre-change
    # row — old `lemma`/`gender`/list-`pos` shape — is unreachable.
    return {"query": body["query"], "lang": body["lang"], "v": INFLECTIONS_CACHE_VERSION}


register_lookup_routes(
    app, "inflections", _extract_inflections_input, order=order_inflections_payload
)


from routes.ipa import register_ipa_routes  # noqa: E402

register_ipa_routes(app)


# TA14: every decision in `tts-afterfixes` changes the stored shape, so a
# row written before it must be unreachable. Same mechanism IF9/AF9/PA11
# used — the version is part of the cache INPUT, so the id differs and
# nothing has to be purged by hand.
TTS_CACHE_VERSION = 2


def _extract_tts_input(body: dict) -> dict:
    _require(body, "query", "lang")
    if "lemma" in body:
        # TA11, mirroring /ipa's PA8 guard: no lemma filter exists, and
        # accepting the field silently would let a caller believe it had
        # narrowed the answer.
        raise ValueError(
            "unknown field: lemma — /tts does not filter by lemma; query the headword instead"
        )
    return {"query": body["query"], "lang": body["lang"], "v": TTS_CACHE_VERSION}


# /tts has its own GET: the tts-api spec's `GET /tts/{sha256}` (raw audio
# bytes, keyed on the *audio's* content hash) shares a path shape with the
# generic lookup-cache `GET /<kind>/{id}` (metadata, keyed on the
# *request's* resource id) — register_get=False skips the generic GET so
# this single handler can serve both: resource-id metadata if it matches a
# cached /tts lookup, else raw bytes if it matches a cached audio clip.
def _attach_speaker_dialect(payload):
    """TA3, applied on the way OUT (after the cache read) so a newly
    assigned dialect shows up on the very next request without the
    recording being fetched again. An unassigned speaker is left with no
    `dialect` key."""
    if not isinstance(payload, dict):
        return payload
    candidates = payload.get("candidates")
    provider = payload.get("provider")
    if not isinstance(candidates, list) or not provider:
        return payload
    voices = {c["voice"] for c in candidates if isinstance(c, dict) and c.get("voice")}
    if not voices:
        return payload

    from sqlalchemy import text as sa_text

    with session_scope() as db:
        assigned = {
            row.speaker: row.dialect
            for row in db.execute(
                sa_text(
                    "SELECT speaker, dialect FROM speaker_dialect "
                    "WHERE provider = :p AND speaker = ANY(:s)"
                ),
                {"p": provider, "s": list(voices)},
            ).all()
        }
    if not assigned:
        return payload
    return {**payload, "candidates": [
        {**c, "dialect": assigned[c["voice"]]}
        if isinstance(c, dict) and c.get("voice") in assigned and "dialect" not in c
        else c
        for c in candidates
    ]}


register_lookup_routes(
    app,
    "tts",
    _extract_tts_input,
    register_get=False,
    order=order_tts_payload,
    read_text_pos=True,
    transform_payload=_attach_speaker_dialect,
)


@app.route("/tts/<key>", methods=["GET"])
def get_tts(key):
    with session_scope() as db:
        payload = cache.fetch_by_id(db, "tts", key)
        if payload is not None:
            # The speaker->dialect join is applied on the way OUT (TA3), so
            # it has to happen here too: this handler bypasses the generic
            # route, and without it the `Location` of a POST answers the
            # same resource with no `dialect` on it.
            return jsonify(_attach_speaker_dialect(payload)), 200
        audio = audio_cache.fetch(db, key)
        if audio is not None:
            data, content_type = audio
            return Response(data, mimetype=content_type)
    return jsonify({"error": "not found"}), 404


# --- speakers (tts-afterfixes TA3) -----------------------------------------
#
# dict.cc names its contributor and says nothing about dialect, so which
# dialect a speaker speaks is the operator's own call. They assign one here;
# `/tts` carries it from the next request. An unassigned speaker has no row
# and its candidates carry no `dialect` — never a guessed one.
@app.route("/speakers", methods=["GET"])
def get_speakers():
    """Every speaker smia has heard, assigned or not.

    The "heard" list is DERIVED from the `/tts` cache rows — no extra
    bookkeeping table, and a speaker appears the moment a lookup returns
    them."""
    from sqlalchemy import text as sa_text

    with session_scope() as db:
        seen = db.execute(sa_text(
            """
            SELECT DISTINCT provider, candidate->>'voice' AS speaker
            FROM lookup_cache,
                 LATERAL jsonb_array_elements(payload->'candidates') AS candidate
            WHERE kind = 'tts' AND candidate->>'voice' IS NOT NULL
            """
        )).all()
        assigned = {
            (row.provider, row.speaker): row.dialect
            for row in db.execute(sa_text(
                "SELECT provider, speaker, dialect FROM speaker_dialect"
            )).all()
        }

    keys = {(p, s) for p, s in seen} | set(assigned)
    speakers = [
        {"provider": p, "speaker": sp, "dialect": assigned.get((p, sp))}
        for p, sp in sorted(keys)
    ]
    return jsonify({"speakers": speakers, "dialects": list(DIALECTS)}), 200


@app.route("/speakers/<provider>/<speaker>", methods=["PUT"])
def put_speaker(provider, speaker):
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    from db.models import SpeakerDialect

    body = request.get_json(silent=True) or {}
    dialect = body.get("dialect")
    if dialect is not None and dialect not in DIALECTS:
        return jsonify({
            "error": f"unknown dialect {dialect!r}", "available": list(DIALECTS)
        }), 400

    with session_scope() as db:
        if dialect is None:
            db.execute(
                SpeakerDialect.__table__.delete().where(
                    (SpeakerDialect.provider == provider)
                    & (SpeakerDialect.speaker == speaker)
                )
            )
        else:
            db.execute(
                pg_insert(SpeakerDialect.__table__)
                .values(provider=provider, speaker=speaker, dialect=dialect)
                .on_conflict_do_update(
                    index_elements=["provider", "speaker"], set_={"dialect": dialect}
                )
            )
        db.commit()
    return jsonify({"provider": provider, "speaker": speaker, "dialect": dialect}), 200


# --- /links (tts-afterfixes TA13) ------------------------------------------
#
# The ONE kind that takes no `provider`: it returns places for a human to
# open, not an answer to choose between, so there is nothing to select. A
# named exception to "the caller names exactly one provider per call"
# (smia/CLAUDE.md), and NOT a precedent for any kind that returns data.
@app.route("/links", methods=["POST"])
def post_links():
    from registry import registry

    body = request.get_json(silent=True) or {}
    try:
        _require(body, "query", "lang")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if body.get("provider"):
        return jsonify({
            "error": "unknown field: provider — /links answers for every link provider at once"
        }), 400

    query, lang = body["query"], body["lang"]
    force_refresh = bool(body.get("forceRefresh", False))
    input_dict = {"query": query, "lang": lang}

    links = []
    with session_scope() as db:
        for name in registry.providers_for("links"):
            try:
                payload, _rid, _cached = cache.run_lookup(
                    db, "links", name, input_dict, force_refresh=force_refresh
                )
            except cache.ProviderLookupError:
                # A link is a pure function of (query, lang) and makes no
                # network call, so this cannot really fail — but one broken
                # provider must never cost the others their URL.
                continue
            url = payload.get("url")
            if url:
                links.append({"provider": name, "url": url})
    return jsonify({"query": query, "links": links}), 200


# DF10/DF1: `/translations` is machine translation ONLY — google, bing and
# deepl, one `{text}` candidate each. `v` key-versions the cache (the IF9 /
# AF9 / PA11 / TA14 trick): it is part of the hashed input, so every row
# written before this change is unreachable — the dictcc/lexin rows that
# are no longer reachable at all under this kind, AND the google/bing/deepl
# rows that still carry the `context` naming the engine.
TRANSLATIONS_CACHE_VERSION = 2


def _extract_translations_input(body: dict) -> dict:
    _require(body, "query", "lang_from", "lang_to")
    if "pos" in body:
        # DF10: with exactly one candidate there is nothing to order. It
        # was specified as inert, and an inert field is still a field a
        # caller has to reason about — so it is refused, not ignored.
        raise ValueError(
            "unknown field: pos — /translations returns one unlabelled rendering; "
            "call /definitions for a dictionary lookup"
        )
    return {
        "query": body["query"],
        "lang_from": body["lang_from"],
        "lang_to": body["lang_to"],
        "v": TRANSLATIONS_CACHE_VERSION,
    }


# `order=None`: one candidate, no hint accepted, nothing to order.
register_lookup_routes(app, "translations", _extract_translations_input, order=None)


# --- /definitions (definitions-split DF1) ----------------------------------
#
# Dictionary lookup as its own kind. A caller can no longer send a sentence
# to dict.cc, because dict.cc is not a provider of the kind that takes free
# text — which is what the design asked for instead of a length guard.
def _extract_definitions_input(body: dict) -> dict:
    _require(body, "query", "lang_from", "lang_to")
    return {
        "query": body["query"],
        "lang_from": body["lang_from"],
        "lang_to": body["lang_to"],
    }


def _stamp_headword(payload: dict, input_dict: dict) -> dict:
    """DF3's top-level `headword`: what smia ACTUALLY looked up, after the
    leading `å`/`en`/`ei`/`et` is stripped. It is the string every provider
    of this kind compares its own headword against, so showing it makes the
    match auditable.

    Written into the row rather than derived per response: `GET
    /definitions/{id}` has no query to derive it from, and the headword is
    a pure function of the input the cache is keyed on, so it cannot go
    stale. Key order is `provider`, `headword`, `candidates`."""
    query = input_dict.get("query") or ""
    return {
        "provider": payload.get("provider"),
        "headword": parse_query(query).base or query,
        "candidates": payload.get("candidates", []),
    }


register_lookup_routes(
    app,
    "definitions",
    _extract_definitions_input,
    order=order_definitions_payload,
    read_text_pos=True,
    canonical_payload=_stamp_headword,
)


def _extract_examples_input(body: dict) -> dict:
    _require(body, "query")
    lang = body.get("lang", "nb")
    if lang != "nb":
        raise ValueError("lang must be 'nb' — /examples only supports Norwegian Bokmål")
    limit = body.get("limit", 3)
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 3
    limit = max(1, min(10, limit))
    # `limit` stays inside the extracted input dict (design D6) so it
    # participates in the cache key — a limit=3 and limit=10 request for
    # the same word are distinct cache resources holding different payloads.
    return {"query": body["query"], "lang": lang, "limit": limit}


# Response-boundary normalisation (examples-sentence-normalisation D2): the
# cache keeps the provider's raw answer; candidates are shaped into sentences
# on the way out, on a cache hit, a cache miss and `GET /examples/{id}` alike.
register_lookup_routes(
    app,
    "examples",
    _extract_examples_input,
    transform_payload=normalise_examples_payload,
    order=order_examples_payload,
)


@app.route("/stt", methods=["POST"])
def post_stt():
    from cache import ProviderLookupError, UnsupportedPairError, run_lookup
    from registry import ProviderRequiredError, UnknownProviderError, registry

    # /stt's request body is multipart audio, not JSON (tasks.md 7.2) — a
    # genuinely different shape from every other kind, so this bypasses
    # routes/generic.py's JSON-body _post entirely. `provider` is required
    # per request regardless of how many providers are configured (D17 /
    # proposal's explicit "{provider} (always required, even with one
    # provider configured)" — `/stt` deliberately opts out of the
    # lookup-cache's usual "optional when exactly one" default), checked
    # here before registry.resolve_provider ever gets a chance to default it.
    audio_file = request.files.get("audio")
    if audio_file is None:
        return jsonify({"error": "audio file is required (multipart field 'audio')"}), 400
    provider = request.form.get("provider")
    if not provider:
        return jsonify({"error": "provider is required", "available": registry.providers_for("stt")}), 400
    lang = request.form.get("lang")

    audio_bytes = audio_file.read()
    input_dict = {
        "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
        "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
        "lang": lang,
    }

    with session_scope() as db:
        try:
            payload, rid, _ = run_lookup(db, "stt", provider, input_dict)
        except ProviderRequiredError as exc:
            return jsonify({"error": "provider is required", "available": exc.available}), 400
        except UnknownProviderError as exc:
            return jsonify({"error": "unknown provider", "available": exc.available}), 400
        except UnsupportedPairError as exc:
            return jsonify({"error": str(exc)}), 400
        except ProviderLookupError as exc:
            return jsonify({"error": str(exc)}), 502
        response = jsonify(payload)
        response.headers["Location"] = f"/stt/{rid}"
        return response, 200


@app.route("/stt/<rid>", methods=["GET"])
def get_stt(rid):
    with session_scope() as db:
        payload = cache.fetch_by_id(db, "stt", rid)
    if payload is None:
        return jsonify({"error": "not found"}), 404
    return jsonify(payload), 200


@app.route("/health", methods=["GET"])
def get_health():
    import health as health_module

    with session_scope() as db:
        return jsonify(health_module.get_all(db))


@app.route("/", methods=["GET"])
def ui_index():
    # Mounted at the domain root in local dev and under /smia/ behind the
    # gateway, which strips that prefix before forwarding and passes it on as
    # X-Forwarded-Prefix; ui/ui.js reads it back via `window.SMIA_PREFIX` for
    # its own absolute asset/API requests. Mirrors stabbur's app.py exactly,
    # and both now call the one implementation in libs/pyservice/prefix.py.
    return render_page(app.root_path, "ui/index.html", SMIA_PREFIX=forwarded_prefix())


@app.route("/providers", methods=["GET"])
def providers():
    from db.session import session_scope
    from registry import KINDS, registry

    with session_scope() as db:
        counts = {kind: registry.counts_for(db, kind) for kind in KINDS}
    body = {kind: registry.providers_for(kind) for kind in KINDS}
    body["counts"] = {kind: c for kind, c in counts.items() if c}
    return jsonify(body)


if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="0.0.0.0", port=5055, debug=debug)

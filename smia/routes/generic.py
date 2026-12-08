"""
routes/generic.py — the reusable `POST /<kind>` and `GET /<kind>/{id}`
view-function factories every kind's blueprint plugs into (D-S3). Per-kind
code only supplies: how to pull `{provider, ...input}` out of the request
JSON, and (via the registry) which adapters exist.

No kind calls `register_lookup_routes` yet — real endpoints land with their
first adapter in later tasks. `tests/test_cache.py` exercises this generic
layer directly against a throwaway test kind.
"""

from __future__ import annotations

from flask import jsonify, request

from cache import ProviderLookupError, UnsupportedPairError, fetch_by_id, run_lookup
from db.session import session_scope
from norwegian import parse_query
from ordering import order_payload
from pos import InvalidPosHintError, parse_pos_hint
from registry import ProviderRequiredError, UnknownProviderError


def request_hints(body: dict, *, read_text_pos: bool = False) -> tuple[list[str], str | None]:
    """The two ordering hints every kind takes, read off the request body:
    the optional `pos` field (validated against the thirteen canonical
    values) and the article inside `query` (D2b — there is no `gender`
    request field). Neither is part of the cache identity: both are applied
    after the cache read (D3).

    `read_text_pos` backs the explicit hint up with the one the TEXT asserts
    (`å stille` is a verb), exactly as `/inflections` reads it (IF2) and
    `/ipa` does. Opt-in per kind: `/tts` takes it (`tts-afterfixes` TA10);
    the kinds that never read it keep their behaviour unchanged."""
    pos_hint = parse_pos_hint(body.get("pos"))
    query = body.get("query")
    parsed = parse_query(query) if isinstance(query, str) else None
    if not pos_hint and read_text_pos and parsed is not None and parsed.pos:
        pos_hint = [parsed.pos]
    article = parsed.article if parsed is not None else None
    article = article.lower() if article else None
    return pos_hint, article


def register_lookup_routes(
    app,
    kind: str,
    extract_input,
    *,
    force_refresh_param: str = "forceRefresh",
    register_get: bool = True,
    transform_payload=None,
    order=order_payload,
    read_text_pos: bool = False,
    canonical_payload=None,
):
    """`extract_input(body: dict) -> dict` returns the normalized input dict
    (everything the cache hashes on, i.e. the request body minus `provider`
    and minus `force_refresh_param`). Raise ValueError for a malformed body
    — it's turned into a 400.

    `canonical_payload(payload, input_dict) -> payload` is handed straight
    to `cache.run_lookup`: a pure function applied BEFORE the row is
    written, for work that belongs to the row itself rather than to one
    response. `/definitions` uses it to stamp the top-level `headword`
    (`definitions-split` DF3) — `GET /definitions/{id}` carries no query to
    derive it from, and a headword is a pure function of the input the
    cache is keyed on, so it cannot go stale.

    `transform_payload(payload) -> payload` is an optional pure function
    applied to the payload on the way OUT, after the cache read (hit or
    miss) and on `GET /<kind>/{id}`. It never touches what is stored:
    `/examples` uses it to return sentence-normalised candidate text while
    the cache keeps the provider's raw answer (examples-sentence-
    normalisation D2).
    """

    def _out(payload, body=None):
        if transform_payload is not None:
            payload = transform_payload(payload)
        if order is not None:
            body = body or {}
            pos_hint, article = request_hints(body, read_text_pos=read_text_pos)
            # The body is passed on because one kind's ordering needs the
            # query itself, not just the hints read off it: `/tts` ranks a
            # candidate by whether its transcript IS the query's headword
            # (TA9's second key). Orders that do not care ignore it.
            payload = order(payload, pos_hint, article, body)
        return payload

    def _post():
        body = request.get_json(silent=True) or {}
        provider = body.get("provider")
        force_refresh = bool(body.get(force_refresh_param, False))
        try:
            input_dict = extract_input(body)
            parse_pos_hint(body.get("pos"))
        except (ValueError, InvalidPosHintError) as exc:
            return jsonify({"error": str(exc)}), 400

        with session_scope() as db:
            try:
                payload, rid, _ = run_lookup(
                    db, kind, provider, input_dict,
                    force_refresh=force_refresh,
                    canonical_payload=canonical_payload,
                )
            except ProviderRequiredError as exc:
                return jsonify({"error": "provider is required", "available": exc.available}), 400
            except UnknownProviderError as exc:
                # Name the provider that was refused: "unknown provider"
                # alone leaves the caller to guess which of the fields it
                # sent was wrong — and since `tts-afterfixes` moved `forvo`
                # and `filmot` to `/links`, being told WHICH name is no
                # longer a /tts provider is the whole answer.
                return jsonify({
                    "error": f"unknown {kind} provider {exc.provider!r}",
                    "available": exc.available,
                }), 400
            except UnsupportedPairError as exc:
                # A caller error, not a provider failure: 4xx, so a client
                # can tell "this provider cannot do this" from "it is
                # down" (acceptance 23). MUST precede the 502 below —
                # it is a subclass of ProviderLookupError.
                return jsonify({"error": str(exc)}), 400
            except ProviderLookupError as exc:
                return jsonify({"error": str(exc)}), 502
            response = jsonify(_out(payload, body))
            response.headers["Location"] = f"/{kind}/{rid}"
            return response, 200

    def _get(rid):
        with session_scope() as db:
            payload = fetch_by_id(db, kind, rid)
        if payload is None:
            return jsonify({"error": "not found"}), 404
        return jsonify(_out(payload)), 200

    app.add_url_rule(f"/{kind}", endpoint=f"post_{kind}", view_func=_post, methods=["POST"])
    if register_get:
        app.add_url_rule(f"/{kind}/<rid>", endpoint=f"get_{kind}", view_func=_get, methods=["GET"])

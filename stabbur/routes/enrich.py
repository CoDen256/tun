"""
routes/enrich.py — proxies the note editor's suggestion panels to smia
(smia-enrichment spec). The browser never calls smia directly: every request
here is authenticated with stabbur's own bearer token (auth.py's existing
before_request hook), and this module is the only thing holding smia's
token/address. Responses are passed through as smia reported them — no
retry, no fallback, no reinterpretation of its error shapes (design.md D3).
"""

from __future__ import annotations

import ipaddress
import os
import socket
import tempfile
from urllib.parse import parse_qs, urlparse

import requests
from flask import Response, jsonify, request
from pyservice import ytdlp

import blob_storage
import settings_store
import smia_client
from db.session import session_scope

# stabbur only proxies the kinds a note actually has fields for — /stt has
# its own route below (audio bytes in, not a JSON body). The body is passed
# to smia untouched and smia's answer comes back untouched (D3), so each
# kind's request/response shape is smia's own (stabbur-senses-model):
#   inflections  {query, lang, pos?, provider}  -> candidates {headword, pos, paradigm}
#   definitions  {query, lang, pos?, provider}  -> {headword, candidates: [{entry, pos, gender?, definitions: [sense]}]}
#   expressions  {query, lang, pos?, provider}  -> {headword, candidates: [{expression, pos?, definitions?, audio?}]}
#   ipa          {query, lang, pos?, provider}  -> candidates {ipa, dialect, pos?, ...}
#   tts          {query, lang, pos?, provider}  -> candidates {transcript, sha256 | audio:true, dialect?, place?, voice?, senses?, pos?}
#   translations {query, lang_from, lang_to, provider} (never pos) -> candidates [{text}]
#   links        {query, lang} (no provider)    -> {links: [{provider, url}]}
# `/examples` is gone from smia (senses-and-expressions) and is not proxied.
ENRICHABLE_KINDS = ("ipa", "translations", "inflections", "tts", "definitions", "expressions", "links")


class UnsafeUrlError(Exception):
    """A pasted URL failed the minimal safety check below — never fetched."""


def _looks_like_cookie_jar(body: str) -> bool:
    """Minimal sanity check before replacing the shared cookies file both
    shadow and stabbur read — not a full parse, just enough to reject an
    obviously-wrong upload (empty body, HTML error page, JSON, ...) rather
    than silently corrupting the extraction path for both services at once.
    Accepts the standard Netscape-jar header, or at least one well-formed
    tab-separated cookie line (domain, include-subdomains flag, path,
    secure flag, expiry, name, value — 7 fields)."""
    if not body.strip():
        return False
    if "# Netscape HTTP Cookie File" in body:
        return True
    for line in body.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        if len(line.split("\t")) == 7:
            return True
    return False


def _validate_fetch_url(url: str) -> None:
    """Manual-link-audio-capture accepts arbitrary operator-pasted URLs
    (confirmed with operator — no domain allowlist), but that's not the same
    as blindly fetching whatever a pasted (or injected) URL happens to
    resolve to. Rejects non-http(s) schemes and any hostname that resolves
    to a private/loopback/link-local address, before any request is made
    (design.md D5)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise UnsafeUrlError(f"unsupported URL scheme {parsed.scheme!r}")
    if not parsed.hostname:
        raise UnsafeUrlError("URL has no hostname")
    try:
        addrinfo = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as exc:
        raise UnsafeUrlError(f"could not resolve host: {exc}") from exc
    for *_rest, sockaddr in addrinfo:
        ip = ipaddress.ip_address(sockaddr[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise UnsafeUrlError(f"URL resolves to a disallowed address ({ip})")


# Forvo's audio CDN (and similar hotlink-protected hosts) rejects requests
# with no User-Agent or an obviously-scripted one, and some also check
# Referer — discovered live as a 403 on a real Forvo audio link with
# `requests`' default UA. A real browser UA (not a self-identifying one
# like smia's adapters use for Wikimedia, which Forvo specifically seems to
# still reject) plus a Referer pointing at forvo.com satisfies both checks.
_DIRECT_AUDIO_FETCH_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://forvo.com/",
}


# yt-dlp/YouTube's own timecode query-param convention: `?t=123` or
# `?t=123s`. filmot's "open in YouTube" links use this same convention —
# confirmed against filmot's actual output would further narrow this, but
# this covers the documented/standard shape either way.
def _parse_youtube_timecode(url: str) -> int | None:
    query = parse_qs(urlparse(url).query)
    values = query.get("t") or query.get("start")
    if not values:
        return None
    raw = values[0].rstrip("s")
    try:
        return int(raw)
    except ValueError:
        return None


def _capture_direct_audio(url: str) -> tuple[str | None, tuple[dict, int] | None]:
    """Fetches `url` and stores it as a stabbur blob if it looks like audio.
    Returns `(sha256, None)` on success or `(None, (body, status))` on
    failure — shared by the forvo alias and the generic link-shaped endpoint
    (origin-scoped-triage-belt design D7)."""
    try:
        resp = requests.get(url, timeout=30.0, headers=_DIRECT_AUDIO_FETCH_HEADERS)
    except requests.RequestException as exc:
        return None, ({"error": f"could not fetch that url: {exc}"}, 502)
    if resp.status_code != 200:
        return None, ({"error": f"fetch failed with HTTP {resp.status_code}"}, 502)

    content_type = resp.headers.get("Content-Type", "")
    if not content_type.startswith("audio/") and "octet-stream" not in content_type:
        return None, ({"error": f"that URL did not return audio (Content-Type: {content_type or 'unknown'})"}, 400)

    return blob_storage.store(resp.content), None


def _youtube_clip_window() -> tuple[int, int]:
    with session_scope() as db:
        scalars = settings_store.read_scalars(db)
        return scalars["youtube_clip_before_sec"], scalars["youtube_clip_after_sec"]


# Temporary visible logging for the "paste a YouTube link" flow (operator
# feedback: captures were slow with no insight into why — this is what let
# us FIND the android/web_embedded re-encode cost live, and the operator
# asked to see that kind of thing without SSHing in every time). One fixed
# path, not one per request: this is a single-operator tool, and a second
# concurrent capture overwriting the file is an acceptable rough edge for a
# debug aid, not a correctness issue — nothing reads this file to decide
# anything, it's purely for a human to look at.
_YOUTUBE_CLIP_PROGRESS_LOG = os.path.join(tempfile.gettempdir(), "stabbur-ytdlp-progress.log")


def _capture_youtube_clip(
    url: str, timecode: int, before_sec: int, after_sec: int,
) -> tuple[str | None, tuple[dict, int] | None]:
    """Downloads a window around `timecode` via yt-dlp (through the shared
    `pyservice.ytdlp` client — ytdlp-client-unification) and stores it as a
    stabbur blob. Returns `(sha256, None)` on success or `(None, (body,
    status))` on failure — shared by the filmot alias and the generic
    link-shaped endpoint (origin-scoped-triage-belt design D7).

    `before_sec`/`after_sec` are operator-adjustable (Settings) and
    independent, NOT a symmetric +/- (operator feedback): filmot's own
    timecode marks roughly where a word is, not its exact start, and the
    mismatch isn't necessarily the same size on both sides."""
    start = max(0, timecode - before_sec)
    end = timecode + after_sec
    # A server-side IP calling YouTube directly (no logged-in browser
    # session) is routinely flagged with "Sign in to confirm you're not a
    # bot" — yt-dlp's own documented fix is a cookies file exported from an
    # authenticated browser session (ytdlp-client-unification's
    # youtube-cookie-sync companion change keeps this fresh). Optional: a
    # capture with none configured just proceeds without --cookies.
    cookies_file = os.environ.get("YTDLP_COOKIES_FILE")
    with open(_YOUTUBE_CLIP_PROGRESS_LOG, "w") as f:
        f.write(f"capturing {url} (window: *{start}-{end})\n")
    with tempfile.TemporaryDirectory() as tmp_dir:
        try:
            result = ytdlp.extract_audio(
                url,
                out_dir=tmp_dir,
                audio_format="mp3",
                section=f"*{start}-{end}",
                cookies_file=cookies_file,
                timeout=120,
                progress_file=_YOUTUBE_CLIP_PROGRESS_LOG,
            )
        except ytdlp.YtdlpError as exc:
            with open(_YOUTUBE_CLIP_PROGRESS_LOG, "a") as f:
                f.write(f"\nFAILED: {exc}\n")
            return None, ({"error": f"yt-dlp failed: {exc}"}, 502)

        with open(result.path, "rb") as f:
            clip_bytes = f.read()
        with open(_YOUTUBE_CLIP_PROGRESS_LOG, "a") as f:
            f.write(f"\ndone — {len(clip_bytes)} bytes\n")

    return blob_storage.store(clip_bytes), None


def register_enrich_routes(app):
    @app.route("/api/enrich/providers", methods=["GET"])
    def get_enrich_providers():
        try:
            status, body = smia_client.get("/providers")
        except smia_client.SmiaUnavailableError as exc:
            return jsonify({"error": f"smia unavailable: {exc}"}), 502
        return jsonify(body), status

    @app.route("/api/enrich/<kind>", methods=["POST"])
    def post_enrich(kind):
        if kind not in ENRICHABLE_KINDS:
            return jsonify({"error": f"unknown kind {kind!r}", "available": list(ENRICHABLE_KINDS)}), 400

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": "a JSON body is required"}), 400

        try:
            status, response_body = smia_client.post(f"/{kind}", json=body)
        except smia_client.SmiaUnavailableError as exc:
            return jsonify({"error": f"smia unavailable: {exc}"}), 502
        return jsonify(response_body), status

    @app.route("/api/enrich/tts/use", methods=["POST"])
    def post_enrich_tts_use():
        """The one enrichment route that does more than pass through: a
        chosen /tts candidate's audio has to land in stabbur's own canonical
        blob store (D45), never stay a reference into smia's private,
        non-canonical cache. The candidate's own `sha256` (from a prior
        POST /api/enrich/tts response) is smia's audio-content hash, which
        smia's GET /tts/{sha256} serves as raw bytes directly — no need to
        re-run the provider lookup."""
        body = request.get_json(silent=True) or {}
        candidate_sha256 = body.get("sha256")
        if not candidate_sha256:
            return jsonify({"error": "sha256 is required"}), 400

        try:
            status, data, _content_type = smia_client.get_bytes(f"/tts/{candidate_sha256}")
        except smia_client.SmiaUnavailableError as exc:
            return jsonify({"error": f"smia unavailable: {exc}"}), 502
        if status != 200:
            return jsonify({"error": "smia could not serve that candidate's audio"}), 502

        stored_sha256 = blob_storage.store(data)
        return jsonify({"sha256": stored_sha256}), 200

    @app.route("/api/enrich/tts/preview/<sha256>", methods=["GET"])
    def get_enrich_tts_preview(sha256):
        """Lets the operator listen to a /tts candidate before deciding to
        "Use" it — streams smia's cached bytes straight through, unlike
        tts/use, which commits them to stabbur's own blob store. No auth
        header: an <audio src=...> element can't send one (same reasoning
        as /blob/<sha256>'s exemption in auth.py), and the sha256 itself is
        the only thing identifying the content, same as that route."""
        try:
            status, data, content_type = smia_client.get_bytes(f"/tts/{sha256}")
        except smia_client.SmiaUnavailableError as exc:
            return jsonify({"error": f"smia unavailable: {exc}"}), 502
        if status != 200:
            return jsonify({"error": "smia could not serve that candidate's audio"}), 502
        return Response(data, mimetype=content_type)

    @app.route("/api/enrich/stt", methods=["POST"])
    def post_enrich_stt():
        """Unlike every other kind, /stt's input is audio bytes, not an
        operator-typed field — so this reads the audio from stabbur's own
        blob storage (by sha256, same reference already stored as a note's
        audio_blob) rather than forwarding a JSON body as-is (design.md D1)."""
        body = request.get_json(silent=True) or {}
        provider = body.get("provider")
        audio_blob = body.get("audio_blob")
        if not provider:
            return jsonify({"error": "provider is required"}), 400
        if not audio_blob:
            return jsonify({"error": "audio_blob is required"}), 400
        if not blob_storage.exists(audio_blob):
            return jsonify({"error": "no stored audio for that audio_blob"}), 400

        audio_bytes = blob_storage.read(audio_blob)
        form_data = {"provider": provider}
        if body.get("lang"):
            form_data["lang"] = body["lang"]

        try:
            status, response_body = smia_client.post_multipart(
                "/stt", files={"audio": (f"{audio_blob}.mp3", audio_bytes, "audio/mpeg")}, data=form_data
            )
        except smia_client.SmiaUnavailableError as exc:
            return jsonify({"error": f"smia unavailable: {exc}"}), 502
        return jsonify(response_body), status

    @app.route("/api/enrich/manual-link/forvo", methods=["POST"])
    def post_enrich_manual_link_forvo():
        """forvo has no API (smia's `manual_link` adapter just hands back a
        link to forvo.com) — this is the other half: the operator pastes
        back a direct audio URL they found on that page, and stabbur fetches
        it server-side so it can become a real, stabbur-owned blob
        (manual-link-audio-capture design.md D2). Thin alias over
        `_capture_direct_audio` (origin-scoped-triage-belt design D7) so the
        per-provider paste-back row keeps working unchanged."""
        body = request.get_json(silent=True) or {}
        url = body.get("url")
        if not url:
            return jsonify({"error": "url is required"}), 400
        try:
            _validate_fetch_url(url)
        except UnsafeUrlError as exc:
            return jsonify({"error": str(exc)}), 400

        sha256, error = _capture_direct_audio(url)
        if error:
            return jsonify(error[0]), error[1]
        return jsonify({"sha256": sha256}), 200

    @app.route("/api/enrich/manual-link/filmot", methods=["POST"])
    def post_enrich_manual_link_filmot():
        """filmot has no API either — the operator pastes back a YouTube URL
        with a timecode they found via filmot's search, and stabbur downloads
        only a ~4-second audio window around it (not the full video) via
        yt-dlp, per design.md D3. Thin alias over `_capture_youtube_clip`
        (origin-scoped-triage-belt design D7)."""
        body = request.get_json(silent=True) or {}
        url = body.get("url")
        if not url:
            return jsonify({"error": "url is required"}), 400
        try:
            _validate_fetch_url(url)
        except UnsafeUrlError as exc:
            return jsonify({"error": str(exc)}), 400

        timecode = _parse_youtube_timecode(url)
        if timecode is None:
            return jsonify({"error": "could not find a timecode (?t=) in that URL"}), 400

        sha256, error = _capture_youtube_clip(url, timecode, *_youtube_clip_window())
        if error:
            return jsonify(error[0]), error[1]
        return jsonify({"sha256": sha256}), 200

    @app.route("/api/enrich/manual-link/youtube-cookies", methods=["POST"])
    def post_enrich_manual_link_youtube_cookies():
        """Replaces the yt-dlp cookies file both this service and shadow
        read via YTDLP_COOKIES_FILE (ytdlp-client-unification D3) — the
        write side of hover-translate's youtube-cookie-sync companion
        change, which reads the operator's own YouTube session cookies out
        of the browser and POSTs them here instead of an SSH/scp round
        trip. Auth is the existing operator-plane check (before_request,
        same as every other route in this file) — no new mechanism.

        Body: raw Netscape cookie-jar text. Written via a tmp-file-then-
        rename so a concurrent yt-dlp invocation (either service, mid-
        request) never observes a partial file. This ONLY works because
        YTDLP_COOKIES_FILE points at a regular file INSIDE a mounted
        DIRECTORY (compose.yaml's `ytdlp-cookies/` mount), not at a
        single-file bind mount — confirmed live that bind-mounting one
        file directly makes that exact inode "busy" from inside the
        container, so `os.replace` onto it fails with EBUSY. A directory
        mount doesn't have that problem for a regular file inside it."""
        body = request.get_data(as_text=True) or ""
        if not _looks_like_cookie_jar(body):
            return jsonify({"error": "body does not look like a Netscape-format cookie jar"}), 400

        cookies_file = os.environ.get("YTDLP_COOKIES_FILE")
        if not cookies_file:
            return jsonify({"error": "YTDLP_COOKIES_FILE is not configured on this service"}), 500

        tmp_path = cookies_file + ".tmp"
        with open(tmp_path, "w") as f:
            f.write(body)
        os.replace(tmp_path, cookies_file)
        return jsonify({"ok": True}), 200

    @app.route("/api/enrich/manual-link", methods=["POST"])
    def post_enrich_manual_link():
        """origin-scoped-triage-belt design D7: a single paste box that
        discriminates on the link itself rather than a provider row — the
        two existing endpoints above are provider-named but already
        provider-independent internally, so this just picks between the
        same two helpers based on whether the URL carries a recognised
        timecode. Neither contacts Forvo or filmot; naming them here would
        be as misleading as the per-provider routes' own names."""
        body = request.get_json(silent=True) or {}
        url = body.get("url")
        if not url:
            return jsonify({"error": "url is required"}), 400
        try:
            _validate_fetch_url(url)
        except UnsafeUrlError as exc:
            return jsonify({"error": str(exc)}), 400

        timecode = _parse_youtube_timecode(url)
        if timecode is not None:
            sha256, error = _capture_youtube_clip(url, timecode, *_youtube_clip_window())
        else:
            sha256, error = _capture_direct_audio(url)
            if error is not None and error[1] == 400:
                # Neither a direct audio response nor a timecode to clip —
                # this is the "link is neither" case (spec scenario), not a
                # fetch failure, so it gets its own message rather than
                # surfacing _capture_direct_audio's content-type complaint.
                return (
                    jsonify({"error": "that link is neither a direct audio file nor a video URL carrying a recognised timecode (?t=)"}),
                    400,
                )
        if error:
            return jsonify(error[0]), error[1]
        return jsonify({"sha256": sha256}), 200

    @app.route("/api/enrich/manual-link/progress", methods=["GET"])
    def get_enrich_manual_link_progress():
        """Temporary visible logging (operator feedback) for the paste-a-
        link flow — the UI polls this while a capture is in flight so the
        operator sees what yt-dlp is actually doing, not a bare spinner.
        Returns whatever is currently in the shared progress log; `{"log":
        ""}` if nothing has been captured yet this process's lifetime."""
        try:
            with open(_YOUTUBE_CLIP_PROGRESS_LOG) as f:
                return jsonify({"log": f.read()}), 200
        except FileNotFoundError:
            return jsonify({"log": ""}), 200


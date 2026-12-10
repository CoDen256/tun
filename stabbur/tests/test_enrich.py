"""smia-enrichment proxy: routes/enrich.py forwards to smia_client and passes
its responses through unchanged — no retry, no fallback (tasks 7.1-7.4, 3.4).
Every test mocks smia_client itself, never a real network call."""

from __future__ import annotations

import pytest

import smia_client
from tests.conftest import AUTH


def test_proxies_ipa_lookup_with_the_right_body_shape(client, monkeypatch):
    seen = {}

    def fake_post(path, json, timeout=20.0):
        seen["path"] = path
        seen["json"] = json
        return 200, {"provider": "nst", "candidates": [{"ipa": "'hʉːs", "variety": "standard"}]}

    monkeypatch.setattr(smia_client, "post", fake_post)
    resp = client.post(
        "/api/enrich/ipa", json={"text": "hus", "lang": "nb", "provider": "nst"}, headers=AUTH
    )
    assert resp.status_code == 200
    assert seen["path"] == "/ipa"
    assert seen["json"] == {"text": "hus", "lang": "nb", "provider": "nst"}
    assert resp.get_json()["provider"] == "nst"


def test_force_refresh_is_forwarded_when_the_client_sends_it(client, monkeypatch):
    # editor-session-hygiene: the client's explicit re-run is relayed as-is —
    # post_enrich forwards the whole JSON body, so forceRefresh needs no
    # dedicated handling on stabbur's side, only a passing test confirming
    # the pass-through hasn't acquired one.
    seen = {}

    def fake_post(path, json, timeout=20.0):
        seen["json"] = json
        return 200, {"provider": "nst", "candidates": []}

    monkeypatch.setattr(smia_client, "post", fake_post)
    client.post(
        "/api/enrich/ipa",
        json={"text": "hus", "lang": "nb", "provider": "nst", "forceRefresh": True},
        headers=AUTH,
    )
    assert seen["json"] == {"text": "hus", "lang": "nb", "provider": "nst", "forceRefresh": True}


def test_force_refresh_is_not_originated_by_the_proxy(client, monkeypatch):
    seen = {}

    def fake_post(path, json, timeout=20.0):
        seen["json"] = json
        return 200, {"provider": "nst", "candidates": []}

    monkeypatch.setattr(smia_client, "post", fake_post)
    client.post(
        "/api/enrich/ipa", json={"text": "hus", "lang": "nb", "provider": "nst"}, headers=AUTH
    )
    assert "forceRefresh" not in seen["json"]


def test_proxies_translations_lookup(client, monkeypatch):
    seen = {}

    def fake_post(path, json, timeout=20.0):
        seen["path"] = path
        seen["json"] = json
        return 200, {"provider": "deepl", "text": "the house"}

    monkeypatch.setattr(smia_client, "post", fake_post)
    resp = client.post(
        "/api/enrich/translations",
        json={"text": "huset", "from": "no", "to": "en", "provider": "deepl"},
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert seen["path"] == "/translations"
    assert resp.get_json()["text"] == "the house"


def test_proxies_inflections_and_tts_lookups(client, monkeypatch):
    calls = []
    monkeypatch.setattr(
        smia_client, "post", lambda path, json, timeout=20.0: calls.append((path, json)) or (200, {"ok": True})
    )

    client.post("/api/enrich/inflections", json={"word": "hus", "lang": "no", "provider": "ordbank"}, headers=AUTH)
    client.post("/api/enrich/tts", json={"text": "hus", "lang": "no", "provider": "kaikki"}, headers=AUTH)

    assert calls[0][0] == "/inflections"
    assert calls[1][0] == "/tts"


def test_provider_failure_passes_through_unchanged_with_no_retry(client, monkeypatch):
    calls = []

    def fake_post(path, json, timeout=20.0):
        calls.append(json["provider"])
        return 404, {"error": "no entry found", "provider": json["provider"]}

    monkeypatch.setattr(smia_client, "post", fake_post)
    resp = client.post(
        "/api/enrich/ipa", json={"text": "huset", "lang": "nb", "provider": "nst"}, headers=AUTH
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"] == "no entry found"
    # No retry against a different provider — exactly one call was made.
    assert calls == ["nst"]


def test_smia_unreachable_is_a_502_not_a_crash(client, monkeypatch):
    def fake_post(path, json, timeout=20.0):
        raise smia_client.SmiaUnavailableError("connection refused")

    monkeypatch.setattr(smia_client, "post", fake_post)
    resp = client.post(
        "/api/enrich/ipa", json={"text": "hus", "lang": "nb", "provider": "nst"}, headers=AUTH
    )
    assert resp.status_code == 502


def test_unknown_kind_is_rejected_before_calling_smia(client, monkeypatch):
    called = []
    monkeypatch.setattr(smia_client, "post", lambda *a, **k: called.append(1) or (200, {}))

    resp = client.post("/api/enrich/notakind", json={"provider": "hf_whisper"}, headers=AUTH)
    assert resp.status_code == 400
    assert "notakind" in resp.get_json()["error"]
    assert called == []


def test_providers_catalog_is_proxied(client, monkeypatch):
    monkeypatch.setattr(
        smia_client, "get", lambda path, timeout=20.0: (200, {"ipa": ["nst", "kaikki"]})
    )
    resp = client.get("/api/enrich/providers", headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json() == {"ipa": ["nst", "kaikki"]}


def test_enrich_requires_auth(client):
    resp = client.post("/api/enrich/ipa", json={"text": "hus", "lang": "nb", "provider": "nst"})
    assert resp.status_code == 401


def test_tts_use_fetches_bytes_and_stores_a_real_stabbur_blob(client, monkeypatch):
    import hashlib

    audio_bytes = b"fake mp3 bytes for a tts candidate"

    def fake_get_bytes(path, timeout=30.0):
        assert path == "/tts/abc123"
        return 200, audio_bytes, "audio/mpeg"

    monkeypatch.setattr(smia_client, "get_bytes", fake_get_bytes)
    resp = client.post("/api/enrich/tts/use", json={"sha256": "abc123"}, headers=AUTH)
    assert resp.status_code == 200
    sha = resp.get_json()["sha256"]
    assert sha == hashlib.sha256(audio_bytes).hexdigest()

    # And it's a real stabbur blob, fetchable the normal way.
    blob_resp = client.get(f"/blob/{sha}", headers=AUTH)
    assert blob_resp.status_code == 200
    assert blob_resp.data == audio_bytes


def test_using_the_same_tts_candidate_twice_is_idempotent(client, monkeypatch):
    audio_bytes = b"same candidate bytes"
    monkeypatch.setattr(smia_client, "get_bytes", lambda path, timeout=30.0: (200, audio_bytes, "audio/mpeg"))

    first = client.post("/api/enrich/tts/use", json={"sha256": "xyz"}, headers=AUTH)
    second = client.post("/api/enrich/tts/use", json={"sha256": "xyz"}, headers=AUTH)
    assert first.get_json()["sha256"] == second.get_json()["sha256"]


def test_tts_use_surfaces_smia_fetch_failure(client, monkeypatch):
    monkeypatch.setattr(smia_client, "get_bytes", lambda path, timeout=30.0: (404, b"", "application/json"))
    resp = client.post("/api/enrich/tts/use", json={"sha256": "missing"}, headers=AUTH)
    assert resp.status_code == 502


def test_tts_preview_streams_bytes_without_storing_a_blob(client, monkeypatch):
    import blob_storage

    audio_bytes = b"fake mp3 bytes for a preview"

    def fake_get_bytes(path, timeout=30.0):
        assert path == "/tts/preview123"
        return 200, audio_bytes, "audio/mpeg"

    monkeypatch.setattr(smia_client, "get_bytes", fake_get_bytes)
    # No AUTH header — this route must be reachable from a plain <audio
    # src=...>, which can't attach one (same exemption as /blob/<sha256>).
    resp = client.get("/api/enrich/tts/preview/preview123", headers=AUTH)
    assert resp.status_code == 200
    assert resp.data == audio_bytes
    assert resp.content_type == "audio/mpeg"

    # Unlike tts/use, previewing never commits anything to stabbur's own
    # content-addressed store.
    import hashlib
    assert not blob_storage.exists(hashlib.sha256(audio_bytes).hexdigest())


def test_tts_preview_surfaces_smia_fetch_failure(client, monkeypatch):
    monkeypatch.setattr(smia_client, "get_bytes", lambda path, timeout=30.0: (404, b"", "application/json"))
    resp = client.get("/api/enrich/tts/preview/missing", headers=AUTH)
    assert resp.status_code == 502


def test_stt_forwards_blob_bytes_as_multipart(client, monkeypatch):
    import blob_storage

    sha256 = blob_storage.store(b"fake audio bytes for stt")
    seen = {}

    def fake_post_multipart(path, files, data=None, timeout=30.0):
        seen["path"] = path
        seen["files"] = files
        seen["data"] = data
        return 200, {"provider": "hf_whisper", "text": "hallo verden"}

    monkeypatch.setattr(smia_client, "post_multipart", fake_post_multipart)
    resp = client.post(
        "/api/enrich/stt", json={"provider": "hf_whisper", "audio_blob": sha256, "lang": "nb"}, headers=AUTH
    )
    assert resp.status_code == 200
    assert resp.get_json() == {"provider": "hf_whisper", "text": "hallo verden"}
    assert seen["path"] == "/stt"
    assert seen["data"] == {"provider": "hf_whisper", "lang": "nb"}
    assert seen["files"]["audio"][1] == b"fake audio bytes for stt"


def test_stt_requires_provider(client, monkeypatch):
    called = []
    monkeypatch.setattr(smia_client, "post_multipart", lambda *a, **k: called.append(1) or (200, {}))
    resp = client.post("/api/enrich/stt", json={"audio_blob": "whatever"}, headers=AUTH)
    assert resp.status_code == 400
    assert called == []


def test_stt_requires_an_existing_blob(client, monkeypatch):
    called = []
    monkeypatch.setattr(smia_client, "post_multipart", lambda *a, **k: called.append(1) or (200, {}))
    resp = client.post(
        "/api/enrich/stt", json={"provider": "hf_whisper", "audio_blob": "not-a-real-sha"}, headers=AUTH
    )
    assert resp.status_code == 400
    assert called == []


# ── manual-link-audio-capture: forvo (direct audio URL) ──────────────────


def test_forvo_capture_downloads_and_stores_a_blob(client, monkeypatch):
    import routes.enrich as enrich_module

    class FakeResp:
        status_code = 200
        headers = {"Content-Type": "audio/mpeg"}
        content = b"real forvo mp3 bytes"

    monkeypatch.setattr(enrich_module.requests, "get", lambda url, timeout=30.0, headers=None: FakeResp())
    resp = client.post(
        "/api/enrich/manual-link/forvo", json={"url": "https://audio00.forvo.com/mp3/abc.mp3"}, headers=AUTH
    )
    assert resp.status_code == 200
    import hashlib

    assert resp.get_json()["sha256"] == hashlib.sha256(b"real forvo mp3 bytes").hexdigest()


def test_forvo_capture_rejects_non_audio_response(client, monkeypatch):
    import routes.enrich as enrich_module

    class FakeResp:
        status_code = 200
        headers = {"Content-Type": "text/html"}
        content = b"<html>not audio</html>"

    monkeypatch.setattr(enrich_module.requests, "get", lambda url, timeout=30.0, headers=None: FakeResp())
    resp = client.post(
        "/api/enrich/manual-link/forvo", json={"url": "https://forvo.com/word/hygge/"}, headers=AUTH
    )
    assert resp.status_code == 400


def test_forvo_capture_rejects_unsafe_url(client, monkeypatch):
    import routes.enrich as enrich_module

    called = []
    monkeypatch.setattr(enrich_module.requests, "get", lambda *a, **k: called.append(1))
    resp = client.post(
        "/api/enrich/manual-link/forvo", json={"url": "http://169.254.169.254/latest/meta-data"}, headers=AUTH
    )
    assert resp.status_code == 400
    assert called == []


def test_forvo_capture_rejects_non_http_scheme(client, monkeypatch):
    import routes.enrich as enrich_module

    called = []
    monkeypatch.setattr(enrich_module.requests, "get", lambda *a, **k: called.append(1))
    resp = client.post("/api/enrich/manual-link/forvo", json={"url": "file:///etc/passwd"}, headers=AUTH)
    assert resp.status_code == 400
    assert called == []


# ── manual-link-audio-capture: filmot (YouTube URL + timecode) ───────────


def test_filmot_capture_invokes_yt_dlp_for_a_window_around_the_timecode(client, monkeypatch):
    # ytdlp-client-unification: the actual subprocess call now lives in the
    # shared pyservice.ytdlp module, not in routes.enrich — patch it there.
    from pyservice import ytdlp as ytdlp_module

    # Deterministic "no cookies configured", regardless of whatever this
    # service's real YTDLP_COOKIES_FILE happens to resolve to right now —
    # it used to be coincidentally unset; it no longer safely is, now that
    # the cookie-sync endpoint can populate a real file there.
    monkeypatch.delenv("YTDLP_COOKIES_FILE", raising=False)

    seen = {}

    # ytdlp-client-unification follow-up: _capture_youtube_clip always
    # passes progress_file now, which makes pyservice.ytdlp call
    # subprocess.run with stdout=<file>/stderr=STDOUT instead of
    # capture_output=True — the fake must match that call shape.
    def fake_run(cmd, stdout, stderr, text, timeout):
        seen["cmd"] = cmd

        class Result:
            returncode = 0

        # Emulate yt-dlp's output: write the expected audio file.
        out_index = cmd.index("-o")
        out_template = cmd[out_index + 1]
        audio_format = cmd[cmd.index("--audio-format") + 1]
        clip_path = out_template.replace("%(ext)s", audio_format)
        with open(clip_path, "wb") as f:
            f.write(b"fake trimmed youtube audio")
        return Result()

    monkeypatch.setattr(ytdlp_module.subprocess, "run", fake_run)
    resp = client.post(
        "/api/enrich/manual-link/filmot",
        json={"url": "https://www.youtube.com/watch?v=abc123&t=100s"},
        headers=AUTH,
    )
    assert resp.status_code == 200
    import hashlib

    assert resp.get_json()["sha256"] == hashlib.sha256(b"fake trimmed youtube audio").hexdigest()
    assert "*95-105" in seen["cmd"]
    assert "--cookies" not in seen["cmd"]


def test_filmot_capture_passes_cookies_file_when_configured(client, monkeypatch, tmp_path):
    from pyservice import ytdlp as ytdlp_module

    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("# Netscape HTTP Cookie File\n")
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))

    seen = {}

    def fake_run(cmd, stdout, stderr, text, timeout):
        seen["cmd"] = cmd
        cookies_index = cmd.index("--cookies")
        cookies_arg = cmd[cookies_index + 1]
        # --cookies must point at a per-request copy, never the configured
        # path itself (yt-dlp writes back to this file, which must never
        # corrupt the operator's original exported cookies or require it to
        # be writable) — checked here, while the route's temp dir is still
        # alive, since it's cleaned up by the time this function returns.
        assert cookies_arg != str(cookies_file)
        with open(cookies_arg) as f:
            seen["cookies_content"] = f.read()
        out_index = cmd.index("-o")
        out_template = cmd[out_index + 1]
        with open(out_template.replace("%(ext)s", "mp3"), "wb") as f:
            f.write(b"clip with cookies")

        class Result:
            returncode = 0

        return Result()

    monkeypatch.setattr(ytdlp_module.subprocess, "run", fake_run)
    resp = client.post(
        "/api/enrich/manual-link/filmot",
        json={"url": "https://www.youtube.com/watch?v=abc123&t=100s"},
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert seen["cookies_content"] == "# Netscape HTTP Cookie File\n"


def test_filmot_capture_ignores_cookies_env_when_file_missing(client, monkeypatch, tmp_path):
    from pyservice import ytdlp as ytdlp_module

    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(tmp_path / "does-not-exist.txt"))
    seen = {}

    def fake_run(cmd, stdout, stderr, text, timeout):
        seen["cmd"] = cmd
        out_index = cmd.index("-o")
        out_template = cmd[out_index + 1]
        with open(out_template.replace("%(ext)s", "mp3"), "wb") as f:
            f.write(b"clip without cookies")

        class Result:
            returncode = 0

        return Result()

    monkeypatch.setattr(ytdlp_module.subprocess, "run", fake_run)
    resp = client.post(
        "/api/enrich/manual-link/filmot",
        json={"url": "https://www.youtube.com/watch?v=abc123&t=100s"},
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert "--cookies" not in seen["cmd"]


def test_filmot_capture_requires_a_timecode(client, monkeypatch):
    from pyservice import ytdlp as ytdlp_module

    called = []
    monkeypatch.setattr(ytdlp_module.subprocess, "run", lambda *a, **k: called.append(1))
    resp = client.post(
        "/api/enrich/manual-link/filmot", json={"url": "https://www.youtube.com/watch?v=abc123"}, headers=AUTH
    )
    assert resp.status_code == 400
    assert called == []


def test_filmot_capture_rejects_unsafe_url(client, monkeypatch):
    from pyservice import ytdlp as ytdlp_module

    called = []
    monkeypatch.setattr(ytdlp_module.subprocess, "run", lambda *a, **k: called.append(1))
    resp = client.post(
        "/api/enrich/manual-link/filmot", json={"url": "http://localhost:8080/?t=10"}, headers=AUTH
    )
    assert resp.status_code == 400
    assert called == []


def test_filmot_capture_uses_the_configured_asymmetrical_window(client, monkeypatch):
    """Not a symmetric +/- — before and after are independent values."""
    from pyservice import ytdlp as ytdlp_module

    monkeypatch.delenv("YTDLP_COOKIES_FILE", raising=False)
    import settings_store
    from db.session import session_scope
    with session_scope() as db:
        settings_store.write(db, {"youtube_clip_before_sec": 8, "youtube_clip_after_sec": 3}, ())

    seen = {}

    def fake_run(cmd, stdout, stderr, text, timeout):
        seen["cmd"] = cmd

        class Result:
            returncode = 0

        out_index = cmd.index("-o")
        out_template = cmd[out_index + 1]
        audio_format = cmd[cmd.index("--audio-format") + 1]
        with open(out_template.replace("%(ext)s", audio_format), "wb") as f:
            f.write(b"x")
        return Result()

    monkeypatch.setattr(ytdlp_module.subprocess, "run", fake_run)
    resp = client.post(
        "/api/enrich/manual-link/filmot",
        json={"url": "https://www.youtube.com/watch?v=abc123&t=100s"},
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert "*92-103" in seen["cmd"]  # 100-8, 100+3 — not symmetric


def test_youtube_clip_progress_requires_auth(client):
    resp = client.get("/api/enrich/manual-link/progress")
    assert resp.status_code == 401


def test_youtube_clip_progress_reports_the_shared_log(client, monkeypatch):
    from pyservice import ytdlp as ytdlp_module
    import routes.enrich as enrich_module

    monkeypatch.delenv("YTDLP_COOKIES_FILE", raising=False)

    def fake_run(cmd, stdout, stderr, text, timeout):
        stdout.write("fake yt-dlp progress line\n")

        class Result:
            returncode = 0

        out_index = cmd.index("-o")
        out_template = cmd[out_index + 1]
        audio_format = cmd[cmd.index("--audio-format") + 1]
        with open(out_template.replace("%(ext)s", audio_format), "wb") as f:
            f.write(b"x")
        return Result()

    monkeypatch.setattr(ytdlp_module.subprocess, "run", fake_run)
    client.post(
        "/api/enrich/manual-link/filmot",
        json={"url": "https://www.youtube.com/watch?v=abc123&t=100s"},
        headers=AUTH,
    )
    resp = client.get("/api/enrich/manual-link/progress", headers=AUTH)
    assert resp.status_code == 200
    log = resp.get_json()["log"]
    assert "fake yt-dlp progress line" in log
    assert "done" in log


# ── ytdlp-client-unification: youtube-cookies upload ───────────────────


def test_youtube_cookies_upload_replaces_the_file(client, monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("# Netscape HTTP Cookie File\nold content\n")
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))

    new_body = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tNAME\tvalue\n"
    resp = client.post(
        "/api/enrich/manual-link/youtube-cookies",
        data=new_body,
        content_type="text/plain",
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert cookies_file.read_text() == new_body
    # No leftover tmp file.
    assert not (tmp_path / "cookies.txt.tmp").exists()


def test_youtube_cookies_upload_requires_auth(client, monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("original\n")
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))

    resp = client.post(
        "/api/enrich/manual-link/youtube-cookies",
        data="# Netscape HTTP Cookie File\n",
        content_type="text/plain",
    )
    assert resp.status_code == 401
    assert cookies_file.read_text() == "original\n"


def test_youtube_cookies_upload_rejects_malformed_body(client, monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("original\n")
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))

    resp = client.post(
        "/api/enrich/manual-link/youtube-cookies",
        data="<html>not a cookie jar</html>",
        content_type="text/plain",
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert cookies_file.read_text() == "original\n"


def test_youtube_cookies_upload_creates_the_file_on_first_sync(client, monkeypatch, tmp_path):
    """YTDLP_COOKIES_FILE points at a regular file INSIDE a mounted
    DIRECTORY (compose.yaml's `ytdlp-cookies/` mount, ytdlp-client-
    unification) — the file itself legitimately doesn't exist until the
    first sync. Confirmed live against a real container that this is the
    scenario a single-file bind mount could NOT support (os.replace onto a
    bind-mounted file fails with EBUSY) and a directory mount can."""
    cookies_dir = tmp_path / "ytdlp-cookies"
    cookies_dir.mkdir()
    cookies_file = cookies_dir / "cookies.txt"
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))

    new_body = "# Netscape HTTP Cookie File\n"
    resp = client.post(
        "/api/enrich/manual-link/youtube-cookies",
        data=new_body,
        content_type="text/plain",
        headers=AUTH,
    )
    assert resp.status_code == 200
    assert cookies_file.read_text() == new_body
    assert not (cookies_dir / "cookies.txt.tmp").exists()


def test_youtube_cookies_upload_rejects_empty_body(client, monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("original\n")
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))

    resp = client.post(
        "/api/enrich/manual-link/youtube-cookies",
        data="",
        content_type="text/plain",
        headers=AUTH,
    )
    assert resp.status_code == 400
    assert cookies_file.read_text() == "original\n"


def test_examples_kind_is_gone(client, monkeypatch):
    """stabbur-senses-model task 3.7: smia removed /examples, so stabbur no
    longer proxies it."""
    called = []
    monkeypatch.setattr(smia_client, "post", lambda *a, **k: called.append(a) or (200, {}))
    resp = client.post("/api/enrich/examples", json={"query": "komme i vei", "provider": "ordbokene"}, headers=AUTH)
    assert resp.status_code == 400
    assert called == []


@pytest.mark.parametrize("kind", ["definitions", "expressions", "links"])
def test_new_kinds_pass_smias_answer_through_untouched(client, monkeypatch, kind):
    """stabbur-senses-model: /definitions, /expressions and /links are
    proxied like every other kind — the body to smia as sent, the answer
    back as smia gave it (labels and all; the UI decides what to take)."""
    smia_body = {
        "provider": "ordbokene",
        "headword": "stille",
        "candidates": [{
            "entry": "stille", "pos": "verb",
            "definitions": [{"definition": {"nb": "møte opp"}, "labels": ["overført"], "complement": "for",
                             "examples": [{"nb": "stille til start"}]}],
        }],
    }
    seen = {}

    def fake_post(path, json, timeout=20.0):
        seen["path"], seen["json"] = path, json
        return 200, smia_body

    monkeypatch.setattr(smia_client, "post", fake_post)
    body = {"query": "stille", "lang": "nb", "pos": "verb", "provider": "ordbokene"}
    resp = client.post(f"/api/enrich/{kind}", json=body, headers=AUTH)
    assert resp.status_code == 200
    assert resp.get_json() == smia_body
    assert seen == {"path": f"/{kind}", "json": body}

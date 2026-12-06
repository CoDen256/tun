"""/api/v1/youtube-extract (ytdlp-client-unification): both the probe and the
download now go through the shared `pyservice.ytdlp` client instead of this
route's own `subprocess.run` calls. These tests mock that client directly —
never a real `yt-dlp` invocation."""

from __future__ import annotations

import sys
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import app as flask_app  # noqa: E402
from pyservice import ytdlp  # noqa: E402

AUTH = {"Authorization": "Bearer test-token"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("INTERNAL_TOKEN", "test-token")
    return flask_app.test_client()


def test_probe_failure_surfaces_the_real_error_not_just_a_warning(client, monkeypatch):
    """The bug this change fixed in production: a benign warning preceding
    the real bot-check ERROR: line must not be the only thing the operator
    sees."""
    def fake_probe(url, cookies_file=None, timeout=30.0):
        raise ytdlp.YtdlpError(
            "WARNING: harmless noise\nERROR: Sign in to confirm you're not a bot"
        )

    monkeypatch.setattr(ytdlp, "probe", fake_probe)
    resp = client.post('/api/v1/youtube-extract', json={'url': 'https://www.youtube.com/watch?v=abc123'}, headers=AUTH)
    assert resp.status_code == 400
    assert "Sign in to confirm" in resp.get_json()['error']


def test_duration_cap_is_enforced_before_downloading(client, monkeypatch):
    called = []
    monkeypatch.setattr(ytdlp, "probe", lambda url, cookies_file=None, timeout=30.0: {"duration": 3 * 60 * 60})
    monkeypatch.setattr(ytdlp, "extract_audio", lambda *a, **k: called.append(1))
    resp = client.post('/api/v1/youtube-extract', json={'url': 'https://www.youtube.com/watch?v=abc123'}, headers=AUTH)
    assert resp.status_code == 400
    assert "longer than" in resp.get_json()['error']
    assert called == []


def test_download_failure_surfaces_the_real_error(client, monkeypatch):
    monkeypatch.setattr(ytdlp, "probe", lambda url, cookies_file=None, timeout=30.0: {"duration": 60})

    def fake_extract_audio(url, *, out_dir, audio_format, cookies_file=None, timeout=600.0, section=None):
        raise ytdlp.YtdlpError("ERROR: some real download failure")

    monkeypatch.setattr(ytdlp, "extract_audio", fake_extract_audio)
    resp = client.post('/api/v1/youtube-extract', json={'url': 'https://www.youtube.com/watch?v=abc123'}, headers=AUTH)
    assert resp.status_code == 502
    assert "some real download failure" in resp.get_json()['error']


def test_successful_extraction_streams_the_audio_file(client, monkeypatch, tmp_path):
    monkeypatch.setattr(ytdlp, "probe", lambda url, cookies_file=None, timeout=30.0: {"duration": 60})
    audio_path = tmp_path / "audio.wav"
    audio_path.write_bytes(b"RIFF....fake wav....")

    def fake_extract_audio(url, *, out_dir, audio_format, cookies_file=None, timeout=600.0, section=None):
        return ytdlp.YtdlpResult(path=str(audio_path))

    monkeypatch.setattr(ytdlp, "extract_audio", fake_extract_audio)
    resp = client.post('/api/v1/youtube-extract', json={'url': 'https://www.youtube.com/watch?v=abc123'}, headers=AUTH)
    assert resp.status_code == 200
    assert resp.data == b"RIFF....fake wav...."


def test_cookies_file_env_is_passed_through(client, monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("# Netscape HTTP Cookie File\n")
    monkeypatch.setenv("YTDLP_COOKIES_FILE", str(cookies_file))
    monkeypatch.setattr(ytdlp, "probe", lambda url, cookies_file=None, timeout=30.0: {"duration": 60})
    seen = {}

    def fake_extract_audio(url, *, out_dir, audio_format, cookies_file=None, timeout=600.0, section=None):
        seen["cookies_file"] = cookies_file
        audio_path = pathlib.Path(out_dir) / "audio.wav"
        audio_path.write_bytes(b"x")
        return ytdlp.YtdlpResult(path=str(audio_path))

    monkeypatch.setattr(ytdlp, "extract_audio", fake_extract_audio)
    resp = client.post('/api/v1/youtube-extract', json={'url': 'https://www.youtube.com/watch?v=abc123'}, headers=AUTH)
    assert resp.status_code == 200
    assert seen["cookies_file"] == str(cookies_file)


def test_rejects_non_http_url(client, monkeypatch):
    called = []
    monkeypatch.setattr(ytdlp, "probe", lambda *a, **k: called.append(1))
    resp = client.post('/api/v1/youtube-extract', json={'url': 'file:///etc/passwd'}, headers=AUTH)
    assert resp.status_code == 400
    assert called == []

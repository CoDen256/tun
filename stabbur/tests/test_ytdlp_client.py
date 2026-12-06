"""Unit tests for the shared `pyservice.ytdlp` module
(ytdlp-client-unification), exercised here (not in shadow's suite) because
stabbur already had the filmot-capture tests this module's behavior is
ported from. Every `subprocess.run` call is mocked — these tests never shell
out to a real `yt-dlp`."""

from __future__ import annotations

import os

import pytest
from pyservice import ytdlp


def _fake_run_factory(write_file_at_o=True, returncode=0, stderr=""):
    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            pass

        result = Result()
        result.returncode = returncode
        result.stderr = stderr
        result.stdout = ""
        if write_file_at_o and returncode == 0:
            out_index = cmd.index("-o")
            out_template = cmd[out_index + 1]
            audio_format = cmd[cmd.index("--audio-format") + 1]
            path = out_template.replace("%(ext)s", audio_format)
            with open(path, "wb") as f:
                f.write(b"fake audio")
        return result

    return fake_run


def test_extract_audio_full_video_no_section(monkeypatch, tmp_path):
    monkeypatch.setattr(ytdlp.subprocess, "run", _fake_run_factory())
    result = ytdlp.extract_audio(
        "https://www.youtube.com/watch?v=abc123",
        out_dir=str(tmp_path),
        audio_format="wav",
    )
    assert os.path.exists(result.path)
    assert result.path.endswith("audio.wav")


def test_extract_audio_clip_window_sets_download_sections(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd
        return _fake_run_factory()(cmd, capture_output, text, timeout)

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    ytdlp.extract_audio(
        "https://www.youtube.com/watch?v=abc123",
        out_dir=str(tmp_path),
        audio_format="mp3",
        section="*98-102",
    )
    assert "--download-sections" in seen["cmd"]
    assert "*98-102" in seen["cmd"]
    assert "--force-keyframes-at-cuts" in seen["cmd"]


def test_extract_audio_pins_no_player_client(monkeypatch, tmp_path):
    """There used to be a client pin (android/web_embedded), scoped to the
    `section` shape only, for an intermittent ffmpeg-URL 403. Dropped
    entirely once cookies became reliable for both shapes: confirmed LIVE
    that with cookies, the default client avoids both the 403 AND a
    combined-video-fallback that was forcing an expensive re-encode just to
    cut a clip — strictly better, no pin needed for either shape."""
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd
        return _fake_run_factory()(cmd, capture_output, text, timeout)

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    ytdlp.extract_audio("https://x", out_dir=str(tmp_path))
    assert "--extractor-args" not in seen["cmd"]

    seen.clear()
    ytdlp.extract_audio("https://x", out_dir=str(tmp_path), section="*1-2")
    assert "--extractor-args" not in seen["cmd"]


def test_extract_audio_always_requests_remote_components(monkeypatch, tmp_path):
    """Confirmed LIVE: without this, deno is present but yt-dlp silently
    skips the JS challenge-solver script it needs, failing with "n
    challenge solving failed" / "Only images are available" even with
    valid cookies — a different failure from the bot-check cookies fix."""
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd
        return _fake_run_factory()(cmd, capture_output, text, timeout)

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    ytdlp.extract_audio("https://x", out_dir=str(tmp_path))
    assert "--remote-components" in seen["cmd"]
    idx = seen["cmd"].index("--remote-components")
    assert seen["cmd"][idx + 1] == "ejs:github"


def test_extract_audio_writes_live_output_to_progress_file(monkeypatch, tmp_path):
    """The point of progress_file: output lands there AS subprocess.run is
    called, not only after extract_audio returns — a concurrent reader (the
    temporary visible-logging feature's polling endpoint) can tail it."""
    progress_file = tmp_path / "progress.log"
    progress_file.write_text("header line\n")  # caller owns truncation

    def fake_run(cmd, stdout, stderr, text, timeout):
        stdout.write("yt-dlp output line\n")

        class Result:
            returncode = 0

        out_index = cmd.index("-o")
        out_template = cmd[out_index + 1]
        audio_format = cmd[cmd.index("--audio-format") + 1]
        with open(out_template.replace("%(ext)s", audio_format), "wb") as f:
            f.write(b"x")
        return Result()

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    ytdlp.extract_audio("https://x", out_dir=str(tmp_path), progress_file=str(progress_file))
    content = progress_file.read_text()
    assert "header line" in content  # appended, not overwritten
    assert "yt-dlp output line" in content


def test_extract_audio_progress_file_failure_still_raises_with_tail(monkeypatch, tmp_path):
    progress_file = tmp_path / "progress.log"

    def fake_run(cmd, stdout, stderr, text, timeout):
        stdout.write("WARNING: noise\nERROR: the real failure\n")

        class Result:
            returncode = 1

        return Result()

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    with pytest.raises(ytdlp.YtdlpError) as exc_info:
        ytdlp.extract_audio("https://x", out_dir=str(tmp_path), progress_file=str(progress_file))
    assert "the real failure" in str(exc_info.value)


def test_extract_audio_raises_with_stderr_tail_on_failure(monkeypatch, tmp_path):
    long_warning = "WARNING: harmless noise\n" * 50
    real_error = "ERROR: Sign in to confirm you're not a bot"
    monkeypatch.setattr(
        ytdlp.subprocess, "run",
        _fake_run_factory(write_file_at_o=False, returncode=1, stderr=long_warning + real_error),
    )
    with pytest.raises(ytdlp.YtdlpError) as exc_info:
        ytdlp.extract_audio("https://x", out_dir=str(tmp_path))
    assert real_error in str(exc_info.value)


def test_extract_audio_passes_cookies_file_when_configured(monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("# Netscape HTTP Cookie File\n")
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd
        return _fake_run_factory()(cmd, capture_output, text, timeout)

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    ytdlp.extract_audio("https://x", out_dir=str(out_dir), cookies_file=str(cookies_file))
    assert "--cookies" in seen["cmd"]
    cookies_arg_path = seen["cmd"][seen["cmd"].index("--cookies") + 1]
    assert cookies_arg_path != str(cookies_file)  # a per-request COPY, not the original


def test_extract_audio_ignores_cookies_env_when_file_missing(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd
        return _fake_run_factory()(cmd, capture_output, text, timeout)

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    missing_path = str(tmp_path / "does-not-exist.txt")
    ytdlp.extract_audio("https://x", out_dir=str(out_dir), cookies_file=missing_path)
    assert "--cookies" not in seen["cmd"]


def test_extract_audio_ignores_cookies_env_when_path_is_a_directory(monkeypatch, tmp_path):
    """Docker creates a DIRECTORY at a bind-mount path that doesn't exist on
    the host yet — `isfile`, not `exists`, is what keeps that from crashing
    the whole capture with IsADirectoryError."""
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd
        return _fake_run_factory()(cmd, capture_output, text, timeout)

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    directory_path = tmp_path / "cookies-is-a-directory"
    directory_path.mkdir()
    ytdlp.extract_audio("https://x", out_dir=str(out_dir), cookies_file=str(directory_path))
    assert "--cookies" not in seen["cmd"]


def test_probe_returns_parsed_json(monkeypatch):
    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            returncode = 0
            stdout = '{"id": "abc123", "duration": 42}'
            stderr = ""

        return Result()

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    info = ytdlp.probe("https://www.youtube.com/watch?v=abc123")
    assert info["id"] == "abc123"
    assert info["duration"] == 42


def test_probe_raises_with_stderr_tail_on_failure(monkeypatch):
    def fake_run(cmd, capture_output, text, timeout):
        class Result:
            returncode = 1
            stdout = ""
            stderr = "ERROR: Sign in to confirm you're not a bot"

        return Result()

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    with pytest.raises(ytdlp.YtdlpError) as exc_info:
        ytdlp.probe("https://x")
    assert "Sign in to confirm" in str(exc_info.value)


def test_probe_passes_cookies_and_requests_remote_components(monkeypatch, tmp_path):
    cookies_file = tmp_path / "cookies.txt"
    cookies_file.write_text("# Netscape HTTP Cookie File\n")
    seen = {}

    def fake_run(cmd, capture_output, text, timeout):
        seen["cmd"] = cmd

        class Result:
            returncode = 0
            stdout = "{}"
            stderr = ""

        return Result()

    monkeypatch.setattr(ytdlp.subprocess, "run", fake_run)
    ytdlp.probe("https://x", cookies_file=str(cookies_file))
    assert "--cookies" in seen["cmd"]
    assert "--extractor-args" not in seen["cmd"]  # the clip-only pin never applies here
    idx = seen["cmd"].index("--remote-components")
    assert seen["cmd"][idx + 1] == "ejs:github"

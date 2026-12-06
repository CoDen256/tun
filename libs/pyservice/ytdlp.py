"""
One yt-dlp invocation for every service that captures YouTube audio
(ytdlp-client-unification). Before this, shadow's `/api/v1/youtube-extract`
and stabbur's filmot clip capture each shelled out to yt-dlp independently
and drifted: stabbur earned a pinned player client, cookies support and a
JS runtime (deno) for YouTube's PO-token check across four real rounds of
breakage (stabbur's `manual-link-audio-capture` change); shadow had none of
it, which is what let a stale, cookie-less, deno-less shadow deployment hit
YouTube's "Sign in to confirm you're not a bot" check in production. This
module is stabbur's hardened shape, written once, used by both callers.

One function, two shapes. `section=None` is a full-video extract (shadow);
`section="*{start}-{end}"` is a timecoded clip window (stabbur's filmot
path) and also sets `--force-keyframes-at-cuts` — yt-dlp's own
recommendation for `--download-sections`, otherwise a short window can
silently grab the wrong (much larger) span.

Always pins `--extractor-args youtube:player_client=android,web_embedded`:
discovered live (stabbur) that yt-dlp's unrestricted client rotation can
surface a format from a client whose signed URL 403s under ffmpeg even
though yt-dlp itself resolved it successfully; android/web_embedded are the
two that worked reliably across repeated tests. This is the kind of pin
that can need revisiting as YouTube's own client support shifts — same
already-accepted maintenance risk as the yt-dlp version pin itself.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass


class YtdlpError(Exception):
    """Raised with yt-dlp's own tail-of-stderr, or a timeout message — never
    a bare exit code. The real failure (a bot-check ERROR: line, say) tends
    to appear AFTER earlier benign warnings, so callers must see the tail of
    stderr, not a head-truncated prefix that only shows the warning."""


@dataclass
class YtdlpResult:
    path: str
    """Absolute path to the extracted/clipped audio file, inside the caller's
    own `out_dir` — the caller owns cleanup (e.g. a TemporaryDirectory)."""


def probe(url: str, *, cookies_file: str | None = None, timeout: float = 30.0) -> dict:
    """Returns yt-dlp's `-j` metadata for `url` (title, duration, ...) without
    downloading anything. Raises YtdlpError on failure.

    Needs the SAME bot-check defenses as `extract_audio` — confirmed live
    that the metadata-only probe hits "Sign in to confirm you're not a bot"
    exactly like the download does, since it's still a real request to
    YouTube. No client pin here: this is the full-video shape (no
    `--download-sections`), where the pin was confirmed to BLOCK
    cookie-based bot-check bypass (see `extract_audio`)."""
    with tempfile.TemporaryDirectory(prefix="ytdlp-probe-") as tmp_dir, \
            _cookies_arg(cookies_file, tmp_dir) as cookies_args:
        cmd = ["yt-dlp", "-j", "--no-playlist", "--remote-components", "ejs:github", *cookies_args, url]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise YtdlpError(_tail(result.stderr or result.stdout))
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise YtdlpError(f"could not parse yt-dlp's video info: {exc}") from exc


def extract_audio(
    url: str,
    *,
    out_dir: str,
    audio_format: str = "wav",
    section: str | None = None,
    cookies_file: str | None = None,
    timeout: float = 600.0,
) -> YtdlpResult:
    """Downloads `url` (or, with `section`, a window of it) as audio-only,
    writing `<out_dir>/audio.<audio_format>`. Raises YtdlpError on failure or
    timeout. `section` is yt-dlp's own `--download-sections` syntax, e.g.
    `*{start}-{end}`."""
    out_template = os.path.join(out_dir, "audio.%(ext)s")
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "-f", "bestaudio/best",
        # Lets deno fetch and run yt-dlp's own JS challenge-solver script
        # instead of silently skipping it — confirmed live that without
        # this, even a fresh, valid cookies file still fails with "n
        # challenge solving failed" / "Only images are available", a
        # DIFFERENT failure from the bot-check cookies otherwise fix.
        "--remote-components", "ejs:github",
    ]
    if section is not None:
        # Client pin ONLY for the windowed-clip shape (stabbur's filmot
        # path): discovered live that yt-dlp's unrestricted client rotation
        # can surface a format whose signed URL 403s under ffmpeg's plain
        # HTTP GET, which is what --download-sections hands the URL to.
        # android/web_embedded are the two that worked reliably for THAT
        # problem. Confirmed live (ytdlp-client-unification) that this same
        # pin, applied unconditionally, BLOCKS cookie-based bot-check
        # bypass on the full-video shape — android/web_embedded don't
        # honor browser cookies the way the default client does, so a
        # valid, freshly-synced cookies file still hit "Sign in to confirm
        # you're not a bot" until the pin was dropped for this shape. The
        # two problems are real and in tension; scoping the pin to only
        # where it was originally needed resolves both without
        # reintroducing either.
        cmd += ["--extractor-args", "youtube:player_client=android,web_embedded"]
        cmd += ["--download-sections", section, "--force-keyframes-at-cuts"]
    cmd += ["-x", "--audio-format", audio_format, "-o", out_template]

    with _cookies_arg(cookies_file, out_dir) as cookies_args:
        cmd += cookies_args
        cmd.append(url)
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise YtdlpError(f"yt-dlp timed out: {exc}") from exc

    if result.returncode != 0:
        raise YtdlpError(_tail(result.stderr or result.stdout))

    audio_path = os.path.join(out_dir, f"audio.{audio_format}")
    if not os.path.exists(audio_path):
        raise YtdlpError("yt-dlp did not produce an audio file")
    return YtdlpResult(path=audio_path)


def _tail(text: str | None, limit: int = 1500) -> str:
    """The real failure (an `ERROR:` line) tends to come after earlier
    warnings — keep the END of stderr, not the start."""
    return (text or "").strip()[-limit:]


@contextmanager
def _cookies_arg(cookies_file: str | None, tmp_dir: str):
    """Yields the `--cookies ...` arg list for a per-request writable copy of
    `cookies_file`, or `[]` if none is configured.

    `isfile`, not `exists`: a bind mount at a host path that doesn't exist
    yet makes Docker create a DIRECTORY there, and `exists` would pass that
    check right into `shutil.copyfile`'s `IsADirectoryError`. A directory at
    this path means "no cookies configured", which is exactly what it
    represents.

    A copy, not the original path: yt-dlp doesn't just read this file, it
    writes updated cookies back to it after the session — against a
    read-only-mounted cookies file that is an `OSError`, and even when
    writable, a given request should never mutate the operator's own
    exported cookies file."""
    if cookies_file and os.path.isfile(cookies_file):
        cookies_copy = os.path.join(tmp_dir, "cookies.txt")
        shutil.copyfile(cookies_file, cookies_copy)
        yield ["--cookies", cookies_copy]
    else:
        yield []


@contextmanager
def temp_dir(prefix: str = "ytdlp-"):
    """Thin wrapper so callers don't each import tempfile separately — kept
    here only because every current caller needs exactly this."""
    with tempfile.TemporaryDirectory(prefix=prefix) as d:
        yield d

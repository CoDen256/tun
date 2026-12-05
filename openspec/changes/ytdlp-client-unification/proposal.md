## Why

shadow's `/api/v1/youtube-extract` and stabbur's `/api/enrich/manual-link/filmot`
each shell out to `yt-dlp` independently, and they have quietly diverged:
stabbur earned four rounds of real-world hardening (a JS runtime for PO
tokens, a pinned player-client, cookies support, a floor-pinned version)
while shadow still runs the earlier, unhardened shape. That gap just caused a
real production failure: shadow's exact-pinned, stale yt-dlp with no deno and
no cookies hit YouTube's "Sign in to confirm you're not a bot" check on a
real capture. Fixing shadow in isolation would recreate code stabbur already
has; unifying both onto one hardened client means the next YouTube-side
change gets fixed once, not twice.

## What Changes

- New shared module `libs/pyservice/ytdlp.py`, following the existing
  `libs/pyservice/auth.py` / `bootstrap.py` pattern (imported via `/libs` on
  `PYTHONPATH`, never copied into an image). One function drives both
  existing use shapes: a full-video extract (shadow) and a
  `--download-sections` clip window (stabbur's filmot path) via an optional
  parameter, carrying stabbur's full hardening into both callers:
  `--extractor-args youtube:player_client=android,web_embedded`, cookies-file
  handling (including the `isfile`-not-`exists` guard against Docker turning
  a missing bind-mount into a directory), and full (tail-truncated, not
  head-truncated) stderr surfaced on failure.
- `shadow/app.py`'s `youtube_extract` route and `stabbur/routes/enrich.py`'s
  `_capture_youtube_clip` both call the shared module instead of their own
  ad hoc `subprocess.run`.
- `shadow/Dockerfile` gains the same `deno` install stabbur already has, so
  shadow's extraction can mint a PO token instead of running with no JS
  runtime at all.
- `shadow/requirements.txt`'s `yt-dlp` pin moves from exact (`==`) to a floor
  (`>=`), matching stabbur's already-documented reasoning: YouTube's
  extractor compatibility breaks old pins often enough that a floor is the
  realistic fix, not a one-time version bump.
- A new authenticated endpoint (one of the two services; see design.md) that
  accepts a Netscape-format cookie-jar body and atomically replaces the
  shared cookies file both services' yt-dlp calls read via
  `YTDLP_COOKIES_FILE`. This is the write side only — the thing that calls
  it (a browser extension reading the operator's own YouTube session
  cookies) is a separate, already-scoped change in `hover-translate`'s own
  `openspec/`.

## Capabilities

### New Capabilities
- `ytdlp-extraction`: shared, hardened YouTube audio extraction (full-video
  and timecoded-clip shapes) used by both shadow and stabbur, including the
  cookie-refresh endpoint that keeps it working as YouTube's bot-check
  evolves.

### Modified Capabilities
(none — `manual-link-audio-capture`'s externally-visible behavior at
`/api/enrich/manual-link/filmot` is unchanged; this only replaces its
internal implementation. No existing root-level spec covers shadow's
YouTube extraction today.)

## Impact

- `libs/pyservice/ytdlp.py` (new)
- `shadow/app.py`, `shadow/Dockerfile`, `shadow/requirements.txt`
- `stabbur/routes/enrich.py`, `stabbur/requirements.txt`
- Both services' `compose.yaml` (env var wiring for `YTDLP_COOKIES_FILE` and
  the new cookie-upload route's auth, if not already uniform)
- No database schema changes, no OTA/device-plane contact (D-nothing — this
  is entirely operator-plane)

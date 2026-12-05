## ADDED Requirements

### Requirement: One shared yt-dlp invocation for both services
shadow's full-video YouTube extraction and stabbur's filmot timecoded-clip
capture SHALL both invoke yt-dlp through the same shared module
(`libs/pyservice/ytdlp.py`), rather than through independent
`subprocess.run` call sites, so that a hardening fix made for one caller
applies to both without a second change.

#### Scenario: Full-video extract (shadow)
- **WHEN** shadow's `/api/v1/youtube-extract` route calls the shared module
  with no section window
- **THEN** the shared module runs yt-dlp against the whole video and
  returns the extracted audio bytes (or a structured failure), using the
  same client pin, cookies handling, and error surfacing as the clip path

#### Scenario: Timecoded clip extract (stabbur)
- **WHEN** stabbur's filmot capture route calls the shared module with a
  `section` window around an operator-supplied timecode
- **THEN** the shared module runs yt-dlp with `--download-sections` and
  `--force-keyframes-at-cuts` for that window and returns the clip bytes (or
  a structured failure)

### Requirement: Extraction is hardened against YouTube's bot-check
Every yt-dlp invocation through the shared module SHALL use a pinned player
client (`--extractor-args youtube:player_client=android,web_embedded`) and,
when a cookies file is configured, SHALL pass it to yt-dlp via a per-request
writable copy so yt-dlp's own cookie-file rewrite never touches the
original.

#### Scenario: Cookies file configured and present
- **WHEN** `YTDLP_COOKIES_FILE` points at an existing file
- **THEN** the shared module copies it to a per-request temporary path and
  passes `--cookies` pointing at the copy

#### Scenario: Cookies file configured but missing (fresh deploy)
- **WHEN** `YTDLP_COOKIES_FILE` points at a path that does not exist as a
  regular file (including a directory Docker created at a missing
  bind-mount path)
- **THEN** the shared module proceeds without `--cookies`, treating this
  identically to "no cookies configured" rather than failing

### Requirement: Failures surface yt-dlp's real error, not a truncated prefix
On a non-zero yt-dlp exit, the shared module SHALL return enough of
yt-dlp's stderr (the tail, not the head) that the actual failure reason
(e.g. a bot-check `ERROR:` line that appears after earlier warnings) is
visible to the caller, not clipped off by an earlier benign warning.

#### Scenario: A warning precedes the real error in stderr
- **WHEN** yt-dlp exits non-zero and its stderr contains a benign warning
  (e.g. "No supported JavaScript runtime") followed by the actual `ERROR:`
  line
- **THEN** the failure message returned to the caller includes the `ERROR:`
  line, not just the leading warning

### Requirement: Cookies can be refreshed without server access
An operator SHALL be able to replace the yt-dlp cookies file both services
read from without SSH access to the server, via an authenticated HTTP
endpoint.

#### Scenario: Authenticated cookie upload
- **WHEN** an operator-authenticated request `POST`s a Netscape-format
  cookie-jar body to stabbur's cookie-upload route
- **THEN** the configured cookies file is atomically replaced (never
  observable mid-write by a concurrent yt-dlp invocation in either service)

#### Scenario: Unauthenticated cookie upload
- **WHEN** a request to the cookie-upload route carries no valid
  operator-plane credential
- **THEN** the request is rejected the same way every other operator-plane
  write in this repo is rejected, and the existing cookies file is
  untouched

#### Scenario: Malformed upload body
- **WHEN** the uploaded body is empty or does not look like a cookie-jar
- **THEN** the route responds with an error and the existing cookies file
  is left in place

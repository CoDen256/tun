## Context

Two services, two copies of the same idea, two different maturity levels:

| | shadow (`youtube_extract`) | stabbur (`_capture_youtube_clip`) |
|---|---|---|
| yt-dlp pin | exact (`==`) | floor (`>=`) |
| JS runtime | none | deno |
| client pin | none (unrestricted rotation) | `android,web_embedded` |
| cookies | none | `YTDLP_COOKIES_FILE`, per-request writable copy |
| failure surfaced | `stderr[:300]` (head) | `stderr[-1500:]` (tail) |

stabbur's shape is the one that survived four real rounds of YouTube-side
breakage (`stabbur/openspec/changes/archive/2026-11-02-manual-link-audio-capture/tasks.md`).
shadow's is the one that just failed in production with "Sign in to confirm
you're not a bot" — root-caused live in this session to the combination of
no deno (no PO token minted → bot-check fires harder) and no cookies (no
logged-in session to fall back on).

## Goals / Non-Goals

**Goals:**
- One hardened yt-dlp invocation path, used by both services, so a future
  YouTube-side break gets fixed once.
- Close shadow's gap to stabbur's current hardening (deno, client pin,
  cookies, full stderr) without regressing stabbur.
- Give both services a way to receive fresh cookies without an operator
  SSHing in and `scp`-ing a file by hand — this design defines the write
  surface; the thing that calls it (hover-translate reading the operator's
  own YouTube session) is a separate change, cross-referenced below.

**Non-Goals:**
- Not designing the hover-translate extension side (cookie export, UI
  trigger, manifest permission) — that is
  `hover-translate/openspec/changes/<its own id>/`, a separate repo-scoped
  change.
- Not changing `/api/enrich/manual-link/filmot`'s externally observable
  behavior (URL/timecode validation, blob storage, response shape) — only
  what runs underneath it.
- Not solving IP-reputation-based bot-check (e.g. a residential proxy for
  yt-dlp's egress). Cookies + deno is the realistic fix; proxying is a
  heavier, separate idea if this still isn't enough.

## Decisions

### D1 — One function, two shapes, via an optional `section` parameter

`libs/pyservice/ytdlp.py` exposes one function (name TBD during tasks, e.g.
`extract_audio(url, *, out_dir, audio_format, section=None, timeout, cookies_file=None)`).
`section=None` is shadow's full-video extract; `section="*{start}-{end}"`
plus `--force-keyframes-at-cuts` is stabbur's clip window. One code path
means cookies handling and error surfacing are written and fixed exactly
once. Alternative considered: two separate functions mirroring the two
call sites — rejected because the two shapes already share every flag
except the section window and the client pin (see the correction below),
and a future fix would otherwise need to land twice.

**Correction #1, confirmed live against the real deployment**: the
`--extractor-args` client pin is NOT shared between the two shapes the way
this decision originally assumed. Scoping it to `section is not None` only
(stabbur's clip shape) fixed a real block: applying it unconditionally
was confirmed to BLOCK YouTube's cookie-based bot-check bypass on the
full-video shape (shadow) — android/web_embedded don't honor browser
cookies the way the default client does. Also added, at the same time:
`--remote-components ejs:github` unconditionally on both shapes (deno
alone isn't enough — yt-dlp skips its own challenge-solver script download
without this flag), and `probe()` gained the same `cookies_file` parameter
`extract_audio` has — the metadata-only step hits the identical bot-check,
which the original design overlooked entirely.

**Correction #2, confirmed live, superseding #1's scoped pin**: the pin
is gone ENTIRELY now, from both shapes. Once cookies were reliable for
the clip shape too (youtube-cookie-sync), testing the clip shape with no
pin and real cookies showed the default client doesn't just avoid the
original ffmpeg-403 the pin was added for — it also returns a genuine
audio-only format where android/web_embedded fell back to a COMBINED
video+audio stream for at least one real video, forcing an expensive
`libx264` re-encode just to cut a 10-second clip (`--force-keyframes-at-
cuts` re-encoding video no one wanted). Measured live: 26s → 9s for the
same clip, same video, cookies the only thing that changed the client's
format offering. The one-function design holds exactly as before; there
is now no client-pin branch left to hold.

### D2 — The shared module lives in `libs/pyservice/`, not either service

Same precedent as `auth.py`/`bootstrap.py`: mounted via `/libs` on
`PYTHONPATH` per `compose.yaml`, never `COPY`-ed into an image, so one file
on disk is one implementation at runtime for both containers. This is the
established pattern for "used by more than one project" code in this repo
(the config-equivalent of D151's root-`.env` rule, extended to code).

### D3 — One shared cookies file, one upload endpoint, on stabbur

Rather than each service holding its own cookies file and its own upload
endpoint (two files to keep in sync, two things hover-translate's change
would need to call), both services read the **same** cookies file from a
**single** bind-mounted path, and only **one** new authenticated route
exists to replace it: `POST /api/enrich/manual-link/youtube-cookies` on
stabbur. Reasoning: stabbur already owns a `cookies.txt` bind mount and the
`YTDLP_COOKIES_FILE` convention for the filmot path; extending its mount to
also be visible to shadow (both containers bind-mounting the same host path,
read-write) is less new surface than adding a second route to shadow and
reconciling two independently-refreshed files. shadow's
`youtube_extract` route reads the same `YTDLP_COOKIES_FILE` env var pointed
at that shared path.

The endpoint:
- `POST /api/enrich/manual-link/youtube-cookies`, auth: the existing
  operator-plane check (`libs/pyservice/auth.py`, D159/D160) — no new auth
  mechanism, so hover-translate's existing stored operator Basic-auth
  credential (already used to reach stabbur today) works unchanged.
- Body: raw Netscape cookie-jar text (the format `yt-dlp --cookies` expects,
  and the format `chrome.cookies`-sourced data gets formatted into on the
  extension side).
- Behavior: write to a tmp path inside the same directory as the configured
  cookies file, then `os.replace()` to the final path — atomic, so a
  concurrent yt-dlp read (shadow or stabbur, mid-request) never observes a
  partial file. Carries forward the existing `isfile`-not-`exists` lesson on
  the read side: the configured path may not exist yet on a fresh deploy,
  and a check using `exists` would be fooled by Docker materializing a
  directory at a missing bind-mount path.
  **Correction, confirmed live during implementation**: on the WRITE side,
  that directory can't just be `rmdir`-ed out of the way — it IS the
  bind-mount point, so `rmdir` from inside the container fails with EBUSY,
  not because it's non-empty. This route reports a clear, actionable error
  instead (naming the one-time host-side fix — create a real file at the
  host path before first boot), rather than silently trying and failing, or
  crashing with a bare `IsADirectoryError`. This is a one-time bootstrap
  step the deployment already needed before this change (exporting an
  initial cookies.txt by hand); the sync endpoint only removes the
  *recurring* SSH/scp step, not that first one.
- No validation of cookie *contents* (this route trusts the operator
  credential the same way every other operator-plane write in this repo
  does) — only that the body is non-empty and looks like a cookie-jar
  (starts with `# Netscape HTTP Cookie File` or is otherwise non-garbage),
  rejecting obviously-wrong uploads with 400 rather than silently corrupting
  the extraction path for both services at once.

### D4 — yt-dlp floor pin: same value, both `requirements.txt`

`shadow/requirements.txt`'s `yt-dlp==2026.8.19` becomes `yt-dlp>=X` matching
stabbur's convention, where `X` is picked at implementation time (whatever
resolves as current then — see stabbur's own comment: re-resolving this file
periodically, not hunting a single correct pin, is the actual maintenance
model). This duplicates one number across two files, which reads like a
D151 violation at first glance — it isn't: D151 is about *configuration*
values (used-by-more-than-one-project → root `.env`), and there is no shared
Python dependency mechanism in this repo for two independently-built
services to share a `requirements.txt` entry. Noted here so a future reader
doesn't "fix" it into a shared requirements file neither service's Docker
build can actually consume without restructuring both Dockerfiles.

### D5 — `shadow/Dockerfile` gets stabbur's deno install verbatim

Same install block (`DENO_INSTALL=/usr/local`, `curl -fsSL
https://deno.land/install.sh | sh`), no parameterization needed — it's
already identical in intent for both services.

## Risks / Trade-offs

- **[Risk] A single shared cookies file means a bad upload breaks extraction
  for both services at once**, where today a bad `stabbur/cookies.txt`
  only affects stabbur. → Mitigation: the atomic replace (D3) means a failed
  upload never corrupts the file mid-write, and the minimal content check
  rejects obviously-wrong bodies. Worth deciding in tasks whether to keep a
  one-generation backup (`cookies.txt.bak`) before replacing, to make a bad
  *but well-formed* cookie export (e.g. logged out, expired) one curl call
  away from rollback instead of requiring a fresh browser export.
- **[Risk] Cookies expire / get invalidated** (YouTube logout, password
  change, Google-side session revocation) — this design doesn't make the
  cookie *content* durable, only the *delivery* smoother. → Mitigation: out
  of scope here; the hover-translate change is expected to make re-sync a
  one-click action, not eliminate the need for it.
- **[Trade-off] Shared cookies file couples shadow and stabbur's YouTube
  extraction reliability** where they were previously independent. Accepted
  because the coupling already exists in practice (same YouTube account,
  same operator) — this just makes it structural instead of two silently
  drifting copies.

## Migration Plan

1. Add `libs/pyservice/ytdlp.py`; no caller changes yet (dead code, safe to
   land and `docker compose build` both services against it).
2. Switch stabbur's `_capture_youtube_clip` to call it — stabbur's own
   behavior should be provably unchanged (same flags, same cookies path),
   giving a low-risk first caller before touching shadow.
3. Switch shadow's `youtube_extract` to call it, add deno to
   `shadow/Dockerfile`, move its yt-dlp pin to a floor.
4. Add the shared cookies mount + the new upload route on stabbur; point
   shadow's `YTDLP_COOKIES_FILE` at the same mounted path.
5. Rebuild both images, redeploy, re-verify shadow's originally-failing URL
   end-to-end through the real route (not a bare CLI call — this session's
   mistake was trusting a CLI-only test against the wrong host).
Rollback at any step: both services' old `subprocess.run`-based code paths
are a `git revert` away until step 2/3 actually delete them; no data
migration, no schema change, nothing to roll back on the database side.

## Open Questions

- Exact floor version for `yt-dlp>=X` — resolve at implementation time to
  whatever's current, not a value decided now that'll already be stale.
- Keep a one-generation cookie backup (see risk above) — worth a quick
  operator check-in during tasks rather than deciding unilaterally here.

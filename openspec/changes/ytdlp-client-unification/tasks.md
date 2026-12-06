## 1. Shared client module

- [x] 1.1 Create `libs/pyservice/ytdlp.py`: one function covering both the
      full-video and `--download-sections` clip shapes (optional `section`
      param), with `--extractor-args youtube:player_client=android,web_embedded`
      always applied.
- [x] 1.2 Port the cookies-file handling from
      `stabbur/routes/enrich.py:160-181` into the shared module verbatim,
      including the `isfile`-not-`exists` guard and the per-request
      writable copy.
- [x] 1.3 Port tail-truncated stderr surfacing (`[-1500:]`, not `[:300]`)
      from `stabbur/routes/enrich.py:191-199` into the shared module.
- [x] 1.4 Unit-test the shared module directly (mocking `subprocess.run`) for
      both shapes, cookies-present/missing/directory, and the stderr-tail
      behavior. (`stabbur/tests/test_ytdlp_client.py`, 9/9 passing.)

## 2. Switch stabbur to the shared client (low-risk first caller)

- [x] 2.1 Replace `_capture_youtube_clip`'s own `subprocess.run` with a call
      into `libs/pyservice/ytdlp.py`.
- [x] 2.2 Run stabbur's existing `test_enrich.py` filmot tests
      (`test_filmot_capture_invokes_yt_dlp_for_a_window_around_the_timecode`,
      `test_filmot_capture_passes_cookies_file_when_configured`,
      `test_filmot_capture_ignores_cookies_env_when_file_missing`) and
      confirm unchanged behavior. (Updated to patch `pyservice.ytdlp.subprocess`
      instead of `routes.enrich.subprocess`, since the subprocess call moved —
      same assertions, same outcomes. 37/37 passing including the new module's
      own tests.)
- [x] 2.3 Manually verify a real filmot URL+timecode capture still works
      end-to-end through the real route (not a bare CLI call). Verified
      against this sandbox's stabbur-backend directly (internal bearer
      token, bypassing the gateway's separate Basic-auth layer which has an
      unrelated credential mismatch here) — real yt-dlp clip capture
      returned a valid blob sha256, HTTP 200.

## 3. Bring shadow up to the same hardening

- [x] 3.1 Add the `deno` install block to `shadow/Dockerfile` (copy
      stabbur's `DENO_INSTALL=/usr/local` + install-script approach
      verbatim). Also added `curl`/`unzip` to shadow's apt install (stabbur
      already had them; shadow didn't, and deno's installer needs both).
- [x] 3.2 Change `shadow/requirements.txt`'s `yt-dlp==...` pin to a floor
      (`>=`). (Already done by the operator mid-session: `yt-dlp>=2026.11.23`.)
- [x] 3.3 Replace `shadow/app.py`'s two `subprocess.run` call sites in
      `youtube_extract` (the probe and the download) with calls into
      `libs/pyservice/ytdlp.py`. Added `shadow/tests/test_youtube_extract.py`
      (6 tests, mocking `pyservice.ytdlp` directly) — all passing in the
      rebuilt sandbox image, deno confirmed present (`deno 2.9.8`).
- [x] 3.4 Operator rebuilt and redeployed to the real VPS. First retest
      against the originally-failing URL still hit the bot-check ("Sign in
      to confirm you're not a bot") even after a cookie sync — found LIVE
      on the real server that this was TWO further bugs, not a stale
      cookie:
      1. **The `android,web_embedded` client pin blocks cookie-based
         bot-check bypass.** Confirmed by running yt-dlp directly with
         cookies and no pin: bot-check gone immediately. The pin was only
         ever needed for stabbur's `--download-sections` clip shape (an
         ffmpeg-URL-compatibility issue), not the full-video shape — scoped
         `extract_audio`'s pin to apply only when `section` is set.
      2. **yt-dlp needs `--remote-components ejs:github`** for deno to
         actually fetch and run its JS challenge-solver script; without it,
         deno is installed but yt-dlp silently skips the download and
         fails with "n challenge solving failed" / "Only images are
         available" — a different failure from the bot-check, hit right
         after fixing bug 1. Added to both `extract_audio` and `probe`.
      Also found `probe()` had never accepted a `cookies_file` at all —
      the metadata-only step hits the same bot-check as the download, so
      it needed the same defenses; fixed and wired through
      `shadow/app.py`'s call site.
      **Confirmed live end-to-end after both fixes**: fresh cookie sync +
      no client pin + `--remote-components ejs:github` → exit 0, clean
      JSON, real video title, zero warnings, against the real failing URL
      on the real server. Operationally: cookies rotate fast when used
      from a different IP than the browser that issued them (confirmed —
      a cookie file that worked once was "no longer valid" minutes later)
      — sync-then-immediately-retry is the realistic usage pattern, not
      sync-once.
      Regression-tested: all 45 stabbur tests, all 6 shadow tests, and a
      real (non-cookie-needing) extraction in the sandbox still pass after
      scoping the pin and adding the remote-components flag.

## 4. Shared cookies file + upload endpoint

- [x] 4.1 Decide the shared host path for the cookies file and mount it
      into both `shadow-backend` and `stabbur-backend`.
      **Corrected mid-implementation, confirmed live**: a single-FILE bind
      mount (the original `stabbur/cookies.txt` convention) makes that
      exact inode "busy" from inside the container — `os.replace` onto it
      fails with `EBUSY`, reproduced against a real container, not a
      hypothetical. Switched to mounting a DIRECTORY,
      `stabbur/ytdlp-cookies/`, with `cookies.txt` as a regular file
      inside it (`.gitignore` updated accordingly); shadow mounts the same
      host directory read-only. This also retires the old
      "Docker-creates-a-directory-at-a-missing-path" footgun entirely,
      since a directory is now the correct shape to find there.
- [x] 4.2 Point `YTDLP_COOKIES_FILE` at the same path (now
      `/app/ytdlp-cookies/cookies.txt`) for both services.
- [x] 4.3 Add `POST /api/enrich/manual-link/youtube-cookies` to
      `stabbur/routes/enrich.py`: operator-plane auth (existing check, no
      new mechanism), minimal body validation (non-empty, looks like a
      cookie-jar), atomic replace (`tmp` + `os.replace`). Verified live
      end-to-end post-correction: upload → `HTTP 200`, both stabbur and
      shadow read back the identical content through their respective
      mounts, no leftover `.tmp` file.
- [ ] 4.4 **Paused — needs the operator.** Open question from design.md:
      keep a one-generation backup (`cookies.txt.bak`) before replacing, or
      not. Current implementation does NOT keep one (simplest version, no
      unilateral decision made per design.md's own flag).
- [x] 4.5 Tests: valid upload replaces the file atomically (including the
      now-common case of the file not existing yet inside an existing
      mounted directory); unauthenticated upload is rejected and leaves
      the file untouched; malformed/empty body is rejected and leaves the
      file untouched. `stabbur/tests/test_enrich.py`, 5 new tests, 42/42
      passing overall (one pre-existing filmot test needed
      `monkeypatch.delenv("YTDLP_COOKIES_FILE")` added — it had relied on
      that var being coincidentally unset, which stopped being safe once a
      real file could exist there).

## 5. Verification

- [x] 5.1 Re-run shadow's originally-failing URL end-to-end against the
      real production host after all of the above lands. Done as part of
      3.4 — confirmed working on the real VPS, real failing URL, real
      synced cookies.
- [x] 5.2 Re-run stabbur's filmot path end-to-end against a real
      filmot-found URL+timecode. Verified against this sandbox (real
      `yt-dlp` invocation through the refactored route, valid blob sha256
      returned) — real production verification is part of 3.4/5.1.
      Operator feedback after production use surfaced two more real
      issues, both fixed and verified live on the VPS:
      1. The ±2s window was too tight — filmot's timecode doesn't mark the
         exact word start, so clips sometimes didn't reach the word.
         Widened to ±5s (10s total).
      2. Clips were taking ~26s and the operator asked if this could be
         sped up. Timed it directly on the VPS: the android/web_embedded
         client pin (added for stabbur's clip shape in the original
         filmot saga) was causing a fallback to a combined video+audio
         stream for this video, forcing an unwanted `libx264` re-encode
         just to cut a 10s clip. Dropped the pin entirely (see design.md
         Correction #2) now that cookies make the default client reliable
         for both shapes — measured 26s → 9s on the same clip, confirmed
         zero `libx264` re-encodes in the ffmpeg log, confirmed a genuine
         audio-only format (`251-20`) was selected instead.
- [x] 5.3 Confirm `bin/check-standards.sh` passes. Ran it three times (mount-
      shape correction, pin-scoping fix, and pin-removal) — all checks
      still green each time.

## 6. Operator-adjustable clip window + temporary visible logging

Operator follow-up after using the feature for real: the fixed ±5s window
still sometimes missed the word, and a slow/opaque capture with no
feedback made it hard to tell whether something was stuck.

- [x] 6.1 `youtube_clip_window_sec` operator setting (stabbur Settings page,
      Lookups section): nullable Integer column, 1-30 range check
      constraint (`db/models.py`, migration `b2d6f1a93c57`), default 5 in
      `settings_store.py`, validated in `routes/settings.py`.
      `_capture_youtube_clip` now takes `window_sec` as a required
      parameter instead of a hardcoded 5. 7 new tests (3 in
      `test_settings.py`, 1 in `test_enrich.py` confirming the section
      string reflects a non-default value) — 104/104 passing.
- [x] 6.2 Temporary visible logging: `libs/pyservice/ytdlp.py`'s
      `extract_audio` gained an optional `progress_file` parameter —
      yt-dlp's combined stdout+stderr is written there AS THE SUBPROCESS
      RUNS (not buffered until exit), so a concurrent request can tail it.
      `_capture_youtube_clip` writes a header line, passes a fixed
      per-process path, and appends a done/failed footer; a new
      `GET /api/enrich/manual-link/progress` route (same auth as every
      other route here) serves it; `ui.js`'s `clipCapture()` polls it
      every 700ms while busy and renders the tail in a small `<pre>` under
      the capture button. One fixed path, not one per request — a
      single-operator debug aid, not a correctness-bearing design; a
      second concurrent capture overwriting it is an accepted rough edge.
      4 new tests (2 in `test_ytdlp_client.py` for the module-level
      contract, 2 in `test_enrich.py` for the route) — all passing.
- [x] 6.3 Verified live end-to-end on this sandbox: set the window to 7,
      captured a real clip at `t=30`, confirmed the section computed was
      `*23-37` (30±7) both in the response and in the progress log's own
      header line, confirmed the log captured yt-dlp's real output
      (including an unrelated deno/EJS internal warning that didn't stop
      the capture — exactly the kind of thing this feature exists to
      surface). Reset the sandbox setting back to 5 afterward.
- [x] 6.4 Operator follow-up: the window isn't symmetrical — before/after
      are independent values, since a word doesn't necessarily sit evenly
      around where a given source's timecode marks it. Replaced the single
      `youtube_clip_window_sec` column with `youtube_clip_before_sec` /
      `youtube_clip_after_sec` (migration `d94c7e2b5a81`, dropping the
      column from `b2d6f1a93c57` — not yet in wide use, so replaced rather
      than deprecated alongside); `_capture_youtube_clip` takes both as
      separate params; Settings UI shows two number inputs ("Before"/
      "After") instead of one. Updated the 3 affected tests in
      `test_settings.py` and 1 in `test_enrich.py` to assert the two
      values move independently — 104/104 passing. Verified live: before=8,
      after=2 at timecode 30 produced section `*22-32`, confirmed in both
      the response and the progress log's header line. Reset to 5/5
      afterward.

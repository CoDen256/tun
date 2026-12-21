import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process";
import { fetchWithTimeout, BLOB_MS } from "./fetchWithTimeout.js";

function sha256OfFile(filePath) {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

// AP3: the loudness rule's four numbers, used whenever a caller doesn't pass
// its own (every current test, and any future caller that hasn't been
// updated to read the stored rule yet). Mirrors design.md's table exactly —
// this is NOT the authoritative copy (that's `loudnessRule.js`, persisted in
// `builder_config`), just the fallback so this module never silently no-ops
// for lack of a rule.
export const DEFAULT_LOUDNESS_RULE = { liftFloor: -24, target: -19, maxGain: 12, silenceFloor: -40 };

// Returns the clip's duration in ms, or `null` when it genuinely can't be
// determined. Not every blob carries a duration in its container: audio
// captured by hover-translate comes from the browser's `MediaRecorder`
// (`audio/webm`, opus), which streams out a WebM with no Duration element
// and no cues, because at header-write time the recording's length isn't
// known yet. Both `format=duration` and `stream=duration` read `N/A` for
// those, so the only way to the real length is to decode the thing.
//
// AP6/task 1.1: wrapped in try/catch, matching `isMp3` and
// `decodeDurationMs` in this same file — `execFileSync` throws on a
// non-zero exit, and ffprobe exits non-zero for plenty of inputs that
// aren't "this file doesn't exist" (truncated audio, a container it simply
// doesn't recognise). Before this guard, THIS was the one `execFileSync` in
// the file with no `try`/`catch`, so a single unreadable blob threw straight
// out of `ensureBlobsPresent` and failed the entire publish — exactly the
// "one bad note must never fail the whole publish" outcome D-F1 exists to
// prevent, and the one its neighbours already guarded against. Returning
// `null` here is handled identically to the webm-with-no-duration case
// below: the existing caller (`trimToRange`) already reads `null` as
// "nothing to clamp against — pass the selection through untouched."
function probeDurationMs(filePath) {
  let out;
  try {
    out = execFileSync(
      "ffprobe",
      ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", filePath],
      // stderr captured, not inherited: failure here is tolerated, so
      // ffprobe's complaint about an unreadable blob is not an error the
      // operator needs to see once per blob in the publish log — same
      // reasoning as `isMp3`, below.
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }
    );
  } catch {
    return null;
  }
  const seconds = parseFloat(out.trim());
  if (Number.isFinite(seconds)) return Math.round(seconds * 1000);
  return decodeDurationMs(filePath);
}

// Duration-by-decoding fallback for containers that don't declare one.
// `-f null` decodes without writing anything; `-progress pipe:1` reports
// position on stdout as parseable `key=value` lines, the last of which is
// the end of the stream. (`out_time_us` and not `out_time_ms` on purpose —
// ffmpeg reports *microseconds* in both fields, a long-standing quirk of
// the progress protocol.) Returns `null` rather than throwing if even this
// comes up empty, so an undecodable blob degrades to "ship it untrimmed"
// instead of failing the whole publish — same D-F1 spirit as the clamp.
function decodeDurationMs(filePath) {
  let out;
  try {
    out = execFileSync(
      "ffmpeg",
      ["-v", "error", "-i", filePath, "-f", "null", "-progress", "pipe:1", "-"],
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }
    );
  } catch {
    return null;
  }
  let micros = NaN;
  for (const line of out.split("\n")) {
    const match = /^out_time_us=(\d+)$/.exec(line.trim());
    if (match) micros = Number(match[1]);
  }
  return Number.isFinite(micros) ? Math.round(micros / 1000) : null;
}

// Everything downstream of this file assumes mp3: hub serves blobs as
// `Content-Type: audio/mpeg` and the device's prefetch companion caches
// them at `<sha256>.mp3`. stabbur's authoring UI uploads mp3, but
// hover-translate captures arrive as webm/opus, so "what stabbur stored"
// and "what hub can serve" are not the same format and the gap has to be
// closed here. `format_name` is a comma-joined list of every format the
// demuxer matched ("matroska,webm"), hence the membership test.
//
// Returns `null` when ffprobe can't read the file at all. That is not
// hypothetical: this runs over every blob in the bundle on every publish,
// and a blob ffprobe rejects would otherwise throw straight out of a
// publish that used to succeed — precisely the "one bad blob fails the
// whole publish" outcome D-F1 exists to prevent. Unreadable means nothing
// useful can be done with it (transcoding would fail for the same reason),
// so callers pass it through untouched.
function isMp3(filePath) {
  let out;
  try {
    out = execFileSync(
      "ffprobe",
      ["-v", "error", "-show_entries", "format=format_name", "-of", "csv=p=0", filePath],
      // stderr captured, not inherited: failure here is tolerated, so
      // ffprobe's complaint about an unreadable blob is not an error the
      // operator needs to see once per blob in the publish log.
      { encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] }
    );
  } catch {
    return null;
  }
  return out.trim().split(",").includes("mp3");
}

function transcodeToMp3(srcPath, destPath) {
  // Blobs are stored by hash with no file extension, so ffmpeg can't infer
  // the output container from the filename and has to be told.
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", srcPath, "-f", "mp3", destPath]);
}

// AP3/task 2.1: a clip's integrated loudness in LUFS, or `null` when it
// can't be measured. Uses `execFileSync`'s sibling `spawnSync` rather than
// `execFileSync` itself because the number we need — ffmpeg's ebur128
// summary — is written to stderr, and `execFileSync` only ever returns
// stdout; `spawnSync` is the one primitive in this file that hands back
// both streams.
//
// Filter choice (builder's judgement, design AP3): `ebur128` is ffmpeg's
// standard EBU R128 loudness meter, run with `framelog=quiet` so only the
// final summary is printed (not one line per 100ms frame). It is
// deterministic for a given file — same bytes in, same number out, run
// after run — which is the one hard requirement here: an unstable
// measurement would make a card's resolved audio hash flap between
// publishes and defeat AP1's "publish only on a real change". Many of this
// project's clips are short (well under ebur128's nominal 400ms gating
// block), which makes the *absolute* integrated-loudness number less
// textbook-precise for them than for a full song — but precision against a
// textbook isn't what AP1 or AP3 need. They need the SAME short clip to
// measure the SAME every time, which ebur128 does regardless of length: a
// deterministic filter over an unchanging file cannot produce two different
// answers. No separate gating knob is configured for sub-second clips
// because none is needed for that guarantee; ffmpeg still prints a summary
// line for clips under 400ms (computed from whatever samples it has), and
// that line is what acceptance.md's own manual check reads too ("Measure
// X" means this exact command).
export function measureLoudnessLufs(filePath) {
  const result = spawnSync(
    "ffmpeg",
    ["-nostats", "-i", filePath, "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
    { encoding: "utf8" }
  );
  if (!result || result.error || typeof result.status !== "number") return null;
  const out = result.stderr || "";
  // The summary block looks like:
  //   Integrated loudness:
  //     I:         -23.5 LUFS
  //     Threshold: -33.5 LUFS
  // — the first `I:` line is the integrated figure; `Threshold:` never
  // matches this pattern, so the first match is always the right one.
  const match = /I:\s*(-?\d+(?:\.\d+)?)\s*LUFS/.exec(out);
  if (!match) return null;
  const lufs = parseFloat(match[1]);
  return Number.isFinite(lufs) ? lufs : null;
}

// AP3: pure decision — given a measured loudness (or `null`, unmeasurable)
// and the four-number rule, says whether a clip is lifted and by how much.
// No I/O, so every branch is unit-testable without ffmpeg at all.
//
// `reason` is `null` only when `lifted` is true; otherwise it is one of
// "unmeasurable", "below silence floor", "already in range" — the same
// three strings the Audio page, the run log and the ship-strips drawer all
// read, so there is exactly one place that could disagree with itself.
export function decideLift(loudnessLufs, rule) {
  const r = rule || DEFAULT_LOUDNESS_RULE;
  if (loudnessLufs == null || !Number.isFinite(loudnessLufs)) {
    return { lifted: false, gainDb: 0, reason: "unmeasurable" };
  }
  if (loudnessLufs < r.silenceFloor) {
    // AP3: "no gain is applied... because amplifying it would raise noise
    // rather than speech." Reported, never silently dropped (design.md: "a
    // card too quiet to rescue needs re-recording, and 'skipped' alone
    // would not say so").
    return { lifted: false, gainDb: 0, reason: "below silence floor" };
  }
  if (loudnessLufs >= r.liftFloor) {
    return { lifted: false, gainDb: 0, reason: "already in range" };
  }
  const gainDb = Math.min(r.target - loudnessLufs, r.maxGain);
  return { lifted: true, gainDb, reason: null };
}

// Applies a gain in dB via ffmpeg's `volume` filter. Always mp3 out, same as
// every other derivation in this file — the lift is the third derived copy
// `ensureBlobsPresent` produces alongside the trim and the transcode.
function applyGainDb(srcPath, destPath, gainDb) {
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", srcPath, "-af", `volume=${gainDb}dB`, "-f", "mp3", destPath]);
}

// Puts an mp3 copy of `srcPath` at `destPath`. Copies the bytes verbatim
// when the source is already mp3 — re-encoding an mp3 to mp3 would lose a
// generation for nothing, and keeping it byte-identical keeps the derived
// hash equal to the original's, so an untrimmed mp3 card costs no extra
// blob.
function materializeAsMp3(srcPath, destPath) {
  // `null` (unreadable) copies too — there is nothing better to do with a
  // blob ffprobe can't parse than ship it exactly as it arrived.
  if (isMp3(srcPath) !== false) fs.copyFileSync(srcPath, destPath);
  else transcodeToMp3(srcPath, destPath);
}

// D-F1: trims `srcPath` to `[startMs, endMs]`, clamped to the file's actual
// duration so a stale/out-of-range selection (a clip replaced without
// clearing the selection, or stale metadata) can't fail the whole publish
// over one bad note. If clamping collapses the range to nothing, ships the
// untrimmed original instead of an invalid/empty clip. Either way the
// result is mp3 — including on the bail-out paths, so a non-mp3 source
// can't slip through untranscoded just because its selection was bad.
function trimToRange(srcPath, destPath, [startMs, endMs]) {
  // A selection that isn't two real numbers can't be clamped into one —
  // `Math.min`/`Math.max` propagate NaN silently and every comparison
  // against it is false, so an unusable selection would sail past the
  // collapse check below and reach ffmpeg as a literal `-ss NaN`. Reject
  // it up front and ship the original, as with any other bad selection.
  if (!Number.isFinite(startMs) || !Number.isFinite(endMs)) {
    materializeAsMp3(srcPath, destPath);
    return;
  }
  const durationMs = probeDurationMs(srcPath);
  // Unknown duration (`null`) means there's nothing to clamp *against* —
  // clamping to it would poison the arithmetic the same way. Pass the
  // selection through untouched instead: ffmpeg stops at end-of-stream on
  // its own, so an over-long range yields a short clip rather than an
  // error. Only the stale-selection guard is lost, and just for blobs
  // whose length nothing can cheaply establish.
  const limitMs = durationMs ?? Infinity;
  const clampedStart = Math.max(0, Math.min(startMs, limitMs));
  const clampedEnd = Math.max(clampedStart, Math.min(endMs, limitMs));
  if (clampedEnd <= clampedStart) {
    materializeAsMp3(srcPath, destPath);
    return;
  }
  // AP6: a blob whose duration couldn't be probed (`durationMs === null`,
  // the guard above) may be unreadable outright, not merely undeclared —
  // and the trim itself was, until this change, the one remaining
  // execFileSync in this function with no fallback: a corrupt blob that
  // also carried a real selection reached THIS call and threw, failing the
  // whole publish exactly as the untried probe once did. Same bail-out as
  // every other bad-input path in this function: ship the original rather
  // than let one note's bad audio take the run down.
  try {
    execFileSync("ffmpeg", [
      "-y",
      "-loglevel",
      "error",
      "-i",
      srcPath,
      "-ss",
      String(clampedStart / 1000),
      "-to",
      String(clampedEnd / 1000),
      // Extensionless output path — ffmpeg has to be told the container.
      "-f",
      "mp3",
      destPath,
    ]);
  } catch {
    materializeAsMp3(srcPath, destPath);
  }
}

// hub keeps its own per-build audio snapshot (D45) so studying never depends
// on stabbur being reachable. `cardAudio` is `{cardId: sha256}` — every card
// in the bundle, not just this run's new ones, since the whole bundle ships
// together. `stabburBaseUrl`/`dataDir` mirror `tool/src/otaPublish.js`'s own
// `/blob/<sha256>` convention (02-services.md).
//
// `selMsByCardId` (`{cardId: [startMs, endMs]}`, D-F1) trims a card's audio
// to its note's `audio_sel_ms` selection — only ever populated for cards
// whose note is present in *this* pull (a tombstoned note's selection isn't
// known any more, so its card keeps whatever hash it last had, same
// permanence rule as its content). The trimmed result is a *derived* hash
// living only in hub's own blob cache here — the original stays exactly
// where D45 says it should, in stabbur's canonical store, untouched by this
// (this function only ever reads it).
//
// Independently of any selection, a blob that isn't already mp3 is
// transcoded to mp3 — hub serves every blob as `audio/mpeg` and the device
// caches it as `<sha256>.mp3`, so a hover-translate webm/opus capture would
// otherwise reach the device as webm bytes wearing an mp3 name. This is the
// one place that knows both where blobs come from and what hub promises
// about them, so it's where the two are reconciled; same derived-hash
// treatment as a trim.
//
// AP3: `rule` (the four-number loudness rule, `loudnessRule.js`'s shape) is
// consulted AFTER the trim/transcode step below, never before — design.md's
// ordering argument is load-bearing: measuring the untrimmed original would
// describe audio the card does not contain. A lift always re-derives from
// that trimmed/transcoded "pre-lift" file, never from a previously-lifted
// copy (AP-18) — there is nothing in this function that reads a card's OWN
// prior lifted output back in as a source, so repeated publishes cannot
// compound gain by construction.
//
// Returns `{finalCardAudio, audioOutcomes}`. `finalCardAudio` is
// `{cardId: finalSha256}` — the derived (and, where the rule applies, lifted)
// hash wherever anything happened, the original hash otherwise — for the
// caller to hand to `writeAudioManifest`. `audioOutcomes` is
// `{cardId: {loudnessBefore, gainDb, loudnessAfter, lifted, reason}}` — the
// one measurement each card got, shared verbatim by the pipeline's skip
// decision, the run log, the ship strips drawer and the Audio page, so none
// of them can report a different number for the same publish.
export async function ensureBlobsPresent(
  cardAudio,
  { stabburBaseUrl, internalToken, dataDir, selMsByCardId = {}, rule = DEFAULT_LOUDNESS_RULE, loudnessCache = null, onProgress = null } = {}
) {
  // Permanent sha256 -> LUFS cache (design D2): a content-addressed blob's
  // loudness cannot change, so each blob is measured once, ever. A failed
  // measurement is NOT cached, so a transient ffmpeg failure is retried.
  // `loudnessCache` is `{get(sha) -> number|null, put(sha, lufs)}` (async);
  // without one every measurement shells out, exactly as before.
  const cacheStats = { hits: 0, fresh: 0 };
  const measure = async (sha, filePath) => {
    if (loudnessCache) {
      let cached = null;
      try {
        cached = await loudnessCache.get(sha);
      } catch {
        cached = null; // a cache outage degrades to measuring, never to failing
      }
      if (cached != null) {
        cacheStats.hits += 1;
        return cached;
      }
    }
    let lufs = null;
    try {
      lufs = measureLoudnessLufs(filePath);
    } catch {
      lufs = null;
    }
    if (lufs != null) {
      cacheStats.fresh += 1;
      if (loudnessCache) {
        try {
          await loudnessCache.put(sha, lufs);
        } catch {
          /* cache write failure is never fatal */
        }
      }
    }
    return lufs;
  };
  const progress = (info) => {
    if (onProgress) onProgress(info);
  };
  const blobDir = path.join(dataDir, "blob");
  fs.mkdirSync(blobDir, { recursive: true });

  const uniqueShas = [...new Set(Object.values(cardAudio))];
  let fetched = 0;
  for (const sha256 of uniqueShas) {
    const dest = path.join(blobDir, sha256);
    if (fs.existsSync(dest)) continue;
    progress({ phase: "fetch", done: fetched, total: uniqueShas.length });

    // Bounded (fetchWithTimeout.js). Blobs are megabytes and this runs in the
    // nightly pipeline rather than a page render, so the bound is BLOB_MS,
    // not JSON_MS — long, but finite. A paused stabbur used to hang this
    // loop forever with no log line and a healthy container.
    //
    // D159 deleted stabbur's own `/blob/<sha256>` carve-out — every route
    // needs the shared bearer now, this one included. Unauthenticated here
    // 401ed starting with the first run after that cutover (job #65).
    if (!internalToken) throw new Error("ensureBlobsPresent requires internalToken (D159 — /blob/ is no longer exempt)");
    const res = await fetchWithTimeout(new URL(`/blob/${sha256}`, stabburBaseUrl), {
      timeoutMs: BLOB_MS,
      label: `stabbur /blob/${sha256}`,
      headers: { Authorization: `Bearer ${internalToken}` },
    });
    if (!res.ok) {
      throw new Error(`could not fetch blob ${sha256} from stabbur: ${res.status} ${res.statusText}`);
    }
    const bytes = Buffer.from(await res.arrayBuffer());
    const actualSha = crypto.createHash("sha256").update(bytes).digest("hex");
    if (actualSha !== sha256) {
      throw new Error(`blob ${sha256} hash mismatch after download (got ${actualSha}) — refusing to snapshot it`);
    }
    const tmp = `${dest}.tmp`;
    fs.writeFileSync(tmp, bytes);
    fs.renameSync(tmp, dest);
    fetched += 1;
  }

  // One ffprobe per *blob*, not per card — cards routinely share a blob
  // (the same word recorded once, reused across a deck's cards), and this
  // runs over the whole bundle on every publish, not just the new cards.
  const mp3BySha = new Map();
  const mp3Memo = new Map(); // sha -> true|false, preloaded below
  const blobIsMp3 = (sha256, filePath) => {
    if (!mp3BySha.has(sha256)) {
      const memo = mp3Memo.get(sha256);
      mp3BySha.set(sha256, memo !== undefined ? memo : isMp3(filePath));
      // Only a definite answer is memoised — `null` (unreadable) is retried.
      if (memo === undefined && mp3BySha.get(sha256) !== null) newMp3Facts.set(sha256, mp3BySha.get(sha256));
    }
    return mp3BySha.get(sha256);
  };
  const newMp3Facts = new Map();
  if (loudnessCache?.getMemo) {
    for (const sha of new Set(Object.values(cardAudio))) {
      try {
        const v = await loudnessCache.getMemo("mp3", sha);
        if (v === "true" || v === "false") mp3Memo.set(sha, v === "true");
      } catch { /* a memo outage degrades to probing */ }
    }
  }

  // AP3: loudness is measured and decided per *pre-lift file*, not per card
  // — two cards sharing a blob with the same selection get the same
  // decision for free, same batching discipline as `blobIsMp3` above. Keyed
  // on the pre-lift file's own sha256 (not the original's), since that's
  // the bytes being measured.
  const liftDecisionByPreLiftSha = new Map();

  const finalCardAudio = {};
  const audioOutcomes = {};
  const totalCards = Object.keys(cardAudio).length;
  let doneCards = 0;
  for (const [cardId, originalSha] of Object.entries(cardAudio)) {
    // `done` counts cards already FINISHED, so it is never ahead of the work.
    progress({ phase: "measure", done: doneCards, total: totalCards, cardId });
    doneCards += 1;
    const selMs = selMsByCardId[cardId];
    const originalPath = path.join(blobDir, originalSha);

    // Step 1: trim/transcode, exactly as before this change — this is the
    // "pre-lift" file, the actual bytes a card would ship absent AP3.
    let preLiftSha = originalSha;
    let preLiftPath = originalPath;
    // An mp3 with nothing to trim needs no derived copy at all — don't
    // rewrite it, don't re-hash it. `null` (ffprobe can't read it) takes
    // this path too: unreadable blobs are measured (and, if that also
    // fails, shipped) untouched rather than failing the publish, exactly as
    // they did before normalizing existed.
    if (selMs || blobIsMp3(originalSha, originalPath) === false) {
      const tmp = path.join(blobDir, `${originalSha}.derived.tmp`);
      if (selMs) trimToRange(originalPath, tmp, selMs);
      else transcodeToMp3(originalPath, tmp);
      preLiftSha = sha256OfFile(tmp);
      const dest = path.join(blobDir, preLiftSha);
      if (fs.existsSync(dest)) {
        fs.rmSync(tmp);
      } else {
        fs.renameSync(tmp, dest);
      }
      preLiftPath = dest;
    }

    // Step 2 (AP3): measure the pre-lift bytes and decide. A measurement or
    // lift failure must leave the clip unlifted and let the run continue
    // (task 2.5, D-F1) — `measureLoudnessLufs`/`applyGainDb` never throw out
    // of this loop uncaught.
    if (!liftDecisionByPreLiftSha.has(preLiftSha)) {
      const loudnessLufs = await measure(preLiftSha, preLiftPath);
      liftDecisionByPreLiftSha.set(preLiftSha, { loudnessLufs, decision: decideLift(loudnessLufs, rule) });
    }
    const { loudnessLufs, decision } = liftDecisionByPreLiftSha.get(preLiftSha);

    if (!decision.lifted) {
      finalCardAudio[cardId] = preLiftSha;
      audioOutcomes[cardId] = {
        loudnessBefore: loudnessLufs,
        gainDb: 0,
        loudnessAfter: loudnessLufs,
        lifted: false,
        reason: decision.reason,
      };
      continue;
    }

    // Step 3: lift. Always derived from the pre-lift file computed just
    // above — never from a card's own previous lifted output — so a rerun
    // with the same rule reaches the same gain from the same source and
    // produces the identical hash (AP-18), and a rerun after the rule
    // changes re-derives cleanly rather than stacking a second gain on top
    // of the first.
    const gainCents = Math.round(decision.gainDb * 100);
    const liftedTmpName = `${preLiftSha}.lift-${gainCents}.tmp`;
    const liftedTmp = path.join(blobDir, liftedTmpName);
    let liftedSha = null;
    // Memoised: the same pre-lift bytes at the same gain always produce the
    // same lifted file, so when we have already made it (and it is still on
    // disk) there is nothing to re-derive.
    if (loudnessCache?.getMemo) {
      try {
        const memo = await loudnessCache.getMemo("lift", `${preLiftSha}:${gainCents}`);
        if (memo && fs.existsSync(path.join(blobDir, memo))) liftedSha = memo;
      } catch { /* degrade to deriving */ }
    }
    if (!liftedSha) {
      try {
        applyGainDb(preLiftPath, liftedTmp, decision.gainDb);
        liftedSha = sha256OfFile(liftedTmp);
        if (loudnessCache?.putMemo) {
          try { await loudnessCache.putMemo("lift", `${preLiftSha}:${gainCents}`, liftedSha); } catch { /* never fatal */ }
        }
      } catch {
        liftedSha = null;
      }
    }
    if (!liftedSha) {
      // The lift itself failed (ffmpeg choked on otherwise-measurable
      // audio) — ship the pre-lift bytes rather than fail the publish.
      fs.rmSync(liftedTmp, { force: true });
      finalCardAudio[cardId] = preLiftSha;
      audioOutcomes[cardId] = {
        loudnessBefore: loudnessLufs,
        gainDb: 0,
        loudnessAfter: loudnessLufs,
        lifted: false,
        reason: "lift failed",
      };
      continue;
    }
    const liftedDest = path.join(blobDir, liftedSha);
    if (fs.existsSync(liftedDest)) {
      fs.rmSync(liftedTmp, { force: true });
    } else {
      fs.renameSync(liftedTmp, liftedDest);
    }
    // The achieved result, not the arithmetic target: ffmpeg's `volume`
    // filter is applied in the linear domain and real files don't always
    // land exactly on `loudnessBefore + gainDb` to the first decimal. A
    // failed re-measurement (shouldn't happen for a file this function just
    // wrote) falls back to the arithmetic figure rather than reporting
    // nothing.
    const loudnessAfter = await measure(liftedSha, liftedDest);
    finalCardAudio[cardId] = liftedSha;
    audioOutcomes[cardId] = {
      loudnessBefore: loudnessLufs,
      gainDb: decision.gainDb,
      loudnessAfter: loudnessAfter ?? loudnessLufs + decision.gainDb,
      lifted: true,
      reason: null,
    };
  }
  if (loudnessCache?.putMemo) {
    for (const [sha, isMp3Fact] of newMp3Facts) {
      try { await loudnessCache.putMemo("mp3", sha, String(isMp3Fact)); } catch { /* never fatal */ }
    }
  }
  progress({ phase: "measure", done: totalCards, total: totalCards, cardId: null });
  return { finalCardAudio, audioOutcomes, cacheStats };
}

export function writeAudioManifest(cardAudio, { dataDir, buildId }) {
  const dir = path.join(dataDir, "ota", buildId);
  fs.mkdirSync(dir, { recursive: true });
  const manifestPath = path.join(dir, "audio.json");
  const tmp = `${manifestPath}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(cardAudio, null, 2) + "\n");
  fs.renameSync(tmp, manifestPath);
  return manifestPath;
}

// D-P1 (audio-cache-prefetch): a second, unauthenticated copy of the same
// manifest `writeAudioManifest` writes to the token-gated `/ota/<buildId>/
// audio.json` — the prefetcher companion has no way to read the OTA bearer
// token back (nothing on the JS side ever has), so it fetches this plain
// copy instead. Same "the content isn't sensitive, the buildId that
// selects it already is baked into the bundle in plaintext" reasoning
// `/blob/*` already relies on. Content is identical; only the path/auth
// requirement differs.
export function writePublicAudioManifest(cardAudio, { dataDir, buildId }) {
  const dir = path.join(dataDir, "audio-manifest");
  fs.mkdirSync(dir, { recursive: true });
  const manifestPath = path.join(dir, `${buildId}.json`);
  const tmp = `${manifestPath}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(cardAudio, null, 2) + "\n");
  fs.renameSync(tmp, manifestPath);
  return manifestPath;
}

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execFileSync } from "node:child_process";
import { decideLift, ensureBlobsPresent, DEFAULT_LOUDNESS_RULE } from "../src/audioSnapshot.js";
import { startFakeStabbur, shaOf } from "./helpers/fakeStabbur.js";

function ffmpegAvailable() {
  try {
    execFileSync("ffmpeg", ["-version"], { stdio: "ignore" });
    execFileSync("ffprobe", ["-version"], { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

// AP3/task 2.6: `decideLift` is pure — every rule branch, no ffmpeg needed.
test("decideLift: each rule branch (design.md AP3)", async (t) => {
  const rule = { liftFloor: -24, target: -19, maxGain: 12, silenceFloor: -40 };

  await t.test("below the floor and above the silence floor: lifted toward the target", () => {
    const d = decideLift(-26.6, rule);
    assert.equal(d.lifted, true);
    assert.equal(d.reason, null);
    assert.ok(Math.abs(d.gainDb - 7.6) < 0.001, `expected ~+7.6dB, got ${d.gainDb}`);
  });

  await t.test("already in range (at or above the floor): no gain, not lifted", () => {
    const d = decideLift(-13.8, rule);
    assert.equal(d.lifted, false);
    assert.equal(d.gainDb, 0);
    assert.equal(d.reason, "already in range");
  });

  await t.test("exactly at the floor counts as already in range", () => {
    const d = decideLift(-24, rule);
    assert.equal(d.lifted, false);
    assert.equal(d.reason, "already in range");
  });

  await t.test("below the silence floor: no gain, reported as too quiet rather than silently skipped", () => {
    const d = decideLift(-48.1, rule);
    assert.equal(d.lifted, false);
    assert.equal(d.gainDb, 0);
    assert.equal(d.reason, "below silence floor");
  });

  await t.test("the gain cap holds when the target would require more than max gain", () => {
    // -26.6 to -19 would be +7.6dB, within the +3dB cap it is not — capped.
    const d = decideLift(-26.6, { ...rule, maxGain: 3 });
    assert.equal(d.lifted, true);
    assert.equal(d.gainDb, 3);
  });

  await t.test("unmeasurable (null loudness): not lifted, reported as such", () => {
    const d = decideLift(null, rule);
    assert.equal(d.lifted, false);
    assert.equal(d.gainDb, 0);
    assert.equal(d.reason, "unmeasurable");
  });

  await t.test("a missing rule falls back to the documented defaults", () => {
    const d = decideLift(-30, undefined);
    assert.equal(d.lifted, true);
    assert.ok(Math.abs(d.gainDb - (DEFAULT_LOUDNESS_RULE.target - -30)) < 0.001);
  });
});

const describe = ffmpegAvailable() ? test : test.skip;

// AP3/task 2.3/2.6: the lift wired into `ensureBlobsPresent`, over real
// ffmpeg-generated clips.
describe("ensureBlobsPresent: AP3 the loudness lift", async (t) => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "mjolnir-loudness-"));

  // A full-scale 440Hz sine integrates to about -22.2 LUFS under ebur128's
  // K-weighting (not 0 and not the naive RMS figure) — every attenuation
  // below is picked against that measured baseline, not against dBFS
  // arithmetic, so these fixtures land where the comments say regardless of
  // ffmpeg version drift.

  // A quiet clip: attenuated to land between the default -24 floor and the
  // -40 silence floor.
  const quietPath = path.join(tmpDir, "quiet.mp3");
  execFileSync("ffmpeg", [
    "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
    "-af", "volume=-8dB", quietPath,
  ]);
  const quietBytes = fs.readFileSync(quietPath);
  const quietSha = shaOf(quietBytes);

  // A loud clip: full-scale, left alone — already above -24.
  const loudPath = path.join(tmpDir, "loud.mp3");
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", loudPath]);
  const loudBytes = fs.readFileSync(loudPath);
  const loudSha = shaOf(loudBytes);

  // A near-silent clip: deep enough to sit below the -40 silence floor.
  const silentPath = path.join(tmpDir, "silent.mp3");
  execFileSync("ffmpeg", [
    "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
    "-af", "volume=-25dB", silentPath,
  ]);
  const silentBytes = fs.readFileSync(silentPath);
  const silentSha = shaOf(silentBytes);

  const fake = startFakeStabbur({ blobs: {} });
  fake.addBlob(quietSha, quietBytes);
  fake.addBlob(loudSha, loudBytes);
  fake.addBlob(silentSha, silentBytes);
  const stabburBaseUrl = await fake.listen();
  const dataDir = path.join(tmpDir, "data");
  const rule = { liftFloor: -24, target: -19, maxGain: 12, silenceFloor: -40 };

  let quietResult, loudResult, silentResult;

  await t.test("a clip below the floor is lifted toward the target, under its own new hash", async () => {
    const { finalCardAudio, audioOutcomes } = await ensureBlobsPresent(
      { CARDQUIET: quietSha },
      { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule }
    );
    quietResult = { finalCardAudio, audioOutcomes };
    assert.notEqual(finalCardAudio.CARDQUIET, quietSha, "a lifted clip gets a new hash");
    assert.equal(audioOutcomes.CARDQUIET.lifted, true);
    assert.ok(audioOutcomes.CARDQUIET.loudnessBefore < rule.liftFloor);
    assert.ok(
      Math.abs(audioOutcomes.CARDQUIET.loudnessAfter - rule.target) < 1.0,
      `expected ~${rule.target} LUFS, got ${audioOutcomes.CARDQUIET.loudnessAfter}`
    );
  });

  await t.test("the source blob on disk is untouched by the lift (D45)", () => {
    assert.deepEqual(fs.readFileSync(path.join(dataDir, "blob", quietSha)), quietBytes);
  });

  await t.test("a clip already in range ships unlifted, same hash as plain transcode/trim would give", async () => {
    const { finalCardAudio, audioOutcomes } = await ensureBlobsPresent(
      { CARDLOUD: loudSha },
      { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule }
    );
    loudResult = { finalCardAudio, audioOutcomes };
    assert.equal(finalCardAudio.CARDLOUD, loudSha, "nothing to trim/transcode and not lifted — identical to the original");
    assert.equal(audioOutcomes.CARDLOUD.lifted, false);
    assert.equal(audioOutcomes.CARDLOUD.reason, "already in range");
  });

  await t.test("a clip below the silence floor is left alone and reported as too quiet, not silently skipped", async () => {
    const { finalCardAudio, audioOutcomes } = await ensureBlobsPresent(
      { CARDSILENT: silentSha },
      { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule }
    );
    silentResult = { finalCardAudio, audioOutcomes };
    assert.equal(finalCardAudio.CARDSILENT, silentSha);
    assert.equal(audioOutcomes.CARDSILENT.lifted, false);
    assert.equal(audioOutcomes.CARDSILENT.reason, "below silence floor");
  });

  await t.test("the gain cap holds end-to-end: a tighter max gain yields a smaller lift, not the full target", async () => {
    const { audioOutcomes } = await ensureBlobsPresent(
      { CARDCAPPED: quietSha },
      { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule: { ...rule, maxGain: 3 } }
    );
    assert.equal(audioOutcomes.CARDCAPPED.gainDb, 3);
    assert.ok(audioOutcomes.CARDCAPPED.loudnessAfter < rule.target - 1, "capped result must fall well short of the target");
  });

  await t.test("AP-18: republishing the same clip under the same rule re-derives the identical hash, not a compounded one", async () => {
    const { finalCardAudio: again } = await ensureBlobsPresent(
      { CARDQUIET2: quietSha },
      { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule }
    );
    assert.equal(again.CARDQUIET2, quietResult.finalCardAudio.CARDQUIET, "same source + same rule = same lifted hash, every time");
  });

  await t.test("a trimmed selection is measured and lifted against the TRIMMED range, not the whole clip", async () => {
    // Build a clip whose first second is loud and whose second second is
    // quiet, so trimming to the second half must be measured and lifted
    // independently of the (louder) whole-file loudness.
    const mixedPath = path.join(tmpDir, "mixed.mp3");
    execFileSync("ffmpeg", [
      "-y", "-loglevel", "error",
      "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
      // Loud for the first second, quiet for the second — so measuring the
      // whole file and measuring the trimmed second half must disagree.
      "-af", "volume=enable='gte(t,1)':volume=-14dB",
      mixedPath,
    ]);
    const mixedBytes = fs.readFileSync(mixedPath);
    const mixedSha = shaOf(mixedBytes);
    fake.addBlob(mixedSha, mixedBytes);

    const { audioOutcomes } = await ensureBlobsPresent(
      {
        CARDMIXEDWHOLE: mixedSha,
        CARDMIXEDTRIM: mixedSha,
      },
      {
        stabburBaseUrl,
        internalToken: fake.authToken,
        dataDir,
        rule,
        selMsByCardId: { CARDMIXEDTRIM: [1000, 2000] },
      }
    );
    assert.equal(audioOutcomes.CARDMIXEDWHOLE.lifted, false, "the whole clip, blended, must NOT read as needing a lift");
    assert.equal(audioOutcomes.CARDMIXEDTRIM.lifted, true, "the trimmed (quiet) half must be what gets measured and lifted");
  });

  t.after(async () => {
    await fake.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
  });
});

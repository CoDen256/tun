#!/usr/bin/env node
// DEV-ONLY. Never run against the live stack — it refuses without
// BUILDER_DEV_SEED=1, the same marker convention stabbur's dev seed script
// uses (set only where a per-project `compose.override.yaml`/dev runner sets
// it; the root stack never does).
//
// Seeds a throwaway corpus for exercising the Audio page
// (builder-audio-log-and-projector-refine): N cards with real ffmpeg-made
// clips, so the first ("cold") measure pass takes several seconds — and a mix
// of: quiet clips (below the lift floor), in-range clips, and near-silent
// clips (below the silence floor), plus a few cards whose clip a "previous
// publish" already lifted (so ▶ original is audibly quieter than ▶ after, with
// an EMPTY change log, exactly the state the operator is in).
//
//   BUILDER_DEV_SEED=1 DATABASE_URL=… DATA_DIR=… node dev/seed-audio.js [--cards 150]
//
// Idempotent: re-running wipes only the card rows it created (`dev-note-*`)
// and the loudness cache + lift log, so "cold" can be repeated.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import { getPool, closePool } from "../src/db.js";
import { ensureBlobsPresent } from "../src/audioSnapshot.js";
import { recordPublishedAudio } from "../src/mint.js";
import { getLoudnessRule } from "../src/loudnessRule.js";

if (process.env.BUILDER_DEV_SEED !== "1") {
  console.error("refusing to run: BUILDER_DEV_SEED=1 is the dev-only marker, and it is not set. This script must never run against the live stack.");
  process.exit(2);
}
const argIdx = process.argv.indexOf("--cards");
const N = argIdx > 0 ? Number(process.argv[argIdx + 1]) : 150;
const dataDir = process.env.DATA_DIR || "../data";
const blobDir = path.join(dataDir, "blob");
fs.mkdirSync(blobDir, { recursive: true });

const pool = getPool();
await pool.query("INSERT INTO decks (code, title, category, description, managed_by_hub) VALUES ('C30', 'Lexic', 'C', 'dev seed', TRUE) ON CONFLICT DO NOTHING");
await pool.query("DELETE FROM card_content WHERE card_id IN (SELECT id FROM card_slots WHERE note_id LIKE 'dev-note-%')");
await pool.query("DELETE FROM minted_notes WHERE note_id LIKE 'dev-note-%'");
await pool.query("DELETE FROM card_slots WHERE note_id LIKE 'dev-note-%'");
await pool.query("TRUNCATE audio_loudness_cache, audio_lift_log, audio_derivation_memo");
// manual schedule: a dev stack must not publish on its own at 02:00
await pool.query(`INSERT INTO builder_config (key, value) VALUES ('schedule', '{"kind":"manual"}') ON CONFLICT (key) DO UPDATE SET value = '{"kind":"manual"}'`);

const words = ["å vaske opp", "et skrik i natten", "en utfordring", "å rydde rommet", "på torsdag ettermiddag", "ta det med ro", "en frokostblanding", "hygge", "å rekke bussen", "kalv"];
// volume (dB, relative to a full-scale sine ~ -22 LUFS) by kind: quiet -4..-17
// (≈ -26..-39 LUFS, lifted), loud 0 (in range), silent -25 (≈ -47, below the floor)
const kindOf = (i) => (i % 10 === 9 ? "silent" : i % 5 === 4 ? "loud" : "quiet");
const cardAudio = {};
const kinds = { quiet: 0, loud: 0, silent: 0 };
for (let i = 1; i <= N; i++) {
  const kind = kindOf(i - 1);
  kinds[kind] += 1;
  const volume = kind === "silent" ? -25 : kind === "loud" ? 0 : -(4 + ((i * 7) % 14));
  const tmp = path.join(blobDir, `dev-seed-${i}.tmp.mp3`);
  // a distinct frequency + duration per card ⇒ a distinct sha256 per card
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-i", `sine=frequency=${300 + i * 3}:duration=${3 + (i % 4)}`, "-af", `volume=${volume}dB`, tmp]);
  const bytes = fs.readFileSync(tmp);
  const sha = crypto.createHash("sha256").update(bytes).digest("hex");
  fs.renameSync(tmp, path.join(blobDir, sha));
  const id = `C30${String(i).padStart(3, "0")}`;
  const noteId = `dev-note-${i}`;
  await pool.query("INSERT INTO card_slots (id, deck_code, card_no, note_id, audio_sha256) VALUES ($1, 'C30', $2, $3, $4)", [id, i, noteId, sha]);
  await pool.query("INSERT INTO minted_notes (note_id, card_slot_id) VALUES ($1, $2)", [noteId, id]);
  const word = `${words[i % words.length]} ${i}`;
  await pool.query("INSERT INTO card_content (card_id, n, e, x, a) VALUES ($1, $2, '', '', 'N')", [id, `<div class="center">${word}</div>`]);
  cardAudio[id] = sha;
}

// Three quiet cards that a "previous publish" already lifted — recorded the
// way a publish records them, but WITHOUT a lift-log row (the log did not
// exist yet). ▶ original must still play the untouched source.
const rule = await getLoudnessRule(pool);
const prior = {};
for (const id of Object.keys(cardAudio).filter((_, i) => kindOf(i) === "quiet").slice(0, 3)) prior[id] = cardAudio[id];
const { finalCardAudio, audioOutcomes } = await ensureBlobsPresent(prior, { stabburBaseUrl: "http://unused.invalid", internalToken: "unused", dataDir, rule });
for (const id of Object.keys(prior)) {
  await recordPublishedAudio(pool, id, { sha256: finalCardAudio[id], outcome: audioOutcomes[id], buildId: "b-dev-prior" });
}
await pool.query("TRUNCATE audio_loudness_cache, audio_derivation_memo"); // so the first Measure is genuinely cold

// So "Apply" / "Publish now" work in dev: seed the same tiny fixture logic
// bundle the test suite builds on as the ACTIVE logic bundle — only when no
// logic bundle exists yet (never replaces a real one).
{
  const { rows } = await pool.query("SELECT count(*)::int AS n FROM logic_bundles");
  if (rows[0].n === 0) {
    const { runExplode } = await import("../../src/commands/explode.js");
    const { buildFixtureBundleSource } = await import("../../test/fixtures/deckCardFixture.js");
    const { seedActiveLogicBundle } = await import("../test/helpers/logicBundleFixture.js");
    const bundlePath = path.join(dataDir, "dev-fixture-logic-bundle.js");
    fs.writeFileSync(bundlePath, "var __BUNDLE_START_TIME__=1;\n" + buildFixtureBundleSource());
    runExplode(bundlePath);
    await seedActiveLogicBundle(pool, bundlePath, { label: "dev fixture" });
    console.log("seeded a DEV fixture logic bundle as the active one (publishing works; the output is not a real APK bundle)");
  }
}
console.log(`seeded ${N} cards C30001..C30${String(N).padStart(3, "0")}: ${kinds.quiet} quiet, ${kinds.loud} in range, ${kinds.silent} silent; ${Object.keys(prior).length} already lifted by a "previous publish" (${Object.keys(prior).join(", ")}). Loudness cache and lift log are empty.`);
await closePool();

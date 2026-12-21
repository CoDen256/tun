// builder-audio-log-and-projector-refine: the loudness measurement cache, the
// measure pass's progress reporting and "original" hash, and the append-only
// audio change log. Real ffmpeg-generated clips, real Postgres.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execFileSync } from "node:child_process";
import { migrate } from "../../hub/src/migrate.js";
import { getPool, closePool } from "../src/db.js";
import { DECK_ALLOCATION } from "../../hub/src/decks.js";
import http from "node:http";
import { runPublish } from "../src/pipeline.js";
import { createServer } from "../src/server.js";
import { ensureBlobsPresent } from "../src/audioSnapshot.js";
import { makeLoudnessCache, readLiftLog } from "../src/audioLog.js";
import { appendLiftLog } from "../src/mint.js";
import { setLoudnessRule } from "../src/loudnessRule.js";
import { measureExistingCards } from "../src/audioRetrospective.js";
import { runExplode } from "../../src/commands/explode.js";
import { buildFixtureBundleSource } from "../../test/fixtures/deckCardFixture.js";
import { startFakeStabbur, shaOf } from "./helpers/fakeStabbur.js";
import { seedActiveLogicBundle } from "./helpers/logicBundleFixture.js";

function ffmpegAvailable() {
  try {
    execFileSync("ffmpeg", ["-version"], { stdio: "ignore" });
    execFileSync("ffprobe", ["-version"], { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}
const describe = process.env.DATABASE_URL && ffmpegAvailable() ? test : test.skip;

function wordNote(id, audioBytes, overrides = {}) {
  return {
    id, created_at: "2026-10-01T00:00:00.000Z", capture_id: null, type: "word", source_lang: "no",
    text: `word-${id}`, translations: [], transcription: "", pos: "substantiv", headword: `word-${id}`,
    inflections: {}, senses: [{ definition: { nb: [`def-${id}`] }, examples: [] }], unsorted_examples: [], variants: [],
    audio_blob: shaOf(audioBytes), audio_sel_ms: null, grammar_rule_id: null, status: "ready", ...overrides,
  };
}

describe("audio: loudness cache, measure progress, and the append-only lift log", async (t) => {
  const pool = getPool();
  await migrate();
  await pool.query(
    "TRUNCATE card_slots, publications, build_jobs, minted_notes, decks, pending_occurrences, occurrence_shipments, job_logs, logic_bundles, card_content, builder_config, audio_loudness_cache, audio_lift_log, audio_derivation_memo CASCADE"
  );
  for (const { code, title, description } of DECK_ALLOCATION) {
    await pool.query("INSERT INTO decks (code, title, category, description, managed_by_hub) VALUES ($1, $2, $3, $4, TRUE)", [
      code, title, code[0], description || "",
    ]);
  }
  process.env.ALLOW_NO_COMPANION = "1";
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "mjolnir-builder-audiolog-"));
  const clip = (name, volume, seconds = 2) => {
    const p = path.join(tmpDir, `${name}.mp3`);
    execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-i", `sine=frequency=440:duration=${seconds}`, "-af", `volume=${volume}`, p]);
    return fs.readFileSync(p);
  };
  const quiet = clip("quiet", "-8dB"); // ~-30 LUFS: below the -24 floor, above the -40 silence floor
  const loud = clip("loud", "0dB"); // ~-22 LUFS: in range
  const silent = clip("silent", "-25dB"); // below the silence floor
  const garbage = Buffer.from("this is not audio at all");

  const fake = startFakeStabbur();
  const stabburBaseUrl = await fake.listen();
  for (const b of [quiet, loud, silent, garbage]) fake.addBlob(shaOf(b), b);
  const dataDir = path.join(tmpDir, "data");
  const config = { stabburBaseUrl, internalToken: fake.authToken, sourceLang: "no", dataDir, publicBase: "https://tun.example.test" };
  const rule = { liftFloor: -24, target: -19, maxGain: 12, silenceFloor: -40 };

  t.after(async () => {
    await fake.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
    await closePool();
  });

  const cache = makeLoudnessCache(pool);
  const cards = { CQ: shaOf(quiet), CL: shaOf(loud), CS: shaOf(silent), CG: shaOf(garbage) };

  await t.test("4.5: a blob is measured once, ever — the second pass is all cache hits", async () => {
    const first = await ensureBlobsPresent(cards, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule, loudnessCache: cache });
    // quiet is lifted, so its lifted copy is re-measured too: 3 pre-lift measurements + 1 post-lift; garbage is unmeasurable.
    assert.equal(first.cacheStats.hits, 0);
    assert.equal(first.cacheStats.fresh, 4);
    const second = await ensureBlobsPresent(cards, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule, loudnessCache: cache });
    assert.equal(second.cacheStats.fresh, 0, "no ffmpeg measurement the second time");
    assert.equal(second.cacheStats.hits, 4);
    assert.deepEqual(second.finalCardAudio, first.finalCardAudio, "the same decisions come out of cached measurements");
  });

  await t.test("a second pass derives nothing: the lifted copy and the mp3 probe come from the memo", async () => {
    const { rows } = await pool.query("SELECT kind, count(*)::int AS n FROM audio_derivation_memo GROUP BY kind ORDER BY kind");
    assert.deepEqual(rows, [{ kind: "lift", n: 1 }, { kind: "mp3", n: 3 }], "one lifted clip, three readable blobs (the garbage blob is never memoised)");
    const first = await ensureBlobsPresent({ CQ: cards.CQ }, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule, loudnessCache: cache });
    const liftedSha = first.finalCardAudio.CQ;
    const again = await ensureBlobsPresent({ CQ: cards.CQ }, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule, loudnessCache: cache });
    assert.equal(again.finalCardAudio.CQ, liftedSha);
    assert.equal(again.cacheStats.fresh, 0);
  });

  await t.test("4.3 / AU-08: an unmeasurable blob is reported as such and never cached as a value", async () => {
    const { rows } = await pool.query("SELECT 1 FROM audio_loudness_cache WHERE sha256 = $1", [cards.CG]);
    assert.equal(rows.length, 0);
    const { audioOutcomes } = await ensureBlobsPresent({ CG: cards.CG }, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule, loudnessCache: cache });
    assert.equal(audioOutcomes.CG.reason, "unmeasurable");
  });

  await t.test("4.5 / AU-07: changing the rule keeps every measurement and changes the decision", async () => {
    const before = (await pool.query("SELECT count(*)::int AS n FROM audio_loudness_cache")).rows[0].n;
    const other = { ...rule, liftFloor: -10 }; // now the loud clip is below the floor too
    const r = await ensureBlobsPresent({ CL: cards.CL }, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule: other, loudnessCache: cache });
    assert.equal(r.audioOutcomes.CL.lifted, true, "a different rule lifts what the first rule left alone");
    assert.ok(r.cacheStats.hits >= 1, "the pre-lift measurement came from the cache");
    assert.ok((await pool.query("SELECT count(*)::int AS n FROM audio_loudness_cache")).rows[0].n >= before, "nothing was discarded");
  });

  await t.test("5.1: progress is reported per card, with counts that are neither 0 nor the total mid-pass", async () => {
    const seen = [];
    await ensureBlobsPresent(cards, { stabburBaseUrl, internalToken: fake.authToken, dataDir, rule, loudnessCache: cache, onProgress: (p) => seen.push(p) });
    const measure = seen.filter((p) => p.phase === "measure");
    assert.equal(measure[0].done, 0);
    assert.equal(measure.at(-1).done, 4);
    assert.ok(measure.some((p) => p.done > 0 && p.done < p.total), "an intermediate count was reported");
    assert.ok(measure.every((p) => p.total === 4));
  });

  await t.test("6.1 / AU-10: the measure pass's 'original' is card_slots.audio_sha256, never the published hash; and it writes no log row", async () => {
    await pool.query("INSERT INTO card_slots (id, deck_code, card_no, note_id, audio_sha256, published_audio_sha256) VALUES ('C30001', 'C30', 1, 'm1', $1, $2)", [
      cards.CQ, "f".repeat(64),
    ]);
    await pool.query("INSERT INTO card_slots (id, deck_code, card_no, note_id, audio_sha256) VALUES ('C30002', 'C30', 2, 'm2', $1)", [cards.CL]);
    const calls = [];
    const result = await measureExistingCards(pool, { ...config, rule, onProgress: (p) => calls.push(p) });
    const rows = [...result.changed, ...result.unchanged];
    assert.equal(result.totalWithAudio, 2);
    assert.equal(rows.find((r) => r.cardId === "C30001").sourceSha256, cards.CQ);
    assert.notEqual(rows.find((r) => r.cardId === "C30001").sourceSha256, rows.find((r) => r.cardId === "C30001").publishedSha256);
    assert.equal(result.changed.length, 1, "the quiet card would be lifted");
    assert.deepEqual(Object.keys(result.cache).sort(), ["fresh", "hits"]);
    assert.ok(calls.length > 0);
    assert.equal((await pool.query("SELECT count(*)::int AS n FROM audio_lift_log")).rows[0].n, 0, "AU-17: measuring never logs");
    await pool.query("TRUNCATE card_slots, minted_notes CASCADE");
  });

  await t.test("7.4: the log reads grouped by build, newest build first, with each build's card count", async () => {
    const e = (cardId, buildId) => ({ cardId, buildId, loudnessBefore: -30, gainDb: 11, loudnessAfter: -19, sourceSha256: "a".repeat(64), publishedSha256: "b".repeat(64) });
    await appendLiftLog(pool, [e("X1", "b000100"), e("X2", "b000100")]);
    await appendLiftLog(pool, [e("X1", "b000101")]);
    const log = await readLiftLog(pool);
    assert.deepEqual(log.map((b) => [b.buildId, b.cardCount]), [["b000101", 1], ["b000100", 2]]);
    assert.deepEqual(log[1].entries.map((x) => x.cardId), ["X1", "X2"]);
    await pool.query("TRUNCATE audio_lift_log");
  });

  // ---- through the real publish pipeline -----------------------------------
  const logicBundlePath = path.join(tmpDir, "logic-bundle.js");
  fs.writeFileSync(logicBundlePath, "var __BUNDLE_START_TIME__=1;\n" + buildFixtureBundleSource());
  runExplode(logicBundlePath);
  await seedActiveLogicBundle(pool, logicBundlePath);
  const logRows = async () => (await pool.query("SELECT card_id, build_id, gain_db, source_sha256, published_sha256 FROM audio_lift_log ORDER BY id")).rows;
  const notes = [wordNote("q1", quiet), wordNote("l1", loud)];
  const cardOf = async (noteId) => (await pool.query("SELECT card_slot_id FROM minted_notes WHERE note_id = $1", [noteId])).rows[0].card_slot_id;
  let firstBuild, quietCard, loudCard, firstRow;

  await t.test("7.2 / AU-12 / AU-15: a publish lifts the quiet card (one row) and leaves the in-range card out of the log", async () => {
    fake.setNotes(notes);
    const result = await runPublish(pool, config);
    assert.equal(result.published, true);
    firstBuild = result.buildId;
    quietCard = await cardOf("q1");
    loudCard = await cardOf("l1");
    const rows = await logRows();
    assert.equal(rows.length, 1);
    assert.equal(rows[0].card_id, quietCard);
    assert.equal(rows[0].build_id, firstBuild);
    assert.equal(rows[0].source_sha256, shaOf(quiet), "the entry keeps the untouched source hash");
    assert.notEqual(rows[0].published_sha256, shaOf(quiet));
    assert.ok(rows[0].gain_db > 0);
    firstRow = rows[0];
  });

  await t.test("7.3: republishing with nothing lifted adds no row", async () => {
    const result = await runPublish(pool, { ...config, force: true });
    assert.equal(result.published, true);
    assert.equal((await logRows()).length, 1);
  });

  await t.test("AU-16: a re-trim that the rule does not lift adds no row", async () => {
    fake.setNotes([notes[0], { ...notes[1], audio_sel_ms: [0, 1000] }]);
    const result = await runPublish(pool, { ...config, force: true });
    assert.equal(result.published, true);
    const { rows } = await pool.query("SELECT published_audio_sha256 FROM card_slots WHERE id = $1", [loudCard]);
    assert.notEqual(rows[0].published_audio_sha256, shaOf(loud), "the re-trim really changed the published clip");
    assert.equal((await logRows()).length, 1);
  });

  await t.test("7.7 / AU-18: lifting the same card again adds a second entry and leaves the first intact", async () => {
    fake.setNotes(notes);
    await setLoudnessRule(pool, { ...rule, target: -16 });
    const result = await runPublish(pool, { ...config, force: true });
    assert.equal(result.published, true);
    const rows = await logRows();
    const forQuiet = rows.filter((r) => r.card_id === quietCard);
    assert.equal(forQuiet.length, 2);
    assert.deepEqual(forQuiet[0], firstRow, "the first entry is unchanged");
    assert.notEqual(forQuiet[1].build_id, firstBuild);
    assert.ok(forQuiet[1].gain_db > forQuiet[0].gain_db, "a higher target means more gain");
  });

  await t.test("a failed publish records nothing", async () => {
    const before = (await logRows()).length;
    await setLoudnessRule(pool, { ...rule, target: -14 });
    // a note whose blob stabbur does not have: the run fails in the audio step
    fake.setNotes([...notes, wordNote("bad", Buffer.from("never registered"))]);
    await assert.rejects(() => runPublish(pool, { ...config, force: true }), /could not fetch blob/);
    assert.equal((await logRows()).length, before);
  });

  await t.test("retry: a lift whose log row was lost (hash moved before commit) is logged by the next publish, once", async () => {
    await pool.query("UPDATE card_slots SET audio_sha256 = NULL WHERE note_id = 'bad'");
    fake.setNotes(notes);
    await setLoudnessRule(pool, { ...rule, target: -16 });
    const { rows: cur } = await pool.query("SELECT published_audio_sha256 AS h FROM card_slots WHERE id = $1", [quietCard]);
    const hash = cur[0].h;
    await pool.query("DELETE FROM audio_lift_log WHERE card_id = $1 AND published_sha256 = $2", [quietCard, hash]);
    const countFor = async () => (await logRows()).filter((r) => r.card_id === quietCard && r.published_sha256 === hash).length;
    assert.equal(await countFor(), 0);
    await runPublish(pool, { ...config, force: true });
    assert.equal(await countFor(), 1, "the retry restored the lost row although the hash did not move");
    await runPublish(pool, { ...config, force: true });
    assert.equal(await countFor(), 1, "and a further publish does not duplicate it");
  });

  await t.test("AU-09: an already-lifted card in the not-changing list carries its source and published hashes, and the page plays them", async () => {
    const result = await measureExistingCards(pool, { ...config, rule: { ...rule, target: -16 } });
    const row = result.unchanged.find((r) => r.cardId === quietCard);
    assert.equal(row.reason, "already lifted to target");
    assert.equal(row.sourceSha256, shaOf(quiet));
    const { rows } = await pool.query("SELECT published_audio_sha256 AS h FROM card_slots WHERE id = $1", [quietCard]);
    assert.equal(row.afterSha256, rows[0].h);
    const server = createServer(pool, { ...config, internalToken: fake.authToken });
    await new Promise((resolve) => server.listen(0, resolve));
    try {
      const html = await new Promise((resolve, reject) =>
        http.get({ port: server.address().port, path: "/builder/audio", headers: { "X-Tun-Operator": "1" } }, (res) => {
          let b = ""; res.on("data", (c) => (b += c)); res.on("end", () => resolve(b));
        }).on("error", reject));
      const fn = html.slice(html.indexOf("function unchangedTable"), html.indexOf("function showResult"));
      assert.match(fn, /data-play[\s\S]*sourceSha256[\s\S]*▶ original/);
      assert.match(fn, /afterSha256[\s\S]*▶ after/);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  await t.test("5.2 / 7.4 / 7.6: the measure endpoint streams progress then a result; the log API and page serve", async () => {
    // the failed run above minted a card for the blob stabbur never had
    await pool.query("UPDATE card_slots SET audio_sha256 = NULL WHERE note_id = 'bad'");
    const server = createServer(pool, { ...config, internalToken: fake.authToken });
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    const get = (p) =>
      new Promise((resolve, reject) => {
        http.get({ port, path: p, headers: { "X-Tun-Operator": "1" } }, (res) => {
          const chunks = [];
          const arrivals = [];
          res.on("data", (c) => { chunks.push(c.toString()); arrivals.push(Date.now()); });
          res.on("end", () => resolve({ status: res.statusCode, type: res.headers["content-type"], chunks, body: chunks.join("") }));
        }).on("error", reject);
      });
    try {
      const m = await get("/builder/api/audio/measure");
      assert.equal(m.status, 200);
      assert.match(m.type, /text\/event-stream/);
      const recs = m.body.split("\n\n").filter(Boolean).map((l) => JSON.parse(l.replace(/^data: /, "")));
      assert.equal(recs[0].type, "progress", "the stream opens with a progress record, before any blob work");
      assert.equal(recs.at(-1).type, "result");
      assert.ok(recs.some((r) => r.type === "progress" && r.phase === "measure" && r.done > 0 && r.done < r.total), "a mid-pass count is streamed");
      assert.equal(recs.at(-1).result.totalWithAudio, 2);
      assert.ok(recs.at(-1).result.cache.hits > 0, "the cache is reported");

      const log = JSON.parse((await get("/builder/api/audio/log")).body);
      assert.ok(log.length >= 2 && log[0].entries[0].cardId, "newest build first, with entries");
      assert.ok(log[0].cardCount >= 1);

      const page = (await get("/builder/audio")).body;
      assert.match(page, /▶ original/);
      assert.doesNotMatch(page, /▶ before/);
      assert.match(page, /Audio change log/);
      assert.match(page, /Nothing has been lifted since this log began/);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });
});

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { migrate } from "../../hub/src/migrate.js";
import { getPool, closePool } from "../src/db.js";
import { DECK_ALLOCATION } from "../../hub/src/decks.js";
import { runPublish } from "../src/pipeline.js";
import { recentBuildJobs } from "../src/buildJobs.js";
import { recentNoOpTicks } from "../src/noOpTicks.js";
import { runExplode } from "../../src/commands/explode.js";
import { buildFixtureBundleSource } from "../../test/fixtures/deckCardFixture.js";
import { startFakeStabbur, shaOf } from "./helpers/fakeStabbur.js";
import { seedActiveLogicBundle } from "./helpers/logicBundleFixture.js";
import { makeDbLogger } from "../src/jobLogs.js";

// AP1/task 4.2/4.4: the four publish triggers (design.md AP1), each
// exercised directly against `runPublish` rather than inferred from a
// bigger end-to-end fixture — the existing `pipeline.test.js` suite is
// already huge and stateful; this file is deliberately small and scoped to
// exactly what AP1/AP2 added.
const DATABASE_URL = process.env.DATABASE_URL;
const describe = DATABASE_URL ? test : test.skip;

function wordNote(id, overrides = {}) {
  const audioText = `audio for ${id}`;
  return {
    id,
    created_at: "2026-10-01T00:00:00.000Z",
    capture_id: null,
    type: "word",
    source_lang: "no",
    text: `word-${id}`,
    translations: [],
    transcription: "",
    pos: "substantiv",
    headword: `word-${id}`,
    inflections: {},
    senses: [{ definition: { en: [`translation-${id}`] }, examples: [] }],
    unsorted_examples: [],
    variants: [],
    audio_blob: shaOf(audioText),
    audio_sel_ms: null,
    grammar_rule_id: null,
    status: "ready",
    _audioText: audioText,
    ...overrides,
  };
}

describe("AP1: a publish needs a real change (design.md AP1, tasks 4.2/4.4)", async (t) => {
  const pool = getPool();
  await migrate();
  await pool.query(
    "TRUNCATE card_slots, publications, build_jobs, minted_notes, decks, pending_occurrences, occurrence_shipments, job_logs, logic_bundles, card_content, no_op_ticks, builder_config CASCADE"
  );
  for (const { code, title, description } of DECK_ALLOCATION) {
    await pool.query("INSERT INTO decks (code, title, category, description) VALUES ($1, $2, $3, $4)", [
      code,
      title,
      code[0],
      description || "",
    ]);
  }

  process.env.ALLOW_NO_COMPANION = "1";
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "mjolnir-publish-triggers-"));
  const logicBundlePath = path.join(tmpDir, "logic-bundle.js");
  fs.writeFileSync(logicBundlePath, "var __BUNDLE_START_TIME__=1;\n" + buildFixtureBundleSource());
  runExplode(logicBundlePath);
  await seedActiveLogicBundle(pool, logicBundlePath);
  const dataDir = path.join(tmpDir, "data");

  const fake = startFakeStabbur();
  const stabburBaseUrl = await fake.listen();
  const config = {
    stabburBaseUrl,
    internalToken: fake.authToken,
    sourceLang: "no",
    dataDir,
    publicBase: "https://tun.example.test",
    log: makeDbLogger(pool),
  };

  const notes = [];
  function addNotes(...newNotes) {
    notes.push(...newNotes);
    fake.setNotes([...notes]);
  }
  function replaceNote(id, patch) {
    const i = notes.findIndex((n) => n.id === id);
    notes[i] = { ...notes[i], ...patch };
    fake.setNotes([...notes]);
  }

  t.after(async () => {
    await fake.close();
    fs.rmSync(tmpDir, { recursive: true, force: true });
    await closePool();
  });

  await t.test("AP-01: nothing newly eligible and nothing ever minted — no build job, a no-op tick is recorded instead", async () => {
    const before = await recentBuildJobs(pool);
    assert.equal(before.length, 0);
    const result = await runPublish(pool, config);
    assert.equal(result.published, false);
    assert.equal(result.noOp, true);
    const after = await recentBuildJobs(pool);
    assert.equal(after.length, 0, "no build_jobs row for a genuine no-op (AP-01)");
    const ticks = await recentNoOpTicks(pool);
    assert.equal(ticks.length, 1, "AP2: the tick is recorded even though nothing published");
    assert.ok(ticks[0].reason, "the tick names why nothing was published");
  });

  await t.test("AP-03: a newly-eligible note triggers a real publish", async () => {
    addNotes(wordNote("n1"));
    fake.addBlob(shaOf("audio for n1"), "audio for n1");
    const result = await runPublish(pool, config);
    assert.equal(result.published, true);
    const jobs = await recentBuildJobs(pool);
    assert.equal(jobs.length, 1);
    assert.equal(jobs[0].status, "succeeded");
  });

  await t.test("AP-01 again: immediately after, with nothing changed, the next run is a no-op (AP-18's sibling: no flapping)", async () => {
    const result = await runPublish(pool, config);
    assert.equal(result.published, false);
    assert.equal(result.noOp, true);
    const jobs = await recentBuildJobs(pool);
    assert.equal(jobs.length, 1, "still exactly one build job — this run added none");
    const ticks = await recentNoOpTicks(pool);
    assert.equal(ticks.length, 2, "a second no-op tick, on top of AP-01's first");
  });

  await t.test("AP-02: editing an already-minted note's content (nothing newly eligible) still triggers a publish", async () => {
    // E is Norwegian-only, so the edit must be to an nb definition to change the card.
    replaceNote("n1", { senses: [{ definition: { nb: ["en helt annen oversettelse"] }, examples: [] }] });
    const result = await runPublish(pool, config);
    assert.equal(result.published, true, "trigger 2: regenerating n1's card differs from what is stored");
    const jobs = await recentBuildJobs(pool);
    assert.equal(jobs.length, 2);
    assert.equal(jobs[1].status, "succeeded");
  });

  await t.test("AP-04: a build_jobs row recorded as failed makes the NEXT run retry, even with nothing new or changed", async () => {
    // Simulates the 2026-10-26 regression directly: minted content exists,
    // and the most recent attempt to publish it did not succeed. Inserted
    // rather than induced (forcing `publish()` itself to fail would require
    // corrupting the OTA dir mid-run) — the trigger this exercises reads
    // only `build_jobs.status`, so this is a faithful, direct test of it.
    await pool.query("INSERT INTO build_jobs (status, started_at, finished_at, error) VALUES ('failed', now(), now(), 'simulated OTA publish failure')");
    const before = await recentBuildJobs(pool, 1);
    assert.equal(before[0].status, "failed");

    const result = await runPublish(pool, config);
    assert.equal(result.published, true, "AP-04: the run does NOT skip just because nothing is newly eligible or changed");
    const after = await recentBuildJobs(pool, 1);
    assert.equal(after[0].status, "succeeded", "the retry actually completed");
  });

  await t.test("AP-05: an operator-requested publish (force) is unconditional, even with nothing changed at all", async () => {
    const jobsBefore = await recentBuildJobs(pool);
    const result = await runPublish(pool, { ...config, force: true });
    assert.equal(result.published, true, "force bypasses every trigger check");
    const jobsAfter = await recentBuildJobs(pool);
    assert.equal(jobsAfter.length, jobsBefore.length + 1, "a build job was created for the forced run");
  });
});

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { migrate } from "../src/migrate.js";
import { getPool, closePool, query } from "../src/db.js";
import { ingestPulls, maybeIngest, pullStats, listPullEvents } from "../src/otaPulls.js";

// ota-pull-ingest-robustness (OP1/OP2). `ota_pulls` is not touched by any
// other test file (confirmed by grep across test/ before adding this one),
// so this describe block is — per D117 — the one that owns its truncation;
// any later test on this table should join this block rather than open a
// second one that could race on the same rows.
const DATABASE_URL = process.env.DATABASE_URL;
const describe = DATABASE_URL ? test : test.skip;

// One Caddy JSON access-log line for one event. `ts` is float seconds, as
// Caddy writes it; everything else mirrors the shape `parseLogLine` reads.
function logLine({ ts, uri, status = 200, size = 1024, clientIp = "203.0.113.9", port = "51000", method = "GET" }) {
  return JSON.stringify({
    ts,
    status,
    size,
    request: { uri, method, client_ip: clientIp, remote_port: port },
  });
}

function pollLine(ts) {
  return logLine({ ts, uri: "/ota/current.json" });
}

function bundleLine(ts, buildId) {
  return logLine({ ts, uri: `/ota/bundle/${buildId}.js` });
}

describe("otaPulls: cursor identity across rotation (OP1), ingestion off the request path (OP2)", async (t) => {
  const pool = getPool();
  await migrate();
  await pool.query("TRUNCATE ota_pulls RESTART IDENTITY");

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "mjolnir-ota-pulls-"));
  const logPath = path.join(tmpDir, "ota-pulls.log");

  t.after(async () => {
    fs.rmSync(tmpDir, { recursive: true, force: true });
    await closePool();
  });

  await t.test("OP-01: a rotated-and-regrown log is read from its beginning, nothing skipped", async () => {
    await pool.query("TRUNCATE ota_pulls RESTART IDENTITY");

    // The original log: a handful of events, ingested fully.
    const original = [pollLine(1700000001.111), pollLine(1700000002.222), bundleLine(1700000003.333, "b900001")].join(
      "\n"
    ) + "\n";
    fs.writeFileSync(logPath, original);

    const first = await ingestPulls({ logDir: tmpDir });
    assert.equal(first.error, null);
    assert.equal(first.inserted, 3, "all three original events recorded");
    const { total: totalAfterFirst } = await countAll();
    assert.equal(totalAfterFirst, 3);

    // Caddy's rotation: the old file is RENAMED aside (its content and inode
    // stay alive under the new name — this is the part a plain `rmSync` +
    // recreate does not reproduce: deleting frees the inode outright, and on
    // an overlay filesystem the very next `writeFileSync` can be handed that
    // same freed inode number back, which would make this test pass for the
    // wrong reason), and a DIFFERENT file is put at the original name. Its
    // size exceeds the offset reached in the original (the whole original was
    // 3 short lines; this one is longer), and every event in it is new.
    fs.renameSync(logPath, `${logPath}.1`);
    const replacementEvents = [];
    for (let i = 0; i < 20; i++) {
      replacementEvents.push(bundleLine(1700001000 + i, `b9000${10 + i}`));
    }
    const replacement = replacementEvents.join("\n") + "\n";
    assert.ok(
      Buffer.byteLength(replacement, "utf8") > Buffer.byteLength(original, "utf8"),
      "the replacement must exceed the old offset for OP-01 to be a real test"
    );
    fs.writeFileSync(logPath, replacement);

    const second = await ingestPulls({ logDir: tmpDir });
    assert.equal(second.error, null);
    assert.equal(second.inserted, 20, "every event in the replacement is recorded, none skipped");

    const { total: totalAfterSecond } = await countAll();
    assert.equal(totalAfterSecond, 23, "the 3 original rows plus all 20 replacement rows");

    const { rows } = await query("SELECT build_id FROM ota_pulls WHERE kind = 'bundle' ORDER BY build_id");
    const buildIds = rows.map((r) => r.build_id);
    for (let i = 0; i < 20; i++) {
      assert.ok(buildIds.includes(`b9000${10 + i}`), `replacement build b9000${10 + i} must be present`);
    }
  });

  await t.test("OP-03: re-ingesting identical content inserts no duplicate, and a genuine truncation still resumes from zero", async () => {
    await pool.query("TRUNCATE ota_pulls RESTART IDENTITY");

    const content = [pollLine(1700002001), bundleLine(1700002002, "b900020")].join("\n") + "\n";
    fs.writeFileSync(logPath, content);

    const first = await ingestPulls({ logDir: tmpDir });
    assert.equal(first.inserted, 2);

    // Re-ingest the identical file: the cursor already covers it, so nothing
    // new is even read — and if it were, the dedup key would still protect
    // against a duplicate row.
    const again = await ingestPulls({ logDir: tmpDir });
    assert.equal(again.inserted, 0);
    const { total: stillTwo } = await countAll();
    assert.equal(stillTwo, 2, "re-reading the same content inserts no duplicate");

    // A genuine truncation: a shorter file at the same path (same inode is
    // irrelevant here — size alone must still trigger the zero-reset this
    // change does not touch).
    fs.writeFileSync(logPath, pollLine(1700002500) + "\n");
    const afterTruncate = await ingestPulls({ logDir: tmpDir });
    assert.equal(afterTruncate.inserted, 1, "the truncation reset still works and the new line is read");
    const { total: three } = await countAll();
    assert.equal(three, 3);
  });

  await t.test("OP-05: a failing ingest resolves with an error report, never throws, and never blocks `maybeIngest`'s caller", async () => {
    const unreadableDir = path.join(tmpDir, "does-not-exist");
    const report = await ingestPulls({ logDir: unreadableDir });
    assert.ok(report.error, "a missing log directory is reported as an error, not a crash");
    assert.equal(report.inserted, 0);

    const viaMaybeIngest = await maybeIngest({ cooldownMs: 0, logDir: unreadableDir });
    assert.ok(viaMaybeIngest.error);
  });

  await t.test("OP2: the page renders are no longer coupled to ingestion — server.js does not await it on any render", async () => {
    // This is the regression guard for 2.2/2.4: moving ingestion off the
    // request path is a property of server.js's control flow, not of
    // otaPulls.js's exports (which still expose `maybeIngest` for anyone who
    // wants it — `ingestPulls`/`maybeIngest` being callable is not the bug;
    // being AWAITED inside a page render was). Read the source once and
    // assert the coupling is gone, rather than trying to time a render.
    const serverSrc = fs.readFileSync(new URL("../src/server.js", import.meta.url), "utf8");
    assert.ok(!/\bimport\s*\{[^}]*\bmaybeIngest\b/.test(serverSrc), "server.js must not import maybeIngest at all");
    assert.ok(!serverSrc.includes("await maybeIngest"), "no page render may await ingestion");
  });

  await t.test("OP2: pullStats/listPullEvents read only what is already in the table, independent of the log directory", async () => {
    await pool.query("TRUNCATE ota_pulls RESTART IDENTITY");
    await query(
      `INSERT INTO ota_pulls (dedup_key, kind, build_id, event_at, status, bytes, method, uri, source_addr)
       VALUES ('dk-stats-1', 'bundle', 'b900099', now(), 200, 10, 'GET', '/ota/bundle/b900099.js', '203.0.113.5')`
    );
    // No ingest call at all, and no valid log directory configured for this
    // read — exactly how a page render behaves after OP2.
    const stats = await pullStats({ window: "all" });
    assert.equal(stats.bundlePulls >= 1, true);
    const events = await listPullEvents({ window: "all" });
    assert.ok(events.some((e) => e.build_id === "b900099"));
  });

  async function countAll() {
    const { rows } = await query("SELECT count(*)::int AS n FROM ota_pulls");
    return { total: rows[0].n };
  }
});

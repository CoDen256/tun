import test from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { archiveCoverage, archiveHistory } from "../src/archive.js";
import { renderSyncHistoryPanel } from "../src/syncTimeline.js";

// A stand-in for backup-console. Closing it also drops hung connections.
async function stub(t, handler) {
  const server = http.createServer(handler);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => {
    server.closeAllConnections();
    server.close();
  });
  return { backupConsoleUrl: `http://127.0.0.1:${server.address().port}`, internalToken: "test" };
}

const json = (res, body, status = 200) => {
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(JSON.stringify(body));
};

function captureLog(t) {
  const lines = [];
  t.mock.method(console, "error", (line) => lines.push(line));
  return lines;
}

const renderWith = (archive) => renderSyncHistoryPanel({
  uid: "u1",
  recent: [{ id: 7, at: new Date(), title: "Progress updated", detail: [] }],
  archive,
  retentionHours: 48,
});

const oldCommit = {
  sha: "a".repeat(40), short: "aaaaaaa", epoch: Math.floor(Date.now() / 1000) - 72 * 3600, subject: "backup",
  added: 1, deleted: 1, cardsAdded: 0, cardsRemoved: 0, fields: {}, created: false,
};

test("a listing that takes 3 s still renders", async (t) => {
  const log = captureLog(t);
  const config = await stub(t, (req, res) => setTimeout(() => json(res, { ok: true, present: true, commits: [oldCommit] }), 3000));
  const archive = await archiveHistory(config, "u1");
  assert.equal(archive.ok, true);
  assert.match(renderWith(archive), /aaaaaaa/);
  assert.deepEqual(log, []);
});

for (const [name, handler] of [
  ["never answers", () => {}],
  ["stalls halfway through its answer", (req, res) => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.write('{"ok":true,');
  }],
]) {
  test(`a service that ${name} is a timeout, logged, and leaves the recent tier alone`, async (t) => {
    const log = captureLog(t);
    const archive = await archiveHistory(await stub(t, handler), "u1");
    assert.equal(archive.failure, "timeout");
    assert.equal(log.length, 1);
    assert.match(log[0], /\(timeout\) after (5\d{3}|4999)ms: timed out after 5000ms/);
    const html = renderWith(archive);
    assert.match(html, /Archived tier unavailable — the backup service timed out/);
    assert.match(html, /Progress updated/);
  });
}

test("a refused connection is logged as unreachable", async (t) => {
  const log = captureLog(t);
  const archive = await archiveHistory({ backupConsoleUrl: "http://127.0.0.1:1", internalToken: "test" }, "u1");
  assert.equal(archive.failure, "unreachable");
  assert.equal(log.length, 1);
  assert.match(log[0], /\(unreachable\) after \d+ms: could not reach backup-console/);
  assert.match(renderWith(archive), /could not be reached/);
});

test("an error the service reported is logged with the service's own reason", async (t) => {
  const log = captureLog(t);
  const archive = await archiveHistory(await stub(t, (req, res) => json(res, { ok: false, reason: "no clone" }, 404)), "u1");
  assert.equal(archive.failure, "error");
  assert.match(log[0], /\(error\) after \d+ms: no clone/);
  assert.match(renderWith(archive), /reported an error/);
});

test("archiveCoverage asks for no summaries and reports the newest epoch, or null once the export is pruned", async (t) => {
  const seen = [];
  let present = true;
  const config = await stub(t, (req, res) => {
    seen.push(new URL(req.url, "http://x").searchParams.get("summaries"));
    json(res, { ok: true, present, commits: [{ epoch: 100 }, { epoch: 300 }, { epoch: 200 }] });
  });
  assert.equal((await archiveCoverage(config, "u1")).coveredThroughEpoch, 300);
  present = false;
  assert.equal((await archiveCoverage(config, "u1")).coveredThroughEpoch, null);
  await archiveHistory(config, "u1");
  assert.deepEqual(seen, ["0", "0", null]);
});

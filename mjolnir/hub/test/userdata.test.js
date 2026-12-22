import test from "node:test";
import assert from "node:assert/strict";
import { migrate } from "../src/migrate.js";
import { getPool, closePool } from "../src/db.js";
import {
  getOrCreate,
  merge,
  replace,
  remove,
  factoryDefaults,
  listAccounts,
  perCardProgress,
  historyDeltas,
  sweepHistory,
  userdataDoc,
  historyDoc,
} from "../src/userdata.js";
import { createServer } from "../src/server.js";
import { createServer as createSyncServer } from "../../sync/src/server.js";

// unified-auth 4.1: every route in this service now requires the
// gateway-verified `X-Tun-Operator` marker or INTERNAL_TOKEN — the old
// "gate disabled when no token is configured" escape hatch is gone, because
// it made a missing value an open console. These tests drive the service
// DIRECTLY, which production does not allow (4.7: nothing publishes outside
// the loopback interface), so they present the marker the gateway would have
// set. `rawFetch` is kept for the tests that assert the rejection itself.
const rawFetch = globalThis.fetch;
globalThis.fetch = (input, init = {}) =>
  rawFetch(input, { ...init, headers: { "X-Tun-Operator": "1", ...(init.headers || {}) } });


const DATABASE_URL = process.env.DATABASE_URL;
const describe = DATABASE_URL ? test : test.skip;

describe("userdata + userdata-console: getOrCreate/merge/replace/remove/listAccounts/perCardProgress/historyDeltas (D-S2/D-S5/D-C3)", async (t) => {
  const pool = getPool();
  await migrate();
  await pool.query("TRUNCATE userdata, userdata_history CASCADE");

  t.after(async () => {
    await closePool();
  });

  await t.test("the first-ever GET for an unknown device id creates and returns factory defaults, not a 404 (D-S2)", async () => {
    const { doc, created } = await getOrCreate("uid-fresh-1");
    assert.equal(created, true);
    assert.deepEqual(doc, factoryDefaults0(doc));
    assert.equal(doc.completedSessions, 0);
    assert.deepEqual(doc.totalCards, []);

    const second = await getOrCreate("uid-fresh-1");
    assert.equal(second.created, false);
    assert.deepEqual(second.doc, doc);
  });

  await t.test("merge field-merges without clobbering untouched fields", async () => {
    await getOrCreate("uid-merge-1");
    const afterFirst = await merge("uid-merge-1", { completedSessions: 3 });
    assert.equal(afterFirst.completedSessions, 3);
    assert.deepEqual(afterFirst.totalCards, []); // untouched

    const afterSecond = await merge("uid-merge-1", { totalCards: [{ ID: "C20001" }] });
    assert.equal(afterSecond.completedSessions, 3); // still there — not clobbered
    assert.deepEqual(afterSecond.totalCards, [{ ID: "C20001" }]);
  });

  await t.test("merge auto-creates when no row exists yet — no ordering gap (D-S2)", async () => {
    const doc = await merge("uid-merge-fresh", { completedSessions: 1 });
    assert.equal(doc.completedSessions, 1);
    assert.deepEqual(doc.gameDecks, []);
  });

  await t.test("every merge/replace/remove writes exactly one userdata_history row", async () => {
    const deviceId = "uid-history-1";
    await getOrCreate(deviceId);
    const countRows = async () => {
      const { rows } = await pool.query("SELECT count(*) FROM userdata_history WHERE device_id = $1", [deviceId]);
      return Number(rows[0].count);
    };

    await merge(deviceId, { completedSessions: 5 });
    assert.equal(await countRows(), 1);

    await replace(deviceId, { ...factoryDefaults(), completedSessions: 9 });
    assert.equal(await countRows(), 2);

    await remove(deviceId);
    assert.equal(await countRows(), 3);

    const { rows } = await pool.query(
      "SELECT doc FROM userdata_history WHERE device_id = $1 ORDER BY id DESC LIMIT 1",
      [deviceId]
    );
    assert.equal(rows[0].doc, null); // deletion's history row records the removal
  });

  // The route is served by `mjolnir-sync` (zone-isolation), over the functions
  // this file tests. It is driven from here because it needs the same tables
  // this block truncates, and a second file would race that truncate.
  await t.test("HTTP: GET/PATCH/POST/DELETE /mjolnir/userdata/:uid; stray deviceId/device-status fields from an older build are stripped, not merged into the doc", async () => {
    const boot = { dbReady: () => true, status: () => "ready", noteError() {}, isConnectionError: () => false };
    const server = createSyncServer({ internalToken: "test" }, boot);
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    try {
      const getRes = await fetch(`http://localhost:${port}/mjolnir/userdata/${encodeURIComponent("uid-http-1")}`);
      assert.equal(getRes.status, 200);
      const getDoc = await getRes.json();
      assert.equal(getDoc.completedSessions, 0);
      assert.equal(getDoc._justCreated, true); // D-S4

      const patchRes = await fetch(`http://localhost:${port}/mjolnir/userdata/${encodeURIComponent("uid-http-1")}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          deviceId: "device-http-1",
          completedSessions: 7,
          activeBuildId: "b900001",
          audioCached: 3,
          audioTotal: 5,
        }),
      });
      assert.equal(patchRes.status, 200);
      const patched = await patchRes.json();
      assert.equal(patched.completedSessions, 7);
      assert.equal(patched.activeBuildId, undefined); // a stray status field never lands in the synced doc
      assert.equal(patched.deviceId, undefined); // deviceId never lands in the synced doc either

      const postRes = await fetch(`http://localhost:${port}/mjolnir/userdata/${encodeURIComponent("uid-http-1")}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...factoryDefaults(), completedSessions: 42 }),
      });
      assert.equal(postRes.status, 200);
      assert.equal((await postRes.json()).completedSessions, 42);

      const delRes = await fetch(`http://localhost:${port}/mjolnir/userdata/${encodeURIComponent("uid-http-1")}`, {
        method: "DELETE",
      });
      assert.equal(delRes.status, 200);

      const afterDelete = await fetch(`http://localhost:${port}/mjolnir/userdata/${encodeURIComponent("uid-http-1")}`);
      assert.equal(afterDelete.status, 200); // GET re-creates, never 404s (D-S2)
      assert.equal((await afterDelete.json()).completedSessions, 0);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  // userdata-console's own tests live in this same describe block (not a
  // separate file) deliberately — a separate file would need its own
  // `TRUNCATE userdata, userdata_history`, which races
  // against this file's own truncate when `node --test` runs multiple
  // files concurrently against the same live database (confirmed: a
  // separate file caused real, intermittent cross-file failures — "Cannot
  // read properties of undefined", stale row counts, even a Postgres
  // deadlock — none of which were bugs in the code under test).
  //
  // `card_slots`/`decks`/`card_content` are still shared with hub.test.js/
  // cardContent.test.js (neither of which this describe block truncates),
  // so `ensureFixtureCard`/`perCardProgressStable` guard against *that*
  // remaining cross-file race the same way.
  async function ensureFixtureCard() {
    await pool.query("INSERT INTO decks (code, title, category) VALUES ('C20', 'Substantiv', 'C') ON CONFLICT (code) DO NOTHING");
    await pool.query(
      "INSERT INTO card_slots (id, deck_code, card_no, note_id) VALUES ('C20077', 'C20', 77, 'console-note-1') ON CONFLICT (id) DO NOTHING"
    );
    await pool.query(
      "INSERT INTO card_content (card_id, n, e, x, a) VALUES ('C20077', '<div>hus</div>', '<div>house</div>', null, 'N') ON CONFLICT (card_id) DO NOTHING"
    );
  }
  async function perCardProgressStable(uid, opts = {}) {
    for (let attempt = 0; attempt < 3; attempt++) {
      const result = await perCardProgress(uid, opts);
      if (result.rows.length === 0 || result.rows.every((r) => r.content !== null)) return result;
      await ensureFixtureCard();
    }
    return perCardProgress(uid, opts);
  }

  await t.test("D-C3: the Content column (perCardProgress) shows the card's N text identically for its N-side and E-side rows", async () => {
    await ensureFixtureCard();
    const uid = "uid-console-1";
    await merge(uid, {
      totalCards: [
        { ID: "C20077", language: "N", Stage: 14, Park: false, Graduated: false, Type: "same", Time: Date.now() },
        { ID: "C20077", language: "E", Stage: 9, Park: false, Graduated: false, Type: "same", Time: Date.now() },
      ],
    });

    const { rows } = await perCardProgressStable(uid);
    assert.equal(rows.length, 2);
    const nSide = rows.find((r) => r.side === "N");
    const eSide = rows.find((r) => r.side === "E");
    assert.equal(nSide.content, "<div>hus</div>");
    assert.equal(eSide.content, "<div>hus</div>"); // same N text, never the card's E field
  });

  await t.test("perCardProgress: pages/sorts/filters via the lateral join; total tracks the active filter; order is stable across pages for tied sort values", async () => {
    const uid = "uid-console-paging";
    const records = [];
    for (let i = 0; i < 7; i++) {
      records.push({
        ID: `Z01${String(i).padStart(3, "0")}`,
        language: i % 2 === 0 ? "N" : "E",
        D: "STOCK DECK",
        Stage: 3, // all tied — exercises the ordinality tiebreaker
        CF: i,
        Time: Date.now(),
        numberOfReschedulings: i,
        Tag: i === 3,
      });
    }
    records.push({ ID: "Z02000", language: "N", D: "OTHER DECK", Stage: 200, CF: 10, Time: Date.now(), numberOfReschedulings: 0 });
    await merge(uid, { totalCards: records });

    const page1 = await perCardProgress(uid, { page: 1, size: 3 });
    assert.equal(page1.total, 8);
    assert.equal(page1.rows.length, 3);

    // Paging through every page at size 3 reproduces the whole array
    // exactly once each, never dropping or duplicating a tied row.
    const seen = [];
    for (let page = 1; page <= 3; page++) {
      const { rows } = await perCardProgress(uid, { page, size: 3 });
      seen.push(...rows.map((r) => r.id));
    }
    assert.deepEqual(seen, records.map((r) => r.ID));

    const past = await perCardProgress(uid, { page: 99, size: 3 });
    assert.deepEqual(past.rows, []);
    assert.equal(past.total, 8);

    const filtered = await perCardProgress(uid, { page: 1, size: 50, deck: "OTHER DECK" });
    assert.equal(filtered.total, 1);
    assert.equal(filtered.rows[0].id, "Z02000");

    const retired = await perCardProgress(uid, { page: 1, size: 50, state: "retiredCeiling" });
    assert.equal(retired.total, 1);
    assert.equal(retired.rows[0].state, "retiredCeiling");

    const tagged = await perCardProgress(uid, { page: 1, size: 50, flag: "tag" });
    assert.equal(tagged.total, 1);
    assert.equal(tagged.rows[0].id, "Z01003");

    // D-UP6: an unrecognised filter value is ignored, not an error.
    const ignored = await perCardProgress(uid, { page: 1, size: 50, side: "bogus", state: "bogus" });
    assert.equal(ignored.total, 8);
  });

  await t.test("perCardProgress: an account with an empty totalCards array, and an account with no userdata row at all, both come back empty", async () => {
    const emptyUid = "uid-console-empty";
    await merge(emptyUid, { totalCards: [] });
    assert.deepEqual(await perCardProgress(emptyUid, {}), { rows: [], total: 0 });
    assert.deepEqual(await perCardProgress("uid-console-never-synced", {}), { rows: [], total: 0 });
  });

  await t.test("perCardProgress: card_content wins over the bundle for ids present in both (D-UP2); the bundle resolves ids that aren't in card_content at all", async () => {
    await ensureFixtureCard(); // C20077 in card_content with N "<div>hus</div>"
    const uid = "uid-console-overlap";
    await merge(uid, {
      totalCards: [
        { ID: "C20077", language: "N", D: "SUBSTANTIV", Stage: 3 }, // present in both
        { ID: "Z01999", language: "N", D: "STOCK ONLY", Stage: 3 }, // bundle only
      ],
    });

    const fakeCardIndex = {
      cardById: new Map([
        ["C20077", { ID: "C20077", N: "<div>BUNDLE TEXT SHOULD NOT WIN</div>" }],
        ["Z01999", { ID: "Z01999", N: "<div>stock text</div>" }],
      ]),
      deckTitleByUpper: new Map([["STOCK ONLY", "Stock Only"]]),
      reason: null,
      buildId: "b1",
    };

    const { rows } = await perCardProgressStable(uid, { cardIndex: fakeCardIndex });
    const dbWins = rows.find((r) => r.id === "C20077");
    const bundleOnly = rows.find((r) => r.id === "Z01999");
    assert.equal(dbWins.content, "<div>hus</div>");
    assert.equal(dbWins.contentSource, "db");
    assert.equal(bundleOnly.content, "<div>stock text</div>");
    assert.equal(bundleOnly.contentSource, "bundle");
    assert.equal(bundleOnly.deckTitle, "Stock Only"); // D-UP3: catalogue casing wins over the raw D field
  });

  await t.test("userdataDoc/historyDoc are plain on-demand reads; historyDoc distinguishes a legitimate null doc from no such row", async () => {
    const uid = "uid-console-docreaders";
    await merge(uid, { completedSessions: 1 });
    assert.equal((await userdataDoc(uid)).completedSessions, 1);
    assert.equal(await userdataDoc("uid-console-docreaders-missing"), null);

    const { rows } = await pool.query(
      "SELECT id FROM userdata_history WHERE device_id = $1 ORDER BY at DESC LIMIT 1",
      [uid]
    );
    assert.equal((await historyDoc(uid, rows[0].id)).completedSessions, 1);
    assert.equal(await historyDoc(uid, -1), undefined); // no such row
    assert.equal(await historyDoc("some-other-uid", rows[0].id), undefined); // wrong uid

    await remove(uid);
    const { rows: afterDelete } = await pool.query(
      "SELECT id FROM userdata_history WHERE device_id = $1 ORDER BY at DESC LIMIT 1",
      [uid]
    );
    assert.equal(await historyDoc(uid, afterDelete[0].id), null); // row exists, doc is legitimately null
  });

  await t.test("listAccounts lists every distinct uid that has a userdata row", async () => {
    const uid = "uid-console-3";
    await merge(uid, { completedSessions: 1 });
    const accounts = await listAccounts();
    assert.ok(accounts.includes(uid));
  });

  await t.test("historyDeltas summarizes session-count and card-count deltas against the previous entry", async () => {
    const uid = "uid-console-4";
    await merge(uid, { completedSessions: 1, totalCards: [] });
    await merge(uid, { completedSessions: 2, totalCards: [{ ID: "C20077" }] });

    const history = await historyDeltas(uid, { limit: 10 });
    assert.equal(history.length, 2);
    const [latest, oldest] = history; // DESC order
    assert.equal(latest.title, "Session completed");
    assert.ok(latest.detail.some((d) => d.label === "completedSessions" && d.text === "1 → 2"));
    assert.ok(latest.detail.some((d) => d.label === "totalCards" && d.text === "+1"));
    // The oldest fetched row has no predecessor within the window it can be
    // diffed against in this test (nothing written before it) — still gets
    // a sensible summary, not a crash.
    assert.ok(oldest.title);
  });

  // Rows with a chosen age, which `merge` cannot write.
  async function seedHistory(uid, rows) {
    await pool.query("DELETE FROM userdata_history WHERE device_id = $1", [uid]);
    for (const [hoursAgo, doc] of rows) {
      await pool.query(
        "INSERT INTO userdata_history (device_id, doc, at) VALUES ($1, $2, now() - make_interval(hours => $3))",
        [uid, doc === null ? null : JSON.stringify(doc), hoursAgo]
      );
    }
  }
  async function agesLeft(uid) {
    const { rows } = await pool.query(
      "SELECT round(extract(epoch FROM now() - at) / 3600)::int AS h FROM userdata_history WHERE device_id = $1 ORDER BY at",
      [uid]
    );
    return rows.map((r) => r.h);
  }
  const deck = (n) => Array.from({ length: n }, (_, i) => ({ ID: `C${i}` }));
  const hoursAgoEpoch = (h) => Math.floor(Date.now() / 1000 - h * 3600);
  // Every other account in this shared database is reported as uncovered, so
  // a sweep here can only ever touch the account under test.
  const covering = (uid, epoch) => async (u) => (u === uid ? epoch : null);

  await t.test("sweepHistory keeps the newest row past the cutoff as a baseline, and a second run deletes nothing", async () => {
    const uid = "uid-sweep-window";
    await seedHistory(uid, [60, 55, 50, 10].map((h) => [h, { completedSessions: h }]));
    const coverage = covering(uid, hoursAgoEpoch(0));

    assert.equal((await sweepHistory({ coverage })).deleted, 2);
    assert.deepEqual(await agesLeft(uid), [50, 10]);
    assert.equal((await sweepHistory({ coverage })).deleted, 0);
    assert.deepEqual(await agesLeft(uid), [50, 10]);
  });

  await t.test("sweepHistory: rows sharing one timestamp leave exactly one baseline, the latest written", async () => {
    const uid = "uid-sweep-tie";
    await pool.query(
      `INSERT INTO userdata_history (device_id, doc, at)
       SELECT $1, jsonb_build_object('completedSessions', n), date_trunc('hour', now()) - interval '60 hours' FROM generate_series(1, 3) n ORDER BY n`,
      [uid]
    );
    assert.equal((await sweepHistory({ coverage: covering(uid, hoursAgoEpoch(0)) })).deleted, 2);
    const { rows } = await pool.query("SELECT doc FROM userdata_history WHERE device_id = $1", [uid]);
    assert.deepEqual(rows.map((r) => r.doc.completedSessions), [3]);
  });

  await t.test("sweepHistory: an archive-bounded cutoff keeps the newest row before that cutoff; an uncovered account loses nothing", async () => {
    const uid = "uid-sweep-archive";
    const ages = [80, 75, 70, 60, 10];
    await seedHistory(uid, ages.map((h) => [h, {}]));

    const held = await sweepHistory({ coverage: async () => null });
    assert.equal(held.deleted, 0);
    assert.deepEqual(await agesLeft(uid), ages);

    const swept = await sweepHistory({ coverage: covering(uid, hoursAgoEpoch(65)) });
    assert.equal(swept.accounts.find((a) => a.uid === uid).boundedBy, "archive");
    assert.deepEqual(await agesLeft(uid), [70, 60, 10]);
  });

  await t.test("historyDeltas measures the oldest visible sync against a predecessor outside the window, which it does not list", async () => {
    const uid = "uid-delta-baseline";
    await seedHistory(uid, [
      [50, { completedSessions: 98, totalCards: deck(5342) }],
      [10, { completedSessions: 99, totalCards: deck(5350) }],
    ]);
    const history = await historyDeltas(uid, { limit: 50, sinceHours: 48 });
    assert.equal(history.length, 1);
    assert.deepEqual(history[0].detail.map((d) => `${d.label} ${d.text}`), ["completedSessions 98 → 99", "totalCards +8"]);
  });

  await t.test("historyDeltas: with no stored predecessor it says so instead of reporting the whole document", async () => {
    const uid = "uid-delta-none";
    await seedHistory(uid, [[10, { completedSessions: 99, totalCards: deck(5350) }]]);
    const [only] = await historyDeltas(uid, { limit: 50, sinceHours: 48 });
    assert.equal(only.title, "Synced");
    assert.deepEqual(only.detail.map((d) => d.label), ["no earlier sync to compare with"]);
    assert.doesNotMatch(JSON.stringify(only), /→ 99|5350/);
  });

  await t.test("historyDeltas: an account recreated after a deletion is compared with an empty one", async () => {
    const uid = "uid-delta-recreated";
    await seedHistory(uid, [[12, null], [10, { completedSessions: 2, totalCards: deck(3) }]]);
    const [recreated, deletion] = await historyDeltas(uid, { limit: 50, sinceHours: 48 });
    assert.deepEqual(recreated.detail.map((d) => `${d.label} ${d.text}`), ["completedSessions — → 2", "totalCards +3"]);
    assert.equal(deletion.title, "Account deleted");
  });

  await t.test("HTTP: /mjolnir/device renders the progress snapshot for the selected account", async () => {
    await ensureFixtureCard();
    const uid = "uid-console-http";
    await merge(uid, { completedSessions: 5, totalCards: [{ ID: "C20077", language: "N" }] });

    const server = createServer(pool, { dataDir: ".", publicBase: "http://localhost:8080", workbenchPatchesDir: "." });
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    try {
      const html = await (await fetch(`http://localhost:${port}/mjolnir/device?uid=${encodeURIComponent(uid)}`)).text();
      assert.ok(html.includes(uid));
      assert.ok(html.includes("Progress snapshot"));
      assert.ok(html.includes("Per-card progress"));
      assert.ok(html.includes('name="q"')); // toolbar
      assert.ok(html.includes("showing")); // pager readout
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  await t.test("HTTP: the device page never inlines the stored document, however large; it's fetched separately via /mjolnir/device/doc, restricted to a known uid and a historyId belonging to it", async () => {
    const uid = "uid-console-bigdoc";
    const marker = "X".repeat(200000); // stand-in for a multi-MB real document
    await merge(uid, { completedSessions: 1, bigField: marker, totalCards: [] });
    await merge(uid, { completedSessions: 2, bigField: marker, totalCards: [] }); // a second history row

    const otherUid = "uid-console-bigdoc-other";
    await merge(otherUid, { completedSessions: 1 });

    const server = createServer(pool, { dataDir: ".", publicBase: "http://localhost:8080", workbenchPatchesDir: "." });
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    try {
      const html = await (await fetch(`http://localhost:${port}/mjolnir/device?uid=${encodeURIComponent(uid)}`)).text();
      assert.ok(!html.includes(marker), "the stored document must never be inlined in the page response");
      assert.ok(html.length < marker.length, "the page's size must not scale with the document size");

      const docRes = await fetch(`http://localhost:${port}/mjolnir/device/doc?uid=${encodeURIComponent(uid)}`);
      assert.equal(docRes.status, 200);
      assert.equal((await docRes.json()).doc.bigField, marker);

      const { rows: historyRows } = await pool.query(
        "SELECT id FROM userdata_history WHERE device_id = $1 ORDER BY at DESC LIMIT 1",
        [uid]
      );
      const historyDocRes = await fetch(
        `http://localhost:${port}/mjolnir/device/doc?uid=${encodeURIComponent(uid)}&historyId=${historyRows[0].id}`
      );
      assert.equal(historyDocRes.status, 200);
      assert.equal((await historyDocRes.json()).doc.bigField, marker);

      // A historyId belonging to a different uid 404s, even though the row exists.
      const { rows: otherHistoryRows } = await pool.query(
        "SELECT id FROM userdata_history WHERE device_id = $1 ORDER BY at DESC LIMIT 1",
        [otherUid]
      );
      const crossUidRes = await fetch(
        `http://localhost:${port}/mjolnir/device/doc?uid=${encodeURIComponent(uid)}&historyId=${otherHistoryRows[0].id}`
      );
      assert.equal(crossUidRes.status, 404);

      // uid itself must be one listAccounts returned, matching the page's own posture.
      const bogusUidRes = await fetch(`http://localhost:${port}/mjolnir/device/doc?uid=uid-that-never-synced`);
      assert.equal(bogusUidRes.status, 404);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });
});

// `factoryDefaults()` stamps two fields with `new Date().toISOString()` at
// call time — comparing a freshly-created doc against a fresh call isn't
// stable to the millisecond, so this normalizes those two fields away
// before a deepEqual against the real fixture.
function factoryDefaults0(doc) {
  const expected = factoryDefaults();
  expected.accountCreationDate = doc.accountCreationDate;
  expected.lastCompletedSession = doc.lastCompletedSession;
  return expected;
}

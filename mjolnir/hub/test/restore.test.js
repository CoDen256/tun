import test from "node:test";
import assert from "node:assert/strict";
import { migrate } from "../src/migrate.js";
import { getPool, closePool, query } from "../src/db.js";
import {
  replace,
  previewRestore,
  restoreToRotation,
  listRestores,
  reconcileRestoreShas,
  recordRestoreRunRequest,
  restoreAnnotation,
  RestoreRefused,
} from "../src/userdata.js";
import { createServer } from "../src/server.js";

// unified-auth 4.1: these tests drive the service directly, which production
// does not allow, so they present the gateway-verified marker the gateway
// would have set. Same preamble as the rest of this suite.
const rawFetch = globalThis.fetch;
globalThis.fetch = (input, init = {}) =>
  rawFetch(input, { ...init, headers: { "X-Tun-Operator": "1", ...(init.headers || {}) } });

const DATABASE_URL = process.env.DATABASE_URL;
const describe = DATABASE_URL ? test : test.skip;

const UID = "uid-restore-1";

// A miniature of the real document's shape (design.md's measurements): one
// deck with both archived and live occurrences of the SAME cards, so "only
// the archived rows are rewritten" is actually exercised rather than
// asserted. `Park` is present-and-true on archived rows and ABSENT on live
// ones, which is how the real export stores it.
function archived(id, side, stage = 200, extra = {}) {
  return {
    ID: id,
    language: side,
    D: "Lexic",
    DECK_ID: "C30",
    A: "N",
    CF: 10,
    Time: 1797497876254,
    Type: "prev",
    Stage: stage,
    Park: true,
    Graduated: true,
    Postponed: true,
    Tag: false,
    AutoTagHit: 0,
    AutoParkHit: 2,
    numberOfReschedulings: 6,
    ...extra,
  };
}

function live(id, side, extra = {}) {
  const c = archived(id, side, 3, extra);
  delete c.Park;
  c.AutoParkHit = 0;
  c.CF = 7;
  c.numberOfReschedulings = 2;
  return c;
}

function fixtureDoc() {
  return {
    completedSessions: 1,
    dailyCards: 10,
    restDays: ["Tu"],
    decksStatus: [{ id: 1 }, { id: 2 }],
    totalCards: [
      archived("C30001", "N"),
      live("C30001", "E"),
      archived("C30002", "N"),
      archived("C30002", "E", 150),
      live("C30003", "N"),
      archived("B04001", "N", 200, { D: "Intermediate verbs", DECK_ID: "B04" }),
    ],
    archivedCards: 999, // deliberately wrong: the restore recomputes both
    inProgressCards: 0,
  };
}

async function reset() {
  await query("DELETE FROM userdata_restores WHERE device_id = $1", [UID]);
  await replace(UID, fixtureDoc());
}

async function currentDoc() {
  const { rows } = await query("SELECT doc, updated_at FROM userdata WHERE device_id = $1", [UID]);
  return rows[0];
}

describe("rotation-restore: the write, its refusals, its record (D1-D5)", async (t) => {
  const pool = getPool();
  await migrate();

  t.after(async () => {
    await query("DELETE FROM userdata_restores WHERE device_id = $1", [UID]);
    await query("DELETE FROM userdata WHERE device_id = $1", [UID]);
    await closePool();
  });

  await t.test("the preview describes the whole resolved set, writes nothing", async () => {
    await reset();
    const before = await currentDoc();
    const p = await previewRestore(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } });
    assert.equal(p.matched, 2);
    assert.equal(p.eligible, 2);
    assert.equal(p.alreadyInRotation, 0);
    assert.equal(p.deckLabel, "C30 Lexic");
    assert.deepEqual(p.tiers, [{ stage: 200, state: "retiredCeiling", label: "retired at ceiling", count: 2 }]);
    assert.equal(p.due.now + p.due.later, 2);
    assert.ok(p.unchangedFields.includes("CF") && p.unchangedFields.includes("Time"));
    assert.equal(p.example.before.Stage, 200);
    assert.equal(p.example.after.Stage, 3);
    assert.equal(p.example.after.AutoParkHit, 1);
    assert.ok(!("Park" in p.example.after));

    const after = await currentDoc();
    assert.deepEqual(after.doc, before.doc);
    assert.deepEqual(after.updated_at, before.updated_at);
  });

  await t.test("three fields are written and nothing else is touched", async () => {
    await reset();
    const before = (await currentDoc()).doc;
    const result = await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    assert.equal(result.restored, 2);
    assert.equal(result.skipped, 0);

    const after = (await currentDoc()).doc;
    for (let i = 0; i < before.totalCards.length; i += 1) {
      const b = before.totalCards[i];
      const a = after.totalCards[i];
      if (b.Stage === 200 && b.D === "Lexic") {
        assert.equal(a.Stage, 3);
        assert.equal(a.AutoParkHit, 1);
        assert.ok(!("Park" in a), "the Park key is removed, never set to false");
        // Every other field byte for byte.
        const { Stage: _s, Park: _p, AutoParkHit: _a, ...restBefore } = b;
        const { Stage: _s2, AutoParkHit: _a2, ...restAfter } = a;
        assert.deepEqual(restAfter, restBefore);
      } else {
        assert.deepEqual(a, b, "a row outside the filter is byte-identical");
      }
    }
  });

  await t.test("a card's already-live sibling occurrence is byte-identical afterwards", async () => {
    await reset();
    const before = (await currentDoc()).doc.totalCards[1]; // live C30001/E
    await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    const after = (await currentDoc()).doc.totalCards[1];
    assert.deepEqual(after, before);
  });

  await t.test("the counters are recomputed with the device's own formula", async () => {
    await reset();
    await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    const doc = (await currentDoc()).doc;
    const parked = doc.totalCards.filter((c) => 1 == c.Park).length; // eslint-disable-line eqeqeq
    const unparked = doc.totalCards.filter((c) => !c.Park).length;
    assert.equal(doc.archivedCards, parked);
    assert.equal(doc.inProgressCards, unparked);
    // Two came back out of four archived (two C30 at 200, one C30 at 150,
    // one B04 at 200), so archived falls by exactly the restored count.
    assert.equal(doc.archivedCards, 2);
    assert.equal(doc.inProgressCards, 4);
  });

  await t.test("a confirmed count that no longer matches writes nothing", async () => {
    await reset();
    const before = await currentDoc();
    await assert.rejects(
      () => restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 7 }),
      (err) => err instanceof RestoreRefused && /the set changed/.test(err.message)
    );
    const after = await currentDoc();
    assert.deepEqual(after.doc, before.doc);
    assert.deepEqual(after.updated_at, before.updated_at);
    const { rows } = await query("SELECT count(*)::int AS n FROM userdata_restores WHERE device_id = $1", [UID]);
    assert.equal(rows[0].n, 0, "a refused restore records nothing either");
  });

  await t.test("an occurrence already at Stage 3 is left untouched, never rewritten", async () => {
    await reset();
    const before = (await currentDoc()).doc;
    // "state: all" over the deck — five of the six rows, two of them live.
    const result = await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic" } }, { expectedCount: 5 });
    assert.equal(result.restored, 3);
    assert.equal(result.skipped, 2);
    const after = (await currentDoc()).doc;
    assert.deepEqual(after.totalCards[1], before.totalCards[1]);
    assert.deepEqual(after.totalCards[4], before.totalCards[4]);
  });

  await t.test("a selection of individual rows refuses when the document moved under it", async () => {
    await reset();
    const before = await currentDoc();
    await assert.rejects(
      () =>
        restoreToRotation(
          UID,
          { scope: "selection", rows: [{ idx: 1, id: "C30001", side: "N", stage: 150 }] },
          { expectedCount: 1 }
        ),
      (err) => err instanceof RestoreRefused && /changed while the page was open/.test(err.message)
    );
    assert.deepEqual((await currentDoc()).updated_at, before.updated_at);

    // The same selection with the identity it actually has does apply.
    const ok = await restoreToRotation(
      UID,
      { scope: "selection", rows: [{ idx: 1, id: "C30001", side: "N", stage: 200 }] },
      { expectedCount: 1 }
    );
    assert.equal(ok.restored, 1);
  });

  await t.test("every restore is recorded, and the record outlives the account's history window", async () => {
    await reset();
    const r = await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    const rows = await listRestores(UID);
    assert.equal(rows.length, 1);
    assert.equal(rows[0].id, r.restoreId);
    assert.equal(rows[0].rowCount, 2);
    assert.equal(rows[0].deckLabel, "C30 Lexic");
    assert.equal(rows[0].sha, null, "no sha until a commit carrying the annotation exists");
    assert.equal(rows[0].annotation, restoreAnnotation({ count: 2, deckLabel: "C30 Lexic", uid: UID, restoreId: r.restoreId }));
    // The subject identifies exactly one restore: it names the row's own id
    // and the account, so a second restore of the same deck and the same
    // size — in this account or any other — cannot produce the same string
    // and cannot be handed this one's commit.
    assert.ok(rows[0].annotation.includes("#" + r.restoreId), rows[0].annotation);
    assert.ok(rows[0].annotation.includes(UID), rows[0].annotation);
    assert.ok(rows[0].annotation.length <= 200, "within the console's own bound");
    assert.equal(rows[0].annotation, rows[0].annotation.replace(/\s+/g, " ").trim(), "already in the form the console sanitises to");

    // The history sweep is irrelevant to it: the record is its own table.
    await query("DELETE FROM userdata_history WHERE device_id = $1", [UID]);
    assert.equal((await listRestores(UID)).length, 1);
  });

  await t.test("the sha is resolved by matching the annotation against the archive's commit subjects", async () => {
    await reset();
    const r = await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    await recordRestoreRunRequest(r.restoreId, { state: "requested", runId: "20261220T143800Z" });

    const nowEpoch = Math.floor(Date.now() / 1000);

    // Nothing matching: the row stays "not yet committed" rather than
    // acquiring somebody else's commit.
    assert.equal(await reconcileRestoreShas(UID, [{ sha: "deadbeef", epoch: nowEpoch, subject: "backup 2026-12-20T14:00:00Z" }]), 0);
    assert.equal((await listRestores(UID))[0].sha, null);

    // Nor a commit that predates the restore, even with the right subject:
    // a repeated restore of the same deck produces the same annotation, and
    // the earlier run's commit is not this restore's.
    assert.equal(await reconcileRestoreShas(UID, [{ sha: "0ldc0m1t", epoch: nowEpoch - 86400, subject: r.annotation }]), 0);
    assert.equal((await listRestores(UID))[0].sha, null);

    assert.equal(await reconcileRestoreShas(UID, [{ sha: "9f2c41d0", epoch: nowEpoch, subject: r.annotation }]), 1);
    assert.equal((await listRestores(UID))[0].sha, "9f2c41d0");
    // Idempotent: a second pass over the same commits changes nothing.
    assert.equal(await reconcileRestoreShas(UID, [{ sha: "9f2c41d0", epoch: nowEpoch, subject: r.annotation }]), 0);
  });

  await t.test("an unreachable backup-console is recorded as a reason, not as a failure", async () => {
    await reset();
    const r = await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    await recordRestoreRunRequest(r.restoreId, { state: "unavailable", reason: "could not reach backup-console" });
    const row = (await listRestores(UID))[0];
    assert.equal(row.runState, "unavailable");
    assert.equal(row.sha, null);
    // And the restore itself still happened.
    assert.equal((await currentDoc()).doc.totalCards[0].Stage, 3);
  });
});

describe("rotation-restore: the HTTP route (5.5)", async (t) => {
  const pool = getPool();
  await migrate();

  t.after(async () => {
    await query("DELETE FROM userdata_restores WHERE device_id = $1", [UID]);
    await query("DELETE FROM userdata WHERE device_id = $1", [UID]);
    await closePool();
  });

  await t.test("preview, apply, refusal and the uid restriction", async () => {
    await reset();
    const server = createServer(pool, { dataDir: ".", publicBase: "http://localhost:8080", workbenchPatchesDir: "." });
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    const post = (body) =>
      fetch(`http://localhost:${port}/mjolnir/device/restore`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    try {
      // An account `listAccounts()` never returned is a 404, exactly like
      // every other account-scoped route on this page.
      const unknown = await post({ uid: "uid-not-an-account", mode: "preview", scope: "filter", filter: {} });
      assert.equal(unknown.status, 404);

      const preview = await post({ uid: UID, mode: "preview", scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } });
      assert.equal(preview.status, 200);
      assert.equal((await preview.json()).eligible, 2);

      const mismatch = await post({ uid: UID, mode: "apply", scope: "filter", expectedCount: 99, filter: { deck: "Lexic", state: "retiredCeiling" } });
      assert.equal(mismatch.status, 409);
      assert.match((await mismatch.json()).error, /the set changed/);

      const applied = await post({ uid: UID, mode: "apply", scope: "filter", expectedCount: 2, filter: { deck: "Lexic", state: "retiredCeiling" } });
      assert.equal(applied.status, 200);
      const body = await applied.json();
      assert.equal(body.restored, 2);
      assert.match(body.annotation, /^userdata: restore #\d+ uid-restore-1 — 2 occurrences of C30 Lexic to rotation$/);

      // F4: the confirmed count is MANDATORY on apply. Omitting it used to
      // skip the guard altogether and write whatever the filter matched.
      const unguarded = await post({ uid: UID, mode: "apply", scope: "filter", filter: { deck: "Lexic" } });
      assert.equal(unguarded.status, 400);
      assert.match((await unguarded.json()).error, /expectedCount is required/);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  await t.test("the Sync page carries the selection column, the bulk bar and the Restores panel", async () => {
    await reset();
    await restoreToRotation(UID, { scope: "filter", filter: { deck: "Lexic", state: "retiredCeiling" } }, { expectedCount: 2 });
    const server = createServer(pool, { dataDir: ".", publicBase: "http://localhost:8080", workbenchPatchesDir: "." });
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    try {
      const html = await (await fetch(`http://localhost:${port}/mjolnir/device?uid=${UID}&restored=2&restoredDeck=C30%20Lexic`)).text();
      assert.ok(html.includes('id="select-page"'), "header select-all");
      assert.ok(html.includes('class="row-cb"'), "per-row checkboxes");
      assert.ok(html.includes('id="bulk-bar"'), "bulk action bar");
      assert.ok(html.includes('id="select-all-strip"'), "the select-all-matching strip");
      assert.ok(html.includes("Bring back to rotation"));
      assert.ok(html.includes("pull cloud progress on the phone"), "the success banner's required next action");
      assert.ok(html.includes(">Restores<"), "the Restores panel");
      assert.ok(html.includes("not yet committed"), "a restore with no sha yet says so");
      assert.ok(html.includes("download the complete document"), "the raw document download link");
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  await t.test("the raw-document routes are bounded, complete on demand, and JSON when the database is gone", async () => {
    await reset();
    const server = createServer(pool, { dataDir: ".", publicBase: "http://localhost:8080", workbenchPatchesDir: "." });
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    const base = `http://localhost:${port}/mjolnir/device/doc?uid=${UID}`;
    try {
      const summary = await (await fetch(`${base}&view=summary`)).json();
      const totalCards = summary.fields.find((f) => f.key === "totalCards");
      assert.equal(totalCards.length, 6);
      assert.equal(totalCards.expandable, true);
      assert.equal(totalCards.value, undefined, "the array itself is never inlined");
      assert.equal(summary.fields.find((f) => f.key === "decksStatus").expandable, true);
      assert.equal(summary.fields.find((f) => f.key === "dailyCards").value, 10);

      const slice = await (await fetch(`${base}&path=totalCards&offset=2&limit=2`)).json();
      assert.equal(slice.length, 6);
      assert.equal(slice.offset, 2);
      assert.equal(slice.items.length, 2);
      assert.equal(slice.items[0].ID, "C30002");

      const notAnArray = await fetch(`${base}&path=dailyCards`);
      assert.equal(notAnArray.status, 400);

      const download = await fetch(`${base}&download=1`);
      assert.equal(download.status, 200);
      assert.match(download.headers.get("content-disposition"), /attachment; filename="userdata-/);
      const text = await download.text();
      assert.equal(Number(download.headers.get("content-length")), Buffer.byteLength(text));
      assert.equal(JSON.parse(text).totalCards.length, 6);

      // The DEFAULT is still the whole document — the history and archived
      // -version expanders depend on that shape and are not changed here.
      const full = await (await fetch(base)).json();
      assert.equal(full.doc.totalCards.length, 6);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });

  await t.test("a database outage answers these JSON routes with JSON, not the 503 HTML shell (4.5)", async () => {
    // `/mjolnir/device/doc` is in DB_BACKED but failed `wantsJson()`, which
    // matches only `/api/` or `.json` — so the expander's fetch() used to
    // receive the whole 503 page and could only report a parse error.
    const boot = { dbReady: () => false, lastError: () => "postgres is stopped" };
    const server = createServer(pool, { dataDir: ".", publicBase: "http://localhost:8080", workbenchPatchesDir: "." }, boot);
    await new Promise((resolve) => server.listen(0, resolve));
    const port = server.address().port;
    try {
      for (const path of ["/mjolnir/device/doc?uid=x", "/mjolnir/device/restore"]) {
        const res = await fetch(`http://localhost:${port}${path}`);
        assert.equal(res.status, 503);
        assert.match(res.headers.get("content-type"), /application\/json/);
        assert.match((await res.json()).error, /database unavailable/);
      }
      // The page itself still degrades as HTML, as it always did.
      const page = await fetch(`http://localhost:${port}/mjolnir/device`);
      assert.equal(page.status, 503);
      assert.match(page.headers.get("content-type"), /text\/html/);
    } finally {
      await new Promise((resolve) => server.close(resolve));
    }
  });
});

import test from "node:test";
import assert from "node:assert/strict";
import { renderSyncHistoryPanel } from "../src/syncTimeline.js";

const NOW = Date.now();
const sync = (id, hoursAgo) => ({ id, at: new Date(NOW - hoursAgo * 3600e3), title: "Synced", detail: [] });
const commit = (short, hoursAgo) => ({
  sha: short.repeat(6), short, epoch: Math.floor(NOW / 1000 - hoursAgo * 3600), subject: "backup",
  added: 1, deleted: 1, cardsAdded: 0, cardsRemoved: 0, fields: {}, created: false,
});
const render = (opts) => renderSyncHistoryPanel({
  uid: "u1", retentionHours: 48, recentLimit: 50, ...opts,
  archive: { ok: true, present: true, commits: opts.commits },
});
const merged = (html) => [...html.matchAll(/merged <b>([^<]+)<\/b>/g)].map((m) => m[1]);

test("a commit whose predecessor is older than the window states a minimum", () => {
  const html = render({ recent: [sync(1, 40)], commits: [commit("bbbbbbb", 30), commit("aaaaaaa", 54)] });
  assert.deepEqual(merged(html), ["at least 1 PATCH"]);
});

test("a commit with no listed predecessor states a minimum", () => {
  const html = render({ recent: [sync(1, 40)], commits: [commit("bbbbbbb", 30)] });
  assert.deepEqual(merged(html), ["at least 1 PATCH"]);
});

test("a commit whose period is fully visible states an exact count", () => {
  const html = render({
    recent: [sync(3, 7), sync(2, 8), sync(1, 9)],
    commits: [commit("bbbbbbb", 6), commit("aaaaaaa", 30)],
  });
  assert.deepEqual(merged(html), ["3 PATCHes", "3 PATCHes", "3 PATCHes"]);
});

test("a list cut short at 50 rows only vouches for the time back to its oldest row", () => {
  // 50 syncs, 10h..14.9h ago. The first commit's period (20h..12h) starts
  // before the oldest of them; the second's (12h..9h) does not.
  const recent = Array.from({ length: 50 }, (_, i) => sync(50 - i, 10.05 + i * 0.1));
  const commits = [commit("ccccccc", 9), commit("bbbbbbb", 12), commit("aaaaaaa", 20)];
  assert.deepEqual([...new Set(merged(render({ recent, commits })))], ["20 PATCHes", "at least 30 PATCHes"]);

  // One row fewer was not cut, so the same period is known in full.
  assert.deepEqual([...new Set(merged(render({ recent: recent.slice(0, 49), commits })))], ["20 PATCHes", "29 PATCHes"]);
});

test("a detail without a value renders as its label alone", () => {
  const entry = { ...sync(1, 1), detail: [{ label: "no earlier sync to compare with", text: "", up: null }] };
  assert.match(render({ recent: [entry], commits: [] }), /<span>no earlier sync to compare with<\/span>/);
});

import { query, getPool } from "./db.js";
import { stripHtml } from "../../src/deckData.js";

// D-S2: the shim's `.get()` must never report a document as not existing —
// every write method in mod 2080 is unconditionally gated on `doc.exists`
// with no `else`, so a false negative here silently and permanently blocks
// every future sync. `getOrCreate` is the one place that guarantee lives:
// auto-creates a row with factory defaults on first touch and always
// returns a document, never "missing".
//
// Copied literally from mod 2080's own `S()` (base/smali.mjolnir.merged/
// assets/index.android.bundle.exploded/2080.js) — not paraphrased, per
// task 1.3. `accountCreationDate`/`lastCompletedSession` are ISO strings
// here (JSON has no Date type); the shim's `data()` wraps them back into
// `.toDate()`-bearing objects client-side (D-S3).
export function factoryDefaults() {
  const now = new Date().toISOString();
  return {
    completedSessions: 0,
    totalCards: [],
    gameDecks: [],
    lastDeckPulled: -1,
    restDays: [],
    dailyCards: 15,
    reminderSetting: [
      { days: ["Mo", "Tu", "We", "Th", "Fr"], hour: "08", minute: "00" },
      { days: ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"], hour: "16", minute: "30" },
    ],
    decksStatus: [],
    selectedApproach: [],
    hasSeenMjolnirWay: { firstPage: false, lastPage: false },
    surveyAnswers: [],
    accountCreationDate: now,
    archivedCards: 0,
    inProgressCards: 0,
    hasSeenPaywall: false,
    firstSessionsCompleted: [],
    lastCompletedSession: now,
    acquisitionSource: null,
    marketingSurveySeen: false,
  };
}

// Returns `{ doc, created }` — `created` is true only the very first time a
// given device id is seen, for callers (the GET route) that want to report
// it; the document itself is identical either way.
export async function getOrCreate(deviceId) {
  const { rows } = await query("SELECT doc FROM userdata WHERE device_id = $1", [deviceId]);
  if (rows.length > 0) return { doc: rows[0].doc, created: false };

  const doc = factoryDefaults();
  await query(
    `INSERT INTO userdata (device_id, doc) VALUES ($1, $2)
     ON CONFLICT (device_id) DO NOTHING`,
    [deviceId, doc]
  );
  // A concurrent first-touch could have beaten this insert (ON CONFLICT DO
  // NOTHING) — re-read rather than assume this call's own doc won, so two
  // racing requests always agree on the same stored document.
  const { rows: after } = await query("SELECT doc FROM userdata WHERE device_id = $1", [deviceId]);
  return { doc: after[0].doc, created: true };
}

async function writeHistory(client, deviceId, doc) {
  await client.query("INSERT INTO userdata_history (device_id, doc) VALUES ($1, $2)", [deviceId, doc]);
}

// `.ref.update(patch)` — field-merge, not replace (D-S3). Auto-creates via
// `getOrCreate` first, matching every mod 2080 write method's own
// `.get()`-then-write ordering (D-S2's "no ordering gap to protect
// against" reasoning).
// SECOND WRITER, ONE LOCK (rotation-restore D4). `mjolnir-sync` calls this on
// every device PATCH and hub now calls it too, for a restore. Nothing about
// that is new machinery: the `SELECT … FOR UPDATE` above the spread is
// already what serialises two writers of one JSONB document, and it is the
// reason a restore can be implemented here rather than as a second, parallel
// write path.
//
// TWO OPTIONAL EXTENSIONS, both inert for every existing caller (mjolnir-sync
// passes a plain object and no options, and must keep behaving byte for byte
// as it did — it is the device plane):
//
//   `patch` may be a FUNCTION `(current, client) => patchObject`. It runs
//   INSIDE the transaction, after the row is locked, on the same client — so
//   a patch computed from the document's current contents is computed from
//   the contents this transaction is going to overwrite, not from a read
//   that happened before the lock. Throwing from it rolls the whole
//   transaction back and writes nothing, which is how a refused restore
//   refuses.
//
//   `onWritten(client, next, current)` runs inside the same transaction after
//   the upsert and the history row, so a caller can record provenance
//   atomically with the write it describes — a restore record that exists
//   without its write, or a write without its record, would be worse than
//   either.
export async function merge(deviceId, patch, { onWritten = null } = {}) {
  const client = await getPool().connect();
  try {
    await client.query("BEGIN");
    const { rows } = await client.query("SELECT doc FROM userdata WHERE device_id = $1 FOR UPDATE", [deviceId]);
    const current = rows.length > 0 ? rows[0].doc : factoryDefaults();
    const resolved = typeof patch === "function" ? await patch(current, client) : patch;
    const next = { ...current, ...resolved };
    await client.query(
      `INSERT INTO userdata (device_id, doc, updated_at) VALUES ($1, $2, now())
       ON CONFLICT (device_id) DO UPDATE SET doc = $2, updated_at = now()`,
      [deviceId, next]
    );
    await writeHistory(client, deviceId, next);
    if (onWritten) await onWritten(client, next, current);
    await client.query("COMMIT");
    return next;
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
}

// `.ref.set(doc)` — full create/overwrite (D-S3). Rarely reached now that
// GET auto-creates, but `initUserData()` can still take this path.
export async function replace(deviceId, doc) {
  const client = await getPool().connect();
  try {
    await client.query("BEGIN");
    await client.query(
      `INSERT INTO userdata (device_id, doc, updated_at) VALUES ($1, $2, now())
       ON CONFLICT (device_id) DO UPDATE SET doc = $2, updated_at = now()`,
      [deviceId, doc]
    );
    await writeHistory(client, deviceId, doc);
    await client.query("COMMIT");
    return doc;
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
}

// `.ref.delete()` — still writes a final `userdata_history` row (D-S5:
// "last-write-wins storage is not a backup" extends to deletion too).
export async function remove(deviceId) {
  const client = await getPool().connect();
  try {
    await client.query("BEGIN");
    await client.query("DELETE FROM userdata WHERE device_id = $1", [deviceId]);
    await writeHistory(client, deviceId, null);
    await client.query("COMMIT");
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
}

// ---- userdata-console: the queries behind the Device sync page ----
//
// Read-only down to `restoreToRotation` below, which is the one write this
// console makes (rotation-restore D5 narrows the page's read-only guarantee
// rather than dropping it).

// Every distinct account (uid) ever seen — `userdata.device_id` is the uid
// column despite its name (D-S1; never renamed, D-C1's smaller-diff
// reasoning extends to this pre-existing column too).
export async function listAccounts() {
  const { rows } = await query("SELECT device_id AS uid FROM userdata ORDER BY device_id");
  return rows.map((r) => r.uid);
}

// Every distinct `D` (deck title) value appearing in this account's own
// `totalCards` — the toolbar's deck filter is populated from this, not
// from the `decks` table (D-UP3). Same lateral-join shape as
// `perCardProgress`, with no filters applied.
export async function distinctDeckTitles(uid) {
  const { rows } = await query(
    `SELECT DISTINCT t.card->>'D' AS deck
     FROM userdata u, jsonb_array_elements(u.doc->'totalCards') WITH ORDINALITY AS t(card, idx)
     WHERE u.device_id = $1 AND t.card->>'D' IS NOT NULL
     ORDER BY deck`,
    [uid]
  );
  return rows.map((r) => r.deck);
}

// D-UP5: `Stage` is a four-valued retirement tier (findings.md R3), not a
// climbing ladder — these are the only two places that mapping is spelled
// out, shared between the SQL filter below and server.js's status pill so
// neither can drift from the other.
export const STATE_STAGE = { inRotation: 3, retiredCeiling: 200, parkedEarly: 150, parkedDormant: 100 };
export const STATE_LABELS = {
  inRotation: "in rotation",
  retiredCeiling: "retired at ceiling",
  parkedEarly: "parked early",
  parkedDormant: "parked early, dormant",
};
const STAGE_TO_STATE = new Map(Object.entries(STATE_STAGE).map(([state, stage]) => [stage, state]));
export function stateForStage(stage) {
  return STAGE_TO_STATE.get(stage) || null;
}

// D-UP1: columns a sort/filter is allowed to touch — a closed enumeration
// of SQL expressions over the jsonb element, never a caller-supplied
// column name. Deliberately excludes bundle-derived columns (content, the
// deck's display title, the status pill) since those aren't stored scalars
// the lateral join can sort on.
const SORT_COLUMNS = {
  id: "t.card->>'ID'",
  side: "t.card->>'language'",
  deck: "t.card->>'D'",
  stage: "(t.card->>'Stage')::numeric",
  interval: "(t.card->>'CF')::numeric",
  nextDue: "(t.card->>'Time')::numeric",
  reschedules: "(t.card->>'numberOfReschedulings')::numeric",
};

export const PAGE_SIZES = [25, 50, 100, 200];

// Finds every card id in `index.cardById` whose bundle-derived N content
// (HTML stripped) contains `needle` — the bundle-side half of the `q`
// filter's two-pronged search (D-UP6); the id-substring half is a plain
// SQL predicate applied alongside this in `perCardProgress`.
function matchCardIdsByContent(index, needle) {
  if (!index) return [];
  const lower = needle.toLowerCase();
  const ids = [];
  for (const card of index.cardById.values()) {
    if (stripHtml(card.N || "").toLowerCase().includes(lower)) ids.push(card.ID);
  }
  return ids;
}

// D-UP1: pages, sorts and filters `totalCards` in SQL via
// `jsonb_array_elements(...) WITH ORDINALITY`, rather than reading the
// whole array into Node — the same query shape (minus LIMIT) is also the
// COUNT(*), so paging and the reported total can never drift from one
// another. `opts.cardIndex` (from `cardText.js`'s `cardIndex()`) supplies
// the published bundle's card/deck text for stock cards and for the
// bundle-side half of `q`; omitting it degrades Content/Deck gracefully,
// it never throws.
// THE FILTER, IN ONE PLACE (rotation-restore D3). The table shows a set, the
// confirmation dialog describes that same set, and the restore rewrites that
// same set — and the only thing that can make those three agree is them
// resolving one predicate rather than three copies of it. So the WHERE
// clause moved out of `perCardProgress` into here, and `restoreToRotation`
// re-runs it inside its own write transaction. A filter that drifted between
// what the operator confirmed and what the write matched is precisely the
// failure the confirmed row count exists to catch; this is how it is made
// unlikely in the first place rather than merely detectable.
//
// Returns `{ whereSql, params }` where `$1` is always the uid.
function progressFilterSql(uid, { deck = "", side = "", state = "", flag = "", q = "", cardIndex = null } = {}) {
  const conditions = ["u.device_id = $1"];
  const params = [uid];

  if (deck) {
    params.push(deck);
    conditions.push(`t.card->>'D' = $${params.length}`);
  }
  // D-UP6: an unrecognised filter value is ignored, never an error.
  if (["N", "E", "A"].includes(side)) {
    params.push(side);
    conditions.push(`t.card->>'language' = $${params.length}`);
  }
  if (Object.prototype.hasOwnProperty.call(STATE_STAGE, state)) {
    params.push(STATE_STAGE[state]);
    conditions.push(`(t.card->>'Stage')::numeric = $${params.length}`);
  }
  if (flag === "tag") {
    conditions.push(`(t.card->>'Tag')::boolean = true`);
  } else if (flag === "panic") {
    // R6: `Panic`'s presence, not its value (it's always 0), is the signal.
    conditions.push(`t.card ? 'Panic'`);
  }
  if (q && q.trim()) {
    const needle = q.trim();
    const contentMatchedIds = matchCardIdsByContent(cardIndex, needle);
    params.push(`%${needle}%`);
    const idLikeParam = params.length;
    params.push(contentMatchedIds);
    const idsParam = params.length;
    conditions.push(`(t.card->>'ID' ILIKE $${idLikeParam} OR t.card->>'ID' = ANY($${idsParam}))`);
  }

  return { whereSql: conditions.join(" AND "), params };
}

const PROGRESS_FROM = `FROM userdata u, jsonb_array_elements(u.doc->'totalCards') WITH ORDINALITY AS t(card, idx)`;

export async function perCardProgress(uid, opts = {}) {
  const { page = 1, size = 25, sort = "", dir = "asc", cardIndex = null } = opts;
  const { whereSql, params } = progressFilterSql(uid, opts);

  // Default sort is the array's own ordinality — the device's own
  // presentation order — and every other sort appends it as a tiebreaker
  // so paging stays stable across a column with repeated values.
  const sortExpr = SORT_COLUMNS[sort] || null;
  const dirSql = dir === "desc" ? "DESC" : "ASC";
  const orderSql = sortExpr ? `${sortExpr} ${dirSql}, t.idx ASC` : `t.idx ASC`;

  // `PAGE_SIZES` is only the toolbar's own preset list (enforced by the
  // route, for a consistent <select>) — the query itself accepts any
  // reasonable size, just clamped to a sane range.
  const sizeNum = Math.min(500, Math.max(1, Math.trunc(Number(size)) || 50));
  const pageNum = Math.max(1, Math.trunc(Number(page)) || 1);
  const offset = (pageNum - 1) * sizeNum;

  const fromSql = `${PROGRESS_FROM} WHERE ${whereSql}`;

  const { rows: countRows } = await query(`SELECT count(*) ${fromSql}`, params);
  const total = Number(countRows[0].count);

  const { rows } = await query(
    `SELECT t.card, t.idx ${fromSql} ORDER BY ${orderSql} LIMIT $${params.length + 1} OFFSET $${params.length + 2}`,
    [...params, sizeNum, offset]
  );
  // rotation-restore D3: the array ORDINALITY travels with the row. A
  // selection of individual rows (as opposed to "everything matching this
  // filter") is carried as these positions, and the write re-verifies the
  // occupant of each one before touching it — see `restoreToRotation`.
  const records = rows.map((r) => ({ ...r.card, __idx: Number(r.idx) }));

  const idsOnPage = records.map((c) => c.ID);
  let dbContentById = new Map();
  if (idsOnPage.length > 0) {
    // D-UP2: `card_content` (hub-minted cards) wins over the bundle for any
    // id present in both — it may be newer than the last publish.
    const { rows: contentRows } = await query("SELECT card_id, n FROM card_content WHERE card_id = ANY($1)", [idsOnPage]);
    dbContentById = new Map(contentRows.map((r) => [r.card_id, r.n]));
  }

  const resultRows = records.map((c) => {
    const dbContent = dbContentById.get(c.ID);
    const bundleCard = cardIndex ? cardIndex.cardById.get(c.ID) : undefined;
    const content = dbContent ?? bundleCard?.N ?? null;
    const contentSource = dbContent != null ? "db" : bundleCard ? "bundle" : null;
    const deckTitleUpper = c.D ?? null;
    const deckTitle = (deckTitleUpper && cardIndex?.deckTitleByUpper.get(deckTitleUpper)) || deckTitleUpper;
    return {
      idx: c.__idx,
      id: c.ID,
      content,
      contentSource,
      side: c.language, // the stored direction letter (N/E/A) — findings.md C1
      deckTitle,
      stage: c.Stage,
      state: stateForStage(c.Stage),
      interval: typeof c.CF === "number" ? c.CF : null, // R2: days, not a percentage
      nextDueAt: c.Time ? new Date(c.Time) : null, // R1: next-due, not last-touched
      reschedules: c.numberOfReschedulings ?? null,
      tag: !!c.Tag,
      panic: Object.prototype.hasOwnProperty.call(c, "Panic"),
      autoParkHit: c.AutoParkHit ?? null,
      type: c.Type,
    };
  });

  return { rows: resultRows, total };
}

// Reads the account's current document in full — only called on demand
// (D-UP4) by the `/mjolnir/device/doc` route, never inlined into the page.
export async function userdataDoc(uid) {
  const { rows } = await query("SELECT doc FROM userdata WHERE device_id = $1", [uid]);
  return rows.length ? rows[0].doc : null;
}

// Same, for one `userdata_history` row — `historyId` must belong to `uid`,
// matching the route's uid-restricted posture. Returns `undefined` (not
// `null`) when no such row exists, since a deletion's history row
// legitimately stores `doc: null` (D-S5) and the two must stay
// distinguishable to the caller.
export async function historyDoc(uid, historyId) {
  const { rows } = await query("SELECT doc FROM userdata_history WHERE id = $1 AND device_id = $2", [historyId, uid]);
  return rows.length ? rows[0].doc : undefined;
}

// Summarizes one `userdata_history` row against its predecessor — session-
// count delta, totalCards-length delta, or (when neither changed) which
// other top-level fields differ. There is no stored event-type/provenance
// tag (D-S5 only ever records the resulting document, not which mod 2080
// method produced it), so the title is inferred from what actually changed,
// not a literal replay of which screen caused it.
//
// `undefined` AND `null` ARE DIFFERENT PREDECESSORS. `undefined` means no
// earlier row is stored — swept, or this is the account's very first sync,
// which cannot be told apart — so there is nothing to measure against, and
// reporting the document's totals as this sync's change would be false.
// `null` is a stored deletion: the account really was empty, so comparing
// with an empty document is true.
function summarizeDelta(doc, prevDoc) {
  if (doc === null) return { title: "Account deleted", detail: [] };
  if (prevDoc === undefined) {
    return { title: "Synced", detail: [{ label: "no earlier sync to compare with", text: "", up: null }] };
  }
  const prev = prevDoc || {};
  const detail = [];

  const sessionsChanged = prev.completedSessions !== doc.completedSessions;
  const cardsDelta = (doc.totalCards?.length ?? 0) - (prev.totalCards?.length ?? 0);

  if (sessionsChanged) {
    detail.push({
      label: "completedSessions",
      text: `${prev.completedSessions ?? "—"} → ${doc.completedSessions}`,
      up: (doc.completedSessions ?? 0) > (prev.completedSessions ?? 0),
    });
  }
  if (cardsDelta !== 0) {
    detail.push({ label: "totalCards", text: `${cardsDelta > 0 ? "+" : ""}${cardsDelta}`, up: cardsDelta > 0 });
  }

  if (sessionsChanged && cardsDelta !== 0) return { title: "Session completed", detail };
  if (sessionsChanged) return { title: "Progress updated", detail };
  if (cardsDelta !== 0) return { title: "Cards updated", detail };

  const changedKeys = Object.keys(doc).filter((k) => JSON.stringify(doc[k]) !== JSON.stringify(prev[k]));
  if (changedKeys.length > 0) {
    return {
      title: "Settings updated",
      detail: changedKeys.slice(0, 4).map((k) => ({ label: k, text: "changed", up: null })),
    };
  }
  return { title: "Synced", detail: [] };
}

// THE RETENTION WINDOW (userdata-git-history, design §8). 48 hours, chosen so
// that "what did the phone do yesterday evening" is always answerable at full
// fidelity, with the table bounded at roughly a day's syncs plus margin
// (~16 PATCHes/day observed, so ~30 rows). It is NOT an operator-tuned
// setting — if it ever needs tuning that is a backlog item, not a hidden knob
// — and it is declared ONCE, here, because the sweep that deletes outside it
// and the console tier that renders inside it must mean the same thing by it.
export const HISTORY_RETENTION_HOURS = 48;

// `limit + 1` rows are fetched so the oldest row returned still has its real
// predecessor to diff against, when one is stored; that extra row is used
// only for the diff, never returned itself.
//
// `sinceHours` bounds the RECENT TIER to the retention window. The
// predecessor row is deliberately allowed to fall OUTSIDE the window: the
// oldest in-window entry still needs something to be a delta against.
// `sweepHistory` keeps exactly that row (the newest one past its cutoff) for
// this purpose; it is a baseline and is never listed.
export async function historyDeltas(uid, { limit = 20, sinceHours = null } = {}) {
  const { rows } = await query(
    "SELECT id, doc, at FROM userdata_history WHERE device_id = $1 ORDER BY at DESC, id DESC LIMIT $2",
    [uid, limit + 1]
  );
  const cutoff = sinceHours === null ? null : Date.now() - sinceHours * 3600 * 1000;
  // D-UP4: the diff still needs each row's full doc, but the full doc
  // itself is never part of the returned object — the raw document is
  // fetched separately, on demand, via `historyDoc`.
  const out = [];
  for (let i = 0; i < Math.min(limit, rows.length); i += 1) {
    const row = rows[i];
    if (cutoff !== null && new Date(row.at).getTime() < cutoff) break;
    out.push({ id: row.id, at: row.at, ...summarizeDelta(row.doc, rows[i + 1]?.doc) });
  }
  return out;
}

// The newest history row for an account regardless of the window — so a page
// with an EMPTY window can say "last PATCH on record: <when>, swept" instead
// of looking broken (criterion 42). Returns null when the account has never
// written one.
export async function latestHistoryAt(uid) {
  const { rows } = await query(
    "SELECT at FROM userdata_history WHERE device_id = $1 ORDER BY at DESC LIMIT 1",
    [uid]
  );
  return rows.length ? rows[0].at : null;
}

// ---- the retention sweep (userdata-git-history task 5) --------------------
//
// THE IRREVERSIBLE HALF OF THIS CHANGE. A deleted history row is gone; an
// un-excluded dump is merely large. Everything below is written from that
// asymmetry.
//
// THE RULE: delete a row only when ALL THREE are true — it is older than the
// retention window, the committed archive already covers its period, AND it is
// not the account's newest row past that cutoff.
//
// The third keeps one row per account as the baseline `historyDeltas`
// compares the oldest visible sync with. The second is what stops the sweep
// outrunning the archive, and it is deliberately written so that every uncertain answer means "delete nothing":
// `coverage(uid)` returns null when the archive is unreachable, when nothing
// has been archived for that account, and when it cannot be parsed. A backup
// service that has been down for a week therefore holds the sweep off for a
// week, and the table grows — which is the correct failure, because the
// alternative is deleting the only copy of a period nothing archived.
//
// IDEMPOTENT BY CONSTRUCTION: the predicate depends only on the cutoff and
// the stored rows, and the baseline it spares is still the newest row past the
// cutoff after the delete. So a second run with no new syncs and no row
// crossing the cutoff deletes nothing.
export async function sweepHistory({ coverage, retentionHours = HISTORY_RETENTION_HOURS } = {}) {
  if (typeof coverage !== "function") {
    // Refused rather than defaulted. A sweep with no way to ask what the
    // archive covers is exactly the thing this guard exists to prevent, and
    // "no archive client configured" must never silently become "delete
    // everything older than the window".
    return { ran: false, reason: "no archive coverage source was supplied — refusing to sweep", deleted: 0, accounts: [] };
  }

  const windowCutoff = new Date(Date.now() - retentionHours * 3600 * 1000);
  const { rows: uidRows } = await query("SELECT DISTINCT device_id FROM userdata_history");

  const accounts = [];
  let deleted = 0;
  for (const { device_id: uid } of uidRows) {
    const covered = await coverage(uid);
    if (covered === null || covered === undefined) {
      accounts.push({ uid, deleted: 0, held: true, reason: "the archive does not cover this account (absent, empty or unreachable)" });
      continue;
    }
    // The EARLIER of the two bounds. The window alone would outrun a stale
    // archive; the archive alone would delete rows the operator can still
    // usefully see at full fidelity.
    const archiveCutoff = new Date(covered * 1000);
    const cutoff = archiveCutoff < windowCutoff ? archiveCutoff : windowCutoff;
    const { rowCount } = await query(
      `DELETE FROM userdata_history
        WHERE device_id = $1 AND at < $2
          AND id <> (SELECT id FROM userdata_history
                      WHERE device_id = $1 AND at < $2
                      ORDER BY at DESC, id DESC LIMIT 1)`,
      [uid, cutoff]
    );
    deleted += rowCount || 0;
    accounts.push({
      uid,
      deleted: rowCount || 0,
      held: false,
      cutoff: cutoff.toISOString(),
      boundedBy: archiveCutoff < windowCutoff ? "archive" : "window",
    });
  }

  return { ran: true, deleted, retentionHours, windowCutoff: windowCutoff.toISOString(), accounts };
}

// ---- rotation-restore: the one write this console makes ------------------
//
// EVERYTHING BELOW IS THE SMALLEST EDIT THAT PRODUCES A REVIEWABLE CARD.
// The recipe is three fields and is fixed by design D1 — `Stage → 3`, the
// `Park` key REMOVED (not set false: an occurrence that was never archived
// carries no `Park` key at all, and reproducing the real shape is the whole
// point), `AutoParkHit → 1` (findings R4: it counts reviews survived at the
// deck's `MaxInterval` and the occurrence retires at `AutoHammerCount` = 2,
// so 1 is "one good review from retiring again", which is what was asked
// for, and it is an attested native state — 257 live rows carry it, while
// `Stage 3` with `AutoParkHit 2` occurs nowhere in the real document).
//
// EVERY OTHER FIELD IS UNTOUCHED, and `Time` most deliberately of all: the
// stored due dates of the operator's 149 C30 rows span eighteen days, so
// keeping them delivers the restored cards as a drip rather than stacking
// all of them onto one day. The confirmation dialog states that distribution
// before anything is written.
const RESTORED_STAGE = STATE_STAGE.inRotation; // 3
const RESTORED_AUTO_PARK_HIT = 1;

// ELIGIBILITY IS A POSITIVE TEST, NOT `!== 3`. `Number(undefined) !== 3` is
// true, so a card that carries no `Stage` key at all used to read as
// "archived, restore it" and would have been rewritten to Stage 3 /
// AutoParkHit 1 on the strength of a missing field. No such row exists in the
// real document; the guard is here so that one appearing cannot be silently
// adopted into rotation.
function isArchivedCard(card) {
  const stage = Number(card?.Stage);
  return Number.isFinite(stage) && stage !== RESTORED_STAGE;
}

// A refusal is a FIRST-CLASS ANSWER, not a crash. Every path that declines to
// write throws one of these from inside the transaction, so the rollback is
// the same machinery as any other error, and the route answers 409 with the
// reason rather than a 500 with a stack.
export class RestoreRefused extends Error {
  constructor(reason, detail = {}) {
    super(reason);
    this.name = "RestoreRefused";
    this.detail = detail;
  }
}

// The two selection shapes (D3).
//
//   { scope: "filter", filter: {...} }      every occurrence matching the
//                                           table's own filter, however many
//                                           pages it spans
//   { scope: "selection", rows: [{idx,id,side,stage}, ...] }
//                                           specific rows the operator ticked
//
// The filter scope is the one that matters: the operator's target set is 149
// rows over three pages, and shipping 149 ids from a browser would make the
// write depend on what that browser happened to have loaded. The selection
// scope exists because the table has per-row checkboxes and a within-page
// subset is a legitimate thing to want; it carries the array ORDINALITY of
// each row, and every one of those positions is re-verified against the id,
// side and stage the browser believed was there before anything is written.
// The five filter keys and NOTHING ELSE. The published bundle's card index
// travels alongside rather than inside the filter, because the filter is
// also what gets STORED on the restore record — a `cardIndex` that found its
// way into that JSON would put a copy of the bundle in a provenance row.
function plainFilter(filter = {}) {
  return {
    deck: String(filter.deck || ""),
    side: String(filter.side || ""),
    state: String(filter.state || ""),
    flag: String(filter.flag || ""),
    q: String(filter.q || ""),
  };
}

function normalizeSelection(selection = {}) {
  const cardIndex = selection.cardIndex || selection.filter?.cardIndex || null;
  if (selection.scope === "selection") {
    const rows = Array.isArray(selection.rows) ? selection.rows : [];
    if (rows.length === 0) throw new RestoreRefused("nothing was selected");
    if (rows.length > 1000) throw new RestoreRefused("too many individually-selected rows — use the filter selection instead");
    return {
      scope: "selection",
      rows: rows.map((r) => ({
        idx: Math.trunc(Number(r.idx)),
        id: String(r.id ?? ""),
        side: r.side == null ? null : String(r.side),
        stage: r.stage == null ? null : Number(r.stage),
      })),
      filter: plainFilter(selection.filter),
      cardIndex,
    };
  }
  return { scope: "filter", filter: plainFilter(selection.filter), cardIndex };
}

// Resolves a selection to `[{ idx, card }]` — ordinality is 1-based, exactly
// as `WITH ORDINALITY` reports it, and is used as the index into
// `totalCards` only after subtracting one in the one place that writes.
//
// `client` is passed when this runs inside the restore's own transaction, so
// the set it resolves is the set the locked row actually holds; it falls back
// to the pool for the read-only preview.
async function resolveSelection(uid, selection, { client = null } = {}) {
  const run = (text, params) => (client ? client.query(text, params) : query(text, params));

  if (selection.scope === "selection") {
    const idxs = selection.rows.map((r) => r.idx);
    const { rows } = await run(
      `SELECT t.card, t.idx ${PROGRESS_FROM} WHERE u.device_id = $1 AND t.idx = ANY($2::bigint[]) ORDER BY t.idx ASC`,
      [uid, idxs]
    );
    const byIdx = new Map(rows.map((r) => [Number(r.idx), r.card]));
    const resolved = [];
    for (const want of selection.rows) {
      const card = byIdx.get(want.idx);
      // THE POSITION IS NOT THE IDENTITY. A device PATCH between the page
      // render and the confirmation can replace `totalCards` wholesale, and
      // position 1427 would then be a different occurrence entirely. The id,
      // side and stage the browser displayed are sent back and checked here,
      // so a shifted array refuses instead of rewriting the wrong rows.
      if (!card) throw new RestoreRefused("the selected rows no longer exist in this account's document — it changed while the page was open");
      if (card.ID !== want.id || (want.side != null && card.language !== want.side) || (want.stage != null && Number(card.Stage) !== want.stage)) {
        throw new RestoreRefused("the account's document changed while the page was open — reload and select again", {
          at: want.idx,
          expected: { id: want.id, side: want.side, stage: want.stage },
          found: { id: card.ID, side: card.language, stage: card.Stage },
        });
      }
      resolved.push({ idx: want.idx, card });
    }
    return resolved;
  }

  const { whereSql, params } = progressFilterSql(uid, { ...selection.filter, cardIndex: selection.cardIndex });
  const { rows } = await run(`SELECT t.card, t.idx ${PROGRESS_FROM} WHERE ${whereSql} ORDER BY t.idx ASC`, params);
  return rows.map((r) => ({ idx: Number(r.idx), card: r.card }));
}

// THE RECIPE ITSELF, in one function so there is exactly one place the three
// fields are written and exactly one place the untouched ones are preserved.
function restoredCard(card) {
  const next = { ...card, Stage: RESTORED_STAGE, AutoParkHit: RESTORED_AUTO_PARK_HIT };
  delete next.Park;
  return next;
}

// "C30 Lexic" — the deck code and title taken from the restored rows
// themselves, which is what the backup commit's subject and the Restores
// panel name. Multiple decks in one restore are reported as a count rather
// than a list: a subject line has to stay one readable line.
function deckLabelFor(cards) {
  const seen = new Map();
  for (const c of cards) {
    const code = c.DECK_ID || (typeof c.ID === "string" ? c.ID.slice(0, 3) : "") || "";
    const title = c.D || "";
    const key = `${code} ${title}`;
    if (!seen.has(key)) seen.set(key, [code, title].filter(Boolean).join(" "));
  }
  const labels = [...seen.values()].filter(Boolean);
  if (labels.length === 0) return null;
  if (labels.length === 1) return labels[0];
  return `${labels.length} decks`;
}

// Groups a resolved set by the archived tier it came from. An array, not one
// value: a "state: all" restore legitimately spans 200/150/100 in one write.
function tiersFor(cards) {
  const tiers = [];
  for (const card of cards) {
    const stage = Number(card.Stage);
    const found = tiers.find((t) => t.stage === stage);
    if (found) found.count += 1;
    else {
      const state = stateForStage(stage);
      tiers.push({ stage, state, label: STATE_LABELS[state] || `stage ${stage}`, count: 1 });
    }
  }
  return tiers.sort((a, b) => b.count - a.count);
}

// ---- the annotation, which is also the sha's only join key ---------------
//
// The bound and the sanitiser below are HUB'S COPY OF THE CONSOLE'S CONTRACT
// (`backup/console/src/server.js`, `ANNOTATION_MAX` / `sanitiseAnnotation`),
// and that duplication is deliberate rather than a standards breach: the two
// processes do not share code, and the sha is resolved by matching the string
// hub STORED against the subject the scheduler COMMITTED. If the console's
// sanitiser changes a single character of what hub stored — collapsing a
// double space in a deck title, say, which `deckLabelFor` takes verbatim from
// a device-supplied field — the two strings can never be equal again and the
// row's sha stays null forever. So hub normalises first and stores the
// normalised form, which the console's sanitiser then leaves untouched.
const ANNOTATION_MAX = 200;

function normalizeAnnotation(raw) {
  return String(raw ?? "")
    .replace(/[\u0000-\u001f\u007f]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

// Over-length is handled HERE, deliberately (and not left to become a 400 at
// the console, which would leave the restore permanently "not yet committed"
// for no better reason than a long deck title). The identifying prefix —
// `#<id> <uid>` — is at the FRONT, so truncating the tail can never make two
// subjects equal.
function boundAnnotation(text) {
  if (text.length <= ANNOTATION_MAX) return text;
  return `${text.slice(0, ANNOTATION_MAX - 1).trimEnd()}…`;
}

// The annotation the backup commit's subject becomes (D5). Worded so that a
// restore is distinguishable at a glance from the nightly `backup <ts>`
// commits when scrolling the backup repository's log.
//
// IT MUST IDENTIFY EXACTLY ONE RESTORE. The sha is resolved by comparing this
// string with commit subjects, and one backup run commits EVERY account's
// export, so the same subject appears in both accounts' commit lists. Deck +
// count alone collides in two ways that were both observed in dev: two
// accounts restoring the same deck and count, and the same account restoring
// the same deck and count twice. The restore's own row id makes the subject
// unique by construction, and the uid makes it attributable by eye in
// `git log --oneline`.
export function restoreAnnotation({ count, deckLabel, uid = null, restoreId = null }) {
  const who = uid ? ` ${uid}` : "";
  const which = restoreId == null ? "" : `#${restoreId}`;
  const head = `userdata: restore ${which}${who}`.replace(/\s+/g, " ").trim();
  const what = deckLabel
    ? `${count} occurrences of ${deckLabel} to rotation`
    : `${count} occurrences to rotation`;
  return boundAnnotation(normalizeAnnotation(`${head} — ${what}`));
}

// What the restore would do, described rather than done — the contents of
// the confirmation dialog. Computed server-side over the WHOLE resolved set,
// never over the fifty rows a page happens to be showing.
export async function previewRestore(uid, selection, { now = Date.now() } = {}) {
  const normalized = normalizeSelection(selection);
  const resolved = await resolveSelection(uid, normalized);

  const eligible = resolved.filter((r) => isArchivedCard(r.card));
  const cards = eligible.map((r) => r.card);
  const alreadyInRotation = resolved.length - eligible.length;
  const tiers = tiersFor(cards);

  // The due-date distribution (D1). "Already due" is the honest count of what
  // lands in the operator's queue the moment the phone pulls; everything else
  // arrives later, and the span is stated so "later" is not a guess.
  const times = cards.map((c) => Number(c.Time)).filter((t) => Number.isFinite(t) && t > 0);
  const dueNow = times.filter((t) => t <= now).length;
  const laterTimes = times.filter((t) => t > now);

  const first = cards[0] || null;

  return {
    uid,
    scope: normalized.scope,
    filter: normalized.filter,
    matched: resolved.length,
    eligible: eligible.length,
    alreadyInRotation,
    tiers,
    deckLabel: deckLabelFor(cards),
    // Indicative only: the real annotation carries the restore's own row id,
    // which does not exist until the write inserts it.
    annotation: restoreAnnotation({ count: eligible.length, deckLabel: deckLabelFor(cards), uid }),
    due: {
      now: dueNow,
      later: laterTimes.length,
      unknown: cards.length - times.length,
      from: laterTimes.length ? Math.min(...laterTimes) : null,
      to: laterTimes.length ? Math.max(...laterTimes) : null,
    },
    unchangedFields: ["CF", "Time", "Tag", "AutoTagHit", "numberOfReschedulings", "D", "DECK_ID", "A", "language", "Type", "Graduated", "Postponed"],
    example: first ? { before: first, after: restoredCard(first) } : null,
  };
}

// THE WRITE. One transaction, from the `FOR UPDATE` that locks the document
// through the recomputed counters to the provenance row — `merge` owns the
// transaction and this supplies both the patch (computed inside it, from the
// locked row) and the provenance insert (`onWritten`, inside it too).
//
// Returns `{ restoreId, restored, skipped, annotation, ... }`. Throws
// `RestoreRefused` — having written nothing — when the resolved set does not
// match what the operator confirmed.
export async function restoreToRotation(uid, selection, { expectedCount = null } = {}) {
  const normalized = normalizeSelection(selection);
  const out = {};

  await merge(
    uid,
    async (current, client) => {
      const totalCards = Array.isArray(current.totalCards) ? current.totalCards : [];
      const resolved = await resolveSelection(uid, normalized, { client });

      // THE GUARD, NOT A DECORATION (D3). The operator confirmed a number;
      // if the set this transaction resolves is a different size, the thing
      // about to be written is not the thing that was confirmed, and the
      // only safe answer is to write nothing.
      // Required, not optional — the route rejects a missing count with a
      // 400 before it gets here, and this is the second lock on the same
      // door: no caller of this function may write without one.
      if (expectedCount === null || !Number.isInteger(Number(expectedCount))) {
        throw new RestoreRefused("a confirmed occurrence count is required — nothing was written");
      }
      if (resolved.length !== Number(expectedCount)) {
        throw new RestoreRefused(
          `the set changed: ${resolved.length} occurrences match now, but ${Number(expectedCount)} were confirmed — nothing was written`,
          { matched: resolved.length, confirmed: Number(expectedCount) }
        );
      }

      // D2 / task 5.4: an occurrence already in rotation is REFUSED, which
      // here means left exactly as it is. It is not an error — a "state:
      // all" filter legitimately spans both — but it must never be
      // rewritten, because that would reset the `AutoParkHit` of a card that
      // is mid-rotation and move live progress backwards.
      const eligible = resolved.filter((r) => isArchivedCard(r.card));
      const skipped = resolved.length - eligible.length;
      if (eligible.length === 0) {
        throw new RestoreRefused("every selected occurrence is already in rotation — nothing to restore", { matched: resolved.length });
      }

      const next = totalCards.slice();
      for (const { idx } of eligible) {
        const at = idx - 1; // WITH ORDINALITY is 1-based
        if (at < 0 || at >= next.length) {
          throw new RestoreRefused("the account's document changed while the page was open — reload and select again");
        }
        next[at] = restoredCard(next[at]);
      }

      // THE DEVICE'S OWN FORMULAE, copied from
      // patches/js/progress-sync-manual-companion.js:193 rather than
      // re-derived. Hub and the phone have to agree on what these two
      // numbers mean, and the phone is the one that cannot be changed.
      const archivedCards = next.filter((c) => 1 == c.Park).length; // eslint-disable-line eqeqeq
      const inProgressCards = next.filter((c) => !c.Park).length;

      const cards = eligible.map((r) => r.card);
      out.restored = eligible.length;
      out.skipped = skipped;
      out.matched = resolved.length;
      out.tiers = tiersFor(cards);
      out.deckLabel = deckLabelFor(cards);
      out.counters = {
        archivedCards,
        inProgressCards,
        archivedBefore: current.archivedCards ?? null,
        inProgressBefore: current.inProgressCards ?? null,
      };

      return { totalCards: next, archivedCards, inProgressCards };
    },
    {
      // INSERT FIRST, THEN THE ANNOTATION — the annotation has to name the
      // restore's own row id, which only exists once the row does. Both
      // statements are on the transaction's client, so the row is never
      // visible to anything without its final subject.
      onWritten: async (client) => {
        // `backup_annotation` is NOT NULL, so the insert carries the
        // id-less form and the UPDATE two lines down replaces it with the
        // identifying one. Nothing outside this transaction ever observes
        // the provisional value.
        const { rows } = await client.query(
          `INSERT INTO userdata_restores (device_id, filter, deck_label, row_count, tiers, backup_annotation, backup_run_state)
           VALUES ($1, $2, $3, $4, $5, $6, 'pending') RETURNING id, at`,
          [
            uid,
            JSON.stringify({ scope: normalized.scope, ...normalized.filter }),
            out.deckLabel,
            out.restored,
            JSON.stringify(out.tiers),
            restoreAnnotation({ count: out.restored, deckLabel: out.deckLabel, uid }),
          ]
        );
        out.restoreId = Number(rows[0].id);
        out.at = rows[0].at;
        out.annotation = restoreAnnotation({
          count: out.restored,
          deckLabel: out.deckLabel,
          uid,
          restoreId: out.restoreId,
        });
        await client.query("UPDATE userdata_restores SET backup_annotation = $2 WHERE id = $1", [out.restoreId, out.annotation]);
      },
    }
  );

  return { ok: true, uid, ...out };
}

// The Restores panel's rows. Bounded, newest first — this is provenance, not
// an audit log to page through.
export async function listRestores(uid, { limit = 20 } = {}) {
  const { rows } = await query(
    `SELECT id, at, filter, deck_label, row_count, tiers, backup_sha, backup_annotation, backup_run_state, backup_run_reason
     FROM userdata_restores WHERE device_id = $1 ORDER BY at DESC LIMIT $2`,
    [uid, Math.min(100, Math.max(1, limit))]
  );
  return rows.map((r) => ({
    id: Number(r.id),
    at: r.at,
    filter: r.filter,
    deckLabel: r.deck_label,
    rowCount: r.row_count,
    tiers: r.tiers || [],
    sha: r.backup_sha,
    annotation: r.backup_annotation,
    runState: r.backup_run_state,
    runReason: r.backup_run_reason,
  }));
}

// How the run request went — recorded whether it was accepted or refused,
// because "backup-console was unreachable at 14:38" is the explanation the
// Restores panel owes the operator for a missing sha.
export async function recordRestoreRunRequest(restoreId, { state, runId = null, reason = null }) {
  await query(
    "UPDATE userdata_restores SET backup_run_state = $2, backup_run_id = $3, backup_run_reason = $4 WHERE id = $1",
    [restoreId, state, runId, reason]
  );
}

// RESOLVING THE SHA WITHOUT KNOWING BACKUP'S RUN-ID SCHEME (D5). The
// scheduler uses the annotation verbatim as the commit's subject, so the
// commit that captured a restore is the one whose subject IS that restore's
// annotation. The Sync page already fetches this account's archived commit
// list for the history panel's second tier, so reconciliation costs no extra
// cross-service call: the commits already in hand are matched by subject and
// the shas written back.
//
// Degrades silently and by construction — with backup-console down there are
// no commits to match, every row keeps its null sha, and the panel says "not
// yet committed", which is exactly true.
export async function reconcileRestoreShas(uid, commits) {
  if (!Array.isArray(commits) || commits.length === 0) return 0;

  // BOUNDED, because this runs on the Sync page's render path. An account
  // that accumulates unresolvable rows — every restore made while the backup
  // service was down leaves one — must not make the page slower every time
  // one is added. A commit that captured a restore appears in the archive
  // within minutes of it; a row still unresolved a month later never will
  // be, so the window is both a bound and the truth.
  const { rows: recent } = await query(
    `SELECT id, at, backup_annotation FROM userdata_restores
     WHERE device_id = $1 AND backup_sha IS NULL AND at > now() - interval '30 days'
     ORDER BY at DESC LIMIT 50`,
    [uid]
  );
  if (recent.length === 0) return 0;
  const rows = recent.slice().reverse(); // oldest first, as the matching below assumes

  // A sha already claimed by another restore of this account is not
  // available to a second one. Belt and braces: since the annotation now
  // carries the restore's own row id (`restoreAnnotation`), a subject
  // identifies exactly one restore row and the collisions this guarded
  // against cannot be constructed any more — but a commit is still used
  // once, oldest row first, and never a commit made BEFORE the restore it
  // would be claimed to capture.
  const { rows: taken } = await query(
    "SELECT backup_sha FROM userdata_restores WHERE device_id = $1 AND backup_sha IS NOT NULL",
    [uid]
  );
  const used = new Set(taken.map((r) => r.backup_sha));

  const bySubject = new Map();
  for (const c of commits) {
    if (!c || !c.subject || !c.sha) continue;
    if (!bySubject.has(c.subject)) bySubject.set(c.subject, []);
    bySubject.get(c.subject).push(c);
  }
  for (const list of bySubject.values()) list.sort((a, b) => (a.epoch || 0) - (b.epoch || 0));

  const ids = [];
  const shas = [];
  for (const row of rows) {
    const candidates = bySubject.get(row.backup_annotation) || [];
    // A minute of slack: the run is requested the instant the restore
    // commits, and the two clocks are the same host's but not the same read.
    const floor = new Date(row.at).getTime() - 60_000;
    const hit = candidates.find((c) => !used.has(c.sha) && (c.epoch || 0) * 1000 >= floor);
    if (!hit) continue;
    used.add(hit.sha);
    ids.push(Number(row.id));
    shas.push(hit.sha);
  }
  if (ids.length === 0) return 0;

  // ONE round trip for the whole batch, not one per match.
  const { rowCount } = await query(
    `UPDATE userdata_restores r SET backup_sha = v.sha
     FROM (SELECT unnest($1::bigint[]) AS id, unnest($2::text[]) AS sha) v
     WHERE r.id = v.id AND r.backup_sha IS NULL`,
    [ids, shas]
  );
  return rowCount;
}

// ---- the raw document, bounded (D8) --------------------------------------
//
// THE SERVER WAS NEVER THE PROBLEM. A 2.47 MB response is fine and the
// gateway gzips it; what could not survive it was the page, which did
// `JSON.stringify(doc, null, 2)` into one unbounded `<pre>` and never
// rendered. So the fix is to give the page something bounded to ask for,
// and the shape of that something is dictated by what the operator actually
// needs at a glance: the document-level scalars, and the LENGTH of the two
// arrays that make up 99% of the bytes.
//
// Read in SQL, not in Node. `jsonb_each` over the stored document never
// materialises `totalCards` in this process at all — the point would be lost
// if the summary were computed by parsing 2.47 MB into Node and then
// throwing it away.
const DOC_SUMMARY_INLINE_BYTES = 4096;

export async function userdataDocSummary(uid) {
  const { rows } = await query(
    `SELECT e.key,
            jsonb_typeof(e.value) AS type,
            CASE WHEN jsonb_typeof(e.value) = 'array' THEN jsonb_array_length(e.value) END AS len,
            pg_column_size(e.value) AS bytes,
            -- An ARRAY is never inlined, however short it is: the spec's
            -- rule is "a collapsed node labelled with its length", and a
            -- rule that applied to totalCards but not to decksStatus
            -- would be a size heuristic rather than a rule. Objects are
            -- inlined while they are small, which on a real document means
            -- all of them.
            CASE WHEN jsonb_typeof(e.value) <> 'array' AND pg_column_size(e.value) <= $2 THEN e.value END AS value
     FROM userdata u, jsonb_each(u.doc) AS e
     WHERE u.device_id = $1
     ORDER BY (jsonb_typeof(e.value) IN ('array','object')), e.key`,
    [uid, DOC_SUMMARY_INLINE_BYTES]
  );
  if (rows.length === 0) return null;
  return {
    fields: rows.map((r) => ({
      key: r.key,
      type: r.type,
      // `length` is what the collapsed node is LABELLED with, and it is the
      // reason this endpoint exists: "totalCards — array, 5335 entries" is
      // the whole of what the page should render until asked for more.
      length: r.len === null ? null : Number(r.len),
      bytes: Number(r.bytes),
      // Present for anything small enough to be worth inlining; absent for
      // the big arrays, which are fetched a slice at a time below.
      value: r.value === null ? undefined : r.value,
      expandable: r.type === "array",
    })),
  };
}

// One bounded window into one of the document's arrays. `path` is a
// TOP-LEVEL KEY and nothing else — not a path expression, not a selector —
// so there is no traversal syntax for a caller to smuggle anything through.
export const DOC_SLICE_DEFAULT = 100;
export const DOC_SLICE_MAX = 500;

export async function userdataDocSlice(uid, path, { offset = 0, limit = DOC_SLICE_DEFAULT } = {}) {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(String(path || ""))) return { error: "not a document field" };
  const off = Math.max(0, Math.trunc(Number(offset)) || 0);
  const lim = Math.min(DOC_SLICE_MAX, Math.max(1, Math.trunc(Number(limit)) || DOC_SLICE_DEFAULT));
  // Two statements, because `jsonb_array_elements` on a non-array raises
  // rather than returning nothing: the shape is established first, and the
  // window is only opened once it is known to be openable.
  const { rows: shape } = await query(
    "SELECT jsonb_typeof(doc -> $2) AS type FROM userdata WHERE device_id = $1",
    [uid, path]
  );
  if (shape.length === 0) return null;
  if (shape[0].type !== "array") return { error: `${path} is not an array in this document` };

  const { rows } = await query(
    `SELECT jsonb_array_length(u.doc -> $2) AS len,
            (SELECT jsonb_agg(e) FROM (
               SELECT e FROM jsonb_array_elements(u.doc -> $2) AS e OFFSET $3 LIMIT $4
             ) s) AS items
     FROM userdata u WHERE u.device_id = $1`,
    [uid, path, off, lim]
  );
  return { path, length: Number(rows[0].len), offset: off, limit: lim, items: rows[0].items || [] };
}

// The complete document as the bytes Postgres stores it, for the download
// link. Returned as TEXT and never re-serialised through Node's JSON: the
// file the operator saves is then exactly the stored document, which is what
// makes "its byte length equals the stored document's" a checkable claim.
export async function userdataDocText(uid) {
  const { rows } = await query("SELECT doc::text AS text FROM userdata WHERE device_id = $1", [uid]);
  return rows.length ? rows[0].text : null;
}

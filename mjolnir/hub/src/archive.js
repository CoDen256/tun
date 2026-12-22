// archive.js — hub's read-only client for the account export's git history,
// held by `backup-console` (userdata-git-history task 6.2).
//
// WHY HUB DOES NOT READ THE CLONE ITSELF. The backup repository's clone lives
// on a volume with exactly one writer, the backup scheduler, and `backup-
// console` already mounts it READ-ONLY and already knows how to read it
// without refreshing its index. Mounting the same volume into a third
// container to run `git log` in a second place would put the backup's own
// storage layout into two projects' compose files, and the one thing this
// ecosystem's standards say loudest is that a fact lives in one place.
//
// THE INTERNAL PLANE, NEVER THE GATEWAY (unified-auth 4.6). Service to
// service, `Authorization: Bearer INTERNAL_TOKEN`, resolved by compose
// service name. The gateway has no route to these paths at all.
//
// EVERY FUNCTION HERE DEGRADES AND NONE OF THEM THROWS. This is the whole
// point of the two-tier panel: the recent tier is a local Postgres read and
// the archived tier is a cross-service call, and D157's "serve before you
// migrate" posture applied to a panel means a backup outage degrades HALF of
// one panel and nothing else. Every return value carries either `ok: true`
// with data or `ok: false` with a reason the page can print — there is no
// third shape and no exception to catch at the call site.
// The config object is PASSED IN rather than imported: hub builds it once in
// `bin/server.js` with `loadConfig()` and threads it through `createServer`,
// and a module that reached for its own copy would be a second loader with a
// second set of defaults.

// Bounded because the listing sits in the render path of a page whose other
// half is local: a backup service that is wedged rather than stopped may hold
// the Sync page for this long and no longer. Five seconds covers the slow
// case, the first listing after backup-console restarts, when it has to diff
// every version; later listings reuse those summaries. A stopped service is
// refused at once and never waits.
const TIMEOUT_MS = 5000;

async function call(config, path, params, { timeoutMs = TIMEOUT_MS } = {}) {
  const root = config?.backupConsoleUrl || null;
  if (!root) {
    return { ok: false, reason: "BACKUP_CONSOLE_URL is not configured for this service", configured: false };
  }
  const url = new URL(path, root);
  for (const [k, v] of Object.entries(params)) url.searchParams.set(k, String(v));

  const started = Date.now();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      signal: controller.signal,
      headers: { Authorization: `Bearer ${config.internalToken}` },
    });
    const body = await res.json().catch((err) => {
      // Running out of time halfway through the body is still a timeout, not
      // an empty answer.
      if (err.name === "AbortError") throw err;
      return null;
    });
    if (!res.ok || body === null) {
      return {
        ok: false,
        configured: true,
        failure: "error",
        status: res.status,
        tookMs: Date.now() - started,
        // The console's own reason when it gave one — it knows things hub
        // cannot, such as "the backup service has never cloned the remote".
        reason: body?.reason || `backup-console answered HTTP ${res.status}${res.ok ? " without valid JSON" : ""}`,
        url: `${url.pathname}${url.search}`,
      };
    }
    return { ...body, ok: true, configured: true, tookMs: Date.now() - started };
  } catch (err) {
    // An abort and a refused connection are different facts to an operator
    // staring at a page, so they are not flattened into "unavailable".
    const aborted = err.name === "AbortError";
    return {
      ok: false,
      configured: true,
      failure: aborted ? "timeout" : "unreachable",
      tookMs: Date.now() - started,
      reason: aborted
        ? `timed out after ${timeoutMs}ms`
        : `could not reach backup-console: ${err.message}${err.cause?.code ? ` (${err.cause.code})` : ""}`,
      url: `${url.pathname}${url.search}`,
    };
  } finally {
    clearTimeout(timer);
  }
}

// The commits that touched one account's export, newest first. Carries NO
// document — one account's document is ~110 KB and D-UP4 keeps full documents
// out of any listing, on either side of a service boundary.
//
// `summaries: false` asks for the commits alone, without what each changed,
// which spares backup-console every diff. One that predates the parameter
// ignores it and answers in full.
//
// A FAILURE IS LOGGED HERE as well as returned: the page shows it only to
// whoever is looking at that moment, and the sweep's callers show it to nobody.
export async function archiveHistory(config, uid, { limit = 50, summaries = true } = {}) {
  const result = await call(config, "/api/exports/history", { uid, limit, ...(summaries ? {} : { summaries: "0" }) });
  if (!result.ok) {
    console.error(
      `[mjolnir-workbench] archive listing failed (${result.failure || "not configured"}) after ${result.tookMs ?? 0}ms: ${result.reason}`
    );
  }
  return result;
}

// One version's document, and optionally its diff against the preceding
// commit. Called only when the operator opens that entry.
export async function archiveVersion(config, uid, sha, { diff = false } = {}) {
  return call(config, "/api/exports/version", { uid, sha, diff: diff ? "1" : "0" });
}

// How far the committed archive actually covers this account — the epoch of
// the newest commit touching its export, or null when nothing is archived or
// the archive cannot be read.
//
// THE SWEEP DEPENDS ON THIS BEING HONEST IN THE NEGATIVE DIRECTION. "I could
// not reach the archive" and "the archive covers nothing" must both come back
// as null, because the sweep's rule is "delete only what the archive already
// covers" and the safe answer to an unanswerable question is "nothing".
// AN ACCOUNT WITH NO EXPORT AT ALL COMES BACK AS null AND IS HELD FOREVER,
// and that is correct rather than an oversight. The export is written per row
// of `userdata`, so an account whose document has been deleted has no file —
// its history rows are represented by nothing, and deleting them would be
// deleting the only record that the account ever existed or was removed
// (D-S5 writes a final history row on deletion for exactly that reason). A
// deleted account also stops producing rows, so holding them costs a bounded
// handful, which is the cheaper side of this trade by a wide margin.
export async function archiveCoverage(config, uid) {
  // The whole listing, not `limit: 1`: `git log` returns commits in GRAPH
  // order, which is only coincidentally chronological, and the coverage bound
  // must be the LATEST moment the archive represents. Taking the first row
  // would under-report coverage on any repo whose history is not perfectly
  // linear in time — which held the sweep back on real data here.
  const result = await archiveHistory(config, uid, { limit: 200, summaries: false });
  if (!result.ok) return { ok: false, reason: result.reason, coveredThroughEpoch: null };
  const commits = result.commits || [];
  if (!commits.length) {
    return { ok: true, present: !!result.present, coveredThroughEpoch: null, newest: null };
  }
  const newest = commits.reduce((a, b) => (b.epoch > a.epoch ? b : a));

  // THE FILE MUST STILL EXIST AT HEAD, NOT MERELY HAVE EXISTED ONCE.
  //
  // `git log -- userdata/<uid>.json` returns every commit that TOUCHED the
  // path — including the commit that DELETED it. So an account that was
  // exported and later pruned comes back with a full, recent commit list, and
  // taking `max(epoch)` over it reports coverage "through now" for a file
  // that is no longer in the archive at all. The sweep would then be free to
  // delete that account's history, including the final deletion row D-S5
  // writes — which the comment above names as the one thing that must be
  // held forever.
  //
  // `present` is the stat of the file at HEAD, so this is the check that
  // makes the paragraph above true in both the never-exported case AND the
  // exported-then-pruned case. Found in review, 2026-11-21.
  if (!result.present) {
    return { ok: true, present: false, coveredThroughEpoch: null, newest };
  }

  return {
    ok: true,
    present: true,
    coveredThroughEpoch: newest.epoch,
    newest,
  };
}

// ---- requesting an annotated run (rotation-restore D5) -------------------
//
// HUB NEVER WRITES THE CLONE. D164 gives the backup scheduler exactly one
// writer and D167 gives it the only process that may export; so a restore
// that wants its own distinguishable commit ASKS for a run and passes the
// subject it would like, and the scheduler does its ordinary
// export-and-commit with that subject. A marker file written into the backup
// volume by hub was the obvious alternative and is forbidden by precisely
// the rule that makes the single writer meaningful.
//
// OFF THE REQUEST PATH, ALWAYS. The restore is already committed to Postgres
// before this is called; nothing here may delay the operator's response, and
// nothing here may fail it. Like every other function in this module it
// returns `{ok}` with a reason and never throws — backup-console being
// unreachable is the normal condition this page is designed around, and the
// only consequence is a Restores row that says "not yet committed".
export async function requestBackupRun(config, annotation, { timeoutMs = 3000 } = {}) {
  const root = config?.backupConsoleUrl || null;
  if (!root) {
    return { ok: false, configured: false, reason: "BACKUP_CONSOLE_URL is not configured for this service" };
  }
  const url = new URL("/api/run", root);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, {
      method: "POST",
      signal: controller.signal,
      headers: {
        Authorization: `Bearer ${config.internalToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ annotation }),
    });
    const body = await res.json().catch(() => null);
    if (!res.ok) {
      return {
        ok: false,
        configured: true,
        status: res.status,
        reason: body?.message || body?.reason || `backup-console answered HTTP ${res.status}`,
      };
    }
    // THE RUN ID IS READ DEFENSIVELY AND IS ADVISORY. `annotated-backup-commit`
    // adds it to this response; a backup-console that predates that change
    // answers the same 200 without it, and hub must behave identically either
    // way — which it does, because the sha is resolved by matching the
    // annotation against the archive's own commit subjects, not by the id.
    // `run` IS A PLAIN STRING in backup-console's own answer
    // (`backup/console/src/server.js`, `requestRun`: `run: runId`), and it was
    // the one shape this chain did not accept — every row recorded an empty
    // run id until it was added. The object forms are kept for a console that
    // might answer either way.
    const runId =
      body?.runId ?? body?.run_id ?? body?.id ?? (typeof body?.run === "string" ? body.run : body?.run?.id) ?? null;
    return { ok: true, configured: true, runId: runId == null ? null : String(runId), message: body?.message || null };
  } catch (err) {
    const aborted = err.name === "AbortError";
    return {
      ok: false,
      configured: true,
      reason: aborted ? `timed out after ${timeoutMs}ms` : `could not reach backup-console: ${err.message}`,
    };
  } finally {
    clearTimeout(timer);
  }
}

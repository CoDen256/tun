# Design

## Context

See `proposal.md` for motivation. What shapes the approach:

- `historyDeltas` (`mjolnir/hub/src/userdata.js`) already reads one row past the window as a baseline, and its comment says so. `sweepHistory` deletes that row. The two halves contradict each other.
- `summarizeDelta` does `const prev = prevDoc || {}`, which merges three cases: no stored row (`undefined`), an account deletion (`null`), and a real predecessor.
- `accountHistory` (`backup/console/src/state.js`) runs `git log -p` over up to 60 commits per page view. Hub allows it 2000 ms.

**What is measured and what is not.** On a synthetic repository (5,350 cards, 100 commits, idle machine) the 60-commit listing took 0.67 s with patches and 0.01 s without. The production failure text has not been seen, so the timeout is the likely cause, not a confirmed one. That is why failure logging is part of this change.

## Goals / Non-Goals

**Goals:** true deltas; a listing whose usual cost does not depend on history length; evidence if the archive still fails.

**Non-Goals:** changing the 48h window; restoring rows already swept; any device-plane change; persisting the summary cache.

## Decisions

### D1. The sweep keeps the newest row older than its cutoff
The delete excludes the latest row with `at < cutoff`, ordered by `at DESC, id DESC`. The cutoff itself is unchanged: the earlier of the window and the archive's coverage.

*Alternative: compare against the archive's document.* Rejected: it makes the recent tier depend on the archive, which the two-tier rule forbids.
*Alternative: store the delta when the sync arrives.* Rejected: that writes in the device-facing path.

### D2. "No row" and "deleted" are different inputs
`undefined` gives a neutral title ("Synced") with one detail, "no earlier sync to compare with". `null` keeps today's comparison with an empty account, which is true there. An account's very first sync also reads as neutral, since it cannot be told apart from a swept predecessor.

### D3. The merge count knows its lower bound
A commit's period starts at the previous commit. The count is exact only if that commit exists and is not older than the oldest point the recent list covers. That point is the horizon, or the oldest listed row when the 50-row limit cut the list short.

### D4. Cache per-commit summaries in `backup-console`, by uid and sha
Commits are immutable, so entries never go stale. A listing becomes:

1. `git log --format=…` for the shas, with no patches.
2. One `git log --no-walk -p --unified=0 <missing shas> -- <file>`, only if any are missing.
3. Join, in step 1's order.

The cache is in memory and bounded (least recently used out first; the bound must exceed `ARCHIVE_LIMIT` so one listing cannot evict itself). Simultaneous listings of one account share one computation. The patch computation continues if hub gives up, so a retry finds it done. A failed step 2 is never cached.

*Alternative: only raise the timeout.* Rejected as the whole fix: the cost would still be paid on every view.
*Alternative: persist the cache.* Rejected: the clone is mounted read-only here, and refilling costs one slow view per restart.

### D5. The listing limit becomes 5 s
It matches the existing limit for opening a single version and covers the first view after a restart. The cost: a wedged backup service can hold the Sync page for 5 s rather than 2 s. A stopped one is refused at once, as before.

### D6. Coverage asks for commits without summaries
`archiveCoverage` needs only epochs and `present`, yet requests 200 commits with patches. `/api/exports/history` gains `summaries=0`, which skips step 2. An older `backup-console` ignores it and answers as today, so deploy order does not matter.

## Risks / Trade-offs

- [The timeout is not the real cause] → The new log line gives the reason; the count fixes do not depend on it.
- [The sweep is irreversible] → D1 only narrows what is deleted. It is tested against a real Postgres, including the archive-bounded cutoff.
- [Already-swept baselines cannot return] → Until a newer row ages past the cutoff, the oldest entry shows the neutral text. Expected right after deploy.
- [One ~517 KB row stays per account] → Accepted; bounded by the number of accounts.

## Migration Plan

Rebuild and restart `mjolnir-hub` and `backup-console`, in either order. Rollback is the previous images; the extra row is then swept as before.

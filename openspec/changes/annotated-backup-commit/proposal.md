## Why

Every commit the backup service makes carries the same subject,
`backup <ISO timestamp>` (`backup/entrypoint.sh:641`), whether it was produced
by the schedule or requested by a human for a specific reason. Since D167 the
backup repository is also the authoritative history of each account's
`userdata/<uid>.json`, so a deliberate, operator-initiated change to an account
is recorded as a commit indistinguishable from the nightly one.

The immediate driver is `mjolnir/openspec/changes/sync-rotation-and-insights`,
which returns archived occurrences to rotation from the console and must leave
a findable mark in that history: "userdata: restore 149 occurrences of C30
Lexic to rotation", not "backup 2026-12-20T19:04:11Z".

## What Changes

- The run-request file that backup-console writes and the scheduler claims may
  carry an **annotation**: a short, single-line description of why the run was
  asked for.
- `POST /api/run` accepts an optional annotation and stores it in that file.
  Calls with no annotation behave exactly as they do today.
- When the scheduler claims a request carrying an annotation, that run's commit
  subject is the annotation instead of `backup <timestamp>`. A scheduled run,
  and a requested run with no annotation, are unchanged.
- The annotation is sanitised to one line of bounded length and is never
  interpreted as anything but a commit subject.
- `POST /api/run` answers with the identifier of the run it queued, so a caller
  can later learn which commit it produced.

Explicitly unchanged: the run itself. The scheduler claims the request by the
same atomic rename and then executes the identical `run_backup` the schedule
executes, with no flag and no variant behaviour — the property the "Run now"
button exists to preserve.

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `git-backup`: a run's commit subject is the request's annotation when one was
  supplied, instead of always being the fixed timestamp string.
- `backup-console`: `POST /api/run` accepts an optional annotation and returns
  the queued run's identifier.

## Impact

- `backup/console/src/server.js` — `requestRun()` and the `POST /api/run` route.
- `backup/entrypoint.sh` — the request/claim files and the commit step.
- Consumer: hub's restore action
  (`mjolnir/openspec/changes/sync-rotation-and-insights`). **This change must
  land first**; without it that restore requests a plain run and leaves its
  commit unmarked.
- No database, no schema, no device plane, no gateway change. The single-writer
  rule stands: the console still never writes the git clone.

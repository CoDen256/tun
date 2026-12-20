## Context

`backup/entrypoint.sh:641` commits with a fixed subject:

```sh
git commit -m "backup $(date -u +%Y-%m-%dT%H:%M:%SZ)" --quiet
```

A manual run is requested through a file, not a call: `requestRun()`
(`backup/console/src/server.js:100`) creates `$STATE_DIR/run-request`, and the
scheduler takes ownership with a single atomic rename (`claim_request`,
`entrypoint.sh:925`):

```sh
claim_request() {
  [ -f "$REQUEST_FILE" ] || return 1
  mv -f "$REQUEST_FILE" "$CLAIM_FILE" 2>/dev/null || return 1
}
```

The request file exists only to be present or absent; its contents are unused.
That is the whole of the slack this change needs.

## Goals / Non-Goals

**Goals:**

- A run requested for a specific reason commits with a subject naming that
  reason.
- The caller can find out which commit its run produced.

**Non-Goals:**

- Changing what a run does. The run claimed from a request is the identical
  `run_backup` the schedule executes — "a 'Run now' with its own code path
  would be testing a path the schedule never uses" (`server.js:96-99`). Only
  the commit subject differs, and only when an annotation was supplied.
- Letting anything other than the scheduler write the clone.
- Multi-line messages, commit trailers, tags or notes.
- Any per-source or partial run.

## Decisions

### D1 — The annotation rides in the request file's contents

The file is already created, already claimed by an atomic rename, and already
carries exactly the right lifetime: it comes into existence when the run is
asked for and is consumed when the run begins. Writing the annotation as its
contents means no second file, no new state, and no new race — the rename that
claims the request claims the annotation with it.

**Alternatives rejected:** a sidecar file (two files, two renames, a window
where they disagree); an environment variable or a signal (the console cannot
reach the scheduler's process); a queue in Postgres (the backup service
deliberately depends on no database for its own state — if Postgres is down,
backups must still run).

### D2 — The annotation replaces the subject; it does not decorate it

The point is that the commit is findable in `git log --oneline`. A subject of
`backup 2026-12-20T19:04:11Z (userdata restore)` buries the distinguishing part
behind the string every other commit starts with. The annotation becomes the
whole subject, and the timestamp is already carried by the commit's own author
date.

### D3 — Sanitised on the way in, at the console

One line, no control characters, bounded length, and empty-after-sanitising is
treated as no annotation at all. Validating at the console means a malformed
annotation is a 400 the caller sees, rather than something the scheduler has to
decide about at commit time. The scheduler still treats the claimed contents
defensively — it is reading a file, and a file can be anything — and falls back
to the timestamp subject if what it reads is unusable.

### D4 — The run id is returned so a caller can learn its commit

`POST /api/run` returns the identifier of the queued run alongside the existing
`ok`/`message`. The run record already exists in run history and already gains
a result; adding the commit sha to that record is what lets hub fill in the sha
on its restore row later. Without the id, a caller would have to guess which
run was its own.

### D5 — No commit, no mark

The "no commit happens on a run with no changes" rule (`git-backup`) stands
unaltered. A requested run that finds nothing to commit makes no commit, and
therefore no annotated commit. In practice an operator-initiated account change
always produces a changed `userdata/<uid>.json`, but the rule is not weakened
to guarantee it.

## Risks / Trade-offs

- **An annotation that looks like a flag or an injection.** → It is passed as a
  single `-m` argument, never through a shell string, and is sanitised to one
  line at the console. A leading `-` is handled by `--` or by the argument
  being positional to `-m`.
- **A stale request file from a crashed console carries a stale annotation.**
  → Same exposure the request file already has today; the worst outcome is one
  commit with a misleading subject, and the run itself is unaffected.
- **A caller that never reads the run id.** → The field is additive; existing
  callers and the console's own button are unchanged.

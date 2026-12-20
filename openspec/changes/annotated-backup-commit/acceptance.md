# Acceptance criteria — batch `refurbishing-fixes`, package "Mjolnir sync rotation & insights" (backup half)

Checked by observing dev compose: the backup clone's real git history and the
console's real responses. Not by reading code.

**B1** With the backup service running in dev, requesting a run with the
annotation `userdata: restore 149 occurrences of C30 Lexic to rotation` causes
a run to execute, and `git -C <clone> log --oneline -1` afterwards shows that
exact string as the subject — no `backup` prefix, no timestamp prefix.

**B2** The response to that request contains an identifier for the queued run,
and that identifier appears in the console's run history for the run that just
executed.

**B3** After the run completes, the run's record carries the commit sha, and
that sha is the one `git -C <clone> rev-parse HEAD` reports.

**B4** A run triggered from the console page's own "Run now" button produces a
commit whose subject is `backup <ISO timestamp>`, unchanged from before.

**B5** A scheduled run (shorten the interval setting to force one) produces a
commit whose subject is `backup <ISO timestamp>`, unchanged.

**B6** Requesting a run with an annotation containing a newline, a leading `-`,
and `$(touch /tmp/pwned)` produces a commit whose subject is the literal
sanitised one-line text, `/tmp/pwned` does not exist in the backup container,
and the run completes normally.

**B7** Requesting a run with an annotation longer than the documented bound
queues no run and returns a client error naming the limit; `run-request` does
not exist afterwards.

**B8** An annotated run and an unannotated run, compared by the set of files
each changed in the clone and the steps each recorded in its run log, differ in
nothing but the commit subject.

**B9** An annotated run that finds no content changes creates no commit at all.

**B10** After an annotated run completes, a subsequent scheduled run's commit
subject is `backup <ISO timestamp>` — the annotation is not inherited.

**B11** The console process writes nothing to the backup repository clone
during an annotated run: the clone's working tree is modified only by the
scheduler. Verify by checking that the console's mount of the clone remains
read-only (D164).

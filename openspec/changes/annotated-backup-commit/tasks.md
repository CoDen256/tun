## 1. The request carries the annotation

- [x] 1.1 `requestRun()` in `backup/console/src/server.js` accepts an optional
      annotation and writes it as the contents of `$STATE_DIR/run-request`.
      With no annotation the file's contents are empty, which is today's
      behaviour.
- [x] 1.2 Sanitise at the console: collapse to one line, strip control
      characters, bound the length, treat empty-after-sanitising as absent, and
      answer 400 with the limit named when the bound is exceeded.
- [x] 1.3 `POST /api/run` reads the optional annotation from its JSON body and
      returns the queued run's identifier alongside `ok` and `message`.
- [x] 1.4 Leave the console page's own "Run now" button sending no annotation.

## 2. The scheduler uses it

- [x] 2.1 `claim_request` already renames the request to the claim file; read
      the claimed file's contents into a variable for the cycle.
- [x] 2.2 At the commit step (`backup/entrypoint.sh:641`), use the annotation as
      the `-m` argument when it is non-empty and usable, otherwise the existing
      `backup <ISO timestamp>` subject. Pass it as a single argument, never
      through a shell string.
- [x] 2.3 Clear the annotation at the end of the cycle so a later scheduled run
      cannot inherit it.
- [x] 2.4 Record the resulting commit sha on the run record so a caller holding
      the run id can resolve it.

## 3. Verification

- [x] 3.1 Request an annotated run in dev and confirm `git log --oneline -1` in
      the backup clone shows exactly the annotation as the subject.
- [x] 3.2 Let a scheduled run fire and confirm its subject is still
      `backup <timestamp>`.
- [x] 3.3 Request a run with no annotation and confirm the subject is unchanged.
- [x] 3.4 Request a run with an annotation containing a newline, a leading `-`
      and a `$(...)` sequence; confirm the commit subject is the literal
      sanitised text and that nothing was executed.
- [x] 3.5 Confirm the console's own button still works and produces an
      unannotated commit.

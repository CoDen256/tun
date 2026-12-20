## 1. Dev fixture — nothing below is observable without it

- [ ] 1.1 Add a developer-only script that loads
      `tun-backup/userdata/3wEnqPaPO2cSg2WOqNt6FXuZZvC3.json` into the dev
      cluster's `userdata` table under a clearly-marked dev uid. Never a
      migration, never run in production.
- [ ] 1.2 Confirm `GET /mjolnir/device/insights.json?uid=<fixture>` answers 200
      with a payload covering all 5,335 occurrence rows.

## 2. Insights — deck resolution

- [ ] 2.1 Replace `byCode.get(c.D)` / `dk: c.D` in `hub/src/insights.js` with a
      resolver returning a deck **code**: `c.DECK_ID` if known → `c.ID.slice(0,3)`
      if known → `c.D` matched case-insensitively against deck titles.
- [ ] 2.2 Count rows per resolution step and rows resolving to no deck; expose
      the counts in the payload's `meta`.
- [ ] 2.3 Verify server-side aggregates that compare `r.dk === d.code` —
      `deckSum.held`, `active`, `atCap`, `lastSeen`, the ladder, the asymmetry
      set — now produce non-zero values on the fixture.
- [ ] 2.4 Fix the hub insights test fixture, which uses `D: "STOCK ONE"` against
      deck `Name: "Z01"`, so it exercises the resolver rather than agreeing with
      the old bug.

## 3. Insights — containment and live figures

- [ ] 3.1 Wrap each of the eighteen renderers in `insightsPage.js` so a throw
      marks only that panel and `renderAll()` continues.
- [ ] 3.2 Handle a `null` payload (account with no document) with a message
      instead of dereferencing `D.meta`.
- [ ] 3.3 Replace every mockup-derived constant in panel headings and prose with
      a placeholder filled from the payload — at minimum "4,510 occurrences",
      "913 of my 4,510", "1,342 cards holding both an N and an E side", "B04
      alone holds 327", "N 80.5% · E 18.3% · X 1.2%". Grep the page template and
      script for digit groups to find the rest.
- [ ] 3.4 Report the unresolved-deck count from 2.2 in the provenance panel.

## 4. Raw doc

- [ ] 4.1 Render doc-level scalars immediately; render `totalCards` and
      `decksStatus` as collapsed nodes labelled with their length.
- [ ] 4.2 Add a bounded slice endpoint for an expanded array and wire the
      expander to it.
- [ ] 4.3 Add a download link serving the complete document with
      `Content-Disposition`.
- [ ] 4.4 Clear `dataset.loaded` on a 2xx response of unexpected shape so the
      expander can retry instead of printing `null` forever.
- [ ] 4.5 Make `/mjolnir/device/doc` answer JSON on the degraded path — it is in
      `DB_BACKED` but fails `wantsJson()`, so a database outage currently returns
      the 503 HTML shell to a JSON client.

## 5. Restore — the write

- [ ] 5.1 Migration: `userdata_restores` (id, device_id, at, filter, row count,
      tiers restored, backup sha nullable, run-request state).
- [ ] 5.2 Implement the restore in `hub/src/userdata.js`: resolve the filter
      server-side, verify the confirmed count, rewrite matching entries of
      `totalCards` (`Stage → 3`, delete `Park`, `AutoParkHit → 1`), recompute
      `archivedCards` / `inProgressCards` with
      `totalCards.filter(c => 1 == c.Park).length`, write through `merge`, and
      insert the `userdata_restores` row — all in one transaction.
- [ ] 5.3 Refuse with a clear reason when the resolved count differs from the
      confirmed count; write nothing.
- [ ] 5.4 Refuse any occurrence already at `Stage 3`.
- [ ] 5.5 Route: `POST /mjolnir/device/restore`, uid restricted to what
      `listAccounts()` returned, same posture as every other device route.

## 6. Restore — the UI

- [ ] 6.1 Checkbox column and header select-all on the Sync page's per-card
      table.
- [ ] 6.2 The "select all N matching this filter" strip, with the two selection
      states visibly distinguished. Match `mockups/restore-rotation.html`.
- [ ] 6.3 Bulk action bar with the count, "Bring back to rotation", and Clear.
- [ ] 6.4 Confirmation dialog: the field-by-field rewrite table, the unchanged
      fields, the due-date distribution of the selected set (already due vs
      falling due later), and the "next ceiling review retires it again" note.
- [ ] 6.5 Success banner stating that the phone must pull cloud progress.
- [ ] 6.6 Restores panel listing past restores with the commit sha chip.

## 7. Restore — the annotated commit

- [ ] 7.1 On a successful restore, request a backup run through backup-console's
      `POST /api/run`, passing the annotation. Off the request path — the
      restore's own response does not wait on it.
- [ ] 7.2 Record the resulting sha on the `userdata_restores` row when the run
      reports it; leave it null and show "not yet committed" otherwise.
- [ ] 7.3 Degrade: backup-console unreachable or the run failing never rolls back
      the restore and never produces an error page.
- [ ] 7.4 BLOCKED until root `openspec/changes/annotated-backup-commit` lands —
      if the annotation parameter does not yet exist, request a plain run and
      leave the sha unmarked.

## 8. Verification

- [ ] 8.1 Walk every criterion in `acceptance.md` against the dev fixture with a
      browser, by a tester that did not write the code.
- [ ] 8.2 Confirm the device plane is untouched: `mjolnir-sync`'s routes and
      responses byte-identical, no change under `patches/`, no change to
      `docs/11-ota-contract.md`.

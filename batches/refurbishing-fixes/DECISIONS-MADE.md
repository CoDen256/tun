# refurbishing-fixes

- [Mjolnir sync rotation & insights] annotation bound 200 chars at the console, 1 KB read ceiling in the scheduler — different owners, not a D151 duplication
- [Mjolnir sync rotation & insights] one `/mjolnir/device/restore` route with `mode: preview|apply` over a separate GET preview — confirmation and write share one resolver
- [Mjolnir sync rotation & insights] selection encodes as `{scope:"filter",…}` cross-page and `{scope:"selection",rows:[…]}` within a page, capped at 1000 — per design D3
- [Mjolnir sync rotation & insights] rows already in rotation get no checkbox and are skipped, not errored, when a "state: all" filter sweeps them up
- [Mjolnir sync rotation & insights] restore commit sha resolved by matching the commit subject rather than the run id — needs no new backup contract
- [Mjolnir sync rotation & insights] Restores panel sits directly below the per-card table; raw-doc slice size 100, max 500
- [Mjolnir sync rotation & insights] `?view=summary` is opt-in so the default `/mjolnir/device/doc` shape stays unchanged for the history and archive expanders
- [Mjolnir sync rotation & insights] backup run id derived on both sides from the request file's mtime, preserved across `mv`
- [Mjolnir sync rotation & insights] fixture loader lives in `mjolnir/hub/bin/`, refuses any uid not prefixed `dev-fixture-` and any non-loopback host
- [stabbur] gate re-run icon `↻` with the mockup's quiet/suggested/busy states, tooltip "ask again for “…”" — as drawn
- [stabbur] drawer binding mark `→ ③` chip inside the sense line, as drawn
- [stabbur] Back-to-draft confirmation is step 2 inside the Replace sheet, not a separate dialog — matches the mockup, Back returns to the picker
- [stabbur] phone layout: no phone-specific code — same menus render as action sheets, live empty-sense removal applies on phone too
- [stabbur] "working in a row" = `E.sx.edit` or the row the last pointerdown/focusin landed in (`E.sx.hold`); a drag start releases it
- [stabbur] abandoned-take toasts phrased "<thing> is no longer in the list — nothing added"
- [stabbur] complement leftover applies only when the expression shares a word with the headword; otherwise the drawer sense's own complement
- [stabbur] drawer binding key = expression identity + drawer sense content, so it survives regrouping and refresh
- [stabbur] binding is set only on the pull that creates a sense (design D3), not on a merge into an existing sense

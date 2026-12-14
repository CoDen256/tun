# Design — editor-panel-nav

**PN1. Truncated labels.**
- In an inflection suggestion row (`.cd.inf`), each paradigm label cell is
  cut to the space it has, with `…`.
- Its full text shows as a tooltip on hover (desktop) and on long-press
  (phone).
- Values are never cut, and no cell widens the sheet.

**PN2. Next tab after Continue (phone only).**
- After the inflection gate's Continue, the phone editor switches from the
  Word tab to the **Sound** tab. This applies whether Continue was pressed,
  sent with Enter, or fired by Continue automatically.
- Settings → Prefill gets **Next tab after Continue**, one toggle per context
  (Triage, Note editor), default **on**. Off keeps today's behaviour.
- Desktop has no tabs and is unaffected.

**PN3. Places, biggest first.**
- Inside a dialect group of the Audio sheet, and of the IPA sheet where rows
  carry a `place`, rows are ordered by a fixed place rank:
  - east: Oslo, Fredrikstad, Elverum;
  - central: Trondheim, Malm;
  - north: Tromsø, Sandnessjøen.
- Rows with an unranked or empty place follow, in smia's order.
- Prefill's walk (SM29) takes places in the same rank within a dialect, so
  on `ord` the east pick is an Oslo recording when one exists.
- There is no setting (operator, 2026-12-14).

**PN4. Ready & next closes panels.** Pressing Ready & next (or `R`) closes
any open suggestion sheet and the Related drawer before the next note
renders. The next note opens with no panel open (as "Suggestion panels start
closed during triage" already requires).

**PN5. The phone bar is never covered.**
- At phone width, no sheet, drawer, scrim, toast or the on-screen keyboard's
  viewport change may leave a bar button covered or pushed off screen once
  that layer is closed.
- The operator could not reproduce a pattern, so the builder must find the
  root cause (stacking context, `dvh` / visual-viewport handling, a stale
  `sheetwrap`) rather than add a z-index bump.

**PN6. Triage bar.**
- Desktop: `[Save & mark ready] [Skip S] [Previous T] … [⋯] [Prefill]
  [Ready & next R]`.
- Phone: `[Save & mark ready (icon)] [Previous] [⋯] [Prefill] [Ready & next]`.
- ⋯ gains **Delete** (its `D` shortcut and its confirm are unchanged) and
  loses Save & mark ready.
- The note-detail bar is unchanged.
- The icon for Save & mark ready on phone is the builder's choice.

## Deferred to the builder (tier 2)
- The Save & mark ready icon and its desktop keyboard shortcut, if any.
- The PN5 root cause and fix.

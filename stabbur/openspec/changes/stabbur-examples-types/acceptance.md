# Acceptance — stabbur-examples-types

Verified in the browser (claude-in-chrome) against the dev stack with smia
built from `smia-provider-unification`. The reference is
`mockups/stabbur-examples-types.html` (v3) — **1-1**: compare side by side,
desktop and phone width (~390px), light and dark. A unit test alone is not a
pass. Note used throughout: a draft `stille`, pos `adjektiv`, no examples.

## Sheet rows (S1)

- **A01** Open the Examples sheet on `stille`: every row starts with a type
  icon; hovering it shows `expression` / `example` / `quotation` /
  `sentence`. The four icons are the mockup's (bubble, lines, book,
  cylinder) in the mockup's colours.
- **A02** A row with pos shows the abbreviated pos after the sentence
  (`adj`, `verb`, `adv`, `subst`); rows with `adj` are accented, others
  muted. No row shows the long form `adjektiv`.
- **A03** A row with translation and sense (if dev data has none, the
  builder stubs one smia answer for the check and records it) shows the
  translation on line 2 and the sense on line 3, fainter. No row contains
  the text `en`, `sense` or `source` as a label, and no row shows
  `tatoeba`, `news_2013`, `web_2020` or `wikipedia_2014`.
- **A04** No row lists an expression's own examples, and there is no
  "N examples" disclosure.
- **A05** Rows inside a provider box are in smia's order; boxes follow
  Settings → Provider order → Examples.

## Filter chips (S2)

- **A06** Chips All · Expressions · Examples · Quotations · Sentences, each
  type chip with its icon and a count; the counts sum to All's count.
- **A07** Choosing Expressions leaves only expression rows; kaikki's box
  reads `No expressions from kaikki`. All restores every row.

## New expression note (S3)

- **A08** Every expression row (check ordbokene, lexin, and leipzig/tatoeba
  if they return one) has the compact + button and no other new control.
- **A09** + on ordbokene's `Gå stille i dørene.`: dialog shows Text
  `gå stille i dørene`, type expression, translation `nb` = `fare varsomt
  fram; tie`, the expression's examples as editable rows.
- **A10** + on lexin's `Ti stille!`: Text `ti stille`, `nb` = `vær stille!`,
  Examples empty with `lexin gave no examples for this expression`.
- **A11** Edit a field, press Create: toast `Created expression note “gå
  stille i dørene”` with Open; the row's + is now ✓; Open (and ✓) lead to
  a draft note of type expression holding the edited values. Reload `stille`:
  its fields are unchanged.
- **A12** Cancel and Escape close the dialog; Notes shows no new note.

## Prefill (S4, S7)

- **A13** Settings defaults, then Prefill on `stille`: the Examples field
  holds every ordbokene expression, then every lexin expression, then every
  tatoeba expression, then ordbokene's first 2 other candidates, kaikki's
  first, lexin's first, tatoeba's first — in that order, each with a
  provenance tag; nothing from leipzig.
- **A14** Prefill again: nothing is added.
- **A15** Set kaikki's count to 0 and turn lexin's expressions off; Force
  prefill: no kaikki row and no lexin expression appear.
- **A16** In the browser network panel, every `/api/enrich/examples`
  request from the `stille` note carries `pos: "adjektiv"`; changing the
  note's pos to verb and reopening the sheet sends new requests with
  `pos: "verb"`.
- **A17** Opening the sheet right after Prefill sends no new examples
  request.

## Settings (S5, S6)

- **A18** Settings → Examples matches the mockup: expressions switches for
  ordbokene, lexin, tatoeba, leipzig (none for kaikki); a "Prefill takes"
  stepper (0–10) for all five; "Sentences in the suggestion sheet"; the
  restating line. "Providers to ask" and "Sentences per provider" appear
  nowhere.
- **A19** On a fresh dev database: expressions on for ordbokene, lexin,
  tatoeba, off for leipzig; counts 2, 1, 1, 1, 0.
- **A20** Each toggle/step shows Saving… then Saved and survives a reload;
  the restating line updates immediately.
- **A21** With the sheet count at 3, raise ordbokene to 3: its + is
  disabled with the reason; a direct API save of 4 is rejected (4xx).
- **A22** After the migration, `\d settings` (stabbur DB) has no
  `examples_count` / `examples_max_providers` column.

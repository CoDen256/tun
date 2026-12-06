# Design — stabbur-tts-audio

Settled with the operator 2026-12-06, the `/tts` and Prefill-staging items
of batch `shadow-smia-pronunciation`. The smia contract consumed here is
`smia/openspec/changes/provider-contract-unify` design X1–X3, DT1–DT5,
KT1–KT4. Everything visible is fixed by
`mockups/stabbur-tts-prefill.html`.

## Audio sheet

### SA1 — what stabbur sends
`POST /api/enrich/tts` (pass-through) with `{query, lang, provider, pos?}`.
`query` is today's query (`deriveExamplesQuery` of lemma-or-text) with a
`substantiv` note's article prefixed, exactly as `smia-pure-client` S1 does
for `/translations` — that article is the gender hint and there is **no
`gender` request field** (smia D2b). `pos` is the note's PoS when set.
stabbur strips nothing itself — smia reduces to the base form (X1).

### SA2 — one row per candidate, nothing parsed
- headline: the phrase read — `context` when the candidate has one, else
  the query — printed **once**. *(Today the row prints `context` in the
  headline and again in the sub-line; the duplication is a bug the
  operator asked to fix here.)*
- sub-line: `sense` and `voice`, muted, joined ` · `; omitted when the
  candidate carries neither.
- badge: built from the candidate's `pos` **list** with stabbur's `POSAB`
  abbreviations joined ` / ` (`adv / adj / subst`), with the candidate's
  `gender` — a list of articles, joined ` / ` for display — appended
  whenever any of its readings is a noun
  (`adv / adj / subst · en`, `subst · ei`, `subst · en/ei`). The operator
  chose the badge over attaching the article to the headline, so the phrase
  the voice reads stays exactly what was read. Highlighted in the existing `.pm` style
  when the note's PoS appears in the list, outlined otherwise, and **not
  rendered at all** when the candidate has no `pos` (kaikki, KT2).
- Play and Use are unchanged, as are the reuse box, the clipboard/upload
  actions and the `forvo`/`filmot` links at the foot of the sheet.

### SA3 — Prefill takes the first candidate
The audio step walks the operator's provider order and takes
`candidates[0]` of the first provider that answers with a candidate
carrying a `sha256` (X2). Manual-link providers are walked past, as today.
No client-side ordering.

### SA4 — removed client logic
`contextPosTag`, `POS_TAG_ALIASES`, `normalizePosTag` and `orderByPos` are
**deleted**. After this change no kind re-orders or re-tags candidates in
the client (`smia-pure-client` S4 deferred exactly this deletion to the
TTS walk), so this change also **rewrites `stabbur/CLAUDE.md`'s "Part of
speech orders candidates; it never filters them" section**: the ordering is
smia's, the `[tag]`-in-`context` parsing and the English→Norwegian mapping
are gone, and `pos` is sent on every kind. "It never filters" stands.

## Two-stage Prefill

### SP1 — stage 1 is identification only
Stage 1 runs `/inflections` alone (operator choice over "+ IPA" and
"+ everything local"): it needs no hint and it fills lemma, PoS, gender
and the paradigm — the inputs the other four kinds' hints are built from.
Stage 2 is `ipa`, `translations`, `examples`, `audio`, run concurrently
exactly as `prefill` runs them today.

### SP2 — the pause and its release
Between the stages Prefill pauses and shows the strip: what stage 1
detected, a **Continue prefill** button, a visible countdown, and a hold
("Not now") that cancels the countdown without cancelling the run. Stage 2
starts on the button **or** when the countdown reaches zero (operator
choice over button-only and timeout-only). Editing the PoS or the article
**restarts** the countdown, with a visible hint saying so — the whole point
of the pause is to correct the identification before the hints are used.

### SP3 — the setting
Settings → Enrichment:
- **Two-stage prefill** on/off. Off is today's behaviour: all six kinds
  concurrent, the hinted kinds still waiting on the identification step as
  they already do.
- **Delay before stage 2**, in seconds, default 5, shown only when on.
- **Per-kind stage**: `ipa`, `translations`, `examples`, `audio` each
  Stage 1 or Stage 2 (default Stage 2). `inflections` is shown fixed to
  Stage 1 and not choosable — it is what the pause exists to show. A kind
  put in stage 1 runs before the pause without a hint, like today.

### SP4 — Lemma provenance
The Lemma field gains the provenance tag every other prefilled field has
(`lab('Lemma', …)` renders none today), because stage 1's visible claim is
"this is the word" and the lemma is half of that claim.

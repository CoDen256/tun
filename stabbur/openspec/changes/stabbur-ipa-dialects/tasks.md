## 1. IPA

> ## AMENDED 2026-12-08 by smia's `ipa-afterfixes` — read before building
>
> `/ipa`'s contract changed after this change was written. Every point below
> overrides what this change says; see
> `smia/openspec/changes/ipa-afterfixes/` for the rationale.
>
> 1. **Tone marks are `¹` and `²`, not `'` and `"`** (PA1). Every expected
>    literal in this change's acceptance (`"tœmːər`, `'tɑː 'poː`, `'seː`,
>    the `' …` placeholder) must be re-read in the new notation.
> 2. **`tokens` no longer exists** (PA6). The read-only per-token table in
>    S3/S4 and task 1.6 has **no data source** and must not be built. The
>    accepted mockup `mockups/stabbur-ipa-panel.html` still draws it — that
>    part of the mockup is void. **Nothing else in the mockup changes**, and
>    it was deliberately NOT redrawn by an agent: the operator accepted it,
>    so the operator decides what replaces that panel region (or whether it
>    simply disappears).
> 3. **A phrase candidate now carries `pos`** (PA4), like every single-word
>    candidate. The PoS badge logic applies to phrase rows too.
> 4. **A parenthesised complement is absent from the transcription** (PA5).
>    `ta (på)` yields `¹tɑː` — the old `'tɑː (pɔ)` shape is gone, so no
>    display path should expect parentheses inside an `ipa` string.
> 5. **A phrase carries one computed accent, per dialect** (PA3):
>    `ta opp` is `²tɑː ɔpː` in standard/east/central and `tɑː ˈɔpː` in
>    west/southwest/north. Candidates across dialects legitimately differ in
>    where the mark sits; this is not a bug to normalise away.
> 6. **`lemma` is a rejected request field** (PA8) — never send it.


- [ ] 1.1 Rename the request field to `query`, send the note's PoS as `pos` on `/api/enrich/ipa` (and a noun's article prefixed to `query`), and make transcription prefill wait for PoS
- [ ] 1.2 Group smia's flat `candidates` by `dialect` into sections **inside each provider box** (provider-major, S4); never merge identical rows across dialects; name a provider's missing dialects on one muted line; delete `assembleFromTokens`, `appendTranscription`, the `asm` row, the gap rows and the variety-on-hover handling
- [ ] 1.3 Using a candidate replaces the field; display the transcription without the added `/…/`
- [ ] 1.4 Settings: an ordered dialect preference with a **per-dialect on/off**, reordered by drag or ↑/↓ on the handle (the provider-order list's idiom), default standard, east, southwest, west, central, north with all six on
- [ ] 1.5 Prefill: dialect-major walk with the strict provider order inside each dialect; skip dialects that are off and skip `partial`; filling nothing when every dialect is off is a success, not an error
- [ ] 1.6 Panel layout **1-1** per `mockups/stabbur-ipa-panel.html`: the muted non-matching PoS badge, the `' …` placeholder, the `… partial` badge, the read-only `tokens` table, the "every dialect is off" box state, and **no `notation` label on any row**
- [ ] 1.7 Update `stabbur/CLAUDE.md`: drop the IPA append asymmetry, and say that the PoS hint is sent to smia for IPA (design S5)
- [ ] 1.8 One-time transcription migration script (design S6): dry run lists id/before/after; `--apply` writes only changed values via smia's `POST /ipa/normalize`; add both steps to OPERATOR-CHECKLIST

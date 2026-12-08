## 1. IPA

- [ ] 1.1 Rename the request field to `query`, send the note's PoS as `pos` on `/api/enrich/ipa` (and a noun's article prefixed to `query`), and make transcription prefill wait for PoS
- [ ] 1.2 Group smia's flat `candidates` by `dialect` into sections **inside each provider box** (provider-major, S4); never merge identical rows across dialects; name a provider's missing dialects on one muted line; delete `assembleFromTokens`, `appendTranscription`, the `asm` row, the gap rows and the variety-on-hover handling
- [ ] 1.3 Using a candidate replaces the field; display the transcription without the added `/…/`
- [ ] 1.4 Settings: an ordered dialect preference with a **per-dialect on/off**, reordered by drag or ↑/↓ on the handle (the provider-order list's idiom), default standard, east, southwest, west, central, north with all six on
- [ ] 1.5 Prefill: dialect-major walk with the strict provider order inside each dialect; skip dialects that are off and skip `partial`; filling nothing when every dialect is off is a success, not an error
- [ ] 1.6 Panel layout **1-1** per `mockups/stabbur-ipa-panel.html`: the muted non-matching PoS badge, the `' …` placeholder, the `… partial` badge, the read-only `tokens` table, the "every dialect is off" box state, and **no `notation` label on any row**
- [ ] 1.7 Update `stabbur/CLAUDE.md`: drop the IPA append asymmetry, and say that the PoS hint is sent to smia for IPA (design S5)
- [ ] 1.8 One-time transcription migration script (design S6): dry run lists id/before/after; `--apply` writes only changed values via smia's `POST /ipa/normalize`; add both steps to OPERATOR-CHECKLIST

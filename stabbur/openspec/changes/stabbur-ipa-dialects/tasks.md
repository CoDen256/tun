## 1. IPA

- [ ] 1.1 Rename the request field to `query`, send the note's PoS as `pos` on `/api/enrich/ipa` (and a noun's article prefixed to `query`), and make transcription prefill wait for PoS
- [ ] 1.2 Group smia's flat `candidates` by `dialect` into the six fixed sections; delete `assembleFromTokens`, `appendTranscription`, the `asm` row, the gap rows and the variety-on-hover handling
- [ ] 1.3 Using a candidate replaces the field; display the transcription without the added `/…/`
- [ ] 1.4 Settings: an ordered dialect preference (default standard, east, southwest, west, central, north)
- [ ] 1.5 Prefill: dialect-major walk with the strict provider order inside each dialect; skip `partial`
- [ ] 1.6 Grouped panel layout per the accepted mockup (pending, see design S4)
- [ ] 1.7 Update `stabbur/CLAUDE.md`: drop the IPA append asymmetry, and say that the PoS hint is sent to smia for IPA (design S5)
- [ ] 1.8 One-time transcription migration script (design S6): dry run lists id/before/after; `--apply` writes only changed values via smia's `POST /ipa/normalize`; add both steps to OPERATOR-CHECKLIST

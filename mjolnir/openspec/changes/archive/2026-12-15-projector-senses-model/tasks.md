## 1. Projector

- [x] 1.1 Transcription helper: strip the surrounding `/`, `[`, `]` and whitespace, map `¹`/`'` and `²`/`"` to `<div class="sup">1|2</div>`, and render `[&ensp;… ]`. Use it for word, listening and pronunciation (PS1).
- [x] 1.2 Word N: verbatim headword with a text fallback, the per-part-of-speech form lines (adverb comparison, no infinitive, no participles, no complement), and safe handling of `{}`/null inflections (PS2).
- [x] 1.3 Word and expression E: always-numbered sense lines with the gray-italic complement prefix, all languages joined ` / `, `—` for an empty definition, and the expression's trailing translations line. An empty E is allowed (PS3).
- [x] 1.4 Word and expression X: numbered Norwegian-only example paragraphs, the participle flex table and the variants flex table. `unsorted_examples` are ignored and no `<table>` is used (PS4).
- [x] 1.5 Listening, pronunciation and grammar are unchanged apart from 1.1 (PS5).
- [x] 1.6 Unit tests in `builder/test/projector.test.js` cover every scenario in the delta spec, plus the sample notes in `mockups/notes.js`. The output must match `mockups/projectorAfter.js` with its default options (comp = C2).

## 2. Pipeline

- [x] 2.1 Replace the run log's `examples:` coverage line with `senses: <k> of <n> eligible notes carry senses` (PS6).
- [x] 2.2 Move the pipeline, atomicity and rollover test fixtures and `examplesMint.test.js` to the new note shape (`headword`, `senses`, `unsorted_examples`, `variants`, `translations: []` on word notes).

## 3. Verification

- [x] 3.1 Seed the dev stabbur with ready, audio-carrying notes matching `mockups/notes.js`, run a dev publish, and check every criterion in `acceptance.md` in the hub's `/mjolnir/cards` preview popup.
- [x] 3.2 Add a live check to the batch `OPERATOR-CHECKLIST.md`:
  - re-enable card building
  - after the first publish, inspect a variant-bearing verb card on the phone to see whether the flex rows clip

### Verification record (build session, 2026-12-15)

- 3.1 was run against the dev stack: 10 notes equal to `mockups/notes.js`
  seeded into stabbur, one real publish (`bin/run-pipeline.js`), then every
  criterion in `acceptance.md` checked against the HTML actually stored in
  `card_content` by that run. 17 of 17 PASS. PS-07 FAILED on the first pass
  (definition languages came out German-first) and passed after the language
  ordering was made explicit.
- **Not** verified: pixel-level rendering in the hub preview popup and on the
  device. claude-in-chrome cannot complete the gateway's operator Basic Auth
  challenge unattended, so those checks were deferred to the operator
  checklist rather than claimed. What was verified instead: the stored card
  HTML is byte-identical to the accepted mockup for all ten notes.

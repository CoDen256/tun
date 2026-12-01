# Tasks

## 1. Voice label on audio candidates

- [ ] 1.1 Render an audio candidate's `voice` (and `context`, joined with " · " when both exist) as its grey context line in the suggestion sheet, for every provider — verify in the browser on a Pygmalion-covered word showing "Oslo", "Bergen", …

## 2. Joining merge takes

- [ ] 2.1 Server: text and inflections takes use the join rule (design D2); POS still taken with inflections — verify with pytest cases from acceptance.md B2
- [ ] 2.2 UI: take-row previews show the joined result; the merge sheet's explanatory text says text and inflections join, translations and examples add, the rest replace — verify in the browser

## 3. Acceptance

- [ ] 3.1 Every criterion in acceptance.md observed in the running dev UI by a tester that did not write the code

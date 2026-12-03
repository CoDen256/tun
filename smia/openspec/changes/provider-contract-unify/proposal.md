# provider-contract-unify

Batch `shadow-smia-pronunciation`, package **smia provider data, PoS
ownership & responses** (D161 workflow, `docs/15-agentic-workflow.md`).
The smia half of the package. Its stabbur half is
`stabbur/openspec/changes/smia-pure-client`, which consumes the contract
defined here. **This change builds first.**

Backlog items this change serves, verbatim:

> [rehaul] make stabbur not solve most of the problems of particular smia providers, and move the logic to smia and make stabbur just the pure ui client of smia, reducing the logic it takes to properly fill the tokens:

> [rehaul] we should  verify provider by provider in detail, what they offer for format, what can we use more, if it's not good enough and how can we unify all providers within the type, really think this through. Starting with this item, let's discuss each type and each provider one by one in detail, what each has to offer and what do we use

> [ux] smia translations dictcc should merge same text(translations) entries by joining context with "/" but verify that the stabbur can properly parse the PoS with such merge

> [bug] maybe we should move the PoS picking logic to smia, since each providers know how to pick their PoS, at least order them in the result .

> [ux] multiple en/de from same provider feks. å rense

(The IPA, TTS and examples items of the package are added here as the
design session resolves them, type by type and provider by provider.)

## Why

smia currently passes each provider's data through nearly verbatim and
stabbur's `ui.js` compensates: it splits on `/`, regex-parses a `[noun]`
tag out of `context`, maps English tags to Norwegian, orders by PoS and
guesses a first pick. Every provider quirk therefore lives in the client.
The operator's direction (design session 2026-12-01/02): **smia returns
one unified shape per type, carries PoS as a structured field, orders by a
caller-supplied PoS hint, and orders so that its leading (pos, gender)
group is what the caller takes**, so
stabbur becomes a pure UI client that takes the flagged candidate.

Confirmed live against dict.cc's raw `app_translations.php` during design:

- entries carry Norwegian-side **gender** in braces (`fyr {m}`, `fyr {n}`,
  `bok {m/f}`), **sense labels** in brackets (`[mann]`, `[brann]`,
  `[fyrtøy]`, `[slekt Fagus]`) and register labels (`[uform.]`) — none of
  which smia uses today;
- each entry carries `vt_usage`, a popularity score (`stille` adj: quiet 7,
  still 2, silent 0; `fyr` NO→DE: Typ 29, Feuer 23, Leuchtturm 16) —
  unused today;
- smia returns sentences, phrases and compounds containing the query
  (`Har du fyr?`, `å ta fyr`, `å stille ut`, `grønt lys`, `e-bok`) as
  candidates on a par with the word itself;
- `en fyr` and `et fyr` return the identical list, because the article is
  stripped by `query_variants` and then forgotten.

## What changes

- **Cross-type contract** (applies to every kind as it is designed):
  - an optional `pos` request field (stabbur's canonical Norwegian
    vocabulary) that **orders** candidates — never filters;
  - a structured `pos` field on every candidate, in the same vocabulary;
  - candidates of one (pos, gender) group always contiguous, so the
    leading group is what stabbur's Prefill stores — no flag.
- **`/translations` · `dictcc_api`**:
  - **exact match only** — an entry survives only if its Norwegian side,
    stripped of `{…}`, `[…]` and the `å ` marker, equals the query
    stripped of its article/marker; everything else is dropped;
  - noun gender read from the entry and from the query's article
    (`en` → m, `ei` → f, `et` → n; `{m/f}` matches both `en` and `ei`);
  - **one candidate per (PoS, gender, sense label)**, the label kept in
    the text (`Typ/Kerl [mann]`), target-side notes moved out of it;
  - ordering: PoS hint → gender → usage.

## Supersedes / amends

- `smia/CLAUDE.md` "Part of speech is an ordering signal, never a filter":
  the **"never a filter"** half stands; the **"ordering is the caller's"**
  and **"neither accepts a `pos` parameter"** halves are reversed — smia
  now orders on a `pos` hint. The section is rewritten by this change.
- `translate-api` spec "Nothing a provider returns is discarded" is
  narrowed for `dictcc_api`: entries that do not match the query exactly
  are dropped (operator direction).
- `translate-api` grouping key for `dictcc_api` changes from
  `(entry_type, source_phrase)` to `(pos, gender, sense)`.

D70 (caller names exactly one provider, no fallback/fan-out) is untouched:
every rule here is per provider.

## Impact

- `smia/adapters/dictcc_api.py` (translation adapter), `smia/app.py`
  (`/translations` request field), `smia/norwegian.py` (article → gender).
- The `/translations` response shape gains `pos`, `gender`, `sense`.
  Callers: stabbur (updated by `smia-pure-client`) and hover-translate
  (external, D154 — reads `text`/`context`, which remain; new fields are
  additive).

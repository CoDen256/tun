# CLAUDE.md

## smia — part of the Tun ecosystem

The **linguistics** service: `POST /inflections`, `/ipa`, `/tts`, `/stt`,
`/translations`, `/definitions`, `/expressions`, `/links`; UI at the prefix
root `/smia/`. *(`/examples` was removed by `senses-and-expressions` SE1:
usage examples sit inside the sense they illustrate on `/definitions`,
fixed expressions are `/expressions`, and `tatoeba`/`leipzig` left with
their data.)*

`/translations` and `/definitions` are **two kinds, not one endpoint with a
mode** (`definitions-split` DF1): machine translation takes arbitrary text
and returns one rendering; dictionary lookup takes a citation form and
returns several readings. That is also how "do not ask dict.cc for a large
text" is enforced — dict.cc is simply not a provider of the kind that takes
free text, so there is no length guard anywhere.

**Cross-repo design, decisions, pitfalls and the roadmap live in
`docs/` (at the repo root) — start at `README.md`, then `07-decisions.md`.**
**Full service design — API shapes, provider catalog, cache semantics:
`docs/06-smia.md`. That file is canonical; do not restate its tables here or
in the project README.**

### Hard boundaries (D16, D45, D-S1)

- **Depends on nothing.** It is a leaf service. hover-translate calls it
  directly; stabbur calls it; neither is a dependency of smia.
  *Amended 2026-12-23 (`kvern-link-provider`): one **optional** runtime call —
  the `kvern` link provider asks `kvern-backend` whether a phrase occurs.
  No `depends_on`; without kvern, smia boots and answers as before.*
- **Stateless with respect to canonical storage.** `/tts` returns bytes. The
  private cache keyed on `(kind, provider, sha256(input))` is an optimisation,
  not a store of record — stabbur owns canonical audio.
- **The caller names exactly one provider per call** — no chains, no
  fallback, no fan-out (D-S1; the old "declarative provider chains" model is
  gone). `GET /providers` is the live catalog. **One named exception:
  `POST /links`** (`tts-afterfixes` TA13) takes no `provider` and answers for
  every link provider at once, because it returns places for a human to open
  rather than an answer to choose between. It is not a precedent for any kind
  that returns data. **A link provider makes no network call, except
  `kvern`** (`kvern-link-provider` KL1): it asks kvern, inside the stack, so
  its link appears only when there are hits. It is uncached
  (`register(..., uncached=True)`), gets 1 second with no retry, is offered
  for `nb` only, and is absent without `KVERN_BASE_URL`.
- **`/inflections` returns candidates, never one answer.** Norwegian surface
  forms are ambiguous (`skinner` = verb or noun plural); triage picks.
- Always record **which provider answered**; quality varies a lot — a
  required top-level `provider` field on every response.


## Part of speech is an ordering signal, never a filter

*(Rewritten by `provider-contract-unify` D3 / `smia-provider-unification`
X3, 2026-12-06. "Never a filter" stands. "The ordering is the caller's"
and "neither accepts a `pos` parameter" are **reversed**: the ordering
moved from stabbur into smia, and every kind accepts the hint.)*

Every kind accepts an optional `pos` in the one canonical vocabulary, and
every kind returns **every** candidate the provider gave, with or without
it. The hint changes the ORDER and nothing else: candidate counts are
identical either way, and no candidate is ever withheld on account of its
part of speech.

Three things make that safe to rely on:

- The hint is applied **after the cache read**. The cached payload is the
  provider's own answer in the provider's own order, so a different hint
  never re-hits the provider and is never part of a request's cache
  identity.
- `pos` is **data on the candidate**, a list of canonical values
  (`smia/pos.py`), not a `[tag]` prefix parsed out of a string. The
  `[noun] phrase` convention stabbur used to regex-parse is gone;
  human-readable text is human-readable text only. *(On `/tts` that field is
  now `transcript` — the text the recording speaks, `tts-afterfixes` TA4.)*
- A gender hint is the **article inside `query`**, never a request field
  of its own, and a candidate reports gender as a **list of articles**
  (`["en"]`, `["en", "et"]`) — never a pre-joined `"en / et"`, which is
  outside the article vocabulary and matches no hint.
- **The one exception is `/inflections`** (`inflections-afterfixes`, AF2-AF3):
  a candidate there is one lemma x PoS x gender class, so its `pos` is a
  **scalar** and it carries **no `gender`** at all — the article lives in
  `paradigm.article`. `/definitions` and `/expressions` (next bullet) are
  the other scalar-`pos` kinds; `/tts` and `/ipa` keep the lists.
- **`/definitions` and `/expressions` take scalar `pos` too, and
  `/definitions` a scalar `gender`** (`senses-and-expressions` SE2,
  amending `definitions-split` DF3). A `/definitions` candidate is one
  `(entry, pos, gender)` group holding sense items `{definition: {nb?, en?,
  de?}, complement?, labels?, examples?}` — the shape of a stabbur note. The
  `[labels] {article}` `senses` notation is gone from this kind: the article
  is the candidate's `gender`, and register labels and subject tags are plain
  strings in the item's `labels` (still kept here, which **narrows `/tts`
  TA5's "register labels are dropped" for this kind only**: on `/tts` a
  register says nothing about which recording to play, on `/definitions` it
  is how you tell `guy` from `fellow`). Both kinds take `lang` (the language
  of `query`, `nb` only) and refuse `lang_from`/`lang_to`. And
  `/translations` carries no `pos` at all and **rejects** the `pos` request
  field (DF10).
- **`/definitions` does NOT adopt `/tts`'s containment rule** (DF6). Every
  provider stays exact-headword-only there: `stille` is never answered with
  `stille om`, because the translation of a longer phrase is not a
  translation of the word inside it — whereas a recording of it still
  teaches you how the word sounds. The longer phrases are what
  `/expressions` is for (SE4): `ordbokene`'s sub-articles (`ta fyr`),
  LEXIN's related entries, idioms and compounds, kaikki's derived terms and
  dict.cc's multi-word entries land there, as suggestions for other notes.
  ordbokene resolves inflection server-side, so it would answer `stilte` and
  would drag `fyre` into a lookup of `fyr`; both are dropped.
- **`/tts` carries no `gender` field either** (`tts-afterfixes` TA6): it is
  derivable from what the candidate already shows — dict.cc's `{article}`
  inside `senses`, pygmalion's article inside `transcript` — so a separate
  field would repeat it. smia still derives gender INTERNALLY to order
  candidates (`pos` -> headword -> gender); it is simply not emitted. The
  `pos` list stays.

Do not "improve" this into a filter, and do not move the ordering back
into the caller.

## OpenSpec / Opsx Workflow Rules

- **Post-Operation Commit:** Always create a Git commit after running any `opsx` operation.
- **Walkthrough Requirement for `opsx:apply`:** After executing `opsx:apply`, provide a concise, step-by-step walkthrough covering:
  - **UI / Visual Checks:** What key elements or changes to look for in the user interface (high-level, not overly detailed).
  - **Data / Storage Verification:** Where to poke around outside of the codebase (e.g., database tables, local storage, API endpoints, logs).
  - **Testing & Checkout:** Key terminal commands to run and specific UI flows/interactions to manually test.

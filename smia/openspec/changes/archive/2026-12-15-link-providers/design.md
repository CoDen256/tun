## Context

`/links` exists because of D-T3: *"Neither Forvo nor filmot.com has a free,
accessible API, and that's permanent — not a temporary gap a future key
fills."* `tts-afterfixes` TA13 acted on that by moving both providers off
`/tts` onto their own kind, where each answers with a URL for a human to
open.

Half of that premise has expired. The operator holds a Forvo API key
(`FORVO_TOKEN`, already in `smia/.env`), and on 2026-12-15 it was measured
against the live service:

| call | result |
|---|---|
| `word-pronunciations/word/hygge/language/no` | 4 items, full metadata |
| `words-search/search/vilje/language/no` | 4 entries, `num_pronunciations` + inline standard pronunciation |
| `GET pathmp3` | `200`, `audio/mpeg`, 59 696 bytes |
| `GET pathogg` | `200`, `audio/ogg`, 36 027 bytes |
| `user-info/username/<name>` | `[]` — not available on this key tier |

Item shape: `id, word, original, addtime, hits, username, sex, country,
code, langname, pathmp3, pathogg, rate, num_votes, num_positive_votes`.

The complaints that opened this change are both consequences of Forvo's
index being literal — it stores `å overraske`, `et hus` and `med vilje` as
entries in their own right:

```
overraske    0        å overraske   1   alexanderen18
vilje        0        med vilje     1   andrewh1112
hus          1        et hus        1   mabo3  (≠ Angelhead, who recorded 'hus')
```

Sending one query form can therefore return nothing while a recording
plainly exists. That is not a stripping bug — article stripping on `/links`
was verified correct at HEAD across 15 cases (it is `query-forms-and-spellings`
QF1.5, `bare_form`; the running container simply predates it). It is a
mismatch between "one form in, one answer out" and how the source is
organised.

For filmot nothing has changed: still no API, still a URL. What changed is
that the operator wants it scoped to ten YouTube channels instead of all of
YouTube.

## Goals / Non-Goals

**Goals:**

- Make `forvo` answer `/tts` with real recordings, named speakers and
  dialects, under the rules `/tts` already has.
- Scope filmot to an operator-managed channel list, editable from the smia
  page without a restart or a redeploy.
- Keep the package inside smia. No stabbur change, no change to any contract
  stabbur must follow.

**Non-Goals:**

- Making `/links` smart. The forvo link stays a pure function of
  `(query, lang)` — explicitly declined by the operator.
- Deriving a speaker's dialect from provider data. The API does not carry
  the information; see D4.
- Re-fixing article stripping. Already correct at HEAD.
- Touching the device plane, or any other `/tts` provider's behaviour.

## Decisions

### D1 — forvo joins `/tts` instead of getting a new kind

The alternative was a third kind ("recordings a human must click through
to"). Rejected: `/tts` already means *"audio bytes exist"*, and Forvo's
bytes are fetchable (measured above). A new kind would duplicate the
candidate contract, the audio cache, the speaker/dialect join and the
ordering rules for one provider.

`forvo` stays registered on `links` as well. The two registrations answer
different questions — *"where can I look this up"* and *"what recordings
exist"* — and `registry.py` already keys adapters on `(kind, name)`, so one
name serving two kinds costs nothing.

### D2 — two-step lookup: `words-search` to discover, `word-pronunciations` to collect

`words-search` is a substring search returning every entry containing the
term, each with `num_pronunciations` and an inline `standard_pronunciation`.
It maps exactly onto the containment rule `/tts` already specifies, in one
call.

But it returns **one** pronunciation per entry, and entries have more
(`hygge` has four). So the adapter searches once, drops entries with
`num_pronunciations == 0`, and then calls `word-pronunciations` for each
entry it will actually offer.

Alternative considered: `word-pronunciations` on several guessed forms
(`X`, `å X`, `en X`, `et X`, `ei X`). Rejected — five calls to maybe find
what one search finds for certain, and it cannot discover `med vilje` from
`vilje` at all.

Cost control: supersets are **listed, not downloaded** (an existing rule), so
the expensive step is bounded by the exact matches, which is normally one or
two entries. The free tier's daily request budget is the real constraint;
the lookup cache means a repeated query costs nothing.

### D3 — no new vocabulary for forvo

The containment rule and the superset-listing rule were written for dict.cc
and apply verbatim. `å overraske` for query `overraske` is an **exact** match
(same headword once `å` and a leading article are removed), so it is
downloaded; `et lite hus` for query `hus` is a **superset**, so it is listed
with `audio: true` and no `sha256`. This is why the operator's "find `hus`
when I ask for `et hus`" requirement needs no special case: both share a
headword, so both are exact.

### D4 — dialect stays operator-assigned; `country` is a filter, not a dialect

Forvo gives `country` (`Norway`, `Germany`) and nothing finer. There is no
`user-info` action on this key tier, and no flag adds location fields to a
pronunciation item. A city appears on forvo.com profile pages, but reading
it would mean scraping a Cloudflare-protected page (a plain fetch returns
`403`) and then guessing a dialect from a town — for which smia's
`PLACE_DIALECT` table would be the right tool if the data existed. It does
not, so the dialect is assigned by hand.

`speaker_dialect` is reused as-is. It is already keyed on
`(provider, speaker)` with the documented intent *"so any future provider
that names its speakers uses the same table"* — this is that provider. No
new table, no new endpoint, no new page; forvo rows simply appear in the
existing speakers list.

`country` does one job: a non-Norwegian contributor never becomes a
candidate for `lang=nb` (operator decision). A consequence worth noting:
such a speaker never reaches the speakers page either, because that list is
derived from cached `/tts` candidates.

### D5 — `filmot_channels` is a separate provider, not a second URL on `filmot`

The operator wants both the channel-scoped search and the unfiltered one.
Three shapes were available:

1. `filmot` returns two URLs → breaks `{provider, url}`, and stabbur renders
   one button per entry keyed on the provider name.
2. `/links` entries gain a `label` → stabbur must render the new field, which
   drags stabbur into the package.
3. **A second registered provider.**

Chosen: 3. It keeps the links-api rule *"one entry per registered link
provider"* literally true, and — verified in `stabbur/ui/ui.js` and
`settings_store.py` — stabbur derives its link list from smia's `/providers`
catalogue, appends a provider it has never seen **enabled**, and labels each
button with the provider's own name. So the new link appears in stabbur with
**no stabbur change**, and gets an independent on/off switch under
Settings → Audio → Links for free.

Consequence accepted: the button reads `filmot_channels`. That matches the
existing convention (`dictcc_api` is displayed raw too), and a prettier label
is exactly what option 2 would have cost.

### D6 — a provider may be withheld from `/links`

With no channel enabled, a `channelID=`-less URL from `filmot_channels` would
be a silent duplicate of `filmot`. Returning an entry with a null URL would
push the branch into every caller. So the provider contributes **no entry**,
and the rule becomes "one entry per registered link provider **that has
something to answer with**". `filmot` is always offered, so clearing the
list is a safe act with an obvious meaning.

This does not weaken `/links`'s no-network guarantee: the channel list is
smia's own stored configuration, read from its database, not a call out.

### D7 — `hideDeleted=1` is added, correcting D4 of `dictcc-parsing-fixes`

That change recorded the parameter as *incidental to the operator's paste*.
It appeared again in the URL the operator pasted for this change, and on
being asked directly they confirmed it is intentional. Recorded as an
explicit correction rather than silently flipped, so the earlier reasoning
is not re-derived later from the archived note.

### D8 — channel names are resolved from `og:title`, best effort, on add only

Ten bare `UC…` strings are unreadable, which is the argument for storing a
name. YouTube's Data API needs a key the operator does not have; oEmbed
`404`s for channels (measured). The channel page's `og:title` works with no
key — **all ten of the operator's channels resolved on the first try**
(`TVNorge`, `Norsklærer Karense`, `Norwegian Teacher - Karin`, `Speak Norsk`,
`Røst`, `Visit OSLO`, `Norsk med Aria`, `Ola Norwegian`,
`Erlend - Way 2 Norway`, `uttale.no`).

It is a scrape, so it is treated as unreliable by construction: one fetch, at
add time, never on a lookup; a failure leaves the name empty and **never
fails the add**; the name is always editable and a typed name is never
overwritten.

### D9 — two tabs, using the ecosystem's existing convention

`Overview` keeps the page's current three sections in their current order;
`Settings` holds the two configuration sections. The tab control reuses the
`.tabs` + `button[aria-selected]` pattern already in `stabbur/ui/ui.css` and
`ore/ui/app.css`, in smia's own palette, rather than inventing a third.
Accepted mockup: `mockups/smia-link-providers.html`.

## Risks / Trade-offs

- **Forvo's free tier has a daily request budget** → the lookup cache already
  makes a repeat query free; supersets are listed rather than downloaded, so
  a broad word costs one search plus the exact matches, not one call per
  entry. If the budget is hit, `forvo` fails like any provider and the other
  `/tts` providers are unaffected.
- **`words-search` is a substring match, so a common noun returns noise**
  (`hus` → 14 entries, including full sentences) → zero-recording entries are
  dropped, which culls `hus` to six; the rest are listed, not downloaded, so
  noise costs bytes in a JSON array and nothing else. The operator chose the
  full superset contract with eyes open.
- **The `og:title` scrape may be blocked from the VPS** even though it works
  locally → best-effort by design; the add succeeds and the operator types
  the name. Worth confirming on the live host, which is a checklist item, not
  a build blocker.
- **`forvo` now appears in two kinds** → a reader of `registry.py` may take
  its "no accessible API and never will" comment at face value. That comment
  is corrected in place as part of this change rather than left to mislead.
- **Non-Norwegian contributors are silently dropped** → a genuinely
  Norwegian speaker living abroad is lost with them. Accepted by the operator
  in preference to a noisy list; it is reversible in one predicate, and the
  rule is written down as a requirement so the loss is not mistaken for a bug.

## Migration Plan

One Alembic migration creating the channel table. No data migration: the
table starts empty, and an empty allowlist is a defined state —
`filmot_channels` is simply not offered until the operator adds channels.

Seeding the ten channels is an **operator act**, not a migration: paste the
filmot URL from the backlog item into the add field, which extracts all ten
ids and resolves their names. This belongs in `OPERATOR-CHECKLIST.md`.

Rollback is removing the provider registration; the table can be left in
place harmlessly.

Cache note: `/links` answers are cached, and both filmot URLs change
(`hideDeleted=1`, and the new provider). Stale `links` cache rows must be
invalidated on deploy — the builder decides the mechanism, and the step must
reach `OPERATOR-CHECKLIST.md`.

## Open Questions

None blocking. Two things are deliberately left to the builder:

- The exact request budget strategy against Forvo (batching, back-off) if the
  free tier's daily limit is reached in practice.
- Whether the channel list's reorder control is drag or up/down buttons — the
  mockup shows a fixed order and the spec requires only that the order is
  stable and stored.

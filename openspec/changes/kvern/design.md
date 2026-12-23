# Design: kvern

## Context

See `proposal.md` for the why. The operator settled scope, search behaviour, results layout, ignoring, categories and the name one topic at a time, then approved the clickable mockup (2026-12-22).

**No request has been made to NRK during design**, because its robots.txt blocks AI agents by name. The facts below come from yt-dlp's NRK extractor, the community client `davidtoska/nrk-klient` (NRK's own API schema plus recorded responses) and an older Kodi add-on. The operator confirmed one thing live: `https://tv.nrk.no/se?v=MUHU09005017&t=10m0s` opens at 10:00.

**NRK facts**

| What | Where | Notes |
|---|---|---|
| All titles | `psapi.nrk.no/medium/tv/letters/{letter}/indexelements` | 29 requests, one per letter (no digit list: "0-9" answers 500), about 12,000 titles, with `isGeoBlocked` and `hasOndemandRights` |
| All titles again (not one category's) | `/medium/tv/categories/{id}/indexelements` | a bare array like the letters; the list itself is `/medium/tv/categories`, a bare array of `{id, displayValue}`. **Whichever category is asked for, the answer is the whole catalogue** (trial, 2026-12-23), including the titles that start with a digit, which no letter has; see K5 |
| A show | `/tv/catalog/series/{id}` | category `{id, name}`, artwork, season links. `sequential` shows carry all their episodes in this one response; `standard` and `news` shows need one request per season |
| A season | `/tv/catalog/series/{id}/seasons/{sid}` | per episode: rights, geo block, availability, duration, original title |
| A single programme | `/tv/catalog/programs/{id}` | the same fields, for titles that are not series |
| Subtitle tracks | `/playback/manifest/program/{id}` | `playable.subtitles[]` with type, label and a WebVTT URL on `undertekst.nrk.no`; `nonPlayable` with a reason |
| Slow down | HTTP 429 with `Retry-After` | typically 600 s |
| Open at a time | `https://tv.nrk.no/se?v={id}&t=1t20m4s` | hours `t`, minutes `m`, seconds `s`; confirmed live |

- In a small sample, 58 of 66 titles were open worldwide, and 7 of 17 playable programmes had no subtitles, mostly older ones.
- News dominates: one regional news show has 96 monthly seasons, Dagsrevyen has 602.
- Tracks labelled "Norsk – på all tale" appear to mean Norwegian speech. A foreign documentary carried only the plain "Norsk" track.
- NRK labels Nynorsk subtitles as plain Norwegian.

**Search measurements** (1.5 million synthetic Norwegian lines, 4 CPU, 2 GB container)

| Query | Lines found | First page, grouped | All counts |
|---|---|---|---|
| `det` | 298,630 | 9 ms | 13 ms |
| `gå`, all forms | 37,943 | 7 ms | 6 ms |
| `det er en`, all forms | 30,265 | 7 ms | 73 ms |
| `gikk hjem`, all forms | 271 | 23 ms | 3 ms |

This ran the exact ranking of K7, including category order and grouping. The real corpus may be 20–30 times larger.

**Measured again at that size during the build** (task 3.7; 30,000,000 lines, 16 CPU, `tests/test_speed.py`). The corpus is built by sampling words from the real fixture, so the term-frequency distribution is a real Norwegian one; it is HARSHER than NRK's, with `det` on 37% of lines against the 20% of the table above.

| Query | Lines found | First page | The counts | The filter counts |
|---|---|---|---|---|
| `det` | 11,171,522 | **92 ms** | 304 ms | 321 ms |
| `gå`, all forms | 3,364,065 | **21 ms** | 114 ms | 117 ms |
| `det er en`, all forms | 322,468 | **42 ms** | 95 ms | 95 ms |
| `gikk hjem`, all forms | 4,932 | **18 ms** | 10 ms | 10 ms |
| `*fisk*` | 1,132,608 | **31 ms** | 50 ms | 52 ms |
| `det`, within 2018–2023 | 2,311,217 | **88 ms** | 520 ms | 251 ms |

Indexing those 30 M lines took 9.3 minutes and 4.8 GB.

**Two things this changed, and the risks they came from.**

1. *"If counts become slow, results are shown first and counts follow"* (Risks, below) **happened**. At this size the exact total, the number of shows, the year chart and one count per show on the page were 937 ms plus forty more counts, against 92 ms for the forty lines. So `/api/search` answers with the rows and `/api/search/counts` with the numbers, which the page fills in when they arrive; and the numbers themselves are now ONE terms aggregation on `show` — its buckets sum to the total, their number is the show count, and each is that show's "N more" — instead of forty-three passes. The filter counts are batched the same way, by the query each needs rather than by the filter it leaves out: 1,562 ms to 321 ms.
2. *A leading wildcard was 45× slower than anything else.* `*fisk*` compiles to an unanchored regex, which walks the whole term dictionary — and "Best match" runs the same query about fifty times, once per tier and category. It is resolved to the terms the index actually holds once per request and cached per index generation: 1.22 s to 21 ms on the small corpus, and 31 ms here.

## Goals / Non-Goals

**Goals**
- The mockup, 1-1, on real data. Every deviation is listed in "Where the mockup stands in for something real".
- Search that feels instant while typing.
- A crawl that can be stopped, restarted or crash at any moment without losing or repeating work.

**Non-Goals**
- Video, audio, radio and podcasts.
- Any way around a geo block.
- NRK's third-party export (it needs an API key the operator does not have).
- Phrases split across two subtitle lines. As in the mockup, a match lies within one line.
- A result cache. Search is fast enough, and saved searches show what is new instead.
- Multiple users.

## Where the mockup stands in for something real

Everything not listed here is implemented as shown, including wording, spacing, motion and keyboard behaviour.

| In the mockup | In kvern |
|---|---|
| Invented shows, lines and numbers; the "Mockup…" footer note | Real data; no footer note |
| Drawn pictures | NRK's own artwork for the show, in the same frames. The browser loads it from NRK's image host and kvern stores only the URL. A missing picture leaves a plain tile |
| "Opens tv.nrk.no at 12:01" message | NRK opens in a new tab |
| Opens with `gå på trynet` already typed | `/kvern/` without a query opens the Saved and Recent view (`screens/08`) with the box focused. With a query in the URL it opens those results |
| `#search`, `#library` addresses | Real addresses: every search with its filters, every show, and every page. Back works |
| Years 1998–2026 | From the earliest year that has subtitles to this year |
| Simulated crawl | The real one. Before the first crawl the Pause button reads "Start" |
| Exact total and finish time from the start | While some categories have not been read yet, both are estimates and read "of about 96 300 programmes" and "about 35 hours left" (K5) |
| "Show more" only in the flat list | Also after 40 shows, and after every 30 lines inside an unfolded show |
| Saving a search forgets forms you switched off | Saved searches and addresses remember them |

**States the mockup does not show.** Each uses an existing component and one short line:
- Nothing downloaded yet: the search page shows "Nothing to search yet" with a button to the Crawler.
- Database down: pages load, and search, library and crawler say they are unavailable. They recover on their own.
- Crawler process not running: the status line under the big number reads "Crawler is not running" and the mill in the logo stands still.
- NRK asked to slow down: the status line reads "NRK asked to slow down, continues at 14:30".

## Decisions

### K1. One project, two processes from one image
`kvern-crawler` writes; `kvern-backend` serves the API and the UI. Restarting or redeploying the UI never interrupts the crawl, and a stuck crawl never slows down search. Both are Python on `libs/pyservice`, like stabbur, smia, shadow and ore. The backend listens on 5059, on the internal network only.

They talk through the database: the UI writes the wanted state (running or paused, speed, order, "check now", "check this episode again"), and the crawler reads it before every request. That is why a changed setting applies from the next programme without a restart.

*Rejected:* one process with a background thread (a deploy would interrupt the crawl); a queue service (nothing here needs one).

### K2. Three stores, each with one job
- **Files on the `kvern_data` volume are the original copy:** each subtitle file exactly as NRK served it, compressed, plus the raw list of tracks it was chosen from.
- **The `kvern` database** holds the catalogue, states, crawl progress and history, settings, saved and recent searches, and ignores.
- **The search index is disposable.** One command rebuilds it from the other two. At the measured rate, 30 million lines take about 10 minutes.

Everything derived from a file (lines, language, translated or not) can be recomputed without asking NRK again.

### K3. Search engine: Tantivy, embedded
It is a library, not a service, so there is nothing more to run. On the same data it answered a common word in 1 ms against 66 ms for Postgres, and used 153 MB against 586 MB. Only the crawler writes the index; the backend opens it read-only and picks up new commits.

*Rejected:* Postgres full text (slower on common words and counts); Meilisearch or Elasticsearch (another service, and no control over the ranking in K7).

### K4. One index entry per subtitle line
A "line" is one WebVTT cue with its text rows joined, markup removed. It carries programme, show, category, date, year, language, translated flag, state and start time. When a programme's attributes change (it expires, it changes category), its entries are replaced. Category order, switched-off categories and ignores are applied at query time, so they take effect on the next search without touching the index.

### K5. Crawl in three passes, shared by one limiter
1. **Titles:** the letter lists. Minutes.
2. **Categories:** the category lists, for the names, and one category's listing for the titles no letter has. *Corrected 2026-12-23:* the listings do not say which category a title is in, so the category always comes with pass 3 and unread titles wait under "Other".
3. **Series first, then per category.** Every series is opened once, which gives its category (one request each). Then, in the operator's crawl order: read each show and its seasons, then for each available episode fetch the track list and the subtitle file.

This keeps "drama is searchable within the first hours", after the hour or more it takes to open the series. Single programmes learn their category only when they are fetched, so they come when "Other" does. The price is that the total is not known until every category has been read, so it is estimated (titles × average programmes per title so far) and labelled "about".

Norway-only and expired episodes are recognised in the catalogue and cost no further request.

Every request goes through one limiter: crawl, nightly check and "Check again" together never exceed the chosen speed. The finish time is the number of requests left divided by the speed. A full crawl is roughly 150,000–200,000 requests, so about 2 days at 1 request per second.

Progress is one row per programme, written in the same transaction as its result. A restart continues at the next unfinished row.

### K6. Being a polite client
- 1 request per second by default, one connection, never faster than 4.
- On 429: stop everything for `Retry-After` (10 minutes if absent), record it in the history, then continue at the same speed.
- On a server error or timeout: one retry, then the programme is marked failed and retried in the next nightly check or by hand.
- A plain client name (`kvern/1.0`), with no personal details.

### K7. Ranking
For "Best match", in this order:
1. **Tier.** 1: exactly as typed. 2: other forms, same order. 3: all the words in the same line, in any order.
2. **Category**, in the operator's search order.
3. **Newest first.**

So an exact match in News beats another form in Drama. A part-word match (`*fisk*`) counts as exact. With several alternatives (`|`), a line takes its best tier.

The engine runs one query per tier and category and stops when the page is full. Tier 1 is a phrase query, tier 2 a phrase query with alternatives per word, tier 3 a plain "all of these". Grouping asks for shows in the same order, with their counts.

"Newest" and "Oldest" are purely by date. Shuffle is stable until it is chosen again.

### K8. Word forms from Norsk Ordbank, both written standards
A typed word is looked up in Norsk Ordbank, and all forms of every dictionary word it belongs to are its forms. `gikk` finds `gå`, `går`, `gått`; `hunden` finds `hund`, `hunder`, and Nynorsk `hundar`, `hundane`.
- Bokmål comes from the file already in `smia/providers/nbno/`, mounted read-only, as ore does (D170). It has no Nynorsk forms, so Språkbanken's Nynorsk 2012 file is added beside it. It has the same format.
- **Only forms that occur in the subtitles are shown and searched,** most frequent first. The dictionary also lists `gåtte` and `trynede`, which would only be noise.
- A spelling shared by several words brings all their forms: `var` brings `er` and also `varer`. Exact matches still come first, and one click drops a form.

*Rejected:* a stemmer (it cannot connect `gå` and `gikk`, and it cannot show the forms); smia's API (a runtime dependency for data that is a file).

### K9. Norwegian speech or translation
Derived per programme from the stored track list and original title: **Norwegian** if there is an "all speech" track, **translated** if there is none and the original title is foreign, otherwise **unknown**. Only *translated* is hidden by default, so a wrong guess never hides an unknown. The trial crawl checks this rule on 200 programmes before the full crawl, and the rule can be changed later without fetching anything again.

If several Norwegian tracks exist, the "all speech" one is used.

### K10. Bokmål or Nynorsk
Decided per programme by counting marker words (`eg`, `ikkje`, `ein`, `kva` against `jeg`, `ikke`, `en`, `hva`). Stored, shown as the "Nynorsk" tag, and used by the language filter.

### K11. State of a show
A show's state comes from its episodes: *Upcoming* if all are upcoming; *Expired* if everything that aired has expired; otherwise *Subtitled* if any available episode has subtitles; otherwise *Norway only* if any is; otherwise *No subtitles*. *Ignored* overrides all of them. The library opens with the most recently aired shows first.

### K12. The map of the crawl
One square is 100 programmes. For each finished 100, the square takes the state that is furthest behind its true share so far. Colours therefore match the real proportions, squares never change after they appear, and the result is the mixed picture of the mockup.

### K13. Nightly check
At the set time (03:00 by default): read the title lists, then the shows that are new, still running, or have upcoming episodes, plus one thirtieth of all others. That spreads the monthly recheck of Norway-only shows and finds late changes. Subtitles younger than a week are fetched once more after a week, because live subtitles are often corrected. Both are switches in settings. If a full crawl is running, the check runs first and the crawl then continues.

### K14. Two backups
- **Daily git backup:** the `kvern` database joins the set, without the data of its rebuildable tables (catalogue, programmes, word forms). Settings, saved searches, ignores and history are in it. Ignores are keyed by NRK's own ids, so they survive a rebuild.
- **Yearly archives:** one compressed file per programme year with the original subtitle files and their catalogue rows. After a check, only the years that changed are rewritten. A restore from the archives needs no request to NRK.

Subtitles stay out of the git backup: an estimated 1–2 GB that would be committed again and again.

### K15. Links, last
`GET /api/links?q=` answers with the best lines and their NRK addresses, the number of hits, and the address of the full search in kvern. It uses the same search as the UI, so ignored shows, switched-off categories and the default filters apply. smia calls it from inside the network with `INTERNAL_TOKEN`.

smia's `links-api` currently promises "no network call", so its side needs its own small change in `smia/openspec/`, written when this stage starts. The contract it will rely on is `specs/kvern-links`.

### K16. The mockup becomes the UI
The UI is plain HTML, CSS and JavaScript, like the other projects, and is built from the mockup's own markup, styles and scripts with the invented data replaced by API calls. The tests run a stand-in for NRK that serves **the mockup's own shows, lines and pictures**. The same query must then give the same screen in both, and `mockup_checks.py` runs against the real UI.

## Risks / Trade-offs

- **NRK changes or withdraws an endpoint** → responses are checked on arrival; an unexpected shape stops the run with a history entry instead of storing nonsense. Everything already downloaded keeps working.
- **The category lists no longer exist** → K5's fallback; only the order of the first hours is affected.
- **The translation rule is wrong for many shows** → the trial checks it first; it hides only what it is sure of.
- **The index is much larger than the test data** → common words and counts grow with the corpus. The trial and the first category measure it. If counts become slow, results are shown first and counts follow.
- **Artwork loaded from NRK** → NRK sees that a browser requested a picture. That already happens when a hit is opened.
- **The archives sit on the same server as the data** → they protect against a broken database or index, not against losing the server. Their folder is a setting, so copying it elsewhere needs no change here.

## Migration Plan

1. Deploy with the stack. The `kvern` database and role appear on boot, and nothing is crawled until Start is pressed.
2. Trial crawl of 200 programmes across categories. Check the translation rule, the category lists, disk use and speed.
3. Press Start for the full crawl.
4. Last stage: the links API, then smia's companion change.

**Rollback:** remove the include line and the gateway zone. No other service depends on kvern until smia's companion change, which leaves out the link when kvern does not answer.

## Open Questions

- Where should the yearly archives be copied to, off the server? The folder is configurable, so this can be answered after the first full crawl.

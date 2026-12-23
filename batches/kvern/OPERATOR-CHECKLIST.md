# Operator checklist — batch kvern

Run top to bottom after deploying. Everything here was verified by agents
against a stand-in for NRK; **nothing in kvern has ever spoken to NRK**, and
the last section is where that changes — with your go-ahead and not before.

## Package `kvern` — search over NRK's subtitles

### 1. Deploy

Standard pull / build / restart, plus two one-time things:

```sh
git pull && docker compose up -d --build
```

- **A seventh database.** `postgres/init/bootstrap.sh` creates the `kvern`
  database and role on every boot, so this needs no step of its own — but
  check it happened:
  ```sh
  docker compose logs postgres-init | tail -5          # "role kvern: created"
  docker compose exec postgres psql -U tunadmin -d postgres \
    -c "\l" | grep kvern
  ```
- **The word-form table fills itself** on the backend's first ready boot
  (about 15 s, 1.08 M rows from Norsk Ordbank). Watch for it:
  ```sh
  docker compose logs kvern-backend | grep ordbank
  ```
- **A new provider file is in the repository**:
  `smia/providers/nbno/20220201_norsk_ordbank_nno_2012.tar.gz` (8.95 MB,
  CC BY, Språkbanken). It is the Nynorsk half of the dictionary; without it
  `gjekk` would not find `gå`.
- **Disk.** kvern's volume (`kvern_data`) will grow to an estimated 5–10 GB
  over a full crawl: the subtitle files, the search index and the yearly
  archives. Check the server has it before section 4.

No schema migration to run by hand — `kvern-backend` migrates itself on boot
(serve before migrate, D157), and this is kvern's first schema, so there is
nothing to migrate FROM.

### 2. Check the stack before anything crawls

```sh
curl -s https://<site>/kvern/ -u operator:<token> -o /dev/null -w '%{http_code}\n'   # 200
curl -s https://<site>/kvern/ -o /dev/null -w '%{http_code}\n'                       # 401
docker compose ps kvern-backend kvern-crawler        # both healthy
docker compose port kvern-backend 5059 || echo "no published port — correct"
```

- The status page lists **kvern** with the millstone mark, and the zone
  switcher in every other service's page has a `kvern` link.
- `/kvern/` opens on **Saved and Recent** with the search box focused and
  says **"Nothing to search yet"** with a button to the Crawler.
- The Crawler page says **Start**, `0 of about … programmes`, and the mill
  in the logo stands still.

### 3. Look at the pages (nothing has been crawled yet)

Each of these should load and say in one line what is unavailable, not break:

- Search, Library, Crawler, Settings on the desktop.
- The same four on the phone — and **install it** (Chrome's "Add to home
  screen"): it should open full-screen with the millstone icon.
- Stop the database for a minute (`docker compose stop postgres`) and open
  each page: every one still renders and says the database is not reachable.
  Start it again; search works **without a reload**.

### 4. The trial against NRK — YOUR DECISION

This is the first time anything in the stack contacts NRK. `tasks.md` 8.1–8.3
require your explicit go-ahead, so they were NOT run.

> **2026-12-23: your first trial failed** on its first request: NRK's title
> list has a different shape than kvern expected. That and four more wrong
> guesses are fixed against recorded NRK answers (`kvern/tests/recorded/`).
> Deploy the fix before running this again.
>
> **The second trial, the same day, read all 29 letters** and then stopped:
> kvern also asked for a "0-9" list, which NRK does not have. That is removed.
> The next trial continues from the letters already read, so the "about a
> minute at 0" below is much shorter. Afterwards, search the Library for a show
> whose title starts with a digit: nobody knows where NRK lists those.
>
> **The third trial worked** (2026-12-23, at 4 requests a second): 200
> programmes, 82 subtitled, 118 without, 18 074 lines, no failures, no 429.
> Sampled transcripts, the Nynorsk tag and search were right. Nothing marked
> "Translated" turned up, so that rule is still unchecked.
>
> **The fourth trial put every show into one category**: NRK answers each
> category's list with the whole catalogue, and kvern believed it. Fixed, and
> repaired by itself on the first start after the deploy: everything goes to
> "Other" and gets its category back from its own page. Subtitles are kept.
> 105 shows starting with a digit came in with that list.
>
> **Disk:** 832 KB of originals and 2.6 MB of index for those 18 074 lines,
> about 200 bytes a line. The 30 million lines `design.md` plans for would be
> about 6 GB; 5–10 GB stays the figure to keep free.

```sh
# 200 programmes spread over the categories, at 1 request a second
# <site> is the real hostname, on the VPS too: the gateway does not answer to
# `localhost`. It must print {"ok":true}.
curl -sS --fail-with-body -X POST -u operator:<token> \
     https://<site>/kvern/api/crawler/trial \
     -H 'Content-Type: application/json' -d '{"n": 200}'
```

Then open the Crawler page and watch: it says **"Trial, 12 of 200"** with the
current title, the mill turns, and **Stop trial** ends it (what it fetched is
kept). It reads the title lists first, so the count stays at 0 for the first
minute. To follow the log on the VPS:

```sh
docker compose logs -f --tail 100 kvern-crawler | grep -v _health
```

If a title list cannot be read, the trial stops and its history row says why.
When it finishes, check in the history
row "Trial, 200 programmes":

- the three counts (subtitled / no subtitles / Norway only) look plausible;
- **no 429** appeared at 1 request a second;
- open a few programmes in the Library and read their transcripts — are the
  lines right, are the Nynorsk tags right, is anything wrongly marked
  "Translated"?

Then measure what it cost:

```sh
docker compose exec kvern-crawler du -sh /data/originals /data/index
```

**If anything about NRK's answers was wrong**, that is expected and it is
what the trial is for: `kvern/nrk/shapes.py` was written from yt-dlp and a
community client, never from NRK itself. A wrong shape shows up as failures
in the history with a reason, never as "no subtitles" — report what you see
and it becomes a backlog item.

### 5. The full crawl

Only after the trial looks right:

- For the first hour or more the crawl only opens series pages, to learn their
  categories, and few or no subtitles come in. After that your order applies.
  "Other" holds the ~7,500 single programmes; leave it last unless you want
  those first.
- Settings → put the categories in the order you want them **downloaded**
  (that list is independent of the results order).
- Crawler → **Start** (it says **Resume** if you ran a trial before
  2026-12-23's fixes; same thing). About two days at 1 request a second.
- It survives restarts and deploys; pausing stops it within one programme.

### 6. The flows to try live

From `acceptance.md`, phrased for a person:

1. Search `gå på trynet`. The first hit should be an exact one, solid
   yellow; other forms are underlined. Drop `gikk` from the chips — the
   lines that only matched through it disappear, and the counts follow.
2. Drag across the year chart. Only those years remain, and the address in
   the bar carries them. Paste that address into the phone — same search.
3. Open a hit's `…` menu → **Ignore this show**. It goes at once; press
   **Undo** in the toast and it comes back. Ignore it again, reload: still
   gone, and listed under Settings → Ignored and in the Library.
4. Star a search. After the next nightly check it should show **"N new"**
   until you open it.
5. Press **Open at** on a hit: NRK opens a few seconds before the line.
   Change Settings → "Open at NRK" to **On the line** and check it lands
   exactly on it.
6. Library → **Norway only**: grey pictures, and the count matches the
   list. Open one, press **Check again** on an episode: "Checking", then
   "Still Norway only".
7. Crawler → **Check for new**, and watch the history row that appears.
7b. **While the full crawl is running** (section 5), drag the speed slider
   from 1 to 2. The time left should roughly halve at once. This is the one
   acceptance criterion no agent could watch in a browser — it needs a crawl
   in flight, and by the time the tests ran the test crawl had finished. The
   rate itself IS proven: a test measures the gaps between requests in the
   stand-in's own log and they never go under the chosen speed, including
   while "Check again" is pressed.
8. Settings → **Back up now**. It writes one file per year; press it again
   with nothing changed and it rewrites none. Then **Download**: it saves
   all of them as one `kvern-archive-<date>.tar`. Keep it off the server.

### 7. Two things you may notice, and why

- **The form chips are shorter than the mockup's.** The approved screen
  showed `gå går gikk gått gående gjekk` and `trynet tryne tryner trynene`;
  the real one shows only the forms that actually occur in the subtitles,
  most frequent first (design K8). On a full corpus most of them will come
  back.
- **The crawler's map is sparse until the crawl is large.** One square is a
  hundred programmes (design K12), so the dense picture in the mockup only
  appears once tens of thousands are in.

### 8. Still to come

- **smia's companion change** (design K15): a link provider that calls
  `/kvern/api/links` and offers kvern's search address when there are hits.
  It is written when you want that stage, and it amends `links-api`'s "no
  network call" promise.
- ~~Where the yearly archives are copied to, off the server.~~ Settled
  2026-12-23: you download them now and then (Settings → **Download**).

### 9. What the build measured, so you know what to expect

- **A full crawl of the test stand-in** — 21 shows, 155 programmes, 1441
  lines — took **2 minutes at 4 requests a second**, with 0 failures. NRK's
  real catalogue is about 12,000 titles, so design.md's "about two days at 1
  request a second" still looks right.
- **Search on a corpus the size the real one will reach** (30 million lines,
  built and measured during the build; the table is in `design.md`): the
  first page of results is **18–92 ms**. The numbers beside them — the
  total, "in N shows", the year chart — are an order of magnitude dearer, so
  the page draws the results first and fills the numbers in a moment later.
  On anything smaller than a few million lines you will not see the gap.
- **An eleventh category called "Other"** will appear in both category lists.
  That is design K5's fallback: a title whose category has not been read yet
  waits there rather than being left out. It empties itself as the crawl
  reaches those titles.
- The index for 30 M lines was **4.8 GB**; the subtitle files are on top of
  that. Watch `docker compose exec kvern-crawler du -sh /data/*` after the
  trial.


### 10. What the review changed, after the build was working

An independent reviewer went through the whole diff and found seventeen
defects. All of them are fixed; three are worth knowing about because they
would have reached you.

- **`Shuffle` would have 500'd the search page.** It is a STORED default, so
  choosing it once would have broken every load until you reached Settings
  again. Every sort is now checked, grouped and flat.
- **An unreadable answer from NRK was recorded as the fact "no subtitles."**
  If NRK moved its subtitle list, the crawl would have marked programmes as
  having none — no failure, no retry, and a resume would have re-derived the
  same wrong answer from disk without asking again. It was proved end to
  end: twenty subtitled programmes became twenty-five "no subtitles", with
  zero failures in the history. Eleven unreadable shapes now fail loudly and
  name the field that moved. **This is what §4's trial is really checking.**
- **A page of results could under-fill and then say there was nothing more.**
  One daily news programme can own the newest lines, and the walk stopped
  after a guessed number of lines rather than when it had found the shows.
  At full size the page would have read "11 171 522 lines in 4 876 shows"
  above about five results and no "Show more".

Smaller ones you may notice: the nightly check now fires on YOUR clock
(`TZ`, default `Europe/Oslo`) rather than UTC — "03:00" used to mean 04:00
in Norway; the mill in the logo turns on every page rather than only the
crawler page; the crawler page says when the database is unavailable instead
of leaving the last numbers on screen looking current; and every button that
writes something now tells you when the write failed, rather than showing
the cheerful message regardless.

One operational rule the review produced: **stop `kvern-crawler` before
rebuilding the index.** The command now refuses otherwise, and says why —
the swap would pull the index out from under the crawler's open writer and
everything it indexed afterwards would be silently lost.

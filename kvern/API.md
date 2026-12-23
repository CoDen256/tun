# kvern's internal contract

The one place the backend, the crawler and the UI agree. Nothing here is
public: every route sits behind the operator gate (`libs/pyservice/auth.py` —
the gateway marker or `INTERNAL_TOKEN`), and `/_health` is the single
exemption.

All routes are served **unprefixed**; the gateway strips `/kvern` and passes
`X-Forwarded-Prefix: /kvern`, which only the PWA manifest and `/icon.svg`
need (`libs/pyservice/prefix.py`).

Errors are `{"error": "<slug>", "detail": "<sentence>"}` with a real status.
With the database down the shared guard answers 503 for everything under
`/api/`, and the UI prints the one line the spec asks for — the pages
themselves are never guarded, so they always load.

## Shapes

```
Line     { i:int, ms:int, t:str }                       # i = index within the programme
Hit      { prog, show, cat, year, ms, i, t, tier:1|2|3,
           nn:bool, tr:bool, exp:bool, count:int|null } # count: lines in this show, grouped mode only
ShowRef  { id, t, cat, art:str|null, nn:bool, tr:bool }
EpRef    { id, show, sn:int|null, en:int|null, dated:bool, y:int,
           date:str|null, m:int, st:str, lines:int }
Filters  { cat:[str], show:[str], y:[int,int]|null, lang:"all"|"nb"|"nn",
           tr:bool, exp:bool }                          # exactly the mockup's F0()
Term     { w:str, exact:bool, re:str|null, fs:[str]|null }
Group    { must:[{ex:bool, w:[Term]}], not:[{ex:bool, w:[Term]}] }
```

`Group`/`Term` are the **parsed query, resolved against the word-form
table**, returned so the browser can mark the hits itself with the mockup's
own `matchLine`/`paint` — one definition of "which form matched", shared by
the ranking on the server and the yellow on the page.

## Search

**THE PAGE ASKS FOR ROWS AND COUNTS SEPARATELY.** On a full corpus the
numbers beside the results — the total, "in N shows", the year chart, each
show's "N more" — are an order of magnitude dearer than the forty lines
themselves (measured on 30 M lines: 92 ms against 304 ms). So `/api/search`
answers with rows and `counts=1` is how everything that is NOT a page —
`/api/links`, a saved search's "N new", the tests — asks for both at once.
`design.md`'s own risk note is the authority: "results are shown first and
counts follow".

```
GET /api/search
  q      the query, verbatim
  off    comma-separated forms the operator dropped
  cat, show   repeatable
  y0,y1  inclusive year range
  lang   all|nb|nn      tr,exp  1|0
  sort   best|newest|oldest|shuffle
  group  1|0            limit (default 40), offset
  counts 1 to include the numbers inline (default: off — see above)
->
{ total:int|null, shows:int|null, rows:[Hit], more:bool, counted:bool, ready:bool,
  query:{ groups:[Group], forms:{word:[form]}, show_match:ShowRef|null, error:null|str },
  years:[{y,n}], refs:{ shows:{id:ShowRef}, eps:{id:EpRef} },
  empty:[{label,key,n}]            # only when total == 0
}
```

* `rows` is already ranked and, in grouped mode, already one per show with
  `count` set. Unfolding a show asks for `show=<id>&group=0&limit=30`.
* `years` always counts with **every filter except the year range**, which
  is what the chart has to show while a range is selected.
* `empty` offers only changes that would give results, each with its count.

```
GET /api/search/counts   same parameters as /api/search
-> { total, shows, years:[{y,n}], per_show:{show:n}, truncated:bool,
     empty:[{label,key,n}] }          # `empty` only when total == 0
```
One aggregation where it can be: the `show` buckets sum to the total, their
number is the show count, and each is that show's "N more".

```
GET /api/search/facets   same parameters
-> { cat:[{k,t,n}], show:[{k,t,n}], lang:{all,nb,nn}, truncated:bool }
```
Each count is "how many lines with the other filters in place". `t` is the
category's or show's name; `k` is NRK's own id, which every other route keys
on — they differ (`drama` / `Drama`).

```
GET /api/saved        -> [{id, q, off, f:Filters, sort, new:int, desc:str}]
POST /api/saved       {q, off, f, sort}      -> the row
POST /api/saved/<id>/open  -> {}             # resets `new`
DELETE /api/saved/<id>
GET /api/recent       -> [str]               # at most 7, newest first
POST /api/recent      {q}
```

## Catalogue

```
GET /api/shows?q=&cat=&state=
-> { counts:{all,sub,none,geo,exp,soon,ign}, cats:[str], shows:[ShowRef + {st, subs, eps}] }
GET /api/show/<id>
-> { show:ShowRef + {d, y:[from,to], orig, st, cat}, seasons:[{n, eps:[EpRef + {line}]}] }
GET /api/episode/<id>
-> { ep:EpRef, show:ShowRef, lines:[Line] }
POST /api/episode/<id>/check-again -> 202 {state:"checking"}
GET  /api/episode/<id>/check-again -> {state:"checking"}
                                   |  {state:"done", st, label, lines}
    The UI asks, then polls. The CRAWLER does the fetching, through the one
    rate limiter — so "Check again" can never be a request that bypasses the
    speed the operator chose.
POST /api/ignore      {scope:"show"|"episode", id}
DELETE /api/ignore    {scope, id}
```

## Crawler

```
GET /api/crawler
-> { started:bool, running:bool, alive:bool, now:str|null,
     done:int, total:int, approx:bool, percent:int|null,
     trial:{done:int, n:int}|null, working:bool, finished:bool,
     rps:float, eta_seconds:int|null, throttled_until:str|null,
     counts:{s,n,g,f,w}, field:[{c, on, done, total, cells:[str], pct}],
     runs:[{id,d,k,n,m,bad,note,items:[[label,value]]}], next:str|null }
POST /api/crawler/start | /pause | /resume | /check | /retry {run} | /trial {n} | /trial/stop
```

`field[].cells` is the map of design K12, one character per 100 programmes
(`s n g f` or `c` for the one in progress, `""` for not yet reached) —
computed on the server so the colours match the real proportions and never
change once drawn.

## Settings and backup

```
GET  /api/settings -> { group, sort, lead, night, time, rps, reread, recheck,
                        cats:{search:[{c,on}], crawl:[{c,on}]},
                        ignored:[{w,id,t,k}], archive:{bytes,files,at,state} }
PATCH /api/settings  any subset of the scalar keys
PUT  /api/settings/categories {list:"search"|"crawl", order:[str]}
PUT  /api/settings/categories/<c> {list, on}
POST /api/settings/reshuffle -> {seed}   # choosing Shuffle again really re-shuffles
POST /api/backup  -> 202 {state:"working"}   # the crawler writes; poll /api/settings
GET  /api/backup/download -> kvern-archive-<date>.tar, every yearly archive; 404 when there is none
GET  /api/boot    -> { settings, span:[y0,y1], index_ready:bool, lines:int }
    Everything the page needs before it can draw anything, in one request.
```

## Links (design K15, spec kvern-links)

```
GET /api/links?q=&limit=      limit 1..50, default 5
-> { q, total, search_url, links:[{t, show, episode, date, ms, lang, url}] }
```

`search_url` is the PUBLIC address of the search page
(`KVERN_PUBLIC_URL`, i.e. `$TUN_PUBLIC_BASE/kvern/?q=…`), for internal callers
too: they send no gateway header and hand the address to a browser. Without
the value it falls back to the forwarded prefix.

Same search, same defaults, same ignores as the page. Different shows while
there are enough. 503 within a second when search is unavailable — never an
empty success.

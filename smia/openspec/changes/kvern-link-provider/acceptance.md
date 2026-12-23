# acceptance — kvern-link-provider

Each criterion is an end state to **observe** on the running stack, through the
API or in the browser. Pick the words from what kvern holds at the time.

- **KL-A1** `GET /providers` lists `kvern` under `links` and under no other kind.
- **KL-A2** `POST /links` for a word kvern has lines for holds a `kvern` entry. Its `url` starts with the public address, and opening it shows kvern's search with at least one hit.
- **KL-A3** `POST /links` for a made-up word holds no `kvern` entry, still holds `forvo` and `filmot`, and records no kvern failure on smia's health page.
- **KL-A4** `å ta farvel (med noen/noe)` opens kvern's search for `ta farvel`, without quotes.
- **KL-A5** A word looked up with no hits, then indexed by the crawler, has the link on the next normal lookup. The same holds in reverse after ignoring the only show that says it.
- **KL-A6** With `kvern-backend` stopped, `/links` answers `200` with the other links in under 2 seconds, and smia's health page shows the kvern failure. Once it is started again, the link returns without restarting smia.
- **KL-A7** `POST /links` with `lang: "de"` holds no `kvern` entry.
- **KL-A8** In stabbur, the audio sheet of a word with hits shows a `kvern` row that opens the search in a new tab, and Settings → Audio → Links can move it and switch it off. No file under `stabbur/` was changed.

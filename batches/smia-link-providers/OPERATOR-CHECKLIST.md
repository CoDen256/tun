# smia-link-providers

## smia /links providers (forvo, filmot) — change `link-providers`

Deployed by the standard pull / build / restart of **smia only**. Nothing
else in the stack changed; stabbur is untouched by this change on purpose.

### Before the restart

1. **`FORVO_TOKEN` must be in `smia/.env` on the host.** It is a smia-only
   secret, so it lives there and nowhere else (D151). Without it `forvo`
   simply does not appear under `tts` — the service starts fine and the
   `forvo` *link* still works. Check:
   `grep -c '^FORVO_TOKEN=' smia/.env` → `1`.

### Migration (one-time, runs automatically)

2. `alembic upgrade head` runs at boot. The new revision is
   **`b4e7d1a95c23` — `filmot_channel`**. It creates the channel table
   (empty) and, in the same step, **deletes every cached `/links` row**:
   both filmot URLs change in this release (`hideDeleted=1` is added), so
   every stored answer is stale the moment it runs. `lookup_cache` is a
   cache; nothing is lost. No action from you — but if you ever roll this
   back, run the delete by hand:
   ```sh
   docker compose exec postgres psql -U smia -d smia \
     -c "DELETE FROM lookup_cache WHERE kind = 'links';"
   ```
   Confirm afterwards:
   ```sh
   docker compose exec smia-backend alembic current   # -> b4e7d1a95c23 (head)
   ```

### Seeding the ten channels (one-time, yours to do)

3. Open `/smia/` → **Settings** → **Filmot channels**, paste the filmot URL
   from the backlog item (the one carrying ten comma-separated `channelID`s)
   into **Add channel**, and submit. All ten are added in the URL's order
   and their names resolve from each channel page — about a second, since
   they are fetched concurrently.
   **This is the step that confirms the `og:title` fetch works from the
   VPS.** If the names come back empty, the channels are still added
   correctly and you can type names in; the search itself is unaffected.
   *(It is worth checking: the fetch deliberately sends no `User-Agent`
   override, because YouTube answers a browser-shaped UA with a JS-only
   shell that has no `og:title`. If the VPS's egress rewrites headers, this
   is where it will show.)*

### Live flows to test

4. **`/smia/` opens on Overview.** Provider catalog, Manual try-it and
   Provider health; Speakers and Filmot channels are NOT visible until you
   click **Settings**. Arrow keys move between the two tabs.
5. **Provider catalog** lists `forvo` under BOTH `tts` and `links`, and
   `filmot` + `filmot_channels` under `links` only.
6. **Try-it → kind `tts`, provider `forvo`, query `overraske`.** You should
   get a recording of **`å overraske`** by `alexanderen18` with a play
   control — the empty answer is exactly what this change exists to kill.
   Then `vilje` (→ `med vilje`, listed, download glyph), `et hus` (→ two
   recordings, `hus` by Angelhead and `et hus` by mabo3), and `hygge`
   (→ three Norwegian speakers; the German contributor is never offered).
7. **Settings → Speakers** now lists the forvo speakers you just heard, each
   `— unassigned —`. Assign one a dialect, re-run that lookup, and confirm
   the candidate carries it. Unassigned speakers carry no `dialect` key at
   all — that is correct, not a bug.
8. **Settings → Filmot channels:** untick one channel → the generated
   `filmot_channels` URL loses that id and the count reads `9 of 10`.
   Untick all ten → the box says `filmot_channels` is **not offered** and
   the plain `filmot` URL is still there. Remove a channel → it is gone;
   unticking is how you park one.
9. **In stabbur's audio sheet**, the links row should show three buttons:
   `forvo`, `filmot_channels`, `filmot`, with `filmot_channels` carrying
   the channel ids. Settings → Audio → Links has an independent toggle for
   it. **If stabbur does not show it, refresh its view of smia's provider
   catalogue** — no stabbur code change is needed or wanted here.
   *(Known, outside this change: `forvo` may not appear in stabbur's Audio →
   **Providers** list until that same catalogue refresh happens. If it is
   still missing afterwards, that is a new backlog item.)*

### Not verified by the build, left to you

- **`FORVO_TOKEN` absent** (acceptance L1.11): removing it from `smia/.env`
  and restarting should drop `forvo` from `/providers`' `tts` list and make
  `POST /tts {provider: "forvo"}` answer `400`, while the `forvo` **link**
  keeps working. Not tested — it needs an env edit and a restart.
- **Forvo's daily request budget.** One uncached lookup costs one search
  plus one call per offered entry; a broad noun can therefore cost ~7-20
  calls. Repeats are free (cached). If the free tier runs out, `forvo`
  fails like any provider and the other `/tts` providers are unaffected.
- **Forvo's audio host.** The download sends a browser UA and a
  `forvo.com` Referer, because stabbur hit a live 403 without them. It
  answers 200 either way from here; the VPS's IP is the untested one.

### One expectation in `acceptance.md` that the code deliberately does not meet

- **L1.9** says `hygge` returns three candidates. It returns **four**: the
  three Norwegian speakers of `hygge`, plus `hygge seg` **listed** with
  `audio: true` and no bytes fetched. That is the containment rule L1.5
  requires, applied consistently — the criterion's count was written before
  the superset entry was noticed. Not a defect; recorded here so it is not
  reported as one.

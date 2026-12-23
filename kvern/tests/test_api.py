"""
The HTTP surface, against the mockup's world (API.md, spec kvern-search and
kvern-catalogue).

FAST ON PURPOSE. These run on SQLite and a throwaway index in a second, so
every spec scenario has somewhere cheap to live; the browser suite
(`tests/browser/`) then checks that the PAGE does the right thing with these
answers, and does not re-check the answers themselves.
"""

from __future__ import annotations

from datetime import datetime, timezone

from tests.conftest import AUTH

Q = "gå på trynet"


def get(client, path, **params):
    return client.get(path, query_string=params, headers=AUTH)


def search(client, **params):
    """`counts=1` because these tests are about the ANSWERS. The page itself
    asks for rows and counts separately — see `Engine.search` — and
    `test_the_page_gets_its_rows_without_paying_for_the_counts` covers that
    split on its own."""
    return get(client, "/api/search", **{"q": Q, "counts": 1, **params}).get_json()


# --- the gate -------------------------------------------------------------


def test_every_api_route_is_behind_the_operator_gate(seeded):
    for path in ("/api/search", "/api/shows", "/api/crawler", "/api/settings",
                 "/api/saved", "/api/recent", "/api/boot", "/api/links"):
        assert seeded.get(path).status_code == 401, path


def test_health_is_the_one_exemption(seeded):
    assert seeded.get("/ping").status_code == 401
    # /_health is registered by scripts/bootstrap.py, not by app.py, so the
    # exemption is asserted where it is declared instead.
    from pyservice.auth import UNAUTHENTICATED_PATHS

    assert UNAUTHENTICATED_PATHS == ("/_health",)


# --- search ---------------------------------------------------------------


def test_the_operators_own_numbers(seeded):
    """Acceptance criterion 5."""
    body = search(seeded)
    assert (body["total"], body["shows"]) == (14, 10)
    assert body["rows"][0]["t"] == "Da får jeg gå på trynet, da."
    assert body["rows"][0]["tier"] == 1
    assert body["rows"][0]["count"] == 4


def test_the_parsed_query_comes_back_for_the_browser_to_paint_with(seeded):
    body = search(seeded)
    group = body["query"]["groups"][0]
    assert [t["w"] for t in group["must"][0]["w"]] == ["gå", "på", "trynet"]
    assert "gikk" in body["query"]["forms"]["gå"]
    # Only forms that occur in the subtitles (design K8).
    assert "gående" not in body["query"]["forms"]["gå"]


def test_dropping_a_form(seeded):
    """Acceptance criterion 7."""
    assert search(seeded, off="gikk")["total"] == 10


def test_the_year_chart_ignores_the_year_filter(seeded):
    body = search(seeded, y0=2018, y1=2023)
    assert body["total"] == 8
    assert sum(y["n"] for y in body["years"]) == 14


def test_the_facet_counts_are_what_choosing_them_gives(seeded):
    """Acceptance criterion 10 — "the numbers equal the number of lines after
    choosing them", checked by actually choosing them."""
    facets = get(seeded, "/api/search/facets", q=Q).get_json()
    for row in facets["cat"]:
        if not row["n"]:
            continue
        assert search(seeded, cat=row["k"])["total"] == row["n"], row
    for row in facets["show"][:5]:
        assert search(seeded, show=row["k"])["total"] == row["n"], row
    for key, n in facets["lang"].items():
        assert search(seeded, lang=key)["total"] == n, key


def test_one_show_as_a_filter_shows_every_line(seeded):
    """Spec "One per show or every line", last sentence."""
    body = search(seeded, show="nattskiftet")
    assert len(body["rows"]) == 4
    assert all(row["count"] is None for row in body["rows"])


def test_the_no_hits_suggestions_all_lead_somewhere(seeded):
    """Acceptance criterion 14."""
    body = search(seeded, q="sauene", y0=2018, y1=2023)
    assert body["total"] == 0
    ways = body["empty"]
    assert {"label": "Search all years", "key": "y", "n": 1} in ways
    assert all(way["n"] > 0 for way in ways)


def test_a_query_rewrite_is_offered_when_it_would_help(seeded):
    """The two ways out that change the QUERY — the mockup's `nil()`."""
    # Those two words are never adjacent in that order, but they are in
    # fourteen lines — so "match every word form" is offered, with its count.
    body = search(seeded, q='"trynet gå"')
    assert body["total"] == 0
    rewrite = next(way for way in body["empty"] if way["key"].startswith("q:"))
    assert rewrite["label"] == "Match every word form" and rewrite["n"] == 14


def test_expired_and_translated_are_out_by_default_and_can_be_let_in(seeded):
    """Spec "Filters with counts", last scenario."""
    plain = search(seeded, q="trynet")["total"]
    assert search(seeded, q="trynet", exp=1)["total"] > plain
    assert search(seeded, q="havet", tr=1)["total"] >= search(seeded, q="havet")["total"]


# --- saved and recent -----------------------------------------------------


def test_a_saved_search_keeps_its_filters_and_reports_what_is_new(seeded):
    created = seeded.post(
        "/api/saved",
        json={"q": Q, "off": ["gikk"], "f": {"cat": ["Drama"], "show": [], "y": [2018, 2023],
                                              "lang": "all", "tr": False, "exp": False},
              "sort": "newest"},
        headers=AUTH,
    )
    assert created.status_code == 201
    rows = get(seeded, "/api/saved").get_json()
    assert len(rows) == 1
    row = rows[0]
    assert row["q"] == Q and row["off"] == ["gikk"] and row["sort"] == "newest"
    assert row["f"]["y"] == [2018, 2023]
    assert "Drama" in row["desc"] and "2018–2023" in row["desc"] and "Newest" in row["desc"]
    # Everything was indexed before it was saved, so nothing is new.
    assert row["new"] == 0


def test_recent_keeps_seven_distinct_searches_newest_first(seeded):
    for word in ["en", "to", "tre", "fire", "fem", "seks", "sju", "åtte"]:
        seeded.post("/api/recent", json={"q": word}, headers=AUTH)
    rows = get(seeded, "/api/recent").get_json()
    assert len(rows) == 7
    assert rows[0] == "åtte" and "en" not in rows


# --- the library ----------------------------------------------------------


def test_each_state_count_equals_the_list_it_gives(seeded):
    """Acceptance criterion 22's first sentence."""
    counts = get(seeded, "/api/shows").get_json()["counts"]
    for state, n in counts.items():
        listed = get(seeded, "/api/shows", state=state).get_json()["shows"]
        assert len(listed) == n, state


def test_norway_only_lists_three(seeded):
    body = get(seeded, "/api/shows", state="geo").get_json()
    assert len(body["shows"]) == 3
    assert {s["t"] for s in body["shows"]} == {"Cupkampen", "Sommerhuset", "Havnegata 9"}


def test_all_excludes_the_ignored_show(seeded):
    body = get(seeded, "/api/shows", state="all").get_json()
    assert all(s["t"] != "Syng med Roar" for s in body["shows"])
    assert body["counts"]["ign"] == 1


def test_a_show_page_has_its_seasons_newest_first(seeded):
    body = get(seeded, "/api/show/nattskiftet").get_json()
    assert body["show"]["t"] == "Nattskiftet"
    numbers = [season["n"] for season in body["seasons"]]
    assert numbers == sorted(numbers, reverse=True)
    assert any(ep["line"] for season in body["seasons"] for ep in season["eps"])


def test_an_expired_programme_keeps_its_transcript(seeded):
    """Spec "An expired programme keeps its subtitles"."""
    body = get(seeded, "/api/episode/loftet-1-2").get_json()
    assert body["ep"]["st"] == "exp"
    assert len(body["lines"]) > 0
    assert search(seeded, q="trynet")["total"] < search(seeded, q="trynet", exp=1)["total"]


def test_ignoring_an_episode_removes_only_that_one(seeded):
    before = search(seeded)["total"]
    seeded.post("/api/ignore", json={"scope": "episode", "id": "nattskiftet-1-2"}, headers=AUTH)
    after = search(seeded)
    assert after["total"] == before - 2          # two of nattskiftet's four are in that episode
    assert any(row["show"] == "nattskiftet" for row in after["rows"])
    seeded.delete("/api/ignore", json={"scope": "episode", "id": "nattskiftet-1-2"}, headers=AUTH)
    assert search(seeded)["total"] == before


# --- settings -------------------------------------------------------------


def test_the_two_category_lists_do_not_touch_each_other(seeded):
    """Spec "Category lists in settings"."""
    seeded.put("/api/settings/categories",
               json={"list": "search", "order": ["News", "Drama", "Humour", "Entertainment",
                                                 "Documentary", "Lifestyle", "Nature", "Culture",
                                                 "Sport", "Children"]}, headers=AUTH)
    body = get(seeded, "/api/settings").get_json()
    assert body["cats"]["search"][0]["c"] == "News"
    assert body["cats"]["crawl"][0]["c"] == "Drama"
    assert search(seeded)["rows"][0]["show"] == "kvelden"


def test_a_category_switched_off_for_results_is_still_downloaded(seeded):
    """Spec "Categories switched off for results are hidden"."""
    seeded.put("/api/settings/categories/Children", json={"list": "search", "on": False},
               headers=AUTH)
    assert all(row["show"] != "bjorn" for row in search(seeded)["rows"])
    crawl = get(seeded, "/api/settings").get_json()["cats"]["crawl"]
    assert next(c for c in crawl if c["c"] == "Children")["on"] is True
    # Choosing it as a filter shows it for that search.
    assert search(seeded, cat="Children")["total"] == 1


def test_a_setting_the_page_cannot_produce_is_refused(seeded):
    assert seeded.patch("/api/settings", json={"lead": 9}, headers=AUTH).status_code == 400
    assert seeded.patch("/api/settings", json={"rps": 7}, headers=AUTH).status_code == 400
    assert seeded.patch("/api/settings", json={"time": "25:00"}, headers=AUTH).status_code == 400
    assert seeded.patch("/api/settings", json={"nonsense": 1}, headers=AUTH).status_code == 400


def test_choosing_shuffle_as_the_default_bumps_the_seed(seeded):
    before = get(seeded, "/api/settings").get_json()
    seeded.patch("/api/settings", json={"sort": "shuffle"}, headers=AUTH)
    first = [row["t"] for row in search(seeded, sort="shuffle", group=0, limit=40)["rows"]]
    seeded.post("/api/settings/reshuffle", headers=AUTH)
    second = [row["t"] for row in search(seeded, sort="shuffle", group=0, limit=40)["rows"]]
    assert sorted(first) == sorted(second)
    assert first != second


# --- the crawler's own page ----------------------------------------------


def test_the_crawler_page_before_anything_has_run(seeded):
    body = get(seeded, "/api/crawler").get_json()
    assert body["started"] is False and body["running"] is False
    # 130 subtitled programmes, less the 8 belonging to the ignored show:
    # the crawl will never fetch those, so they are not its picture either.
    assert body["counts"]["s"] == 122
    assert len(body["field"]) == 10
    assert body["runs"] == []


def test_the_operators_wishes_are_written_not_acted_on(seeded):
    """Design K1: the UI writes what it wants and the CRAWLER does it. The
    one way to prove nothing was fetched here is that no run row appeared."""
    seeded.post("/api/crawler/start", headers=AUTH)
    seeded.post("/api/crawler/check", headers=AUTH)
    body = get(seeded, "/api/crawler").get_json()
    assert body["started"] is True
    assert body["runs"] == []


def test_a_trial_is_shown_while_it_runs_and_can_be_stopped(seeded):
    """The page judged a trial by the full crawl's switch and said
    "Everything is in" over a working crawler."""
    from db.models import Run
    from db.session import get_sessionmaker

    seeded.post("/api/crawler/trial", json={"n": 200}, headers=AUTH)
    with get_sessionmaker()() as session:
        session.add(Run(kind="trial", status="running", programmes_done=12,
                        detail={"programmes": 200}))
        session.commit()

    body = get(seeded, "/api/crawler").get_json()
    assert body["trial"] == {"done": 12, "n": 200}
    assert body["working"] is True
    # The full crawl is a separate decision and has not been made.
    assert body["started"] is False and body["running"] is False

    seeded.post("/api/crawler/trial/stop", headers=AUTH)
    body = get(seeded, "/api/crawler").get_json()
    assert body["trial"] is None and body["working"] is False


def test_the_catalogue_a_trial_read_is_not_called_running_afterwards(seeded):
    from db.models import Run
    from db.session import get_sessionmaker

    with get_sessionmaker()() as session:
        session.add(Run(kind="full", status="running", detail={"letters": []}))
        session.commit()
    row = get(seeded, "/api/crawler").get_json()["runs"][0]
    assert (row["k"], row["m"]) == ("Titles, read for the full crawl", "ready")
    seeded.post("/api/crawler/start", headers=AUTH)
    row = get(seeded, "/api/crawler").get_json()["runs"][0]
    assert (row["k"], row["m"]) == ("Full crawl started", "running")


def test_nothing_read_yet_is_not_everything_is_in(seeded):
    """The VPS on 2026-12-23: started, idle, and no title list read. The page
    hid the button, so the full crawl could not have been started."""
    from db.models import Run, Setting, Show
    from db.session import get_sessionmaker
    from nrk.shapes import LETTER_KEYS

    seeded.post("/api/crawler/start", headers=AUTH)
    seeded.post("/api/crawler/pause", headers=AUTH)
    assert get(seeded, "/api/crawler").get_json()["finished"] is False

    with get_sessionmaker()() as session:
        session.add(Run(kind="full", status="done",
                        detail={"letters": list(LETTER_KEYS), "cats": [], "all_titles": True}))
        for show in session.query(Show):
            show.last_checked_at, show.seasons_pending = datetime.now(timezone.utc), 0
        session.commit()
    assert get(seeded, "/api/crawler").get_json()["finished"] is True

    with get_sessionmaker()() as session:
        session.query(Show).filter(Show.id != "syng").first().last_checked_at = None
        session.commit()
    assert get(seeded, "/api/crawler").get_json()["finished"] is False


def test_check_again_asks_and_waits(seeded):
    posted = seeded.post("/api/episode/cupen-2026-1/check-again", headers=AUTH)
    assert posted.status_code == 202 and posted.get_json()["state"] == "checking"
    polled = get(seeded, "/api/episode/cupen-2026-1/check-again").get_json()
    assert polled["state"] == "checking"


def test_boot_gives_the_page_everything_it_needs_at_once(seeded):
    body = get(seeded, "/api/boot").get_json()
    assert body["index_ready"] is True and body["lines"] == 1441
    assert body["span"][0] == 1999
    assert body["settings"]["cats"]["search"][0]["c"] == "Drama"


def test_the_page_gets_its_rows_without_paying_for_the_counts(seeded):
    """Design.md's "Risks": on a full corpus the counts are the slow half, so
    the page asks for rows first and fills the numbers in. Measured on 30 M
    lines: 92 ms for the rows against 304 ms for the counts."""
    rows = get(seeded, "/api/search", q=Q).get_json()
    assert rows["counted"] is False
    assert rows["total"] is None and rows["years"] == []
    assert len(rows["rows"]) == 10
    assert all(row["count"] is None for row in rows["rows"])

    counts = get(seeded, "/api/search/counts", q=Q).get_json()
    assert counts["total"] == 14
    assert counts["shows"] == 10
    assert counts["per_show"]["nattskiftet"] == 4
    assert sum(y["n"] for y in counts["years"]) == 14


def test_the_counts_route_carries_the_ways_out_when_there_are_none(seeded):
    counts = get(seeded, "/api/search/counts", q="sauene", y0=2018, y1=2023).get_json()
    assert counts["total"] == 0
    assert {"label": "Search all years", "key": "y", "n": 1} in counts["empty"]


def test_shuffle_works_on_the_path_the_page_actually_uses(seeded):
    """A review found `sort=shuffle` 500ing for the PAGE and only the page:
    `Engine.search` compared the result-set size against a cap, and the page
    is the one caller that asks for rows without counts, so the size was
    `None`. Sticky, too — Shuffle is a stored default — so the search page
    would have 500ed on every load until Settings was reached."""
    for sort in ("best", "newest", "oldest", "shuffle"):
        for group in ("1", "0"):
            r = get(seeded, "/api/search", q=Q, sort=sort, group=group)
            assert r.status_code == 200, (sort, group, r.status_code)
            assert r.get_json()["rows"], (sort, group)


def test_a_grouped_page_finds_every_show_even_when_one_dominates(seeded):
    """The walk used to stop after a guessed number of LINES, so a show that
    owned the newest lines of its bucket could fill the budget alone — a
    handful of rows, `more: false`, and a count line underneath saying there
    were thousands. Nattskiftet owns four of this query's fourteen lines."""
    rows = get(seeded, "/api/search", q=Q, limit=3).get_json()
    assert len(rows["rows"]) == 3
    assert rows["more"] is True
    assert len({r["show"] for r in rows["rows"]}) == 3
    full = get(seeded, "/api/search", q=Q, limit=40).get_json()
    assert len(full["rows"]) == 10 and full["more"] is False


def test_the_crawler_page_survives_a_programme_that_is_not_finished(seeded):
    """A WAITING programme is the normal state during a crawl, and the page
    must count it as Waiting rather than fall over.

    This is a regression test for a self-inflicted defect: `crawl/field.py`'s
    `legend_key` returned `""` for an unfinished programme — correct for its
    only caller, which is told about finished ones only — and the crawler
    page was given that same function on the strength of the two copies
    looking identical. They were not. `/api/crawler` then raised
    `KeyError('')` for the whole of any crawl, which is exactly when the
    operator is watching it.
    """
    from db.models import Programme
    from db.session import get_sessionmaker

    with get_sessionmaker()() as session:
        # ORDERED, and never the ignored show's. `limit(3)` with no order is
        # whatever the database feels like returning: under `-n 8` it started
        # handing back `syng` rows, which are deliberately not counted, and
        # the test failed about one run in eight. A flaky test is worse than
        # no test.
        chosen = (
            session.query(Programme)
            .filter(Programme.show_id != "syng")
            .order_by(Programme.id)
            .limit(3)
            .all()
        )
        for programme in chosen:
            programme.state = "waiting"
        session.commit()

    body = get(seeded, "/api/crawler").get_json()
    assert body["counts"]["w"] == 3
    assert body["eta_seconds"] and body["eta_seconds"] > 0
    # 155 programmes, less the 8 of the ignored show.
    assert sum(body["counts"].values()) == 147
    # No percentage until a crawl has been started: there is nothing to be a
    # percentage OF (spec kvern-ui, "while a crawl is unfinished").
    assert body["percent"] is None
    seeded.post("/api/crawler/start", headers=AUTH)
    started = get(seeded, "/api/crawler").get_json()
    assert isinstance(started["percent"], int) and 0 <= started["percent"] <= 100


def test_an_ignored_show_is_not_the_crawls_unfinished_business(seeded):
    """"The system SHALL NOT fetch new subtitles for an ignored show" (spec
    kvern-crawler) — so an episode of one sits `waiting` for as long as the
    ignoring lasts, correctly. Counting it as work made the crawler page
    promise a finish that never came: "8 waiting, about 4 seconds left", for
    ever, with the percentage stuck below 100. Found on a live stack after a
    real crawl, not in a fixture."""
    from db.models import Programme, Show
    from db.session import get_sessionmaker

    with get_sessionmaker()() as session:
        show = session.get(Show, "syng")
        for programme in session.query(Programme).filter(Programme.show_id == "syng").limit(4):
            programme.state = "waiting"
        session.commit()
        total_with = len(session.query(Programme).filter(Programme.show_id == "syng").all())

    before = get(seeded, "/api/crawler").get_json()
    assert before["counts"]["w"] == 0, "an ignored show is not waiting on anything"
    assert before["eta_seconds"] is None
    assert before["done"] == before["total"]
    # 155 programmes, less the ignored show's.
    assert before["total"] == 147

    # Stop ignoring, and they become the crawl's business again — which is
    # also when it will fetch them ("When ignoring ends, it SHALL fetch what
    # was missed").
    seeded.delete("/api/ignore", json={"scope": "show", "id": "syng"}, headers=AUTH)
    after = get(seeded, "/api/crawler").get_json()
    assert after["counts"]["w"] == 4
    assert after["eta_seconds"] and after["eta_seconds"] > 0
    assert after["total"] == before["total"] + total_with

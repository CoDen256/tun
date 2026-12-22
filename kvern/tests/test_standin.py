"""
tests/test_standin.py — the stand-in's own tests (tasks 2.1, "its own tests
check the shapes").

WHAT THESE ARE FOR. The stand-in is the ground under every other test in
sections 2–7: if it serves a shape `nrk/shapes.py` cannot read, or a letter
listing that loses a title, every later failure points at the wrong file. So
each endpoint here is run through the REAL parser — never through a copy of it
in the test — and the WebVTT through a reference reader written out in full
below, because "well-formed" is the one claim a parser under test cannot make
about itself.

These tests prove the stand-in agrees with `shapes.py`. They cannot prove that
either agrees with NRK; task 8.2 is what does that.
"""

from __future__ import annotations

import html as html_mod
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pytest

from standin import MOCKUP_WORLD, SERIES_TYPE, STANDALONE, StandIn, letter_bucket

from nrk import shapes

ROOT = Path(__file__).resolve().parents[2]  # the monorepo


# --- plumbing ----------------------------------------------------------------


@pytest.fixture(scope="module")
def nrk():
    with StandIn() as standin:
        yield standin


@pytest.fixture(autouse=True)
def _clean(nrk):
    """Every test starts from the fixture's initial world, log included — the
    log assertions below would otherwise read each other's requests."""
    nrk.reset()


def get_json(url: str, timeout: float = 10.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def get_text(url: str, timeout: float = 10.0) -> tuple[str, str]:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode("utf-8"), r.headers.get("Content-Type", "")


def series_of(fixture) -> list[str]:
    return [s["id"] for s in fixture["shows"] if s["id"] not in STANDALONE]


def letter_url(nrk, letter: str) -> str:
    """Æ, Ø and Å have to be percent-encoded: `http.client` refuses a request
    line that is not ASCII. The real client needs the same quoting, which is
    why it is spelled out here rather than hidden in the stand-in."""
    return nrk.url(shapes.LETTERS.format(letter=urllib.parse.quote(letter)))


# --- the fixture is the mockup, still ----------------------------------------


def test_fixture_still_matches_the_mockup(nrk):
    """The one guard against the drift `extract_fixture.mjs` exists to prevent.
    If this fails the mockup changed: re-run
    `node kvern/tests/standin/extract_fixture.mjs`."""
    src = nrk.fixture["source"]
    mockup = ROOT / src["file"]
    assert mockup.exists(), src["file"]
    digest = sha256(mockup.read_bytes()).hexdigest()
    assert digest == src["sha256"], (
        "the mockup changed since fixture.json was extracted; re-run "
        f"`node {src['extracted_by']}`"
    )


def test_fixture_totals(nrk):
    f = nrk.fixture
    assert len(f["cats"]) == 10
    assert len(f["shows"]) == 21
    assert len(f["episodes"]) == 155
    assert sum(len(e["lines"]) for e in f["episodes"]) == 1441
    # One still per show, and every show points at one that exists.
    assert set(f["art"]) == {s["art"] for s in f["shows"]}
    assert all(svg.startswith("<svg ") and 'viewBox="0 0 160 90"' in svg
               for svg in f["art"].values())


def test_the_mockups_first_screen_is_reachable(nrk):
    """Criterion 5 wants 14 lines in 10 shows for `gå på trynet`, with
    "Da får jeg gå på trynet, da." first. That is only true once `loftet` is
    expired (its line is the fifteenth) — which is what MOCKUP_WORLD is for."""
    f = nrk.fixture
    hits = [
        (e["show"], e["state"], l["t"])
        for e in f["episodes"]
        for l in e["lines"]
        if "trynet" in l["t"]
    ]
    assert len(hits) == 15
    live = [h for h in hits if h[0] != "loftet"]
    assert len(live) == 14
    assert len({h[0] for h in live}) == 10


# --- categories --------------------------------------------------------------


def test_categories_parse(nrk):
    cats = shapes.parse_categories(get_json(nrk.url(shapes.CATEGORIES)))
    assert [name for _, name in cats] == nrk.fixture["cats"]
    assert all(ident and ident == ident.lower() for ident, _ in cats)


def test_category_listings_cover_every_show_once(nrk):
    cats = shapes.parse_categories(get_json(nrk.url(shapes.CATEGORIES)))
    seen = Counter()
    for ident, _ in cats:
        url = nrk.url(shapes.CATEGORY_ELEMENTS.format(category=ident))
        for el in shapes.parse_index_elements(get_json(url)):
            seen[el.id] += 1
    assert set(seen) == expected_index_ids(nrk.fixture)
    assert all(n == 1 for n in seen.values()), seen


# --- the A-Z listing ---------------------------------------------------------


def expected_index_ids(fixture) -> set[str]:
    """A series is one entry; a standalone title is one entry per programme."""
    out = set()
    for show in fixture["shows"]:
        if show["id"] in STANDALONE:
            out |= {e["id"] for e in fixture["episodes"] if e["show"] == show["id"]}
        else:
            out.add(show["id"])
    return out


def test_every_letter_parses_and_every_show_is_in_exactly_one(nrk):
    seen = Counter()
    buckets = {}
    for letter in shapes.LETTER_KEYS:
        for el in shapes.parse_index_elements(get_json(letter_url(nrk, letter))):
            seen[el.id] += 1
            buckets.setdefault(el.title, set()).add(letter)
    assert set(seen) == expected_index_ids(nrk.fixture)
    assert all(n == 1 for n in seen.values()), seen
    # A title is listed under one letter, never two.
    assert all(len(v) == 1 for v in buckets.values()), buckets


def test_letter_buckets_follow_the_first_character(nrk):
    for show in nrk.fixture["shows"]:
        letter = letter_bucket(show["title"])
        assert letter in shapes.LETTER_KEYS
        titles = {el.title for el in shapes.parse_index_elements(get_json(letter_url(nrk, letter)))}
        assert show["title"] in titles


@pytest.mark.parametrize(
    "title, bucket",
    [
        ("Nattskiftet", "n"),
        ("Åpen post", "å"),
        ("Øst for sola", "ø"),
        ("Ærlig talt", "æ"),
        ("71 grader nord", "0-9"),
        ("Émile", "e"),          # outside the Norwegian alphabet -> its base letter
        ("Über alles", "u"),
        ("...og så", "0-9"),     # GUESS: the digit bucket is the catch-all
    ],
)
def test_letter_bucket_rules(title, bucket):
    assert letter_bucket(title) == bucket


def test_a_letter_that_is_not_a_bucket_is_404(nrk):
    with pytest.raises(urllib.error.HTTPError) as exc:
        get_json(nrk.url("/medium/tv/letters/qq/indexelements"))
    assert exc.value.code == 404


# --- series and seasons ------------------------------------------------------


def test_every_series_parses_and_the_type_mix_is_complete(nrk):
    kinds = Counter()
    for show_id in series_of(nrk.fixture):
        info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series=show_id))))
        kinds[info.series_type] += 1
        assert info.id == show_id
        assert info.category_name in nrk.fixture["cats"]
        assert info.image_url and info.image_url.endswith("w=960")
        assert info.seasons, show_id
    # Both code paths of design "NRK facts" must be exercised by one crawl.
    assert kinds["news"] == 2
    assert kinds["sequential"] == 6
    assert kinds["standard"] == 12


def test_sequential_series_carry_their_episodes_and_the_others_do_not(nrk):
    for show_id in series_of(nrk.fixture):
        info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series=show_id))))
        expected = [e for e in nrk.fixture["episodes"] if e["show"] == show_id]
        if info.series_type == "sequential":
            assert len(info.episodes) == len(expected), show_id
            assert {e.id for e in info.episodes} == {e["id"] for e in expected}
        else:
            assert info.episodes == [], show_id


def test_every_season_parses_and_together_they_are_the_show(nrk):
    for show_id in series_of(nrk.fixture):
        info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series=show_id))))
        if info.series_type == "sequential":
            continue
        got = []
        for season in info.seasons:
            url = nrk.url(shapes.SEASON.format(series=show_id, season=season.id))
            got += shapes.parse_season(get_json(url), season_id=season.id)
        expected = [e for e in nrk.fixture["episodes"] if e["show"] == show_id]
        assert {e.id for e in got} == {e["id"] for e in expected}, show_id


def test_dated_episodes_have_no_episode_number_and_carry_their_date(nrk):
    """The mockup marks a news-style programme with a season above 1900; NRK
    marks it by leaving out the episode number. Both must name the same day, or
    the UI prints a different label from the mockup."""
    by_id = {e["id"]: e for e in nrk.fixture["episodes"]}
    checked = 0
    for show_id in ("kvelden", "isbanen", "cupen"):
        info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series=show_id))))
        for season in info.seasons:
            url = nrk.url(shapes.SEASON.format(series=show_id, season=season.id))
            for ep in shapes.parse_season(get_json(url), season_id=season.id):
                want = by_id[ep.id]
                assert ep.dated is True, ep.id
                assert ep.episode_number is None
                assert ep.aired_on.isoformat() == want["airedOn"]
                assert ep.year == want["year"]
                checked += 1
    assert checked == 39  # kvelden 23 + isbanen 12 + cupen 4


def test_undated_episodes_keep_their_numbers(nrk):
    info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="nattskiftet"))))
    assert all(not e.dated and e.episode_number is not None for e in info.episodes)
    assert {(e.season_number, e.episode_number) for e in info.episodes} == {
        (e["seasonNumber"], e["episodeNumber"])
        for e in nrk.fixture["episodes"]
        if e["show"] == "nattskiftet"
    }


def test_availability_carries_the_mockups_window(nrk):
    """The mockup prints "until 3 Mar 2027" under an episode; the stand-in says
    the same thing the way NRK would, so kvern never has to invent it."""
    info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="sommerhuset"))))
    eps = []
    for season in info.seasons:
        url = nrk.url(shapes.SEASON.format(series="sommerhuset", season=season.id))
        eps += shapes.parse_season(get_json(url), season_id=season.id)
    with_note = [e for e in eps if e.available_to]
    assert len(with_note) == 2
    assert all(e.available_to.date().isoformat() == "2027-03-03" for e in with_note)
    assert all(e.availability == "geo" for e in eps)


def test_episode_states_map_onto_availability(nrk):
    """Every mockup state has to come back as the right `shapes.AVAILABILITY`
    value, or "Norway only" and "we never asked" become the same thing."""
    want = {"sub": "available", "none": "available", "geo": "geo",
            "exp": "expired", "soon": "upcoming"}
    seen = Counter()
    for ep in all_episodes(nrk):
        state = nrk.world.episodes[ep.id]["state"]
        assert ep.availability == want[state], ep.id
        seen[ep.availability] += 1
    assert set(seen) == {"available", "geo", "expired", "upcoming"}


def all_episodes(nrk) -> list[shapes.EpisodeInfo]:
    """Every programme, the way a crawl would reach it: series, seasons and the
    standalone programme endpoint."""
    out = []
    for show_id in series_of(nrk.fixture):
        info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series=show_id))))
        if info.series_type == "sequential":
            out += info.episodes
            continue
        for season in info.seasons:
            url = nrk.url(shapes.SEASON.format(series=show_id, season=season.id))
            out += shapes.parse_season(get_json(url), season_id=season.id)
    for show_id in STANDALONE:
        for e in nrk.fixture["episodes"]:
            if e["show"] != show_id:
                continue
            payload = get_json(nrk.url(shapes.PROGRAM.format(program=e["id"])))
            out.append(shapes.parse_program(payload)[0])
    return out


def test_a_crawl_reaches_every_programme_exactly_once(nrk):
    got = all_episodes(nrk)
    assert len(got) == len(nrk.fixture["episodes"])
    assert {e.id for e in got} == {e["id"] for e in nrk.fixture["episodes"]}


# --- the standalone programme ------------------------------------------------


def test_standalone_programmes_parse(nrk):
    expected = [e for e in nrk.fixture["episodes"] if e["show"] in STANDALONE]
    assert expected, "at least one title has to be modelled standalone"
    for want in expected:
        payload = get_json(nrk.url(shapes.PROGRAM.format(program=want["id"])))
        ep, cat_id, cat_name, description = shapes.parse_program(payload)
        assert ep.id == want["id"]
        assert ep.duration_seconds == want["minutes"] * 60  # plain seconds here
        assert not ep.dated and ep.episode_number == want["episodeNumber"]
        assert cat_id == "documentary" and cat_name == "Documentary"
        assert description


def test_a_series_id_is_not_a_programme_id(nrk):
    with pytest.raises(urllib.error.HTTPError) as exc:
        get_json(nrk.url(shapes.PROGRAM.format(program="nattskiftet")))
    assert exc.value.code == 404
    with pytest.raises(urllib.error.HTTPError) as exc:
        get_json(nrk.url(shapes.SERIES.format(series="vinteren")))
    assert exc.value.code == 404


# --- manifests ---------------------------------------------------------------


def manifest(nrk, pid: str) -> shapes.Manifest:
    return shapes.parse_manifest(get_json(nrk.url(shapes.MANIFEST.format(program=pid))))


def test_every_manifest_parses(nrk):
    for ep in nrk.fixture["episodes"]:
        m = manifest(nrk, ep["id"])
        assert m.program_id == ep["id"]
        assert m.raw is not None


def test_non_playable_reasons(nrk):
    want = {"geo": "geo", "exp": "expired", "soon": "upcoming"}
    seen = Counter()
    for ep in nrk.fixture["episodes"]:
        state = nrk.world.episodes[ep["id"]]["state"]
        m = manifest(nrk, ep["id"])
        if state in want:
            assert not m.playable and m.reason == want[state], ep["id"]
            seen[m.reason] += 1
        else:
            assert m.playable and m.reason is None, ep["id"]
    assert seen == Counter({"geo": 15, "upcoming": 2, "expired": 1})


def test_subtitled_programmes_offer_an_all_speech_track(nrk):
    m = manifest(nrk, "sisteferje-1-1")
    assert m.playable and len(m.tracks) == 1
    assert shapes.choose_track(m.tracks).all_speech


def test_a_programme_without_subtitles_offers_an_empty_list(nrk):
    """`none` in the mockup is "No subtitles", which is NOT an availability
    problem: the programme plays, it just has no track. An empty array has to
    stay distinguishable from a failure."""
    m = manifest(nrk, "fjord-1-1")
    assert m.playable and m.tracks == []
    assert shapes.choose_track(m.tracks) is None


def test_two_norwegian_tracks_and_the_all_speech_one_wins(nrk):
    m = manifest(nrk, "nattskiftet-1-2")
    assert [t.label for t in m.tracks] == ["Norsk", "Norsk – på all tale"]
    chosen = shapes.choose_track(m.tracks)
    assert chosen.all_speech and chosen.url.endswith("/nattskiftet-1-2.vtt")
    # Picking the other one has to be visibly wrong, not silently wrong.
    plain, _ = get_text(m.tracks[0].url)
    assert "Oversatt av NRK." in plain and "trynet" not in plain


def test_a_translated_show_has_no_all_speech_track(nrk):
    """K9: translated = no "all speech" track and a foreign original title.
    Both halves have to be readable from the stand-in's answers."""
    m = manifest(nrk, "havet-1-1")
    assert m.playable
    assert not any(t.all_speech for t in m.tracks)
    chosen = shapes.choose_track(m.tracks)
    assert chosen.label == "Norsk" and chosen.language == "nb"
    info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="havet"))))
    assert info.original_title == "The Deep Water"


def test_the_url_key_alternatives_are_exercised(nrk):
    """`shapes.parse_manifest` accepts `webVtt`, `url` and `src`. At least two
    spellings appear in the catalogue, so a broken one cannot hide."""
    raw = get_json(nrk.url(shapes.MANIFEST.format(program="bordet-1-1")))
    assert "url" in raw["playable"]["subtitles"][0]
    raw = get_json(nrk.url(shapes.MANIFEST.format(program="sisteferje-1-1")))
    assert "webVtt" in raw["playable"]["subtitles"][0]


# --- WebVTT ------------------------------------------------------------------

_CUE_TIME = re.compile(
    r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3}) --> (\d{2}):(\d{2}):(\d{2})\.(\d{3})$"
)


def read_vtt(text: str) -> list[dict]:
    """A reference reader, written out rather than imported: the point is to
    check the stand-in's files against an independent idea of WebVTT."""
    assert text.startswith("WEBVTT"), text[:40]
    blocks = [b for b in text.split("\n\n") if b.strip()][1:]
    cues = []
    for block in blocks:
        rows = block.split("\n")
        assert rows[0].isdigit(), rows[0]
        m = _CUE_TIME.match(rows[1])
        assert m, rows[1]
        h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(x) for x in m.groups())
        start = ((h1 * 60 + m1) * 60 + s1) * 1000 + ms1
        end = ((h2 * 60 + m2) * 60 + s2) * 1000 + ms2
        cues.append({"n": int(rows[0]), "start": start, "end": end,
                     "rows": rows[2:]})
    return cues


def plain_text(cue) -> str:
    """What kvern's K4 line is: the rows joined, markup removed, entities
    decoded."""
    joined = " ".join(r.strip() for r in cue["rows"])
    return html_mod.unescape(re.sub(r"<[^>]*>", "", joined)).strip()


def test_every_subtitle_file_is_well_formed_and_is_the_mockups_lines(nrk):
    checked = 0
    for ep in nrk.fixture["episodes"]:
        if nrk.world.episodes[ep["id"]]["state"] != "sub" or not ep["lines"]:
            continue
        text, ctype = get_text(nrk.url(f"/subtitles/{ep['id']}.vtt"))
        assert ctype.startswith("text/vtt")
        cues = read_vtt(text)
        assert [c["n"] for c in cues] == list(range(1, len(ep["lines"]) + 1))
        assert [plain_text(c) for c in cues] == [l["t"] for l in ep["lines"]]
        for i, cue in enumerate(cues):
            assert cue["start"] == ep["lines"][i]["ms"]
            assert cue["end"] > cue["start"]
            if i + 1 < len(cues):
                # 80 ms of air between two cues, never an overlap.
                assert cues[i + 1]["start"] - cue["end"] == 80
            else:
                assert cue["end"] - cue["start"] == 2500
        checked += 1
    assert checked == 130


def test_the_hand_made_oddities_are_there_and_are_lossless(nrk):
    text, _ = get_text(nrk.url("/subtitles/nattskiftet-1-2.vtt"))
    assert "&#229;" in text and "&oslash;" in text   # numeric and named entities
    assert "<i>" in text and "<v Mari>" in text      # markup
    assert any(len(c["rows"]) == 2 for c in read_vtt(text))  # two rows
    # And none of it moves the screen: the lines are still the mockup's.
    want = next(e for e in nrk.fixture["episodes"] if e["id"] == "nattskiftet-1-2")
    assert [plain_text(c) for c in read_vtt(text)] == [l["t"] for l in want["lines"]]


def test_a_subtitle_file_for_a_programme_without_one_is_404(nrk):
    with pytest.raises(urllib.error.HTTPError) as exc:
        get_text(nrk.url("/subtitles/havnegata-1-1.vtt"))
    assert exc.value.code == 404


# --- pictures ----------------------------------------------------------------


def test_every_still_is_served_as_an_svg_file(nrk):
    import xml.etree.ElementTree as ET

    for name in nrk.fixture["art"]:
        svg, ctype = get_text(nrk.url(f"/img/{name}.svg"))
        assert ctype.startswith("image/svg+xml")
        root = ET.fromstring(svg)  # well-formed, and a real SVG document
        assert root.tag.endswith("svg")
        assert root.get("viewBox") == "0 0 160 90"


def test_artwork_addresses_in_the_catalogue_resolve(nrk):
    info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="loftet"))))
    svg, ctype = get_text(info.image_url)
    assert ctype.startswith("image/svg+xml") and svg.startswith("<svg ")


# --- the control surface -----------------------------------------------------


def test_throttle_answers_429_with_retry_after(nrk):
    nrk.control(action="throttle", count=2, retry_after=7)
    for _ in range(2):
        with pytest.raises(urllib.error.HTTPError) as exc:
            get_json(nrk.url(shapes.CATEGORIES))
        assert exc.value.code == 429
        assert exc.value.headers["Retry-After"] == "7"
    # and then it is over, at the same speed (design K6)
    assert shapes.parse_categories(get_json(nrk.url(shapes.CATEGORIES)))
    assert [r["status"] for r in nrk.log()] == [429, 429, 200]


def test_fail_error(nrk):
    nrk.control(action="fail", target="sisteferje", mode="error")
    with pytest.raises(urllib.error.HTTPError) as exc:
        get_json(nrk.url(shapes.SERIES.format(series="sisteferje")))
    assert exc.value.code == 500
    # one request only, so the retry of design K6 succeeds
    assert shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="sisteferje"))))


def test_fail_error_until_reset(nrk):
    nrk.control(action="fail", target="rekka", mode="error", count=None)
    for _ in range(3):
        with pytest.raises(urllib.error.HTTPError):
            get_json(nrk.url(shapes.SERIES.format(series="rekka")))
    nrk.reset()
    assert shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="rekka"))))


def test_fail_timeout_hangs_past_the_clients_patience(nrk):
    nrk.control(action="fail", target="akutt", mode="timeout", delay=1.0)
    with pytest.raises((socket.timeout, TimeoutError, urllib.error.URLError)):
        get_json(nrk.url(shapes.SERIES.format(series="akutt")), timeout=0.15)
    # The request arrived even though no answer did: a timeout is not silence.
    assert [r["path"] for r in nrk.log()] == ["/tv/catalog/series/akutt"]


def test_fail_empty_subtitle_file(nrk):
    nrk.control(action="fail", target="/subtitles/bjorn-1-7", mode="empty")
    text, _ = get_text(nrk.url("/subtitles/bjorn-1-7.vtt"))
    assert read_vtt(text) == []


def test_fail_with_a_shape_the_parsers_must_reject(nrk):
    nrk.control(action="fail", target="/medium/tv/categories", mode="shape")
    with pytest.raises(shapes.ShapeError):
        shapes.parse_categories(get_json(nrk.url(shapes.CATEGORIES)))
    nrk.control(action="fail", target="/playback/manifest/program/bjorn-1-7",
                mode="shape")
    with pytest.raises(shapes.ShapeError):
        manifest(nrk, "bjorn-1-7")
    nrk.control(action="fail", target="/tv/catalog/series/bjorn", mode="shape")
    with pytest.raises(shapes.ShapeError):
        shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="bjorn"))))
    # and on a subtitle address it is text that is not WebVTT
    nrk.control(action="fail", target="/subtitles/bjorn-2-3", mode="shape")
    text, _ = get_text(nrk.url("/subtitles/bjorn-2-3.vtt"))
    assert not text.startswith("WEBVTT")


def test_an_unknown_action_is_refused(nrk):
    with pytest.raises(ValueError):
        nrk.control(action="levitate")
    with pytest.raises(ValueError):
        nrk.control(action="expire", program="no-such-programme")


def test_expire(nrk):
    assert manifest(nrk, "loftet-1-2").playable  # the world BEFORE the mockup
    nrk.control(action="expire", program="loftet-1-2")
    m = manifest(nrk, "loftet-1-2")
    assert not m.playable and m.reason == "expired"
    info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="loftet"))))
    assert {e.id: e.availability for e in info.episodes}["loftet-1-2"] == "expired"


def test_block(nrk):
    nrk.control(action="block", program="bordet-1-1")
    m = manifest(nrk, "bordet-1-1")
    assert not m.playable and m.reason == "geo"
    # and the catalogue says so too, so a crawl costs no further request
    # (design K5, "Norway-only and expired episodes are recognised in the
    # catalogue").
    info = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="bordet"))))
    season = next(s for s in info.seasons if s.number == 1)
    url = nrk.url(shapes.SEASON.format(series="bordet", season=season.id))
    states = {e.id: e.availability for e in shapes.parse_season(get_json(url))}
    assert states["bordet-1-1"] == "geo"


def test_publish_makes_a_norway_only_episode_offer_subtitles(nrk):
    """Acceptance 24: "When the stand-in now offers subtitles, the row becomes
    subtitled and its lines are searchable"."""
    assert manifest(nrk, "havnegata-1-1").reason == "geo"
    nrk.control(action="publish", program="havnegata-1-1")
    m = manifest(nrk, "havnegata-1-1")
    assert m.playable and m.tracks
    text, _ = get_text(shapes.choose_track(m.tracks).url)
    assert len(read_vtt(text)) == 2
    # Still a translated show: no "all speech" track appears out of nowhere.
    assert not any(t.all_speech for t in m.tracks)


def test_publish_adds_a_brand_new_episode(nrk):
    """Acceptance 32: a nightly check "adds a new episode"."""
    before = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="bordet"))))
    nrk.control(
        action="publish", show="bordet", program="bordet-5-8",
        seasonNumber=5, episodeNumber=8, year=2026, minutes=30,
        lines=[{"ms": 12000, "t": "Vi gikk rett på trynet med denne."},
               {"ms": 16000, "t": "Da får vi gå på trynet igjen."}],
    )
    after = shapes.parse_series(get_json(nrk.url(shapes.SERIES.format(series="bordet"))))
    assert len(after.seasons) == len(before.seasons) + 1
    season = next(s for s in after.seasons if s.number == 5)
    url = nrk.url(shapes.SEASON.format(series="bordet", season=season.id))
    eps = shapes.parse_season(get_json(url), season_id=season.id)
    assert [e.id for e in eps] == ["bordet-5-8"]
    assert eps[0].availability == "available" and eps[0].episode_number == 8
    text, _ = get_text(shapes.choose_track(manifest(nrk, "bordet-5-8").tracks).url)
    assert [plain_text(c) for c in read_vtt(text)][0] == "Vi gikk rett på trynet med denne."


def test_publish_of_an_unknown_programme_needs_a_show(nrk):
    with pytest.raises(ValueError):
        nrk.control(action="publish", program="nowhere-1-1")


def test_replace_serves_a_changed_subtitle_file(nrk):
    """The week-later refetch of design K13 / spec "Corrected subtitles"."""
    before, _ = get_text(nrk.url("/subtitles/kvelden-2024-9.vtt"))
    nrk.control(action="replace", program="kvelden-2024-9",
                lines=[{"ms": 611000, "t": "God kveld, og velkommen."},
                       {"ms": 615000, "t": "Rettet tekst."}])
    after, _ = get_text(nrk.url("/subtitles/kvelden-2024-9.vtt"))
    assert after != before
    assert [plain_text(c) for c in read_vtt(after)] == [
        "God kveld, og velkommen.", "Rettet tekst."]
    nrk.reset()
    assert get_text(nrk.url("/subtitles/kvelden-2024-9.vtt"))[0] == before


def test_replace_with_raw_text(nrk):
    nrk.control(action="replace", program="rekka-2-5",
                text="WEBVTT\n\n1\n00:00:01.000 --> 00:00:03.000\nHelt nytt.\n")
    text, _ = get_text(nrk.url("/subtitles/rekka-2-5.vtt"))
    assert [plain_text(c) for c in read_vtt(text)] == ["Helt nytt."]


def test_reset_puts_everything_back(nrk):
    nrk.control(action="expire", program="bjorn-1-7")
    nrk.control(action="throttle", count=5)
    nrk.control(action="fail", target="/img/", mode="error", count=None)
    nrk.reset()
    assert manifest(nrk, "bjorn-1-7").playable
    assert get_text(nrk.url("/img/kids.svg"))[1].startswith("image/svg+xml")
    assert len(nrk.log()) == 2  # the two requests above, and nothing older


# --- the log -----------------------------------------------------------------


def test_the_log_records_path_status_and_a_monotonic_clock(nrk):
    assert nrk.log() == []
    get_json(nrk.url(shapes.CATEGORIES))
    get_json(nrk.url(shapes.SERIES.format(series="rekka")))
    with pytest.raises(urllib.error.HTTPError):
        get_json(nrk.url("/tv/catalog/series/no-such-show"))
    entries = nrk.log()
    assert [e["path"] for e in entries] == [
        "/medium/tv/categories",
        "/tv/catalog/series/rekka",
        "/tv/catalog/series/no-such-show",
    ]
    assert [e["status"] for e in entries] == [200, 200, 404]
    assert all(e["method"] == "GET" for e in entries)
    times = [e["t"] for e in entries]
    assert times == sorted(times) and times[0] >= 0


def test_control_calls_are_not_in_the_log(nrk):
    """A test's own control traffic must not count towards "the rate was never
    exceeded" (acceptance 29)."""
    nrk.control(action="expire", program="bjorn-1-7")
    nrk.log()
    assert nrk.log() == []


def test_the_log_proves_no_subtitle_file_was_fetched_twice(nrk):
    """The shape of acceptance 27's check, run against the stand-in itself."""
    for ep in nrk.fixture["episodes"]:
        m = manifest(nrk, ep["id"])
        track = shapes.choose_track(m.tracks) if m.playable else None
        if track:
            get_text(track.url)
    subtitle_requests = [e["path"] for e in nrk.log() if e["path"].startswith("/subtitles/")]
    assert len(subtitle_requests) == 130
    assert len(set(subtitle_requests)) == len(subtitle_requests)


# --- MOCKUP_WORLD ------------------------------------------------------------


def test_mockup_world_is_a_complete_documented_sequence():
    assert [s["do"] for s in MOCKUP_WORLD] == ["crawl", "control", "check", "ignore"]
    assert all(s.get("why") for s in MOCKUP_WORLD), "every step says why it is there"
    assert MOCKUP_WORLD[1]["program"] == "loftet-1-2"
    assert MOCKUP_WORLD[3]["show"] == "syng"


def test_mockup_world_steps_that_are_kverns_are_refused(nrk):
    for step in MOCKUP_WORLD:
        if step["do"] == "control":
            assert nrk.step(step)["ok"] is True
        else:
            with pytest.raises(ValueError):
                nrk.step(step)
    assert manifest(nrk, "loftet-1-2").reason == "expired"


def test_the_series_type_table_covers_every_title(nrk):
    known = {s["id"] for s in nrk.fixture["shows"]}
    assert set(SERIES_TYPE) <= known
    assert set(STANDALONE) <= known
    assert not set(SERIES_TYPE) & set(STANDALONE)


# --- what an unreadable answer must NOT become -----------------------------
#
# A review proved the worst of these end to end: nesting `subtitles` one level
# deeper in the stand-in turned twenty subtitled programmes into twenty-five
# "no subtitles", with zero failures in the history. `design.md`'s Risks and
# `shapes.py`'s own docstring both promise the opposite, so each shape below
# is asserted to RAISE rather than to resolve to an empty answer.

import pytest  # noqa: E402

from nrk import shapes as _shapes  # noqa: E402


@pytest.mark.parametrize(
    "payload, what",
    [
        ({"id": "x", "playability": "playable"}, "no playable object at all"),
        ({"id": "x", "playability": "playable", "playable": None}, "playable is null"),
        ({"id": "x", "playability": "playable", "playable": []}, "playable is a list"),
        ({"id": "x", "playability": "playable",
          "playable": {"assets": {"subtitles": [{"webVtt": "u", "label": "Norsk"}]}}},
         "subtitles one level deeper"),
        ({"id": "x", "playability": "playable",
          "subtitles": [{"webVtt": "u", "label": "Norsk"}]},
         "subtitles at the top level"),
    ],
)
def test_an_unreadable_manifest_is_a_failure_not_no_subtitles(payload, what):
    with pytest.raises(_shapes.ShapeError):
        _shapes.parse_manifest(payload)


def test_an_absent_subtitles_list_IS_no_subtitles(_=None):
    """The one empty answer that is a fact: NRK says "none" by leaving the
    list out of an otherwise well-formed playable manifest."""
    m = _shapes.parse_manifest({"id": "x", "playability": "playable", "playable": {}})
    assert m.playable is True and m.tracks == []


@pytest.mark.parametrize("series_type", ["standard", "news"])
def test_a_series_with_no_season_links_is_a_failure(series_type):
    """Otherwise the show is marked fully read with zero episodes and kvern
    never asks about it again."""
    with pytest.raises(_shapes.ShapeError):
        _shapes.parse_series({"id": "s", "seriesType": series_type,
                              "series": {"titles": {"title": "S"}}})


def test_a_sequential_series_whose_episodes_moved_is_a_failure():
    with pytest.raises(_shapes.ShapeError):
        _shapes.parse_series({"id": "s", "seriesType": "sequential",
                              "series": {"titles": {"title": "S"}},
                              "_embedded": {"instalments": []}})


def test_a_number_that_is_not_a_number_is_a_ShapeError_not_a_ValueError():
    """`ShapeError` is caught by the crawler; a bare `ValueError` escaped to
    the loop's backstop and wedged it on one show for ever."""
    payload = {"prfId": "p", "titles": {"title": "T"}, "productionYear": "ukjent",
               "availability": {"status": "available"}}
    with pytest.raises(_shapes.ShapeError):
        _shapes.parse_episode(payload)


def test_pictures_with_no_width_are_said_rather_than_guessed():
    with pytest.raises(_shapes.ShapeError):
        _shapes.best_image([{"uri": "a"}, {"uri": "b"}])
    # One picture needs no choosing, so there is nothing to get wrong.
    assert _shapes.best_image([{"uri": "a"}]) == "a"

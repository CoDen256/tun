"""
tests/test_states.py — design K11 (the state of a show) and K12 (the map of
the crawl), on their own.

NO DATABASE AND NO NETWORK HERE, on purpose. Both rules are pure functions of
a handful of values, and every branch of them is a number the operator reads
off a page — a count in the library, a coloured square on the crawler page.
Enumerating them against a table is the only way to be sure the counts add
up; `tests/test_crawler.py` then checks that the stored columns really are
these answers, against real rows.
"""

from __future__ import annotations

import random
from datetime import date

import pytest

from crawl import field
from crawl.states import (
    catalogue_state,
    episode_state,
    line_docs,
    manifest_state,
    rollup_language,
    rollup_translated,
    show_state,
)
from nrk import shapes
from subs.vtt import Cue


# --- K11: what the catalogue and the manifest settle -----------------------


def episode(availability="available", **kw):
    return shapes.EpisodeInfo(id=kw.pop("id", "p1"), title="t", availability=availability, **kw)


@pytest.mark.parametrize(
    "availability,expected",
    [("geo", "geo"), ("expired", "expired"), ("upcoming", "upcoming"),
     ("none", "none"), ("available", None)],
)
def test_the_catalogue_settles_everything_but_available(availability, expected):
    """Design K5: "Norway-only and expired episodes are recognised in the
    catalogue and cost no further request." `None` is the one answer that
    costs a request."""
    assert catalogue_state(episode(availability)) is expected


def test_an_unknown_availability_is_a_shape_error_not_a_guess():
    bad = episode()
    bad.availability = "sometimes"
    with pytest.raises(shapes.ShapeError):
        catalogue_state(bad)


class _Row:
    """The two attributes `episode_state` reads off a programme row."""

    def __init__(self, line_count=0, state="waiting"):
        self.line_count = line_count
        self.state = state


def test_an_available_episode_with_no_lines_is_waiting():
    assert episode_state(_Row(), episode("available")) == "waiting"


def test_an_available_episode_that_already_has_lines_stays_subtitled():
    """Re-reading a season listing must not undo a finished download."""
    assert episode_state(_Row(line_count=120, state="subtitled"), episode("available")) == "subtitled"


def test_an_expired_episode_is_expired_even_with_lines():
    """Spec "An expired programme keeps its subtitles": the STATE changes,
    the lines do not — which is why `episode_state` says `expired` and the
    caller never clears `line_count`."""
    assert episode_state(_Row(line_count=120, state="subtitled"), episode("expired")) == "expired"


def test_a_playable_manifest_with_a_track_is_subtitled():
    manifest = shapes.Manifest(
        program_id="p1",
        playable=True,
        tracks=[shapes.SubtitleTrack(url="u", label="Norsk – på all tale", language="nb",
                                     kind="ttv", all_speech=True)],
    )
    assert manifest_state(manifest) == "subtitled"
    assert episode_state(_Row(), manifest) == "subtitled"


def test_a_playable_manifest_with_no_track_is_no_subtitles():
    assert manifest_state(shapes.Manifest(program_id="p1", playable=True, tracks=[])) == "none"


@pytest.mark.parametrize(
    "reason,expected",
    [("geo", "geo"), ("expired", "expired"), ("upcoming", "upcoming"), ("none", "none")],
)
def test_a_non_playable_manifest_maps_its_reason(reason, expected):
    manifest = shapes.Manifest(program_id="p1", playable=False, reason=reason)
    assert manifest_state(manifest) == expected


def test_episode_state_refuses_something_that_is_neither():
    with pytest.raises(TypeError):
        episode_state(_Row(), {"availability": "available"})


# --- K11: the state of a show ----------------------------------------------


@pytest.mark.parametrize(
    "states,expected,why",
    [
        ([], "waiting", "nothing known"),
        (["waiting", "waiting"], "waiting", "nothing finished yet"),
        (["failed"], "waiting", "a failure says nothing about NRK"),
        (["upcoming"], "soon", "all are upcoming"),
        (["upcoming", "upcoming"], "soon", "all are upcoming"),
        (["expired"], "exp", "everything that aired has expired"),
        (["expired", "upcoming"], "exp", "the one that aired has expired"),
        (["expired", "waiting"], "exp", "waiting is not 'aired and still here'"),
        (["subtitled"] * 7 + ["geo"], "sub", "the spec's own mixed show"),
        (["subtitled", "expired"], "sub", "subtitled beats a single expiry"),
        (["geo", "none"], "geo", "Norway only beats no subtitles"),
        (["none"], "none", "nothing else is true"),
        (["none", "upcoming"], "none", "the one that aired has no subtitles"),
    ],
)
def test_show_state_follows_k11_in_order(states, expected, why):
    assert show_state(states) == expected, why


def test_the_spec_mixed_show_is_subtitled_and_counts_seven_of_eight():
    """Spec kvern-catalogue: "seven subtitled episodes and one that is Norway
    only -> the show is Subtitled and shows 7 of 8"."""
    states = ["subtitled"] * 7 + ["geo"]
    assert show_state(states) == "sub"
    assert sum(1 for s in states if s == "subtitled") == 7
    assert len(states) == 8


# --- the two rollups -------------------------------------------------------


def test_the_show_takes_the_commonest_language_of_its_subtitled_programmes():
    from collections import Counter

    assert rollup_language(Counter({"nb": 5, "nn": 2})) == "nb"
    assert rollup_language(Counter({"nn": 9, "nb": 1})) == "nn"
    assert rollup_language(Counter()) is None


def test_a_tie_breaks_by_name_so_two_runs_agree():
    from collections import Counter

    assert rollup_language(Counter({"nn": 3, "nb": 3})) == "nb"
    assert rollup_language(Counter({"nb": 3, "nn": 3})) == "nb"


@pytest.mark.parametrize(
    "values,expected",
    [
        ({"no"}, "no"),
        ({"no", "yes"}, "no"),
        ({"no", "unknown"}, "no"),
        ({"yes"}, "yes"),
        ({"yes", "unknown"}, "yes"),
        ({"unknown"}, "unknown"),
        (set(), "unknown"),
    ],
)
def test_translated_is_yes_only_when_nothing_says_no(values, expected):
    """K9, one level up: only `yes` hides anything, so one all-speech episode
    keeps the whole show visible."""
    assert rollup_translated(values) == expected


# --- what goes in the index ------------------------------------------------


class _Programme:
    id = "nattskiftet-4-7"
    show_id = "nattskiftet"
    aired_on = date(2022, 2, 8)
    year = 2022
    episode_number = 7
    language = "nn"
    translated = "yes"
    state = "expired"
    line_count = 3


class _Show:
    category_id = "drama"


def test_line_docs_carries_the_filters_and_one_doc_per_cue():
    cues = [Cue(1000, 2000, "en"), Cue(3000, 4000, "to"), Cue(5000, 6000, "tre")]
    docs = line_docs(_Programme(), _Show(), cues)
    assert [d.text for d in docs] == ["en", "to", "tre"]
    assert [d.i for d in docs] == [0, 1, 2]
    assert [d.ms for d in docs] == [1000, 3000, 5000]
    assert {d.prog for d in docs} == {"nattskiftet-4-7"}
    assert {d.cat for d in docs} == {"drama"}
    assert all(d.nn and d.tr and d.expired for d in docs)
    # `yyyymmdd * 1000 + episode`, from the row and nothing else.
    assert docs[0].ord == 20220208 * 1000 + 7


def test_line_docs_survives_a_show_that_has_no_category_yet():
    docs = line_docs(_Programme(), None, [Cue(0, 1, "x")])
    assert docs[0].cat == ""


# --- K12: the map of the crawl ---------------------------------------------


def test_no_square_before_anything_has_finished():
    assert field.next_cell("", {}) is None
    assert field.grow("", 350, {}) == ""


def test_a_square_is_one_hundred_programmes():
    counts = {"s": 250}
    assert field.grow("", 99, counts) == ""
    assert field.grow("", 100, counts) == "s"
    assert field.grow("", 250, counts) == "ss"


def test_squares_never_shrink():
    """"Squares never change after they appear" — including when the number
    of finished programmes goes down (a restore, a deleted show)."""
    assert field.grow("sssnn", 100, {"s": 100}) == "sssnn"


def test_sixty_per_cent_subtitled_gives_sixty_per_cent_of_the_squares():
    """The spec's own scenario (kvern-ui, "Colours match the counts"),
    measured over a whole category rather than asserted on one square."""
    mix = {"s": 0.60, "n": 0.25, "g": 0.10, "f": 0.05}
    counts = {k: 0 for k in mix}
    cells = ""
    rng = random.Random(4)
    population = [k for k, share in mix.items() for _ in range(int(share * 100))]
    for done in range(1, 4001):
        counts[rng.choice(population)] += 1
        cells = field.grow(cells, done, counts)

    assert len(cells) == 40
    for key, share in mix.items():
        drawn = cells.count(key) / len(cells)
        true = counts[key] / sum(counts.values())
        # "To the nearest square": one square is 1/40 = 2.5 percentage points.
        assert abs(drawn - true) <= 1 / len(cells) + 1e-9, (key, drawn, true, cells)


def test_a_mix_that_shifts_halfway_is_tracked_without_repainting_the_past():
    """The squares of the first half keep the proportions of the first half —
    which is the whole content of "a square is decided from the proportions
    AT THAT MOMENT and never changes afterwards"."""
    counts = {"s": 0, "n": 0}
    cells = ""
    for done in range(1, 1001):  # all subtitled
        counts["s"] += 1
        cells = field.grow(cells, done, counts)
    first_half = cells
    assert first_half == "s" * 10

    for done in range(1001, 2001):  # all without subtitles
        counts["n"] += 1
        cells = field.grow(cells, done, counts)

    assert cells.startswith(first_half), "the past was repainted"
    assert len(cells) == 20
    # Half and half overall, and the picture says so.
    assert cells.count("s") == 10 and cells.count("n") == 10


def test_a_run_of_catalogue_settled_programmes_can_add_several_squares_at_once():
    """Norway-only and expired episodes cost no request (K5), so a whole
    square can finish between two calls."""
    cells = field.grow("", 300, {"s": 150, "g": 150})
    assert len(cells) == 3
    assert sorted(cells) == ["g", "s", "s"] or sorted(cells) == ["g", "g", "s"]


def test_ties_break_in_the_legend_order_so_two_runs_agree():
    assert field.next_cell("", {"s": 1, "n": 1, "g": 1, "f": 1}) == "s"
    assert field.next_cell("s", {"s": 1, "n": 1, "g": 1, "f": 1}) == "n"


@pytest.mark.parametrize(
    "state,has_lines,expected",
    [
        ("subtitled", True, "s"),
        ("expired", True, "s"),
        ("expired", False, "n"),
        ("none", False, "n"),
        ("upcoming", False, "n"),
        ("geo", False, "g"),
        ("failed", False, "f"),
        # Waiting is the legend's fifth colour. It used to be `""` here,
        # because `grow` was this function's only caller and is told about
        # finished programmes only — and the crawler page was later given
        # the same function, where `""` is not a bucket: `/api/crawler`
        # raised `KeyError('')` for the whole of any crawl. The page's need
        # is the wider one, so it is the contract, and `grow`'s caller
        # filters `w` out.
        ("waiting", False, "w"),
    ],
)
def test_the_squares_use_the_same_legend_as_the_counts(state, has_lines, expected):
    """`api/crawler_api.py` splits `expired` by whether kvern holds the
    subtitles; a square that disagreed would put the picture and the numbers
    beside it out of step."""
    assert field.legend_key(state, has_lines) == expected


def test_a_square_is_never_decided_for_an_unfinished_programme():
    """K12: "a square never changes after it appears". `legend_key` has a key
    for Waiting because the legend needs one; `grow` must never see it."""
    assert field.legend_key("waiting", False) == "w"
    before = "ssn"
    after = field.grow(before, 3, {"s": 2, "n": 1})
    assert after.startswith(before), (before, after)
    assert "w" not in after

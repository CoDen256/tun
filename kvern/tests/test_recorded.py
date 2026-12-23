"""The parsers against answers NRK really gave (tests/recorded/README.md).

The stand-in agrees with `nrk/shapes.py` by construction, so it could not
notice that both were wrong. These can.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nrk import shapes


def recorded(name):
    return json.loads((Path(__file__).parent / "recorded" / f"{name}.json").read_text("utf-8"))


def test_a_letter_is_a_bare_array_of_series_and_programmes():
    items = shapes.parse_index_elements(recorded("letter"))
    assert [i.kind for i in items] == ["program", "program", "series", "series"]
    assert items[0].id == "FUHA66001466"
    assert all(i.image_url.startswith("https://gfx.nrk.no/") for i in items)


@pytest.mark.parametrize("kind, ident, category", [
    ("sequential", "hei-kembo", "barn"),
    ("standard", "festnachspiel", "kultur"),
    ("news", "distriktsnyheter-oestfold", "nyheter"),
])
def test_a_series_is_known_by_its_readable_id_not_its_hash(kind, ident, category):
    info = shapes.parse_series(recorded(f"series_{kind}"))
    assert (info.id, info.series_type, info.category_id) == (ident, kind, category)
    assert info.title and info.description and info.image_url and info.seasons
    assert bool(info.episodes) == (kind == "sequential")


def test_sequential_episodes_have_numbers_seasons_and_their_geo_block():
    info = shapes.parse_series(recorded("series_sequential"))
    first = info.episodes[0]
    assert (first.id, first.season_id, first.season_number, first.episode_number) == (
        "MSUI43000114", "1", 1, 1)
    assert {e.season_id for e in info.episodes} == {s.id for s in info.seasons}
    assert not first.dated
    assert first.geo_blocked and first.availability == "geo"
    assert first.available_to is not None
    assert first == shapes.parse_season(recorded("season_sequential"), season_id="1")[0]


def test_instalments_without_a_number_are_dated():
    first = shapes.parse_season(recorded("season_standard"), season_id="2008")[0]
    assert first.dated and first.aired_on.isoformat() == "2008-06-01"
    assert first.availability == "available" and first.duration_seconds == 1758


def test_a_programme_is_read_from_its_two_halves():
    episode, category, name, description = shapes.parse_program(recorded("program_geo"))
    assert (episode.id, episode.title) == ("KOID22002624", "Vi som overlevde atombombene")
    assert (category, name) == ("dokumentar", "Dokumentar") and description
    assert episode.original_title == "Atomic People" and episode.duration_seconds == 5359
    assert episode.availability == "geo"
    assert shapes.parse_program(recorded("program_coming"))[0].availability == "upcoming"


def test_manifests():
    def read(name):
        return shapes.parse_manifest(recorded(f"manifest_{name}"))

    assert read("none").playable and read("none").tracks == []
    assert not shapes.choose_track(read("plain").tracks).all_speech
    assert shapes.choose_track(read("two_tracks").tracks).all_speech
    assert read("expired").reason == "expired"
    assert read("not_started").reason == "upcoming"
    assert read("not_transcoded").reason == "upcoming"


def test_an_unreadable_listing_says_what_it_did_contain():
    with pytest.raises(shapes.ShapeError, match="it has error, code"):
        shapes.parse_index_elements({"error": "x", "code": 1})


def test_the_category_list_is_a_bare_array():
    """Not a recording: the shape the operator's third trial reported ("it is
    a list"), with the fields `tamland/xbmc-addon-nrk` reads from it."""
    assert shapes.parse_categories(
        [{"id": "barn", "displayValue": "Barn"}, {"id": "nrk-arkivet"}]
    ) == [("barn", "Barn"), ("nrk-arkivet", "nrk-arkivet")]
    with pytest.raises(shapes.ShapeError, match="it has name"):
        shapes.parse_categories([{"name": "Barn"}])

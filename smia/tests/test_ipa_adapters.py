"""Tests for the two remaining /ipa adapters (`nst`, `kaikki`) against the
real imported data, and for the shared notation normaliser.

`wikipron`, `ipadict`, `ordbokene` and `lexin` are no longer `/ipa`
providers (design P7-P10): wikipron and ipadict are dropped outright, and
ordbokene's and lexin's "pronunciation" fields are Norwegian respellings,
not IPA."""

from __future__ import annotations

import pytest

from adapters.kaikki_ipa import KaikkiIpaAdapter
from adapters.nst import NstAdapter
from ipa_dialects import DIALECTS
from ipa_notation import normalise, unstress
from registry import registry


def test_the_ipa_provider_set_is_exactly_nst_and_kaikki():
    assert registry.providers_for("ipa") == ["kaikki", "nst"]


def test_nst_candidates_name_their_dialect():
    candidates = NstAdapter().lookup({"query": "hus", "lang": "nb"})["candidates"]
    assert candidates
    dialects = {c["dialect"] for c in candidates}
    assert dialects <= set(DIALECTS)
    assert "standard" in dialects
    assert all("variety" not in c for c in candidates)
    assert all(c["notation"] in ("phonemic", "phonetic") for c in candidates)


def test_nst_drops_the_written_register():
    # P1: "written" means "reading bokmål aloud in that region"; it differs
    # from standard in a few percent of rows and is not a spoken variety.
    candidates = NstAdapter().lookup({"query": "hus", "lang": "nb"})["candidates"]
    assert all("written" not in str(c.get("dialect")) for c in candidates)


def test_nst_carries_the_rows_part_of_speech():
    candidates = NstAdapter().lookup({"query": "lyse", "lang": "nb"})["candidates"]
    poses = {p for c in candidates for p in c.get("pos", [])}
    assert poses, "the NST rows' own PoS is what orders a homograph's tonemes"
    assert poses <= {
        "substantiv", "verb", "adjektiv", "adverb", "preposisjon", "konjunksjon",
        "subjunksjon", "pronomen", "determinativ", "interjeksjon", "egennavn", "tallord",
    }


def test_nst_unknown_word_is_empty():
    assert NstAdapter().lookup({"query": "qzxnotaword999", "lang": "nb"}) == {"candidates": []}


def test_kaikki_strips_the_delimiters_and_names_the_notation():
    candidates = KaikkiIpaAdapter().lookup({"query": "hus", "lang": "nb"})["candidates"]
    assert candidates
    for candidate in candidates:
        assert not candidate["ipa"].startswith(("/", "["))
        assert not candidate["ipa"].endswith(("/", "]"))
    assert {c["notation"] for c in candidates} == {"phonemic", "phonetic"}


def test_kaikki_unions_the_pos_of_one_transcription():
    # `hus` is filed as both a noun and a verb and kaikki stores the same
    # sounds array on both rows — one candidate, two parts of speech.
    candidates = KaikkiIpaAdapter().lookup({"query": "hus", "lang": "nb"})["candidates"]
    phonemic = next(c for c in candidates if c["notation"] == "phonemic")
    assert sorted(phonemic["pos"]) == ["substantiv", "verb"]


def test_kaikki_homographs_keep_their_own_toneme():
    # P6.1, the design's own example: `vatnet` is noun `'ʋatnə` and verb
    # `"ʋatnə`.
    candidates = KaikkiIpaAdapter().lookup({"query": "vatnet", "lang": "nb"})["candidates"]
    by_pos = {tuple(c.get("pos", ())): c["ipa"] for c in candidates}
    assert by_pos.get(("substantiv",), "").startswith("'")
    assert by_pos.get(("verb",), "").startswith('"')


def test_kaikki_place_tags_become_a_dialect_and_a_place():
    candidates = KaikkiIpaAdapter().lookup({"query": "lyse", "lang": "nb"})["candidates"]
    tagged = [c for c in candidates if c.get("place")]
    assert tagged, "Fredrikstad is a place tag in the dump"
    assert tagged[0]["dialect"] == "east"


# --- the notation normaliser (P4/P6.2) -------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("/hʉːs/", "hʉːs"),
        ("[hʉʷːs]", "hʉʷːs"),
        ("/¹ʋatnə/", "'ʋatnə"),
        ("/²ʋatnə/", '"ʋatnə'),
        ("'ɑː.bəl", "'ɑːbəl"),
        ("[ˈʋàtnə]", "'ʋatnə"),
        ("[ˈʋâtnə]", '"ʋatnə'),
        ("ɑˈbɔʈ", "ɑˈbɔʈ"),          # stress without tone keeps `ˈ` (P4)
        ("/sɔ(l)/", "sɔ(l)"),         # optional segments are kept (P6.4)
        ("", ""),
    ],
)
def test_normalise(raw, expected):
    assert normalise(raw) == expected


def test_unstress_drops_only_the_stress_and_tone_marks():
    assert unstress("'pɔː") == "pɔː"
    assert unstress('"ʋatnə') == "ʋatnə"
    assert unstress("ɑˌbɔʈ") == "ɑbɔʈ"

"""Tests for the `dictcc_api` adapter (tasks 3.1-3.3, 3.5), mocking HTTP
against fixtures captured from the real API (providers/dict/api.md and
live probes run while implementing this adapter) rather than depending on
network access in CI."""

from __future__ import annotations

import json
import pathlib

from unittest.mock import MagicMock, patch

import pytest
import requests

from adapters.dictcc_api import (
    DictccApiTranslateAdapter,
    UnsupportedPairError,
)
from cache import ProviderLookupError

# Captured from providers/dict/api.md's own documented example.
_KALV_RESPONSE = {
    "translations": [
        {"id": 528676, "term1": "calf", "term2": "kalv {m}", "entry_type": "noun",
         "subj_ids": ",25,", "vt_usage": 0, "sort_num": 16}
    ],
    "dir": 2,
    "inflections": (
        '<tr title="article indefinite.sg | definite.sg | indefinite.pl | definite.pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > en&nbsp;kalv <span class="infl_pipe">|</span> kalven '
        '<span class="infl_pipe">|</span> kalver <span class="infl_pipe">|</span> kalvene </td></tr>'
    ),
    "inflections_repl": (
        " en&nbsp;kalv \tkalv\t;\t kalven \tkalven\t;\t kalver \tkalver\t;\t kalvene \tkalvene\t;\t"
    ),
    "inflections_info": "<br><b>NOUN</b> &nbsp; article indefinite.sg | definite.sg | indefinite.pl | definite.pl",
}

# Captured live: a German noun with a 2-slot (no indef/def split) table.
_HAUS_RESPONSE = {
    "translations": [{"id": 67085, "term1": "Haus {n}", "term2": "hus {n}", "entry_type": "noun",
                       "subj_ids": "", "vt_usage": 28, "sort_num": 16}],
    "dir": 1,
    "inflections": (
        '<tr title="article sg | article pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > das&nbsp;Haus <span class="infl_pipe">|</span> die&nbsp;Häuser </td></tr>'
    ),
    "inflections_repl": " das&nbsp;Haus \tHaus\t;\t die&nbsp;Häuser \tHäuser\t;\t",
    "inflections_info": "<br><b>NOUN</b>&nbsp;&nbsp;article sg | article pl",
}

# Captured live: a homograph with both a NOUN and VERB inflection block.
_GEHEN_RESPONSE = {
    "translations": [],
    "dir": 1,
    "inflections": (
        '<tr title="article sg | article pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > das&nbsp;Gehen <span class="infl_pipe">|</span> - </td></tr>'
        '<tr title="infinitive | preterite | pp">'
        '<td valign="top"></td><td valign="top"><b>VERB</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > gehen <span class="infl_pipe">|</span> ging '
        '<span class="infl_pipe">|</span> gegangen </td></tr>'
    ),
    "inflections_repl": (
        " das&nbsp;Gehen \tGehen\t;\t - \t-\t;\t gehen \tgehen\t;\t ging \tging\t;\t gegangen \tgegangen\t;\t"
    ),
    "inflections_info": "<br><b>NOUN</b> &nbsp; article sg | article pl<br><b>VERB</b> &nbsp; infinitive | preterite | pp",
}

_NO_TABLE_RESPONSE = {
    "translations": [], "dir": 1, "inflections": "", "inflections_repl": "", "inflections_info": "",
}

# Captured live: "hus"'s definite-plural cell has two alternates ("husa",
# "husene") — the raw `inflections` HTML shows them as one cell joined by
# "/", but `inflections_repl` flattens that into an extra ";"-delimited
# segment with no label of its own.
_HUS_RESPONSE = {
    "translations": [{"id": 1, "term1": "hus", "term2": "house {n}", "entry_type": "noun",
                       "subj_ids": "", "vt_usage": 0, "sort_num": 16}],
    "dir": 2,
    "inflections": (
        '<tr title="article indefinite.sg | definite.sg | indefinite.pl | definite.pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > et&nbsp;hus <span class="infl_pipe">|</span> huset '
        '<span class="infl_pipe">|</span> hus <span class="infl_pipe">|</span> husa / husene </td></tr>'
    ),
    "inflections_repl": (
        " et&nbsp;hus \thus\t;\t huset \thuset\t;\t hus \thus\t;\t husa \thusa\t;\t husene \thusene\t;\t"
    ),
    "inflections_info": "<br><b>NOUN</b> &nbsp; article indefinite.sg | definite.sg | indefinite.pl | definite.pl",
}


# ---------------------------------------------------------------------------
# dict.cc's `ajax_get_audiorecordings.php` — the ONLY reliable "is there a
# human recording" signal (providers/dict/api.md). One line, space-separated,
# one token per requested id in order, with a leading `0` consuming the first
# token. A recording key is `<recId>_<user>_<country>_lid<N>_v`; an entry with
# no recordings contributes a literal `0`. Both shapes (and the trailing
# space) were captured from the real endpoint while building these tests.
# ---------------------------------------------------------------------------

_LID = {"nb": "81", "de": "2", "en": "1"}


def _recordings_response(params, lids_by_id, recorded_calls=None):
    requested = params["id_str"].split(" ")
    assert requested[0] == "0", "id_str must carry the leading 0"
    ids = [int(x) for x in requested[1:]]
    if recorded_calls is not None:
        recorded_calls.append(ids)
    tokens = ["0"]
    for n, entry_id in enumerate(ids):
        lids = lids_by_id.get(entry_id, [])
        tokens.append(
            "|".join(f"{10000 + n}{i}_rec{i}_xx_lid{lid}_v" for i, lid in enumerate(lids))
            or "0"
        )
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.text = " ".join(tokens) + " "
    return resp


def _is_recordings(url):
    return "ajax_get_audiorecordings" in url


def _mock_response(json_data):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = json_data
    return resp


# --- /translations, rebuilt on T1-T6 ---------------------------------------
#
# Driven by the raw payloads captured live during design
# (tests/fixtures/dictcc_raw/<pair>_<word>.json), so the tests exercise the
# real shapes rather than hand-written ones.

_RAW = pathlib.Path(__file__).parent / "fixtures" / "dictcc_raw"


def _fixture_response(name):
    return _mock_response(json.loads((_RAW / name).read_text()))


def _translate(name, query, lang_to="en"):
    with patch("adapters.dictcc_api.requests.get", return_value=_fixture_response(name)):
        return DictccApiTranslateAdapter().lookup(
            {"query": query, "lang_from": "nb", "lang_to": lang_to}
        )["candidates"]


def test_translate_keeps_only_the_exact_headword():
    # T1: sentences, phrasal verbs and compounds are dropped. `stille`
    # keeps the three adjective senses and the one labelled verb sense;
    # `å stille ut`, `Sitt stille!`, `å stille klokka`, `å stå stille i
    # lufta` are all gone.
    texts = [c["text"] for c in _translate("ENNO_stille.json", "stille")]
    assert texts == ["quiet/still/silent", "to ask [et spørsmål]"]


def test_translate_carries_pos_as_a_list_and_no_tag_in_context():
    candidates = _translate("ENNO_stille.json", "stille")
    assert candidates[0]["pos"] == ["adjektiv"]
    assert candidates[1]["pos"] == ["verb"]
    for candidate in candidates:
        assert not (candidate.get("context") or "").startswith("[")
        assert "best" not in candidate and "pick" not in candidate


def test_translate_reports_gender_as_an_article():
    candidates = _translate("ENNO_fyr.json", "en fyr")
    assert [c.get("gender") for c in candidates] == [["en"], ["et"]]
    assert all(c["pos"] == ["substantiv"] for c in candidates)


def test_translate_groups_by_pos_gender_and_sense():
    # T3/T4/T5, the design's worked example: four `m` senses, each its own
    # candidate with its sense label in the text, before the `n` sense.
    candidates = _translate("DENO_fyr.json", "fyr", lang_to="de")
    assert [c["text"] for c in candidates] == [
        "Typ/Kerl [mann]", "Feuer [brann]", "Bursche [ung mann]",
        "Feuerzeug [fyrtøy]", "Leuchtturm",
    ]
    assert [c.get("gender") for c in candidates] == [["en"], ["en"], ["en"], ["en"], ["et"]]


def test_translate_strips_annotations_from_the_text_and_keeps_them_in_context():
    candidates = _translate("DENO_fyr.json", "fyr", lang_to="de")
    for candidate in candidates:
        assert "{" not in candidate["text"]
        assert "[ugs.]" not in candidate["text"]
        assert "uform." not in candidate["text"]
    assert "ugs." in candidates[0]["context"]


def test_translate_merges_an_either_article_noun():
    candidates = _translate("DENO_bok.json", "ei bok", lang_to="de")
    assert candidates[0]["text"] == "Buch"
    assert candidates[0]["gender"] == ["en/ei"]
    assert not any("E-Book" in c["text"] or "Psalter" in c["text"] for c in candidates)


def test_translate_an_infinitive_query_matches_the_infinitive_entry():
    candidates = _translate("ENNO_rense.json", "å rense")
    assert candidates == [{"text": "to clean/to purify", "pos": ["verb"]}]


def test_translate_unsupported_pair_raises():
    with pytest.raises(UnsupportedPairError):
        DictccApiTranslateAdapter().lookup({"query": "hus", "lang_from": "nb", "lang_to": "fr"})


def test_translate_no_match_returns_empty_candidates():
    with patch("adapters.dictcc_api.requests.get", return_value=_mock_response(_NO_TABLE_RESPONSE)):
        result = DictccApiTranslateAdapter().lookup({"query": "zzz", "lang_from": "nb", "lang_to": "en"})
    assert result == {"candidates": []}


def test_translate_dedupes_entries_across_query_variants():
    # T6: `query_variants` makes two calls for `en fyr` (as given, then
    # `fyr`); the same entry coming back twice adds nothing.
    with patch("adapters.dictcc_api.requests.get", return_value=_fixture_response("ENNO_fyr.json")) as mock_get:
        candidates = DictccApiTranslateAdapter().lookup(
            {"query": "en fyr", "lang_from": "nb", "lang_to": "en"}
        )["candidates"]
    assert mock_get.call_count == 2
    assert [c["text"] for c in candidates] == ["guy [mann]", "lighthouse"]


_KALV_HTML_RESPONSE = {
    "translations": [{"id": 528676, "term1": "calf", "term2": "kalv {m}", "entry_type": "noun",
                       "subj_ids": "", "vt_usage": 0, "sort_num": 16}],
    "dir": 2,
    "inflections": (
        '<tr title="article indefinite.sg | definite.sg | indefinite.pl | definite.pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > en&nbsp;kalv <span class="infl_pipe">|</span> kalven '
        '<span class="infl_pipe">|</span> kalver <span class="infl_pipe">|</span> kalvene </td></tr>'
    ),
    "inflections_repl": "",
    "inflections_info": "",
}

# A second, deliberately different paradigm (distinct sg_def) so a variant
# resolving to this must survive as its own candidate rather than collapse.
_KALV_HTML_RESPONSE_DIFFERENT = {
    "translations": [{"id": 1, "term1": "calf", "term2": "kalv {m}", "entry_type": "noun",
                       "subj_ids": "", "vt_usage": 0, "sort_num": 16}],
    "dir": 2,
    "inflections": (
        '<tr title="article indefinite.sg | definite.sg | indefinite.pl | definite.pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > en&nbsp;kalv <span class="infl_pipe">|</span> ZZZ '
        '<span class="infl_pipe">|</span> kalver <span class="infl_pipe">|</span> kalvene </td></tr>'
    ),
    "inflections_repl": "",
    "inflections_info": "",
}


_KOMME_DE_RESPONSE = {
    "translations": [
        {"id": 1, "term1": "kommen", "term2": "å komme", "entry_type": "verb",
         "subj_ids": "", "vt_usage": 0, "sort_num": 14},
    ],
    "dir": 2, "inflections": "", "inflections_repl": "", "inflections_info": "",
}


def test_translate_infinitive_resolves_and_context_names_matched_phrase():
    seen = []

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.append(params["s"])
        return _mock_response(_KOMME_DE_RESPONSE)

    with patch("adapters.dictcc_api.requests.get", side_effect=fake_get):
        result = DictccApiTranslateAdapter().lookup({"query": "å komme", "lang_from": "nb", "lang_to": "de"})

    assert seen == ["å komme", "komme"]
    assert result["candidates"]
    assert result["candidates"][0]["text"] == "kommen"


def test_translate_from_en_or_de_applies_no_variant_fan_out():
    seen = []

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.append(params["s"])
        return _mock_response(_KOMME_DE_RESPONSE)

    with patch("adapters.dictcc_api.requests.get", side_effect=fake_get):
        DictccApiTranslateAdapter().lookup({"query": "komme", "lang_from": "de", "lang_to": "nb"})

    assert seen == ["komme"]


# ---------------------------------------------------------------------------
# dictcc-parsing-fixes: two-gender article slots, per-entry audio
# ---------------------------------------------------------------------------

# Captured live during the design session against
# `app_translations.php?s=do&dir=2&lp=ENNO`: "do" is a TWO-GENDER noun
# ("en do" AND "et do"), and dict.cc writes both genders' alternatives into
# every slot, the article slot included. The old `seg.split(maxsplit=1)`
# read article="en" and sg_indef="/ et do".
_DO_RESPONSE = {
    "translations": [
        {"id": 100, "term1": "loo [Br.] [coll.]", "term2": "do {n}", "entry_type": "noun",
         "subj_ids": "", "vt_usage": 0, "sort_num": 16},
    ],
    "dir": 2,
    "inflections": (
        '<tr title="article indefinite.sg | definite.sg | indefinite.pl | definite.pl">'
        '<td valign="top"></td><td valign="top"><b>NOUN</b>&nbsp;&nbsp;</td>'
        '<td width="95%" > en / et do <span class="infl_pipe">|</span> doen / doet '
        '<span class="infl_pipe">|</span> doer / do '
        '<span class="infl_pipe">|</span> doene / doa </td></tr>'
    ),
    "inflections_repl": "",
    "inflections_info": "<br><b>NOUN</b> &nbsp; article indefinite.sg | definite.sg | indefinite.pl | definite.pl",
}


_MULTI_ENTRY_RESPONSE = {
    "translations": [
        {"id": 100, "term1": "loo", "term2": "do {n}", "entry_type": "noun",
         "subj_ids": "", "vt_usage": 0, "sort_num": 16},
        {"id": 200, "term1": "to do", "term2": "å do", "entry_type": "verb",
         "subj_ids": "", "vt_usage": 0, "sort_num": 24},
    ],
    "dir": 2, "inflections": "", "inflections_repl": "", "inflections_info": "",
}


def _audio_response(content: bytes | None):
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    if content is None:
        resp.headers = {"Content-Type": "text/plain"}
        resp.content = b"no audio"
    else:
        resp.headers = {"Content-Type": "audio/mpeg"}
        resp.content = content
    return resp


_STILLE_DENO_RESPONSE = {
    "translations": [
        {"id": 383115, "term1": "still", "term2": "stille",
         "entry_type": "adj", "subj_ids": "", "vt_usage": 0, "sort_num": 0},
        {"id": 378532, "term1": "leise", "term2": "stille",
         "entry_type": "adj", "subj_ids": "", "vt_usage": 0, "sort_num": 1},
        {"id": 1645192, "term1": "fragen", "term2": "å stille [et spørsmål]",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 2},
        {"id": 1413919, "term1": "Sitz still!", "term2": "Sitt stille!",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 3},
        {"id": 2226742, "term1": "Forderungen stellen", "term2": "å stille krav",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 4},
        {"id": 1087643, "term1": "umstellen", "term2": "å stille om",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 5},
        {"id": 1379281, "term1": "umschalten", "term2": "å stille om",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 6},
        {"id": 2240021, "term1": "etw. [Akk.] aufstellen", "term2": "å stille opp noe",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 7},
        {"id": 1413586, "term1": "Schweig!", "term2": "Ti nå stille!",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 8},
        {"id": 1449265, "term1": "Sei still!", "term2": "Ti nå stille!",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 9},
        {"id": 1117393, "term1": "eine Diagnose stellen", "term2": "å stille en diagnose",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 10},
        {"id": 1645184, "term1": "eine Frage stellen", "term2": "å stille et spørsmål",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 11},
        {"id": 2326557, "term1": "die Uhr vorstellen", "term2": "å stille fram klokka",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 12},
        {"id": 2326559, "term1": "die Uhr vorstellen", "term2": "å stille frem klokka",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 13},
        {"id": 2326560, "term1": "die Uhr vorstellen", "term2": "å stille frem klokken",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 14},
        {"id": 1881443, "term1": "etw. [Akk.] zur Verfügung stellen", "term2": "å stille noe til rådighet",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 15},
        {"id": 1076064, "term1": "zur Verfügung stellen", "term2": "å stille til disposisjon",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 16},
        {"id": 2326552, "term1": "die Uhr zurückstellen", "term2": "å stille tilbake klokka",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 17},
        {"id": 2326577, "term1": "die Uhr zurückstellen", "term2": "å stille tilbake klokken",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 18},
        {"id": 2326546, "term1": "den Wecker stellen", "term2": "å stille vekkerklokka / vekkerklokken",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 19},
        {"id": 1163769, "term1": "mucksmäuschenstill [ugs.]", "term2": "stille som en mus",
         "entry_type": "adv", "subj_ids": "", "vt_usage": 0, "sort_num": 20},
        {"id": 2266223, "term1": "sich [Akk.] zurückhalten [sich im Hintergrund halten]", "term2": "å gå stille i dørene [idiom]",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 21},
        {"id": 1881442, "term1": "jdm. etw. [Akk.] zur Verfügung stellen", "term2": "å stille noe til noens rådighet",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 22},
        {"id": 1881444, "term1": "jdm. etw. [Akk.] zur Verfügung stellen", "term2": "å stille noe til rådighet for noen",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 23},
        {"id": 1099493, "term1": "jdn. an die Wand stellen [ugs.] [hinrichten]", "term2": "å stille noen opp mot veggen [for å bli henrettet]",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 24},
        {"id": 1055733, "term1": "sich anstellen [in einer Schlange]", "term2": "å stille seg i kø",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 25},
        {"id": 1193106, "term1": "etw. [Akk.] anzweifeln", "term2": "å stille seg tvilende til noe",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 26},
        {"id": 1223599, "term1": "Stille Wasser sind tief.", "term2": "Stille vann har dypest grunn.",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 27},
        {"id": 2251772, "term1": "sein Licht unter den Scheffel stellen [Redewendung]", "term2": "å sette / stille sitt lys under en skjeppe [idiom]",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 28},
    ],
    "dir": 2, "inflections": "", "inflections_repl": "", "inflections_info": "",
}

# {entry id: raw recordings token} — one `|`-separated recording key list
# per entry, exactly as the endpoint returned it for this pair.
_STILLE_DENO_RECS = {
    383115: "126435_makro_atder_lid2_v|155195_Halmafelix_de_lid2_v|1334012_mtbboy1993_no_lid81_v",
    378532: "13246_stratsplit_unknown_lid2_v|191713_Halmafelix_de_lid2_v|1029358_starypa_trde_lid2_v|1325135_Taixum24_der_lid2_v|1334012_mtbboy1993_no_lid81_v",
    1645192: "82251_Monkstar_der_lid2_v|748418_Halmafelix_de_lid2_v|1076589_Sawwah_de_lid2_v|1347452_Taixum24_der_lid2_v|1348748_mtbboy1993_no_lid81_v",
    1413919: "1364244_mtbboy1993_no_lid81_v",
    2226742: "1481395_mtbboy1993_no_lid81_v",
    1087643: "358404_Halmafelix_de_lid2_v|693709_Halmafelix_de_lid2_v|1364238_mtbboy1993_no_lid81_v",
    1379281: "28009_Halmafelix_de_lid2_v|1364238_mtbboy1993_no_lid81_v",
    2240021: "917015_krautteich_der_lid2_v|1565525_Halmafelix_de_lid2_v",
    1413586: "572446_Halmafelix_de_lid2_v|1338537_mtbboy1993_no_lid81_v",
    1449265: "83539_blockbuster_de_lid2_v|155199_Halmafelix_de_lid2_v|344795_Vollprofi_de_lid2_v|1338537_mtbboy1993_no_lid81_v",
    1117393: "1045819_Halmafelix_de_lid2_v|1404444_mtbboy1993_no_lid81_v",
    1645184: "208673_Immanuel_der_lid2_v|622737_Halmafelix_de_lid2_v|1314436_bgreff_der_lid2_v|1348068_mtbboy1993_no_lid81_v|1514402_Taixum24_der_lid2_v",
    2326557: "1481394_mtbboy1993_no_lid81_v|1469675_Taixum24_der_lid2_v",
    2326559: "1469675_Taixum24_der_lid2_v",
    2326560: "1481393_mtbboy1993_no_lid81_v|1469675_Taixum24_der_lid2_v",
    1881443: "908490_tekkno_der_lid2_v|1565891_Halmafelix_de_lid2_v",
    1076064: "88490_Akam_de_lid2_v|379281_Halmafelix_de_lid2_v|1356635_mtbboy1993_no_lid81_v",
    2326552: "1481396_mtbboy1993_no_lid81_v",
    2326577: "1481397_mtbboy1993_no_lid81_v",
    2326546: "951751_berzerk_atde_lid2_v|1554480_Halmafelix_de_lid2_v",
    1163769: "348464_Connum_der_lid2_v|1429565_mtbboy1993_no_lid81_v",
    2266223: "62664_Halmafelix_de_lid2_v",
    1881442: "379278_Halmafelix_de_lid2_v",
    1881444: "379278_Halmafelix_de_lid2_v",
    1099493: "1390257_mtbboy1993_no_lid81_v",
    1055733: "408631_BHM_de_lid2_v|705485_Halmafelix_de_lid2_v|1374412_mtbboy1993_no_lid81_v",
    1193106: "672043_Halmafelix_de_lid2_v",
    1223599: "293388_Immanuel_der_lid2_v",
    2251772: "201488_Halmafelix_de_lid2_v",
}

_STILLE_ENNO_RESPONSE = {
    "translations": [
        {"id": 378533, "term1": "quiet", "term2": "stille",
         "entry_type": "adj", "subj_ids": "", "vt_usage": 0, "sort_num": 0},
        {"id": 421622, "term1": "still", "term2": "stille",
         "entry_type": "adj", "subj_ids": "", "vt_usage": 0, "sort_num": 1},
        {"id": 383116, "term1": "silent", "term2": "stille",
         "entry_type": "adj", "subj_ids": "", "vt_usage": 0, "sort_num": 2},
        {"id": 1127940, "term1": "to ask [a question]", "term2": "å stille [et spørsmål]",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 3},
        {"id": 1975617, "term1": "Sit still!", "term2": "Sitt stille!",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 4},
        {"id": 2016116, "term1": "to set the clock", "term2": "å stille klokka",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 5},
        {"id": 2016117, "term1": "to set the clock", "term2": "å stille klokken",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 6},
        {"id": 1149015, "term1": "to feature", "term2": "å stille ut",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 7},
        {"id": 1975616, "term1": "Shut up!", "term2": "Ti nå stille!",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 8},
        {"id": 2101646, "term1": "to make a diagnosis", "term2": "å stille en diagnose",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 9},
        {"id": 1130166, "term1": "to ask a question", "term2": "å stille et spørsmål",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 10},
        {"id": 1975614, "term1": "to change to sth. [shift]", "term2": "å stille om til noe",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 11},
        {"id": 1849840, "term1": "Still waters run deep.", "term2": "Stille vann har dypest grunn.",
         "entry_type": "", "subj_ids": "", "vt_usage": 0, "sort_num": 12},
        {"id": 421568, "term1": "to hover", "term2": "å stå stille i lufta / luften",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 13},
    ],
    "dir": 2, "inflections": "", "inflections_repl": "", "inflections_info": "",
}

# {entry id: raw recordings token} — one `|`-separated recording key list
# per entry, exactly as the endpoint returned it for this pair.
_STILLE_ENNO_RECS = {
    378533: "123211_Artists_usr_lid1_v|1334012_mtbboy1993_no_lid81_v",
    421622: "26189_kcoats_us_lid1_v|27109_nlark_gb_lid1_v|235548_Artists_usr_lid1_v|1172922_Agyen_gbcnr_lid1_v|1334012_mtbboy1993_no_lid81_v",
    383116: "165856_Nachteule_gbr_lid1_v|362702_Artists_usr_lid1_v|1334012_mtbboy1993_no_lid81_v",
    1127940: "16592_Nachteule_gbr_lid1_v|216062_Artists_usr_lid1_v|1348748_mtbboy1993_no_lid81_v",
    1975617: "1364244_mtbboy1993_no_lid81_v",
    2016116: "1299839_C-elegans_aur_lid1_v|1388320_mtbboy1993_no_lid81_v",
    2016117: "1299839_C-elegans_aur_lid1_v|1388319_mtbboy1993_no_lid81_v",
    1149015: "95452_thrashwell_car_lid1_v|124448_Artists_usr_lid1_v|1230386_Agyen_gbcnr_lid1_v|1348747_mtbboy1993_no_lid81_v",
    1975616: "181588_scabaret_deusr_lid1_v|123006_Artists_usr_lid1_v|15192_Nachteule_gbr_lid1_v|1338537_mtbboy1993_no_lid81_v",
    2101646: "264719_Artists_usr_lid1_v|1404444_mtbboy1993_no_lid81_v",
    1130166: "86021_Nachteule_gbr_lid1_v|834958_Artists_usr_lid1_v|1348068_mtbboy1993_no_lid81_v",
    1975614: "1376048_mtbboy1993_no_lid81_v",
    1849840: "1157992_Agyen_gbcnr_lid1_v|660224_doug-e3b_usr_lid1_v|123282_Artists_usr_lid1_v|21923_naatiu_ehde_lid1_v",
    421568: "97030_Artists_usr_lid1_v|1339635_mtbboy1993_no_lid81_v",
}


def _stille_response_for(params):
    return _mock_response(
        _STILLE_DENO_RESPONSE if params["lp"] == "DENO" else _STILLE_ENNO_RESPONSE
    )


def _stille_recs_for(url_or_lp):
    return _STILLE_DENO_RECS if "DENO" in url_or_lp.upper() else _STILLE_ENNO_RECS


def _stille_fake_get(calls, recs_override=None, recordings_text=None):
    """One mock of the whole dict.cc surface for `stille`, recording every
    outbound call so the "was it fetched at all" criteria are observable."""

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, params))
        if "app_translations" in url:
            return _stille_response_for(params)
        if _is_recordings(url):
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            if recordings_text is not None:
                resp.text = recordings_text
                return resp
            recs = recs_override or _stille_recs_for(url)
            ids = [int(x) for x in params["id_str"].split(" ")[1:]]
            resp.text = " ".join(["0"] + [recs.get(i, "0") for i in ids]) + " "
            return resp
        # Audio, fetched by RECORDING id (`lang=rec`, tts-candidate-matching)
        # — the bytes are the recording's, so a recording shared by several
        # entries returns byte-identical audio, exactly as live.
        assert params["lang"] == "rec", params
        recs = recs_override or _stille_recs_for(params["lp"])
        nb_ids = {k.split("_")[0] for token in recs.values() for k in token.split("|")
                  if "_lid81_" in k}
        assert params["id"] in nb_ids, (
            f"recording {params['id']} is not a Norwegian recording and must "
            f"never have been fetched"
        )
        return _audio_response(f"mp3-rec-{params['id']}".encode())

    return fake_get


def _audio_calls(calls):
    return [p for url, p in calls if "speak.audio" in url]


_TWO_TAKES_RESPONSE = {
    "translations": [
        {"id": 701, "term1": "to set the clock", "term2": "å stille klokka",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 0},
        {"id": 702, "term1": "to adjust the clock", "term2": "å stille klokka",
         "entry_type": "verb", "subj_ids": "", "vt_usage": 0, "sort_num": 1},
    ],
    "dir": 2, "inflections": "", "inflections_repl": "", "inflections_info": "",
}


_HUS_TWO_USERS_RECS = {
    811: "1334013_55S55_noch_lid81_v|1334014_mtbboy1993_no_lid81_v|99_Artists_usr_lid1_v",
}


def test_recording_key_parses_recid_user_and_lid():
    from adapters.dictcc_api import Recording, _parse_recording_key

    assert _parse_recording_key("1334012_mtbboy1993_no_lid81_v") == Recording("1334012", "mtbboy1993", "81")
    assert _parse_recording_key("1299839_C-elegans_aur_lid1_v") == Recording("1299839", "C-elegans", "1")
    # a user name containing `_` stays whole
    assert _parse_recording_key("42_some_user_de_lid2_v") == Recording("42", "some_user", "2")
    assert _parse_recording_key("0") is None
    assert _parse_recording_key("") is None



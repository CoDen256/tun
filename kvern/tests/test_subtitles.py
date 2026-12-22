"""
tests/test_subtitles.py — task 2.7's "tests with hand-made files, including
overlapping cues and an empty file", plus K9 and K10.

Everything here is hand-made on purpose. These are the rules that decide
what a search can ever find and what is hidden from it by default, and a
fixture copied out of a real NRK file would only prove that the parser still
does whatever it did the day the file was captured.
"""

from __future__ import annotations

import gzip
import json
import unicodedata

import pytest

import db.session as db_session
import paths
from db.models import Category, Programme, Season, Show
from nrk.shapes import SubtitleTrack
from scripts import reclassify
from subs.classify import translation_state, tracks_from_raw, written_standard
from subs.vtt import TOKEN_RE, Cue, SubtitleError, line_texts, parse_vtt, tokens


def vtt(*blocks: str) -> str:
    return "WEBVTT\n\n" + "\n\n".join(blocks) + "\n"


# --- the shape of a file ---------------------------------------------------


def test_a_plain_cue_becomes_one_line():
    cues = parse_vtt(vtt("00:00:01.000 --> 00:00:04.000\nHei på deg"))
    assert cues == [Cue(start_ms=1000, end_ms=4000, text="Hei på deg")]


def test_two_rows_of_one_cue_are_joined_with_a_space():
    """Design K4: a line is one cue with its rows joined, so a phrase broken
    across two displayed rows is still findable as a phrase."""
    cues = parse_vtt(vtt("00:00:01.000 --> 00:00:04.000\nHan gikk\npå trynet"))
    assert line_texts(cues) == ["Han gikk på trynet"]


def test_short_timestamps_and_fractions():
    cues = parse_vtt(vtt("01:02.5 --> 01:03.25\nKort"))
    assert (cues[0].start_ms, cues[0].end_ms) == (62_500, 63_250)


def test_hours_are_understood():
    cues = parse_vtt(vtt("01:20:04.000 --> 01:20:06.000\nSeint"))
    assert cues[0].start_ms == 4_804_000


def test_crlf_and_a_bom_are_tolerated():
    body = "﻿WEBVTT\r\n\r\n00:00:01.000 --> 00:00:02.000\r\nMed CRLF\r\n"
    assert line_texts(parse_vtt(body)) == ["Med CRLF"]


def test_cue_identifiers_are_ignored():
    """Numeric or not — an identifier is never shown, so it is never a line."""
    cues = parse_vtt(
        vtt(
            "1\n00:00:01.000 --> 00:00:02.000\nFørste",
            "intro-kort\n00:00:03.000 --> 00:00:04.000\nAndre",
        )
    )
    assert line_texts(cues) == ["Første", "Andre"]


def test_cue_settings_are_ignored():
    cues = parse_vtt(vtt("00:00:01.000 --> 00:00:02.000 align:start line:90%\nPlassert"))
    assert line_texts(cues) == ["Plassert"]


def test_note_style_and_region_blocks_are_ignored():
    body = (
        "WEBVTT\n\n"
        "NOTE dette er en kommentar\nmed to linjer\n\n"
        "STYLE\n::cue { color: peachpuff; }\n\n"
        "REGION\nid:talk\nwidth:40%\n\n"
        "00:00:01.000 --> 00:00:02.000\nEneste linje\n"
    )
    assert line_texts(parse_vtt(body)) == ["Eneste linje"]


# --- overlapping cues ------------------------------------------------------


def test_overlapping_cues_are_all_kept_in_start_order():
    """Two speakers talking over each other are two lines. Dropping either
    would lose dialogue that is on the screen."""
    cues = parse_vtt(
        vtt(
            "00:00:05.000 --> 00:00:09.000\nSeinest",
            "00:00:01.000 --> 00:00:06.000\nFørst",
            "00:00:03.000 --> 00:00:07.000\nMidt i",
        )
    )
    assert line_texts(cues) == ["Først", "Midt i", "Seinest"]
    assert [c.start_ms for c in cues] == [1000, 3000, 5000]


def test_cues_with_the_same_start_keep_their_file_order():
    cues = parse_vtt(
        vtt(
            "00:00:01.000 --> 00:00:02.000\nØverst",
            "00:00:01.000 --> 00:00:02.000\nNederst",
        )
    )
    assert line_texts(cues) == ["Øverst", "Nederst"]


# --- empty is not an error -------------------------------------------------


def test_an_empty_file_gives_no_lines_and_is_not_an_error():
    """The stand-in serves one, and NRK serves one for a track that carries
    nothing. The spec's "Unexpected answer" is a SHAPE failure, and an empty
    file has no shape to fail."""
    assert parse_vtt("") == []
    assert parse_vtt("   \n\n  \n") == []


def test_a_header_with_no_cues_gives_no_lines():
    assert parse_vtt("WEBVTT\n") == []
    assert parse_vtt("WEBVTT - Kind: captions\n\nNOTE ingenting her\n") == []


def test_cues_that_are_blank_after_cleaning_are_dropped():
    """A line with no words cannot be searched, and keeping it would make
    `line_count` promise hits it can never produce."""
    cues = parse_vtt(
        vtt(
            "00:00:01.000 --> 00:00:02.000\n<i></i>",
            "00:00:03.000 --> 00:00:04.000\n&nbsp;",
            "00:00:05.000 --> 00:00:06.000\nEkte",
        )
    )
    assert line_texts(cues) == ["Ekte"]


def test_a_body_that_is_not_webvtt_raises():
    with pytest.raises(SubtitleError):
        parse_vtt("<html><body>404 Not Found</body></html>")
    with pytest.raises(SubtitleError):
        parse_vtt("Dette er bare en tekstfil uten tidskoder.")


def test_a_file_without_a_header_but_with_timings_still_parses():
    """Tolerance in the direction that cannot lose data: timings are proof
    enough that this is a subtitle file."""
    assert line_texts(parse_vtt("00:00:01.000 --> 00:00:02.000\nUten hode")) == ["Uten hode"]


# --- markup and entities ---------------------------------------------------


def test_markup_is_removed():
    cues = parse_vtt(
        vtt(
            "00:00:01.000 --> 00:00:02.000\n<i>Kursiv</i> og <b>fet</b> og <u>strek</u>",
            "00:00:03.000 --> 00:00:04.000\n<c.yellow>Farget</c>",
            "00:00:05.000 --> 00:00:06.000\n<v Fortelleren>Han snakker",
            "00:00:07.000 --> 00:00:08.000\nKaraoke <00:00:07.500>midt <00:00:07.800>i",
        )
    )
    assert line_texts(cues) == [
        "Kursiv og fet og strek",
        "Farget",
        "Han snakker",
        "Karaoke midt i",
    ]


def test_removing_a_tag_does_not_invent_a_space():
    """The stored line must equal what the viewer saw. WebVTT renders
    `ikke<i></i>sant` as one word, so splitting it here would invent a word
    boundary that the browser's own tokeniser never produces — and the
    highlight would then land a word off."""
    cues = parse_vtt(vtt("00:00:01.000 --> 00:00:02.000\nu<i>mulig</i>"))
    assert line_texts(cues) == ["umulig"]


def test_positioning_braces_are_removed_but_ordinary_braces_survive():
    cues = parse_vtt(
        vtt(
            "00:00:01.000 --> 00:00:02.000\n{\\an8}Oppe i hjørnet",
            "00:00:03.000 --> 00:00:04.000\nHan sa {noe rart}",
        )
    )
    assert line_texts(cues) == ["Oppe i hjørnet", "Han sa {noe rart}"]


def test_entities_are_decoded():
    cues = parse_vtt(
        vtt("00:00:01.000 --> 00:00:02.000\nKari &amp; Ola s&oslash;kte &quot;hjelp&quot;")
    )
    assert line_texts(cues) == ['Kari & Ola søkte "hjelp"']


def test_an_escaped_tag_survives_as_text():
    """Markup goes before entity decoding, so a line that literally shows
    `<i>` keeps its angle brackets instead of being eaten as a tag."""
    cues = parse_vtt(vtt("00:00:01.000 --> 00:00:02.000\nSkriv &lt;i&gt; for kursiv"))
    assert line_texts(cues) == ["Skriv <i> for kursiv"]


def test_dialogue_dashes_are_kept():
    """They are what was written on the screen, and a learner reading a
    result should see the line as it aired."""
    cues = parse_vtt(vtt("00:00:01.000 --> 00:00:02.000\n- Hei.\n- Hei sjølv."))
    assert line_texts(cues) == ["- Hei. - Hei sjølv."]


# --- the tokeniser ---------------------------------------------------------


def test_token_re_matches_the_mockups_class():
    """`TOKEN_RE` must equal the mockup's `/[\\p{L}\\d]+/gu` character for
    character across the WHOLE code space.

    The index tokenises on this side and the browser re-tokenises the same
    stored line to paint the yellow marks. A class that drifts by one code
    point moves a highlight onto the wrong characters, silently, only for
    lines containing that character. Regenerated here rather than trusted:
    a future Unicode version cannot widen `str.isalnum()` without this
    failing.
    """
    wrong = [
        hex(cp)
        for cp in range(0x110000)
        if bool(TOKEN_RE.fullmatch(chr(cp)))
        != (unicodedata.category(chr(cp)).startswith("L") or "0" <= chr(cp) <= "9")
    ]
    assert wrong == []


def test_tokens_lowercases_and_splits_like_the_browser():
    assert tokens("Han GIKK på trynet, sa hun.") == ["han", "gikk", "på", "trynet", "sa", "hun"]
    assert tokens("T-skjorte nr. 3") == ["t", "skjorte", "nr", "3"]


def test_fractions_and_superscripts_split_like_the_browser():
    """`½` and `²` are the practical reason the class is built by hand:
    Python's own `[^\\W_]` would glue them onto the previous word while the
    browser would not."""
    assert tokens("1½ time på 20 m²") == ["1", "time", "på", "20", "m"]


# --- K10: Bokmål or Nynorsk ------------------------------------------------


def test_nynorsk_is_recognised():
    """Spec scenario "Nynorsk is recognised": NRK labels the track only as
    Norwegian, so the file is the only evidence there is."""
    assert written_standard(["Eg veit ikkje om det er ein god ide"]) == "nn"


def test_bokmal_is_recognised():
    assert written_standard(["Jeg vet ikke om det er en god ide"]) == "nb"


def test_markers_are_whole_words_only():
    """`en` inside `enig` is not the article, and `me` inside `meg` is not
    the pronoun."""
    assert written_standard(["Enig? Meg? Ingenting her.", "Enda en gang."]) is None


def test_markers_are_case_insensitive():
    assert written_standard(["IKKJE", "Eg", "EIN"]) == "nn"


def test_too_little_evidence_gives_none():
    """A trailer with one marker in it is not a ruling, and the caller stores
    NULL rather than a coin flip."""
    assert written_standard(["Ikke sant"]) is None
    assert written_standard(["Eg og du"]) is None
    assert written_standard([]) is None


def test_an_ambiguous_text_gives_none():
    """Four of the eighteen markers are legal in both standards, so a text
    that leans on those alone must not be ruled on. Three Nynorsk markers
    against three Bokmål ones is a text quoting the other standard."""
    assert written_standard(["Eg ikkje ein", "jeg ikke en"]) is None


def test_a_clear_majority_wins_despite_the_shared_markers():
    """Nynorsk admits `vi`, `bare` and `en`, so a real Nynorsk programme
    carries some of them and must still come out as Nynorsk."""
    lines = [
        "Eg trur ikkje det",
        "Ein gong til, kva meiner du",
        "Vi gjekk heim, berre dei to",
        "Det var bare ein tanke",
    ]
    assert written_standard(lines) == "nn"


def test_the_threshold_is_exactly_the_specs_example():
    """The spec's own example text is `eg`, `ikkje` and `ein` — three
    markers. MIN_MARKERS may not be raised above that without breaking it."""
    assert written_standard(["eg", "ikkje", "ein"]) == "nn"


def test_a_real_subtitle_file_is_classified_from_its_cues():
    body = vtt(
        "00:00:01.000 --> 00:00:03.000\n- Eg veit ikkje.\n- Kva meiner du?",
        "00:00:04.000 --> 00:00:06.000\n<i>Ein gong var alt betre.</i>",
    )
    assert written_standard(line_texts(parse_vtt(body))) == "nn"


# --- K9: Norwegian speech, translated, or unknown --------------------------


def track(label: str, all_speech: bool = False) -> SubtitleTrack:
    return SubtitleTrack(
        url="https://undertekst.nrk.no/x.vtt",
        label=label,
        language="nb",
        kind="subtitle",
        all_speech=all_speech,
    )


def test_an_all_speech_track_means_norwegian_speech():
    tracks = [track("Norsk"), track("Norsk – på all tale", all_speech=True)]
    assert translation_state(tracks, "The Bridge", "Broen") == "no"


def test_no_all_speech_track_and_a_foreign_title_means_translated():
    """A foreign documentary carries only the plain track, which translates
    the dialogue rather than transcribing it."""
    assert translation_state([track("Norsk")], "Blue Planet II", "Det blå planet") == "yes"


def test_no_tracks_at_all_and_a_foreign_title_still_means_translated():
    assert translation_state([], "Chernobyl", "Tsjernobyl") == "yes"


def test_no_all_speech_track_and_no_original_title_is_unknown():
    """Spec scenario "Unknown is not hidden" — only `yes` is hidden by
    default, so an uncertain case must land here."""
    assert translation_state([track("Norsk")], None, "Lindmo") == "unknown"


def test_an_original_title_equal_to_the_norwegian_one_is_unknown():
    assert translation_state([track("Norsk")], "Skam", "Skam") == "unknown"


def test_titles_are_compared_without_case_or_stray_spaces():
    """A trailing space is not evidence of a translation."""
    assert translation_state([track("Norsk")], "  SKAM ", "Skam") == "unknown"


def test_all_three_outcomes_are_reachable():
    assert {
        translation_state([track("alt tale", all_speech=True)], None, "Dagsrevyen"),
        translation_state([track("Norsk")], "Planet Earth", "Jorda"),
        translation_state([track("Norsk")], None, "Jorda"),
    } == {"no", "yes", "unknown"}


# --- reading the stored track list back ------------------------------------


def test_tracks_are_rebuilt_from_what_was_stored():
    """`paths.tracks_path()` holds `Manifest.raw`, so K9 can be re-derived
    from disk with no request to NRK."""
    raw = {
        "subtitles": [
            {"webVtt": "https://undertekst.nrk.no/a.vtt", "label": "Norsk", "language": "nb"},
            {
                "webVtt": "https://undertekst.nrk.no/b.vtt",
                "label": "Norsk – på all tale",
                "language": "nb",
            },
        ]
    }
    tracks = tracks_from_raw(raw)
    assert [t.all_speech for t in tracks] == [False, True]
    assert translation_state(tracks, "The Bridge", "Broen") == "no"


def test_a_missing_or_non_playable_track_list_yields_no_tracks():
    assert tracks_from_raw(None) == []
    assert tracks_from_raw({"nonPlayable": {"reason": "geoblocked"}}) == []
    assert tracks_from_raw({"subtitles": []}) == []


# --- scripts/reclassify.py -------------------------------------------------
#
# Task 2.7's "a command that recomputes them from stored files". These tests
# write the stored files by hand and never go near a network: the point of
# the command is that a CHANGED RULE costs one run over the disk instead of a
# second crawl of 150,000 programmes, and that only holds if the command
# genuinely reads nothing else.


@pytest.fixture
def store(tmp_path, monkeypatch):
    """A throwaway `kvern_data` volume and a throwaway database.

    `paths` is monkeypatched at the module level because its helpers read the
    globals on every call — the same property that lets one compose file move
    the whole volume.
    """
    monkeypatch.setattr(paths, "ORIGINALS_DIR", tmp_path / "originals")
    monkeypatch.setattr(paths, "TRACKS_DIR", tmp_path / "tracks")
    (tmp_path / "originals").mkdir()
    (tmp_path / "tracks").mkdir()

    previous = db_session.DATABASE_URL
    db_session.DATABASE_URL = f"sqlite:///{tmp_path / 'kvern.db'}"
    db_session.reset_engine()
    engine = db_session.get_engine()
    for model in (Category, Show, Season, Programme):
        model.__table__.create(engine, checkfirst=True)

    session = db_session.get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()
        db_session.DATABASE_URL = previous
        db_session.reset_engine()


def put_subtitles(programme_id: str, body: str) -> None:
    with gzip.open(paths.original_path(programme_id), "wb") as handle:
        handle.write(body.encode("utf-8"))


def put_tracks(programme_id: str, labels: list[str]) -> None:
    raw = {
        "subtitles": [
            {"webVtt": f"https://undertekst.nrk.no/{programme_id}.vtt", "label": label}
            for label in labels
        ]
    }
    with gzip.open(paths.tracks_path(programme_id), "wb") as handle:
        handle.write(json.dumps(raw).encode("utf-8"))


def add_programme(session, programme_id, show, **kwargs):
    programme = Programme(id=programme_id, show_id=show.id, state="subtitled", **kwargs)
    session.add(programme)
    session.commit()
    return programme


@pytest.fixture
def show(store):
    row = Show(id="serie-1", title="Ein gong til", state="sub")
    store.add(row)
    store.commit()
    return row


def test_reclassify_derives_both_columns_from_the_stored_files(store, show):
    add_programme(store, "EP1", show, title="Episode 1")
    put_subtitles("EP1", vtt("00:00:01.000 --> 00:00:03.000\nEg veit ikkje kva ein skal seie"))
    put_tracks("EP1", ["Norsk – på all tale"])

    reclassify.run(log=lambda *a: None)

    store.expire_all()
    programme = store.get(Programme, "EP1")
    assert programme.language == "nn"
    assert programme.translated == "no"


def test_reclassify_rolls_the_answers_up_to_the_show(store, show):
    for n, body in enumerate(
        [
            "Eg veit ikkje kva ein skal seie",
            "Eg trur ikkje at ein kan det",
            "Jeg vet ikke hva en skal si",
        ],
        start=1,
    ):
        add_programme(store, f"EP{n}", show, title=f"Episode {n}")
        put_subtitles(f"EP{n}", vtt(f"00:00:01.000 --> 00:00:03.000\n{body}"))
        put_tracks(f"EP{n}", ["Norsk – på all tale"])

    reclassify.run(log=lambda *a: None)

    store.expire_all()
    # Two Nynorsk episodes against one Bokmål: the show takes the commonest.
    assert store.get(Show, "serie-1").language == "nn"
    assert store.get(Show, "serie-1").translated == "no"


def test_a_show_is_translated_only_when_no_episode_says_otherwise(store, show):
    """K9's "a wrong guess never hides an unknown", one level up."""
    show.original_title = "A Long Way"
    store.commit()

    add_programme(store, "EP1", show, title="Episode 1")
    put_subtitles("EP1", vtt("00:00:01.000 --> 00:00:03.000\nJeg vet ikke hva en skal si"))
    put_tracks("EP1", ["Norsk"])  # no all-speech track -> translated
    add_programme(store, "EP2", show, title="Episode 2")
    put_subtitles("EP2", vtt("00:00:01.000 --> 00:00:03.000\nJeg vet ikke hva en skal si"))
    put_tracks("EP2", ["Norsk – på all tale"])  # Norwegian speech

    reclassify.run(log=lambda *a: None)

    store.expire_all()
    assert store.get(Programme, "EP1").translated == "yes"
    assert store.get(Programme, "EP2").translated == "no"
    assert store.get(Show, "serie-1").translated == "no"


def test_a_changed_rule_is_re_applied_from_disk(store, show, monkeypatch):
    """The whole promise of K9/K10: correcting the rule after task 8.2 costs
    one run over files that are already here."""
    add_programme(store, "EP1", show, title="Episode 1")
    put_subtitles("EP1", vtt("00:00:01.000 --> 00:00:03.000\nEg ikkje ein"))
    put_tracks("EP1", ["Norsk – på all tale"])

    monkeypatch.setattr("subs.classify.MIN_MARKERS", 4)
    reclassify.run(log=lambda *a: None)
    store.expire_all()
    assert store.get(Programme, "EP1").language is None, "three markers, threshold of four"

    monkeypatch.setattr("subs.classify.MIN_MARKERS", 3)
    reclassify.run(log=lambda *a: None)
    store.expire_all()
    assert store.get(Programme, "EP1").language == "nn", "re-derived with no request"


def test_a_programme_with_no_stored_files_is_left_alone(store, show):
    """A missing file must not clear a classification that is still right —
    nothing downstream could tell "no file" from "no answer"."""
    add_programme(store, "EP1", show, title="Episode 1", language="nb", translated="no")

    result = reclassify.run(log=lambda *a: None)

    store.expire_all()
    assert store.get(Programme, "EP1").language == "nb"
    assert store.get(Programme, "EP1").translated == "no"
    assert result["problems"] == {"nothing stored": 1}


def test_an_unreadable_subtitle_file_is_reported_not_raised(store, show):
    """One broken programme must not stop a run over the whole catalogue."""
    add_programme(store, "EP1", show, title="Episode 1")
    put_subtitles("EP1", "<html>404</html>")
    add_programme(store, "EP2", show, title="Episode 2")
    put_subtitles("EP2", vtt("00:00:01.000 --> 00:00:03.000\nEg veit ikkje kva ein seier"))
    put_tracks("EP2", ["Norsk – på all tale"])

    result = reclassify.run(log=lambda *a: None)

    store.expire_all()
    assert result["problems"] == {"unreadable subtitles": 1}
    assert store.get(Programme, "EP2").language == "nn", "the rest of the run continued"


def test_dry_run_writes_nothing(store, show):
    add_programme(store, "EP1", show, title="Episode 1")
    put_subtitles("EP1", vtt("00:00:01.000 --> 00:00:03.000\nEg veit ikkje kva ein seier"))
    put_tracks("EP1", ["Norsk – på all tale"])

    result = reclassify.run(dry_run=True, log=lambda *a: None)

    store.expire_all()
    assert result["programmes_changed"] == 1
    assert store.get(Programme, "EP1").language is None
    assert store.get(Programme, "EP1").translated == "unknown"


def test_a_second_run_changes_nothing(store, show):
    """A run that changes nothing takes no write locks, which is what makes
    this safe to run while the crawler is running."""
    add_programme(store, "EP1", show, title="Episode 1")
    put_subtitles("EP1", vtt("00:00:01.000 --> 00:00:03.000\nEg veit ikkje kva ein seier"))
    put_tracks("EP1", ["Norsk – på all tale"])

    assert reclassify.run(log=lambda *a: None)["programmes_changed"] == 1
    second = reclassify.run(log=lambda *a: None)
    assert second["programmes_changed"] == 0
    assert second["shows_changed"] == 0


def test_an_ambiguous_file_clears_a_stale_language(store, show):
    """The other half of "no file" versus "no answer": when the file IS here
    and says nothing either way, NULL is the honest value to store."""
    add_programme(store, "EP1", show, title="Episode 1", language="nn")
    put_subtitles("EP1", vtt("00:00:01.000 --> 00:00:03.000\nEg ikkje ein jeg ikke en"))
    put_tracks("EP1", ["Norsk – på all tale"])

    reclassify.run(log=lambda *a: None)

    store.expire_all()
    assert store.get(Programme, "EP1").language is None

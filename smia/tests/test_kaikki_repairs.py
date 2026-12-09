"""The kaikki example repairs (K3) and the English heuristic (K4), which run
in `scripts/import_kaikki.py` since `senses-and-expressions` folded the
derived `kaikki_example` table into `kaikki_entry.senses`. Ported from the
deleted `test_kaikki_examples.py` (task 1.3)."""

from __future__ import annotations

from scripts.import_kaikki import _sense_examples, is_citation, is_morphology, looks_english, repair


# --- the source repairs (K3) and the English heuristic (K4) ----------------


def test_swapped_fields_are_repaired():
    # K3.1 — no translation, a non-year `ref` ending in `(Source)`.
    assert repair({"text": "the bus is late", "ref": "bussen er forsinket (Aftenposten)"}) == (
        "bussen er forsinket", "the bus is late",
    )


def test_a_year_ref_is_not_mistaken_for_a_swapped_field():
    assert repair({"text": "han kom hjem", "ref": "1992, Noen Forfatter (Boka)"})[0] == "han kom hjem"


def test_an_inline_dash_translation_is_split():
    assert repair({"text": "enpuklet kamel — dromedary"}) == ("enpuklet kamel", "dromedary")


def test_citations_and_morphology_fragments_are_dropped():
    assert is_citation("se https://example.org")
    assert is_morphology("hus → huset")
    assert is_morphology("hus + et")
    assert is_morphology("huset")
    assert repair({"text": "hus → huset"}) is None


def test_the_english_heuristic_runs_last_and_counts_only_unambiguous_words():
    assert looks_english("The man is here and that was with you")
    assert not looks_english("Mannen er her og det var med deg")
    # Ambiguous words are counted for neither language.
    assert not looks_english("to i a for in on man")


def test_quotations_are_dropped_and_examples_keep_their_aligned_english():
    sense = {"examples": [
        {"text": "han stillet det blødende såret", "english": "he stilled the bleeding wound", "type": "example"},
        {"text": "Psalms, 65:8", "english": "you stilled the waves", "type": "quotation"},
        {"text": "tre retters middag", "english": "three-course meal"},
    ]}
    assert _sense_examples(sense) == [
        {"nb": "han stillet det blødende såret", "en": "he stilled the bleeding wound"},
        {"nb": "tre retters middag", "en": "three-course meal"},
    ]

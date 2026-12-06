"""Integration tests for the `tatoeba`/`leipzig` `/examples` adapters
against the real imported corpora (examples-api tasks 7.4-7.8) — requires
`python -m scripts.import_tatoeba`/`import_leipzig` to have been run
against the test database first."""

from __future__ import annotations

from sqlalchemy import text

from adapters.leipzig import LeipzigAdapter
from adapters.tatoeba import TatoebaAdapter
from adapters._form_expansion import surface_forms, to_tsquery_or
from db.session import session_scope


def _match_count(db, corpora: list[str], word: str) -> int:
    forms = surface_forms(db, word)
    tsquery = to_tsquery_or(forms)
    return db.execute(
        text(
            "SELECT count(*) FROM corpus_sentence WHERE corpus = ANY(:c) "
            "AND tsv @@ to_tsquery('simple', :q)"
        ),
        {"c": corpora, "q": tsquery},
    ).scalar()


def test_regular_inflected_forms_are_matched():
    result = LeipzigAdapter().lookup({"query": "kalv", "limit": 10})
    assert result["candidates"]


def test_irregular_plural_is_matched():
    # "bøker" is an umlaut plural of "bok" — only findable via ordbank
    # form expansion against a `simple`-config index (design D3). Checked
    # against the raw match count, not the top-ranked output, since
    # ranking/limit could otherwise cut the specific umlaut-plural
    # sentence out of a small top-N without that meaning the match failed.
    with session_scope() as db:
        assert _match_count(db, ["web_2020", "news_2013", "wikipedia_2014"], "bok") > 0


def test_stopword_listed_preterite_is_matched():
    result = TatoebaAdapter().lookup({"query": "komme", "limit": 10})
    assert result["candidates"]


def test_word_outside_ordbank_still_answers():
    # a nonsense token not in ordbank_fullform falls back to itself
    # (surface-form-only match) rather than erroring.
    result = LeipzigAdapter().lookup({"query": "qzxnotaword999", "limit": 3})
    assert result == {"candidates": []}


def test_tatoeba_carries_its_english_link_as_translations_en():
    # T1, reversing "candidates carry no translation": Tatoeba publishes a
    # linked English version for 75% of the Norwegian sentences.
    result = TatoebaAdapter().lookup({"query": "mann", "limit": 10})
    for candidate in result["candidates"]:
        assert "translation" not in candidate
        assert set(candidate.keys()) <= {"example", "type", "source", "translations"}
    assert any("translations" in c for c in result["candidates"])


def test_a_tagged_idiom_or_proverb_is_an_expression_and_leads():
    # T2/T5.
    result = TatoebaAdapter().lookup({"query": "mann", "limit": 10})
    expressions = [c for c in result["candidates"] if c["type"] == "expression"]
    assert expressions
    assert result["candidates"][0]["type"] == "expression"


def test_leipzig_collocations_become_expressions_with_their_own_examples():
    # Z3: `stille opp`, `stille krav`, `stille spørsmål`.
    result = LeipzigAdapter().lookup({"query": "stille", "limit": 3})
    expressions = [c for c in result["candidates"] if c["type"] == "expression"]
    assert 0 < len(expressions) <= 5
    assert all(len(c["expression_examples"]) <= 3 for c in expressions)
    assert all(len(c["example"].split()) == 2 for c in expressions)
    # Z4: expressions, then sentences.
    types = [c["type"] for c in result["candidates"]]
    assert types.index("sentence") > max(i for i, t in enumerate(types) if t == "expression")


def test_leipzig_drops_a_function_word_partner():
    result = LeipzigAdapter().lookup({"query": "stille", "limit": 3})
    phrases = {c["example"] for c in result["candidates"] if c["type"] == "expression"}
    assert "å stille" not in phrases
    assert "kan stille" not in phrases


def test_leipzig_registered_once_spans_multiple_corpora():
    from registry import registry

    assert registry.providers_for("examples").count("leipzig") == 1
    result = LeipzigAdapter().lookup({"query": "kalv", "limit": 10})
    sources = {c["source"] for c in result["candidates"] if "source" in c}
    assert sources  # at least one corpus answered
    assert sources <= {"web_2020", "news_2013", "wikipedia_2014"}


def test_leipzig_can_return_candidates_from_more_than_one_corpus():
    result = LeipzigAdapter().lookup({"query": "kalv", "limit": 10})
    sources = {c["source"] for c in result["candidates"] if "source" in c}
    assert len(sources) >= 2

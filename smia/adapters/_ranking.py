"""
adapters/_ranking.py — shared candidate ranking for the two `/examples`
corpus adapters (`tatoeba`, `leipzig`), per examples-api design D5.

A query like `komme` can match 38,130 Leipzig rows while at most 10 are
ever returned, so which few come back is the whole capability. The rule,
in descending weight: sentence length (peaking around 8 words, usable in
5-15 — the single strongest signal, see design D5's measured before/after);
looking syntactically complete (capital start, sentence-final punctuation);
fewer capitalised tokens after the first (named-entity proxy); fewer
digits (strips embedded timestamps). Two things are rejected outright
rather than merely penalised: a URL, or an internal sentence boundary
(the corpora's 0.7-1.7% multi-sentence lines).

Tie-breaking is a hash of `(sentence_id, query)`, deliberately NOT row
order — the corpora are roughly alphabetically ordered, and row-order
tie-breaking was directly observed to return all-same-initial-letter
top-3 sets. The same hash also orders the SQL pre-fetch (see
`PRE_RANK_FETCH_CAP` below and its callers), so the bounded sample handed
to this module is itself already free of alphabetical bias, not just the
final tie-break.
"""

from __future__ import annotations

import hashlib
import re

# Bounds how many matching rows the adapters pull into Python before
# ranking — large enough that a common word's ranking still has real
# choice (design task 4.7), small enough that a 38k-row match (e.g.
# "komme") doesn't pull every row across the wire on every request.
PRE_RANK_FETCH_CAP = 2000

_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)

# --- Z2: junk the corpora carry that the two-sentence check misses --------
#
# Measured on the official 10K samples (design Z2): per 10,000 news
# sentences, 514 `Foto:`/`Illustrasjon:` captions, 90 `Av X Y` bylines, 42
# `Kopier lenkeadresse`, 18 leading date stamps and 67 lines of site
# boilerplate. A headline or caption glued to the sentence without a full
# stop evades `_INTERNAL_BOUNDARY_RE` entirely.
_JUNK_MARKERS = (
    "foto:", "illustrasjon:", "arkivfoto:", "kopier lenkeadresse",
    "cookies", "klikk her", "les mer", "logg inn", "handlekurv",
)
_BYLINE_RE = re.compile(r".\s+Av [A-ZÆØÅ][\wæøå]+ [A-ZÆØÅ][\wæøå]+")
_DATE_STAMP_RE = re.compile(
    r"^\d{1,2}\.?\s+(januar|februar|mars|april|mai|juni|juli|august|september|"
    r"oktober|november|desember)\s+\d{4}\s+\d{1,2}[:.]\d{2}",
    re.IGNORECASE,
)


def is_junk(text: str) -> bool:
    lowered = text.lower()
    if any(marker in lowered for marker in _JUNK_MARKERS):
        return True
    if _DATE_STAMP_RE.match(text):
        return True
    return bool(_BYLINE_RE.search(text))
# "internal sentence boundary": [.!?] + whitespace + a capital letter,
# indicating the line actually holds more than one sentence. A sentence's
# own trailing punctuation never matches this (nothing follows it).
_INTERNAL_BOUNDARY_RE = re.compile(r"[.!?]\s+[A-ZÆØÅ]")
_SENTENCE_FINAL_RE = re.compile(r"[.!?]\s*$")
_DIGIT_RE = re.compile(r"\d")


def _is_excluded(text: str) -> bool:
    return bool(_URL_RE.search(text) or _INTERNAL_BOUNDARY_RE.search(text)) or is_junk(text)


def _length_score(word_count: int, prefer_short: bool = False) -> float:
    # Peaks at 8 words; a mild slope inside the 5-15 "usable" band, a much
    # steeper one outside it — this is what separates a 7-word sentence
    # from a 19-29 word one, the gap design D5 measured as decisive.
    #
    # `prefer_short` makes the curve one-sided: no penalty at all below the
    # peak, and a small bonus for being shorter still. The examples-api
    # spec's ranking requirement reads "sentences of a card-usable length,
    # **strongly preferring short ones**", with the scenario "a short
    # complete sentence outranks a long one" — which the symmetric curve
    # inverts below 5 words: `Du har rett.` (3 words) scored -15 and came
    # 54th of 89 for `rett`, behind every 8-word sentence (acceptance T01).
    #
    # It is a per-corpus switch rather than the global rule because the
    # corpora differ in what a short line IS. Tatoeba is 18,898
    # hand-written complete sentences, so three words is a model card
    # example. Leipzig is scraped news/web, where a short line is usually
    # a fragment or caption — measured on `stille`, turning this on for
    # leipzig promoted `Fantastisk nydelig stille.` and
    # `Eh ((leser oppgaveteksten stille)).` over eight-word sentences.
    # Hence: tatoeba on, leipzig off.
    if prefer_short:
        if word_count <= 8:
            return (8 - word_count) * 0.5
        if word_count <= 15:
            return -(word_count - 8) * 1.0
        return -(word_count - 8) * 3.0
    if 5 <= word_count <= 15:
        return -abs(word_count - 8) * 1.0
    return -abs(word_count - 8) * 3.0


def _shape_score(text: str) -> float:
    score = 0.0
    if text[:1].isupper():
        score += 3.0
    if _SENTENCE_FINAL_RE.search(text):
        score += 3.0
    return score


def _penalty_score(text: str) -> float:
    tokens = text.split()
    capital_penalty = sum(1 for t in tokens[1:] if t[:1].isupper()) * 2.0
    digit_penalty = sum(1 for t in tokens if _DIGIT_RE.search(t)) * 3.0
    return -(capital_penalty + digit_penalty)


def _tie_break(sentence_id: int, query: str) -> str:
    return hashlib.sha256(f"{sentence_id}:{query}".encode("utf-8")).hexdigest()


def rank_rows(rows, query: str, exact_forms: set[str], *, prefer_short: bool = False):
    """`rows` is an iterable of `(id, corpus, text, word_count, …)`.
    Returns the surviving rows, best first, with the EXACT queried form
    ranked before other inflections (Z1/T5, the operator: "match the
    different inflections, but rank them lower").

    `prefer_short` — see `_length_score`: on for a curated corpus whose
    every line is a complete sentence, off for scraped text."""
    scored = []
    for row in rows:
        sentence_id, corpus, text, word_count = row[:4]
        if _is_excluded(text):
            continue
        exact = _contains_form(text, exact_forms)
        score = _length_score(word_count, prefer_short) + _shape_score(text) + _penalty_score(text)
        scored.append((not exact, -score, _tie_break(sentence_id, query), row))
    scored.sort(key=lambda c: (c[0], c[1], c[2]))
    return [row for _exact, _score, _tie, row in scored]


def _contains_form(text: str, forms: set[str]) -> bool:
    lowered = text.lower()
    for form in forms:
        if form and re.search(rf"(?<!\w){re.escape(form.lower())}(?!\w)", lowered):
            return True
    return False


def rank_candidates(rows, query: str, limit: int, exact_forms: set[str] | None = None) -> list[dict]:
    """Back-compatible wrapper: at most `limit` `{text, source}`."""
    ranked = rank_rows(rows, query, exact_forms or set())
    return [{"text": row[2], "source": row[1]} for row in ranked[:limit]]

"""
scripts/import_kaikki_examples.py — derive `kaikki_example` from the
already-imported `kaikki_entry.senses` (design K3/K4).

This is a DERIVED import: it reads the database, not the dump, so it is
re-runnable after `import_kaikki` without touching the 80 MB file again.

The repairs, in order (K3, then K4 last):

1. **Swapped fields** (18 entries): no translation, a `ref` that does not
   start with a year or `c.`, and a `ref` ending in `(Source)` → the ref
   IS the example and the `text` is its translation. (`buss`, `få`×2,
   `angre`, `helvete`, `afar`…)
2. **Inline translation** (5): a `text` holding ` — ` and no translation
   splits at the dash (`enpuklet kamel — dromedary`).
3. **Citations** (63): a text containing `http` or `→ISBN` is dropped.
4. **Morphology** (existing): `→` / ` + ` lines and single tokens are
   dropped — a single token cannot be a usage example.
5. **English text** (K4, a heuristic and therefore LAST): an example
   whose count of unambiguous English function words exceeds its count of
   Norwegian ones is dropped. Words ambiguous between the languages
   (`to`, `i`, `a`, `for`, `in`, `on`, `man`) are not counted at all.

Run: python -m scripts.import_kaikki_examples
"""

from __future__ import annotations

import argparse
import re

from psycopg2.extras import execute_values

from db.session import get_engine

_YEAR_RE = re.compile(r"^\s*(c\.\s*)?\d{3,4}")
_SOURCE_SUFFIX_RE = re.compile(r"\s*\([^)]*\)\s*$")

_ENGLISH_WORDS = {
    "the", "and", "you", "is", "are", "of", "that", "was", "with", "would",
    "will", "shall", "have", "has", "this", "what", "they", "their", "there",
    "which", "been", "were", "from", "when", "who", "him", "her", "his",
    "she", "we", "they", "not", "but", "all", "can", "could", "should",
}
_NORWEGIAN_WORDS = {
    "og", "er", "det", "som", "ikke", "en", "ei", "et", "jeg", "du", "han",
    "hun", "vi", "de", "har", "var", "med", "av", "på", "til", "den", "å",
    "seg", "så", "men", "om", "kan", "skal", "vil", "være", "blir", "ble",
    "noe", "noen", "mye", "mange", "her", "der", "hva", "hvor",
}
# Counted for neither language.
_AMBIGUOUS = {"to", "i", "a", "for", "in", "on", "man", "under", "over", "all", "fire"}

_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def looks_english(text: str) -> bool:
    english = norwegian = 0
    for token in _WORD_RE.findall(text.lower()):
        if token in _AMBIGUOUS:
            continue
        if token in _ENGLISH_WORDS:
            english += 1
        elif token in _NORWEGIAN_WORDS:
            norwegian += 1
    return english > norwegian


def is_citation(text: str) -> bool:
    return "http" in text or "→ISBN" in text or "→ ISBN" in text


def is_morphology(text: str) -> bool:
    if "→" in text or " + " in text:
        return True
    return not any(char.isspace() for char in text)


def repair(example: dict) -> tuple[str, str | None] | None:
    """`(example text, translation)` after K3, or None when the example is
    dropped."""
    text = (example.get("text") or "").strip()
    translation = (example.get("english") or example.get("translation") or "").strip() or None
    ref = (example.get("ref") or "").strip()

    # K3.1 — swapped fields.
    if not translation and ref and not _YEAR_RE.match(ref) and ref.endswith(")"):
        swapped = _SOURCE_SUFFIX_RE.sub("", ref).strip()
        if swapped:
            text, translation = swapped, text or None

    # K3.2 — inline translation.
    if not translation and " — " in text:
        left, _sep, right = text.partition(" — ")
        if left.strip() and right.strip():
            text, translation = left.strip(), right.strip()

    if not text:
        return None
    if is_citation(text) or is_morphology(text):
        return None
    if looks_english(text):          # K4, last
        return None
    return text, translation


def run(batch_size: int = 2000) -> None:
    engine = get_engine()
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE kaikki_example")

        total = 0
        batch = []
        with conn.cursor() as read_cur, conn.cursor() as write_cur:
            read_cur.itersize = 2000
            read_cur.execute("SELECT word, pos, senses FROM kaikki_entry")
            for word, pos, senses in read_cur:
                for sense in senses or ():
                    gloss = "; ".join(sense.get("glosses") or []) or None
                    for example in sense.get("examples") or ():
                        repaired = repair(example)
                        if repaired is None:
                            continue
                        text, translation = repaired
                        kind = "quotation" if example.get("type") == "quotation" else "example"
                        batch.append((word, pos, text, translation, gloss, kind, text))
                        if len(batch) >= batch_size:
                            total += _flush(write_cur, batch)
            if batch:
                total += _flush(write_cur, batch)

        conn.commit()
        print(f"kaikki_example: {total}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _flush(cur, batch) -> int:
    execute_values(
        cur,
        """
        INSERT INTO kaikki_example (word, pos, example, translation, sense, kind, tsv)
        VALUES %s
        """,
        batch,
        template="(%s, %s, %s, %s, %s, %s, to_tsvector('simple', %s))",
        page_size=1000,
    )
    n = len(batch)
    batch.clear()
    return n


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()


if __name__ == "__main__":
    main()

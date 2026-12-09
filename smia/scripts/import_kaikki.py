"""
scripts/import_kaikki.py — one-shot import of the kaikki.org/Wiktionary
Norwegian Bokmål dump into `kaikki_entry` (task 3.6).

One row per dump entry (word+pos), keeping `forms` and `sounds` as-imported
jsonb so `/ipa` and `/tts`'s later kaikki adapters can query the same
table (D-S4) instead of re-parsing the 80MB dump a second and third time.

`forms` is filtered at import time, not query time: any form tagged
`imperative` or `passive` is dropped before it's stored, per the
inflect-api spec's "kaikki candidate excludes imperative/passive forms"
requirement — there's no use for those tags outside `/inflect`, and
dropping them here means every reader downstream only ever sees
paradigm-shape-compatible forms.

`examples` (examples-api task 2.5) is stored raw and unfiltered, every
`senses[].examples[]` entry exactly as the dump has it — kept as-imported
data; no reader uses it since `/examples` was removed.

`senses` (`senses-and-expressions` SE11, tier-2 storage shape) is what
`/definitions` and `/expressions` read: one object per sense, in dump order,

    {glosses, raw_glosses, tags, topics, form_of, examples, derived}

with `form_of` true for a `form-of`/`alt-of` sense (not a sense of its own:
`rett` the verb is "imperative of rette"), and `examples` already REPAIRED
and reduced to `[{nb, en?}]` of type `example` — quotations are dropped
here, once, rather than at every lookup. The repairs are the K3/K4 ones that
used to derive the `kaikki_example` table (swapped fields, inline ` — `
translations, citation and morphology junk, English text).

`derived` (entry level) is the entry's own `derived` list — what the word's
Wiktionary page lists as derived terms — read by `/expressions` (SE12).

Run: python -m scripts.import_kaikki providers/kaikii/kaikki.org-dictionary-NorwegianBokmål.jsonl
"""

from __future__ import annotations

import argparse
import json
import re

from psycopg2.extras import Json, execute_values

from db.session import get_engine

_EXCLUDED_FORM_TAGS = {"imperative", "passive"}

_GENDER_TEMPLATE_RE = re.compile(r"^nb-noun-([mfn])\d*$")


def _gender_for(entry: dict) -> str | None:
    if entry.get("pos") != "noun":
        return None
    word = entry.get("word", "")
    for ht in entry.get("head_templates", []):
        g = ht.get("args", {}).get("g")
        if g in ("m", "f", "n"):
            return g
        m = _GENDER_TEMPLATE_RE.match(ht.get("name", ""))
        if m:
            return m.group(1)
        exp = ht.get("expansion", "")
        m2 = re.match(re.escape(word) + r" ([mfn]) \(", exp)
        if m2:
            return m2.group(1)
    return None


def _filtered_forms(entry: dict) -> list[dict]:
    return [
        f for f in entry.get("forms", [])
        if not (_EXCLUDED_FORM_TAGS & set(f.get("tags", [])))
    ]


def _all_examples(entry: dict) -> list[dict]:
    examples = []
    for sense in entry.get("senses", []):
        examples.extend(sense.get("examples", []))
    return examples


# --- example repairs (K3/K4, moved here from import_kaikki_examples) -------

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
    """`(example text, translation)` after K3/K4, or None when dropped."""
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


def _sense_examples(sense: dict) -> list[dict]:
    """SE11: `example`-type examples only (an untyped one is an example,
    K2), repaired, as `{nb, en?}`. Quotations are dropped."""
    out = []
    for example in sense.get("examples") or ():
        if example.get("type") == "quotation":
            continue
        repaired = repair(example)
        if repaired is None:
            continue
        text, translation = repaired
        item = {"nb": text}
        if translation:
            item["en"] = translation
        if item not in out:
            out.append(item)
    return out


def _words(items) -> list[str]:
    return [d.get("word") for d in items or () if isinstance(d, dict) and d.get("word")]


def _senses(entry: dict) -> list[dict]:
    """SE11's stored sense, one per dump sense, in dump order. Senses with
    neither glosses nor examples are dropped."""
    out = []
    for sense in entry.get("senses", []):
        glosses = [g for g in (sense.get("glosses") or []) if g]
        examples = _sense_examples(sense)
        if not glosses and not examples:
            continue
        tags = sense.get("tags") or []
        out.append({
            "glosses": glosses,
            "raw_glosses": [g for g in (sense.get("raw_glosses") or []) if g],
            "tags": tags,
            "topics": sense.get("topics") or [],
            "form_of": bool(
                sense.get("form_of") or sense.get("alt_of")
                or "form-of" in tags or "alt-of" in tags
            ),
            "examples": examples,
            "derived": _words(sense.get("derived")),
        })
    return out


def _form_of(entry: dict) -> str | None:
    """The word this entry is only a form of. Set only when EVERY sense is
    a form-of/alt-of sense (IF7) — a word that is both a lemma and a form
    of another word keeps its own lemma senses."""
    senses = entry.get("senses") or []
    if not senses:
        return None
    target = None
    for sense in senses:
        link = (sense.get("form_of") or sense.get("alt_of") or [None])[0]
        word = (link or {}).get("word")
        if not word:
            return None
        target = target or word
    return target


def run(jsonl_path: str, batch_size: int = 2000) -> None:
    engine = get_engine()
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE kaikki_entry")

        total = 0
        batch = []
        with open(jsonl_path, encoding="utf-8") as f, conn.cursor() as cur:
            for line in f:
                entry = json.loads(line)
                batch.append((
                    entry.get("word", ""),
                    entry.get("pos", ""),
                    _gender_for(entry),
                    Json(_filtered_forms(entry)),
                    Json(entry.get("sounds", [])),
                    Json(_all_examples(entry)),
                    _form_of(entry),
                    Json(_senses(entry)),
                    Json(_words(entry.get("derived"))),
                ))
                if len(batch) >= batch_size:
                    execute_values(
                        cur,
                        "INSERT INTO kaikki_entry (word, pos, gender, forms, sounds, examples, form_of, senses, derived) VALUES %s",
                        batch,
                    )
                    total += len(batch)
                    batch.clear()
            if batch:
                execute_values(
                    cur,
                    "INSERT INTO kaikki_entry (word, pos, gender, forms, sounds, examples, form_of, senses, derived) VALUES %s",
                    batch,
                )
                total += len(batch)

        conn.commit()
        print(f"kaikki_entry: {total}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl_path", help="path to the kaikki.org Norwegian Bokmål dictionary dump")
    args = parser.parse_args()
    run(args.jsonl_path)


if __name__ == "__main__":
    main()

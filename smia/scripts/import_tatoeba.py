"""
scripts/import_tatoeba.py — one-shot import of Tatoeba's Norwegian Bokmål
sentence export into `corpus_sentence` (examples-api task 2.1), with
`corpus='tatoeba'`.

Reads the bz2 archive directly (no manual unpack) — `id \\t lang \\t text`,
18,898 rows expected. Only deletes its own `corpus='tatoeba'` partition
(not the whole shared table) so a reimport doesn't disturb `leipzig`'s rows.

Two optional companion files are imported alongside it
(smia-provider-unification T1/T2), built by
`scripts/fetch_tatoeba_extras.py`:

  nob_eng_links.tsv.bz2   every linked English version, joined `/` in link
                          order — 14,353 of the 18,898 sentences (75%)
  nob_tags.tsv.bz2        the sentence's tags; `idiom`/`proverb` make it an
                          `expression` candidate, everything else is
                          ignored (T3, including `@needs native check`)

A missing companion file is normal: the sentences import regardless.

Run: python -m scripts.import_tatoeba providers/tatoeba/nob_sentences.tsv.bz2
"""

from __future__ import annotations

import argparse
import bz2
import os
import sys

from db.session import get_engine
from scripts._corpus_import import delete_corpus_partitions, ensure_gin_index, insert_sentences


def _sidecar(path: str) -> dict[str, str]:
    """`{sentence id: value}` from a two-column bz2 TSV, or `{}` when the
    file is not on disk."""
    if not os.path.exists(path):
        print(f"[import_tatoeba] {path} is not on disk — skipping it", file=sys.stderr)
        return {}
    out = {}
    with bz2.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t", 1)
            if len(parts) == 2:
                out[parts[0]] = parts[1]
    return out


def _rows(tsv_bz2_path: str, translations: dict[str, str], tags: dict[str, str]):
    with bz2.open(tsv_bz2_path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            ext_id, _lang, sentence_text = line.split("\t", 2)
            word_count = len(sentence_text.split())
            yield (
                "tatoeba", ext_id, sentence_text, word_count,
                translations.get(ext_id), tags.get(ext_id),
            )


def run(tsv_bz2_path: str) -> None:
    engine = get_engine()
    conn = engine.raw_connection()
    try:
        directory = os.path.dirname(tsv_bz2_path) or "."
        translations = _sidecar(os.path.join(directory, "nob_eng_links.tsv.bz2"))
        tags = _sidecar(os.path.join(directory, "nob_tags.tsv.bz2"))
        delete_corpus_partitions(conn, ["tatoeba"])
        total = insert_sentences(conn, _rows(tsv_bz2_path, translations, tags))
        print(f"corpus_sentence (tatoeba): {total}")
        ensure_gin_index(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tsv_bz2_path", help="path to nob_sentences.tsv.bz2")
    args = parser.parse_args()
    run(args.tsv_bz2_path)


if __name__ == "__main__":
    main()

"""
scripts/import_leipzig_collocations.py — import Leipzig's `co_n` (adjacent
word collocations with a significance score) from the three corpus
archives into `corpus_collocation` (design Z3).

Each archive ships `<corpus>-co_n.txt` as
`<word1 id>\\t<word2 id>\\t<frequency>\\t<significance>` and
`<corpus>-words.txt` as `<id>\\t<word>\\t<frequency>`, so the ids are
resolved against that archive's own word list.

**Cut-offs are the builder's judgment** (the design left them open,
tier-2). A pair must occur at least `MIN_FREQ` times with at least
`MIN_SIGNIFICANCE`: below that the "collocation" is noise, and the three
corpora together hold ~1.45M raw pairs of which the great majority occur
once or twice. Pairs whose either side is not a word (punctuation,
digits) are dropped outright.

The partner filter — which words may stand beside the queried one — lives
in the ADAPTER, not here: it depends on the query (`å stille` is noise,
`stille opp` is the point), and keeping the import query-agnostic means
the rule can change without a re-import.

Run:
  python -m scripts.import_leipzig_collocations \\
    providers/leipzig/nob-no_web_2020_1M.tar.gz \\
    providers/leipzig/nob_news_2013_1M.tar.gz \\
    providers/leipzig/nob_wikipedia_2014_1M.tar.gz
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import tarfile

from psycopg2.extras import execute_values

from db.session import get_engine

MIN_FREQ = 3
MIN_SIGNIFICANCE = 5.0

# The corpus name each archive's rows are filed under, matching
# `scripts/import_leipzig.py`'s own naming.
_CORPUS_FOR_PREFIX = {
    "nob-no_web_2020_1M": "web_2020",
    "nob_news_2013_1M": "news_2013",
    "nob_wikipedia_2014_1M": "wikipedia_2014",
}


def _member(tar: tarfile.TarFile, suffix: str):
    for name in tar.getnames():
        if name.endswith(suffix):
            return tar.extractfile(name)
    return None


def _words(tar: tarfile.TarFile) -> dict[str, str]:
    handle = _member(tar, "-words.txt")
    if handle is None:
        return {}
    out = {}
    for line in io.TextIOWrapper(handle, encoding="utf-8", errors="replace"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 2 and parts[1]:
            out[parts[0]] = parts[1]
    return out


def _is_word(value: str) -> bool:
    return any(char.isalpha() for char in value)


def _rows(path: str):
    prefix = os.path.basename(path).replace(".tar.gz", "")
    corpus = _CORPUS_FOR_PREFIX.get(prefix, prefix)
    with tarfile.open(path) as tar:
        words = _words(tar)
        handle = _member(tar, "-co_n.txt")
        if handle is None:
            return
        for line in io.TextIOWrapper(handle, encoding="utf-8", errors="replace"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 4:
                continue
            first, second, freq, significance = parts[:4]
            try:
                freq_value = int(freq)
                significance_value = float(significance)
            except ValueError:
                continue
            if freq_value < MIN_FREQ or significance_value < MIN_SIGNIFICANCE:
                continue
            word_a, word_b = words.get(first), words.get(second)
            if not word_a or not word_b:
                continue
            if not _is_word(word_a) or not _is_word(word_b):
                continue
            yield corpus, word_a.lower(), word_b.lower(), freq_value, significance_value


def run(*archives: str, batch_size: int = 5000) -> None:
    engine = get_engine()
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE corpus_collocation")
        total = 0
        with conn.cursor() as cur:
            for archive in archives:
                if not os.path.exists(archive):
                    print(f"[collocations] {archive} is not on disk — skipping", file=sys.stderr)
                    continue
                batch = []
                for row in _rows(archive):
                    batch.append(row)
                    if len(batch) >= batch_size:
                        total += _flush(cur, batch)
                if batch:
                    total += _flush(cur, batch)
        conn.commit()
        print(f"corpus_collocation: {total}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _flush(cur, batch) -> int:
    execute_values(
        cur,
        "INSERT INTO corpus_collocation (corpus, word_a, word_b, freq, significance) VALUES %s",
        batch,
        page_size=2000,
    )
    n = len(batch)
    batch.clear()
    return n


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="+")
    args = parser.parse_args()
    run(*args.archives)


if __name__ == "__main__":
    main()

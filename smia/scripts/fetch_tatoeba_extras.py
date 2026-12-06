"""
scripts/fetch_tatoeba_extras.py — build the two trimmed Tatoeba provider
files `import_tatoeba` reads alongside `nob_sentences.tsv.bz2`
(smia-provider-unification T1/T2):

  providers/tatoeba/nob_eng_links.tsv.bz2   `<nob id>\\t<english>/<english>…`
  providers/tatoeba/nob_tags.tsv.bz2        `<nob id>\\t<tag>,<tag>…`

Tatoeba publishes the links, the English sentences and the tags as three
separate exports, and the English one is 25 MB of sentences in every
language pair. Only the ~14k English sentences actually linked to a
Norwegian one are of any use here, so this script joins them once and
writes the small result into `providers/`, which IS tracked in git — the
same convention every other provider dump follows.

Run (needs network; the result is committed, so this is a one-off):
  python -m scripts.fetch_tatoeba_extras
"""

from __future__ import annotations

import argparse
import bz2
import io
import os

import requests

_BASE = "https://downloads.tatoeba.org/exports/per_language"
_LINKS_URL = f"{_BASE}/nob/nob-eng_links.tsv.bz2"
_TAGS_URL = f"{_BASE}/nob/nob_tags.tsv.bz2"
_ENG_URL = f"{_BASE}/eng/eng_sentences.tsv.bz2"

LINKS_PATH = "providers/tatoeba/nob_eng_links.tsv.bz2"
TAGS_PATH = "providers/tatoeba/nob_tags.tsv.bz2"


def _download(url: str) -> bytes:
    resp = requests.get(url, timeout=300)
    resp.raise_for_status()
    return resp.content


def _lines(raw: bytes):
    with bz2.open(io.BytesIO(raw), "rt", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line:
                yield line


def run(out_dir: str = "providers/tatoeba") -> None:
    os.makedirs(out_dir, exist_ok=True)

    links: dict[str, list[str]] = {}
    wanted: set[str] = set()
    for line in _lines(_download(_LINKS_URL)):
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        nob_id, eng_id = parts[0], parts[1]
        links.setdefault(nob_id, []).append(eng_id)
        wanted.add(eng_id)

    english: dict[str, str] = {}
    for line in _lines(_download(_ENG_URL)):
        parts = line.split("\t", 2)
        if len(parts) == 3 and parts[0] in wanted:
            english[parts[0]] = parts[2]

    with bz2.open(os.path.join(out_dir, "nob_eng_links.tsv.bz2"), "wt", encoding="utf-8") as out:
        for nob_id, eng_ids in links.items():
            # T1: every linked English version, joined `/` IN LINK ORDER.
            texts = [english[e] for e in eng_ids if e in english]
            if texts:
                out.write(f"{nob_id}\t{'/'.join(texts)}\n")

    tags: dict[str, list[str]] = {}
    for line in _lines(_download(_TAGS_URL)):
        parts = line.split("\t", 1)
        if len(parts) == 2:
            tags.setdefault(parts[0], []).append(parts[1])
    with bz2.open(os.path.join(out_dir, "nob_tags.tsv.bz2"), "wt", encoding="utf-8") as out:
        for nob_id, values in tags.items():
            out.write(f"{nob_id}\t{','.join(values)}\n")

    print(f"linked English sentences: {len(english)}; tagged sentences: {len(tags)}")


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()


if __name__ == "__main__":
    main()

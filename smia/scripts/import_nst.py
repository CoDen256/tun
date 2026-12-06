"""
scripts/import_nst.py — the NST pronunciation lexicon import (design P5).

Three standard-register sources and five dialect lexica:

  nst_lexicon (dialect `standard`)
    * `original_nst_lexicon_nofabet.csv`   source `main`
    * `newwords_2022.csv` + its `alt_transcription_*` columns
                                           source `newwords`
    * `nor030224NST_utf8.pron`'s alternative column (~211k rows, mostly
      un-retroflexed r+C)                  source `alt`

  nst_dialect (the five dialect areas)
    * `<area>_spoken_pronunciation_lexicon.csv` — **spoken only**. The
      written register means "reading bokmål aloud in that region"; it
      differs from standard in 3.7-5.2% of rows (east/central/north) and
      mostly in un-retroflexed r elsewhere, which the `.pron` alternatives
      already carry (P1).

Every row keeps its `pos` and `feats`: they decide the toneme of a
homograph (`lyse`, `tømmer`, `kokken`) and the `/ipa` candidate's `pos`
list is read off them (P5.1).

IPA is computed at import, never at query time. The standard lexicon's
NOFABET goes through the ported conversion table PLUS the derived
consonant length (P5.5); the dialect lexica ship a precomputed
`ipa_transcription`, which the same length derivation is applied to from
their own `nofabet_transcription` column.

**The standard import does not require the dialect zip** (P5.4, fixing
P63's trap): `nb_uttale_leksika.zip` is 165 MB and gitignored, so a
missing file skips only the dialect half, with a warning.

Run:
  python -m scripts.import_nst \\
    providers/nbno/nb_uttale_tillegg.zip \\
    [providers/nbno/nb_uttale_leksika.zip]
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import sys
import zipfile

from adapters._nofabet_conversion import convert_nofabet_with_length, convert_sampa
from db.session import get_engine

# filename prefix -> dialect area, per NB_Uttale_Work_on_Dialects.pdf
_DIALECT_AREAS = {
    "e": "eastern",
    "sw": "southwestern",
    "w": "western",
    "t": "central",
    "n": "northern",
}

# Columns of the `.pron` file, which is `;`-separated and has 51 of them.
# Verified against the real file: 0 wordform, 1 pos, 2 feats, 11 the main
# X-SAMPA transcription, 27 the alternative one (empty on most rows).
_PRON_WORDFORM = 0
_PRON_POS = 1
_PRON_FEATS = 2
_PRON_MAIN = 11
_PRON_ALT = 27

csv.field_size_limit(10_000_000)


def _csv_rows(zf: zipfile.ZipFile, member: str):
    with zf.open(member) as f:
        text = io.TextIOWrapper(f, encoding="utf-8", newline="")
        reader = csv.reader(text)
        header = next(reader)
        for row in reader:
            if row:
                yield dict(zip(header, row))


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def _copy(conn, table: str, columns: list[str], row_tuples) -> int:
    buf = io.StringIO()
    n = 0
    for values in row_tuples:
        buf.write("\t".join(_escape(v) for v in values))
        buf.write("\n")
        n += 1
    buf.seek(0)
    with conn.cursor() as cur:
        cur.copy_expert(f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT text)", buf)
    return n


_LEXICON_COLUMNS = ["wordform", "nofabet", "ipa", "pos", "feats", "source"]


def _import_main_lexicon(conn, zf: zipfile.ZipFile) -> int:
    def rows():
        for r in _csv_rows(zf, "nb_uttale_tillegg/original_nst_lexicon_nofabet.csv"):
            nofabet = r["nofabet"]
            try:
                ipa = convert_nofabet_with_length(nofabet, r["wordform"])
            except Exception:
                continue
            yield (r["wordform"], nofabet, ipa, r.get("pos") or "", r.get("feats") or "", "main")

    return _copy(conn, "nst_lexicon", _LEXICON_COLUMNS, rows())


def _import_newwords(conn, zf: zipfile.ZipFile) -> int:
    def rows():
        for r in _csv_rows(zf, "nb_uttale_tillegg/newwords_2022.csv"):
            word = r.get("token") or ""
            if not word:
                continue
            transcriptions = [r.get("transcription") or ""]
            transcriptions += [
                r.get(f"alt_transcription_{n}") or "" for n in (1, 2, 3)
            ]
            seen = set()
            for nofabet in transcriptions:
                nofabet = nofabet.strip()
                if not nofabet or nofabet in seen:
                    continue
                seen.add(nofabet)
                try:
                    ipa = convert_nofabet_with_length(nofabet, word)
                except Exception:
                    continue
                yield (word, nofabet, ipa, r.get("pos") or "", r.get("morphology") or "", "newwords")

    return _copy(conn, "nst_lexicon", _LEXICON_COLUMNS, rows())


def _import_pron_alternatives(conn, zf: zipfile.ZipFile) -> int:
    """The `.pron` file's alternative column. It is X-SAMPA, not NOFABET,
    so it converts through `convert_sampa`; a row whose alternative is
    empty, unparsable or identical to the main transcription adds
    nothing."""

    def rows():
        with zf.open("nb_uttale_tillegg/nor030224NST_utf8.pron") as f:
            stream = io.TextIOWrapper(f, encoding="utf-8", newline="")
            for line in stream:
                parts = line.rstrip("\n").split(";")
                if len(parts) <= _PRON_ALT:
                    continue
                alternative = parts[_PRON_ALT].strip()
                if not alternative or alternative == parts[_PRON_MAIN].strip():
                    continue
                ipa = convert_sampa(alternative)
                if not ipa:
                    continue
                yield (
                    parts[_PRON_WORDFORM],
                    "",  # the alternative is given as SAMPA only
                    ipa,
                    parts[_PRON_POS],
                    parts[_PRON_FEATS],
                    "alt",
                )

    return _copy(conn, "nst_lexicon", _LEXICON_COLUMNS, rows())


def _import_dialects(conn, leksika_zip: str) -> int:
    total = 0
    with zipfile.ZipFile(leksika_zip) as zf:
        members = [m for m in zf.namelist() if m.endswith("_spoken_pronunciation_lexicon.csv")]
        for member in members:
            name = member.rsplit("/", 1)[-1]
            area = _DIALECT_AREAS[name.split("_", 1)[0]]

            def rows(member=member, area=area):
                for r in _csv_rows(zf, member):
                    nofabet = r.get("nofabet_transcription") or ""
                    ipa = r.get("ipa_transcription") or ""
                    if nofabet:
                        try:
                            ipa = convert_nofabet_with_length(nofabet, r["wordform"])
                        except Exception:
                            pass
                    if not ipa:
                        continue
                    yield (
                        r["wordform"], area, "spoken", ipa,
                        r.get("pos") or "", r.get("feats") or "",
                    )

            total += _copy(
                conn, "nst_dialect",
                ["wordform", "dialect_area", "register", "ipa", "pos", "feats"],
                rows(),
            )
    return total


def run(tillegg_zip: str, leksika_zip: str | None = None) -> None:
    engine = get_engine()
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE nst_lexicon, nst_dialect")

        with zipfile.ZipFile(tillegg_zip) as zf:
            total = _import_main_lexicon(conn, zf)
            print(f"nst_lexicon main: {total}")
            newwords = _import_newwords(conn, zf)
            print(f"nst_lexicon newwords: {newwords}")
            alternatives = _import_pron_alternatives(conn, zf)
            print(f"nst_lexicon alternatives: {alternatives}")

        if leksika_zip and os.path.exists(leksika_zip):
            print(f"nst_dialect: {_import_dialects(conn, leksika_zip)}")
        else:
            # P5.4 / P63: the dialect zip is 165 MB and gitignored, so it
            # is normal for it to be absent. Only the dialect half is
            # skipped — the standard lexicon is imported either way.
            print(
                f"nst_dialect: skipped — {leksika_zip or 'the dialect lexica zip'} is not on disk",
                file=sys.stderr,
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tillegg_zip")
    parser.add_argument("leksika_zip", nargs="?", default=None)
    args = parser.parse_args()
    run(args.tillegg_zip, args.leksika_zip)


if __name__ == "__main__":
    main()

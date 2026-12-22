"""
paths.py — where kvern keeps the three stores of design K2.

ONE PLACE, because two of the three are shared between two processes:
kvern-crawler writes all of them and kvern-backend reads all of them, over
the same `kvern_data` volume. A path spelled twice is a path that can drift
between the writer and the reader, and the symptom would be an empty search
on a full disk.

  originals/<programme>.vtt.gz   the subtitle file EXACTLY as NRK served it,
                                 gzipped and never touched again (spec
                                 "Originals are kept unchanged").
  tracks/<programme>.json.gz     the raw track list it was chosen from, so
                                 K9's translation rule can be re-derived
                                 without asking NRK again.
  index/                         the Tantivy index. DISPOSABLE: one command
                                 rebuilds it from the two above plus the
                                 database.
  index.new/                     a rebuild in progress. Swapped in only when
                                 it is complete, so the old index keeps
                                 answering throughout (spec "The search index
                                 can be rebuilt offline").
  archive/                       the yearly archives (K14). Configurable, so
                                 they can be written straight onto another
                                 mount without a code change.
"""

from __future__ import annotations

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("KVERN_DATA_DIR", "/data"))

ORIGINALS_DIR = DATA_DIR / "originals"
TRACKS_DIR = DATA_DIR / "tracks"
INDEX_DIR = DATA_DIR / "index"
INDEX_BUILD_DIR = DATA_DIR / "index.new"

# Not derived from DATA_DIR at import time by accident: this is the one path an
# operator is expected to point somewhere else (design "Risks", last bullet).
ARCHIVE_DIR = Path(os.environ.get("KVERN_ARCHIVE_DIR", str(DATA_DIR / "archive")))

ORDBANK_DIR = Path(os.environ.get("KVERN_ORDBANK_DIR", "/providers/nbno"))


def original_path(programme_id: str) -> Path:
    return ORIGINALS_DIR / f"{_safe(programme_id)}.vtt.gz"


def tracks_path(programme_id: str) -> Path:
    return TRACKS_DIR / f"{_safe(programme_id)}.json.gz"


def _safe(programme_id: str) -> str:
    """NRK's ids are alphanumeric, but they arrive over the network and land
    in a filename, so they are constrained here rather than trusted. An id
    that is not what NRK's ids look like is a shape error, which the client
    reports as a failure for that programme instead of writing outside the
    volume."""
    cleaned = "".join(ch for ch in programme_id if ch.isalnum() or ch in "-_.")
    if not cleaned or cleaned != programme_id or cleaned.startswith("."):
        raise ValueError(f"unusable NRK programme id {programme_id!r}")
    return cleaned


def ensure_dirs() -> None:
    for d in (ORIGINALS_DIR, TRACKS_DIR, ARCHIVE_DIR):
        d.mkdir(parents=True, exist_ok=True)

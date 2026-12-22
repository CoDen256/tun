"""
subs/store.py — the original copy (design K2, spec "Originals are kept
unchanged").

EVERY SUBTITLE FILE IS KEPT EXACTLY AS NRK SERVED IT, gzipped and never
rewritten. Everything else about a programme's text — its lines, its written
standard, whether it is a translation — is DERIVED from this file, so a
changed rule costs a recompute and not a second crawl of 200,000 programmes.

Gzip, not the database: an estimated 1–2 GB of text that would otherwise be
committed into the git backup again and again (K14). The yearly archives are
what protect these files, and they can be rebuilt from them.

WRITING IS ATOMIC. A crash mid-write must leave either the previous file or
none, never a truncated one that would parse into half a transcript and look
like a programme with fewer lines than it has.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from paths import original_path, tracks_path
from subs.vtt import Cue, parse_vtt


def store_original(programme_id: str, data: bytes) -> str:
    """Write the file as served and return its sha256."""
    path = original_path(programme_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wb", compresslevel=6) as fh:
        fh.write(data)
    os.replace(tmp, path)
    return hashlib.sha256(data).hexdigest()


def read_original(programme_id: str) -> bytes | None:
    path = original_path(programme_id)
    if not path.is_file():
        return None
    with gzip.open(path, "rb") as fh:
        return fh.read()


def store_tracks(programme_id: str, raw: dict) -> None:
    """The track list the chosen track came from. K9's rule reads it, and
    reads it again whenever the rule changes."""
    path = tracks_path(programme_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False)
    os.replace(tmp, path)


def read_tracks(programme_id: str) -> dict | None:
    path = tracks_path(programme_id)
    if not path.is_file():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        try:
            return json.load(fh)
        except ValueError:
            return None


def forget(programme_id: str) -> None:
    for path in (original_path(programme_id), tracks_path(programme_id)):
        try:
            path.unlink()
        except FileNotFoundError:
            pass


#: The transcript drawer opens the same episode repeatedly (arrow keys move
#: the selection within one programme), and a 45-minute episode is a few
#: hundred cues. Caching the PARSED form, keyed by the file's hash, keeps the
#: drawer instant without ever serving a stale transcript: a replaced file
#: has a different hash and therefore a different key.
@lru_cache(maxsize=64)
def _parsed(programme_id: str, sha256: str | None):
    data = read_original(programme_id)
    if data is None:
        return ()
    try:
        return tuple(parse_vtt(data.decode("utf-8", "replace")))
    except Exception:  # noqa: BLE001 — a bad stored file is a missing transcript
        return ()


def lines(programme) -> list[Cue]:
    if not programme.line_count:
        return []
    return list(_parsed(programme.id, programme.subtitle_sha256))


def sample_line(programme) -> str | None:
    """The one line the show page prints beside an episode. The mockup takes
    a line from the middle of a long episode (`lines[c>12?6:0]`) rather than
    the first, which is usually a title card or a greeting."""
    cues = lines(programme)
    if not cues:
        return None
    return cues[6 if len(cues) > 12 else 0].text

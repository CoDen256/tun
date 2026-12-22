"""
search/index_store.py — opening the index, from either side.

TWO PROCESSES, ONE DIRECTORY (design K1/K3). kvern-crawler holds the writer;
kvern-backend holds a reader. Tantivy enforces the single writer with a
directory lock, so "only the crawler writes" is a property of the library
rather than a rule someone has to remember.

THE REBUILD SWAP (spec "The search index can be rebuilt offline"): the new
index is built in `index.new` and only then moved into place, so the old one
answers every query until the moment the new one is complete. A reader cannot
notice a directory being renamed underneath its open file handles — it would
go on serving the index it opened, for ever — so the swap also writes a
GENERATION FILE, and the reader re-opens when that changes. Without it the
"results are identical before and after a rebuild" test would pass while the
running backend answered from an index that no longer exists on disk.
"""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path

import tantivy

from . import schema as S

GENERATION_FILE = ".kvern-generation"

#: Tantivy's own floor is 15 MB per writer thread. This is well above it
#: because the SAME writer serves both shapes of work: the crawler's commit
#: per programme (a few hundred lines) and `scripts/rebuild_index.py`'s
#: commit per fifty, over the whole corpus. The arena is what a commit
#: flushes, so sizing it for the rebuild is what keeps that from being a
#: flush every few thousand documents.
WRITER_HEAP = 50_000_000


def _generation(path: Path) -> dict | None:
    try:
        return json.loads((path / GENERATION_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_generation(path: Path, generation: int | None = None) -> dict:
    marker = _generation(path) or {}
    payload = {
        "version": S.INDEX_VERSION,
        "generation": generation if generation is not None else int(marker.get("generation", 0)) + 1,
        "written_at": int(time.time()),
    }
    path.mkdir(parents=True, exist_ok=True)
    tmp = path / (GENERATION_FILE + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp, path / GENERATION_FILE)
    return payload


class IndexWriter:
    """The crawler's half. One per process, held open for its lifetime."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.index = tantivy.Index(S.build_schema(), path=str(self.path))
        S.register(self.index)
        self.writer = self.index.writer(heap_size=WRITER_HEAP)
        if _generation(self.path) is None:
            write_generation(self.path, generation=1)

    def replace_programme(self, prog: str, docs) -> int:
        """Delete this programme's lines and add the ones given, in ONE
        commit (K4). Not two steps: a crash between them would leave a
        programme searchable twice or not at all, and the index has no
        transaction to roll back."""
        self.writer.delete_documents_by_term(S.PROG, prog)
        added_at = int(time.time())
        n = 0
        for doc in docs:
            self.writer.add_document(S.to_document(doc, added_at))
            n += 1
        return n

    def remove_programme(self, prog: str) -> None:
        self.writer.delete_documents_by_term(S.PROG, prog)

    def commit(self) -> None:
        self.writer.commit()
        self.index.reload()

    def close(self) -> None:
        try:
            self.writer.wait_merging_threads()
        except Exception:  # noqa: BLE001 — closing must not mask the real error
            pass


class SearchIndex:
    """The backend's half: read-only, and honest about not existing yet.

    `None` from `searcher()` is a REAL state the pages handle — "Nothing to
    search yet" before the first crawl (design, "States the mockup does not
    show") — not an error to raise at a request that could have said so in
    one line.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._index = None
        self._generation = None
        self._lock = threading.Lock()

    def _open_locked(self) -> None:
        marker = _generation(self.path)
        if marker is None or not tantivy.Index.exists(str(self.path)):
            self._index = None
            self._generation = None
            return
        if marker.get("version") != S.INDEX_VERSION:
            # Loud, and not a silent half-answer: an index written by an
            # older field set cannot answer today's filters, and pretending
            # otherwise returns wrong results rather than no results.
            raise RuntimeError(
                f"the search index at {self.path} was written for version "
                f"{marker.get('version')}, this build needs {S.INDEX_VERSION} "
                "— run `python -m scripts.rebuild_index`"
            )
        if self._index is None or self._generation != marker.get("generation"):
            self._index = tantivy.Index.open(str(self.path))
            S.register(self._index)
            self._generation = marker.get("generation")
        self._index.reload()

    def searcher(self):
        with self._lock:
            self._open_locked()
            if self._index is None:
                return None
            return self._index.searcher()

    def schema(self):
        with self._lock:
            self._open_locked()
            return None if self._index is None else self._index.schema

    def ready(self) -> bool:
        try:
            return self.searcher() is not None
        except RuntimeError:
            return False

    def num_docs(self) -> int:
        s = self.searcher()
        return 0 if s is None else s.num_docs


def swap_in(build_path: Path, live_path: Path) -> None:
    """Move a finished rebuild into place and bump the generation.

    `os.replace` on a directory only works when the target does not exist, so
    the old index is moved aside first and removed afterwards — in that
    order, so a crash at any point leaves either the old index or the new one
    in place, never neither.
    """
    build_path, live_path = Path(build_path), Path(live_path)
    marker = _generation(live_path) or {}
    retired = live_path.with_name(live_path.name + ".old")
    shutil.rmtree(retired, ignore_errors=True)
    if live_path.exists():
        os.replace(live_path, retired)
    os.replace(build_path, live_path)
    write_generation(live_path, generation=int(marker.get("generation", 0)) + 1)
    shutil.rmtree(retired, ignore_errors=True)

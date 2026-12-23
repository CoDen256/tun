"""
archive/bundle.py — every yearly archive as one download (design K14).

The archives sit on the server's own disk, so they do not survive losing it.
This is the operator's off-host copy: one `.tar`, saved from the browser.

STREAMED, NEVER WRITTEN TO DISK. The bundle is as large as all the archives
together, and a temporary copy would need that much free space again. It is a
plain `.tar` because its members are already compressed.

THE LENGTH IS KNOWN BEFORE THE FIRST BYTE, and sent. Without it a connection
lost half way looks to the browser like a finished download, and the operator
would keep a truncated backup without being told.

A BACKUP RUNNING MEANWHILE CANNOT MIX INTO IT. Every file is opened before
anything is sent, and `write_year` replaces files whole (`os.replace`), so an
open file keeps the content it had.
"""

from __future__ import annotations

import os
import tarfile
from datetime import datetime, timezone
from typing import Iterator

from archive import yearly

#: The folder inside the bundle, so unpacking makes one tidy directory that
#: `scripts.restore_archives --dir` can be pointed at.
FOLDER = "kvern-archive"

CHUNK = 1024 * 1024


class Bundle:
    def __init__(self, directory=None):
        self._members = []
        newest = 0.0
        try:
            for path in yearly.existing(directory):
                handle = open(path, "rb")
                stat = os.fstat(handle.fileno())
                info = tarfile.TarInfo(f"{FOLDER}/{path.name}")
                info.size, info.mtime, info.mode = stat.st_size, int(stat.st_mtime), 0o644
                self._members.append((info.tobuf(tarfile.GNU_FORMAT), stat.st_size, handle))
                newest = max(newest, stat.st_mtime)
        except BaseException:
            self.close()
            raise
        day = datetime.fromtimestamp(newest, timezone.utc).astimezone()
        self.filename = f"kvern-archive-{day:%Y-%m-%d}.tar"
        self.size = sum(len(head) + size + _padding(size) for head, size, _ in self._members)
        self.size += len(_END)

    def __len__(self) -> int:
        return len(self._members)

    def __iter__(self) -> Iterator[bytes]:
        try:
            for head, size, handle in self._members:
                yield head
                left = size
                while left:
                    data = handle.read(min(CHUNK, left))
                    if not data:
                        # Fewer bytes than promised: the browser reports a
                        # failed download, which is what this is.
                        raise OSError("an archive became shorter while it was being sent")
                    left -= len(data)
                    yield data
                yield b"\0" * _padding(size)
            yield _END
        finally:
            self.close()

    def close(self) -> None:
        for _, _, handle in self._members:
            handle.close()


def _padding(size: int) -> int:
    return -size % tarfile.BLOCKSIZE


_END = b"\0" * (2 * tarfile.BLOCKSIZE)

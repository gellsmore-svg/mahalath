"""An exclusive advisory lock on an open file, on POSIX and on Windows.

The lexicon directory needs one writer at a time. ``fcntl`` does not exist on
Windows and ``msvcrt`` does not exist elsewhere, so importing either at module
level would stop the lexicon from opening on the other platform.
"""

from __future__ import annotations

import time
from typing import IO

try:
    import fcntl
except ImportError:  # pragma: no cover - exercised through the msvcrt test double
    fcntl = None

_RETRY_SECONDS = 0.05


def lock_exclusive(handle: IO) -> None:
    """Block until this process holds the lock."""
    if fcntl is not None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        return
    import msvcrt

    # LK_LOCK gives up after ten attempts. A writer may hold the file longer.
    while True:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            time.sleep(_RETRY_SECONDS)


def unlock(handle: IO) -> None:
    if fcntl is not None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        return
    import msvcrt

    handle.seek(0)
    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

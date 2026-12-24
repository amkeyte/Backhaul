"""File-safety helpers: guard against overwriting content the caller didn't mean to touch.

Covers things like: refusing to create a file that already exists unless forced, atomic
write-then-rename, and confirming a target path is inside the expected content root before
writing (protects against a bad config pointing scripts at the wrong folder).
"""

from __future__ import annotations

import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Iterator

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class UnsafeWriteError(Exception):
    """Raised when a write would clobber an existing file or escape the expected root."""


class BusyError(Exception):
    """Raised when another process holds a lock file for longer than the caller will wait."""


def _try_lock(f: IO[bytes]) -> bool:
    try:
        if os.name == "nt":
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(f: IO[bytes]) -> None:
    if os.name == "nt":
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(f, fcntl.LOCK_UN)


@contextmanager
def exclusive(lock_path: str | Path, *, timeout: float = 30.0) -> Iterator[None]:
    """Hold `lock_path` for the length of the block, so processes that take the same path run the
    block one after the other. Waits up to `timeout` seconds, then raises BusyError.

    The operating system drops the lock when its process ends, however it ends, so a crash can't
    leave it stuck. The empty file stays: deleting it would let one process hold the old file
    while another holds a new one.
    """
    p = Path(lock_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    with open(p, "a+b") as f:
        while not _try_lock(f):
            if time.monotonic() >= deadline:
                raise BusyError(f"another command has held {p} for {timeout:g} seconds, try again")
            time.sleep(0.05)
        try:
            yield
        finally:
            _unlock(f)


def safe_write(path: str | Path, content: str, *, overwrite: bool = False) -> None:
    """Write content to path, refusing to overwrite an existing file unless overwrite=True.

    Writes atomically (write to a sibling temp file, then rename) so a crash mid-write never
    leaves a half-written file behind.
    """
    p = Path(path)
    if p.exists() and not overwrite:
        raise UnsafeWriteError(f"{p}: already exists (pass overwrite=True to replace it)")

    p.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(dir=p.parent, prefix=f".{p.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        os.replace(tmp_name, p)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def assert_within_root(path: str | Path, root: str | Path) -> None:
    """Raise UnsafeWriteError if path is not inside root.

    Resolves both paths first (symlinks, `..`, relative segments) so this can't be fooled by
    a path that only looks contained before normalization. Doesn't require either path to
    exist on disk.
    """
    resolved_path = Path(path).resolve()
    resolved_root = Path(root).resolve()
    if resolved_root != resolved_path and resolved_root not in resolved_path.parents:
        raise UnsafeWriteError(f"{resolved_path} is not inside expected root {resolved_root}")

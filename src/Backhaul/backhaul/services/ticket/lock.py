"""Ticket locks: keep two sessions from writing the same ticket.

Two separate things:

- The write lock (`writing`) is held by a `bht` command while it reads, changes and writes, so
  two commands run one after the other. Nobody sees it; it lasts well under a second.
- A ticket's own lock is a tag in its frontmatter (`locked_by`, `locked_at`), set by `bht lock`
  and taken off by `bht unlock`. It covers the minutes a session spends editing a ticket by hand.
  `bht` refuses to change a ticket somebody else holds. It can't stop an editor, so a session that
  edits the file directly has to look at the tag first.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, ContextManager

from backhaul.foundation import filesafety

#: In the tickets folder, which every session of a project shares.
WRITE_LOCK = ".bht.lock"


class TicketLockedError(ValueError):
    """Raised when a ticket is locked and the caller doesn't hold the lock."""


def writing(tickets_root: str | Path) -> ContextManager[None]:
    """Hold the project's write lock for the block. Not reentrant: take it once per command."""
    return filesafety.exclusive(Path(tickets_root) / WRITE_LOCK)


def describe(frontmatter: dict[str, Any]) -> str:
    """`Jeff since 2026-12-23 22:15`, or "" for a ticket nobody holds."""
    holder = frontmatter.get("locked_by")
    if not holder:
        return ""
    since = frontmatter.get("locked_at")
    return f"{holder} since {since}" if since else str(holder)


def check(frontmatter: dict[str, Any], by: str | None) -> None:
    """Raise TicketLockedError unless the ticket is free or `by` holds it."""
    holder = frontmatter.get("locked_by")
    if holder and str(holder).casefold() != (by or "").strip().casefold():
        raise TicketLockedError(
            f"locked by {describe(frontmatter)}. Leave it alone until it is unlocked "
            f"(if you took that lock yourself, add --by \"{holder}\")"
        )


def tag(by: str, *, now: datetime | None = None) -> dict[str, str]:
    """The frontmatter fields of a lock held by `by`."""
    by = by.strip()
    if not by:
        raise ValueError("a lock needs the name of whoever holds it")
    return {"locked_by": by, "locked_at": f"{now or datetime.now():%Y-%m-%d %H:%M}"}


def take(frontmatter: dict[str, Any], by: str, *, now: datetime | None = None) -> None:
    """Lock the ticket for `by`. Refuses a ticket that is already locked, by the same name too:
    two sessions can run under one persona, and the second must not think it got the lock."""
    if frontmatter.get("locked_by"):
        raise TicketLockedError(f"already locked by {describe(frontmatter)}")
    frontmatter.update(tag(by, now=now))


def release(frontmatter: dict[str, Any]) -> None:
    frontmatter.pop("locked_by", None)
    frontmatter.pop("locked_at", None)

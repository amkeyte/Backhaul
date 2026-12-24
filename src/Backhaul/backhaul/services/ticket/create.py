"""Ticket creation (replacement for new_ticket.py): mint an identity, render the body from
ticket.md.tmpl, write the frontmatter + body, and register the client's UID on first use.

Frontmatter is built directly from TicketFrontmatter (not templated as raw YAML text) so
title/context strings with colons, quotes, etc. can't corrupt the YAML block — templating.py
only renders the body, which foundation.frontmatter then wraps with a proper YAML dump.
"""

from __future__ import annotations

import re
from dataclasses import asdict
from datetime import date
from pathlib import Path

from backhaul.foundation import filesafety, frontmatter as _frontmatter
from backhaul.foundation import identity, slugify, templating

from . import lock as _lock
from . import registry
from .schema import OPEN_STATES, TicketFrontmatter

_TEMPLATE_PATH = Path(__file__).parent / "templates" / "ticket.md.tmpl"
_ID_PREFIX_RE = re.compile(r"^([A-Za-z0-9]+)_(\d+)")


def _existing_numbers(tickets_root: Path, uid: str) -> list[int]:
    numbers = []
    for path in tickets_root.glob(f"{uid}_*.md"):
        match = _ID_PREFIX_RE.match(path.name)
        if match and match.group(1) == uid:
            numbers.append(int(match.group(2)))
    return numbers


class DuplicateTicketError(ValueError):
    """Raised when the client already has an unfinished ticket with the same title."""


def _refuse_same_title(tickets_root: Path, uid: str, title: str) -> None:
    """Two sessions filing the same thing, or one repeating a command it thought had failed."""
    wanted = title.strip().casefold()
    for path in tickets_root.glob(f"{uid}_*.md"):
        try:
            fm = _frontmatter.parse(path).frontmatter
        except _frontmatter.FrontmatterError:
            continue
        if fm.get("status") in OPEN_STATES and str(fm.get("title", "")).strip().casefold() == wanted:
            raise DuplicateTicketError(
                f"{path.name} is unfinished and has the same title. Use that ticket, or pick another title"
            )


def create_ticket(
    *,
    tickets_root: str | Path,
    registry_path: str | Path,
    client: str,
    title: str,
    uid: str | None = None,
    slug: str | None = None,
    context: str | None = None,
    priority: str = "normal",
    today: date | None = None,
    lock_by: str | None = None,
) -> Path:
    """Create a new ticket file under tickets_root and return its path.

    If uid isn't given, it's looked up in the client-uids.md registry by client name, or
    auto-suggested and registered if this is the first ticket for that client. `slug` lets the
    filename carry a short, easy-to-reference code (e.g. "alma") instead of the full title
    slugified — defaults to slugify(title) when omitted. Either way the value is run through
    slugify() (idempotent on an already-clean code), so a hand-typed slug can't smuggle spaces
    or odd casing into the filename. Refuses to overwrite an existing file
    (foundation.filesafety.safe_write's default behavior), and refuses a title that an unfinished
    ticket of the same client already has. `lock_by` creates it already locked by that name.

    The number is only safe if nobody else picks one at the same time: call this inside
    lock.writing(tickets_root).
    """
    tickets_root = Path(tickets_root)
    tickets_root.mkdir(parents=True, exist_ok=True)

    if uid is None:
        uid = registry.find_uid(registry_path, client) or registry.suggest_uid(client)
    _refuse_same_title(tickets_root, uid, title)
    registry.register_uid(registry_path, uid, client)

    number = identity.next_number(uid, _existing_numbers(tickets_root, uid))
    ident = identity.NumberedIdentity(uid=uid, number=number)
    slug = slugify.slugify(slug) if slug else slugify.slugify(title)
    filename = f"{ident}_{slug}.md" if slug else f"{ident}.md"
    ticket_path = tickets_root / filename

    ticket_date = (today or date.today()).isoformat()
    ticket = TicketFrontmatter(
        uid=uid,
        number=number,
        client=client,
        status="open",
        title=title,
        context=context,
        priority=priority,
        opened=ticket_date,
    )

    body = templating.render_template(
        _TEMPLATE_PATH,
        {
            "ID": ticket.id,
            "UID": ticket.uid,
            "NUMBER": ticket.number,
            "CLIENT": ticket.client,
            "TITLE": ticket.title,
            "STATUS": ticket.status,
            "PRIORITY": ticket.priority,
            "CONTEXT": ticket.context or "",
            "DATE": ticket_date,
        },
    )

    fm = {k: v for k, v in asdict(ticket).items()}
    _lock.release(fm)  # the fields are only there while the ticket is locked
    if lock_by:
        fm.update(_lock.tag(lock_by))
    # Field order in the file: id first (human-scannable), then the rest as declared.
    fm = {"id": fm.pop("id"), **fm}

    content = _frontmatter.serialize(_frontmatter.ParsedDoc(frontmatter=fm, body=body))
    filesafety.safe_write(ticket_path, content, overwrite=False)
    return ticket_path

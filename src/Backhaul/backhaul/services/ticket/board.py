"""Renders the ticket board (replacement for build_board.py): uses
foundation.rollup.collect() to gather open/closed tickets per client, then renders its own
markdown table — this rendering step is intentionally not shared with services/wiki/index.py.
"""

from __future__ import annotations

import os
from pathlib import Path

from backhaul.foundation import clients as _clients
from backhaul.foundation import (
    filesafety,
    filterpage,
    frontmatter as _frontmatter,
    handler_uri,
    header,
    markers,
    rollup,
)

from .schema import OPEN_STATES, validate

_COLUMNS = ("Ticket", "Client", "Pri", "Title", "Context", "Edit")

# Must match the SCHEME constants in modules/handlers/editmd and modules/handlers/openfolder.
# Kept as plain strings here (rather than importing those modules) so services/ticket only
# depends on foundation, not on modules — see migration/ARCHITECTURE.md.
_EDIT_SCHEME = "editmd"
_FOLDER_SCHEME = "openfolder"


def _relpath(target: str | Path, start: str | Path) -> str:
    """Relative path from directory `start` to `target`, POSIX-style separators so the
    markdown link renders the same whether generated on Windows or on Linux."""
    return os.path.relpath(Path(target).resolve(), Path(start).resolve()).replace(os.sep, "/")


def _title(title: str, locked_by: str | None) -> str:
    """The title cell. A lock shows in front, where each role already looks for its own name."""
    return f"[Locked: {locked_by}] {title}" if locked_by else title


def _row(item: dict, board_dir: Path) -> str:
    ticket = validate(item)
    path = item.get("_path")
    if isinstance(path, Path):
        # Ticket ID links to the .md file itself, to view it (e.g. via the Markdown Viewer
        # Chrome extension) — relative to wherever the board lives.
        id_cell = f"[{ticket.id}]({_relpath(path, board_dir)})"
        # Edit opens it in Notepad++ via the editmd: protocol handler — needs an absolute
        # path. Deliberately NOT .resolve()'d: path is already absolute (built from
        # tickets_root, which config.local.json guarantees is absolute).
        edit = f"[Edit]({handler_uri.build_uri(_EDIT_SCHEME, path)})"
    else:
        id_cell = ticket.id
        edit = ""
    context = ticket.context or ""
    return f"| {id_cell} | {ticket.client} | {ticket.priority} | {_title(ticket.title, ticket.locked_by)} | {context} | {edit} |"


def _render_table(items: list[dict], board_dir: Path) -> str:
    if not items:
        return "_No tickets in this state._\n"
    header = "| " + " | ".join(_COLUMNS) + " |"
    sep = "|" + "|".join(["---"] * len(_COLUMNS)) + "|"
    rows = [_row(item, board_dir) for item in items]
    return "\n".join([header, sep, *rows]) + "\n"


def render_board(
    tickets_root: str | Path,
    board_dir: str | Path | None = None,
    *,
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
) -> str:
    """Collect open tickets under tickets_root and render the board's markdown body.

    Only OPEN_STATES tickets are collected at all (`done` tickets are excluded from the
    rollup but stay on disk, unchanged from the legacy behavior) — grouped by status into one
    table per state. `board_dir` is the directory the rendered board will actually live in
    (defaults to tickets_root itself) — Edit links are computed relative to it, so the board
    can live alongside tickets_root or a directory up from it without broken links.

    `dashboard_path`, if given, gets the board its own normalized bh-header — a Dashboard
    link back up, same block every ticket in the board already carries (see refresh_board_link)
    — so the indexer page looks like part of the same system, not a bare table.
    """
    tickets_root = Path(tickets_root)
    board_dir = Path(board_dir) if board_dir is not None else tickets_root

    spec = rollup.CollectSpec(
        root=tickets_root,
        glob="*.md",
        filter_fn=lambda fm: fm.get("status") in OPEN_STATES,
        group_by="status",
    )
    grouped = rollup.collect(spec)

    sections: list[str] = []
    if dashboard_path is not None:
        dashboard_rel = _relpath(dashboard_path, board_dir)
        filter_link = f"[Filter view]({_clients.BOARD_PAGE})" if (board_dir / _clients.BOARD_PAGE).exists() else ""
        block = header.render_header(project_name=project_name, dashboard_rel=dashboard_rel, extra=filter_link)
        sections += [f"<!-- {header.MARKER_NAME}:start -->", block, f"<!-- {header.MARKER_NAME}:end -->", ""]
    sections += ["# Work Board", ""]
    for status in OPEN_STATES:
        items = grouped.get(status, []) if isinstance(grouped, dict) else []
        sections.append(f"## {status}")
        sections.append("")
        sections.append(_render_table(items, board_dir))
    return "\n".join(sections)


def build_board(
    tickets_root: str | Path,
    output_path: str | Path,
    *,
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
) -> None:
    """Collect all tickets under tickets_root and write the rendered board to output_path.

    The board is regenerated wholesale on every run — never hand-edited, per
    migration/MIGRATION_PLAN.md §4 — so this always overwrites output_path. output_path may
    live in tickets_root itself or a parent directory of it (e.g. to keep a large ticket
    folder from burying the board); Edit links are relative to wherever it actually lands.
    """
    output_path = Path(output_path)
    content = render_board(
        tickets_root, board_dir=output_path.parent,
        dashboard_path=dashboard_path, project_name=project_name,
    )
    filesafety.safe_write(output_path, content, overwrite=True)


def render_board_page(
    tickets_root: str | Path,
    page_dir: str | Path,
    *,
    names: dict[str, str],
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
) -> str:
    """The board as a filterable page: the same open tickets as BOARD.md, in one table."""
    page_dir = Path(page_dir)
    items = rollup.collect(rollup.CollectSpec(
        root=Path(tickets_root), glob="*.md", filter_fn=lambda fm: fm.get("status") in OPEN_STATES,
    ))
    items = sorted(items, key=lambda i: (list(OPEN_STATES).index(i["status"]), i["_path"].name))

    rows, uids, priorities = [], set(names), set()
    for item in items:
        path = item["_path"]
        uid = str(item.get("uid") or "")
        status = str(item.get("status"))
        priority = str(item.get("priority") or "normal")
        uids.add(uid)
        priorities.add(priority)
        rows.append(filterpage.Row(
            facets={"client": uid, "status": status, "priority": priority},
            cells=[
                filterpage.Link(str(item.get("id") or path.stem), _relpath(path, page_dir)),
                names.get(uid, uid),
                status,
                priority,
                _title(str(item.get("title") or ""), item.get("locked_by")),
                str(item.get("context") or ""),
                filterpage.Link("Edit", handler_uri.build_uri(_EDIT_SCHEME, path)),
            ],
        ))

    nav = []
    if dashboard_path is not None:
        nav.append(filterpage.Link("Dashboard", _relpath(dashboard_path, page_dir)))
    nav.append(filterpage.Link("Markdown board", "BOARD.md"))
    if (page_dir / _clients.ROADMAP_PAGE).exists():
        nav.append(filterpage.Link("Roadmap", _clients.ROADMAP_PAGE))

    every = [("", "All")]
    return filterpage.render(
        project_name=project_name,
        title="Work Board",
        nav=nav,
        filters=[
            filterpage.Filter("client", "Client", every + [(u, names.get(u, u)) for u in sorted(uids) if u]),
            filterpage.Filter("status", "Status", every + [(s, s) for s in OPEN_STATES]),
            filterpage.Filter("priority", "Priority", every + [(p, p) for p in sorted(priorities)]),
        ],
        columns=["Ticket", "Client", "Status", "Pri", "Title", "Context", "Edit"],
        rows=rows,
    )


def build_board_page(
    tickets_root: str | Path,
    output_path: str | Path,
    *,
    clients: dict[str, _clients.Client] | None = None,
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
) -> None:
    """Write BOARD.html to output_path, regenerated wholesale like BOARD.md."""
    output_path = Path(output_path)
    filterpage.write(output_path, render_board_page(
        tickets_root, output_path.parent, names=_clients.client_names(clients, tickets_root),
        dashboard_path=dashboard_path, project_name=project_name,
    ))


def refresh_board_link(
    ticket_path: str | Path,
    board_path: str | Path | None = None,
    folder_path: str | Path | None = None,
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
    clients: dict[str, _clients.Client] | None = None,
) -> None:
    """Insert/refresh the normalized Backhaul header in a single ticket file: project name,
    Dashboard link, Board link, Folder link — see foundation/header.py.

    `folder_path` is the folder the Folder link opens (via the openfolder: protocol handler)
    — normally the client's configured project folder (see registry.resolve_client_folder),
    not necessarily the ticket's own containing directory. Defaults to the ticket's own
    directory if not given. `dashboard_path` defaults to "BACKHAUL.md" (relative) if not given.
    """
    path = Path(ticket_path)
    doc = _frontmatter.parse(path)

    board_rel = _relpath(board_path, path.parent) if board_path is not None else "BOARD.md"
    dashboard_rel = _relpath(dashboard_path, path.parent) if dashboard_path is not None else "BACKHAUL.md"
    # Not .resolve()'d, same reasoning as the Edit link above — folder_path is expected to
    # already be an absolute, correct path (from registry.resolve_client_folder, which reads
    # it straight out of config.local.json's client_folders when set).
    folder = Path(folder_path) if folder_path is not None else path.parent
    folder_uri = handler_uri.build_uri(_FOLDER_SCHEME, folder)

    # A configured client's ticket points at its dashboard, and at the board filtered to it.
    crumb = ""
    client = (clients or {}).get(str(doc.frontmatter.get("uid") or ""))
    if client is not None and board_path is not None:
        data_root = Path(board_path).parent
        crumb = _clients.crumb(client, data_root, path.parent)
        board_rel = _clients.filtered(data_root / _clients.BOARD_PAGE, client.uid, path.parent)

    block = header.render_header(
        project_name=project_name,
        dashboard_rel=dashboard_rel,
        indexer_label="Board",
        indexer_rel=board_rel,
        extra=f"[Folder]({folder_uri})",
        client=crumb,
    )
    doc.body = markers.refresh_block(doc.body, header.MARKER_NAME, block)
    # Nearly every ticket is already right. Not rewriting those keeps `bht refresh` short, and it
    # holds the write lock the whole time.
    if path.read_bytes() != _frontmatter.serialize(doc).encode("utf-8"):
        _frontmatter.write(doc)

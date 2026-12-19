"""Backhaul's cross-service front page: a small dashboard linking to the ticket board and
wiki index for one project, with a quick open-ticket/page-count summary.

Lives at the top of the package (not under services/ or modules/) deliberately — it's the
composition root that knows about both BHT and BHW, which is different from one *service*
depending on another (something migration/ARCHITECTURE.md explicitly avoids; BHT and BHW
only reference each other via typed Refs, never each other's internals). An orchestrator
sitting above both and rendering a combined view is expected to import both.
"""

from __future__ import annotations

import os
from pathlib import Path

from backhaul.foundation import clients as _clients
from backhaul.foundation import filesafety, frontmatter as _frontmatter, handler_uri, header, markers, rollup
from backhaul.modules.roadmap import graph as _roadmap_graph
from backhaul.modules.roles import schema as _roles_schema
from backhaul.services.ticket import board as _ticket_board
from backhaul.services.ticket.schema import OPEN_STATES


def _relpath(target: str | Path, start: str | Path) -> str:
    """Relative path from directory `start` to `target`, POSIX-style separators. Not resolved:
    paths passed in are trusted as already-correct absolute paths, so no filesystem
    re-derivation is needed. (services/ticket/board.py's own `_relpath` does call `.resolve()`
    — unrelated reasoning specific to that function's own Edit-link building, not a discrepancy
    worth reconciling, since content roots aren't expected to be symlinked.)"""
    return os.path.relpath(Path(target), Path(start)).replace(os.sep, "/")


def _count_open_tickets(tickets_root: Path, uid: str | None = None) -> int:
    if not tickets_root.is_dir():
        return 0
    spec = rollup.CollectSpec(
        root=tickets_root, glob="*.md",
        filter_fn=lambda fm: fm.get("status") in OPEN_STATES and (uid is None or fm.get("uid") == uid),
    )
    items = rollup.collect(spec)
    return len(items) if isinstance(items, list) else 0


def _count_wiki_pages(wiki_root: Path) -> int:
    if not wiki_root.is_dir():
        return 0
    items = rollup.collect(rollup.CollectSpec(root=wiki_root, glob="**/*.md"))
    return len(items) if isinstance(items, list) else 0


def _count_roadmap(roadmap_root: Path) -> tuple[int, int]:
    """Return (graph_count, actionable_count) across every UID under roadmap_root.

    Tolerant of a single UID's graph failing to load/validate — skips just that graph rather
    than failing dashboard generation over one bad node file somewhere in a shared folder.
    """
    if not roadmap_root.is_dir():
        return 0, 0
    graph_count = 0
    actionable_count = 0
    for uid in _roadmap_graph.discover_uids(roadmap_root):
        try:
            nodes = _roadmap_graph.load_graph(roadmap_root, uid)
            _roadmap_graph.validate_graph(nodes)
        except _roadmap_graph.GraphError:
            continue
        graph_count += 1
        actionable_count += len(_roadmap_graph.frontier(nodes))
    return graph_count, actionable_count


def _count_roles(roles_root: Path) -> int:
    """Return the count of active roles under roles_root. Tolerant of a single role file
    failing to parse/validate — skips just that file, same reasoning _count_roadmap uses."""
    if not roles_root.is_dir():
        return 0
    count = 0
    for path in sorted(roles_root.glob("*.md")):
        try:
            fm = _frontmatter.parse(path).frontmatter
            role = _roles_schema.validate(fm)
        except (_frontmatter.FrontmatterError, _roles_schema.RoleValidationError):
            continue
        if role.status == "active":
            count += 1
    return count


def _client_actionable(roadmap_root: Path | None, uid: str) -> int | None:
    """Actionable nodes in the client's graph, or None when it has no graph that loads."""
    if roadmap_root is None or not roadmap_root.is_dir():
        return None
    graph = f"RM_{uid}"
    if graph not in _roadmap_graph.discover_uids(roadmap_root):
        return None
    try:
        nodes = _roadmap_graph.load_graph(roadmap_root, graph)
        _roadmap_graph.validate_graph(nodes)
    except _roadmap_graph.GraphError:
        return None
    return len(_roadmap_graph.frontier(nodes))


def _client_wiki_pages(wiki_root: Path, client: _clients.Client) -> int:
    return _count_wiki_pages(wiki_root / client.wiki) if client.wiki else 0


def _team_table(roles_root: Path, uid: str, from_dir: Path) -> list[str]:
    """The client's own roles, then the shared ones. Retired roles are left out."""
    team = []
    for path in sorted(roles_root.glob("*.md")):
        try:
            role = _roles_schema.validate(_frontmatter.parse(path).frontmatter)
        except (_frontmatter.FrontmatterError, _roles_schema.RoleValidationError):
            continue
        if role.status == "active" and role.client in (uid, None):
            team.append((role.client is None, role.title, role, path))
    if not team:
        return ["_No roles yet._"]
    lines = ["| Role | Persona | Scope | Purpose | Edit |", "|---|---|---|---|---|"]
    for shared, _, role, path in sorted(team, key=lambda t: (t[0], t[1])):
        lines.append(
            f"| [{role.title}]({_relpath(path, from_dir)}) | {role.persona or ''} | "
            f"{'shared' if shared else 'own'} | {role.purpose or ''} | "
            f"[Edit]({handler_uri.build_uri('editmd', path)}) |"
        )
    return lines


def build_filter_pages(
    *,
    tickets_root: str | Path,
    data_root: str | Path,
    dashboard_path: str | Path,
    clients: dict[str, _clients.Client] | None = None,
    roadmap_root: str | Path | None = None,
    project_name: str = "Backhaul",
) -> None:
    """Write BOARD.html and, when the roadmap module is on, ROADMAP.html."""
    data_root = Path(data_root)
    shared = {"dashboard_path": dashboard_path, "project_name": project_name}
    if roadmap_root is not None and Path(roadmap_root).is_dir():
        try:
            _roadmap_graph.build_filter_page(
                roadmap_root, data_root / _clients.ROADMAP_PAGE,
                names=_clients.client_names(clients, tickets_root), **shared,
            )
        except _roadmap_graph.GraphError:
            pass  # `bhrm index` reports a broken graph; a dashboard just leaves the page as it was
    _ticket_board.build_board_page(tickets_root, data_root / _clients.BOARD_PAGE, clients=clients, **shared)


def build_client_pages(
    *,
    tickets_root: str | Path,
    wiki_root: str | Path,
    data_root: str | Path,
    dashboard_path: str | Path,
    clients: dict[str, _clients.Client],
    roadmap_root: str | Path | None = None,
    roles_root: str | Path | None = None,
    project_name: str = "Backhaul",
) -> None:
    """Write each client's dashboard under <data_root>/clients/<UID>/.

    `dashboard_path` is the project's own front page, which every dashboard links back to. Its
    tickets and roadmap links open the filter pages (build_filter_pages) on that client.
    A client's wiki is its folder's index, written by bhw; it is linked once it exists.
    """
    tickets_root, wiki_root, data_root = Path(tickets_root), Path(wiki_root), Path(data_root)
    roadmap_root = Path(roadmap_root) if roadmap_root is not None else None

    for client in clients.values():
        out = _clients.page_path(data_root, client.uid, _clients.DASHBOARD_NAME)
        here = out.parent
        open_count = _count_open_tickets(tickets_root, client.uid)
        lines = [
            f"<!-- {header.MARKER_NAME}:start -->",
            header.render_header(project_name=project_name, dashboard_rel=_relpath(dashboard_path, here)),
            f"<!-- {header.MARKER_NAME}:end -->",
            "",
            f"# {client.name}",
            "",
            f"- [Tickets]({_clients.filtered(data_root / _clients.BOARD_PAGE, client.uid, here)}): {open_count} open",
        ]
        actionable = _client_actionable(roadmap_root, client.uid)
        if actionable is None:
            lines.append("- Roadmap: none yet")
        else:
            roadmap_link = _clients.filtered(data_root / _clients.ROADMAP_PAGE, client.uid, here)
            lines.append(f"- [Roadmap]({roadmap_link}): {actionable} actionable")
        folder_index = wiki_root / client.wiki / "_index.md" if client.wiki else None
        if folder_index is not None and folder_index.exists():
            lines.append(f"- [Wiki]({_relpath(folder_index, here)}): {_client_wiki_pages(wiki_root, client)} page(s)")
        else:
            lines.append("- Wiki: no pages yet")
        if roles_root is not None:
            lines += ["", "## Team", ""] + _team_table(Path(roles_root), client.uid, here)
        filesafety.safe_write(out, "\n".join(lines) + "\n", overwrite=True)


#: Marks the generated part of a home page the owner also writes on.
HOME_MARKER = "bh-home"

_HOME_HINT = (
    "<!-- Write anything you like outside the marked section. backhaul rewrites only the header "
    "and the section marked bh-home. -->"
)


def _write_home(path: Path, project_name: str, section: str) -> None:
    """Refresh the header and the marked section of the owner's home page, keeping the rest.
    A new page starts with a title; an existing one without markers keeps its text."""
    start = f"<!-- {header.MARKER_NAME}:start -->"
    empty_header = f"{start}\n<!-- {header.MARKER_NAME}:end -->\n\n"
    if path.exists():
        text = path.read_text(encoding="utf-8-sig")
        if start not in text:
            text = empty_header + text
    else:
        text = f"{empty_header}# {project_name}\n\n{_HOME_HINT}\n\n"
    text = markers.refresh_block(text, header.MARKER_NAME, header.render_header(project_name=project_name))
    text = markers.refresh_block(text, HOME_MARKER, section)
    filesafety.safe_write(path, text, overwrite=True)


def render_dashboard(
    *,
    tickets_root: str | Path,
    wiki_root: str | Path,
    board_path: str | Path,
    index_path: str | Path,
    dashboard_dir: str | Path,
    roadmap_root: str | Path | None = None,
    roadmap_index_path: str | Path | None = None,
    roles_root: str | Path | None = None,
    roles_index_path: str | Path | None = None,
    project_name: str = "Backhaul",
    build_ready: str | None = None,
    clients: dict[str, _clients.Client] | None = None,
    data_root: str | Path | None = None,
    section_only: bool = False,
) -> str:
    """Render BACKHAUL.md's body: links to the board and wiki index, each with a live count.

    The Roadmap/Team lines are only included when roadmap_root/roles_root are given — the CLI
    only passes them through when that module is both configured (content_roots.roadmap /
    content_roots.roles) and enabled (enabled_modules), so a project that doesn't use a module
    never sees a dead link.

    `build_ready` (BH_007), when given ("ready" or "notReady" — see foundation/config.py's
    get_build_ready), renders a bolded one-line marker right under the title, ahead of every
    other line — the whole point is a human can answer "is this buildable right now" without
    reading the board/roadmap/tickets separately, so it has to be the first thing seen, not
    buried alongside the counts. Omitted (None, the default) shows no marker line at all — a
    project that hasn't opted into this convention sees exactly today's dashboard, unchanged.
    Deliberately kept out of foundation/header.py's shared bh-header block: that block is
    rendered on every piece of Backhaul content (tickets, pages, nodes, roles), and this marker
    is specific to the dashboard's own front page, not something every ticket should carry.

    Gets its own bh-header too (see foundation/header.py) — just the bolded project name, no
    Dashboard link (this file *is* the dashboard) and no indexer link (there are several, one
    per line below) — so a project's front page is instantly identifiable the same way every
    ticket/page/node under it already is.
    """
    tickets_root = Path(tickets_root)
    wiki_root = Path(wiki_root)
    dashboard_dir = Path(dashboard_dir)

    open_count = _count_open_tickets(tickets_root)
    page_count = _count_wiki_pages(wiki_root)

    board_rel = _relpath(board_path, dashboard_dir)
    index_rel = _relpath(index_path, dashboard_dir)

    ticket_word = "ticket" if open_count == 1 else "tickets"
    page_word = "page" if page_count == 1 else "pages"

    status: list[str] = []
    if build_ready == "ready":
        status = ["**Build status: Ready**", ""]
    elif build_ready == "notReady":
        status = ["**Build status: Not ready**", ""]
    board_label = "All tickets" if section_only else "Work Board"

    def filter_link(name: str) -> str:
        page = Path(board_path).parent / name
        return f" · [filter]({_relpath(page, dashboard_dir)})" if page.exists() else ""
    lines = [
        f"- [{board_label}]({board_rel}) — {open_count} open {ticket_word}{filter_link(_clients.BOARD_PAGE)}",
        f"- [Wiki Index]({index_rel}) — {page_count} {page_word}",
    ]

    if roadmap_root is not None and roadmap_index_path is not None:
        graph_count, actionable_count = _count_roadmap(Path(roadmap_root))
        roadmap_rel = _relpath(roadmap_index_path, dashboard_dir)
        graph_word = "graph" if graph_count == 1 else "graphs"
        node_word = "node" if actionable_count == 1 else "nodes"
        lines.append(
            f"- [Roadmap]({roadmap_rel}) — {graph_count} {graph_word}, "
            f"{actionable_count} actionable {node_word}{filter_link(_clients.ROADMAP_PAGE)}"
        )

    if roles_root is not None and roles_index_path is not None:
        role_count = _count_roles(Path(roles_root))
        roles_rel = _relpath(roles_index_path, dashboard_dir)
        role_word = "role" if role_count == 1 else "roles"
        lines.append(f"- [Team]({roles_rel}) — {role_count} {role_word}")

    table: list[str] = []
    if clients and data_root is not None:
        table = ["## Clients", "", "| Client | Open tickets | Actionable nodes | Wiki pages |", "|---|---|---|---|"]
        for client in clients.values():
            target = _clients.page_path(data_root, client.uid, _clients.DASHBOARD_NAME)
            actionable = _client_actionable(Path(roadmap_root) if roadmap_root is not None else None, client.uid)
            table.append(
                f"| [{client.name}]({_relpath(target, dashboard_dir)}) | "
                f"{_count_open_tickets(tickets_root, client.uid)} | "
                f"{'' if actionable is None else actionable} | {_client_wiki_pages(wiki_root, client)} |"
            )

    if section_only:
        how_to = wiki_root / "meta" / "_index.md"
        if how_to.exists():
            lines.append(f"- [How to use Backhaul]({_relpath(how_to, dashboard_dir)})")
        if table:
            lines = table + ["", "## Everything", ""] + lines
        return "\n".join(status + lines)

    top = [
        f"<!-- {header.MARKER_NAME}:start -->",
        header.render_header(project_name=project_name),
        f"<!-- {header.MARKER_NAME}:end -->",
        "",
        "# Backhaul",
        "",
    ]
    if table:
        lines += [""] + table
    return "\n".join(top + status + lines) + "\n"


def build_dashboard(
    *,
    tickets_root: str | Path,
    wiki_root: str | Path,
    board_path: str | Path,
    index_path: str | Path,
    output_path: str | Path,
    roadmap_root: str | Path | None = None,
    roadmap_index_path: str | Path | None = None,
    roles_root: str | Path | None = None,
    roles_index_path: str | Path | None = None,
    project_name: str = "Backhaul",
    build_ready: str | None = None,
    clients: dict[str, _clients.Client] | None = None,
    keep_text: bool = False,
) -> None:
    """Render and write the front page to output_path. By default it is overwritten wholesale
    like BOARD.md/WIKI_INDEX.md. With keep_text (the config sets home_page) the owner writes on
    it too, and only its header and marked section are rewritten."""
    output_path = Path(output_path)
    # The folder BOARD.md sits in also holds the client pages.
    data_root = Path(board_path).parent
    build_filter_pages(
        tickets_root=tickets_root, data_root=data_root, dashboard_path=output_path,
        clients=clients, roadmap_root=roadmap_root, project_name=project_name,
    )
    if clients:
        build_client_pages(
            tickets_root=tickets_root, wiki_root=wiki_root, data_root=data_root,
            dashboard_path=output_path, clients=clients, roadmap_root=roadmap_root,
            roles_root=roles_root, project_name=project_name,
        )
    content = render_dashboard(
        tickets_root=tickets_root,
        wiki_root=wiki_root,
        board_path=board_path,
        index_path=index_path,
        dashboard_dir=output_path.parent,
        roadmap_root=roadmap_root,
        roadmap_index_path=roadmap_index_path,
        roles_root=roles_root,
        roles_index_path=roles_index_path,
        project_name=project_name,
        build_ready=build_ready,
        clients=clients,
        data_root=data_root,
        section_only=keep_text,
    )
    if keep_text:
        _write_home(output_path, project_name, content)
    else:
        filesafety.safe_write(output_path, content, overwrite=True)

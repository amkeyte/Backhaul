"""Renders ROLES_INDEX.md — the roster: every role in this project, one row each, with a
Launch link straight into a preloaded Cowork session. Replaces the hand-maintained "## Team"
section LunaFlow's supreme-leader.md carries today with a generated one, same fix
BOARD.md/WIKI_INDEX.md/ROADMAP_INDEX.md already made for tickets/wiki/roadmap.
"""

from __future__ import annotations

import os
from pathlib import Path

from backhaul.foundation import filesafety, handler_uri, header, host_paths, rollup

from . import launch as _launch
from .schema import validate

_COLUMNS = ("Role", "Persona", "Status", "Purpose", "Launch", "Edit")

# Must match the SCHEME constant in modules/handlers/editmd. Kept as a plain string here
# (rather than importing that module) so modules/roles only depends on foundation, not on
# other modules — see migration/ARCHITECTURE.md. Mirrors services/wiki/index.py's approach.
_EDIT_SCHEME = "editmd"


def _relpath(target: str | Path, start: str | Path) -> str:
    """Relative path from directory `start` to `target`, POSIX-style separators. Not resolved:
    paths passed in are trusted as already-correct absolute paths, so no filesystem
    re-derivation is needed. (services/ticket/board.py's own `_relpath` does call `.resolve()`
    — unrelated reasoning specific to that function's own Edit-link building, not a discrepancy
    worth reconciling, since content roots aren't expected to be symlinked.)"""
    return os.path.relpath(Path(target), Path(start)).replace(os.sep, "/")


def _launch_cell(
    item: dict,
    project_root: str | Path | None,
    repo_url: str | None,
    repo_ref: str | None,
) -> str:
    """`[Launch](claude://...)` for a role page that has a bootstrap prompt, else "". The link
    carries the whole prompt URL-encoded, 3-7 KB per role, which is why `launch_page` can move
    these out of the roster (see render_index)."""
    path = item.get("_path")
    if not isinstance(path, Path):
        return ""
    link = _launch.build_launch_link(
        path, project_root=project_root, repo_url=repo_url, repo_ref=repo_ref
    )
    return f"[Launch]({link})" if link else ""


def _row(
    item: dict,
    index_dir: Path,
    project_root: str | Path | None,
    repo_url: str | None,
    repo_ref: str | None,
    *,
    runtime_root: Path,
    host_root: str | None,
    with_launch: bool = True,
) -> str:
    role = validate(item)
    path = item.get("_path")

    if isinstance(path, Path):
        title_cell = f"[{role.title}]({_relpath(path, index_dir)})"
        # host_root (see foundation/host_paths.py), when configured, re-roots the Edit link's
        # absolute path onto the real machine instead of wherever this code is running.
        host_path = host_paths.to_host_path(path, runtime_root=runtime_root, host_root=host_root)
        edit = f"[Edit]({handler_uri.build_uri(_EDIT_SCHEME, host_path)})"
    else:
        title_cell = role.title
        edit = ""

    persona = role.persona or ""
    purpose = role.purpose or ""
    if not with_launch:
        return f"| {title_cell} | {persona} | {role.status} | {purpose} | {edit} |"
    launch_cell = _launch_cell(item, project_root, repo_url, repo_ref)
    return f"| {title_cell} | {persona} | {role.status} | {purpose} | {launch_cell} | {edit} |"


def _render_table(
    items: list[dict],
    index_dir: Path,
    project_root: str | Path | None,
    repo_url: str | None,
    repo_ref: str | None,
    *,
    runtime_root: Path,
    host_root: str | None,
    with_launch: bool = True,
) -> str:
    if not items:
        return "_No roles defined yet._\n"
    columns = _COLUMNS if with_launch else tuple(c for c in _COLUMNS if c != "Launch")
    heading = "| " + " | ".join(columns) + " |"
    sep = "|" + "|".join(["---"] * len(columns)) + "|"
    rows = [
        _row(
            item, index_dir, project_root, repo_url, repo_ref,
            runtime_root=runtime_root, host_root=host_root, with_launch=with_launch,
        )
        for item in items
    ]
    return "\n".join([heading, sep, *rows]) + "\n"


def _collect(roles_root: Path) -> list[dict]:
    items = rollup.collect(rollup.CollectSpec(root=roles_root, glob="*.md"))
    return sorted(items, key=lambda item: str(item.get("title", "")))


def _header_block(
    index_dir: Path, dashboard_path: str | Path | None, project_name: str
) -> list[str]:
    if dashboard_path is None:
        return []
    block = header.render_header(
        project_name=project_name, dashboard_rel=_relpath(dashboard_path, index_dir)
    )
    return [f"<!-- {header.MARKER_NAME}:start -->", block, f"<!-- {header.MARKER_NAME}:end -->", ""]


def render_launch_page(
    roles_root: str | Path,
    index_dir: str | Path | None = None,
    *,
    title: str = "# Role launch links",
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
    project_root: str | Path | None = None,
    repo_url: str | None = None,
    repo_ref: str | None = None,
) -> str | None:
    """The Launch links alone, one row per role that has a bootstrap prompt: `| Role | Launch |`.
    Returns None when no role has one. `index_dir` is the directory this page will live in
    (links are relative to it). Other arguments are as render_index."""
    roles_root = Path(roles_root)
    index_dir = Path(index_dir) if index_dir is not None else roles_root
    rows = []
    for item in _collect(roles_root):
        cell = _launch_cell(item, project_root, repo_url, repo_ref)
        if not cell:
            continue
        role = validate(item)
        rows.append(f"| [{role.title}]({_relpath(item['_path'], index_dir)}) | {cell} |")
    if not rows:
        return None
    table = "\n".join(["| Role | Launch |", "|---|---|", *rows]) + "\n"
    sections = _header_block(index_dir, dashboard_path, project_name) + [title, "", table]
    return "\n".join(sections)


def render_index(
    roles_root: str | Path,
    index_dir: str | Path | None = None,
    *,
    title: str = "# Roles",
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
    project_root: str | Path | None = None,
    repo_url: str | None = None,
    repo_ref: str | None = None,
    host_root: str | None = None,
    launch_page: str | Path | None = None,
) -> str:
    """Collect role pages under roles_root and render the roster's markdown body.

    `launch_page`, if given, is the path of the page that carries the Launch links instead
    (see render_launch_page): the roster then has no Launch column, and ends with a line that
    points there when any role has a link. Each link holds a whole URL-encoded launch prompt,
    so keeping them inline made the roster about 13k tokens for a handful of rows.

    Sorted by title. `index_dir` is the directory the rendered index will actually live in
    (defaults to roles_root itself) — links are relative to it. `project_root`, `repo_url`, and
    `repo_ref`, if given, are threaded into each row's Launch link as plain-text preamble lines
    (see modules/roles/launch.py for why none of these is the link's `folder=` param) —
    `project_root` expected to already be a real, absolute path for the machine this will be
    clicked on; `repo_url` this checkout's own git remote; `repo_ref` a branch/tag/commit to pin
    that install to (meaningless without `repo_url`, see get_repo_ref's own docstring). `host_root`,
    if given, re-roots each row's Edit link the same way (see foundation/host_paths.py) —
    independently of `project_root`, since the Edit link needs the file's offset from
    roles_root, not just the whole project root. `dashboard_path`, if given, gets the index its
    own normalized bh-header, same convention as BOARD.md/WIKI_INDEX.md/ROADMAP_INDEX.md.
    """
    roles_root = Path(roles_root)
    index_dir = Path(index_dir) if index_dir is not None else roles_root
    runtime_root = roles_root.parent.parent

    items = _collect(roles_root)

    sections: list[str] = _header_block(index_dir, dashboard_path, project_name)
    sections += [
        title, "",
        _render_table(
            items, index_dir, project_root, repo_url, repo_ref,
            runtime_root=runtime_root, host_root=host_root, with_launch=launch_page is None,
        ),
    ]
    if launch_page is not None and any(
        _launch_cell(item, project_root, repo_url, repo_ref) for item in items
    ):
        sections += [f"Launch links: [{Path(launch_page).name}]({_relpath(launch_page, index_dir)})", ""]
    return "\n".join(sections)


def build_index(
    roles_root: str | Path,
    output_path: str | Path,
    *,
    title: str = "# Roles",
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
    project_root: str | Path | None = None,
    repo_url: str | None = None,
    repo_ref: str | None = None,
    host_root: str | None = None,
    launch_path: str | Path | None = None,
) -> None:
    """Collect role pages under roles_root and write the rendered roster. Regenerated
    wholesale on every run, same as BOARD.md/WIKI_INDEX.md/ROADMAP_INDEX.md — always
    overwrites output_path.

    `launch_path`, if given, is where the Launch links go (ROLES_LAUNCH.md beside the roster):
    the roster is written without them and points there. If no role has a link, that page is
    not written. Without it the links stay inline in the roster, as before."""
    output_path = Path(output_path)
    content = render_index(
        roles_root, index_dir=output_path.parent, title=title,
        dashboard_path=dashboard_path, project_name=project_name, project_root=project_root,
        repo_url=repo_url, repo_ref=repo_ref, host_root=host_root, launch_page=launch_path,
    )
    filesafety.safe_write(output_path, content, overwrite=True)
    if launch_path is not None:
        page = render_launch_page(
            roles_root, index_dir=Path(launch_path).parent,
            dashboard_path=dashboard_path, project_name=project_name, project_root=project_root,
            repo_url=repo_url, repo_ref=repo_ref,
        )
        if page is not None:
            filesafety.safe_write(Path(launch_path), page, overwrite=True)

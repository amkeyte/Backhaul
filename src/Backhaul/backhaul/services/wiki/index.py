"""Renders the wiki category index (replacement for build_index.py): uses
foundation.rollup.collect() to gather pages grouped by category, then renders its own
markdown index — not shared with services/ticket/board.py's rendering.
"""

from __future__ import annotations

import os
from pathlib import Path

from backhaul.foundation import clients as _clients
from backhaul.foundation import (
    filesafety,
    frontmatter as _frontmatter,
    handler_uri,
    header,
    markers,
    rollup,
)

from .schema import validate

_COLUMNS = ("Title", "Status", "Summary", "Edit")

# Must match the SCHEME constant in modules/handlers/editmd. Kept as a plain string here
# (rather than importing that module) so services/wiki only depends on foundation, not on
# modules — see migration/ARCHITECTURE.md. Mirrors services/ticket/board.py's approach.
_EDIT_SCHEME = "editmd"

#: The generated index inside each wiki folder, and the one-list page beside WIKI_INDEX.md.
FOLDER_INDEX_NAME = "_index.md"
ALL_PAGES_NAME = "WIKI_ALL.md"


def _relpath(target: str | Path, start: str | Path) -> str:
    """Relative path from directory `start` to `target`, POSIX-style separators. Not resolved:
    paths passed in are trusted as already-correct absolute paths, so no filesystem
    re-derivation is needed. (services/ticket/board.py's own `_relpath` does call `.resolve()`
    — unrelated reasoning specific to that function's own Edit-link building, not a discrepancy
    worth reconciling, since content roots aren't expected to be symlinked.)"""
    return os.path.relpath(Path(target), Path(start)).replace(os.sep, "/")


def _row(item: dict, index_dir: Path) -> str:
    page = validate(item)
    path = item.get("_path")
    if isinstance(path, Path):
        # Title links to the page itself (view it — e.g. via Markdown Viewer), relative to
        # wherever the index lives. Edit opens it in Notepad++ via the editmd: handler.
        title_cell = f"[{page.title}]({_relpath(path, index_dir)})"
        edit = f"[Edit]({handler_uri.build_uri(_EDIT_SCHEME, path)})"
    else:
        title_cell = page.title
        edit = ""
    summary = page.summary or ""
    return f"| {title_cell} | {page.status} | {summary} | {edit} |"


def _render_table(items: list[dict], index_dir: Path) -> str:
    if not items:
        return "_No pages._\n"
    header = "| " + " | ".join(_COLUMNS) + " |"
    sep = "|" + "|".join(["---"] * len(_COLUMNS)) + "|"
    rows = [_row(item, index_dir) for item in items]
    return "\n".join([header, sep, *rows]) + "\n"


def _in_category_scope(category: str, category_prefix: str | None) -> bool:
    if category_prefix is None:
        return True
    return category == category_prefix or category.startswith(category_prefix + "/")


def render_index(
    wiki_root: str | Path,
    index_dir: str | Path | None = None,
    *,
    category_prefix: str | None = None,
    title: str = "# Wiki Index",
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
) -> str:
    """Collect wiki pages under wiki_root and render the index's markdown body.

    Unlike BHT's board, nothing is excluded by status — draft/verified/published all show up
    (status is informational only, per migration/ARCHITECTURE.md). Grouped by category into
    one table per category, sorted alphabetically. `index_dir` is the directory the rendered
    index will actually live in (defaults to wiki_root itself) — links are relative to it.

    `category_prefix`, if given, scopes this down to just that category and its subcategories
    (e.g. "frontiermode" matches "frontiermode" and "frontiermode/anything") — for a landing
    page covering one subproject's wiki content rather than the whole project's. `title` lets
    the top heading be overridden (e.g. down to "## Wiki" when nesting inside a larger page).

    `dashboard_path`, if given, gets the index its own normalized bh-header — a Dashboard link
    back up, same block every page in the index already carries (see refresh_header) — left
    optional (default None, no header) since render_index is also used to build nested/scoped
    landing pages that aren't standalone top-level pages.
    """
    wiki_root = Path(wiki_root)
    index_dir = Path(index_dir) if index_dir is not None else wiki_root

    spec = rollup.CollectSpec(
        root=wiki_root,
        glob="**/*.md",
        filter_fn=lambda fm: _in_category_scope(str(fm.get("category") or ""), category_prefix),
        group_by="category",
    )
    grouped = rollup.collect(spec)

    sections: list[str] = []
    if dashboard_path is not None:
        dashboard_rel = _relpath(dashboard_path, index_dir)
        block = header.render_header(project_name=project_name, dashboard_rel=dashboard_rel)
        sections += [f"<!-- {header.MARKER_NAME}:start -->", block, f"<!-- {header.MARKER_NAME}:end -->", ""]
    sections += [title, ""]
    if not grouped:
        sections.append("_No pages yet._")
        return "\n".join(sections) + "\n"

    for category in sorted(grouped.keys()):
        items = grouped[category]
        section_heading = category if category else "(uncategorized)"
        sections.append(f"## {section_heading}")
        sections.append("")
        sections.append(_render_table(items, index_dir))
    return "\n".join(sections)


def build_index(
    wiki_root: str | Path,
    output_path: str | Path,
    *,
    category_prefix: str | None = None,
    title: str = "# Wiki Index",
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
) -> None:
    """Collect wiki pages under wiki_root and write the rendered category index.

    Regenerated wholesale on every run, same as BHT's board — always overwrites output_path.
    """
    output_path = Path(output_path)
    content = render_index(
        wiki_root, index_dir=output_path.parent, category_prefix=category_prefix, title=title,
        dashboard_path=dashboard_path, project_name=project_name,
    )
    filesafety.safe_write(output_path, content, overwrite=True)


def _edit_link(path: Path) -> str:
    return f"[Edit]({handler_uri.build_uri(_EDIT_SCHEME, path)})"


def _landing_page(folder: tuple[str, ...], items: list[dict]) -> dict | None:
    """A folder's hand-written front page: <folder>/<folder>.md or <folder>/_<folder>.md."""
    if not folder:
        return None
    names = (folder[-1], "_" + folder[-1])
    return next((item for item in items if item["_path"].stem in names), None)


def build_tree(
    wiki_root: str | Path,
    output_path: str | Path,
    *,
    title: str = "# Wiki Index",
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
    clients: dict[str, _clients.Client] | None = None,
) -> None:
    """Write the wiki as a tree a person can drill down: output_path lists the top-level
    folders, each folder gets its own _index.md (subfolders with page counts, then only the
    pages directly in it), and WIKI_ALL.md beside output_path keeps every page in one list for
    searching.

    Folders are the real ones on disk, at any depth. Everything written is regenerated
    wholesale. A generated _index.md whose folder no longer holds pages is removed; one without
    the generated marker was written by hand and is left alone.
    """
    wiki_root = Path(wiki_root)
    output_path = Path(output_path)
    all_path = output_path.with_name(ALL_PAGES_NAME)
    build_index(
        wiki_root, all_path, title="# All Wiki Pages",
        dashboard_path=dashboard_path, project_name=project_name,
    )

    folders: dict[tuple[str, ...], list[dict]] = {(): []}
    for item in rollup.collect(rollup.CollectSpec(root=wiki_root, glob="**/*.md")):
        parts = item["_path"].parent.relative_to(wiki_root).parts
        for depth in range(1, len(parts) + 1):
            folders.setdefault(parts[:depth], [])
        folders[parts].append(item)

    def page_for(folder: tuple[str, ...]) -> Path:
        return wiki_root.joinpath(*folder, FOLDER_INDEX_NAME) if folder else output_path

    def front_page(folder: tuple[str, ...]) -> dict | None:
        """The folder's landing page, else the page beside it with its name (what a split
        leaves behind: boss.md next to boss/)."""
        inside = _landing_page(folder, folders[folder])
        if inside is not None or not folder:
            return inside
        return next((i for i in folders[folder[:-1]] if i["_path"].stem == folder[-1]), None)

    def count(folder: tuple[str, ...]) -> int:
        return sum(len(items) for key, items in folders.items() if key[: len(folder)] == folder)

    written: set[Path] = set()
    for folder, items in sorted(folders.items()):
        target = page_for(folder)
        here = target.parent
        written.add(target)
        if folder and target.exists() and not markers.is_generated_folder_index(target):
            continue

        lines: list[str] = []
        client = _clients.client_for_category(clients, "/".join(folder))
        if folder:
            lines.append(f"{markers.FOLDER_INDEX_MARKER}: generated by bhw, edits are overwritten -->")
        # Inside a client's wiki the trail starts at that folder, under the client's name.
        start = len(client.wiki.split("/")) - 1 if client else 0
        labels = ["Wiki" if client and i == start else name for i, name in enumerate(folder)]
        trail = [f"[{labels[i]}]({_relpath(page_for(folder[: i + 1]), here)})" for i in range(start, len(folder) - 1)]
        trail += labels[start:][-1:]
        if dashboard_path is not None:
            block = header.render_header(
                project_name=project_name,
                dashboard_rel=_relpath(dashboard_path, here),
                indexer_label="Wiki Index",
                indexer_rel=_relpath(output_path, here) if folder and not client else None,
                extra=" / ".join(trail),
                client=_clients.crumb(client, output_path.parent, here) if client else "",
            )
            lines += [f"<!-- {header.MARKER_NAME}:start -->", block, f"<!-- {header.MARKER_NAME}:end -->", ""]
        lines += ["# " + " / ".join(folder) if folder else title, ""]
        if not folder:
            lines += [f"[All pages in one list]({_relpath(all_path, here)})", ""]

        landing = front_page(folder)
        if landing is not None:
            page = validate(landing)
            about = f" — {page.summary}" if page.summary else ""
            lines += [
                f"Start here: [{page.title}]({_relpath(landing['_path'], here)}){about} "
                f"({_edit_link(landing['_path'])})",
                "",
            ]

        subfolders = sorted(k for k in folders if len(k) == len(folder) + 1 and k[: len(folder)] == folder)
        if subfolders:
            lines += ["## Folders", "", "| Folder | Pages | About |", "|---|---|---|"]
            for sub in subfolders:
                front = front_page(sub)
                about = (validate(front).summary or "") if front else ""
                lines.append(f"| [{sub[-1]}]({_relpath(page_for(sub), here)}) | {count(sub)} | {about} |")
            lines.append("")

        direct = [item for item in items if item is not landing]
        if direct:
            lines += ["## Pages", "", _render_table(direct, here)]
        if not (landing or subfolders or direct):
            lines.append("_No pages yet._")

        filesafety.safe_write(target, "\n".join(lines).rstrip("\n") + "\n", overwrite=True)

    for stale in wiki_root.rglob(FOLDER_INDEX_NAME):
        if stale not in written and markers.is_generated_folder_index(stale):
            stale.unlink()


def refresh_header(
    page_path: str | Path,
    index_path: str | Path | None = None,
    *,
    dashboard_path: str | Path | None = None,
    project_name: str = "Backhaul",
    clients: dict[str, _clients.Client] | None = None,
) -> None:
    """Insert/refresh the normalized Backhaul header in a single wiki page: project name,
    Dashboard link, Wiki Index link, category breadcrumb trail — see foundation/header.py.

    Each category segment links to that folder's index, when the page sits in the folder its
    category names. A page in a client's wiki folder gets the client's dashboard and that
    folder's index in place of the Wiki Index. `dashboard_path` defaults to "BACKHAUL.md"
    (relative) if not given, mirroring services/ticket/board.py's refresh_board_link.
    """
    path = Path(page_path)
    doc = _frontmatter.parse(path)
    category = str(doc.frontmatter.get("category") or "")

    index_rel = _relpath(index_path, path.parent) if index_path is not None else "WIKI_INDEX.md"
    dashboard_rel = _relpath(dashboard_path, path.parent) if dashboard_path is not None else "BACKHAUL.md"
    segments = [seg for seg in category.split("/") if seg]

    folders = [path.parent, *path.parent.parents][: len(segments)][::-1]
    if [folder.name for folder in folders] == segments:
        links = [f"[{seg}]({_relpath(folder / FOLDER_INDEX_NAME, path.parent)})" for seg, folder in zip(segments, folders)]
    else:
        links = list(segments)

    label, crumb = "Wiki Index", ""
    client = _clients.client_for_category(clients, category)
    if client is not None and index_path is not None and links != segments:
        start = len(client.wiki.split("/"))
        label, index_rel = "Wiki", _relpath(folders[start - 1] / FOLDER_INDEX_NAME, path.parent)
        links = links[start:]
        crumb = _clients.crumb(client, Path(index_path).parent, path.parent)

    block = header.render_header(
        project_name=project_name,
        dashboard_rel=dashboard_rel,
        indexer_label=label,
        indexer_rel=index_rel,
        extra=" / ".join(links),
        client=crumb,
    )
    doc.body = markers.refresh_block(doc.body, header.MARKER_NAME, block)
    _frontmatter.write(doc)

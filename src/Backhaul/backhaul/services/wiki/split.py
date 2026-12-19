"""Split a big wiki page: move named sections into a new page and fix every link to them.

The new page goes in the folder named after the source (`architecture/boss.md` gives
`architecture/boss/<slug>.md`), and the source stays where it is as that folder's front page,
so links to the page as a whole don't change. Each moved section leaves its heading behind with
a pointer, which keeps links from outside the content (code comments, bookmarks) landing
somewhere useful.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from backhaul.foundation import filesafety, headings, header, lint, slugify

from . import create

_LINK_RE = re.compile(r"(\]\()([^)\s]+)((?:\s+\"[^\"]*\")?\))")
_HEADER_RE = re.compile(
    rf"<!-- {header.MARKER_NAME}:start -->.*?<!-- {header.MARKER_NAME}:end -->", re.DOTALL
)
BACKUP_DIR = "split-backup"


class SplitError(ValueError):
    """A split that can't be done as asked. Nothing has been written."""


@dataclass
class SplitResult:
    new_page: Path
    sections: list[tuple[str, int]]  # (heading text, lines moved)
    links: dict[Path, int] = field(default_factory=dict)  # file -> links rewritten
    backup: Path | None = None


def _rel(target: Path, start: Path) -> str:
    return os.path.relpath(target, start).replace(os.sep, "/")


def _pick(found: list[headings.Heading], name: str) -> headings.Heading:
    wanted = name.strip().lstrip("#").strip()
    plain = wanted.replace("`", "").lower()
    matches = [h for h in found if h.slug == wanted.lower()]
    matches = matches or [h for h in found if h.text.replace("`", "").lower() == plain]
    if not matches:
        listing = "\n".join(f"  {'  ' * (h.level - 2)}{h.text}" for h in found if h.level > 1)
        raise SplitError(f"no section '{name}'. The page's sections:\n{listing}")
    if len(matches) > 1:
        choices = ", ".join(h.slug for h in matches)
        raise SplitError(f"'{name}' names more than one section, use one of: {choices}")
    if matches[0].level == 1:
        raise SplitError(f"'{name}' is the page title, not a section")
    return matches[0]


def _spans(found: list[headings.Heading], names: list[str], length: int) -> list[tuple[headings.Heading, int]]:
    """(heading, end line) for each named section, in page order, without nested repeats."""
    spans = []
    for head in {_pick(found, name) for name in names}:
        end = next((h.line for h in found if h.line > head.line and h.level <= head.level), length)
        spans.append((head, end))
    spans.sort(key=lambda s: s[0].line)
    kept: list[tuple[headings.Heading, int]] = []
    for head, end in spans:
        if not kept or head.line >= kept[-1][1]:
            kept.append((head, end))
    return kept


class _Retarget:
    """Rewrites links for the move. `moved` maps each old anchor in the source to its file and
    anchor afterwards."""

    def __init__(self, source: Path, moved: dict[str, tuple[Path, str]]):
        self.source = source.resolve()
        self.moved = moved

    def text(self, text: str, *, written_in: Path, now_in: Path) -> tuple[str, int]:
        """text was written for the file written_in and will live in now_in."""
        changed = 0

        def one(match: re.Match[str]) -> str:
            nonlocal changed
            new = self._link(match[2], written_in, now_in)
            if new != match[2]:
                changed += 1
            return match[1] + new + match[3]

        return _LINK_RE.sub(one, text), changed

    def _link(self, target: str, written_in: Path, now_in: Path) -> str:
        if urlsplit(target).scheme or target.startswith("/"):
            return target
        path_part, mark, fragment = target.partition("#")
        dest = (written_in.parent / path_part).resolve() if path_part else written_in.resolve()
        stays = written_in.resolve() == now_in.resolve()

        if dest == self.source:
            new_file, anchor = self.moved.get(unquote(fragment).lower(), (self.source, fragment))
            if new_file == self.source and anchor == fragment and stays:
                return target
            if new_file.resolve() == now_in.resolve():
                return f"#{anchor}" if anchor else now_in.name
            link = _rel(new_file, now_in.parent)
            return f"{link}#{anchor}" if anchor else link

        # A link to anything else only changes when the text holding it moves folder.
        if stays or written_in.parent.resolve() == now_in.parent.resolve():
            return target
        return _rel(dest, now_in.parent) + mark + fragment


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def split_page(
    *,
    wiki_root: str | Path,
    page: str,
    title: str,
    sections: list[str],
    roots: dict[str, Path],
    slug: str | None = None,
    summary: str | None = None,
    dry_run: bool = False,
    today: date | None = None,
) -> SplitResult:
    """Move `sections` (heading texts or anchors) of `page` (its id, e.g.
    "reference/design/boss") into a new page, and rewrite links in every markdown file under
    `roots` ({name: content root}). Everything is worked out before anything is written; files
    that will change are first copied to split-backup/ beside the wiki."""
    wiki_root = Path(wiki_root).resolve()
    source = (wiki_root / (page if page.endswith(".md") else f"{page}.md")).resolve()
    if not source.is_file() or wiki_root not in source.parents:
        raise SplitError(f"no wiki page '{page}' under {wiki_root}")
    if not sections:
        raise SplitError("name at least one --section")

    raw = _read(source)
    newline = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    lines = text.split("\n")
    found = headings.parse(text)
    spans = _spans(found, sections, len(lines))

    folder = source.parent if source.parent.name == source.stem else source.parent / source.stem
    category = folder.relative_to(wiki_root).as_posix()
    new_slug = slug or slugify.slugify(title)
    new_path = folder / f"{new_slug}.md"
    if new_path.exists():
        raise SplitError(f"{new_path} already exists")

    # The moved blocks, each raised so its top heading is a level-2 section.
    blocks, kept_headers, summary_rows = [], [], []
    for head, end in spans:
        block = lines[head.line:end]
        shift = max(head.level - 2, 0)
        for h in found:
            if shift and head.line <= h.line < end:
                block[h.line - head.line] = block[h.line - head.line][shift:]
        joined = "\n".join(block)
        kept_headers += _HEADER_RE.findall(joined)
        blocks.append(_HEADER_RE.sub("", joined).strip("\n"))
        summary_rows.append((head.text, end - head.line))

    _, template = create.render_page(
        wiki_root=wiki_root, category=category, title=title, slug=new_slug,
        summary=summary, today=today,
    )
    source_title = next((h.text for h in found if h.level == 1), source.stem)
    back = f"Part of [{source_title}]({_rel(source, folder)})."
    preamble = template.rstrip("\n") + "\n\n" + back + "\n\n"
    body = "\n\n".join(blocks) + "\n"

    # What stays: each moved section keeps its heading and points at its new home.
    pieces: list[list[str]] = []
    at = 0
    for head, end in spans:
        pieces.append(lines[at:head.line])
        at = end
    tail = lines[at:]

    def assemble(pointers: list[str], rest: list[list[str]], last: list[str]) -> str:
        out: list[str] = []
        for (head, _), pointer, before in zip(spans, pointers, rest):
            out += before + [lines[head.line], "", pointer, ""]
        out += last
        joined = "\n".join(out)
        for block in kept_headers:
            joined = joined.rstrip("\n") + "\n" + block
        return joined.rstrip("\n") + "\n"

    # Where every old anchor ends up. Link rewriting doesn't change headings, so read the
    # new anchors off the unrewritten results.
    def inside(h: headings.Heading) -> bool:
        return any(head.line <= h.line < end for head, end in spans)

    heads = {head.line for head, _ in spans}
    going = [h for h in found if inside(h)]
    staying = [h for h in found if h.line in heads or not inside(h)]
    before_count = len(headings.parse(preamble))
    new_anchors = headings.parse(preamble + body)[before_count:]
    draft = headings.parse(assemble(["x"] * len(spans), pieces, tail))
    moved: dict[str, tuple[Path, str]] = {}
    for old, new in zip(staying, draft):
        moved[old.slug] = (source, new.slug)
    for old, new in zip(going, new_anchors):
        moved[old.slug] = (new_path, new.slug)

    retarget = _Retarget(source, moved)
    new_body, _ = retarget.text(body, written_in=source, now_in=new_path)

    source_changes = 0
    rewritten: list[list[str]] = []
    for part in pieces + [tail]:
        fixed, count = retarget.text("\n".join(part), written_in=source, now_in=source)
        source_changes += count
        rewritten.append(fixed.split("\n") if part else [])
    pointers = [
        f"See [{title}]({_rel(new_path, source.parent)}#{moved[head.slug][1]})." for head, _ in spans
    ]
    new_source = assemble(pointers, rewritten[:-1], rewritten[-1])
    stamp = (today or date.today()).isoformat()
    new_source = re.sub(r"^updated: .*$", f"updated: '{stamp}'", new_source, count=1, flags=re.M)

    changes: dict[Path, str] = {source: new_source.replace("\n", newline)}
    result = SplitResult(new_page=new_path, sections=summary_rows)
    if source_changes:
        result.links[source] = source_changes
    for path in lint.all_md_files(roots):
        if path.resolve() == source:
            continue
        original = _read(path)
        fixed, count = retarget.text(original, written_in=path, now_in=path)
        if count:
            changes[path] = fixed
            result.links[path] = count

    if dry_run:
        return result

    backup = wiki_root.parent / BACKUP_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{source.stem}-{new_slug}"
    for path in changes:
        try:
            relative = path.resolve().relative_to(wiki_root.parent)
        except ValueError:
            relative = Path(*path.resolve().parts[1:])
        filesafety.safe_write(backup / relative, _read(path), overwrite=False)
    ignore = wiki_root.parent / BACKUP_DIR / ".gitignore"
    filesafety.safe_write(ignore, "*\n", overwrite=True)

    filesafety.safe_write(new_path, (preamble + new_body).replace("\n", newline), overwrite=False)
    for path, content in changes.items():
        filesafety.safe_write(path, content, overwrite=True)
    result.backup = backup
    return result

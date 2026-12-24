"""Split a big wiki page: move named sections into new pages and fix every link to them.

The new pages go in the folder named after the source (`architecture/boss.md` gives
`architecture/boss/<slug>.md`), and the source stays where it is as that folder's front page,
so links to the page as a whole don't change. Each section that is named leaves its heading
behind with a pointer, which keeps links from outside the content (code comments, bookmarks)
landing somewhere useful. A sub-section that is only such a pointer, left by an earlier split,
stays on the source when the section around it moves.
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
#: The line a split leaves under a moved heading.
_POINTER_RE = re.compile(r"^See \[[^\]]*\]\(([^)\s#]+\.md)(?:#[^)\s]*)?\)\.$")
#: Words that point at a place on the page, which a move can make wrong.
_POSITIONAL_RE = re.compile(r"\b(?:above|below|this\s+page)\b", re.IGNORECASE)
BACKUP_DIR = "split-backup"


class SplitError(ValueError):
    """A split that can't be done as asked. Nothing has been written."""


@dataclass
class NewPage:
    title: str
    sections: list[str]  # heading texts or anchors
    slug: str | None = None
    summary: str | None = None


@dataclass
class PagePlan:
    path: Path
    title: str
    sections: list[tuple[str, int]]  # (heading text, lines moved)
    has_summary: bool


@dataclass
class SplitResult:
    pages: list[PagePlan]
    links: dict[Path, int] = field(default_factory=dict)  # file -> links rewritten
    #: (page it ends up on, section, line) for each line that points by position
    positional: list[tuple[Path, str, str]] = field(default_factory=list)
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


class _Page:
    """The source page's lines and sections."""

    def __init__(self, source: Path, folder: Path, text: str):
        self.source, self.folder = source, folder.resolve()
        self.lines = text.split("\n")
        self.found = headings.parse(text)

    def end(self, head: headings.Heading) -> int:
        """The line after head's section, sub-sections included."""
        return next(
            (h.line for h in self.found if h.line > head.line and h.level <= head.level),
            len(self.lines),
        )

    def is_pointer_only(self, head: headings.Heading) -> bool:
        """True when the section and all its sub-sections say nothing but "See <moved page>"."""
        end = self.end(head)
        inner = [h for h in self.found if head.line <= h.line < end]
        for i, h in enumerate(inner):
            stop = inner[i + 1].line if i + 1 < len(inner) else end
            body = _HEADER_RE.sub("", "\n".join(self.lines[h.line + 1:stop])).strip()
            match = _POINTER_RE.match(body)
            if not match or (self.source.parent / match[1]).resolve().parent != self.folder:
                return False
        return True

    def header_lines(self) -> set[int]:
        inside, found = False, set()
        for i, line in enumerate(self.lines):
            inside = inside or line.startswith(f"<!-- {header.MARKER_NAME}:start -->")
            if inside:
                found.add(i)
                inside = not line.startswith(f"<!-- {header.MARKER_NAME}:end -->")
        return found

    def assign(self, pages: list[NewPage]) -> tuple[list[int | None], list[int], list[headings.Heading]]:
        """For each line: which new page takes it (None stays), and how many heading levels it
        is raised. Also the headings that leave a pointer behind."""
        chosen: dict[headings.Heading, int] = {}
        for number, page in enumerate(pages):
            for name in page.sections:
                head = _pick(self.found, name)
                if chosen.get(head, number) != number:
                    raise SplitError(f"'{head.text}' is given to two new pages")
                if self.is_pointer_only(head):
                    raise SplitError(
                        f"'{head.text}' only points at a page it already moved to; split that page instead"
                    )
                chosen[head] = number

        dest: list[int | None] = [None] * len(self.lines)
        shift = [0] * len(self.lines)
        tops = []
        # In page order an outer section comes before what's inside it, which then overrides.
        for head in sorted(chosen, key=lambda h: h.line):
            if dest[head.line] == chosen[head]:
                continue  # travels with the chosen section around it
            tops.append(head)
            for k in range(head.line, self.end(head)):
                dest[k], shift[k] = chosen[head], max(head.level - 2, 0)

        stays = self.header_lines()
        for h in self.found:
            if dest[h.line] is not None and self.is_pointer_only(h):
                stays.update(range(h.line, self.end(h)))
        for k in stays:
            dest[k] = None
        return dest, shift, tops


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


#: An output line and the source line it came from (None for a line the split wrote).
_Lines = list[tuple["int | None", str]]


def _join(lines: _Lines) -> str:
    return "\n".join(text for _, text in lines).rstrip("\n") + "\n"


def _positional(out: _Lines, page: _Page, path: Path, title: str) -> list[tuple[Path, str, str]]:
    """The lines of a result that point by position, each with the section it sits in."""
    heads = {h.line: h.text for h in page.found}
    # Frontmatter isn't prose.
    prose_from = next((i for i, line in enumerate(page.lines) if i and line == "---"), 0) + 1
    if page.lines[0].lstrip("\ufeff") != "---":
        prose_from = 0

    hits, section = [], title
    for n, (k, text) in enumerate(out):
        if k is None or k < prose_from:
            continue
        section = heads.get(k, section)
        here = re.sub(r"\]\([^)]*\)", "]", text)
        # "this page" can wrap: look into the next line, but only count a match starting here.
        following = out[n + 1][1] if n + 1 < len(out) else ""
        match = _POSITIONAL_RE.search(here + " " + following)
        if not match or match.start() >= len(here):
            continue
        start = max(match.start() - 50, 0)
        snippet = here[start:start + 110].strip()
        hits.append((path, section, snippet))
    return hits


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def split_page(
    *,
    wiki_root: str | Path,
    page: str,
    pages: list[NewPage],
    roots: dict[str, Path],
    dry_run: bool = False,
    today: date | None = None,
) -> SplitResult:
    """Move sections of `page` (its id, e.g. "reference/design/boss") into the new `pages`, all
    in one go, and rewrite links in every markdown file under `roots` ({name: content root}).
    A sub-section may go to a different page from the section around it. Everything is worked
    out before anything is written; files that will change are first copied to split-backup/
    beside the wiki."""
    wiki_root = Path(wiki_root).resolve()
    source = (wiki_root / (page if page.endswith(".md") else f"{page}.md")).resolve()
    if not source.is_file() or wiki_root not in source.parents:
        raise SplitError(f"no wiki page '{page}' under {wiki_root}")
    if not pages or any(not p.sections for p in pages):
        raise SplitError("every new page needs at least one --section")

    raw = _read(source)
    newline = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    folder = source.parent if source.parent.name == source.stem else source.parent / source.stem
    src = _Page(source, folder, text)

    category = folder.relative_to(wiki_root).as_posix()
    slugs = [p.slug or slugify.slugify(p.title) for p in pages]
    paths = [folder / f"{slug}.md" for slug in slugs]
    for i, path in enumerate(paths):
        if path.exists():
            raise SplitError(f"{path} already exists")
        if path in paths[:i]:
            raise SplitError(f"two new pages are both called {path.name}")

    dest, shift, tops = src.assign(pages)
    source_title = next((h.text for h in src.found if h.level == 1), source.stem)
    head_lines = {h.line for h in src.found}

    # Each new page: the template, a line back to the source, then its sections in page order.
    preambles, bodies, plans = [], [], []
    for number, spec in enumerate(pages):
        _, template = create.render_page(
            wiki_root=wiki_root, category=category, title=spec.title, slug=slugs[number],
            summary=spec.summary, today=today,
        )
        back = f"Part of [{source_title}]({_rel(source, folder)})."
        preambles.append(template.rstrip("\n") + "\n\n" + back + "\n\n")

        body: _Lines = []
        previous = None
        for k, line in enumerate(src.lines):
            if dest[k] != number:
                continue
            if previous is not None and k != previous + 1 and body[-1][1]:
                body.append((None, ""))
            body.append((k, line[shift[k]:] if k in head_lines else line))
            previous = k
        while body and not body[-1][1]:
            body.pop()
        bodies.append(body)
        moved_sections = [
            (h.text, sum(1 for k in range(h.line, src.end(h)) if dest[k] == number))
            for h in tops if dest[h.line] == number
        ]
        plans.append(PagePlan(paths[number], spec.title, moved_sections, bool(spec.summary)))

    # What stays: each named section keeps its heading and points at its new home.
    def remaining(pointers: dict[int, str]) -> _Lines:
        out: _Lines = []
        for k, line in enumerate(src.lines):
            if k in pointers:
                out += [(k, line), (None, ""), (None, pointers[k]), (None, "")]
            elif dest[k] is None:
                out.append((k, line))
        return out

    # Where every old anchor ends up. Link rewriting doesn't change headings, so read the
    # new anchors off the unrewritten results.
    moved: dict[str, tuple[Path, str]] = {}
    draft = headings.parse(_join(remaining({h.line: "x" for h in tops})))
    staying = [h for h in src.found if dest[h.line] is None or h in tops]
    for old, new in zip(staying, draft):
        moved[old.slug] = (source, new.slug)
    for number, body in enumerate(bodies):
        before = len(headings.parse(preambles[number]))
        new_anchors = headings.parse(preambles[number] + _join(body))[before:]
        for old, new in zip([h for h in src.found if dest[h.line] == number], new_anchors):
            moved[old.slug] = (paths[number], new.slug)

    retarget = _Retarget(source, moved)
    pointers = {
        h.line: f"See [{plans[dest[h.line]].title}]"
        f"({_rel(paths[dest[h.line]], source.parent)}#{moved[h.slug][1]})."
        for h in tops
    }
    stays = remaining(pointers)
    new_source, source_changes = retarget.text(_join(stays), written_in=source, now_in=source)
    stamp = (today or date.today()).isoformat()
    new_source = re.sub(r"^updated: .*$", f"updated: '{stamp}'", new_source, count=1, flags=re.M)
    new_pages = [
        preambles[n] + retarget.text(_join(body), written_in=source, now_in=paths[n])[0]
        for n, body in enumerate(bodies)
    ]

    result = SplitResult(pages=plans)
    result.positional = _positional(stays, src, source, source_title)
    for number, body in enumerate(bodies):
        result.positional += _positional(body, src, paths[number], pages[number].title)

    changes: dict[Path, str] = {source: new_source.replace("\n", newline)}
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

    backup = wiki_root.parent / BACKUP_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{source.stem}-{slugs[0]}"
    for path in changes:
        try:
            relative = path.resolve().relative_to(wiki_root.parent)
        except ValueError:
            relative = Path(*path.resolve().parts[1:])
        filesafety.safe_write(backup / relative, _read(path), overwrite=False)
    ignore = wiki_root.parent / BACKUP_DIR / ".gitignore"
    filesafety.safe_write(ignore, "*\n", overwrite=True)

    for path, content in zip(paths, new_pages):
        filesafety.safe_write(path, content.replace("\n", newline), overwrite=False)
    for path, content in changes.items():
        filesafety.safe_write(path, content, overwrite=True)
    result.backup = backup
    return result

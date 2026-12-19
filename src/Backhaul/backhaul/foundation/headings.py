"""Markdown headings and the `#anchor` each one gets, so links to a section can be checked and
rewritten.

The anchor rule is the common GitHub-style one: lower case, drop everything but letters, digits,
`_`, `-` and spaces, turn each space into `-`, and number repeats `-1`, `-2`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*)$")
_CLOSING_RE = re.compile(r"\s+#+\s*$")
_EXPLICIT_RE = re.compile(r"<a\s+(?:id|name)=[\"']([^\"']+)[\"']", re.IGNORECASE)


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    slug: str
    line: int  # index into text.split("\n")


def slug(text: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text.strip())
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def parse(text: str) -> list[Heading]:
    """Every heading in the page, in order. Frontmatter and fenced code are skipped."""
    lines = text.replace("\r\n", "\n").split("\n")
    start = 0
    if lines and lines[0].lstrip("\ufeff") == "---":
        for i in range(1, len(lines)):
            if lines[i] == "---":
                start = i + 1
                break

    found: list[Heading] = []
    seen: dict[str, int] = {}
    fence = ""
    for i in range(start, len(lines)):
        stripped = lines[i].lstrip()
        if fence:
            if stripped.startswith(fence):
                fence = ""
            continue
        if stripped.startswith(("```", "~~~")):
            fence = stripped[:3]
            continue
        match = _HEADING_RE.match(lines[i])
        if not match:
            continue
        title = _CLOSING_RE.sub("", match[2]).strip()
        base = slug(title)
        count = seen.get(base, 0)
        seen[base] = count + 1
        found.append(Heading(len(match[1]), title, f"{base}-{count}" if count else base, i))
    return found


def anchors(text: str) -> set[str]:
    """Every fragment that lands somewhere in this page: heading slugs and `<a id=...>`."""
    return {h.slug for h in parse(text)} | {a.lower() for a in _EXPLICIT_RE.findall(text)}

"""Turns a role page into a clickable deep link (foundation/claude_link.py): click it, and a new
Claude Code session opens in the desktop app, in the project folder, with a short prompt in the
input box, ready to send. The prompt has the session rename itself after the role's persona, then
read the page's "Session bootstrap prompt" section and follow it.

Extraction only looks at the first fenced code block following a "## Session bootstrap
prompt" heading (case-insensitive) — the exact shape role.md.tmpl scaffolds. A role page
without that section (or without a fenced block under it) just doesn't get a Launch link;
this is never a hard error, since plenty of legitimate role pages might not have gotten to
writing their bootstrap prompt yet.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from backhaul.foundation import claude_link
from backhaul.foundation import frontmatter as _frontmatter

_SECTION_RE = re.compile(
    r"^#{1,6}\s*session bootstrap prompt\s*$", re.IGNORECASE | re.MULTILINE
)
_FENCE_RE = re.compile(r"```(?:[^\n]*)\n(.*?)```", re.DOTALL)


def extract_bootstrap_prompt(body: str) -> str | None:
    """Return the literal text of the first fenced code block under a "## Session bootstrap
    prompt" heading, or None if that section (or a fenced block within it) isn't present.
    """
    section_match = _SECTION_RE.search(body)
    if not section_match:
        return None

    remainder = body[section_match.end():]
    fence_match = _FENCE_RE.search(remainder)
    if not fence_match:
        return None

    prompt = fence_match.group(1).strip("\n")
    return prompt or None


def build_launch_prompt(
    frontmatter: dict, role_path: str | Path, *, project_root: str | Path | None = None
) -> str:
    """The few words a Launch link puts in the input box. The page is named relative to
    `project_root`, the folder the session opens in.
    """
    name = " - ".join(
        str(frontmatter[key]) for key in ("persona", "title") if frontmatter.get(key)
    ) or Path(role_path).stem
    page = role_path if project_root is None else os.path.relpath(role_path, project_root)
    return (
        f'First, rename this session to "{name}". Then read {Path(page).as_posix()} '
        'and follow its "Session bootstrap prompt" section.'
    )


def build_launch_link(
    role_path: str | Path, *, project_root: str | Path | None = None
) -> str | None:
    """Build a role page's `claude://code/new` launch link, or return None if the page has no
    bootstrap-prompt section to launch from.

    `project_root`, if given, becomes the link's `folder`, so the session starts in the project.
    It is expected to already be a real path on this machine — pure text, no filesystem or
    network access here.
    """
    doc = _frontmatter.parse(Path(role_path))
    if extract_bootstrap_prompt(doc.body) is None:
        return None
    prompt = build_launch_prompt(doc.frontmatter, role_path, project_root=project_root)
    return claude_link.build_code_link(prompt, cwd=project_root)

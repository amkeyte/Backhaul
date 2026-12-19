"""Turns a role page's own "Session bootstrap prompt" section into a clickable deep link
(foundation/claude_link.py) — click it, and a local Claude Code session opens in the project
folder with that role's bootstrap prompt already in the input box, ready to review and send.

Extraction only looks at the first fenced code block following a "## Session bootstrap
prompt" heading (case-insensitive) — the exact shape role.md.tmpl scaffolds. A role page
without that section (or without a fenced block under it) just doesn't get a Launch link;
this is never a hard error, since plenty of legitimate role pages might not have gotten to
writing their bootstrap prompt yet.
"""

from __future__ import annotations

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


def build_launch_link(
    role_path: str | Path, *, project_root: str | Path | None = None
) -> str | None:
    """Read a role page's bootstrap prompt and build its `claude-cli://open` launch link, or
    return None if the page has no bootstrap-prompt section to launch from.

    `project_root`, if given, becomes the link's `cwd`, so the session starts in the project.
    It is expected to already be a real path on this machine — pure text, no filesystem or
    network access here.
    """
    doc = _frontmatter.parse(Path(role_path))
    prompt = extract_bootstrap_prompt(doc.body)
    if prompt is None:
        return None
    return claude_link.build_code_link(prompt, cwd=project_root)

"""Deep links into Claude Desktop and Claude Code via their respective URL schemes.

`build_cowork_link` — confirmed real and documented: https://support.claude.com/en/articles/14729294
— Claude for macOS, Windows, and Linux responds to `claude://` the way a browser responds to
`https://`. `claude://cowork/new?q=<prompt>&folder=<path>` opens a new Cowork session with the
composer prefilled and the folder attached (Claude Desktop shows a confirmation dialog before
adopting the folder — safe by design, so embedding a real path here is fine).

`build_code_link` — corrected 2026-09-27 against current docs
(https://code.claude.com/docs/en/deep-links); the original version of this function guessed at
a `claude://code/new?q=...&folder=...` scheme by symmetry with Cowork's, and was never confirmed
against documentation or wired into any role before that (BH_003 added the plumbing but nothing
ever wired the scheme up correctly end to end). The real, documented, Windows-supported scheme is
`claude-cli://open?q=<prompt>&cwd=<path>` — a *different* URL scheme (`claude-cli:`, not
`claude:`), a different host/path (`open`, not `code/new`), and a different param name (`cwd`,
not `folder`). Unlike a Cowork link, this one always opens a **local terminal session on the
machine that clicks it** — never a remote sandbox — with Claude Code already installed and the
working directory already real, so nothing needs installing or attaching first. See
modules/roles/launch.py for what that means for the preambles built around this link.

No OS-side registration needed on Backhaul's part for either scheme, unlike `editmd:`/
`openfolder:` (modules/handlers/) — Claude Desktop and Claude Code's own installers already own
these schemes (Claude Code registers `claude-cli:` the first time its CLI sends a prompt in an
interactive session on that machine). This module only builds the URL text; nothing here shells
out to anything.

Kept in foundation (not a module) for the same reason handler_uri.py is: a generic primitive
any service's renderer can use, not something specific to one module — see
migration/ARCHITECTURE.md.
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

#: Prompt text passed in Cowork's `q` is truncated by Claude Desktop to roughly 14,000
#: characters — see the support article above. Not enforced here (a caller with a too-long
#: prompt should know, not be silently truncated a second time); exposed as a constant for
#: callers/tests.
Q_TRUNCATION_LIMIT = 14_000

#: `claude-cli://open`'s `q` has a much lower, separately documented limit: 5,000 characters
#: (https://code.claude.com/docs/en/deep-links). Also not enforced here, same reasoning as
#: Q_TRUNCATION_LIMIT above — a genuinely separate constant because the two schemes' limits
#: don't match, so callers building a `code`-target prompt need this one instead.
CODE_Q_TRUNCATION_LIMIT = 5_000


def build_cowork_link(prompt: str, *, folder: str | Path | None = None) -> str:
    """Build a `claude://cowork/new` deep link that opens a new Cowork session with `prompt`
    prefilled in the composer, and `folder` attached if given.

    `folder` is expected to already be an absolute, real path for the machine that link will
    actually be clicked on — not resolved or validated here, same reasoning as
    handler_uri.build_uri's path handling (this is pure text building, no filesystem access).
    """
    url = f"claude://cowork/new?q={quote(prompt)}"
    if folder is not None:
        url += f"&folder={quote(str(folder))}"
    return url


def build_code_link(prompt: str, *, cwd: str | Path | None = None) -> str:
    """Build a `claude-cli://open` deep link that opens a local Claude Code terminal session
    with `prompt` prefilled (sent only once the person presses Enter — Claude Code never acts
    on a deep-linked prompt by itself), starting in `cwd` if given.

    `cwd` is expected to already be an absolute, real path *for the machine the link will
    actually be clicked on* — not resolved or validated here, same reasoning as
    handler_uri.build_uri's path handling (this is pure text building, no filesystem access).
    Claude Code itself rejects a `cwd` containing `..` segments or a network/UNC path when the
    link is clicked; this function doesn't duplicate that check.
    """
    url = f"claude-cli://open?q={quote(prompt)}"
    if cwd is not None:
        url += f"&cwd={quote(str(cwd))}"
    return url

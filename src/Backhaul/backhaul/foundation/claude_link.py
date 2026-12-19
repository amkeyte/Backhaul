"""Deep links into Claude Code via its `claude-cli://` URL scheme.

`claude-cli://open?q=<prompt>&cwd=<path>` opens a local terminal session on the machine that
clicks the link, with the prompt prefilled and the working directory already set. Documented at
https://code.claude.com/docs/en/deep-links.

No OS-side registration needed on Backhaul's part, unlike `editmd:`/`openfolder:`
(modules/handlers/): Claude Code registers `claude-cli:` itself, the first time its CLI sends a
prompt in an interactive session on that machine. This module only builds the URL text.

Kept in foundation (not a module) for the same reason handler_uri.py is: a generic primitive any
service's renderer can use — see migration/ARCHITECTURE.md.
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

#: `claude-cli://open`'s `q` is limited to 5,000 characters (see the page above). Not enforced
#: here (a caller with a too-long prompt should know, not be silently truncated); exposed as a
#: constant for callers/tests.
CODE_Q_TRUNCATION_LIMIT = 5_000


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

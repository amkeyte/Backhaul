"""Deep links into the Claude desktop app via its `claude://` URL scheme.

`claude://code/new?q=<prompt>&folder=<path>` opens a new Claude Code session in the desktop app
on the machine that clicks the link, with the prompt prefilled and the folder already set.
https://code.claude.com/docs/en/desktop-ssh-admin documents `claude://code/new` with its SSH
parameters; the local `folder` parameter is not documented there.

No OS-side registration needed on Backhaul's part, unlike `editmd:`/`openfolder:`
(modules/handlers/): the desktop app registers `claude:` itself. This module only builds the URL
text.

Kept in foundation (not a module) for the same reason handler_uri.py is: a generic primitive any
service's renderer can use — see migration/ARCHITECTURE.md.
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

def build_code_link(prompt: str, *, cwd: str | Path | None = None) -> str:
    """Build a `claude://code/new` deep link that opens a new Claude Code session in the desktop
    app with `prompt` prefilled (sent only once the person sends it), in `cwd` if given.

    `cwd` is expected to already be an absolute, real path *for the machine the link will
    actually be clicked on* — not resolved or validated here, same reasoning as
    handler_uri.build_uri's path handling (this is pure text building, no filesystem access).
    """
    url = f"claude://code/new?q={quote(prompt)}"
    if cwd is not None:
        url += f"&folder={quote(str(cwd))}"
    return url

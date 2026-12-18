"""Turns a role page's own "Session bootstrap prompt" section into a clickable deep link
(foundation/claude_link.py) — click it, a new session opens with that role's bootstrap prompt
already in the composer/input box, ready to review and send.

Which scheme, and what gets built around the prompt, depends entirely on `launch_target`
("cowork", the default, or "code" — see modules/roles/schema.py's LAUNCH_TARGETS and BH_003) —
the two targets need genuinely different treatment, not just a different URL prefix, because of
what each one opens:

- **cowork**: `claude://cowork/new?q=<prompt>`, opening a fresh, throwaway Cowork sandbox with
  nothing installed and no real disk access. Deliberately does NOT pass `folder=` on this link.
  Observed behavior (2026-08-11, Windows, Claude Desktop): `q` alone reliably lands in the
  composer, but `q` combined with `folder` causes the composer to flash the prefilled text and
  then silently clear itself before the user can send it — the folder-confirmation step in that
  flow appears to reset composer state. Rather than auto-attaching the folder, the project root
  (when known) is prepended as a plain line inside the prompt text itself, telling the role which
  folder it needs and to *call* its folder-request tool for it, not just mention the need in chat
  (2026-08-12: a softer "ask me to attach it" instruction was observed producing "I don't have
  access" as a conversational aside instead of invoking the tool that actually surfaces a
  permission prompt — technically compliant, but leaves the human to notice and attach it
  manually anyway). A `repo_url` preamble is prepended for the same reason: the sandbox has
  nothing installed, so it has to `pip install` Backhaul's own CLI before it can run
  bht/bhw/bhrm/bhrole at all.
- **code** (corrected 2026-09-27, see foundation/claude_link.py's module docstring for the full
  history): `claude-cli://open?q=<prompt>&cwd=<path>`, opening a **local terminal session on the
  real machine that clicks the link** — not a sandbox. `cwd` puts the session in the right
  directory directly, with no confirmation-dialog reset to work around, so there's no
  project-folder preamble line and no instruction to call a folder-request tool; the session is
  just already there. Nothing needs installing either: this is the same persistent machine the
  Backhaul CLI is presumably already installed on, not a bare sandbox, so `repo_url`/`repo_ref`
  are accepted but silently ignored for this target — there's no fresh-install problem for them
  to solve here. (A hypothetical future cloud-sandbox Claude Code target, e.g. `claude --cloud`,
  would face the same fresh-install problem Cowork does and would need its own preamble handling
  — this function doesn't attempt that; "code" here means the local, `cwd`-based launch only.)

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
    role_path: str | Path,
    *,
    project_root: str | Path | None = None,
    repo_url: str | None = None,
    repo_ref: str | None = None,
) -> str | None:
    """Read a role page's bootstrap prompt and build its launch link (`claude://cowork/new` or
    `claude-cli://open`, picked by `launch_target` — see module docstring), or return None if
    the page has no bootstrap-prompt section to launch from.

    `project_root`, `repo_url`, and `repo_ref` are expected to already be resolved for the
    machine the link will actually be clicked on — pure text, no filesystem or network access
    here. What each one does depends entirely on `launch_target`:

    - **cowork** (default): `project_root`, if given, prepends a plain-text preamble line
      naming the folder and instructing the agent to call its folder-request tool for it (see
      module docstring for why this is prose, not a `folder=` param). `repo_url`, if given,
      prepends a `pip install git+<repo_url>...` preamble so a bare sandbox can get the Backhaul
      CLI at all; `repo_ref`, if also given, pins that install to a branch/tag/commit instead of
      the remote's default branch.
    - **code**: `project_root` becomes the link's `cwd` param directly — no preamble text, no
      folder-request instruction, because a local Claude Code session already starts in that
      real directory. `repo_url`/`repo_ref` are accepted (so callers don't need an `if` around
      every call site) but silently ignored: there's no fresh-sandbox install problem for a
      local session on a machine that already has the CLI.
    """
    doc = _frontmatter.parse(Path(role_path))
    prompt = extract_bootstrap_prompt(doc.body)
    if prompt is None:
        return None
    launch_target = doc.frontmatter.get("launch_target") or "cowork"

    if launch_target == "code":
        return claude_link.build_code_link(prompt, cwd=project_root)

    if project_root is not None:
        prompt = (
            f"This role's project folder is {project_root}. If you don't already have file "
            "access to it, call your folder-request tool now to prompt me for it — don't just "
            "tell me you don't have access. Do this before reading anything.\n\n"
        ) + prompt
    if repo_url is not None:
        clone_url = repo_url[:-4] if repo_url.endswith(".git") else repo_url
        ref_suffix = f"@{repo_ref}" if repo_ref else ""
        prompt = (
            "Install the Backhaul CLI first — a fresh Cowork sandbox starts empty, so this is "
            f"needed every session:\n\n"
            f'    pip install "git+{clone_url}.git{ref_suffix}#subdirectory=src/Backhaul" --break-system-packages\n\n'
            "That gives you bht (tickets), bhw (wiki), bhrm (roadmap), bhrole (roles), and "
            "backhaul (dashboard) for this project — its config is at "
            "backhaul/config.local.json, so pass --config backhaul/config.local.json to any of "
            "those commands.\n\n"
        ) + prompt
    return claude_link.build_cowork_link(prompt)

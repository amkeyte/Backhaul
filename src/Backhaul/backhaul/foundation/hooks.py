"""The compaction reminder in a project's Claude Code settings.

A session that compacts can lose what its role told it to read. Claude Code runs the
SessionStart hooks of the folder a session starts in and adds what they print to the session,
so each project carries its own copy in `.claude/settings.json`. Only `backhaul hooks` writes
it; `backhaul refresh` just says when it is missing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backhaul.foundation.filesafety import safe_write

SETTINGS = Path(".claude") / "settings.json"
LOCAL_SETTINGS = Path(".claude") / "settings.local.json"

COMMAND = (
    "echo Compaction just happened. Re-read every file on your role sheet required-reading "
    "list now, before anything else, and say that you did."
)
# What makes a hook count as the reminder, so a project may reword the rest.
_MARK = "Re-read every file on your role sheet"


class HookError(Exception):
    """A settings file that can't be read safely. It is left as it is."""


def _load(path: Path) -> tuple[dict[str, Any], str]:
    """The settings in path and its exact text; both empty when the file isn't there."""
    if not path.exists():
        return {}, ""
    try:
        text = path.read_bytes().decode("utf-8-sig")
        settings = json.loads(text) if text.strip() else {}
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise HookError(f"{path}: not valid JSON, left as it is ({e})") from e
    if not isinstance(settings, dict):
        raise HookError(f"{path}: not a JSON object, left as it is")
    return settings, text


def _session_start(settings: dict[str, Any], path: Path) -> list:
    hooks = settings.get("hooks", {})
    entries = hooks.get("SessionStart", []) if isinstance(hooks, dict) else None
    if not isinstance(entries, list):
        raise HookError(f"{path}: \"hooks\" is not in the expected shape, left as it is")
    return entries


def _runs_on_compaction(entry: dict) -> bool:
    matcher = entry.get("matcher") or "*"
    return matcher == "*" or "compact" in str(matcher).split("|")


def _has_reminder(entries: list) -> bool:
    return any(
        _MARK in str(hook.get("command", ""))
        for entry in entries
        if isinstance(entry, dict) and _runs_on_compaction(entry)
        for hook in entry.get("hooks") or []
        if isinstance(hook, dict)
    )


def has_compact_reminder(project_root: str | Path) -> bool:
    """True when either of the project's settings files already carries the reminder."""
    for name in (SETTINGS, LOCAL_SETTINGS):
        path = Path(project_root) / name
        if _has_reminder(_session_start(_load(path)[0], path)):
            return True
    return False


def add_compact_reminder(project_root: str | Path) -> bool:
    """Add the reminder to the project's `.claude/settings.json`, keeping everything already
    there. Returns False, writing nothing, when the project already has it."""
    if has_compact_reminder(project_root):
        return False
    path = Path(project_root) / SETTINGS
    settings, text = _load(path)
    entries = _session_start(settings, path)
    entries.append({"matcher": "compact", "hooks": [{"type": "command", "command": COMMAND}]})
    settings.setdefault("hooks", {})["SessionStart"] = entries

    content = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    if "\r\n" in text:
        content = content.replace("\n", "\r\n")
    safe_write(path, content, overwrite=True)
    return True

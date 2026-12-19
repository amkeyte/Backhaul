"""Clients: the ticket prefixes a project wants to browse on their own.

config.local.json's optional `clients` maps a UID to the name shown for it and, optionally, the
wiki folder that is theirs:

    "clients": {"DSS": {"name": "DSStalker", "wiki": "dsstalker"}}

Each gets a generated <data root>/clients/<UID>/DASHBOARD.md, where the data root is the folder
holding BOARD.md and WIKI_INDEX.md, and every page that belongs to a client carries a link to its
dashboard in the header. A client's tickets and roadmap are the project's filter pages
(BOARD.html, ROADMAP.html) opened on that client. A project without `clients` gets no dashboards.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import client_registry
from .config import ConfigError

CLIENTS_DIR = "clients"
DASHBOARD_NAME = "DASHBOARD.md"
#: The filterable pages beside BOARD.md and ROADMAP_INDEX.md.
BOARD_PAGE = "BOARD.html"
ROADMAP_PAGE = "ROADMAP.html"


@dataclass(frozen=True)
class Client:
    uid: str
    name: str
    wiki: str | None = None


def get_clients(config: dict[str, Any]) -> dict[str, Client]:
    """The configured clients by UID, in the order written. Raises ConfigError on a bad shape."""
    raw = config.get("clients", {})
    if not isinstance(raw, dict):
        raise ConfigError("config \"clients\" must be an object of UID -> {name, wiki}")
    clients: dict[str, Client] = {}
    for uid, entry in raw.items():
        if not isinstance(entry, dict):
            raise ConfigError(f"config \"clients\".{uid} must be an object")
        wiki = str(entry.get("wiki") or "").strip("/") or None
        clients[uid] = Client(uid=uid, name=str(entry.get("name") or uid), wiki=wiki)
    return clients


def page_path(data_root: str | Path, uid: str, name: str) -> Path:
    return Path(data_root) / CLIENTS_DIR / uid / name


def client_for_category(clients: dict[str, Client] | None, category: str) -> Client | None:
    """The client whose wiki folder holds this category; the deepest folder wins."""
    owners = [
        c for c in (clients or {}).values()
        if c.wiki and (category == c.wiki or category.startswith(c.wiki + "/"))
    ]
    return max(owners, key=lambda c: len(c.wiki), default=None)


def crumb(client: Client, data_root: str | Path, from_dir: str | Path) -> str:
    """The header's markdown link to a client's dashboard, as seen from from_dir."""
    target = page_path(data_root, client.uid, DASHBOARD_NAME)
    rel = os.path.relpath(target, Path(from_dir)).replace(os.sep, "/")
    return f"[{client.name}]({rel})"


def client_names(clients: dict[str, Client] | None, tickets_root: str | Path) -> dict[str, str]:
    """{UID: name} for every client a project knows: its ticket registry, with the names given
    in `clients` taking over."""
    names = client_registry.load_registry(Path(tickets_root) / "client-uids.md")
    names.update({uid: c.name for uid, c in (clients or {}).items()})
    return names


def filtered(page: str | Path, uid: str, from_dir: str | Path) -> str:
    """The link from from_dir to a filter page, opened on one client."""
    rel = os.path.relpath(Path(page), Path(from_dir)).replace(os.sep, "/")
    return f"{rel}#client={uid}"

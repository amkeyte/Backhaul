"""The home page a config's `home_page` turns on: the owner writes on it, backhaul rewrites only
its header and marked section. Synthetic fixtures under tmp_path only, driven through the CLIs.
"""

import json
from pathlib import Path

import pytest

from backhaul.cli import main as backhaul_main
from backhaul.foundation import config, lint
from backhaul.services.ticket.cli import main as bht_main
from backhaul.services.wiki.cli import main as bhw_main


def _project(tmp_path: Path) -> str:
    data = tmp_path / "backhaul"
    path = tmp_path / "config.local.json"
    path.write_text(json.dumps({
        "version": "0.1.0",
        "project_name": "P",
        "home_page": "backhaul/BACKHAUL.md",
        "content_roots": {"tickets": str(data / "tickets"), "wiki": str(data / "wiki")},
        "clients": {"DSS": {"name": "DSStalker"}},
    }), encoding="utf-8")
    return str(path)


def _open(cfg: str, title: str) -> None:
    assert bht_main(["--config", cfg, "open", "--client", "DSStalker", "--uid", "DSS", "--title", title]) == 0


def test_home_page_moves_and_is_linked_from_every_page(tmp_path: Path):
    cfg = _project(tmp_path)
    _open(cfg, "One")
    assert bhw_main(["--config", cfg, "new", "--category", "meta", "--title", "Howto"]) == 0
    assert backhaul_main(["--config", cfg, "refresh"]) == 0

    home = (tmp_path / "backhaul" / "BACKHAUL.md").read_text(encoding="utf-8")
    assert not (tmp_path / "BACKHAUL.md").exists()
    assert "# P" in home
    assert "| [DSStalker](clients/DSS/DASHBOARD.md) | 1 |" in home
    assert "- [All tickets](BOARD.md) — 1 open ticket" in home
    assert "- [How to use Backhaul](wiki/meta/_index.md)" in home
    ticket = next((tmp_path / "backhaul" / "tickets").glob("DSS_001*.md")).read_text(encoding="utf-8")
    assert "[Dashboard](../BACKHAUL.md)" in ticket
    assert lint.run_lint(config.load_config(cfg), checks=["links"]) == []


def test_owner_text_survives_and_the_section_updates(tmp_path: Path):
    cfg = _project(tmp_path)
    _open(cfg, "One")
    assert backhaul_main(["--config", cfg, "dashboard"]) == 0
    page = tmp_path / "backhaul" / "BACKHAUL.md"
    text = page.read_text(encoding="utf-8").replace("# P\n", "# My mods\n\nStart with DSStalker.\n")
    page.write_text(text + "\nA closing note.\n", encoding="utf-8")

    _open(cfg, "Two")
    assert backhaul_main(["--config", cfg, "dashboard"]) == 0
    once = page.read_text(encoding="utf-8")
    assert "# My mods\n\nStart with DSStalker.\n" in once and "A closing note." in once
    assert "| [DSStalker](clients/DSS/DASHBOARD.md) | 2 |" in once
    assert once.count("<!-- bh-home:start -->") == 1

    assert backhaul_main(["--config", cfg, "dashboard"]) == 0
    assert page.read_text(encoding="utf-8") == once


def test_existing_page_without_markers_is_kept(tmp_path: Path):
    cfg = _project(tmp_path)
    page = tmp_path / "backhaul" / "BACKHAUL.md"
    page.parent.mkdir(parents=True)
    page.write_text("# Handwritten\n\nKeep me.\n", encoding="utf-8")
    assert backhaul_main(["--config", cfg, "dashboard"]) == 0
    text = page.read_text(encoding="utf-8")
    assert text.startswith("<!-- bh-header:start -->")
    assert "# Handwritten\n\nKeep me.\n" in text and "<!-- bh-home:start -->" in text


def test_bad_home_page_is_refused():
    with pytest.raises(config.ConfigError):
        config.get_home_page({"home_page": ""})

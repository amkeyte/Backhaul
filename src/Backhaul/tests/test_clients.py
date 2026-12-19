"""Client dashboards and header trails (foundation/clients.py), and the filterable board and
roadmap pages they open.

Synthetic fixtures under tmp_path only; the CLIs are driven through main() as a person would.
"""

import json
from pathlib import Path

import pytest

from backhaul.cli import main as backhaul_main
from backhaul.foundation import clients, config, frontmatter, lint
from backhaul.modules.roadmap.cli import main as bhrm_main
from backhaul.modules.roles.cli import main as bhrole_main
from backhaul.services.ticket.cli import main as bht_main
from backhaul.services.wiki.cli import main as bhw_main


def _project(tmp_path: Path, **extra) -> Path:
    data = tmp_path / "backhaul"
    cfg = {
        "version": "0.1.0",
        "project_name": "P",
        "content_roots": {k: str(data / k) for k in ("tickets", "wiki", "roadmap", "roles")},
        "enabled_modules": ["roadmap", "roles"],
        **extra,
    }
    path = tmp_path / "config.local.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def _read(tmp_path: Path, rel: str) -> str:
    return (tmp_path / rel).read_text(encoding="utf-8")


def _build(tmp_path: Path) -> Path:
    cfg = str(_project(tmp_path, clients={"DSS": {"name": "DSStalker", "wiki": "dsstalker"}, "MOD": {"name": "Shared"}}))
    assert bht_main(["--config", cfg, "open", "--client", "DSStalker", "--uid", "DSS", "--title", "Own ticket"]) == 0
    assert bht_main(["--config", cfg, "open", "--client", "Coordination", "--uid", "MOD", "--title", "Shared ticket"]) == 0
    assert bhw_main(["--config", cfg, "new", "--category", "dsstalker/design", "--title", "Page"]) == 0
    assert bhrm_main(["--config", cfg, "new", "--client", "DSStalker", "--title", "Node", "--owner", "X", "--slug", "n"]) == 0
    assert bhrole_main(["--config", cfg, "new", "--title", "Dev", "--slug", "dev", "--client", "DSS"]) == 0
    assert bhrole_main(["--config", cfg, "new", "--title", "Tools", "--slug", "tools"]) == 0
    assert backhaul_main(["--config", cfg, "refresh"]) == 0
    return Path(cfg)


def test_client_dashboard_opens_the_filter_pages_on_that_client(tmp_path: Path):
    _build(tmp_path)
    assert not (tmp_path / "backhaul" / "clients" / "DSS" / "BOARD.md").exists()  # no copies

    dash = _read(tmp_path, "backhaul/clients/DSS/DASHBOARD.md")
    assert "- [Tickets](../../BOARD.html#client=DSS): 1 open" in dash
    assert "- [Roadmap](../../ROADMAP.html#client=DSS): 1 actionable" in dash
    assert "- [Wiki](../../wiki/dsstalker/_index.md): 1 page(s)" in dash
    assert "| [Dev](../../roles/dev.md) |  | own |" in dash
    assert "| [Tools](../../roles/tools.md) |  | shared |" in dash

    shared = _read(tmp_path, "backhaul/clients/MOD/DASHBOARD.md")
    assert "- Roadmap: none yet" in shared and "- Wiki: no pages yet" in shared
    assert "[Dev]" not in shared

    home = _read(tmp_path, "BACKHAUL.md")
    assert "| [DSStalker](backhaul/clients/DSS/DASHBOARD.md) | 1 | 1 | 1 |" in home


def test_headers_trail_back_through_the_client(tmp_path: Path):
    cfg = _build(tmp_path)
    for command in (bht_main, bhw_main, bhrm_main, bhrole_main):
        assert command(["--config", str(cfg), "refresh"]) == 0
    data = tmp_path / "backhaul"

    ticket = next((data / "tickets").glob("DSS_001*.md")).read_text(encoding="utf-8")
    assert "[DSStalker](../clients/DSS/DASHBOARD.md) · [Board](../BOARD.html#client=DSS)" in ticket
    page = (data / "wiki" / "dsstalker" / "design" / "page.md").read_text(encoding="utf-8")
    assert "[DSStalker](../../../clients/DSS/DASHBOARD.md) · [Wiki](../_index.md) · [design](_index.md)" in page
    folder = (data / "wiki" / "dsstalker" / "design" / "_index.md").read_text(encoding="utf-8")
    assert "[DSStalker](../../../clients/DSS/DASHBOARD.md) · [Wiki](../_index.md) / design" in folder
    node = next((data / "roadmap").glob("RM_DSS_001*.md")).read_text(encoding="utf-8")
    assert "[DSStalker](../clients/DSS/DASHBOARD.md) · [Roadmap Index](../ROADMAP.html#client=DSS)" in node
    assert "[DSStalker](../clients/DSS/DASHBOARD.md)" in (data / "roles" / "dev.md").read_text(encoding="utf-8")
    assert "DASHBOARD" not in (data / "roles" / "tools.md").read_text(encoding="utf-8")

    broken = lint.run_lint(config.load_config(cfg), checks=["links"])
    assert broken == []


def test_without_clients_nothing_changes(tmp_path: Path):
    cfg = str(_project(tmp_path))
    assert bht_main(["--config", cfg, "open", "--client", "DSStalker", "--uid", "DSS", "--title", "Own"]) == 0
    assert backhaul_main(["--config", cfg, "refresh"]) == 0
    assert not (tmp_path / "backhaul" / "clients").exists()
    assert "## Clients" not in _read(tmp_path, "BACKHAUL.md")


def test_bad_clients_config_is_refused():
    with pytest.raises(config.ConfigError):
        clients.get_clients({"clients": ["DSS"]})
    with pytest.raises(config.ConfigError):
        clients.get_clients({"clients": {"DSS": "DSStalker"}})


def test_board_page_has_every_open_ticket_with_its_facets(tmp_path: Path):
    cfg = str(_project(tmp_path))  # no `clients`: names come from the ticket registry
    assert bht_main(["--config", cfg, "open", "--client", "DSStalker", "--uid", "DSS", "--title", "A <b> & title"]) == 0
    assert bht_main(["--config", cfg, "open", "--client", "Other", "--uid", "OTH", "--title", "Urgent", "--priority", "high"]) == 0
    assert bht_main(["--config", cfg, "open", "--client", "Other", "--uid", "OTH", "--title", "Finished"]) == 0
    assert bht_main(["--config", cfg, "close", "OTH_002"]) == 0

    page = _read(tmp_path, "backhaul/BOARD.html")
    assert '<tr data-client="DSS" data-status="open" data-priority="normal">' in page
    assert '<tr data-client="OTH" data-status="open" data-priority="high">' in page
    assert '<option value="DSS">DSStalker</option>' in page
    assert "A &lt;b&gt; &amp; title" in page and "A <b>" not in page
    assert "<td>Finished</td>" not in page  # closed tickets are not on the board
    assert "[Filter view](BOARD.html)" in _read(tmp_path, "backhaul/BOARD.md")

    assert backhaul_main(["--config", cfg, "dashboard"]) == 0
    assert "[filter](backhaul/BOARD.html)" in _read(tmp_path, "BACKHAUL.md")


def test_roadmap_page_marks_each_node_state(tmp_path: Path):
    cfg = str(_project(tmp_path))
    new = ["--config", cfg, "new", "--client", "DSStalker", "--owner", "X"]
    assert bhrm_main(new + ["--title", "First", "--slug", "a"]) == 0
    assert bhrm_main(new + ["--title", "Second", "--slug", "b", "--depends-on", "RM_DSS_001"]) == 0
    assert bhrm_main(["--config", cfg, "index"]) == 0

    page = _read(tmp_path, "backhaul/ROADMAP.html")
    assert '<tr data-client="DSS" data-state="actionable unfinished">' in page
    assert '<tr data-client="DSS" data-state="blocked unfinished">' in page
    assert "<td>RM_DSS_001</td>" in page  # what the second one waits on
    assert 'data-default="unfinished"' in page
    assert "[Filter view](ROADMAP.html)" in _read(tmp_path, "backhaul/ROADMAP_INDEX.md")

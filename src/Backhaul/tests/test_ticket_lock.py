"""Tests for ticket locks: the `bht lock`/`unlock` tag, what it stops, and the write lock that
makes two `bht` commands take turns. The last tests run real processes, since that is the case
the write lock exists for.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from backhaul.cli import main as backhaul_main
from backhaul.foundation import filesafety, frontmatter
from backhaul.services.ticket import lock
from backhaul.services.ticket.cli import main

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfg(tmp_path: Path) -> Path:
    path = tmp_path / "config.local.json"
    path.write_text(json.dumps({
        "version": "0.1.0",
        "content_roots": {
            "tickets": str(tmp_path / "data" / "tickets"),
            "wiki": str(tmp_path / "data" / "wiki"),
        },
        "enabled_modules": [],
    }), encoding="utf-8")
    return path


def _run(cfg: Path, *args: str) -> int:
    return main(["--config", str(cfg), *args])


def _ticket(cfg: Path, name: str = "GEN_001") -> Path:
    return next((cfg.parent / "data" / "tickets").glob(f"{name}*.md"))


def _open(cfg: Path, title: str = "Fix it", *extra: str) -> None:
    assert _run(cfg, "open", "--client", "General", "--uid", "GEN", "--title", title, *extra) == 0


def _board(cfg: Path) -> str:
    return (cfg.parent / "data" / "BOARD.md").read_text(encoding="utf-8")


def test_lock_tags_the_ticket_and_shows_on_both_boards(cfg: Path):
    _open(cfg)
    assert "locked" not in _ticket(cfg).read_text(encoding="utf-8")

    assert _run(cfg, "lock", "GEN_001", "--by", "Jeff") == 0

    fm = frontmatter.parse(_ticket(cfg)).frontmatter
    assert fm["locked_by"] == "Jeff"
    assert isinstance(fm["locked_at"], str) and len(fm["locked_at"]) == len("2026-12-23 22:15")
    assert "| [Locked: Jeff] Fix it |" in _board(cfg)
    assert "[Locked: Jeff] Fix it" in (cfg.parent / "data" / "BOARD.html").read_text(encoding="utf-8")


def test_unlock_takes_the_tag_and_the_board_mark_off(cfg: Path):
    _open(cfg)
    before = _ticket(cfg).read_bytes()
    _run(cfg, "lock", "GEN_001", "--by", "Jeff")
    assert _run(cfg, "unlock", "GEN_001", "--by", "jeff") == 0
    assert _ticket(cfg).read_bytes() == before
    assert "Locked" not in _board(cfg)
    assert _run(cfg, "unlock", "GEN_001", "--by", "Jeff") == 0  # nothing to do is not a failure


@pytest.mark.parametrize("command", [
    ["log", "GEN_001", "--entry", "Walter: mine"],
    ["status", "GEN_001", "blocked"],
    ["close", "GEN_001"],
    ["unlock", "GEN_001", "--by", "Walter"],
    ["lock", "GEN_001", "--by", "Walter"],
])
@pytest.mark.parametrize("name", [None, "Walter"])
def test_a_locked_ticket_refuses_everybody_else(cfg: Path, capsys, command: list[str], name: "str | None"):
    _open(cfg)
    _run(cfg, "lock", "GEN_001", "--by", "Jeff")
    before = _ticket(cfg).read_bytes()
    capsys.readouterr()

    extra = ["--by", name] if name and "--by" not in command else []
    assert _run(cfg, *command, *extra) == 1

    assert "locked by Jeff since" in capsys.readouterr().out
    assert _ticket(cfg).read_bytes() == before


def test_the_holder_can_still_log_and_set_status(cfg: Path):
    _open(cfg)
    _run(cfg, "lock", "GEN_001", "--by", "Jeff")
    assert _run(cfg, "log", "GEN_001", "--by", "Jeff", "--entry", "Jeff: half done") == 0
    assert _run(cfg, "status", "GEN_001", "in-progress", "--by", "Jeff") == 0
    doc = frontmatter.parse(_ticket(cfg))
    assert "Jeff: half done" in doc.body
    assert (doc.frontmatter["status"], doc.frontmatter["locked_by"]) == ("in-progress", "Jeff")


def test_the_holder_closing_a_ticket_unlocks_it(cfg: Path):
    _open(cfg)
    _run(cfg, "lock", "GEN_001", "--by", "Jeff")
    assert _run(cfg, "close", "GEN_001", "--by", "Jeff") == 0
    fm = frontmatter.parse(_ticket(cfg)).frontmatter
    assert fm["status"] == "done"
    assert "locked_by" not in fm and "locked_at" not in fm


def test_the_same_name_cannot_take_a_lock_twice(cfg: Path, capsys):
    """Two sessions can run under one persona."""
    _open(cfg)
    assert _run(cfg, "lock", "GEN_001", "--by", "Curtis") == 0
    assert _run(cfg, "lock", "GEN_001", "--by", "Curtis") == 1
    assert "already locked by Curtis" in capsys.readouterr().out


def test_force_takes_off_a_lock_left_behind(cfg: Path, capsys):
    _open(cfg)
    _run(cfg, "lock", "GEN_001", "--by", "Jeff")
    assert _run(cfg, "unlock", "GEN_001", "--force") == 0
    assert "was locked by Jeff since" in capsys.readouterr().out
    assert _run(cfg, "log", "GEN_001", "--entry", "Walter: free again") == 0


def test_a_lock_needs_a_name(cfg: Path):
    _open(cfg)
    for args in (["lock", "GEN_001"], ["lock", "GEN_001", "--by", "  "], ["unlock", "GEN_001"]):
        with pytest.raises(SystemExit):
            _run(cfg, *args)
    with pytest.raises(ValueError):
        lock.tag(" ")


def test_open_can_lock_the_new_ticket(cfg: Path):
    _open(cfg, "Big one", "--lock-by", "Walter")
    assert frontmatter.parse(_ticket(cfg)).frontmatter["locked_by"] == "Walter"
    assert "[Locked: Walter] Big one" in _board(cfg)


def test_refresh_leaves_a_locked_ticket_alone(cfg: Path, capsys):
    _open(cfg, "One")
    _open(cfg, "Two")
    _run(cfg, "lock", "GEN_001", "--by", "Jeff")
    held = _ticket(cfg)
    held.write_text(held.read_text(encoding="utf-8").replace("[Board](", "[Board](stale"), encoding="utf-8")
    before = held.read_bytes()
    assert _run(cfg, "refresh") == 0
    out = capsys.readouterr().out
    assert held.read_bytes() == before
    assert "left 1 locked ticket(s) alone: GEN_001_one.md (Jeff since" in out
    assert "refreshed 1 ticket(s)" in out


def test_open_refuses_a_title_an_unfinished_ticket_has(cfg: Path, capsys):
    _open(cfg, "Fix it")
    args = ["open", "--client", "General", "--title"]
    assert _run(cfg, *args, " fix IT ") == 1
    assert "GEN_001_fix-it.md is unfinished and has the same title" in capsys.readouterr().out
    assert len(list(_ticket(cfg).parent.glob("GEN_*.md"))) == 1

    assert _run(cfg, "open", "--client", "Other", "--uid", "OTH", "--title", "Fix it") == 0
    _run(cfg, "close", "GEN_001")
    assert _run(cfg, *args, "Fix it") == 0
    assert _ticket(cfg, "GEN_002").exists()


# --- the write lock -------------------------------------------------------------------------


def test_exclusive_gives_up_after_the_timeout_and_frees_on_exit(tmp_path: Path):
    path = tmp_path / "x.lock"
    with filesafety.exclusive(path):
        with pytest.raises(filesafety.BusyError, match="try again"):
            with filesafety.exclusive(path, timeout=0.1):
                pass
    with pytest.raises(KeyError):
        with filesafety.exclusive(path):
            raise KeyError
    with filesafety.exclusive(path, timeout=0):
        pass


def test_a_killed_process_does_not_leave_the_write_lock_held(tmp_path: Path):
    path = tmp_path / "x.lock"
    code = (
        "import sys, time\n"
        "from backhaul.foundation import filesafety\n"
        "with filesafety.exclusive(sys.argv[1]):\n"
        "    print('held', flush=True)\n"
        "    time.sleep(60)\n"
    )
    child = subprocess.Popen([sys.executable, "-c", code, str(path)], cwd=_PACKAGE_ROOT, stdout=subprocess.PIPE)
    try:
        assert child.stdout.readline().strip() == b"held"
        with pytest.raises(filesafety.BusyError):
            with filesafety.exclusive(path, timeout=0.1):
                pass
    finally:
        child.kill()
        child.wait()
        child.stdout.close()
    with filesafety.exclusive(path, timeout=5):
        pass


def test_a_busy_write_lock_is_a_clean_failure(cfg: Path, capsys, monkeypatch):
    _open(cfg)

    def busy(_root):
        raise filesafety.BusyError("busy, try again")

    monkeypatch.setattr(lock, "writing", busy)
    assert _run(cfg, "close", "GEN_001") == 1
    assert "FAIL: busy" in capsys.readouterr().err
    assert backhaul_main(["--config", str(cfg), "refresh"]) == 1


#: Runs `bht` with one function made to take half a second longer. That function sits between the
#: read and the write, so without the write lock processes started together are sure to overlap.
_SLOWED = """
import importlib, sys, time
from backhaul.services.ticket.cli import main
module, name = sys.argv[1].rsplit(".", 1)
module = importlib.import_module(module)
real = getattr(module, name)
def slowed(*args, **kwargs):
    result = real(*args, **kwargs)
    time.sleep(0.5)
    return result
setattr(module, name, slowed)
sys.exit(main(sys.argv[2:]))
"""


def _spawn(cfg: Path, slow: str, *args: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-c", _SLOWED, slow, "--config", str(cfg), *args],
        cwd=_PACKAGE_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )


def _finish(children: list[subprocess.Popen]) -> list[tuple[int, str]]:
    return [(c.returncode, out) for c in children for out in [c.communicate(timeout=60)[0]]]


def test_tickets_opened_at_once_get_their_own_numbers(cfg: Path):
    _open(cfg, "First")
    done = _finish([
        _spawn(cfg, "backhaul.foundation.identity.next_number",
               "open", "--client", "General", "--title", f"Parallel {n}")
        for n in range(3)
    ])
    assert [rc for rc, _ in done] == [0] * 3, done
    numbers = sorted(p.name[:7] for p in _ticket(cfg).parent.glob("GEN_*.md"))
    assert numbers == ["GEN_001", "GEN_002", "GEN_003", "GEN_004"]
    assert all(f"Parallel {n} |" in _board(cfg) for n in range(3))


def test_log_entries_written_at_once_are_all_kept(cfg: Path):
    _open(cfg)
    done = _finish([
        _spawn(cfg, "backhaul.foundation.body_log.append_log_entry", "log", "GEN_001", "--entry", f"entry {n}")
        for n in range(3)
    ])
    assert [rc for rc, _ in done] == [0] * 3, done
    body = frontmatter.parse(_ticket(cfg)).body
    assert all(f"entry {n}\n" in body for n in range(3))


def test_only_one_of_several_sessions_gets_the_lock(cfg: Path):
    _open(cfg)
    done = _finish([
        _spawn(cfg, "backhaul.services.ticket.lock.take", "lock", "GEN_001", "--by", f"S{n}") for n in range(3)
    ])
    assert sorted(rc for rc, _ in done) == [0, 1, 1], done


def test_refresh_only_writes_tickets_that_change(cfg: Path, monkeypatch):
    _open(cfg, "One")
    _open(cfg, "Two")
    stale = _ticket(cfg, "GEN_002")
    stale.write_text(stale.read_text(encoding="utf-8").replace("[Board](", "[Board](stale"), encoding="utf-8")
    written = []
    real = frontmatter.write
    monkeypatch.setattr(frontmatter, "write", lambda doc: (written.append(doc.path.name), real(doc)))
    assert _run(cfg, "refresh") == 0
    assert written == ["GEN_002_two.md"]
    assert "stale" not in stale.read_text(encoding="utf-8")

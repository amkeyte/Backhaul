"""`backhaul hooks` and the refresh note about it, on synthetic tmp_path projects."""

import json
from pathlib import Path

import pytest

from backhaul.cli import main
from backhaul.foundation import hooks


def _project(tmp_path: Path, *, roles: bool = True) -> tuple[Path, str]:
    data = tmp_path / "backhaul"
    content_roots = {"tickets": str(data / "tickets"), "wiki": str(data / "wiki")}
    if roles:
        content_roots["roles"] = str(data / "roles")
    for folder in content_roots.values():
        Path(folder).mkdir(parents=True, exist_ok=True)
    cfg = data / "config.local.json"
    cfg.write_text(
        json.dumps({
            "version": "0.1.0",
            "content_roots": content_roots,
            "enabled_modules": ["roles"] if roles else [],
        }),
        encoding="utf-8",
    )
    return tmp_path, str(cfg)


def _write_settings(root: Path, settings: object, name: str = "settings.json") -> Path:
    path = root / ".claude" / name
    path.parent.mkdir(exist_ok=True)
    text = settings if isinstance(settings, str) else json.dumps(settings)
    path.write_bytes(text.encode("utf-8"))
    return path


def test_hooks_adds_the_reminder_and_a_second_run_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    root, cfg = _project(tmp_path)

    assert main(["--config", cfg, "hooks"]) == 0
    path = root / ".claude" / "settings.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "hooks": {"SessionStart": [
            {"matcher": "compact", "hooks": [{"type": "command", "command": hooks.COMMAND}]}
        ]}
    }
    assert "added" in capsys.readouterr().out

    before = path.read_bytes()
    assert main(["--config", cfg, "hooks"]) == 0
    assert path.read_bytes() == before
    assert "nothing changed" in capsys.readouterr().out


def test_hooks_keeps_what_the_settings_already_hold(tmp_path: Path):
    root, cfg = _project(tmp_path)
    other = {"matcher": "compact", "hooks": [{"type": "command", "command": "echo mine"}]}
    stop = [{"hooks": [{"type": "command", "command": "echo bye"}]}]
    path = _write_settings(root, json.dumps(
        {"model": "x", "hooks": {"SessionStart": [other], "Stop": stop}}, indent=2
    ).replace("\n", "\r\n"))

    assert main(["--config", cfg, "hooks"]) == 0

    settings = json.loads(path.read_text(encoding="utf-8"))
    assert settings["model"] == "x"
    assert settings["hooks"]["Stop"] == stop
    assert settings["hooks"]["SessionStart"][0] == other
    assert len(settings["hooks"]["SessionStart"]) == 2
    assert path.read_bytes().count(b"\n") == path.read_bytes().count(b"\r\n")


@pytest.mark.parametrize("name", ["settings.json", "settings.local.json"])
def test_hooks_leaves_a_reworded_reminder_alone(tmp_path: Path, name: str):
    root, cfg = _project(tmp_path)
    mine = _write_settings(root, {"hooks": {"SessionStart": [{
        "matcher": "clear|compact",
        "hooks": [{"type": "command", "command": "echo Re-read every file on your role sheet."}],
    }]}}, name)
    before = mine.read_bytes()

    assert main(["--config", cfg, "hooks"]) == 0

    assert mine.read_bytes() == before
    assert sorted(p.name for p in mine.parent.iterdir()) == [name]


def test_a_reminder_that_never_runs_on_compaction_does_not_count(tmp_path: Path):
    root, _ = _project(tmp_path)
    _write_settings(root, {"hooks": {"SessionStart": [{
        "matcher": "startup", "hooks": [{"type": "command", "command": hooks.COMMAND}],
    }]}})

    assert not hooks.has_compact_reminder(root)


@pytest.mark.parametrize("broken", ["{ not json", "[]", '{"hooks": []}'])
def test_hooks_leaves_a_settings_file_it_cannot_read(
    tmp_path: Path, broken: str, capsys: pytest.CaptureFixture[str]
):
    root, cfg = _project(tmp_path)
    path = _write_settings(root, broken)

    assert main(["--config", cfg, "hooks"]) == 1

    assert path.read_text(encoding="utf-8") == broken
    assert "left as it is" in capsys.readouterr().err


def test_refresh_notes_a_missing_reminder_without_writing_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    root, cfg = _project(tmp_path)

    assert main(["--config", cfg, "refresh"]) == 0
    assert "has no compaction reminder" in capsys.readouterr().out
    assert not (root / ".claude").exists()

    main(["--config", cfg, "hooks"])
    capsys.readouterr()
    assert main(["--config", cfg, "refresh"]) == 0
    assert "compaction reminder" not in capsys.readouterr().out


def test_refresh_is_quiet_without_roles_and_survives_a_broken_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    root, cfg = _project(tmp_path / "plain", roles=False)
    assert main(["--config", cfg, "refresh"]) == 0
    assert "compaction reminder" not in capsys.readouterr().out

    root, cfg = _project(tmp_path / "broken")
    _write_settings(root, "{ not json")
    assert main(["--config", cfg, "refresh"]) == 0
    assert "left as it is" in capsys.readouterr().err

"""`bhw split` (services/wiki/split.py) and the `anchors` lint check. Synthetic fixtures under
tmp_path only, driven through the CLIs.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from backhaul.foundation import config, headings, lint
from backhaul.services.wiki.cli import main as bhw_main

BIG = """---
id: design/boss
category: design
slug: boss
title: Boss
summary: The boss.
keywords: null
status: draft
updated: '2026-01-01'
---

# Boss

## Scope

See [abilities](#abilities), [spawn](#spawn) and [rules](rules.md).

## Abilities

Back to [scope](#scope). Read [rules](rules.md#limits).

### The `Recovery` ability -- it heals

Text. See [abilities](#abilities).

## Spawn

Heals with [recovery](#the-recovery-ability----it-heals), [again](boss.md#abilities).

```
## not a heading
```
"""


def _project(tmp_path: Path, *, crlf: bool = False) -> str:
    data = tmp_path / "backhaul"
    (data / "wiki" / "design").mkdir(parents=True)
    (data / "tickets").mkdir()
    newline = "\r\n" if crlf else "\n"
    (data / "wiki" / "design" / "boss.md").write_text(BIG, encoding="utf-8", newline=newline)
    (data / "wiki" / "design" / "rules.md").write_text(
        "---\ncategory: design\nslug: rules\ntitle: Rules\nstatus: draft\n---\n\n# Rules\n\n## Limits\n\n"
        "[heals](boss.md#the-recovery-ability----it-heals) [whole](boss.md) [spawn](boss.md#spawn)\n",
        encoding="utf-8",
    )
    (data / "tickets" / "A_001_x.md").write_text(
        "See [it](../wiki/design/boss.md#abilities).\n", encoding="utf-8"
    )
    path = tmp_path / "config.local.json"
    path.write_text(json.dumps({
        "version": "0.1.0",
        "content_roots": {"tickets": str(data / "tickets"), "wiki": str(data / "wiki")},
    }), encoding="utf-8")
    return str(path)


def _split(cfg: str, *extra: str) -> int:
    return bhw_main(["--config", cfg, "split", "design/boss", "--title", "Boss abilities",
                     "--slug", "abilities", "--section", "Abilities", *extra])


def test_split_moves_the_section_and_fixes_every_link(tmp_path: Path):
    cfg = _project(tmp_path)
    assert _split(cfg) == 0
    wiki = tmp_path / "backhaul" / "wiki" / "design"
    new = (wiki / "boss" / "abilities.md").read_text(encoding="utf-8")
    old = (wiki / "boss.md").read_text(encoding="utf-8")

    assert "Part of [Boss](../boss.md)." in new
    assert "## Abilities" in new and "### The `Recovery` ability -- it heals" in new
    assert "[scope](../boss.md#scope)" in new and "[rules](../rules.md#limits)" in new
    assert "[abilities](#abilities)" in new

    assert "## Abilities\n\nSee [Boss abilities](boss/abilities.md#abilities).\n\n## Spawn" in old
    assert "Recovery` ability -- it heals" not in old
    assert "[abilities](boss/abilities.md#abilities), [spawn](#spawn)" in old
    assert "[recovery](boss/abilities.md#the-recovery-ability----it-heals)" in old
    assert "[again](boss/abilities.md#abilities)" in old

    rules = (wiki / "rules.md").read_text(encoding="utf-8")
    assert "[heals](boss/abilities.md#the-recovery-ability----it-heals) [whole](boss.md) [spawn](boss.md#spawn)" in rules
    ticket = (tmp_path / "backhaul" / "tickets" / "A_001_x.md").read_text(encoding="utf-8")
    assert "(../wiki/design/boss/abilities.md#abilities)" in ticket

    loaded = config.load_config(cfg)
    assert lint.run_lint(loaded, checks=["anchors"]) == []
    assert "Start here: [Boss](../boss.md)" in (wiki / "boss" / "_index.md").read_text(encoding="utf-8")

    kept = next((tmp_path / "backhaul" / "split-backup").glob("*/wiki/design/boss.md"))
    assert kept.read_text(encoding="utf-8") == BIG


def test_dry_run_and_bad_names_write_nothing(tmp_path: Path, capsys):
    cfg = _project(tmp_path)
    boss = tmp_path / "backhaul" / "wiki" / "design" / "boss.md"
    before = boss.read_bytes()
    assert _split(cfg, "--dry-run") == 0
    assert "would rewrite" in capsys.readouterr().out
    assert _split(cfg, "--section", "Nowhere") == 1
    assert "no section 'Nowhere'" in capsys.readouterr().err
    assert boss.read_bytes() == before
    assert not (boss.parent / "boss").exists()
    assert not (tmp_path / "backhaul" / "split-backup").exists()


def test_split_keeps_crlf_and_can_go_again(tmp_path: Path):
    cfg = _project(tmp_path, crlf=True)
    assert _split(cfg) == 0
    wiki = tmp_path / "backhaul" / "wiki" / "design"
    assert bhw_main(["--config", cfg, "split", "design/boss", "--title", "Spawning", "--section", "spawn"]) == 0
    # The source keeps its line endings; the new pages are normalized by their header refresh.
    assert b"\n" not in (wiki / "boss.md").read_bytes().replace(b"\r\n", b"")
    assert "[spawn](boss/spawning.md#spawn)" in (wiki / "rules.md").read_text(encoding="utf-8")
    loaded = config.load_config(cfg)
    assert lint.run_lint(loaded, checks=["anchors"]) == []
    # No home page is built here, so the headers' Dashboard link is the only one that may miss.
    assert [f for f in lint.run_lint(loaded, checks=["links"]) if "BACKHAUL.md" not in f.message] == []


def test_anchor_check_finds_a_missing_section(tmp_path: Path):
    cfg = _project(tmp_path)
    (tmp_path / "backhaul" / "tickets" / "A_002_y.md").write_text(
        "[gone](../wiki/design/boss.md#gone)\n[old](../wiki/design/boss.md#older) <!-- historical-link -->\n",
        encoding="utf-8",
    )
    findings = lint.run_lint(config.load_config(cfg), checks=["anchors"])
    assert [f.message for f in findings] == ["missing section -> '../wiki/design/boss.md#gone'"]


def test_heading_anchors():
    text = "# A\n## B -- c\n## B -- c\n## [Link](x.md) and `code`\n<a id=\"Here\"></a>\n"
    assert headings.anchors(text) == {"a", "b----c", "b----c-1", "link-and-code", "here"}


def _wiki(tmp_path: Path) -> Path:
    return tmp_path / "backhaul" / "wiki" / "design"


def _clean(cfg: str) -> None:
    loaded = config.load_config(cfg)
    assert lint.run_lint(loaded, checks=["anchors"]) == []
    assert [f for f in lint.run_lint(loaded, checks=["links"]) if "BACKHAUL.md" not in f.message] == []


def _sub_first(cfg: str) -> int:
    """Split A: just the sub-section, out of the section around it."""
    return bhw_main(["--config", cfg, "split", "design/boss", "--title", "Recovery", "--section",
                     "the-recovery-ability----it-heals"])


def test_pointer_left_by_an_earlier_split_stays_behind(tmp_path: Path):
    cfg = _project(tmp_path)
    assert _sub_first(cfg) == 0
    assert bhw_main(["--config", cfg, "split", "design/boss", "--title", "Boss abilities", "--slug",
                     "abilities", "--section", "Abilities"]) == 0
    boss = (_wiki(tmp_path) / "boss.md").read_text(encoding="utf-8")
    abilities = (_wiki(tmp_path) / "boss" / "abilities.md").read_text(encoding="utf-8")

    assert "Recovery` ability" not in abilities and "See [Recovery]" not in abilities
    assert (
        "## Abilities\n\nSee [Boss abilities](boss/abilities.md#abilities).\n\n"
        "### The `Recovery` ability -- it heals\n\n"
        "See [Recovery](boss/recovery.md#the-recovery-ability----it-heals).\n"
    ) in boss
    _clean(cfg)  # includes an outside link's anchor still being on the source


def test_a_pointer_cannot_be_moved_again(tmp_path: Path, capsys):
    cfg = _project(tmp_path)
    assert _sub_first(cfg) == 0
    capsys.readouterr()
    assert bhw_main(["--config", cfg, "split", "design/boss", "--title", "Again", "--section",
                     "the-recovery-ability----it-heals"]) == 1
    assert "only points at a page it already moved to" in capsys.readouterr().err


ALL_AT_ONCE = (
    "split", "design/boss",
    "--title", "Boss abilities", "--slug", "abilities", "--summary", "What it can do.", "--section", "Abilities",
    "--title", "Recovery", "--section", "the-recovery-ability----it-heals",
    "--title", "Spawning", "--section", "Spawn",
)


def test_several_pages_in_one_run_with_a_sub_section_elsewhere(tmp_path: Path, capsys):
    cfg = _project(tmp_path)
    assert bhw_main(["--config", cfg, *ALL_AT_ONCE, "--dry-run"]) == 0
    preview = capsys.readouterr().out
    assert not (_wiki(tmp_path) / "boss").exists()
    assert bhw_main(["--config", cfg, *ALL_AT_ONCE]) == 0
    real = capsys.readouterr().out
    # The preview is the run: same pages, sections and link count.
    assert preview.replace("would ", "").split("OK:")[0] == real.split("OK:")[0]

    folder = _wiki(tmp_path) / "boss"
    abilities = (folder / "abilities.md").read_text(encoding="utf-8")
    recovery = (folder / "recovery.md").read_text(encoding="utf-8")
    spawning = (folder / "spawning.md").read_text(encoding="utf-8")
    boss = (_wiki(tmp_path) / "boss.md").read_text(encoding="utf-8")

    assert "Recovery` ability" not in abilities
    assert "## The `Recovery` ability -- it heals" in recovery
    assert "See [abilities](abilities.md#abilities)." in recovery
    assert "[recovery](recovery.md#the-recovery-ability----it-heals)" in spawning
    assert "[again](abilities.md#abilities)" in spawning
    assert "### The `Recovery` ability -- it heals\n\nSee [Recovery](boss/recovery.md#" in boss
    _clean(cfg)


def test_one_section_for_two_pages_is_refused(tmp_path: Path, capsys):
    cfg = _project(tmp_path)
    assert bhw_main(["--config", cfg, "split", "design/boss", "--title", "A", "--section", "Spawn",
                     "--title", "B", "--section", "spawn"]) == 1
    assert "given to two new pages" in capsys.readouterr().err
    assert not (_wiki(tmp_path) / "boss").exists()


def test_lines_that_point_by_position_are_listed(tmp_path: Path, capsys):
    cfg = _project(tmp_path)
    boss = _wiki(tmp_path) / "boss.md"
    text = boss.read_text(encoding="utf-8")
    text = text.replace("## Scope\n\n", "## Scope\n\nA loss, below.\n\nAnd the rest of this\npage.\n\n")
    text = text.replace("Text. See", "As said above \u2192 see [below](rules.md). See")
    boss.write_text(text, encoding="utf-8")

    assert _split(cfg, "--dry-run") == 0
    out = capsys.readouterr().out
    assert "check 3 line(s) that point by position" in out
    assert 'design/boss.md, "Scope": A loss, below' in out
    assert 'design/boss.md, "Scope": And the rest of this' in out  # "this page" wrapped
    assert 'design/boss.md, "Scope": page.' not in out
    assert 'design/boss/abilities.md, "The `Recovery` ability -- it heals": As said above' in out

    # A console that can't show the arrow must not fail the run.
    done = subprocess.run(
        [sys.executable, "-m", "backhaul.services.wiki.cli", "--config", cfg, "split", "design/boss",
         "--title", "Boss abilities", "--section", "Abilities", "--dry-run"],
        capture_output=True, cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert done.returncode == 0, done.stderr
    assert b"As said above ?" in done.stdout


def test_missing_summary_is_warned(tmp_path: Path, capsys):
    cfg = _project(tmp_path)
    assert _split(cfg, "--dry-run") == 0
    assert "design/boss/abilities.md has no --summary" in capsys.readouterr().err
    assert _split(cfg, "--summary", "Said.", "--dry-run") == 0
    assert "--summary" not in capsys.readouterr().err


def test_the_documented_undo_restores_everything(tmp_path: Path):
    cfg = _project(tmp_path)
    data = tmp_path / "backhaul"
    before = {p: p.read_bytes() for p in data.rglob("*.md")}
    assert bhw_main(["--config", cfg, *ALL_AT_ONCE]) == 0

    backup = next(p for p in (data / "split-backup").iterdir() if p.is_dir())
    shutil.copytree(backup, data, dirs_exist_ok=True)
    for name in ("abilities", "recovery", "spawning"):
        (_wiki(tmp_path) / "boss" / f"{name}.md").unlink()
    assert bhw_main(["--config", cfg, "index"]) == 0

    assert {p: p.read_bytes() for p in before} == before
    assert not (_wiki(tmp_path) / "boss" / "_index.md").exists()


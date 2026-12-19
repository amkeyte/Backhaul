"""`bhw split` (services/wiki/split.py) and the `anchors` lint check. Synthetic fixtures under
tmp_path only, driven through the CLIs.
"""

import json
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

---
id: BH_029
uid: BH
number: 29
client: BH
status: done
title: 'repo_ref: pin role Launch links to a non-default branch'
context: null
priority: normal
opened: '2026-09-05'
closed: '2026-09-05'
---

<!-- board:start -->
<!-- board:end -->

## Summary

Every role's Launch link, when `repo_url` is configured, prepends a `pip install
"git+<repo_url>.git#subdirectory=src/Backhaul" --break-system-packages` line — but with no ref
parameter, that install always resolves to the remote's default branch (typically `master`).
There was no way to point every role at an unreleased branch (e.g. `dev`) while it's being
tested, without either merging early or hand-editing generated links (which get overwritten on
the next `bhrole index`/`refresh` anyway, since the install line is generated fresh every time
and never written back into the role page's own body). User request: pin all roles under
mcRepos's FrontierMode client to the `dev` branch instead of `master`.

## Suggested direction

Add an optional `repo_ref` config field, project-wide (same scope as `repo_url` — not per-role
or per-client, since there's no override mechanism for either today). When set, append
`@<repo_ref>` to the clone URL before the `#subdirectory=...` fragment. When unset, behavior is
byte-for-byte unchanged (git/pip resolve their own default branch, as before).

## Log

- 2026-09-05: Fixed. Added `foundation/config.py::get_repo_ref()` accessor alongside the existing
  `get_repo_url()`. Added `repo_ref` to `config/config.schema.json`. Threaded a `repo_ref:
  str | None = None` parameter through `modules/roles/launch.py::build_launch_link()` (appends
  `@<repo_ref>` to the clone URL when both `repo_url` and `repo_ref` are set; no-op otherwise) and
  through `modules/roles/index.py`'s `_row` → `_render_table` → `render_index` → `build_index`
  chain. Wired `_config.get_repo_ref(cfg)` into all 3 call sites in `modules/roles/cli.py`
  (`_cmd_new`, `_cmd_index`, `_cmd_refresh`) and into `backhaul/cli.py::_cmd_refresh`. Documented
  in `wiki/meta/bhrole.md`'s "Getting the CLI into a fresh session" section (new "Pinning a branch
  other than the default (repo_ref)" subsection, plus a correction to the neighboring paragraph
  that previously assumed `origin/master` unconditionally). Added 3 tests
  (`test_build_launch_link_pins_repo_ref_when_given`,
  `test_build_launch_link_ignores_repo_ref_without_repo_url`,
  `test_build_index_launch_link_pins_repo_ref_when_given`) plus 2 accessor tests
  (`test_get_repo_ref_uses_explicit_value`, `test_get_repo_ref_none_when_absent`). Full suite:
  415 passed (was 410; +5 net new tests), zero regressions.
- 2026-09-05: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

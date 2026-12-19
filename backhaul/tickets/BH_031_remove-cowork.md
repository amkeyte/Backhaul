---
id: BH_031
uid: BH
number: 31
client: BH
status: done
title: Remove Cowork support
context: Cowork is not used. Drop its launch target and the sandbox path plumbing.
priority: high
opened: '2026-12-19'
closed: '2026-12-19'
---

<!-- board:start -->
<!-- board:end -->

## Summary

Remove Cowork support

## Log

- 2026-12-19: Editable install run (2026-12-19): the installed CLIs now run the working tree, and the leftover launch_target lines are removed from the mcRepos role pages.
- 2026-12-19: Removed Cowork support (owner request). Gone: the cowork launch target and `launch_target` field/flag, the folder-request and pip-install preambles, `repo_url`/`repo_ref`/`host_root` config keys, `BACKHAUL_LOCAL_ROOT`, `foundation/host_paths.py`, `tests/conftest.py`. roles module 0.1.0 -> 0.2.0. Leftover config keys and `launch_target` frontmatter are ignored, not errors.

  Docs updated: README and its wiki copy, config schema, meta pages, Backhaul Dev role; in mcRepos (gitignored, no history) the role pages' CLI access wording, meta bhrole/bht/bhw, and config. Old tickets, design pages, migration/ and intake/ left as history.

  Verified: full suite 378 passed, 3 skipped (the 4 earlier Windows failures were tests of the sandbox path check, now using relative paths).

  Still open: the installed CLI copy predates this and still defaults to Cowork until reinstalled. Keep `launch_target: code` in mcRepos role pages until then.
- 2026-12-19: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

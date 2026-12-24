---
id: BH_032
uid: BH
number: 32
client: BH
status: done
title: Roles templates not packaged
context: Non-editable installs lack role.md.tmpl, so bhrole new fails. Add it to package-data.
priority: normal
opened: '2026-12-19'
closed: '2026-12-19'
---

<!-- board:start -->
<!-- board:end -->

## Summary

Roles templates not packaged

## Log

- 2026-12-19: Leia: fixed with mcRepos BKHL_018. pyproject.toml ships modules/roles templates, a new test checks every template and script is package data, and bhrole new works from a built wheel. Suite 417 passed, 3 skipped.
- 2026-12-19: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

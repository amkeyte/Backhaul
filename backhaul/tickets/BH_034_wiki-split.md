---
id: BH_034
uid: BH
number: 34
client: BH
status: done
title: Split wiki pages, check anchors
context: bhw split moves sections and fixes links. Lint checks section anchors.
priority: normal
opened: '2026-12-19'
closed: '2026-12-19'
---

<!-- board:start -->
<!-- board:end -->

## Summary

Split wiki pages, check anchors

## Log

- 2026-12-19: Leia: built at the owner's word (2026-12-19, 'Build both'). bhw split moves named sections of a page into a folder named after it, leaves each heading with a pointer, rewrites links in every content root including the #section, and copies every file it changes to backhaul/split-backup/ first. A page beside a folder now counts as its landing page. backhaul lint gained an anchors check. Wiki service 0.3.0. Suite 398 passed, 3 skipped. Tried on a copy of mcRepos, splitting frontiermode/architecture/boss four ways: 954 lines down to 353, 130 links rewritten, no original line lost, no new broken link or section. The real boss page is not split, its owner is the FrontierMode architect.
- 2026-12-19: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

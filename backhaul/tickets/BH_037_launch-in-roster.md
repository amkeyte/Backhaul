---
id: BH_037
uid: BH
number: 37
client: BH
status: done
title: Launch links back in the roster
context: ROLES_LAUNCH.md is gone, the Launch column sits beside Edit in ROLES_INDEX.md.
priority: normal
opened: '2026-12-23'
closed: '2026-12-23'
---

<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

<!-- See backhaul/wiki/meta/bht.md for ticket conventions: title <= ~40 chars, context <= ~100
     chars -- BOARD.md renders both as table cells. Put real detail in this body (a Summary
     section, your own section, or the Log), not in the frontmatter context field. -->

## Summary

Launch links back in the roster

## Log

- 2026-12-23: Jeff: committed at the owner's word (2026-12-23, "commit and push the Backhaul changes"). MCMods has its roster rebuilt and its ROLES_LAUNCH.md deleted.
- 2026-12-23: Jeff: built at the owner's word (2026-12-23, "I'd like them on the main roles page next to the edits please"). They moved out in eca7ee9 because each link carried a whole prompt, 53 KB in all. A link is now a short pointer to the role page, so the roster stays small. launch_path and the second page are removed. Rosters rebuilt for mcRepos and Backhaul and their ROLES_LAUNCH.md deleted. MCMods picks it up at its next refresh, and its old ROLES_LAUNCH.md can then be deleted. Docs: README, overview copy, meta/bhrole. Not committed.
- 2026-12-23: Ticket opened.

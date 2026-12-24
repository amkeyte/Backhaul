---
id: BH_036
uid: BH
number: 36
client: BH
status: done
title: Ticket locks
context: bht lock and unlock, commands take turns, no duplicate numbers or titles.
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

Ticket locks

## Log

- 2026-12-23: Jeff: committed at the owner's word (2026-12-23, "commit and push the Backhaul changes"). The rule is on meta/bht and in every active role's startup prompt, in mcRepos and MCMods.
- 2026-12-23: Jeff: built at the owner's word (2026-12-23, "put a lock tag and CLI action to put a lock on editing, and maybe creating new tickets so they don't get double written"). bht lock and bht unlock tag a ticket (locked_by, locked_at), both boards show [Locked: name], and log, status, close and lock refuse anyone else. bht open --lock-by opens it locked. Every bht command that writes, and the board step of backhaul refresh, holds tickets/.bht.lock while it works, so two sessions can't mint one number or lose a log entry. bht open refuses a title an unfinished ticket of the same client has. bht refresh now writes only tickets that change (782 tickets, 11 s down to 2.5 s) and leaves locked ones alone. Suite 443 passed, 3 skipped. The five race tests were seen to fail with the write lock disabled. Docs: README, overview copy, meta/bht. Known gaps: an editor is not stopped, only the tag warns, bhw split still rewrites links in a locked ticket, and bhrm new has no write lock. Not committed.
- 2026-12-23: Ticket opened.

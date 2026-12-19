---
id: BH_033
uid: BH
number: 33
client: BH
status: in-progress
title: Client dashboards and nested wiki
context: Design agreed, not built. Nested wiki indexes, then client dashboards, then
  a new home page.
priority: normal
opened: '2026-12-19'
closed: null
---

<!-- board:start -->
<!-- board:end -->

## Summary

Let the owner drill down through a Backhaul install and keep track of where they are: a home
page, one dashboard per client, and a wiki browsed folder by folder. A single list of 100 pages
is unusable by a person.

A **client** here is what a ticket prefix stands for (`DSS`, `FRO`). "Project" already means a
whole install.

Only generated pages change. No ticket, wiki page or roadmap file moves.

## Design

### Three levels

```
Home                       the owner's instructions, plus one row per client
├─ <client> dashboard
│    ├─ Tickets            only that client's tickets
│    ├─ Roadmap            only that client's graph
│    ├─ Wiki               only that client's pages
│    └─ Team               the client's roles, plus the shared roles
├─ Shared dashboard        cross-client work (MCMods: MOD)
├─ All tickets             the full board, as now
└─ How to use Backhaul
```

- The header on every page becomes a clickable trail, e.g. `MCMods · DSStalker · Wiki · design`.
- Each client gets one config entry naming its wiki folder.
- A role page names its client. A role that names none is shared.
- The full board stays, because roles find their `[For <name>]` rows across all clients.

### Nested wiki

Every wiki folder gets its own generated index page: a link up, the folder's hand-written
landing page if it has one, its subfolders with a page count each, and only the pages directly
in it. It works at any depth.

For scale, mcRepos on 2026-12-19: 119 pages in one 42 KB index, and the largest single folder
holds 24.

### The home page

In MCMods, `BACKHAUL.md` sits outside the repo (only `backhaul/` is versioned), so its home page
moves inside `backhaul/`. The owner writes instructions directly in that page, and the
generator rewrites only a marked section holding the client table. Other installs keep the
current location unless they change the setting.

## Order of work

1. Nested wiki indexes. Helps mcRepos right away.
2. Client dashboards and the header trail.
3. The new home page.

## Log

- 2026-12-19: Leia: step 1 of 3 built (nested wiki indexes) at the owner's word (2026-12-19, 'Start the wiki indexes'). bhw now writes WIKI_INDEX.md as top-level folders, a generated _index.md per folder and WIKI_ALL.md with every page; lint ignores the generated folder pages; wiki service 0.2.0. Suite 383 passed, 3 skipped. Regenerated Backhaul, MCMods and mcRepos, where every page is listed exactly once. Page headers still show the category as plain text; clickable trails come with step 2.
- 2026-12-19: Leia: design agreed with the owner in chat and recorded here at their word
  ("Yes, record it"). Title was "Subsections for wiki and roadmaps". Nothing built; building
  needs the owner's go-ahead.
- 2026-12-19: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

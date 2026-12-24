---
id: meta/bhw
category: meta
slug: bhw
title: BHW — Wiki Conventions
summary: Wiki page ID scheme, slug convention, and CLI cheatsheet.
keywords: null
status: draft
updated: '2026-12-19'
---

<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../../BACKHAUL.md) · [Wiki Index](../../WIKI_INDEX.md) · [meta](_index.md)
<!-- bh-header:end -->

# BHW — Wiki Conventions

Wiki page ID scheme, slug convention, and CLI cheatsheet.

BHW (`bhw`) is the category-based wiki — no numbering, the path itself is the identity.

## ID scheme

A page's ID is `<category>/<slug>` (e.g. `reference/conventions/wiki-style`). Categories can be
nested (`reference/conventions`) — each segment becomes a real subfolder. There's no registry
and no counter, unlike BHT: two pages never collide unless they'd share the exact same
category + slug.

## Filenames and --slug

By default the slug is the title, slugified. Pass `--slug <code>` for a short, hand-picked
filename instead:

```
bhw new --category reference --title "How the Cartridge Mechanism Actually Works" --slug cartridge
```

## Status

`draft` -> `verified` / `published` — informational only. Unlike BHT's ticket status, nothing
here gates whether a page is indexed; all statuses are listed.

## Title length

The index pages render each page's title as a table column — same reasoning as BHT's length
standard (see `meta/bht.md`). Target title length ≤ ~40 characters; let `summary` carry the
detail instead.

## Index pages

The wiki is browsed as a tree, so nobody has to read one long list:

- `WIKI_INDEX.md` lists the top-level folders with their page counts.
- Each folder has a generated `_index.md`: its landing page, its subfolders with page counts, and
  only the pages directly in it. Never edit one; a `_index.md` you write by hand is left alone.
- `WIKI_ALL.md` holds every page in one list. Search it to find a page; drill down to browse.

A folder's **landing page** is a hand-written page named after it (`satchel/satchel.md`, or
`_satchel.md`). A page beside the folder with its name (`satchel.md` next to `satchel/`) counts
too. Its summary also describes the folder in the list above it.

In page headers each category folder links to its index. A page in a client's wiki folder
trails back through that client's dashboard instead (see [backhaul.md](backhaul.md)).

## Splitting a big page

`bhw split` moves sections of a page into new pages and fixes every link to them:

```
bhw split design/boss --title "Boss abilities" --section "Abilities" --title "Boss lifecycle" --section "Spawn" --section "How a boss ends" --dry-run
```

Each `--title` starts a new page, and the `--slug`, `--summary` and `--section` after it belong to
that page. Plan the whole division in one run: `--dry-run` then previews exactly what will happen,
and writes nothing.

- A section is named by its heading or its `#anchor`, and takes its sub-sections with it. Name a
  sub-section under another `--title` to send it somewhere else.
- The new pages go in the folder named after the source (`design/boss/abilities.md`), and
  `design/boss.md` stays put as that folder's front page, so links to the page as a whole don't
  change.
- Each section you name stays behind as its heading and a "See ..." line. A later split that
  moves the section around one of these leaves it where it is. Sub-headings that moved along
  inside a named section leave nothing, so a link to one from outside the content (a code
  comment, a bookmark) lands at the top of the front page.
- Links in every content root are rewritten, including the `#section` part.
- The run lists lines that say "above", "below" or "this page", in moved and remaining text, for
  you to check. It changes no wording.
- It warns about a new page with no `--summary`, since the folder index shows that column.

A real run first copies every file it will change to `backhaul/split-backup/`. To undo: copy that
run's folder back over `backhaul/`, delete the new pages, run `bhw index`, and remove the new
folder if it is left empty. Undo several runs newest first.

## Cross-references: use real relative links, not double brackets

**Always link with standard markdown — `[Title](relative/path.md)` — resolved relative to the
file doing the linking.** That's the only form guaranteed to be clickable, everywhere, no matter
what renders the file.

Earlier in this project, a double-bracket convention (wrapping a wiki page's slug in two
open-brackets and two close-brackets, borrowed from Obsidian-style wikilinks) spread across
wiki pages, tickets, and roadmap nodes as a lightweight way to reference a wiki page by its
`slug`. It was treated as acceptable on the theory that it was a non-clickable "semantic marker"
by design. In practice this was wrong: it doesn't render as a link in any plain markdown viewer
(it isn't standard Markdown at all), so every one of these ended up reported as "not linking
reliably" regardless of whether the slug it named actually existed. All instances found in
`wiki/` have been converted to real relative links; instances in `tickets/`/`roadmap/` may still
need the same conversion — check before trusting one you find there.

A second, sharper failure mode from the same convention: two independent sessions used it to
reference a **role** (the PM role, the Architect role) rather than a wiki page. Roles live in a
different content root (BHRole) with their own slugs, so that didn't just fail to render — it
pointed at nothing. A real relative link (e.g. `[PM](../../roles/pm.md)`) doesn't have this
failure mode, because it's an actual path, checkable by existence, not a name looked up in a
slug table that may or may not be the right one.

If you genuinely want a non-navigational tag (rare — most of the time you want the reader to be
able to click through), just say so in prose rather than using bracket syntax that looks like a
broken link.

## CLI cheatsheet

```
bhw new --category <cat> --title "..." [--slug code] [--summary "..."] [--status draft]
bhw index [--output PATH] [--category <prefix>] [--title "..."]   # --category or --output writes one flat list instead
bhw split <page> (--title "..." [--slug code] [--summary "..."] --section "..." ...)... [--dry-run]
bhw refresh                 # recompute breadcrumbs + rebuild the indexes
bhw seed-meta [--category meta]   # install this project's canonical module-usage pages into another project
bhw projects
```

`--project <name>` / `--config <path>` selects the project, same as BHT.

## Related pages

- [BHT — Ticket Conventions](../meta/bht.md)
- [BHRM — Roadmap Conventions](../meta/bhrm.md)
- [BHRole — Agent Role Conventions](../meta/bhrole.md)
- [Backhaul — Cross-Service Command Conventions](../meta/backhaul.md)

---
id: meta/bht
category: meta
slug: bht
title: BHT — Ticket Conventions
summary: Ticket ID scheme, slug convention, and CLI cheatsheet.
keywords: null
status: draft
updated: '2026-12-23'
---

<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../../BACKHAUL.md) · [Wiki Index](../../WIKI_INDEX.md) · [meta](_index.md)
<!-- bh-header:end -->

# BHT — Ticket Conventions

Ticket ID scheme, slug convention, and CLI cheatsheet.

BHT (`bht`) is the passdown ticket system — one open item per file, rolled up into a live
`BOARD.md`.

## ID scheme

Every ticket ID is `<UID>_<NNN>` (e.g. `ARR_001`) — a client's short code plus a sequential
number, scoped per UID. The UID is looked up or auto-minted from `--client` the first time a
client is seen (via this project's `client-uids.md`), or set explicitly with `--uid`.

## Filenames and --slug

A ticket's filename is `<ID>_<slug>.md`. By default the slug is the title, slugified
(`Clean the car` -> `clean-the-car`). Pass `--slug <code>` to use a short code instead when the
title is long or you want an easy-to-reference filename:

```
bht open --client Arryn --title "Replace the roof antenna and check the mounting bracket" --slug antenna
```

Either way the value is sanitized (lowercased, spaces/punctuation stripped) before it lands in
the filename.

## Lifecycle

`open` -> `in-progress` | `blocked` -> `done`. Only `done` tickets drop off `BOARD.md` — they
stay on disk, just excluded from the live board.

## Locks

Lock a ticket before you edit its file by hand, and unlock it when you are done:

```
bht lock FRO_496 --by Jeff
bht unlock FRO_496 --by Jeff
```

The lock is a tag in the ticket's frontmatter (`locked_by`, `locked_at`), and the board shows
`[Locked: Jeff]` in front of the title. Read the ticket again after you lock it, since it may have
changed just before.

**A ticket somebody else has locked is theirs until they unlock it.** `bht log`, `status`, `close`
and `lock` refuse it. An editor doesn't, so look for `locked_by` before you edit a ticket's file.

- While you hold the lock, add `--by <your name>` to `bht log`, `status` and `close`. Closing the
  ticket unlocks it.
- A second `bht lock` fails even with the same name, because two sessions can run under one persona.
- `bht open ... --lock-by Jeff` opens a ticket already locked, to write its body before anyone else
  touches it.
- `bht refresh` leaves a locked ticket's file alone and says so.
- A lock has no time limit. If the session that took it is over, `bht unlock <id> --force` takes it
  off. Check `locked_at` first, and ask the owner if you can't tell.

You don't need a lock to run a single `bht` command: commands wait for each other by themselves, so
two sessions can't get the same ticket number or lose a log entry. Open tickets with `bht open`, not
by making the file yourself, or that no longer holds.

`bht open` refuses a title that an unfinished ticket of the same client already has. Use the ticket
it names, or pick another title.

## Length standard (2026-08-11)

`BOARD.md` renders `title` and `context` as table columns — long values wrap awkwardly in a
standard browser window and make the whole board harder to scan. Target: **title ≤ ~40
characters, context ≤ 100 characters.** Context is the harder limit; title is a softer
guideline (a couple characters over is fine, doubling it isn't). If the real detail doesn't fit,
put it in the ticket body (the `## Summary`/`## Log` sections, which aren't length-constrained)
and link out from context rather than cramming it into the table cell — e.g. "Full scope: see
ticket body" or a link to a wiki plan doc. This isn't CLI-enforced (`bht open` won't stop you
going over); it's a human convention, same as the roadmap-slug guidance in `bhrm.md`.

## CLI cheatsheet

```
bht open --client <name> --title "..." [--uid X] [--slug code] [--context "..."] [--priority high] [--lock-by NAME]
bht lock <id-or-prefix> --by NAME
bht unlock <id-or-prefix> --by NAME | --force
bht status <id-or-prefix> <in-progress|blocked|open> [--by NAME]
bht log <id-or-prefix> --entry "..." [--entry-file PATH] [--by NAME]
bht close <id-or-prefix> [--by NAME]
bht board [--output PATH]
bht refresh                 # recompute Board/Folder links against this machine's real paths
bht projects                # list config/projects.json entries
```

`--project <name>` (or `--config <path>`) selects which project's tickets/board this touches. Omit
both and `bht` searches upward from the current directory for a project's own
`backhaul/config.local.json` (like `git` finds `.git`) — so running a bare command from anywhere
inside a project just works. Falls back to this checkout's own default config only if that search
finds nothing (the case of running Backhaul directly against its own source, which lives at a
different relative path — `config/config.local.json`, not `backhaul/config.local.json`).

## Related pages

- [BHW — Wiki Conventions](../meta/bhw.md)
- [BHRM — Roadmap Conventions](../meta/bhrm.md)
- [BHRole — Agent Role Conventions](../meta/bhrole.md)
- [Backhaul — Cross-Service Command Conventions](../meta/backhaul.md)

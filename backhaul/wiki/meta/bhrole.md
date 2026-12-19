---
id: meta/bhrole
category: meta
slug: bhrole
title: BHRole — Agent Role Conventions
summary: Role page ID scheme, why bootstrap prompts must stay evergreen, the Launch
  link mechanism, and CLI cheatsheet.
keywords: null
status: draft
updated: '2026-12-19'
---

<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../../BACKHAUL.md) · [Wiki Index](../../WIKI_INDEX.md) · [meta](_index.md)
<!-- bh-header:end -->

# BHRole — Agent Role Conventions

Role page ID scheme, why bootstrap prompts must stay evergreen, the Launch link mechanism, and
CLI cheatsheet.

BHRole (`bhrole`) is the agent-role module — optional, gated by `enabled_modules`. Each project
using it curates its own short, hand-named list of role pages (PM, Architect, Dev, QA, ...) —
who's on the team, what they own, and a paste-in session bootstrap prompt for standing up a
fresh agent session in that role.

## Roles are not status pages — point at one, don't become one

**A role file describes a stable job description, not what's happening right now.** It's
tempting to bake in whatever's true today — "read these three specific files," "X is currently
in draft, that's your first task," "as of 2026-08-11, Y was removed" — because it feels helpful
in the moment. It rots immediately: the next time this role gets launched, the bootstrap prompt
still says to read files that may be resolved, closed, renamed, or gone, and nobody's job is to
remember to go back and edit the role file when that happens.

The fix: **role files point at `BACKHAUL.md`** (the root status point — Work Board, Wiki Index,
Roadmap, Team, all in one place) **instead of duplicating what's in it.** A bootstrap prompt
should say "read BACKHAUL.md and follow its links" and "check the Wiki Index for anything marked
`draft` in a category you own," not "read `fixture.md`, it's draft as of today." The former is
evergreen — it stays correct no matter what's actually draft or open when the role is next
launched. The latter is a snapshot with an expiration date.

This means `BACKHAUL.md` itself has to actually be current, which is the other half of this:
**run `backhaul dashboard` as part of any refresh, not just `bht`/`bhw`/`bhrm`/`bhrole`
individually.** Refreshing the sub-indexes without refreshing the root dashboard is how
`BACKHAUL.md` silently goes stale while everything underneath it looks fine.

What's fine to keep in a role file: authority boundaries, what the role does in general terms,
who it hands off to, and *links* to specific tickets/wiki pages/roadmap nodes when a human
explicitly assigns one for the session ("I will tell you which" — a placeholder, not a filled-in
answer). What doesn't belong: dated narratives, "as of" status snapshots, or anything that would
need active maintenance to stay true.

## ID scheme

A role's ID is just its `slug` (e.g. `qa`, `dev-test`) — no numbering, no category nesting, no
shared registry file, unlike BHT/BHW/BHRM. A project's role set is a short, hand-curated list,
not a growing tree, so the ceremony a registry buys elsewhere isn't worth it here. Filenames are
`<roles_root>/<slug>.md`.

## The Launch link

Every role page can carry a `## Session bootstrap prompt` heading followed by a fenced code
block with the literal paste-in text for that role. `bhrole index`/`refresh` extract that block
verbatim and build a `claude-cli://open?q=<prompt>&cwd=<project_root>` link. Clicking it opens a
local Claude Code session in the project folder with the bootstrap prompt already in the input box;
nothing is sent until you press Enter. A role page with no bootstrap-prompt section just gets no
Launch link, never a hard error. The links are on `ROLES_LAUNCH.md`, beside the roster.

Keep the prompt short: `q` is limited to 5,000 characters. The scheme is documented at
https://code.claude.com/docs/en/deep-links.

Keep the fenced block as the literal text you want pasted in; don't wrap it in extra prose,
since `bhrole` extracts it byte-for-byte.

## Status vocabulary

`active` — currently staffed/in use. `retired` — kept on file but not currently launched.
Informational only, same as BHW; nothing gates on it.

## Title length

`ROLES_INDEX.md` renders each role's title as a table column — same reasoning as BHT's length
standard (see `meta/bht.md`). Role titles are short by nature ("PM", "Architect", "Lead Dev"),
so this rarely comes up, but the same ≤ ~40 character target applies if a role ever gets a
longer name.

## Frontmatter fields

`slug`, `title` (required); `client` (the UID a role belongs to, omit for a shared role),
`persona`, `purpose`, `authority`, `reports_to`, `status`
(`active`/`retired`), `updated`. Only `active`
roles count toward the dashboard's `Team` line.

## CLI cheatsheet

```
bhrole new --title "..." [--slug slug] [--persona name] [--purpose "..."] [--authority "..."] [--reports-to slug] [--client UID] [--status active|retired]
bhrole index [--output PATH] [--title "..."]   # rebuild ROLES_INDEX.md
bhrole refresh                                  # recompute headers + rebuild the roster
bhrole projects
```

`--project <name>` / `--config <path>` selects the project. Every subcommand except `projects`
refuses to run if `"roles"` isn't in that project's `enabled_modules`.

## Related pages

- [BHT — Ticket Conventions](../meta/bht.md)
- [BHW — Wiki Conventions](../meta/bhw.md)
- [BHRM — Roadmap Conventions](../meta/bhrm.md)
- [Backhaul — Cross-Service Command Conventions](../meta/backhaul.md)

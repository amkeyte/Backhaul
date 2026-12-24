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

- 2026-12-19: Leia: reworked from an Architect session's feedback the owner passed on (2026-12-19). (1) A sub-section that is only a pointer now stays on the source when its parent moves, tested. (2) One run makes several pages, each --title starting one, and a sub-section may go elsewhere than its parent, tested, the dry run matches the run. (3) Lines saying above, below or this page are listed, nothing is rewritten, tested. (4) Declined, a more compact form of the pointer headings. A heading is the only anchor every viewer resolves, raw HTML anchors would depend on the owner's viewer keeping them, which was not checked. Pointer headings can be deleted by hand once nothing outside links to them. (5) A page without --summary is warned about, tested. Suite 405 passed, 3 skipped. Reproduced on copies of mcRepos both as two runs and as one, lint findings identical before and after, documented undo restores every file, leaving only an empty folder. Known gap, unchanged, sub-headings that move with a named section leave no pointer, so outside links to them land at the top of the front page.
- 2026-12-19: Leia: built at the owner's word (2026-12-19, 'Build both'). bhw split moves named sections of a page into a folder named after it, leaves each heading with a pointer, rewrites links in every content root including the #section, and copies every file it changes to backhaul/split-backup/ first. A page beside a folder now counts as its landing page. backhaul lint gained an anchors check. Wiki service 0.3.0. Suite 398 passed, 3 skipped. Tried on a copy of mcRepos, splitting frontiermode/architecture/boss four ways: 954 lines down to 353, 130 links rewritten, no original line lost, no new broken link or section. The real boss page is not split, its owner is the FrontierMode architect.
- 2026-12-19: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

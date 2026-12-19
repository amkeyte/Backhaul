---
id: BH_030
uid: BH
number: 30
client: BH
status: done
title: 'Cowork Windows sandbox: silent Plan9 share-mount failure (KB5124008)'
context: 'Symptom: device_bash (and any shell tool routed through the Windows Cowork
  sandbox VM) fails on every command, including trivial ones, with: "sandbox-helper:
  no Plan9 drive shares mounted under /mnt/.virtiofs-root/shared". File-based tools
  (list/stage/commit) keep working; only the shell is affected.


  The VM itself boots cleanly -- cowork_vm_node.log shows [VM:steps] add_plan9_shares
  completed with no error, network CONNECTED, SDK installed, API reachable -- but
  the guest never actually receives the mounted share. The host-side call reports
  success without doing anything (confirmed by direct log inspection, not just inference).


  Cause: a Windows cumulative update breaking Hyper-V Plan9 share-attach. Confirmed
  instance: KB5124008 (Windows 11 24H2/25H2, x64). A matching case was community-reported
  against KB5124012 on ARM64. App-level remedies -- Claude Desktop relaunch, full
  OS reboot alone, re-enabling Windows Hypervisor Platform, resetting vm_bundles --
  do NOT fix it on their own, since the VM boot already succeeds end to end; the break
  is in the OS Plan9-attach servicing, not app or VM state.


  Fix: uninstall the offending KB (wusa /uninstall /kb:5124008, or Settings > Windows
  Update > Update History; fall back to DISM Remove-Package if wusa cannot find it)
  and reboot. Pause Windows Update afterward or it silently reinstalls the same KB
  next cycle.


  Diagnosis path for next time: the Electron app main.log only shows that a command
  was dispatched, not why it failed. The actual failure detail is in cowork_vm_node.log
  (same logs folder), specifically the [VM:steps] add_plan9_shares and [vm-stderr
  oneshot-] lines around a failed command.


  For the wiki: worth a runbook entry once this is confirmed stable, written as a
  symptom/cause/fix reference, not an incident narrative.'
priority: normal
opened: '2026-09-09'
closed: '2026-12-19'
---

<!-- board:start -->
<!-- board:end -->

## Summary

Cowork Windows sandbox: silent Plan9 share-mount failure (KB5124008)

## Log

- 2026-12-19: Closed as moot: the owner no longer uses Cowork (see BH_031). The symptom and fix above stay here if it is ever needed.
- 2026-09-09: Ticket opened.
<!-- bh-header:start -->
**Backhaul** — [Dashboard](../../BACKHAUL.md) · [Board](../BOARD.md) · [Folder](openfolder:///C:/_local/source/Backhaul)
<!-- bh-header:end -->

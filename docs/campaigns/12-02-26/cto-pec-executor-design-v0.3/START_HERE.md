# Hosted Program Execution: design pack v0.3

**Date:** 2026-12-02 · **Author:** master CTO session `session_0144YsS5THiynBxq3ho8BE6b` · **Status:** DESIGN, NOT FROZEN,
NO GRANT. Nothing here authorizes a purchase, an install, a deploy, a credential, a merge or a run.

v0.3 is a delta on `docs/campaigns/12-01-26/cto-pec-executor-design-v0.2/` (on `main` since #1346). v0.2 stays as
written, checksums intact. Where v0.3 and v0.2 disagree, v0.3 is the current proposal; where v0.3 is silent, v0.2 stands.

## Owner's goal

"Using Deepseek inside Claude Code cli to Cut spend and keep production going around the clock", with Program
Execution in Cursor-Governance on a host (owner, 2026-12-02).

## Read order

| File | What it holds |
| --- | --- |
| [DESIGN.md](DESIGN.md) | The converged design: what changes from v0.2 and why, the build order, what is unproven |
| [DECISIONS.yaml](DECISIONS.yaml) | Every decision by id: locked by the owner, proposed, or open, with who decides |
| [EVIDENCE.md](EVIDENCE.md) | What was verified against the code (file and line) and what was only run or only read |
| [CHANGES_FROM_V0.2.md](CHANGES_FROM_V0.2.md) | The v0.2 statements this pack corrects or supersedes |

## The three things to know

1. **The blocker is the Claude Code CLI bootstrap, not the host.** A Claude Code CLI worker in a clean container cannot
   work in this repository today: the governance gates fail closed because nothing installs governance there. The
   repair lane is `CLI-BOOTSTRAP` (owner decisions CLI-BOOTSTRAP and BOOTSTRAP-SEPARATE). Until it lands, neither a
   cloud pre-pilot nor a host can run a governed worker.
2. **Round the clock means pull, not push.** The host drains a queue of approved plan files; no Claude session has to
   stay awake to dispatch.
3. **Whether a DeepSeek-backed worker passes audit here is unproven.** One pre-pilot ran and was stopped by the gate
   before it changed anything. Everything else in this pack is engineering; that is the bet.

## Not converged

This pack cannot be frozen until the owner answers HX1, HX3, HX5 and HX7 in [DECISIONS.yaml](DECISIONS.yaml).

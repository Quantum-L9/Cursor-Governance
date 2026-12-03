# Hosted Program Execution: design pack v0.3

**Date:** 2026-12-02 · **Author:** master CTO session `session_0144YsS5THiynBxq3ho8BE6b` · **Status:** DESIGN, NOT FROZEN,
NO GRANT. Nothing here authorizes a purchase, an install, a deploy, a credential, a merge, a run, or the sending of
source to a provider. A decision quoted here is evidence of what was said; it grants nothing by being quoted.

v0.3 is a delta on `docs/campaigns/12-01-26/cto-pec-executor-design-v0.2/` (on `main` since #1346). v0.2 stays as
written, checksums intact. Where v0.3 and v0.2 disagree, v0.3 is the current proposal; where v0.3 is silent, v0.2 stands.

It was audited once before publication by an independent reader that checked the cited lines, the v0.2 statements and
the owner's quotations; its findings are applied in this text.

## Owner's goal

"Using Deepseek inside Claude Code cli to Cut spend and keep production going around the clock", with Program
Execution in Cursor-Governance on a host (owner, 2026-12-02).

## Read order

| File | What it holds |
| --- | --- |
| [DESIGN.md](DESIGN.md) | The proposal: what changes from v0.2 and why, roles, build order, what is unproven |
| [DECISIONS.yaml](DECISIONS.yaml) | By id: carried from v0.2, said by the owner on 2026-12-02, proposed by the master, and open |
| [EVIDENCE.md](EVIDENCE.md) | Each claim graded READ (from the code), RUN (executed) or TOLD (reported, not checked) |
| [CHANGES_FROM_V0.2.md](CHANGES_FROM_V0.2.md) | The v0.2 statements this pack changes or corrects |

## The three things to know

1. **The first work is the Claude Code CLI bootstrap, not the host.** No supported entry installs governance on a
   machine that is not a hosted session (EVIDENCE section 2), and in the one pre-pilot attempt, made outside the
   governed path, a worker in a clean container was stopped by the gates at its first edit. The repair lane is
   `CLI-BOOTSTRAP`. Until it lands, no governed worker run outside a hosted session has been shown possible.
2. **Round the clock means pull, not push.** The host drains a queue of approved plan files; no Claude session has to
   stay awake to dispatch.
3. **Whether a DeepSeek-backed worker passes audit here is unproven.** Everything else in this pack is engineering;
   that is the bet.

## Not converged

This pack cannot be frozen until the owner answers HX1, HX5-REST, HX7 and HX9 (HX2, HX3 and part of HX5 answered 2026-12-03) in
[DECISIONS.yaml](DECISIONS.yaml).

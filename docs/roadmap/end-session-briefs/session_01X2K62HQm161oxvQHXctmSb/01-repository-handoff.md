# End-session brief 1 of 3: repository handoff (ci-core-analyze-01)

Session `session_01X2K62HQm161oxvQHXctmSb` · role: sub-CTO of campaign ci-core-analyze-01 (Cursor-Governance, l9-ci-core, l9-ci-sdk) · master: `session_01X2K62LK1ZCrB8z9G62ncGo` · peer: Master CTO 2 `session_01X2K62Fs9h9Pq28LecUkEFs` · written 2026-12-08 ~21:20Z under OPERATOR HALT [M-163] ("Halt work usage is almost up on this account … No new work.").

A new session resumes from here. Every head below comes from `cto_campaign.py ready-check` at 21:06-21:10Z. Re-run ready-check before trusting any of them.

## Open PRs and their state

### Cursor-Governance

| PR | Head | State | Owner (builder) | Next step |
|---|---|---|---|---|
| #1693 MAIN-RED-FIX | 4bb8cfcf | no verdict; **P0, main is red** | PE-A | audit first; it fixes `L9 Lint and Test` run 48156277663 |
| #1684 launch-gate correction | cd463536 (FAIL) | VERDICT_FAIL; [M-158] P0, the critical path for swarm expansion | PE-C | builder rewrites 3 builder tests to the deny-only held-only contract, then re-audit |
| #1692 SWARM-GATE-HOLD-CACHE-STORE | b3221b26 | VERDICT_FAIL (inherits the #1684 test failures) | PE-C | carry the #1684 test fix, then re-audit |
| #1694 PEC-TARGETS-META-TOP (Master 2) | c49fc718 | PASS was at 88ac827c, now stale; **re-audit needed** | Master 2's worker | re-audit at c49fc718; the ready line goes to the master |
| #1695 lcto-pec one auditor (Master 2) | b7edd709 | operator-approved; NOT queued (halt) | Master 2's worker | audit at the same priority as #1694; 4 sub-CTOs blocked on it |
| #1654 | a87493b1 | READY, but **HOLD [M-160]** until the operator's CodeQL #179-186 read | WB-DEDUPE | do not send a ready line until that read is done |
| #1691 PEC-VELOCITY (a,b) | 1198584c | VERDICT_FAIL | PEC-VELOCITY | fix the verdict findings |
| #1690 PEC-GENERATORS [M-111] | 7a31c268 | VERDICT_FAIL | PEC-GENERATORS | fix the verdict findings |
| #1685 AUD-FRICTION | 1eebeea8 | VERDICT_FAIL | PEC-GENERATORS | fix the verdict findings |
| #1681 PROTO-PERSIST | d5c2b818 | VERDICT_FAIL | PROTO-PERSIST | fix, then items o/p |
| #1676, #1614 | — | not this campaign | — | — |

### l9-ci-core

| PR | Head | State | Owner | Next step |
|---|---|---|---|---|
| #463 [M-124] policy-key | 55fa7eba | FIX_FIRST_CHECK_RED: `Promotion canary (Core)` | WB-DEDUPE | diagnose and fix the canary; SDK-156R (CTO-PEC) waits on its merge sha |
| #454 | 34e873dd | verdict on an earlier head; re-audit needed | CORE-CANARY | re-audit at the live head |
| #468 CORE-CODEQL-DEPENDABOT-INVENTORY | 4d4e27df | no verdict | (campaign builder) | audit |
| #462 | e2ba4ec3 | VERDICT_FAIL | PE-C | fix |
| #465, #466, #467 | — | CTO-PEC's PEC PRs; auditor `session_01X2K62HosK9puf815PMUYDz` | CTO-PEC | #465/#466 wait on the ci-core-pec-2026-12 grants; #467 FAIL F1 |
| #450, #451 | — | Dependabot, not this campaign | — | — |

### l9-ci-sdk

- #165 and #166 are CTO-PEC's. They wait on PEC-GENERATORS-3.

Merged today: CG #1649 (in the queue at the halt), #1659-#1687 (most), core #444, #449, #452, #455, #456, #460, #461, #464 (20:57Z), and Gate_SDK #101.

## Red CI on main (operator intent: every nightly and CI failure gets fixed)

- **CG `L9 Lint and Test` 48156277663:** three failures.
  - `test_core_binary_lock` symlink loop (`tests/ops/scripts/test_core_binary_lock.py:226`).
  - Two coverage tests: `tests/governance/` from #1669 is missing from `REPO_TEST_FAST_PATHS` in Repo.mk.
  - Fix: #1693 (PE-A). Confirm it covers the Repo.mk half too; if it does not, a stacked child.
- **CG `Canonical Identity Projection` 48131865368:** stale against `.github@0203266`. Lane PROJ-IDENTITY-REGEN is with CTO-PEC.
- **CG `Projection Bundle Trusted Replay` 47957661697:** red since 12-03; contracts-conformance@2 is stale, and architecture-intelligence@1 reports AMBIGUOUS_SEMANTICS. Lane PROJ-REPLAY-REGEN is with CTO-PEC.
- **Copilot 36891786719:** stale since 2026-10-01 (hosted reviewer). No lane.
- **Core nightly 48038205167:** CG pycache residue plus stale EIE test lists. Lane NIGHTLY-FIX (`session_01X2K62KqxP3otTgUHRG8sSK`) was halted at diagnosis; its brief has what it found.
- **Core Release 43715824178:** missing `vars.BIRTH_APP_ID`. The established names are `BIRTH_SOURCE_APP_ID` / `BIRTH_SOURCE_APP_PRIVATE_KEY`. Lane CORE-RELEASE-BIRTH is assigned to OPS-1499 but NOT started.

## Lanes not started (halt) — the next session launches them

| Lane | Source | Brief (CTO clone `.l9/cto-mode/briefs/`) | Notes |
|---|---|---|---|
| PE-HARDEN | [M-160]-1 **P0** + -2 | `PE-HARDEN.md` | `pec verify` passes "changed" when candidate == base (fail-open; run pec-campaign_source-20261208T210548Z-f7d013); base_ref schema disagreement. Sessions were refused start on a host session limit and archived. |
| CORE-IDENTITY-CHECK | [M-160]-3 | `CORE-IDENTITY-CHECK.md` | l9-ci-core `l9-canonical-identity-projection.yml:178-206` byte diff → `project_canonical_identity.py --check`. Same start refusal. |
| AUDITOR-ATTEST | [M-156] | `AUDITOR-ATTEST.md` | CG#1623. Launched as `session_01X2K62GRi2WdJRqogerxkDg` and halted early; its brief has any diagnosis. |
| NIGHTLY-FIX | [M-149]-3/4 | `NIGHTLY-FIX.md` | launched, then halted (above) |
| CORE-RELEASE-BIRTH | [M-149]-2 | in OPS-1499's ASSIGN | sync from Infisical via `ops/secrets/sync_actions_secrets.py`; a 403 goes verbatim to the master |
| CORE-AGENTS-UV-ROW | [M-153]/[M-155] | in OPS-1499's ASSIGN | an append-only row in l9-ci-core AGENTS.md, stacked on CTO-PEC's UV-PIN-RANGE PR. Must be a Claude builder: HX3 forbids PEC writing AGENTS.md. |
| PEC-HOST-BUDGET | Master 2 finding | in PEC-VELOCITY's ASSIGN | per-target baseline cost in pec-container.yaml; inner.sh step-7 shared /workspace node_modules race |
| [M-158] host-launch qualification | [M-158] | — | after #1684 merges: a real create_session + CTO ASSIGN through the live gate, under the 5 s budget; evidence to the master |
| cto_integrate merged-PR mode, pool-set-before-spec | [M-156] brief 3 | — | unassigned |

Grants ([M-149]-1, P0): `docs/campaigns/ci-core-pec-2026-12/cto-grants.json` is 404 on core, sdk and engine main. CORE-CANARY (core) and PE-B (sdk, engine; recovering the auditor brief digest from CTO-PEC) were told to publish. Memory needs none (Memory CTO confirmed: MEM-AUDIT uses memory-12-07-26 grants).

## Pool at the halt (all told HALT [M-163]; archive each one that reports stood-down clean)

PE-A `…KrA2WVAaxeUkDm9Fz` · PE-B `…J3i14j96Qffsy3nNx` · PE-C `…JfrP4k9HwjLjw1EBH` · WB-DEDUPE `…GpVyeuGyCM2j1ZE7B` · CORE-CANARY `…JuuE1hf91oxUojJ9P` · OPS-1499 `…L4MFTeCccQjdyUD8f` · PEC-VELOCITY `…GCEA7ibxCM6LTFWyJ` · PROTO-PERSIST `…LGE8KbMtj911mdiXv` · PEC-GENERATORS `…Gm9aRj6LzvNLxqDsG` · NIGHTLY-FIX `…KqxP3otTgUHRG8sSK` · AUDITOR-ATTEST `…GRi2WdJRqogerxkDg` · auditor-2 `…G6jmAuLWXbkvyD69v` (all prefixed `session_01X2K62`). CTO-PEC `session_01X2K62Gho9iFTjPiWxZt15v` is a peer CTO under the master.

Each child publishes its own two briefs under `docs/roadmap/end-session-briefs/<its session id>/`. Those are the per-lane detail.

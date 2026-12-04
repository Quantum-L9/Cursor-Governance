# PEC patch ledger — campaign pec-hardening-2026-12

Owner directive (2026-12-03, verbatim via the master CTO): "all the fixes made to pec to get it to work right along the
way must become part of pec in https://github.com/Quantum-L9/Cursor-Governance - permenant fixes not patches that get
lost when your subagent dies".

Every row ends `ready` or `rejected` (with the reason). Owner decision D3 (2026-12-03 ~22:45Z, relayed by master CTO
session_01FYrDGZqNxLcMEnYvoD6VhW), verbatim: "make sure your agents leave all pr's in
https://github.com/Quantum-L9/Cursor-Governance GREEN and Mergeable and OPEN so i can use a merge que later and merge
the entire lot together - do NOT merge https://github.com/Quantum-L9/Cursor-Governance pr's". So no campaign PR is
merged. `ready` means: the PR is open, required CI is green on its live head, it is mergeable (not behind or blocked),
it has 0 unresolved threads, audit PASS is recorded at that head, and the head is written in the row. A PR is kept
current by merging main into its branch, never by rebasing. Campaign close requires every row `ready` or `rejected`,
plus a combined-head proof of all the PRs together (`cto_integrate.py --purpose campaign_close`).
CTO: session_01FYrDGZjJbJujMWivKHEk5R. Statuses: `open` (no lane yet), `assigned` (lane running), `published` (PR open,
not yet ready), `ready`, `rejected`.

## Stack order (bottom-up, for the owner's merge queue)

Every lane branches from origin/main. A lane stacks only where it shares a file with another open PR (PR_STACK=auto).

| Order | PR | Lane | Base | Why stacked |
| --- | --- | --- | --- | --- |
| 0 | P-CI (pending) | P-CI | main | bottom: required CI must collect the PEC test roots before any PEC lane head can prove its tests |
| 1 | #1455 | L1-P1A | P-CI | tests collected only once P-CI is in |
| 2 | #1486 | L2-P1C | #1455 if it needs `compile_campaign_source.py`, else P-CI | shared file / test collection |
| 3 | #1479 | L3-P2A | P-CI | test collection (absorbs its single Repo.mk line) |
| — | #1453, #1454, #1478, #1488 | L5-P2D, ledger, L4-P0, P-G7 | main | independent (their tests are under tests/ops/*, already collected) |

Every PR is kept current by merging its base (main, or its stack parent) into its branch, never by rebasing.

| ID | Item | Issue | Lane | PR | Status |
| --- | --- | --- | --- | --- | --- |
| A1 | TASK_BUDGET_MINUTES 15 hard-coded; task lease never renewed (needed 45/90) | #1438 | L2-P1C | — | assigned |
| A2 | VALIDATION_TIMEOUT_S / exec_env DEFAULT_VALIDATION_TIMEOUT_S 300 (needed 900/1500) | #1438 | L2-P1C | — | assigned |
| A3 | ROOT autonomy lease TTL 900, heartbeat never extends it (needed 3600) | #1438 | L2-P1C | — | assigned |
| A4 | dispatch_seconds 1800 (needed 3600); timeout misreported as MALFORMED_HOST_OUTPUT | #1438 | L2-P1C | — | assigned |
| A5 | session_debt_wrap blocks a PE worker via a consumer repo's Stop hook | #1443 | P2-B (wave 2) | — | open |
| A6 | Launcher forced-class table refuses a consumer repo's context7_stack_pretool.py as observer | #1447 | P2-B (wave 2) | — | open |
| B1 | Target dependencies and a validation toolchain venv in the worker python (L9_PE_PYTHON) | #1442, #1391, #1401 | L3-P2A | — | assigned |
| B2 | make validate lacks the target's editable install; PYTHONPATH workaround | #1399 | P2-B (wave 2) | — | open |
| B3 | Validation command per target (uv run --frozen --extra dev pytest), Node 22, zip | #1442, #1395 | L3-P2A | — | assigned |
| B4 | Container plumbing: network, proxy, CA trust variables, claude binary, HOME, Infisical names, git identity | #1442 | L3-P2A | — | assigned |
| B5 | Surface environment and coding-agent mode in the worker | #1442 | L3-P2A | — | assigned |
| B6 | Declared evidence refs (pull/N/head) as a campaign-source field | #1448 | P2-B (wave 2) | — | open |
| C1 | scope_disjoint.py: campaign scope disjointness at a base tree | #1439 | P1-D (owner D2=A) | — | open |
| C2 | sha_origin.py: cited commits must be on origin | #1445 | L5-P2D | #1453 | published |
| C3 | pubtask2.sh / campaign_pub_sync.sh: publish one task from its campaign_sha | #1444 | P2-C (wave 2) | — | open |
| C4 | Intake refusal of bare-directory scopes, plus the right-anchored matcher | #1436 | L1-P1A | #1455 | published |
| C5 | blob_match.py: byte-copied file equals git blob at rev:path | #1450 | P1-B (wave 2) | — | open |
| C6 | Count rule as a standard task clause or a validation | #1445 | L5-P2D | #1453 | published |
| D1 | Required-decision deadlock | #1440 | P1-E (owner D1=C) | — | open |
| D2 | Unmediated byte-exact writes, including helper-written-then-run | #1437 | P1-B (wave 2) | — | open |
| D3 | Worker permission ceiling refuses declared needs | #1441 | P1-F (wave 2) | — | open |
| D4 | Lineage lock serializes disjoint scopes | #1439 | P1-D (owner D2=A) | — | open |
| D5 | Golden byte-identity declared as a task invariant, checked before the full suite | #1449 | P1-B (wave 2) | — | open |
| E1 | blob_match generalized as a PEC validation kind | #1450 | P1-B (wave 2) | — | open |
| E2 | DNB-001a..f fence replaced by one root-anchored `.github/**` | #1436 | L1-P1A | #1455 | published |
| E3 | Owner-accepted source decision imported as accepted with verbatim evidence | #1440 | P1-E (owner D1=C) | — | open |
| E4 | Worker contract carries the mediated-write rule; refusal names the writing process | #1437 | P1-B (wave 2) | — | open |
| E5 | Retry carries the prior attempt's failing validation evidence | #1451 | P2-B (wave 2) | — | open |
| E6 | Fail loudly when declared config cannot apply (replaces silent sed no-ops) | #1438, #1442 | L2-P1C, L3-P2A | — | assigned |
| E7 | Preflight: authority checkout has every cited rev; expected_revision equals workspace HEAD | #1442 | L3-P2A | — | assigned |
| E8 | Supported "retry campaign from base" command | #1452 | P2-B (wave 2) | — | open |
| P0 | /lcto-pec mode contract and launch path | — | L4-P0 | #1478 | published |


## G. Session-debt frictions with no earlier row

Added on the master CTO's ledger-coverage check (2026-12-03 ~22:23Z). All lanes are Claude cloud agents (HX3).
Waves: wave 2 follows L1-P1A/L2-P1C; wave 3 follows wave 2.

| ID | Item | Issue | Lane | PR | Status |
| --- | --- | --- | --- | --- | --- |
| G1a | campaign-validation-misses-repo-governance-tests | #1457 | P-G1 validation parity (wave 3) | — | open |
| G1b | campaign-validation-misses-generated-check | #1458 | P-G1 (wave 3) | — | open |
| G1c | pec-campaign-validation-skips-lint | #1459 | P-G1 (wave 3) | — | open |
| G1d | pec-campaign-validation-skips-typecheck | #1460 | P-G1 (wave 3) | — | open |
| G1e | pec-campaign-pr-codeql-blind | #1461 | P-G1 (wave 3) | — | open |
| G1f | pec-task-validation-misses-golden-and-consumer | #1462 | P-G1 (wave 3); golden part shared with D5 | — | open |
| G2a | pec-validation-no-composite-commands | #1463 | P1-F (wave 2), with D3 | — | open |
| G2b | pec-worker-cannot-rebuild-dist | #1464 | P1-F (wave 2), outputs attributed via P1-B | — | open |
| G3a | pec-worker-fabricates-external-pins | #1465 | P-G3 worker hygiene (wave 3) | — | open |
| G3b | pec-worker-git-exclude-leak (provider.py:74) | #1466 | P1-F (wave 2), same file | — | open |
| G3c | pec-worker-commits-scratch-named-module | #1467 | P-G3 (wave 3) | — | open |
| G3d | pec-worker-path-under-dot-l9-biome-ignored | #1468 | P-G3 (wave 3) | — | open |
| G4a | pec-resume-needs-compiled-shape | #1393 | P2-B (wave 2) | — | open |
| G4b | pec-no-retry-after-env-fix | #1392 | P2-B (wave 2); covered with E5 (#1451) and E8 (#1452) | — | open |
| G4c | pec-capability-probe-completed-status | #1394 | P2-B (wave 2): a BLOCKED worker result maps to BLOCKED, not a probe failure (seen again in P11) | — | open |
| G4d | pec-integration-branch-tracks-source | #1469 | P2-C (wave 2), with C3 | — | open |
| G5a | pec-specimen-currency | #1470 | P-G5 evidence currency (wave 3) | — | open |
| G5b | pec-worktree-test-counts | #1471 | covered by C6, L5-P2D | — | assigned |
| G5c | pec-missing-local-ref | #1472 | covered by B6 (#1448, P2-B) and E7 (L3-P2A) | — | open |
| G5d | reply-cited-unpublished-commit | #1473 | P-G5 (wave 3): extend C2 to review replies | — | open |
| G6a | campaign-scope-omits-manifest | #1474 | P-G6 scope (wave 2, after L1-P1A) | — | open |
| G6b | parallel-lane-adr-number-collision | #1475 | P1-D (wave 2); ships before scope-disjoint parallelism | — | open |
| G7a | coding-agent binding gate on /proc cwd | #1416, #1422 | P-G7 (assigned; PR #1435 already merged) | — | assigned |
| G7b | binding-gate-prose-as-path | #1476 | P-G7 (assigned) | — | assigned |
| G7c | gate-prose-as-command | #1477 | P-G7 | — | assigned |
| G7d | heredoc-gate-misparse | #1390 | P-G7 | — | assigned |
| G7e | stop-hook-vs-first-publication | #1398 | — | — | rejected: the Stop hook demanding a push belongs to the Claude Code cloud host, outside this repository (P-G7 finding; master Q15); #1398 stays open as an upstream host issue |
| G7f | run_pr_gate.sh latches a missing required tool as a STOP LOOPING red-tree receipt with empty fields | #1483 | P-G7 | — | assigned |
| G7g | Binding gate refuses read-only `cto_mode.py launch-spec` as a write to an auditor test; verdict depends on workspace | #1487 | P-G7 | — | assigned |
| G8 | subcto-agent-exits-while-waiting | #1396 | L4-P0 checks whether P0 makes it impossible; close with evidence or fix | — | assigned |

Out of PEC scope (master's ruling, not tracked here): gitleaks-egress, pr-stack-auto-sibling-chains,
subcto-make-pr-classifier-denied.


## H. Publish frictions found after the first ledger

| ID | Item | Issue | Lane | PR | Status |
| --- | --- | --- | --- | --- | --- |
| H1 | Container lacks gh and gitleaks, so the make pr overlap and security gates fail closed; preflight names every tool make pr needs (compiler CTO P8+P9) | #1481 | L3-P2A | #1479 | assigned |
| H2 | PEC publish entrypoint that resolves programs/<cid>/integration/campaign__<cid> itself | #1482 | P2-C (wave 2), with C3 | — | open |
| H3 | Campaign stacked on an open PR head: declared base_ref (pull/N/head or SHA) or STACK_ON=<pr>, base SHA recorded, disjointness re-checked there, publish against that PR's branch; an expected_revision that disagrees with the isolation base fails closed at check-input (compiler CTO P11: today it binds evidence to origin/main silently) | #1485 | P2-C (wave 2), with C3 and H2 | — | open |
| T1 | test_live_provider_seams captures git argv, not the claude launch (test defect, isolation assertions kept, argv[0] guard) | #1480 | P-CI | — | open |
| CI1 | Required CI collects no PEC test root (environment/program-execution/{scripts/tests,tests,conformance}, autonomy/tests, tests/environment); guard test against new uncollected roots | #1489 | P-CI | #1490 | published (law-pending: Q12, CANONICAL_LAW "Program Execution eviction withdrawn" item 3; owner decision) |
| CI2 | 46 existing test directories (137 files) run in no PR job; listed in a shrink-only allowlist the guard enforces (master Q13 = c); follow-up lane widens collection once Q12 settles | (filed per group from P-CI's list) | P-CI (guard), follow-up lane (b) | — | open |

## Owner decisions

Relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, 2026-12-03 ~22:20Z. Owner verbatim: "1C 2A".

| ID | Question | Answer |
| --- | --- | --- |
| D1 (P1-e) | How are owner decisions recorded so a PEC task with required_decision_ids can be claimed? | C: relayed and direct sources both count, each labelled; a relayed acceptance is visible on every task it unblocks; agents set pending or rejected, never accepted; `set-decision --actor operator` needs host prompt-hook receipt corroboration. |
| D2 (P1-d) | Scope-disjoint parallel mutation on one target lineage? | A: opt-in `scope_disjoint_mutation` with N ≤ 8; recorded disjointness proof at the base tree; fail-closed fallback to the lineage lock; glob-aware per-scope locks; combined-head re-validation after each batch; default 1 unchanged. |
| D3 (merge) | Do campaign PRs merge during the campaign? | A: no merges. Every PR stays open, green, mergeable, thread-clean and audited at its live head; kept current by merging main in; stacks recorded bottom-up; close = every row ready or rejected plus a campaign_close combined-head proof. Owner verbatim in the header above (~22:45Z). |

## Other friction found while running this campaign

| ID | Item | Issue | Status |
| --- | --- | --- | --- |
| F1 | `cto_campaign.py pool set` requires a published spec, but under SPEC-IN-PR the spec rides the lane PR | #1446 | open |
| F3 | Auditor tests refused by the file-scope push gate (one_pr_per_lane vs ADR-0052); interim placeholder-first | #1484 | placeholder-first documented as the permanent path in AGENTS.md (master Q14 = B, this PR); gate admission (CANONICAL_LAW §6.2.10 item 2) is an owner option |
| F2 | `cto_paths` honoured by the CTO write gate but rejected by the campaign.json schema | #1456 | open |

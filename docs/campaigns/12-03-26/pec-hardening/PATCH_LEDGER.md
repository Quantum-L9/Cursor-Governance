# PEC patch ledger — campaign pec-hardening-2026-12

Owner directive (2026-12-03, verbatim via the master CTO): "all the fixes made to pec to get it to work right along the
way must become part of pec in https://github.com/Quantum-L9/Cursor-Governance - permenant fixes not patches that get
lost when your subagent dies".

Every row ends `landed` (with its merged PR) or `rejected` (with the reason). Campaign close requires no other state.
CTO: session_01FYrDGZjJbJujMWivKHEk5R. Statuses: `open` (no lane yet), `assigned` (lane running), `published` (PR open),
`landed`, `rejected`.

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
| C2 | sha_origin.py: cited commits must be on origin | #1445 | L5-P2D | — | assigned |
| C3 | pubtask2.sh / campaign_pub_sync.sh: publish one task from its campaign_sha | #1444 | P2-C (wave 2) | — | open |
| C4 | Intake refusal of bare-directory scopes, plus the right-anchored matcher | #1436 | L1-P1A | — | assigned |
| C5 | blob_match.py: byte-copied file equals git blob at rev:path | #1450 | P1-B (wave 2) | — | open |
| C6 | Count rule as a standard task clause or a validation | #1445 | L5-P2D | — | assigned |
| D1 | Required-decision deadlock | #1440 | P1-E (owner D1=C) | — | open |
| D2 | Unmediated byte-exact writes, including helper-written-then-run | #1437 | P1-B (wave 2) | — | open |
| D3 | Worker permission ceiling refuses declared needs | #1441 | P1-F (wave 2) | — | open |
| D4 | Lineage lock serializes disjoint scopes | #1439 | P1-D (owner D2=A) | — | open |
| D5 | Golden byte-identity declared as a task invariant, checked before the full suite | #1449 | P1-B (wave 2) | — | open |
| E1 | blob_match generalized as a PEC validation kind | #1450 | P1-B (wave 2) | — | open |
| E2 | DNB-001a..f fence replaced by one root-anchored `.github/**` | #1436 | L1-P1A | — | assigned |
| E3 | Owner-accepted source decision imported as accepted with verbatim evidence | #1440 | P1-E (owner D1=C) | — | open |
| E4 | Worker contract carries the mediated-write rule; refusal names the writing process | #1437 | P1-B (wave 2) | — | open |
| E5 | Retry carries the prior attempt's failing validation evidence | #1451 | P2-B (wave 2) | — | open |
| E6 | Fail loudly when declared config cannot apply (replaces silent sed no-ops) | #1438, #1442 | L2-P1C, L3-P2A | — | assigned |
| E7 | Preflight: authority checkout has every cited rev; expected_revision equals workspace HEAD | #1442 | L3-P2A | — | assigned |
| E8 | Supported "retry campaign from base" command | #1452 | P2-B (wave 2) | — | open |
| P0 | /lcto-pec mode contract and launch path | — | L4-P0 | — | assigned |

## Owner decisions

Relayed by master CTO session_01FYrDGZqNxLcMEnYvoD6VhW, 2026-12-03 ~22:20Z. Owner verbatim: "1C 2A".

| ID | Question | Answer |
| --- | --- | --- |
| D1 (P1-e) | How are owner decisions recorded so a PEC task with required_decision_ids can be claimed? | C: relayed and direct sources both count, each labelled; a relayed acceptance is visible on every task it unblocks; agents set pending or rejected, never accepted; `set-decision --actor operator` needs host prompt-hook receipt corroboration. |
| D2 (P1-d) | Scope-disjoint parallel mutation on one target lineage? | A: opt-in `scope_disjoint_mutation` with N ≤ 8; recorded disjointness proof at the base tree; fail-closed fallback to the lineage lock; glob-aware per-scope locks; combined-head re-validation after each batch; default 1 unchanged. |

## Other friction found while running this campaign

| ID | Item | Issue | Status |
| --- | --- | --- | --- |
| F1 | `cto_campaign.py pool set` requires a published spec, but under SPEC-IN-PR the spec rides the lane PR | #1446 | open |
| F2 | `cto_paths` honoured by the CTO write gate but rejected by the campaign.json schema | #1456 | open |

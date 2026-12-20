# CU-HARVEST-12-17 L2: avoidable CI expenditure and Founder interventions

Window 2026-12-03T00:00:00Z to T0 2026-12-17T00:50:00Z. Repositories reached over REST: Cursor-Governance (jobs for capped subset only, CU-A4), l9-deploy, l9-meta-injector, l9-constellation-topology, l9-state, l9-repo-template. Every minute figure is **wall-clock runner minutes (billable unavailable: timing billable_ms=0)**. No money is computed.

## Core #655 identical-tree baseline

**802.8 wall-clock min** (upper bound), row `L2-W-ITR-ORGCI-BASELINE`.

Cursor-Governance contributes 792.9 wall-clock min of it, measured on jobs for 1199 of 1972 org-ci runs in the window (newest first, CU-A4 cap); 1184 of 1199 sampled head trees resolved (`raw-manifest.json` coverage). The figure is not extrapolated: waste in the unmeasured runs is UNKNOWN and could be zero.

Method: for every org-ci execution (workflow `Organization CI (Core)` or a workflow file that calls `Quantum-L9/l9-ci-core`), first attempt only, group by (repository, workflow id, `git/commits/{head_sha}` tree sha). An execution is a repeat when its first eligible job started at or after the completion of a different run's conclusive (success or failure) first attempt in its group; an execution never counts against itself. The baseline is the sum of the repeats' job wall-clock seconds ÷ 60. It is an upper bound because a `pull_request` run tests the merge ref, whose tree also depends on the base, so an identical head tree is not always an identical tested tree. Reruns (attempt > 1) are counted under `rerun_attempts`, not here. Repositories without REST access are UNKNOWN and add nothing.

## Totals over reached repositories

| measure | wall-clock min |
|---|---|
| total_wallclock | 22581.4 |
| identical_tree_repeat | 2046.7 |
| identical_tree_repeat_org_ci | 802.8 |
| superseded | 2005.0 |
| rerun_attempts | 202.3 |
| org_ci_failed_jobs | 2526.7 |
| install | 1373.3 |
| low_decision_value | 2435.8 |
| identical_tree_non_tree_event | 192.3 |
| stepless_wait_excluded | 3292.4 |

Classes overlap (a superseded execution can also be an identical-tree repeat); do not add the rows. `identical_tree_non_tree_event` is repeats on an identical tree by events whose input is more than the tree (schedule, repository_dispatch, workflow_dispatch, workflow_run, issues, Dependabot): reported, not counted avoidable. `stepless_wait_excluded` is the started→completed span of jobs that never started a step (an environment-approval or queue wait, no runner held): excluded from every total above.

## Waste ranked by avoidable minutes

| rank | row | class | repo | avoidable wall-clock min | measured wall-clock min | disposition |
|---|---|---|---|---|---|---|
| 1 | `L2-W-SUP-Cursor-Governance` | superseded | Quantum-L9/Cursor-Governance | 1889.3 | 1889.3 | ROUTED → peer CTO 12-16 (cg-drain-12-16) (CTO NOTICE) |
| 2 | `L2-W-ITR-ORGCI-BASELINE` | identical_tree_repeat | Quantum-L9/l9-ci-core | 802.8 | 802.8 | ROUTED → peer CI Constellation integration (CTO NOTICE (baseline for existing issue Quantum-L9/l9-ci-core#655)) |
| 3 | `L2-W-ITR-l9-meta-injector` | identical_tree_repeat | Quantum-L9/l9-meta-injector | 691.8 | 691.8 | ROUTED → peer Meta-Topology Loop (CTO NOTICE) |
| 4 | `L2-W-ITR-l9-constellation-topology` | identical_tree_repeat | Quantum-L9/l9-constellation-topology | 217.6 | 217.6 | ROUTED → peer Meta-Topology Loop (CTO NOTICE) |
| 5 | `L2-W-RR-Cursor-Governance` | rerun_attempts | Quantum-L9/Cursor-Governance | 136.0 | 136.0 | MEASURED |
| 6 | `L2-W-ITR-l9-deploy` | identical_tree_repeat | Quantum-L9/l9-deploy | 119.7 | 119.7 | ROUTED → Quantum-L9/l9-deploy (issue (one per upstream cause)) |
| 7 | `L2-W-ITR-l9-state` | identical_tree_repeat | Quantum-L9/l9-state | 118.6 | 118.6 | ROUTED → Quantum-L9/l9-state (issue (one per upstream cause)) |
| 8 | `L2-W-ITR-l9-repo-template` | identical_tree_repeat | Quantum-L9/l9-repo-template | 96.2 | 96.2 | ROUTED → Quantum-L9/l9-repo-template (issue (one per upstream cause)) |
| 9 | `L2-W-SUP-l9-meta-injector` | superseded | Quantum-L9/l9-meta-injector | 70.6 | 70.6 | ROUTED → peer Meta-Topology Loop (CTO NOTICE) |
| 10 | `L2-W-RR-l9-constellation-topology` | rerun_attempts | Quantum-L9/l9-constellation-topology | 27.2 | 27.2 | MEASURED |
| 11 | `L2-W-RR-l9-meta-injector` | rerun_attempts | Quantum-L9/l9-meta-injector | 23.0 | 23.0 | MEASURED |
| 12 | `L2-W-SUP-l9-constellation-topology` | superseded | Quantum-L9/l9-constellation-topology | 20.6 | 20.6 | ROUTED → peer Meta-Topology Loop (CTO NOTICE) |
| 13 | `L2-W-SUP-l9-deploy` | superseded | Quantum-L9/l9-deploy | 12.8 | 12.8 | ROUTED → Quantum-L9/l9-deploy (issue (one per upstream cause)) |
| 14 | `L2-W-RR-l9-deploy` | rerun_attempts | Quantum-L9/l9-deploy | 7.2 | 7.2 | MEASURED |
| 15 | `L2-W-SUP-l9-repo-template` | superseded | Quantum-L9/l9-repo-template | 7.1 | 7.1 | ROUTED → Quantum-L9/l9-repo-template (issue (one per upstream cause)) |
| 16 | `L2-W-RR-l9-repo-template` | rerun_attempts | Quantum-L9/l9-repo-template | 5.2 | 5.2 | MEASURED |
| 17 | `L2-W-SUP-l9-state` | superseded | Quantum-L9/l9-state | 4.7 | 4.7 | ROUTED → Quantum-L9/l9-state (issue (one per upstream cause)) |
| 18 | `L2-W-RR-l9-state` | rerun_attempts | Quantum-L9/l9-state | 3.8 | 3.8 | MEASURED |
| 19 | `L2-W-RCF-l9-state` | repeated_central_failure | Quantum-L9/l9-state | 3.5 | 3.5 | ROUTED → peer CI Constellation integration (CTO NOTICE) |
| 20 | `L2-W-RCF-l9-deploy` | repeated_central_failure | Quantum-L9/l9-deploy | 0.9 | 0.9 | ROUTED → peer CI Constellation integration (CTO NOTICE) |
| 21 | `L2-W-RCF-l9-constellation-topology` | repeated_central_failure | Quantum-L9/l9-constellation-topology | 0.4 | 0.4 | ROUTED → peer CI Constellation integration (CTO NOTICE) |
| 22 | `L2-W-RCF-l9-meta-injector` | repeated_central_failure | Quantum-L9/l9-meta-injector | 0.1 | 0.1 | MEASURED |
| 23 | `L2-W-DEP-Cursor-Governance` | dependency_install | Quantum-L9/Cursor-Governance | 0.0 | 236.7 | MEASURED |
| 24 | `L2-W-LDV-Cursor-Governance` | low_decision_value | Quantum-L9/Cursor-Governance | 0.0 | 957.4 | MEASURED |
| 25 | `L2-W-DEP-l9-constellation-topology` | dependency_install | Quantum-L9/l9-constellation-topology | 0.0 | 103.6 | MEASURED |
| 26 | `L2-W-LDV-l9-constellation-topology` | low_decision_value | Quantum-L9/l9-constellation-topology | 0.0 | 322.0 | MEASURED |
| 27 | `L2-W-DEP-l9-deploy` | dependency_install | Quantum-L9/l9-deploy | 0.0 | 72.2 | MEASURED |
| 28 | `L2-W-LDV-l9-deploy` | low_decision_value | Quantum-L9/l9-deploy | 0.0 | 127.1 | MEASURED |
| 29 | `L2-W-DEP-l9-meta-injector` | dependency_install | Quantum-L9/l9-meta-injector | 0.0 | 682.3 | MEASURED |
| 30 | `L2-W-LDV-l9-meta-injector` | low_decision_value | Quantum-L9/l9-meta-injector | 0.0 | 552.6 | MEASURED |
| 31 | `L2-W-DEP-l9-repo-template` | dependency_install | Quantum-L9/l9-repo-template | 0.0 | 110.1 | MEASURED |
| 32 | `L2-W-LDV-l9-repo-template` | low_decision_value | Quantum-L9/l9-repo-template | 0.0 | 116.3 | MEASURED |
| 33 | `L2-W-DEP-l9-state` | dependency_install | Quantum-L9/l9-state | 0.0 | 168.4 | MEASURED |
| 34 | `L2-W-LDV-l9-state` | low_decision_value | Quantum-L9/l9-state | 0.0 | 360.7 | MEASURED |
| 35 | `L2-W-RCF-l9-repo-template` | repeated_central_failure | Quantum-L9/l9-repo-template | 0.0 | 0.0 | MEASURED |
| 36 | `L2-W-RCF-Cursor-Governance` | repeated_central_failure | Quantum-L9/Cursor-Governance | None | UNKNOWN | PARKED |

`dependency_install` and `low_decision_value` rows carry 0 avoidable minutes: the first is a share, the second lists candidates that are never asserted removable.

## Per repository

| repo | runs | executions | total wall-clock min | identical-tree | org-ci identical-tree | superseded | reruns | install share (steps) | setup share (phase artifacts) |
|---|---|---|---|---|---|---|---|---|---|
| Cursor-Governance | 22008 | 1208 | 14474.7 | 792.9 | 792.9 | 1889.3 | 136.0 | 0.0164 | None (0 artifacts) |
| l9-constellation-topology | 900 | 926 | 1570.5 | 217.6 | 0.0 | 20.6 | 27.2 | 0.066 | 0.1094 (21 artifacts) |
| l9-deploy | 721 | 728 | 870.5 | 122.8 | 3.1 | 12.8 | 7.2 | 0.083 | 0.0993 (34 artifacts) |
| l9-meta-injector | 1089 | 1092 | 3898.5 | 691.8 | 0.0 | 70.6 | 23.0 | 0.175 | 0.0246 (23 artifacts) |
| l9-repo-template | 415 | 416 | 951.5 | 98.3 | 2.2 | 7.1 | 5.2 | 0.1157 | 0.1741 (17 artifacts) |
| l9-state | 596 | 598 | 815.7 | 123.3 | 4.7 | 4.7 | 3.8 | 0.2064 | 0.5241 (35 artifacts) |

## Methods

- Runs: `GET repos/Quantum-L9/{r}/actions/runs?created=<range>&per_page=100&page=N`, the window split by day and halved again while a range reports more than 1000 results (the API returns at most 1000 per filtered query).
- Jobs: `GET repos/Quantum-L9/{r}/actions/runs/{id}/jobs?filter=all&per_page=100&page=N`, every attempt. An execution is one (run id, attempt). Minutes = Σ(job completed_at − started_at) ÷ 60 over jobs that started at least one step; a job with no started step held no runner and is reported as stepless wait.
- identical_tree_repeat and superseded count only tree-determined executions: events pull_request, pull_request_target, push, merge_group, and GitHub code-scanning / code-quality analyses.
- superseded: on branches other than `main`, a head sha's move time is the creation time of the first run on the branch's next head sha. Minutes counted are each eligible job's (a job that started a step) seconds after that time, plus a cancelled execution's seconds before it (or all of them when the head never moved).
- rerun_attempts: executions with attempt > 1, split by the previous attempt's conclusion.
- repeated_central_failure: every failed job of an org-ci execution, classified with the shipped `ops/autonomy/ci_triage.py` `classify_run` and `core_owned` (Cursor-Governance main), through a lane-local fetch adapter that adds `--allow-escape-sequences` to log reads (see `L2-D-TRIAGE-LOGS`). Central = `upstream:core`, or `gate_config` that `core_owned` attributes to Quantum-L9/l9-ci-core (REPO_TEST_FULL). Joined to L1 cause ids at #2184@b702166f: none names the REPO_TEST_FULL refusal.
- dependency_install: job steps named like setup/install/cache/dependency (regex in `waste.json`'s producer, excluding GitHub's `Set up job`) ÷ job seconds; and, where present, `l9-core-phase-durations-*` artifacts (`l9.core-phase-durations/v1`) phase `setup` ÷ all phase seconds.
- Committed JSON evidence is the producer output formatted with biome (the repository's JSON formatter); the lane brief is stored as JSON, its digest over the UTF-8 bytes of `text`.
- low_decision_value: a (workflow, job) on pull_request / pull_request_target / merge_group events with at least 20 non-skipped executions and zero failures in the window. Candidate only.

## Founder interventions

Ranked by count × avoidability. Sources: (b) committed decisions files, (c) operator-account comments; (a) the CTO's session dump (CU-A4; partial: first 100 sessions; rows `L2-F-S-*`).

| row | class | avoidable | capability or ruling | ref |
|---|---|---|---|---|
| `L2-F-S-S5KdrVKe` | l1_re_paste | yes | cto_mode.py launch-spec --commission-event (AUD-SUCC-COMMISSION-WIRE, Cursor-Governance 385e307fc, 2026-12-10), used at launch | session S5KdrVKe |
| `L2-F-001` | strategic decision | no | — | docs/campaigns/scu-2026-12/cto-briefs/pec-cto/decisions.json#D1 |
| `L2-F-002` | strategic decision | no | — | docs/campaigns/scu-2026-12/cto-briefs/pec-cto/decisions.json#D2 |
| `L2-F-003` | merge approval | no | — | docs/campaigns/scu-2026-12/cto-briefs/pec-cto/decisions.json#D3 |
| `L2-F-004` | strategic decision | no | — | docs/campaigns/scu-2026-12/cto-briefs/pec-cto/decisions.json#D4 |
| `L2-F-S-S14qkNUp` | merge_approval | no | — | session S14qkNUp |
| `L2-F-S-S1AW53U6` | strategic_decision | no | — | session S1AW53U6 |
| `L2-F-S-S1HgRbi9` | tool_prompt_approval | no | — | session S1HgRbi9 |
| `L2-F-S-S1L9Ft3E` | strategic_decision | no | — | session S1L9Ft3E |
| `L2-F-S-S1rKDF5q` | credential_setup | no | — | session S1rKDF5q |
| `L2-F-S-S1uvG6Wk` | credential_setup | no | — | session S1uvG6Wk |
| `L2-F-S-S2JHA9Yg` | cto_grants_registration | no | — | session S2JHA9Yg |
| `L2-F-S-S2LStVTU` | strategic_decision | no | — | session S2LStVTU |
| `L2-F-S-S2pAWoGL` | strategic_decision | no | — | session S2pAWoGL |
| `L2-F-S-S2wQaJ48` | merge_approval | no | — | session S2wQaJ48 |
| `L2-F-S-S2zvfSYs` | strategic_decision | no | — | session S2zvfSYs |
| `L2-F-S-S36Y14cA` | strategic_decision | no | — | session S36Y14cA |
| `L2-F-S-S38mhiQD` | merge_approval | no | — | session S38mhiQD |
| `L2-F-S-S3BoWnQr` | merge_approval | no | — | session S3BoWnQr |
| `L2-F-S-S3NFJpLd` | strategic_decision | no | — | session S3NFJpLd |
| `L2-F-S-S3TfF39K` | strategic_decision | no | — | session S3TfF39K |
| `L2-F-S-S3V467XC` | merge_approval | no | — | session S3V467XC |
| `L2-F-S-S3ZAtEYA` | merge_approval | no | — | session S3ZAtEYA |
| `L2-F-S-S3yvfZ2t` | strategic_decision | no | — | session S3yvfZ2t |
| `L2-F-S-S4LszKpa` | merge_approval | no | — | session S4LszKpa |
| `L2-F-S-S4Nxzm3q` | merge_approval | no | — | session S4Nxzm3q |
| `L2-F-S-S4vjxXBG` | strategic_decision | no | — | session S4vjxXBG |
| `L2-F-S-S51gbzZb` | tool_prompt_approval | no | — | session S51gbzZb |
| `L2-F-S-S5KD4dAh` | merge_approval | no | — | session S5KD4dAh |

Counts by class: {'credential_setup': 2, 'cto_grants_registration': 1, 'l1_re_paste': 1, 'merge approval': 1, 'merge_approval': 9, 'strategic decision': 3, 'strategic_decision': 10, 'tool_prompt_approval': 2}; avoidable: 1 of 29.

Comments: 1653 by the operator account in reached repos; 1651 carry agent markers, 2 carry none, 0 are `authorize merge` lines. Agents post under the operator's account, so that account is not a Founder-intervention signal (`L2-F-COMMENTS`).

## UNKNOWN

- Actions data for l9-ci-core, l9-ci-sdk, l9-ci-debt-resolver, l9-ci-debt-intelligence, l9-ci-debt-lsp, l9-assurance, l9-harness, l9-conformance, l9-graphiti-memory, l9-semantic-compiler-engine, Cognitive.Engine.Graphs, Enrichment.Inference.Engine, l9-pr-repair: REST refused (HTTP 403) with read-only attachment; access: read-only by Founder decision CU7 (final; rows PARKED).
- Cursor-Governance minutes outside the measured runs: 22008 runs listed, jobs fetched for 1199 (CU-A4 cap: Organization CI (Core) runs, then pull_request runs, newest first); the rest are UNKNOWN. Row `L2-U-Cursor-Governance` PARKED.
- Command-center repository: not identifiable.
- Session-level Founder interventions: partial, first 100 sessions only; operator time per intervention UNKNOWN.

## Validation

Ledger: `tests/campaigns/cu_harvest_12_17/L2/findings.jsonl`; evidence under `tests/campaigns/cu_harvest_12_17/L2/evidence/`. Full suite NOT RUN (gate).

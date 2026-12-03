<!-- Frozen test fixture: byte copy of docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/LANE_MATRIX.md at Quantum-L9/Cursor-Governance main 586a0037012ca901c6765775add7b776c637af95. Edit the live matrix freely; this copy changes only with the tests that read it. -->
# Lane matrix, noncollision and merge order (rev2)

Pool: **five slots per CTO: four builders and one auditor** (operator ruling: an auditor under each CTO).
Twenty-seven lanes (plus XG1, owned by `Quantum-L9/.github`), all in `Quantum-L9/Cursor-Governance`, one writer per lane. Lanes are listed in priority
order.

Depends on (ruling R13-SEQ): an explicit prerequisite (a lane id, "after X", "X admitted", or "before X" as X's reverse edge) is a hard edge that blocks; "sequenced with X" is soft, advisory ordering shown in the tick that never blocks; a cycle of hard edges is a contradiction.

| Lane | Priority | Wave | Change | Exclusive write paths | Decision | Depends on |
|---|---|---|---|---|---|---|
| G19 | P1-HIGH | 2 | `merge_gate.py`: `stack_safe_merge.py` is the only merge path; audit verdict and per-repo merge policy enforced | `ops/autonomy/merge_gate.py`<br>`ops/autonomy/merge_policy.py`<br>`ops/config/merge-policy.json`<br>`tests/ops/autonomy/test_merge_gate.py`<br>`tests/ops/autonomy/test_merge_gate_rest_verb.py`<br>`tests/ops/autonomy/test_merge_gate_swarm_child.py`<br>`tests/ops/autonomy/test_merge_single_path.py`<br>`tests/ops/autonomy/test_merge_policy.py` | D10: the law-level single path and the verdict requirement change merge authority; the operator approves the CANONICAL_LAW amendment (G21) | G20 (verdict verifier) |
| G29 | P1-HIGH | — | Admission `authority_ref` must resolve to an accepted owner ADR (R1–R4; option c grandfather list of 8) | `skills/l9-coding-agent/scripts/verify_canonical_binding.py`<br>`tests/skills/l9_global_architect/test_architecture_intelligence_binding.py`<br>`tests/skills/l9_pr_audit/test_canonical_authority_binding.py` | none (master chose option c) | red tests published first (auditor lane-g); builder lane-a |
| G30 | P1-HIGH | — | Every collected test file runs in at least one pull-request CI job (derived job→path map; 294 of 468 uncovered on main) | `tests/ops/scripts/test_pr_ci_test_coverage.py`<br>`Repo.mk` (`REPO_TEST_FAST_PATHS`)<br>`.github/workflows/*.yml` | none (master-approved) | red test published first (auditor lane-g); builder lane-f |
| G30a | P1-HIGH | — | G30 amendment: shrink-only pinned baseline (290 files at `68dea6ec`); the four root projection tests are never pinned and must join `REPO_TEST_FAST_PATHS` | `tests/ops/scripts/test_pr_ci_test_coverage.py`<br>`ops/config/pr-test-coverage-baseline.json`<br>`Repo.mk` (`REPO_TEST_FAST_PATHS`) | none (master chose (a)) | red test published first (auditor lane-g); builder lane-f |
| G31 | P1-HIGH | — | The Manus adapter's regular package `tools` shadows the repository's namespace `tools` (nightly 48 failed / 2 errors `No module named 'tools.authority'` since 11-24) | `tests/ops/scripts/test_tools_package_not_shadowed.py`<br>`environment/agents/adapters/manus/**` | none (decision-free defect) | red test published first (auditor lane-g); builder lane-a |
| G30b | P1-HIGH | — | G30 amendment 2: the guard's `if:` evaluator uses an explicit parser, not `eval` (Core Semgrep `exec-eval-use` blocked Lane F) | `tests/ops/scripts/test_pr_ci_test_coverage.py` | none | amended test published (auditor lane-g); builder lane-f copies it verbatim |
| G33 | P1-HIGH | — | The three ERROR Semgrep findings in product code: the `pe_worker.py` task id reaches the worker argv and the brief path unvalidated (true positive); `reconcile_llm_skill_adapters.py` and `repository_event_bridge.py` are false positives, restructured so the rules no longer flag them (no `nosemgrep`) | `environment/program-execution/scripts/pe_worker.py`<br>`environment/program-execution/scripts/tests/test_pe_worker_task_id.py`<br>`ops/scripts/reconcile_llm_skill_adapters.py`<br>`environment/agents/generated-data/invalidation/repository_event_bridge.py` | none (master-approved) | red test published first (lane-g07); builder per CTO |
| G20 | P1-HIGH | 1 | Audit verdict record: bound to repo+PR+head, read by the merge path | `ops/autonomy/audit_verdict.py`<br>`governance/cto-mode/schemas/audit_verdict.schema.json`<br>`tests/ops/autonomy/test_audit_verdict.py` | none to build; using it as a merge precondition is D10 (G02, G19) | none |
| G02 | P1-HIGH | 2 | `stack_safe_merge.py`: declared method, repo merge settings, stacked-child stop, audit verdict | `ops/autonomy/stack_safe_merge.py`<br>`ops/autonomy/cto_train.py`<br>`governance/cto-mode/schemas/train.schema.json`<br>`tests/ops/autonomy/test_stack_safe_merge.py`<br>`tests/ops/autonomy/test_cto_train.py` | none for (1)-(4), (6) | G20 (verdict verifier) |
| G13 | P1-HIGH | 2 | Role gates: auditor role, pool membership, campaign HOLD | `ops/autonomy/session_role.py`<br>`ops/autonomy/swarm_role_gate.py`<br>`ops/autonomy/coding_agent_binding_gate.py`<br>`environment/agents/adapters/claude-code/hooks/`<br>`environment/agents/adapters/claude-code/settings.template.json`<br>`tests/ops/autonomy/test_session_role.py`<br>`tests/ops/autonomy/test_swarm_role_gate_pool.py`<br>`tests/ops/autonomy/test_swarm_role_gate_hold.py`<br>`tests/ops/autonomy/test_coding_agent_binding_gate_swarm_child.py` | none (D6 adopted; all narrowing) | G04b (registry hold and decisions mirror) |
| G04a | P1-HIGH | 2 | `cto_campaign.py`: durable ledger, HOLD/GO, close, notices, open PRs, digest, lane decision ids | `ops/autonomy/cto_campaign.py`<br>`governance/cto-mode/schemas/campaign.schema.json`<br>`governance/cto-mode/schemas/decisions.schema.json`<br>`tests/ops/autonomy/test_cto_campaign.py` | D3 for `design_first` only | G04b |
| G04b | P1-HIGH | 1 | Registry comment carries decisions, verdicts, hold and notices; release needs stood-down | `ops/autonomy/cto_claims.py`<br>`governance/cto-mode/schemas/claims.schema.json`<br>`tests/ops/autonomy/test_cto_claims.py` | none | none |
| G03a | P1-HIGH | 2 | MODE.yaml/lcto.md: the D1 merge model, the auditor role and loop, protocol refresh | `governance/cto-mode/MODE.yaml`<br>`commands/lcto.md`<br>`governance/cto-mode/ownership.yaml`<br>`ops/autonomy/projection_mode.py`<br>`ops/autonomy/cto_mode.py`<br>`tests/ops/autonomy/test_cto_mode.py`<br>`tests/ops/autonomy/test_swarm_role_gate_launch.py`<br>`tests/ops/autonomy/test_cto_reports_to_master.py` | none (D1 decided) | G26 for the auditor mode name (text can land first, marked BLOCKED) |
| G21 | P1-HIGH | 3 | Dated appended sections in CANONICAL_LAW.md and AGENTS.md for the single merge path and the audit verdict | `CANONICAL_LAW.md`<br>`AGENTS.md` | D10 (operator approves the law text) | G19, G02 (law describes shipped behaviour); D10 |
| G23 | P1-HIGH | 2 | `/l9-pr-audit` is the one audit engine: auditor mode (findings as failing tests), mandatory spec and decisions, head-bound verdict | `skills/l9-pr-audit/**` | none beyond D12 (auditor write scope) and D10 (verdict as a merge precondition) | G20 |
| G01 | P1-HIGH | 1 | First-publication gate judges the `cd` target, not the session cwd | `ops/autonomy/first_publication_gate.py`<br>`tests/ops/autonomy/test_publish_path_gate.py` | none (tightens) | none |
| G28 | P1-HIGH | 3 | Re-bind `contracts-conformance@1` → `@2` at admission (v3.46.0) | `governance/projection-bindings/contracts-conformance.yaml`<br>`governance/{cto,architect}-mode/MODE.yaml` (projections entry)<br>`governance/host-bindings/cursor.yaml`<br>`governance/authority-bindings/coding-agent-domain-binding.yaml`<br>`tools/authority/produce_projection_bundle.py`<br>`.github/workflows/l9-projection-bundle-trusted-replay.yml`<br>`commands/{lcto,architect}.md` (table row)<br>`generated/governance/domain_contracts_conformance/**` (generated) | none | `.github` v3.46.0 admitted; before G26; sequenced with G03a/G03b |
| G26 | P1-HIGH | 3 | Auditor mode (consumer side): bind the `.github` auditor projection like coding-agent and architect modes | `governance/auditor-mode/MODE.yaml`<br>`ops/autonomy/auditor_mode.py`<br>`commands/auditor.md`<br>`governance/authority-bindings/auditor-execution.yaml`<br>`generated/governance/auditor_execution/**`<br>`tests/ops/autonomy/test_auditor_mode.py` | none locally (D15 answered: the operator approved the  | XG1 admitted and released |
| G27 | P1-HIGH | 4 | Campaign pack publication enforced: no lane, launch, verdict or close without a published pack spec | `ops/autonomy/campaign_pack.py`<br>`tests/ops/autonomy/test_campaign_pack.py`<br>`ops/autonomy/cto_campaign.py`<br>`ops/autonomy/projection_mode.py`<br>`ops/autonomy/audit_verdict.py`<br>`governance/cto-mode/MODE.yaml and commands/lcto.md` | none (narrows; law basis cited) | sequenced after G04a, G03a, G03b and G20 for their files (one writer at a time); its new module can land first |
| G22 | P2-MEDIUM | 3 | Redirect every other merge instruction to `stack_safe_merge.py`; an inventory test proves it | `ops/autonomy/surface_profile.yaml`<br>`skills/l9-pipeline-orchestrator/**`<br>`skills/l9-bounded-autonomy/references/doctrine-map.md`<br>`skills/l9-pr-remediation/references/run-contract.md`<br>`learning/failures/learned-lessons-corpus.md`<br>`learning/failures/repeated-mistakes.md`<br>`learning/graphiti-episodes/repeated-mistakes.episodes.json`<br>`docs/plans/backlog/pipeline_assembly_fill_25e09ac8.plan.md`<br>`docs/plans/pending/pipeline_assembly_fill_25e09ac8.plan.md`<br>`tests/ops/autonomy/test_single_merge_path_inventory.py` | none | after G19, G02, G10, G11 (the scan must find nothing left in their files) |
| G24 | P2-MEDIUM | 1 | Skill router: word-boundary phrase matching; score only user-authored text | `ops/skill_routing/route_prompt.py`<br>`ops/skill_routing/user_text.py`<br>`environment/agents/adapters/claude-code/hooks/user_prompt_skill_router.py`<br>`ops/hooks/before_submit_skill_router.py`<br>`skills/AUTONOMY_MANIFEST.yaml`<br>`ops/generated/skill-registry.json`<br>`ops/skill_routing/tests/skill_routing_cases.json`<br>`ops/skill_routing/tests/test_route_prompt.py`<br>`environment/agents/adapters/claude-code/tests/test_skill_router.py`<br>`environment/agents/adapters/claude-code/tests/test_cursor_skill_router.py` | none | none |
| G03b | P2-MEDIUM | 3 | MODE.yaml clauses: scope in ASSIGN, fixtures, memory status, check-ins, open PRs, ownership, master role | `governance/cto-mode/MODE.yaml`<br>`tests/ops/autonomy/test_cto_mode.py` | none | after G03a (same file); after G04a (documents its commands) |
| G05 | P2-MEDIUM | 1 | Integration covers every open PR on the base | `ops/autonomy/cto_integrate.py`<br>`tests/ops/autonomy/test_cto_integrate.py` | none | none |
| G06 | P2-MEDIUM | 1 | Overlap gate reports dormant and behind owners (report-only) | `ops/scripts/pr_overlap_check.py`<br>`ops/scripts/tests/test_pr_overlap_check.py`<br>`tests/ops/scripts/test_pr_gate_overlap_routing.py` | none (report-only) | none |
| G07 | P2-MEDIUM | 1 | Foreground venv repair and Python-minor guard in `session_deps_cloud.sh` | `environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh`<br>`tests/environment/adapters/test_session_deps_cloud.py` | none | none |
| G08 | P2-MEDIUM | 1 | `session_debt.py handoff` reads the named consumer workspace | `ops/autonomy/session_debt.py`<br>`tests/ops/autonomy/test_session_debt.py` | none (widens a report, not a permission) | none |
| G09 | P2-MEDIUM | 1 | Facade guard compares with Core; `ops/scripts/tests` joins the fast list | `tests/ops/scripts/test_makefile_capability_graph.py`<br>`Repo.mk` | D11 for the `Repo | none |
| G10 | P3-LOW | 2 | Dated degraded-mode rows for host and environment friction | `docs/DEGRADED_MODE_CONTRACT.md` | none for the rows | after G07 (names its command) and G19 (single merge path) |
| G11 | P3-LOW | 2 | Rule lines for separate release and publish calls, full-suite NOT RUN, consumer handoff | `rules/88-l4-local-autonomy.mdc`<br>`rules/48-make-pr-remediation.mdc`<br>`rules/42-no-abandoned-work.mdc`<br>`environment/generated/llm-rules/**`<br>`RULES-MANIFEST.*` | none | after G08 and G19 |
| G12 | P3-LOW | 1 | Route Core-owned Semgrep findings upstream in `ci_triage.py` | `ops/autonomy/ci_triage.py`<br>`tests/ops/autonomy/test_ci_triage.py` | none | none |
| G14 | P3-LOW | 1 | Branch hygiene catches squash merges; self-check runs the claude-code adapter tests | `.github/workflows/branch-hygiene.yml`<br>`.github/workflows/governance-self-check.yml`<br>`tests/github_workflows/` | D4 for scheduled deletion only; the detection change and self-check addition need none | none |
| G15 | P3-LOW | 3 | Settle and state the `semgrep-l9` lane in `make pr` | `ops/scripts/run_pr_gate.sh`<br>`ops/ci_parity/tools.yaml`<br>`tests/ops/ci_parity/` | D8 (option b loosens what `make pr` blocks) | D8 |
| G25 | P3-LOW | 3 | Durable, versioned home for cross-repository contracts (consumer side) | `docs/CROSS_REPO_CONTRACTS.md` | none here; the ` | none |

## Noncollision

- Every write path has exactly one lane. Moves made in rev2 to keep it so:
  - `merge_gate.py` (including the message string rev1 gave G03) belongs to G19 only.
  - `cto_train.py` and the S33 byte-identity check moved from G05 to G02; G05 keeps `cto_integrate.py`.
  - `swarm_role_gate.py`, `session_role.py`, `coding_agent_binding_gate.py` and `settings.template.json`
    belong to G13 (auditor, pool, HOLD in one lane).
  - `cto_campaign.py` (G04a) and `cto_claims.py` (G04b) are split by file; G04a imports G04b's reader.
  - `AGENTS.md` and `CANONICAL_LAW.md` appends belong to G21 only (G15's AGENTS.md text moved there).
  - Rule 48's merge lines are G11's (owner of `rules/*.mdc`); `DEGRADED_MODE_CONTRACT.md:50` is G10's.
- `governance/cto-mode/ownership.yaml` moved to G03a with the hierarchy (S13 included).
- G27 (pack publication) owns its new module and tests; it also edits small call sites in `cto_campaign.py` (G04a), `projection_mode.py` (G03a), `audit_verdict.py` (G20) and `MODE.yaml`/`lcto.md` (G03b), sequenced after those lanes merge, never in parallel.
- **One shared file, sequenced:** `governance/cto-mode/MODE.yaml` is written by G03a (merge, roles,
  invariants, auditor prompt sections) and then by G03b (brief, ASSIGN, check-in, handoff, tooling
  sections). They are not parallel: G03b starts after G03a merges and merges `origin/main` first.
  `tests/ops/autonomy/test_cto_mode.py` follows the same order (G03b adds cases only).
- New test files avoid shared test modules: `test_merge_single_path.py`, `test_merge_policy.py`,
  `test_audit_verdict.py`, `test_swarm_role_gate_pool.py`, `test_swarm_role_gate_hold.py`,
  `test_single_merge_path_inventory.py`.

## Merge order

1. **Wave 1** (no dependencies): G20, G04b, G24, G01, G05, G06, G07, G08, G09 (guard only), G12, G14 (detection
   and self-check).
2. **Wave 2:** G19 and G02 after G20; G23 after G20; G13 and G04a after G04b; G03a.
3. **Wave 3:** G22 after G19, G02, G10, G11; G03b after G03a and G04a; G10 after G07 and G19; G11 after G08 and
   G19; G21 after G19 and G02 and D10; G25; G28 then G26 after the v3.46.0 admission relay (D15).
4. **Wave 4:** G27 after G04a, G03a, G03b and G20 (it edits their files' call sites after them; its own module and tests can land earlier). Per-lane dispatch and proof records: `LANE_STATUS.md`.
4. **Decision-gated parts:** G09 `Repo.mk` (D11), G15 (D8), G14 deletion (D4), G04a `design_first` (D3), G13
   D2/D9 additions, D5 (environment), D7 (no lane).

Each lane publishes one PR against `main`. A dependent lane merges `origin/main` into its branch after its
predecessor lands (never rebase or force-push). Every lane PR is audited by the pool's auditor before the
master merges it (`AUDIT_AGENT.md`); until G19/G20/G23 are live that is enforced by protocol only.

## Pool sizing

Five slots per CTO, one of them the auditor. Wave 1 has eleven small lanes for four builders (three rounds);
waves 2 and 3 reuse the slots. The critical path is G20 → G19/G02 → G22 → G21 (D10).

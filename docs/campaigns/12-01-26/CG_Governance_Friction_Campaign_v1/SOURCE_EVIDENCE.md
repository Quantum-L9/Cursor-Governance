# Source evidence

Every item, every source reference. Statuses were verified against `Quantum-L9/Cursor-Governance` `main`
@ `23e69af7` on 2026-11-30 and rechecked at `35161cfb`: between the two, only `AGENTS.md` (an append), the 2026-11-30 brief folders and `environment/program-execution/scripts/run_campaign.py` (#1152) changed, so every other citation holds at `35161cfb`. Other repositories (l9-ci-core, .github,
IB-Odoo_19, EIE, CEG, Constellation.Gate, Gate_SDK, l9-graphiti-memory) returned REST 403 ("not enabled for
this session"); their items are UNVERIFIABLE_HERE and are recorded, not planned.

## Source keys

| Key | Source |
|---|---|
| A | `docs/end-session-briefs/2026-11-16-odoo-erp-catalog-profiles-eie/{GOVERNANCE_FRICTION_BRIEF,CTO_SWARM_OPERATIONS_BRIEF}.md` @ main |
| B | `docs/end-session-briefs/2026-11-24-erp-worksheet-material-profiles/*` @ `28721f55` (PR #1193) |
| L1, L2, L3 | `docs/end-session-briefs/2026-11-30-layer{1,2,3}-*/*` @ `b7841bf` (PR #1191, merged as `35161cfb`) and @ `28721f55` (L1 GF F7's test path and L3 GF F5 differ between the two refs) |
| GF / CS | GOVERNANCE_FRICTION_BRIEF.md / CTO_SWARM_OPERATIONS_BRIEF.md |
| R1, R2 | `reports/end-session/governance-handoff/2026-11-07-pr839-db9c804b328b.md`, `…/2026-11-12-gate38-ceg469-4fe3fdb7c05b.md` @ `91c281f6` (branch `claude-mobile/relaxed-hamilton-1zs9id-session-brief-1112`) |
| RS1, RS2 | the `session-handoff/` files of the same names @ `91c281f6` |
| H-ENV, H-MIC, H-438 | `docs/handoffs/CLAUDE_CLOUD_ENV_AUDIT_FINDINGS.md`, `L9_PR_REMEDIATION_MICROSCOPE_AUDIT.md`, `PR-438-DEEP-AUDIT-FINDINGS.md` @ main |
| OB-A | Operator-supplied brief A: cto-workflow-v1 friction brief (CTO session_013kCcgP3r2cCMBeBw4JnH4S, 2026-11-23..30), relayed in CTO ASSIGN gov-friction-campaign-01 |
| OB-B | Operator-supplied brief B: EIE CTO governance handoff (2026-11-26..30), same relay |
| OB-C | Operator-supplied brief C: Odoo session governance handoff (2026-11-30), same relay |
| OB-T | Operator-supplied items T1–T17 (2026-11-30), same relay; T18 added by CTO DIRECTIVE the same day |
| DEBT | `python3 ops/autonomy/session_debt.py status` in this container: `PASS: no abandoned work`. The ledger is container-local and held no items, so it contributed none |

## Items

| Item | Sources | Status @ main | Evidence | Owner | Disposition |
|---|---|---|---|---|---|
| F1 Analyze (central Core) red on every PR | OB-A F1; L1 GF F1; L2 GF F2; L3 GF F7; H-438 F-05; RS2 | FIXED (guard PARTLY) | #1166 `12808098`; `tests/ops/scripts/test_makefile_capability_graph.py:29-33,179-190` hard-coded prefix | l9-ci-core + CG | G09; Core probe in CAMPAIGN §D |
| F2 classifier denials on approved actions | OB-A F2; B GF F4; B CS §2; L3 GF F3.2; R2 | PARTLY (host) | `ops/config/merge-authority.json` disabled; `merge_gate.py:1611-1624`; `root_file_advisory.py:1-20` observer only; `operator_merge_instruction.py:9-19` and `merge_gate.py:708` bind an instruction to its own session | host + operator | D2, D9; G03b |
| F3 fork-loop test | OB-A F3 | FIXED | `c95e14f9` (#1203); `ops/scripts/tests/conftest.py:28-151`; `Repo.mk:208-212` | CG | G09 guard; D11 for the fast list |
| F4 bootstrap drift | OB-A F4; H-ENV | FIXED | `ab8045e0` (#1165); `test_cto_mode.py:594,1073,1082,1100,1104` | CG | none |
| F5 gitleaks fixtures | OB-A F5; L3 GF F2, F3.1; L3 CS amend 4 | OPEN | `.gitleaks.toml` 16 lines, no test convention; `MODE.yaml:250` | CG | G03b |
| F6 stale PRs after archive | OB-A F6 | OPEN | `cto_campaign.py:742-801` has no close; `MODE.yaml:367-378` | CG | G04a |
| F7 cross-CTO notices | OB-A F7; A GF F8 | PARTLY | `cto_claims.py:15-16,666-718`; no reader in `cto_campaign.py`; `ownership.yaml:30-39` | CG | G04a, G04b; G03b |
| B1 venv wiped on restart | OB-B | PARTLY | `session_deps_cloud.sh:1-38,272-301,517,685`; `web/setup.sh:272-277` | CG + host | G07, G10 |
| B2 Postgres/Redis down | OB-B | OPEN (consumer) | no service logic in governance | EIE + host | CAMPAIGN §D; G10 row |
| B3 `language: system` hooks | OB-B | FIXED on the governance path; consumer OPEN | `.pre-commit-config.yaml:55-117`; `run_pr_precommit.sh:53-58,211-225`; `run_pr_gate.sh:264-266` | EIE | CAMPAIGN §D; G07 warning |
| B4 launch-spec denial | OB-B; L2 CS §1 | FIXED (intended) | `swarm_role_gate.py:20-21,76-87,127-135`; `MODE.yaml:279-281,319`; `projection_mode.py:447,959-971` | CG | none |
| B5 `semgrep-l9` in make pr | OB-B; R1; RS1 | OPEN (decision) | `run_pr_gate.sh:998-1030`; `ops/ci_parity/README.md:92-96`; `tools.yaml:233-255` | operator | D8, G15 |
| B6 restarts restore venv/services | OB-B | PARTLY | as B1 and B2 | CG + EIE | G07, G10 |
| C1 branch deletion refused | OB-C F1; L1 GF F8; L3 GF F3.4; L3 CS §3 | PARTLY | `.github/workflows/branch-hygiene.yml:9-10,22,40,66-73`; `delete_branch_on_merge: true` (CG); `stack_safe_merge.py:49-55` | host + repo settings | G14, D4 |
| C2 merge permission refused from a CTO | OB-C F2 | as T1/F2 | — | host + operator | D1 |
| C3 stash probe / compound command | OB-C F3; R2 | FIXED (intended); doc gap | `git_guardrails.py:906-920,953-960,2168-2195`; `local_execution_gate.py:365-379,686-695`; `rules/54-context-sensitive-git-guardrails.mdc:52` | CG | G11 |
| C4 Odoo enterprise fixture | OB-C F4; B GF F1 | UNVERIFIABLE_HERE | only governance reference: `tests/ops/autonomy/test_cto_integrate.py:431-435` | IB-Odoo_19 | CAMPAIGN §D |
| C5 Mac folder not offered | OB-C F5 | OPEN (host) | no doc in repo | host | G10 row |
| C6 CodeRabbit limits / keys | OB-C F6; A GF F5; B GF F7 | UNVERIFIABLE_HERE | `CODERABBIT_ACTIVATION.md:9,15,21,23,32`; no `.coderabbit.yaml` here | .github / Odoo / operator | CAMPAIGN §D |
| C7 Sonar coverage partial | OB-C F7; L3 GF F7 | UNVERIFIABLE_HERE | CG analogue handled: `sonar-project.properties`; `sonarcloud.yml:10-21` | IB-Odoo_19 | CAMPAIGN §D |
| C8 GraphQL refused | OB-C F8; R1; R2; H-MIC F14 | FIXED (documented) | `DEGRADED_MODE_CONTRACT.md:49,127-128,236-243,258-266,274`; `ops/scripts/lib/gh_subscribe_pr.sh:1-27` | host | none |
| C9 session_debt handoff reads CG only | OB-C F9 | OPEN | `session_debt.py:297-306,348,507-535`; `session_handoff.py:278-289` | CG | G08, G11 |
| T1 relayed merge refused; protocol says a reporting CTO merges | OB-T | OPEN | `MODE.yaml:158-162,207,221-222,256,312`; `lcto.md:132-133,146`; `merge_gate.py:204-209`; `CANONICAL_LAW.md:1467,1701-1712,1781-1790` | operator | D1 (decided), G03a |
| T2 memory connector timeout | OB-T | PARTLY | `CANONICAL_LAW.md:2042-2060`; `memory_writeback.py:400-409,489`; `memory_prefetch.py:281-317,397-463`; `DEGRADED_MODE_CONTRACT.md:22-24,45,368-380` | host + CG | G03b, G10 |
| T3 transcript telemetry | OB-T | OPEN | `cto_campaign.py:86,742-801`; `MODE.yaml:225-229,307` | CG + host | G03b, G04a digest |
| T4 overlap gate on dormant PR | OB-T; L3 GF F4; L3 CS amend 2 | OPEN | `pr_overlap_check.py:210-228,581-585`; `surface_profile.yaml:200` | CG (host for `ignore`) | G06 |
| T5 authorize-release + make pr chained | OB-T; OB-C F3; R2 | FIXED (intended); doc gap | `local_execution_gate.py:365-378,692`; `AGENTS.md:1739` | CG | G11 |
| T6 check-in argument order | OB-T | FIXED | `23e69af7` (#1206); `cto_campaign.py:544-550` | CG | none |
| T7 first-publication gate uses cwd | OB-T | PARTLY; repro confirmed | `first_publication_gate.py:384-438,470,477-504`; `local_execution_gate.py:981-989,1056-1075,1223-1227` | CG | G01 |
| T8 read-only lane cannot publish after ASSIGN | OB-T | OPEN (protocol) | phrase absent from repo (host classifier); `MODE.yaml:251-258,294` | CG + host | G03b |
| T9 pool membership unchecked | OB-T | OPEN | `swarm_role_gate.py:166-198,205-217`; `session_role.py:67-71,149-170`; `cto_campaign.py:226-242` | CG | D6 (decided), G13 |
| T10 host python3 is not 3.12 | OB-T | PARTLY | `.python-version:1`; `pyproject.toml:6`; `session_deps_cloud.sh:276,278`; `AGENTS.md` §5 | consumer + CG | G07, G10 |
| T11 full make test refused | OB-T | FIXED (intended); doc gap | `local_execution_gate.py:455-486,577-585,755`; `surface_profile.yaml:479-486`; `tests/ops/autonomy/test_gate_full_pytest.py` | CG | G11 |
| T12 Gate_SDK archive 403 | OB-T | PARTLY documented | `/root/.ccr/README.md:54-59`; `DEGRADED_MODE_CONTRACT.md:469,496` | host + Gate | D5, G10, CAMPAIGN §D |
| T13 CEG Sonar has no coverage | OB-T | UNVERIFIABLE_HERE | CG analogue `sonarcloud.yml:10-21` | CEG / operator | CAMPAIGN §D |
| T14 Core Semgrep 91 FPs on CEG tests | OB-T; R1; RS1; R2 (S12) | UNVERIFIABLE_HERE | `ci_triage.py:13`; CEG table `.l9/cto-mode/semgrep-triage-2026-11-30.md` (CEG CTO workspace, not readable) | l9-ci-core | CAMPAIGN §D; G12 |
| T15 operations-brief points | OB-T; B CS A1-A5, §5 | OPEN except stack landing | schema has no design field; `cto_campaign.py:314-330`; `cto_integrate.py:980`; `cto_train.py:802-811` (FIXED); no close command | CG | D3, G04a, G05, G03b |
| T16 seeder regression | OB-T | UNVERIFIABLE_HERE (REST 403) | Quantum-L9/.github#283 | .github (deferred by operator) | CAMPAIGN §D, reference only |
| T17 invariant vs #1199 | OB-T | CONFIRMED contradiction | `MODE.yaml:191-197` vs `:215-233,307,329`; `swarm_role_gate.py:96-97`; `test_cto_mode.py:621` | CG | FIXED #1207 |
| T18 stack_safe_merge method choice | CTO DIRECTIVE 2026-11-30 | OPEN | `stack_safe_merge.py:152-153,471-530,549-573,1163-1193` (read at `35161cfb`) | CG | G02 |
| X1 archived PE_ROOT `parents[3]` | CTO ASSIGN | CONFIRMED | `compile_activation_files.py:26`; `run_campaign.py:46,1055,1082,1268-1271,3326-3327` (lines at `23e69af7`; #1152 changed this file before `35161cfb`); `test_activation_receipt.py:19-26` | CG | FIXED #1208 (`a9931703`) |
| X2 #1193 stacked and behind | CTO ASSIGN | RESOLVED | #1191 merged `35161cfb`; #1193 retargeted to main 23:14:21Z | CG | merged `9d8be07b` |
| S13 ownership routing beyond CI | A GF F8 | PARTLY | `governance/cto-mode/ownership.yaml:30-39` | CG | G03b |
| S14 account fields hand-pasted | H-ENV | UNVERIFIABLE_HERE | `docs/account-fields/SETUP_SCRIPT.md:4`; `MODE.yaml:283-285` | operator | CAMPAIGN §D |
| S16 Actions outages | A GF F1; R2; RS2 | OPEN (host) | `DEGRADED_MODE_CONTRACT.md:496` covers only the 403 | host | G10 |
| S17 Odoo.sh has no process env | A GF F2 | OPEN | none in repo | IB-Odoo_19 | CAMPAIGN §D |
| S18 Production ruleset vs Odoo.sh Merge | A GF F3 | OPEN | none in MODE | IB-Odoo_19 / operator | CAMPAIGN §D |
| S19 Copilot reviews first push only | A GF F4.2-3 | OPEN (host) | `skills/l9-pr-remediation/references/code-review-agents.md:19-29` | host | CAMPAIGN §E |
| S22 agents act as the operator's identity | A GF F7 | OPEN (host) | no footer filter in `ops/` or `hooks/`; seen again in this design session (own reply arrived as a PR event) | host | CAMPAIGN §E |
| S25 worker restart drops calls | A GF F11; A CS §2; L1 GF F9 | PARTLY | `MODE.yaml:410-412` | host | G10 |
| S29 swarm tools prompt | A CS A3 | PARTLY | `settings.template.json:340-342` (`3442ca5d`, #1021) | CG + operator | D9 |
| S31 handoff verb | A CS A7 | PARTLY | `cto_mode.py:8`; `MODE.yaml:367-378` | CG | backlog |
| S32 runbooks only in scratch | A CS §5 | OPEN | no clause | CG | G03b |
| S33 stack landing improvised | B GF F5; B CS A4, §5 | PARTLY | `cto_train.py:1-41` (`ab8045e0`) | CG | G05 |
| S34 green CI does not wake | B GF F6 | OPEN (host) | `MODE.yaml:318` | host | G10 |
| S35 LICENSE root-file on Odoo | B GF F8 | UNVERIFIABLE_HERE | `ops/config/root-file-protection.json:54` (CG only) | IB-Odoo_19 | CAMPAIGN §D |
| S36 MCP tools retired / clock drift | B GF F9 | OPEN (host) | rule 62 REST fallback | host | G10 |
| S37 proxy CA in docker build | B GF F2 | UNVERIFIABLE_HERE | — | IB-Odoo_19 | CAMPAIGN §D |
| S38 lane dispatched without a design | B CS A1, §5 | OPEN | no MODE setting | CG + operator | D3, G04a |
| S39 PR question answered from memory | B CS A2, §5 | PARTLY | `MODE.yaml:415-416` | CG | G04a, G03b |
| S40 integration skipped foreign PRs | B CS A3; B GF F10 | PARTLY | `cto_claims.py` docstring; `cto_integrate.py:980` | CG | G05 |
| S41 close-out by hand | B CS A5 | OPEN | no close command | CG | G04a |
| S42 module placement surfaced late | B CS A6 | OPEN | — | CG pack template | backlog |
| S43 claims release self-asserted | L1 GF F2; L1 CS A1; L2 GF F3; L2 CS A3 | PARTLY | `MODE.yaml:406-409` | CG | G04a |
| S44 retargeted child, parent squashed | L1 GF F3; L1 CS A5; L3 GF F1; L3 CS amend 1 | FIXED | `stack_safe_merge.py:61-67,384-399` (`ab8045e0`); `MODE.yaml:423` | CG | none |
| S45 usage limit stranded a commit | L1 GF F4; L1 CS A3; L2 GF F1; L2 CS A1-A2 | OPEN | `ops/scripts/session_end_preserve.py:4,11`; `MODE.yaml:293` | CG + operator | D7 |
| S46 archive drops registers | L1 GF F5; L1 CS A4, §6 | PARTLY | `MODE.yaml:401-402` | CG | G03b |
| S48 path-dependent tests | L1 GF F7; L3 GF F8 | UNVERIFIABLE_HERE | — | l9-graphiti-memory | CAMPAIGN §D |
| S49 clone removal helper | L1 GF F8 | PARTLY | `cto_integrate.py:283-323`; `git_guardrails.py:120` | CG | backlog |
| S50 sibling-CTO relays | L2 GF F4; L2 CS A5 | PARTLY | `MODE.yaml:215-232,308`; `5ebefc98` | CG | D1 outcome |
| S54 coordinator powers | L3 GF F3.3; L3 CS amend 2 | OPEN | no clause | CG | G03b |
| S56 stale check-ins after merge | L3 GF F6; L3 CS amend 3 | PARTLY | `MODE.yaml:415` | CG | G03b |
| S57 one PR for many close-out briefs | L3 CS amend 5 | OPEN (practised in #1191/#1193) | — | CG | G03b |
| S58 Gate_SDK venv and tags | R1 | UNVERIFIABLE_HERE | — | Gate_SDK / host | CAMPAIGN §D |
| S59 raw `git worktree add --detach` denied | R1 | PARTLY | `worktree_isolation_gate.py:239-246`; `worktree_add_wired.sh:5` | CG | G10 |
| S62 meta injector misses untracked files | R2 | UNVERIFIABLE_HERE | — | CEG | CAMPAIGN §D |
| S67 claude-code adapter tests not in CI | H-ENV F-02 | PARTLY | `test_memory_front_door.py:146`; `governance-self-check.yml:126` | CG | G14 |
| S20, S23, S27, S28, S30, S47, S51, S53, S60, S61, S63–S66, S68, S69 | A, B, L1–L3, R2, H-ENV, H-MIC (see `CAMPAIGN.md` §F) | FIXED | see `CAMPAIGN.md` §F | CG | none |
| S52 CTO archived by accident | L2 GF F6 | no action (brief) | — | — | none |
| S55 flaky PG test | L3 GF F5 | FIXED upstream per brief | l9-graphiti-memory #174 `a5cf163` (not readable) | l9-graphiti-memory | none |

Mapped duplicates (same item, listed under its first id): S1 → F1; S2 → F2/T1; S3 → F5; S4 → T4; S5 → C1;
S6 → T5; S7 → C8; S8 → C6; S9 → C7; S10 → C4; S11 → B5/T14; S12 → T14; S15 → B4.

## rev2 additions (2026-12-01, verified on `main` @ `9d8be07b`)

| Item | Source | Status | Evidence | Owner | Disposition |
|---|---|---|---|---|---|
| Single merge path (operator: "Merge tool should be safe merge Py script…") | CTO ASSIGN rev2 + CTO DIRECTIVEs 2026-12-01 | OPEN | Under `disabled`, `merge_gate.py:1618-1623` allows raw transports; recognisers `:124-130,176-192,313-370,1403-1433,1449-1497,1534-1575,1654-1682`; precedent `first_publication_gate.py:441,622-679`, `local_execution_gate.py:730,881` | CG + operator (D10) | G19, G02, G22, G21 |
| Merge-path inventory (every other merge instruction) | same | OPEN (live redirects listed) | `skills/l9-pipeline-orchestrator/SKILL.md:56-70`, `README.md:53-96`, `automerge_gate.py:13-14`, `apply_branch_protection.py:17,209,216`; `surface_profile.yaml:518-527`; `rules/48-make-pr-remediation.mdc:18-22,111-125`; `AGENTS.md:2364-2371`; `CANONICAL_LAW.md:505-511,690-712,1529-1530,1794-1796`; `doctrine-map.md:20`; `run-contract.md:115`; `docs/DEGRADED_MODE_CONTRACT.md:50`; `learning/failures/learned-lessons-corpus.md:637,656`; `repeated-mistakes.md:116,239`; plan `:589`. Already correct: `skills/l9-pr-remediation/SKILL.md:63,180,205,210-219`; `cto_train.py:421-435`; `pr_fleet.py:807-823` | CG | G22, G11, G10, G21 |
| Approved 6: stacked child on a repo that forbids merge commits | EIE #433/#434 (CTO ASSIGN rev2) | OPEN | no `allow_*_merge` read in `ops/autonomy/`; `stack_safe_merge.py:642-697` fails on both transports with gh's raw exit | CG | G02 |
| T18 / declared parent squashed | Gate #57, Governance #1193 | OPEN | `stack_safe_merge.py:152-153,471-529,1188-1194` | CG | G02 |
| X3 `merge_gate` treats a search for merge text as a merge | this design session, 2026-12-01 (research subagent's `rg 'gh pr merge'` denied) | OPEN | `merge_gate.py:1420-1433` (regex `:1427`), child check `:1611-1612` | CG | G19 (5) |
| Audit agent (D1 + operator audit and tests rulings) | CTO ASSIGN rev2 + DIRECTIVEs | OPEN (design) | `skills/l9-pr-audit/SKILL.md:13,19,24-31,53,77,82,163`; `schemas/audit-output.schema.json:556,1593`; `session_role.py:44-52`; `swarm_role_gate.py:127-135`; `coding_agent_binding_gate.py:302-305`; ADR-0052 `:42-53`; `first_publication_gate.py:666-675` | CG + operator (D10, D12, D14) | `AUDIT_AGENT.md`; G20, G23, G13, G03a, G19, G02 |
| Approved 1: per-repo merge policy | same | OPEN | `merge-authority.json` global (`merge_authority_switch.py:24-46`); `publish-authority.json` per-repo is publish-only (`publish_authority.py:130`) | CG + operator (D13) | G19 |
| Approved 2: campaign HOLD | same | OPEN | no hold/pause/GO in `cto_campaign.py:17-24`, `cto_mode.py`, `swarm_role_gate.py`, `MODE.yaml` | CG | G04a, G04b, G13 |
| Approved 3: durable decision ledger | same | OPEN | `cto_campaign.py:11-14,61,103-112,153-157`; `.gitignore:119`; `projection_mode.py:49-94`; `MODE.yaml:414-417` ("survives worker restarts" only) | CG | G04a, G04b |
| Approved 4: cross-repo contract home | same | PARTLY (canonical home exists) | `Quantum-L9/.github` `semantics/contracts.yaml:1-29` @ `d0d2927`; L9-OWNER-001 `semantics/invariants.yaml:25-32`; `generated/governance/domain_contracts_conformance/` | .github + CG | G25; CAMPAIGN §D |
| Approved 5: refresh a running CTO's protocol | same | OPEN | `projection_mode.py:748-750,791-843` (digest only), `build_launch_spec :447-475`; `cto_mode.py:20-37`; rule 55; `swarm_role_gate_wrap.py:16` | CG | G03a (3) |
| Approved 7: false `explicit_hint` | same; seen repeatedly in this design session | OPEN, reproduced | `route_prompt.py:64-65,83-88,96-107,164-193,285-297`; `user_prompt_skill_router.py:74-95`; `before_submit_skill_router.py:75-80,152`; `AUTONOMY_MANIFEST.yaml:248-292,764-806` | CG | G24 |
| Approved 8: master role vs push rules | same | OPEN (doc) | `MODE.yaml:212-213,234-236`; host hook `/root/.claude/stop-hook-git-check.sh` (`launcher-settings.json:13-23`); repo Stop hooks observe only (`memory_writeback.py:400,489`); `session_debt_wrap.py:4-7` (not on Stop) | CG (doc) + host | G03b, G11 |
| G09 fast-list join made a decision | CTO review note | — | `Repo.mk:208-212`; Core expense judge must stay BOUNDED_FAST | operator | D11 |

| Auditor as a first-class projection-bound mode | CTO DIRECTIVE 2026-12-01 (operator ruling) | OPEN, BLOCKED on .github | `governance/architect-mode/MODE.yaml:12-40`; `governance/coding-agent-mode/MODE.yaml:59-64`; `ops/autonomy/coding_agent_mode.py:24-41`; `ops/autonomy/projection_mode.py:136-160,344-345,447-475,587-600,649-707`; `governance/projection-bindings/architecture.yaml:12-30`; `.github` `semantics/projection_profiles.yaml:1454-1479`, `domain_consumer_bindings.yaml:199-209`, `AGENTS.md:164` @ `d0d2927` | .github + CG | XG1, G26 (D15) |
| Role hierarchy and boundaries | CTO DIRECTIVE 2026-12-01 (operator ruling) | PARTLY enforced | see `HIERARCHY.md` (each boundary: gate and line, or gap and lane) | CG | G03a, G13, G19, G20 |

| Auditor write path (interim Odoo auditor, 2026-12-01T00:41Z) | CTO DIRECTIVE 2026-12-01 | OPEN (design) | `first_publication_gate.py:605-620,666-679`; `open_pr_probe.py:86-98`; ADR-0052 `:42-53` | CG | AUDIT_AGENT.md write path; D16 |
| X4 ADR-0052 scope check fails open on REST-only surfaces | found in this design pass, 2026-12-01 | OPEN | `first_publication_gate.py:546-560` (GraphQL `gh pr view --json files`), `:582-602`; `docs/DEGRADED_MODE_CONTRACT.md:49` | CG | G01 |
| Verdict findings must cite decision/invariant ids | interim auditor first live result, 2026-12-01 | OPEN (design) | three CI-missed findings on a docs/ADR PR, each tied to a decision or invariant id | CG | G20 |

| `contracts-conformance@1` → `@2` successor (v3.46.0 candidate) | CTO DIRECTIVE 2026-12-01 (.github lane finding) | OPEN (design; waits for admission) | 27 files via `git grep -n "contracts-conformance@1"` on `a9931703`: hand-edited `governance/projection-bindings/contracts-conformance.yaml:27,31,33-34,59,66`, `governance/cto-mode/MODE.yaml:68-71`, `governance/architect-mode/MODE.yaml:70-72`, `governance/host-bindings/cursor.yaml:63-66`, `governance/authority-bindings/coding-agent-domain-binding.yaml:43`, `tools/authority/produce_projection_bundle.py:81-83`, `.github/workflows/l9-projection-bundle-trusted-replay.yml:89`, `commands/lcto.md:46`, `commands/architect.md:21`, `skills/l9-strategic-plan/references/l9-consumer-binding.md:21`, `governance/planner-mode/MODE.yaml:49`; generated `generated/governance/domain_contracts_conformance/**`; tests `test_cto_mode.py:75`, `test_host_binding.py:27`, `test_planner_mode.py:51` | CG | G28 |

Status changes since rev1: T17 FIXED by #1207 (`4689e2ac`); X2 merged as `9d8be07b`; X1 merged as #1208 (`a9931703`, 2026-12-01).

## Sources not read or read in part

- Other repositories: REST 403 as above.
- `docs/handoffs/CODEQL_ROLLOUT_HANDOFF.md`, `COPILOT_REVIEW_ROLLOUT_HANDOFF.md`: headings only (admin runbooks).
- `docs/handoffs/PE_CONTROLLER_AUDIT_REMEDIATION_REPORT.md`, `PE_SWARM_MEMORY_REMEDIATION_FINDINGS.md`,
  `PR-438-DEEP-AUDIT-FINDINGS.md` F-06..F-18: product defects, not friction; excluded.
- `docs/handoffs/L9_PR_REMEDIATION_HARDENING_BRIEF.md`: §15 only.
- SESSION_BRIEF.md and CLOSE_OUT_RECEIPT.md files: outside scope.
- The operator-supplied briefs (OB-A, OB-B, OB-C, OB-T) were received as relayed text, not as files.

MODE.yaml line numbers in the rev1 rows are at `23e69af7`; #1207 changed MODE.yaml before `9d8be07b`. rev2 rows and lane files cite `9d8be07b`.

## Addendum 2026-12-01: FINDING N-RED and proposal (CTO directive; verified on `main` @ `78af226f`)

| Item | Sources | Status @ main | Evidence | Owner | Disposition |
|---|---|---|---|---|---|
| N-RED: full-suite nightly red 8 nights, nobody acting | CTO directive 2026-12-01 | OPEN | `.github/workflows/l9-lint-test.yml:31` (`cron: "37 6 * * *"`). Scheduled runs failed every night 11-24 through 12-01; the latest is run 46594738875 at `0bcad36f`. 48 failed / 2 errors, all `No module named 'tools.authority'`, caused by the manus adapter conftest shadowing the repo `tools` namespace package | CG | G31 TOOLS-SHADOW (auditor Lane G red-first, builder Lane A) |
| Canonical-identity projection stale | CTO directive 2026-12-01 | OPEN | stale against `.github@d0d29272`, every 6h since at least 11-28 | CG | G32 IDENTITY-REGEN (build approved; merge needs the master's review of the diff) |
| Projection-bundle verify `architecture_intelligence` STALE | CTO directive 2026-12-01 | OPEN | since 11-21; the gate-sdk id collision (`.github` G-AMB #288) | `.github` (operator's v3.47.0) | no lane |

PROPOSAL (not built): "a red nightly gets a lane within one day".

1. Mechanical: each scheduled workflow opens or updates one labelled issue on failure and closes it on the next success, so a red nightly cannot be silent.
2. Owner: the CTO check-in duty (`governance/cto-mode/MODE.yaml` `cto_wakeup`, line 322) reads open nightly-failure issues and must assign or defer each within 24h. A hook alone is rejected, because it only sees sessions, not schedules.

## Addendum 2026-12-01: F-G32 consumer projection pinned by a dependency constant (verified on `main` @ `0c3eea1f`)

- **Coordinate emitted.** Cursor-Governance emits the identity projection receipt's `source_revision`
  as the assertion's governing coordinate `global_identity_authority_revision`
  (`ops/memory/print_agent_assertion_env.py:253`).
- **Coordinate expected.** The bound memory release is `l9_graphite_memory` 3.0.1
  (`ops/config/memory-binding.json`: `expected_package_version` 3.0.1, `ref` / `memory_sha`
  `96ed99eb172bb3b7433600db8581991c4c890737`). It hard-codes
  `GLOBAL_IDENTITY_AUTHORITY_REVISION = "9b27869dd893fcd28f76f99c9184a90435542c76"` in
  `l9_graphite_memory/contracts/identity.py:40`, and the same revision appears in its bundled corpus
  (`resources/repository_corpus.yaml`, `resources/repository_corpus.receipt.yaml`). Verified in the
  installed 3.0.1 wheel.
- **Effect.** Regenerating our projection at `.github` `d0d29272` (admitted v3.44.0, ADR-041,
  `.github` #275) is #1270, head `35f4bc38e4cfcbd9d8567ee707b260e77f426147`. It fails the required check
  "Exact-head memory lifecycle proof" (run 46649651592, job 142650094486): `3 failed, 5 passed`. The
  failures are in `tests/ops/memory/test_cross_repo_lifecycle.py`
  (`test_canonical_actor_identity_handoff`, `test_stdio_mcp_write_persists_across_restart`,
  `test_postgres_selection_refuses_without_sqlite_fallback`), each with
  `AuthenticationError: identity assertion governing coordinate global_identity_authority_revision is
  not 9b27869dd893fcd28f76f99c9184a90435542c76`.
- **Rejected locally.** Emitting the package's revision instead of the receipt's: it loosens an
  identity check, because the coordinate would no longer name the authority our projection was
  generated from.
- **For the operator** (`Quantum-L9/l9-graphiti-memory` has no CTO), two fixes:
  - (i) Re-pin the constant and the corpus to `d0d29272`. This is the smaller change, but it recurs at
    every `.github` identity change.
  - (ii) **Recommended:** read the authority revision from the consumer's verified receipt, or accept
    any admitted revision that the receipt digest-binds. This stops the recurrence.
- **Meanwhile** the 6-hourly `l9-canonical-identity-projection` job stays red. It is detection-only
  and has no runtime effect. G32 (#1270) is HELD (master decision (b)) and labelled
  `blocked-by:l9-graphiti-memory`; see LANE_STATUS.

## Addendum 2026-12-01 (Governance CTO session_013kCcgMLqRNCpcxNhu45DGi, resumed campaign)

- **Correction to the F-G32 addendum above.** It calls "Exact-head memory lifecycle proof" a *required* check. It is
  not: the `main` rulesets require Analyze (central Core), Lint and Type Check, Test Suite, Root-file append-only gate,
  governance-self-check and repo-hygiene (read over REST, 2026-12-01). The memory proof is red on #1270 for the
  reason stated there, and on Dependabot PRs because Dependabot runs receive no token (`Input required and not supplied: token`).
- **F-G32 resolution path (master, 2026-12-01).** The memory release 3.1.0 accepts the `.github` `d0d29272` receipt and
  refuses the superseded revisions. The projection regeneration and the memory pin bump must land in ONE PR, because
  either half alone breaks memory for every session. The memory campaign's lane CG-PIN carries #1270's two generated
  files unchanged from head `35f4bc38e4cfcbd9d8567ee707b260e77f426147` together with the pin bump, after 3.1.0 is released.
  #1270 is FROZEN (head must not move) and is closed as superseded when CG-PIN merges, with a comment naming CG-PIN's PR
  and merge sha. Dependabot #1202 (same `pyproject.toml`/`uv.lock`) gets no GATE until CG-PIN has merged.
- **Finding F-PIN-LOCKSTEP.** The memory package still holds the identity authority revision as a constant, so every
  future `.github` identity admission repeats this lockstep (projection plus pin in one PR). Owner: the memory campaign
  (MEM-STATE-01 design, and the memory repository).
- **Finding F-STRICT-SHARED-MAIN (friction).** `main` requires strict up-to-date status checks and is shared by two
  campaigns. Every foreign merge turns each in-flight ready PR into another CI cycle plus an auditor re-bind (#1271
  caught up three times on 2026-12-01). Mitigation in force: the master's one-PR merge window. Whether `main` should
  require strict up-to-date at all is a branch-protection decision for the operator.
- **Finding F-BYPASS (lane G34).** The environment's GitHub credential can bypass ruleset `main-protection` (id 20855699),
  and `stack_safe_merge.py --run` merged #1281 and #1278 while each was `behind`. G34 makes the tool refuse what a
  non-bypassing actor could not merge.
- **Finding F-GATE-WRAPPER (proposed lane G35).** Reported by the master from the `.github` swarm on 2026-12-01: `(time make test)`
  passed `ops/autonomy/local_execution_gate.py`, which refuses a bare `make test` in a chat turn. The refusal is at
  `local_execution_gate.py:754-755` (`_full_pytest_deny_reason`, line 577). It judges segments from
  `command_parse.split_segments` (`command_parse.py:113`), which splits on `&&`, `||`, `;`, `|` and newline but does not
  unwrap a subshell `( … )`, `time`, `env`, `nice`, or `bash`/`sh -c '…'`. Fix: unwrap those, recursively, before
  classification, with one refusing test per wrapper and pass-through cases for wrapped targeted runs. Paths:
  `ops/autonomy/command_parse.py`, `ops/autonomy/local_execution_gate.py`, new `tests/ops/autonomy/test_gate_wrapper_unwrap.py`.
  Sequenced after MQ-c (shared parser). runtime-impact: every session's shell gate refuses wrapped full-suite runs.
- **Hazard H-TMPDIR (owner: memory campaign lane VALIDATOR-A4).** Verified by the master at `main` `92d7ed71`:
  `environment/agents/tools/test_validators.py:186` runs `shutil.rmtree(p.parent.parent)` where `p` is
  `<TMPDIR>/l9vtest_*/pack`, so the T4 cleanup deletes `$TMPDIR` itself; with `TMPDIR=/tmp` it wiped `/tmp` in an agent
  container of the memory campaign, including the commit signer. Standing instruction to this pool (2026-12-01T19:11Z):
  never execute that file until VALIDATOR-A4 merges; collection only is safe. G30 must not add
  `environment/agents/tools` to `REPO_TEST_FAST_PATHS` before then. The suite runs in no CI job.

## Addendum 2026-12-01 (evening)

- **F-CLASSIFIER-PUBLISH.** lane-b (session_013kCcgPtNYA5Z4VHZNuajnX) had `PR_REMEDIATE=0 make pr` refused by its
  auto-mode classifier as "Unsanctioned Communication" when the publish came from a later cross-session message
  ("GATE publish 1274"). The same day lanes a, c, d, the auditor and the CTO published through `make pr` without
  refusal. Held at local head; no reroute.
- **F-CROSS-SESSION-PUBLISH (master directive 19:45Z).** Remedy: every builder brief carries its own publish step; a
  later GATE only confirms timing. lane-b stood down by directive (its archive was refused as destructive); lane-e
  republished G33 as G33-R (#1307) from its launch brief without refusal.
- **F-BOARD-WORKFLOW-WAIT.** See MQ-e item 5 amendment.
- **November queue.** The 8 failed entries were real (`test_egress_boundary.py`), see
  [facts/merge-queue-activation-runbook.md](facts/merge-queue-activation-runbook.md).
- **G-SEMGREP site 4.** `tests/skills/dotgithub_read_secret.py:17` (`hardcoded-credential`) is a false positive (a
  GitHub Actions secret-reference string). The l9-ci-core CTO (2026-12-01 20:57Z): it does not block Analyze (central
  Core) today because the required check judges against the baseline (L9b canary run 46732936341, 0 blocking
  findings); it would block a PR that changes or re-adds that line. It is SDK rule lane case 1 (narrow the
  `secrets.<NAME>` reference), tests first. The test is not suppressed or rewritten here.
- **Pin inventory.** [facts/pin-inventory.md](facts/pin-inventory.md); the SDK hand pin in `ops/ci_parity/tools.yaml`
  is stale against Core's `7de738e9` since L9b.

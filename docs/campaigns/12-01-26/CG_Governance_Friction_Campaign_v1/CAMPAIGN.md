# Campaign contract

`CG-GOV-FRICTION-2026-12-01-v1`. Design only. This pack is a plan, not authorization: it launches nothing, grants no permission
and changes no gate. Execution needs a CTO activation and, for gated parts, the operator decisions in §C.

## A. Frozen intent

1. Remove governance friction that sessions hit repeatedly, by the smallest change at the owner that can fix it.
2. Nothing in this campaign weakens a gate, a test or merge authority. Where a fix would loosen what a
   session may do, it is an operator decision (§C) and is marked so in the lane.
3. One bounded change per lane, disjoint write paths, one PR per lane through `PR_REMEDIATE=0 make pr`.
   No agent merges; merge follows the model the operator picks in D1.
4. Protected root files are append-only (`ops/config/root-file-protection.json`, `AGENTS.md` §14).
5. Items owned by another repository or the host are recorded with their owner and workaround, not
   implemented here.

## B. Lanes (Cursor-Governance)

See `LANE_MATRIX.md` and `lanes/`. Priority order: G01, G02, G03 (P1), then G04–G09 (P2), then G10–G15 (P3).

## C. Operator decisions

| Id | Question | Options | Recommendation | Lane | Loosens? |
|---|---|---|---|---|---|
| D1 | Merge model for CTO sessions (T1) | (a) codify today: agents publish, CTOs prove and report ready-to-merge, only the master merges on the operator's chat instruction; (b) keep 'reporting CTO merges on master directive', backed by a per-PR/head operator grant the reporting CTO can read (GitHub `authorize merge` line under strict mode); (c) the operator merges by hand, CTOs only report. | (a). Text-only; narrows a reporting CTO. | G03 part (a) | no (a, c); (b) touches merge authority |
| D2 | Pre-approve `stack_safe_merge.py` for CTO sessions (F2) | Add one exact allow rule so merges through the tool no longer prompt; `merge_gate` still runs as PreToolUse. | Operator's call. Under `enforcement: disabled` the prompt-free path would rest on merge_gate alone, which allows every merge except the never-waive set. | G13 if approved | YES, loosens |
| D3 | Design-first as a campaign setting at activation (T15, S38) | `init --design-first` sets `design_first: true`; the CTO dispatches no coding lane before the design PR is approved. | Adopt; default stays off. | G04 field | no |
| D4 | Scheduled deletion of merged branches by CI (C1) | Weekly branch-hygiene deletes merged branches instead of reporting. | Operator's call; destructive automation. | G14 | no (CI action, not a session power) |
| D5 | Allow `codeload.github.com` in the cloud environment (T12) | Lets archive-URL locks resolve through the proxy; alternative is Gate switching to `git+https://…@<sha>` pins. | Prefer the Gate lock change (consumer-owned). | none (environment setting) | YES, widens network reach |
| D6 | Pool-membership restriction in `swarm_role_gate` (T9) | Deny steering calls to sessions outside the CTO's recorded pool. | Adopt. | G13 | no, narrows |
| D7 | Push preserved refs when a session stops on an API error (S45) | `session_end_preserve.py` pushes `refs/l9/preserved/...` on an api_error stop so a usage limit cannot strand commits. | Operator's call: it adds a publication path outside `make pr`. | none until approved | YES, new publication path |
| D8 | `semgrep-l9` in `make pr` (B5) | (a) keep blocking as shift-left and fix the wording; (b) advisory. | (a). | G15 | (b) loosens |
| D9 | Pre-approve CTO-side swarm tools in the claude-code settings template (S29) | `create_session`, `archive_session`, `send_later`, `delete_trigger` stop prompting. | Operator's call. | G13 if approved | YES, loosens |

## D. Owned elsewhere (recorded, not planned)

| Item | Owner | Note |
|---|---|---|
| F1 readiness probe before a check is made required | Quantum-L9/l9-ci-core | Core publishes a consumer-readiness probe; CG guard is G09. l9-ci-core#366 not readable here (REST 403). |
| T14 / S11 / S12 Semgrep false positives and `.semgrepignore` dropping defaults | Quantum-L9/l9-ci-core | Waivers live in Core; CEG table at `.l9/cto-mode/semgrep-triage-2026-11-30.md` (CEG CTO workspace). CG side is G12. |
| B5 Core side (nightly-only Semgrep) | Quantum-L9/l9-ci-core | `docs/semgrep-runs-nightly.md` per `ops/ci_parity/README.md:92-96`; not readable here. |
| T16 seeder regression | Quantum-L9/.github | Tracked in Quantum-L9/.github#283, deferred by the operator. Referenced, not planned. Issue not readable here (REST 403). |
| C6 CodeRabbit renderer and plan | .github (renderer), cryptoxdog/IB-Odoo_19 (3 unrecognised keys), operator (plan) | `docs/campaigns/11-20-26/L9_CI_Unified_Leverage_Campaign_v1.7.1/CODERABBIT_ACTIVATION.md:9,15,21,23,32`. |
| B2 PostgreSQL/Redis down after restart | Enrichment.Inference.Engine | Consumer `make services-up`; G10 row points at it. |
| B3 consumer `language: system` hooks | Enrichment.Inference.Engine | `entry: .venv/bin/python …` or `language: python`; G07 warns. |
| C4, S10, S17, S18, S21, S24, S26, S35, S37 Odoo items | cryptoxdog/IB-Odoo_19 | Unset `ODOO_ENTERPRISE_PATH` = not configured; pgvector nightly step; Odoo.sh env ADR; Production promotion procedure; requirements pin guard; ICP wipe skill note; Enterprise window (operator); LICENSE tier; runtime-bootstrap in skill. All UNVERIFIABLE_HERE. |
| C7 Sonar coverage | cryptoxdog/IB-Odoo_19 | Widen the coverage run to all suites. |
| T13 CEG Sonar red, 0% coverage | Cognitive.Engine.Graphs | Produce `coverage.xml` before the Sonar step, or mark it informational (consumer/operator). |
| S62 `l9_meta_injector check` misses untracked files | Cognitive.Engine.Graphs | Include untracked files. |
| T12 Gate_SDK archive URL 403 | Constellation.Gate (lock) / host | Pin `git+https://…@<sha>`; D5 alternative. |
| S58 Gate_SDK venv lacks pip, tags missing | Gate_SDK / host | Fetch tags in setup; install pip. |
| S48 path-dependent tests | l9-graphiti-memory | Make tests checkout-path independent. |
| S14 account setup fields hand-pasted | operator | Live fields UNVERIFIABLE_HERE; `docs/account-fields/SETUP_SCRIPT.md:4`; launch-spec refuses on stub drift (`MODE.yaml:283-285`). |

## E. Host platform (not fixable in a repository)

| Item | Problem | Workaround and where documented |
|---|---|---|
| F2 / T8 / S2 / T4-ignore | Auto-mode classifier refuses sanctioned actions; it judges against the launch prompt. | State scope and publish path in every launch and ASSIGN (G03); D2/D9 for allow rules; `docs/DEGRADED_MODE_CONTRACT.md:534`. |
| C8 / S7 | GraphQL refused; per-PR subscribe and `reviewThreads` are GraphQL-only. | REST and `ccr/*` routes, `docs/DEGRADED_MODE_CONTRACT.md:49,127-128,236-243,258-266`; host `subscribe_pr_activity` (`MODE.yaml:300`). |
| C1 / S5 | Proxy refuses remote branch DELETE. | `delete_branch_on_merge` per repo; G14. |
| C5 | Mac folder listed but not offered to cloud sessions. | `list_computer_folders` `cannot_be_used` reasons; run in a session on that Mac; G10 row. |
| T2 | Account memory connector CONNECT_TIMEOUT. | Report memory-blind once, list owed facts, never reroute (G03, G10). |
| T3 | `list_events` returns telemetry-heavy pages; no repo code can call it. | `kinds:["assistant"]`, `after_id` (G03); `digest` over a saved dump (G04). |
| S16 | GitHub Actions outages / queue / checkout 'Repository not found'. | G10 row. |
| S19 | Copilot reviews only the first push. | Ruleset option UNVERIFIED; the merge report names an unreviewed head. |
| S22 | Agents act as the operator's GitHub identity; their own replies wake the CTO. | Ignore events whose body carries the Claude Code footer (observed in this design session: an own reply arrived as a review-comment event). |
| S25 | Worker restart drops pending tool calls and questions. | Idempotent re-issue; questions via `cto_campaign decide` (G10). |
| S34 | Green CI does not always wake a subscribed session. | `send_later` check-in (`MODE.yaml:318`); G10 row. |
| S36 | MCP tools retired mid-session; clock drift. | REST fallback (rule 62); `date -u` (G10). |

## F. Already fixed (verified, no lane)

| Item | Problem | Evidence |
|---|---|---|
| F1 | Analyze (central Core) red on every PR | #1166 `12808098`; required and green on #1206's head. Guard gap ⇒ G09. |
| F3 | fork loop in `ops/scripts/tests` | `c95e14f9` (#1203); 26 passed 2026-11-30. Fast-list join ⇒ G09. |
| F4 | parallel bootstrap drift | `ab8045e0` (#1165); `tests/ops/autonomy/test_cto_mode.py:594,1073,1082,1100,1104` (11 passed). |
| T6 | check-in line argument order | `23e69af7` (#1206); `ops/autonomy/cto_campaign.py:544-550`. |
| X2 | #1193 stacked on #1191, behind main | #1191 merged as `35161cfb`; #1193 retargeted to main; merge-main IN FLIGHT as lane I. |
| B4 | child launch denied without launch-spec output | Intended: `ops/autonomy/swarm_role_gate.py:76-87,127-135` (#1199 `5ebefc98`). |
| T5 / C3 / S6 (behaviour) | compound authorize+publish and stash probe refused | Intended: `local_execution_gate.py:365-379`; `git_guardrails.py:906-920`. Doc gap ⇒ G11. |
| T11 (behaviour) | full `make test` refused in a turn | Intended: `local_execution_gate.py:455-486`. Doc gap ⇒ G11. |
| C8 | GraphQL refused | Documented: `docs/DEGRADED_MODE_CONTRACT.md:49,127-128,236-243,258-266,274`. |
| S20, S23, S27, S28, S30, S47, S53 | CTO protocol items from the 2026-11-16..30 briefs | `MODE.yaml:163-175,198-214,215-232,255,273-280,294-295,300,320,351-355`. |
| S44 | retargeted child hid the stack; parent squashed | `stack_safe_merge.py:61-67,384-399` containment (`ab8045e0`). |
| S51 | `git archive` integration tree | `cto_integrate.py` disposable clone (docstring l.5, 27). |
| S60, S61, S63, S64, S65, S66, S68, S69 | gate, validator and remediation fixes | `ci_parity/run.py:1361` (#996); `first_publication_gate.py:107-124` (#995); `local_execution_gate.py:439-452`; `merge_gate.py:108-109,368,381,464`; `check_governance_wiring.sh:325-337,471`; `validate_memory_enforcement.py` PASS; `ops/autonomy/pr_fleet.py`; `sonar_fetch.py:10-11,47`. |

## G. In flight elsewhere

| Item | Problem | Where |
|---|---|---|
| T17 | `invariants.every_launched_session_reports_by_transcript` vs #1199 | gov-cto-01 Lane H (new PR from the Lane C agent). `MODE.yaml:191-197` vs `:215-233,307,329`; `swarm_role_gate.py:96-97`; `test_cto_mode.py:621`. |
| X1 | archived-skill PE_ROOT `parents[3]` | gov-cto-01 Lane J. `skills/_archived/l9-pe-campaign-activate/scripts/compile_activation_files.py:26`; live caller `environment/program-execution/scripts/run_campaign.py:46,1055,1082` (lines at `23e69af7`; the file changed in #1152). |
| X2 | #1193 merge main | gov-cto-01 Lane I. |

## H. Backlog (no lane in this campaign)

| Item | Problem | Disposition |
|---|---|---|
| S31 | `cto_mode.py handoff --to` emitting TRANSFER texts | optional; no lane |
| S42 | module placement line in pack templates | pack-template convention; no code |
| S49 | receipt-proven removal helper for the CTO's own disposable clone | next campaign |
| S50 | sibling-CTO relays recorded as delegation | folds into the D1 outcome |
| S45 | stranded local-only commit after a usage limit | D7 |

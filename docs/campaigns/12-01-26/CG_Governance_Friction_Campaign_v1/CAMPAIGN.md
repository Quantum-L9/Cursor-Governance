# Campaign contract

`CG-GOV-FRICTION-2026-12-01-v1`. Design only. This pack is a plan, not authorization: it launches nothing, grants no permission
and changes no gate. Execution needs a CTO activation and, for gated parts, the operator decisions in §C.

## A. Frozen intent

1. Remove governance friction that sessions hit repeatedly, by the smallest change at the owner that can fix it.
2. Nothing in this campaign weakens a gate, a test or merge authority. Where a fix would loosen what a
   session may do, it is an operator decision (§C) and is marked so in the lane.
3. One bounded change per lane, disjoint write paths, one PR per lane through `PR_REMEDIATE=0 make pr`.
   Agents publish, CTOs prove, only the master merges (D1, decided 2026-12-01), with `stack_safe_merge.py`, the one merge tool, after an impartial audit verdict (`AUDIT_AGENT.md`).
4. Protected root files are append-only (`ops/config/root-file-protection.json`, `AGENTS.md` §14).
5. Items owned by another repository or the host are recorded with their owner and workaround, not
   implemented here.

## A2. Principle: ONE audit engine, repository law as data (operator-adopted design input, 2026-12-01)

`skills/l9-pr-audit` is the single audit engine for every repository. There are no per-repository review
kernels: a repository supplies its law as data in the files that already own it (invariants, contracts, ADRs,
hard rejects, proof commands), which the skill already discovers on every run (`skills/l9-pr-audit/SKILL.md:37,77,163,178`).
The Odoo `plasticos-pr-review-kernel` is being retired (it guarded a deleted module and predated current
invariants). CEG and EIE review checklists are later candidates for the same treatment in their own repositories,
out of scope here. Auditor mode (G23) is bound to `L9-AUDIT-001`, `l9.contract/independent-audit@1`,
`l9.projection/auditor-execution@1` (release `v3.46.0`), with `l9.projection/pr-audit@1` unchanged alongside.

## B. Lanes (Cursor-Governance)

See `LANE_MATRIX.md` (priority order), `lanes/` and `AUDIT_AGENT.md`. P1: G19, G20, G02, G13, G04a, G04b, G03a, G21, G23, G01. P2: G22, G24, G03b, G05–G09. P3: G10–G12, G14, G15, G25.

## C. Operator decisions

| Id | Question | Options | Recommendation | Lane | Loosens? |
|---|---|---|---|---|---|
| D1 | Merge model for CTO sessions (T1) | DECIDED 2026-12-01: (a) agents publish, CTOs prove, only the master merges; PLUS an impartial audit agent closes the loop (see `AUDIT_AGENT.md`). | — | G03a, G19, G20, G23, G13 | decided |
| D2 | Pre-approve `stack_safe_merge.py` for CTO sessions (F2) | Add one exact allow rule. | Operator's call; with the single-path gate (G19) the prompt-free path still runs through merge_gate and the verdict check. | G13 if approved | OPEN; YES, loosens |
| D3 | Design-first as a campaign setting (T15, S38) | `init --design-first`. | Adopt; default off. | G04a field | OPEN |
| D4 | Scheduled deletion of merged branches by CI (C1) | Weekly branch-hygiene deletes. | Operator's call. | G14 | OPEN |
| D5 | Allow `codeload.github.com` in the environment (T12) | Or Gate pins `git+https://…@<sha>`. | Prefer the Gate lock change. | none (environment) | OPEN; YES, widens network |
| D6 | Pool-membership restriction (T9) | DECIDED 2026-12-01: adopt. | — | G13 | decided; narrows |
| D7 | Push preserved refs on an API-error stop (S45) | New publication path outside `make pr`. | Operator's call. | none until approved | OPEN; YES |
| D8 | `semgrep-l9` in `make pr` (B5) | (a) keep blocking, fix wording; (b) advisory. | (a). | G15 (+ G21 text) | OPEN; (b) loosens |
| D9 | Pre-approve CTO-side swarm tools (S29) | `create_session`, `archive_session`, `send_later`, `delete_trigger`. | Operator's call. | G13 if approved | OPEN; YES, loosens |
| D10 | NEW: CANONICAL_LAW amendment — `stack_safe_merge.py` is the only merge path; `merge_gate.py` denies every other transport in both modes; a merge needs a valid audit verdict where `merge-policy.json` says `audit_required` | Approve the appended law text (G21) and the gate behaviour (G19, G02 part 5). | Approve: it is the operator's own ruling made mechanical. | G21 (text), G19, G02 | NEW; changes merge authority (narrows who/how) |
| D11 | NEW: re-add `ops/scripts/tests` to `REPO_TEST_FAST_PATHS` | Yes after measurement, keeping Core's expense judge at BOUNDED_FAST; or no. | Decide after the measurement G09 records. | G09 (`Repo.mk`) | NEW |
| D12 | NEW: auditor write scope — the auditor authors failing tests on its own `audit/<pr>-<sha>` branch and publishes them as a stacked child PR | Approve the write scope (test paths only, own branch, `make pr`), or keep the auditor read-only and have the CTO author tests from its findings. | Approve (the master's recommendation; the builder never grades its own work). | G13, G03a, G23 | NEW; widens an auditor beyond read-only |
| D13 | NEW: which repositories `merge-policy.json` marks `audit_required` / `no_session_merge` at launch | All campaign repositories, or a named list. | Every repository in an active campaign's `repository_set`. | G19 config | NEW |
| D14 | NEW: verdict integrity limit — accept a content-bound verdict (exact head, bundle digest, auditor ≠ builder per campaign record) knowing the gate cannot prove which session typed it | Accept; or require a second carrier the master writes (e.g. the master re-posts the line after reading the audit). | Accept, with the master confirming the verdict in its merge report. | G20, G19 | NEW |
| D15 | Cross-repo lane XG1 in Quantum-L9/.github (auditor projection profile) | DECIDED 2026-12-01: approved and being built (L9-AUDIT-001, l9.contract/independent-audit@1, l9.projection/auditor-execution@1, release v3.46.0). | — | XG1 (.github), G26 | decided |
| D16 | NEW: scoped ADR-0052 exception for auditor test pushes | Keep the stacked `audit/<pr>-<sha>` PR as the only route (no gate change); or let `first_publication_gate` allow a push to an open PR's head ref when the role record is `auditor` and every outgoing file is a test path | Keep the stacked route. | G01 / G13 if approved | NEW; the exception loosens `first_publication_gate.py:666-675` for one role |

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
| XG1 auditor projection profile (cross-repo lane) | Quantum-L9/.github | APPROVED by the operator 2026-12-01 and being built by the .github lane: law `L9-AUDIT-001`, contract `l9.contract/independent-audit@1`, runtime profile `l9.projection/auditor-execution@1` for consumer Cursor-Governance, Semantic Foundation release `v3.46.0`, `l9.projection/pr-audit@1` unchanged and bound alongside. Remaining input: the admitted bundle commit. Original input list: (1) a new `semantics/auditor_execution_projection.schema.yaml`; (2) profile `l9.projection/auditor-execution@1` in `semantics/projection_profiles.yaml`, class `runtime`, consumer `Cursor-Governance`, selecting by exact id the admitted invariants (at least L9-AUTH-001/002, L9-OWNER-001, L9-EVIDENCE-001, L9-ASSURANCE-001, L9-UNKNOWN-001, L9-DEGRADE-001), contracts (`l9.contract/validation-and-correctness@1`, `l9.contract/authority-boundary@1`) and authority-model rules (verification independent of the candidate, no self-authorized admission), adding no obligation and granting no edit, publish or merge authority; (3) a domain consumer binding `l9.domain-consumer-binding/auditor@1` in `semantics/domain_consumer_bindings.yaml`; (4) the admission record from the `l9-projection-admission` route (`.claude/skills/l9-projection-admission/`, `AGENTS.md:164`); (5) the Semantic Foundation release version that carries it (UNKNOWN until cut; current authority checkout `d0d2927`) and the profile digest. Owner: Quantum-L9/.github; G26 is BLOCKED on it; operator schedules it (D15). |

## E. Host platform (not fixable in a repository)

| Item | Problem | Workaround and where documented |
|---|---|---|
| F2 / T8 / S2 / T4-ignore | Auto-mode classifier refuses sanctioned actions; it judges against the launch prompt. | State scope and publish path in every launch and ASSIGN (G03b); D2/D9 for allow rules; `docs/DEGRADED_MODE_CONTRACT.md:534`. |
| C8 / S7 | GraphQL refused; per-PR subscribe and `reviewThreads` are GraphQL-only. | REST and `ccr/*` routes, `docs/DEGRADED_MODE_CONTRACT.md:49,127-128,236-243,258-266`; host `subscribe_pr_activity` (`MODE.yaml:300`). |
| C1 / S5 | Proxy refuses remote branch DELETE. | `delete_branch_on_merge` per repo; G14. |
| C5 | Mac folder listed but not offered to cloud sessions. | `list_computer_folders` `cannot_be_used` reasons; run in a session on that Mac; G10 row. |
| T2 | Account memory connector CONNECT_TIMEOUT. | Report memory-blind once, list owed facts, never reroute (G03b, G10). |
| T3 | `list_events` returns telemetry-heavy pages; no repo code can call it. | `kinds:["assistant"]`, `after_id` (G03b); `digest` over a saved dump (G04a). |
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
| B4 | child launch denied without launch-spec output | Intended: `ops/autonomy/swarm_role_gate.py:76-87,127-135` (#1199 `5ebefc98`). |
| T5 / C3 / S6 (behaviour) | compound authorize+publish and stash probe refused | Intended: `local_execution_gate.py:365-379`; `git_guardrails.py:906-920`. Doc gap ⇒ G11. |
| T11 (behaviour) | full `make test` refused in a turn | Intended: `local_execution_gate.py:455-486`. Doc gap ⇒ G11. |
| C8 | GraphQL refused | Documented: `docs/DEGRADED_MODE_CONTRACT.md:49,127-128,236-243,258-266,274`. |
| S20, S23, S27, S28, S30, S47, S53 | CTO protocol items from the 2026-11-16..30 briefs | `MODE.yaml:163-175,198-214,215-232,255,273-280,294-295,300,320,351-355`. |
| S44 | retargeted child hid the stack; parent squashed | `stack_safe_merge.py:61-67,384-399` containment (`ab8045e0`). |
| S51 | `git archive` integration tree | `cto_integrate.py` disposable clone (docstring l.5, 27). |
| S60, S61, S63, S64, S65, S66, S68, S69 | gate, validator and remediation fixes | `ci_parity/run.py:1361` (#996); `first_publication_gate.py:107-124` (#995); `local_execution_gate.py:439-452`; `merge_gate.py:108-109,368,381,464`; `check_governance_wiring.sh:325-337,471`; `validate_memory_enforcement.py` PASS; `ops/autonomy/pr_fleet.py`; `sonar_fetch.py:10-11,47`. |
| T17 | transcript-only invariant vs #1199 | #1207 `4689e2ac` (scoped the invariant to coding agents). |
| X1 | archived-skill PE_ROOT `parents[3]` | #1208 merged as `a9931703`. |
| X2 | #1193 stacked and behind | Merged as `9d8be07b`. |

## G. In flight elsewhere

| Item | Problem | Where |
|---|---|---|
| — | none in flight as of `a9931703` | — |


## H. Backlog (no lane in this campaign)

| Item | Problem | Disposition |
|---|---|---|
| S31 | `cto_mode.py handoff --to` emitting TRANSFER texts | optional; no lane |
| S42 | module placement line in pack templates | pack-template convention; no code |
| S49 | receipt-proven removal helper for the CTO's own disposable clone | next campaign |
| S50 | sibling-CTO relays recorded as delegation | folds into the D1 outcome |
| S45 | stranded local-only commit after a usage limit | D7 |

# Lane AUTO-SHARED — shared instruction surfaces (items D, E)

Campaign: Universal Bounded Autonomy Activation, Convergence Day 2026-12-10.
Authority: `docs/campaigns/12-10-26/autonomy/05-pr-scope-universal-bounded-autonomy-activation.md`
(items D, E; §9) and `03-activation-initiative-not-autonomy-development.md`, both at
`2b7e557b18f729cf93e906a24d08011f56a5ff9e`.
Coding-agent projection: `l9.projection/coding-agent-execution@1`, bundle `acbd296b0714`
(authority `origin/main` `55eb7aadb9b0`), ADMITTED_AND_CURRENT. Applied invariants: L9-AUTH-001,
L9-AUTH-002, L9-MONOTONIC-001, L9-OWNER-001 (invariants source class).

Scope lock: activation only. No new primitive, gate, schema, receipt, metric or capability. No
authorization requirement (merge, deploy and C1, secrets, `Quantum-L9/.github`, admission,
protected files, force-push / admin-merge) is removed or weakened. Root files change only by
appended dated sections (AGENTS.md §14, `ops/config/root-file-protection.json`).

## Item D — reference-based bounded autonomy

The verified operating-plane reader already releases the three invariants today:
`ops/scripts/operating_plane_v2_projection.py --mode admitted --source-class invariants --record-id L9-AUTONOMY-003`
returned `status: CURRENT` on `l9.projection/cursor-governance-operating-plane@2`. The @2
vocabulary carries `bounded_autonomy`; `decision_resolution_class`, `material_decision_escalation`
and `bounded_replanning` arrive with the @3 successor (sibling lane / upstream), so the
instructions point at "associated vocabulary" through the reader and claim no coverage they lack.

| Surface | Change |
|---|---|
| `AGENTS.md` (appended, end of file) | New section "Bounded decision autonomy (2026-12-10)": doc 05 §4.D text as basis, ids by reference, reader command, reserved decisions unchanged, no SessionStart gate. |
| `rules/09-execute-as-instructed.mdc` (always-apply; already cites L9-AUTONOMY-001/002) | New section "Bounded decision autonomy (2026-12-10)" pointing to the ids, the reader and the AGENTS.md section. Version 1.1.0 → 1.2.0. Carrier choice: `AGENTS.md` does not load into agent context (`rules/01-authority-chain.mdc`); rule 09 is the established always-apply carrier of these ids. |

No canonical statement is copied into either file.

## Item E — inspection census

Method: grep for ask / confirm / approval / wait / STOP / halt / permission / "Should I" /
"before proceeding" across the targets, then each hit read in context; root-file hits checked
against later dated supersessions. Evidence gathering used three read-only helper agents; every
finding below was re-read and decided in this session.

### Corrected (before → after)

| # | File:line | §E pattern | Before | After |
|---|---|---|---|---|
| E1 | `rules/45-pre-action-verification.mdc:72-76` (always-apply) | ask before fixing in-scope failures; stop all work | "1. **Stop.**" … "4. If the root cause is unclear after one diagnostic pass, **report and ask** rather than iterating blindly." | "1. **Stop the failing approach.**" … investigate further (isolate, baseline `main`), repair the in-scope failure (rules 42, 95), escalate only the smallest unresolved material decision (L9-AUTONOMY-002), continue independent steps. |
| E2 | `rules/78-perplexity-run-harness.mdc:44` | ask before choosing a compliant implementation | "Only after spec approval should code changes be proposed." | A spec within authorized scope proceeds; approval only for a spec that widens scope. |
| E3 | `rules/86-module-tier-mapping.mdc:56` | stop all work for one blocked dependency | "If a file cannot be clearly assigned to a single tier, STOP and request clarification in the prompt." | Resolve from the tier mapping and imports; escalate only that file and continue the rest. |
| E4 | `skills/l9-pr-remediation/references/validation-gates.md:55` | ask before investigating | "ask whether CI is configured; record `Unknown`." | Read the head commit's check runs; record `Unknown` if none establish CI. |
| E5 | `skills/l9-pr-remediation/references/validation-gates.md:159` | ask before fixing in-scope failures | "Publish failed → check auth, remote, branch protection. Ask user if needed." | "… Unfixable → issue handoff (SKILL.md law 18); continue independent PRs." (contradicted the skill's own law 18, "Do not ask the human to unblock"). |
| E6 | `skills/l9-pr-remediation/references/validation-gates.md:218` | ask before fixing in-scope failures | "- Ask the user for help" (one of three exits from a stuck gate) | Removed; "fix" and "emit `blocked`" remain (law 18; `references/issue-handoff.md`). |
| E7 | `skills/l9-pr-remediation/SKILL.md:369` | ask before investigating | "PR number missing → STOP; ask or list open PRs" | List open PRs and diagnose them; ask only which repository if ambiguous (matches SKILL.md:46). |
| E8 | `skills/l9-pr-remediation/references/diagnose-workflow.md:29` | ask before investigating | "… or list open PRs. STOP if missing." | "… else list open PRs and diagnose them." |
| E9 | `skills/l9-pr-remediation/references/review-angles.md:22` | ask before investigating | "say so and ask for the full file." | Read the full file at the PR head; say so only if it cannot be read. |
| E10 | `skills/l9-ynp/references/ynp-workflow.md:105-106` | ask again for recorded authorization | "Destructive actions, commits, and pushes still require their own explicit approval." | Destructive actions and pushes still do; a scoped local commit does not (`rules/99-no-auto-commit.mdc`: "MUST NOT ask 'should I commit?'"). |
| E11 | `skills/l9-ynp/references/ynp-workflow.md:140` | ask before reprioritizing | "Multiple equal-priority items → Present options" | Break the tie by dependency order and leverage; name the runner-up (the skill's contract is one next action). |
| E12 | `skills/l9-architecture-decision-records/references/artifact-versioning-policy.md:46-47` | ask before continuing authorized work | "show the change and wait for approval before committing." | Show the change in the commit and PR; scoped local commit follows rule 99; protected files keep their own approval. |
| E13 | `skills/l9-python-tdd-with-uv/SKILL.md:143` | ask before choosing a compliant implementation | "install uv or ask user; do not fall back to pip without approval." | "install uv; do not fall back to pip without approval." (pip approval kept). |
| E14 | `CANONICAL_LAW.md` §11 (lines 382, 392, 396) — appended §11.1 | re-ask recorded authorization; ask before investigating | Step 2: "get user confirmation if risk > low" for any state-changing CLI; `ask_if_unknown`. | New dated §11.1: an accepted plan, brief or recorded operator direction is the step-2 confirmation; scope-widening changes still confirm; infra, secrets, deploy/C1, production config, protected files, merge and `.github` approvals unchanged; "unknown" means not establishable by step-1 inspection. Original §11 text untouched. |

Generated outputs regenerated with the existing generators (`project_llm_rules.py`,
`sync_generated_artifacts.py --force`): `environment/generated/llm-rules/{09,45}-*.md`,
`environment/generated/llm-rules/MANIFEST.json`, `rules/RULES-MANIFEST.*`,
`ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`.

### Inspected, no defect found (kept)

| File:line | Why kept |
|---|---|
| `rules/45-pre-action-verification.mdc:34-35` ("ask which" analyze vs execute) | Genuinely ambiguous user intent; a material unresolved decision. |
| `rules/47-agent-pattern-activation.mdc:21,49,87` (auth subsystem HUMAN REQUIRED) | An authorization requirement on auth/permission/credential code; not weakened by this lane. |
| `rules/85-workflow-state-bridge.mdc:37,39` | Confirmation conditioned on "when the user requires it". |
| `rules/70-tool-efficiency.mdc:82` | Example prompt text expressing a scope lock. |
| `rules/40-domain-autonomy.mdc:88,94-95` | Product runtime agent behaviour (glob-scoped to `src/agents/**`), not agent conduct. |
| `rules/75-bounded-session-autonomy.mdc:22` | Merge approval (reserved). |
| `rules/05`, `08`, `90`, `93`, `94`, `99`, `48`, `62`, `23` hits | Ask Mode, VPS/C1/deploy, protected core, raw push ask-first, merge, credentials, skill admission. |
| `commands/refactor-sweep.md:40` | Input validation for a command that requires intent/scope/rule. |
| `commands/issues.md:40`, `AGENTS.md:1130-1132` (`open_issues=0` before `/l9-pr-remediation`) | Recorded operator direction ("Zero means zero … do not weaken"); not a redundant approval. |
| `CANONICAL_LAW.md:817-819`, `AGENTS.md:896`, `1076`, `2467`, `2517`, `CANONICAL_LAW.md:1871-1874` | Already superseded by later dated sections (CANONICAL_LAW 2512/2536, AGENTS 906, CL16 at AGENTS 2982 / CANONICAL_LAW 2784). |
| `ops/autonomy/surface_profile.yaml` (10, 333-393, 419, 465, 539, 594-595, 616-625) | Push/PR ask-first, merge authorization, or the agent's own `authorize-release` receipt. No defect. |
| `skills/l9-gap-analysis`, `l9-plan*`, `l9-code-analysis`, `l9-issue-remediation`, `l9-release-publication`, `l9-incident-response`, `l9-api-smoke-testing`, infra/deploy, destructive and secrets skill hits | Genuine ambiguity, read-only report boundary, human-class decision, deploy, destructive, or secrets. |
| `commands/lcto.md`, `commands/lcto-pec.md`, `governance/` | Out of this lane (AUTO-CTO, PR #1681). |

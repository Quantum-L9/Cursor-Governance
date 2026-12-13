---
name: "Improve issue remediation from the meta-injector Converge lessons"
overview: "Repair skills/l9-issue-remediation from version 1.6.0 to 1.7.0 so the next Converge run derives architecture holds, contract holds, verification binding, finding units, completeness, counted nightly candidates, standing-surface comments, observation owners, and load-path version checks from evidence rather than agent-authored flags. Execute in /Users/ib-mac/.l9/gov-worktrees/cursor__issue-remed..."
todos:
  - id: T1
    content: "Bump the skill to 1.7.0 and refuse a stale pack whose SKILL.md version does not match this contract. Set metadata.version to 1.7.0 in skills/l9-issue-remediation/SKILL.md and set updated to 2026-12-13. Update the load sentence so Converge uses the pack whose SKILL.md version matches this contract, and until 1.7.0 is on main the command names the execution checkout that contains this pack. Refuse a 1.3.0, 1.5.0, or 1.6.0 copy for this contract. Update commands/issues.md so the load sentence names 1.7.0. Update commands/_archived/l9-issue-remediation.md to the same load rule. Update skills/AUTONOMY_MANIFEST.yaml reason text so the routed pack is 1.7.0. Update skills/l9-issue-remediation/agents/meta.yaml short_description only if the 1.7.0 contract changes the displayed capability. Make self_test.py assert version: 1.7.0. Add a load-path check that fails when the loaded SKILL.md version is not 1.7.0. Keep the attached Claude copy and the home projection out of the live contract until projection regenerates them in T14."
    status: pending
    phase: execute
    depends_on: []
  - id: T2
    content: "Persist the full redacted issue body and classify, extract candidates, and detect architecture evidence from that body. In issue_ingest.py _normalize, keep body_excerpt as body[:800] for display, and add body_redacted holding the full redact_secrets result. Classification, candidate extraction, standing-surface detection, severity raise, architecture-hold detection, and finding-unit split read body_redacted when present, then body, then body_excerpt. Preserve hexadecimal revisions through secret_redact.redact_secrets. On the saved #218 body of 1023 characters, the Scope section and the sentence that records Master CTO decision M-ANS-MEM-02, leave the entity held, and make no change in the current Topology lane, sit past character 800 and become visible to classification. On the saved #220 body of 1355 characters, the M-1, M-2, and M-3 table rows past the excerpt remain available to the finding-unit split. On the saved #219 body of 65470 characters, candidate extraction reads the full redacted body. Do not store an unredacted body. Do not change ops/graphiti/hydration/redaction.py."
    status: pending
    phase: execute
    depends_on: [T1]
  - id: T3
    content: "Bind verification records to the inspected tip SHA, observed facts, and existing inspected paths, and reject an agent-supplied source class as proof. Add bind_verification in ownership.py and call it from apply_verification and from converge_run.py before classify_after_verification. A usable verification record names the issue, carries tip_sha or default_branch_sha equal to the inspected default-branch tip, carries a nonempty observed object of facts read from the inspected paths, and lists inspected_paths that exist at that tip. Refuse a record that omits the tip, omits observed facts, names a missing path, or names a path that does not exist. owning_source_class alone does not prove CODEBASE. The saved #185 and #186 records inspect src/repository_model.ts with owning_source_class source and verdict unresolved; those paths are not evidence for the standing registry body, so the bound record does not reclassify a standing surface as CODEBASE. The saved #218 record inspects src/repository_model.ts and src/extractors/codeowners.ts. The saved #220 record inspects src/extractors/structured.ts and src/mutation_policy.ts. The saved #219 record inspects src/archive_execution.ts and src/archives.ts. Keep the current verdict set: exists, already-fixed, unresolved, duplicate, superseded, not-reproducible, and does-not-exist. An unbound record stays unverified and does not authorize patch, close, or architecture hold derivation."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T4
    content: "Derive architecture holds and contract_holds from verified policy, invariant, decision, and make-no-change evidence, and write architecture_reason. Do not treat an agent-supplied architecture true flag as the hold gate. After a bound verification, derive_holds reads the full redacted body, comments, and observed facts. An architecture hold is present when verified evidence cites a policy, invariant, recorded decision, or make-no-change instruction that leaves the entity held or forbids the current repair. Write architecture_reason with the cited identifier and the inspected paths. For saved #218, derive the hold from invariant owner_ids_are_never_promoted, from CODEOWNERS remaining declared evidence under ADR-082, and from M-ANS-MEM-02 leave the entity held and make no change in the current Topology lane. Return ask_human for that architecture hold and do not return patch. A contract hold is present when exists describes required contract behavior rather than an unfixed defect. Write contract_holds with the cited decision or invariant. For saved #220 unit M-1, DEC-RC-093 skips [project.optional-dependencies] in src/extractors/structured.ts, so that unit returns leave_contract when the skip is the required contract behavior. For saved #220 unit M-2, src/mutation_policy.ts hard-skips .l9/, so that unit returns leave_contract when the skip is the required contract behavior. Unit M-3 stays a separate finding unit and receives its own hold or defect verdict from its own evidence. An agent architecture flag may confirm a derived hold and cannot create one. Architecture approval stays human. Do not implement the held architecture."
    status: pending
    phase: execute
    depends_on: [T3]
  - id: T5
    content: "Split an issue that names independent defects into finding units, each with its own verdict, ownership, and next action. Add split_finding_units in converge_run.py and call it after bound verification and before next_action. Split only when the body names independent defect ids or table rows with distinct evidence. Saved #220 names M-1, M-2, and M-3 in one table, each with its own defect, evidence, and blocked questions, so the split yields three units. M-1 evidence is Intelligence pyproject.toml optional-dependencies versus the package.dependency claims. M-2 evidence is .l9/bindings.yaml carrying zero claims. M-3 evidence is the open T-5 D1, D2, and D3 predicate inventory. Each unit carries unit_id, parent issue id, verdict, ownership, architecture_reason or contract_holds when derived, and next_action. Do not split one defect that uses several labels. The parent issue stays open until every unit is resolved, held, or left as a contract hold. Cluster membership stays on the parent issue id. The cluster next_action prefers patch, then ask_human, then leave_contract, then the remaining drained actions, so one held unit does not hide an automatable sibling unit."
    status: pending
    phase: execute
    depends_on: [T4]
  - id: T6
    content: "Mark architecture and contract holds non-automatable, and treat ask_human, leave_standing, leave_ci, and leave_contract as drained. In cluster_rank.py _cluster_ownership, a member with a derived architecture hold or a nonempty contract_holds sets automatable false even when ownership is CODEBASE. The saved run left #218 and #220 as CODEBASE with automatable true after next_action became ask_human; after this repair those clusters are non-automatable. In converge_action.py next_action, return ask_human when a derived architecture hold is present, return leave_contract when contract_holds is nonempty and no architecture hold requires a human letter, return leave_standing for a standing surface, and return leave_ci for CI_PIPELINE. In converge_complete, treat ask_human, leave_standing, leave_ci, and leave_contract as drained for that cluster or unit. A held cluster does not become INCOMPLETE_CONVERGE merely because it was not patched. An automatable patch unit remains subject to the completeness check in T7. Standing surfaces #185, #186, and #219 stay non-automatable and stay open."
    status: pending
    phase: execute
    depends_on: [T4, T5]
  - id: T7
    content: "Require completeness on a mutation Converge unless dry-run is explicit, and mark an unpatched automatable patch incomplete. In converge_run.py main, stop treating a plan without --apply or --require-complete as a dry run. Set dry_run true only when --dry-run is present or intent is diagnose. A mutation Converge without explicit dry-run calls converge_complete with dry_run false. The saved meta-injector run reported completeness REPORT_ALLOWED and complete true with mutated false; a later mutation Converge of the same shape checks completeness. An automatable exists unit whose next_action is patch and whose recorded actions contain no close, commit, or landed PR returns INCOMPLETE_CONVERGE with exit code 2. An automatable already-fixed unit whose next_action is close and that was not closed also returns INCOMPLETE_CONVERGE. Explicit --dry-run still returns REPORT_ALLOWED. Diagnose still returns REPORT_ALLOWED. --apply still closes only when next_action is close and evidence plus confirmation were supplied, and --apply still does not patch. After --apply, recompute completeness with dry_run false."
    status: pending
    phase: execute
    depends_on: [T6]
  - id: T8
    content: "Record only counted nightly findings, exclude advisory lint notes, and keep credential-like candidates without secret values. In ownership.py candidate_findings, keep a finding only when the nightly tracker names it as counted. Omit a rule whose name starts with lint/. Omit advisory tool rows that the tracker reports and never counts, including biome advisory notes. The saved #219 body produced 409 candidate findings, of which 327 were advisory lint/ notes and 82 were counted-like findings; after this repair the candidate list keeps the counted findings and omits the 327 lint/ notes. Keep CodeQL rules such as js/insecure-temporary-file when they are counted. Keep credential-like candidates, including generic-api-key, l9-private-key-header, and l9-postgres-url-password, as rule, path, and alert_id only. Do not copy a secret value, token, or credential string into the candidate record. The tracker stays standing, stays open, and stays non-automatable. Do not open GitHub issues from candidate findings and do not patch from the standing tracker."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T9
    content: "Raise severity from verified blocking impact and rank ask_human and patch clusters ahead of standing surfaces. In raise_verified_severity, raise a low severity only when bound verification observed facts show blocking impact, such as a held publication, a blocked witness answer confirmed by inspection, or a blocked activation. Do not raise severity from the table header Questions it blocks alone. The saved #220 row became high because the body contains blocks; after this repair that phrase without verified blocking impact leaves the prior severity, and verified blocked witness impact raises it. The saved #218 row stayed low; a verified held publication raises it. Standing surfaces stay at their current severity. In cluster_rank.py cluster_issues, rank critical severity and credential exposure first, then ask_human and patch clusters, then other non-standing clusters, then standing surfaces. A standing registry or nightly tracker does not rank ahead of a held defect or an automatable patch. Keep stable cluster ids."
    status: pending
    phase: execute
    depends_on: [T6, T8]
  - id: T10
    content: "Treat a workflow path as location evidence unless the repair itself must edit workflow files. Keep _requires_ci_edit true only when verification sets repair_requires_workflow_edit or repair_requires_ci_edit, or when repair_target names .github/workflows or a CI edit phrase such as branch protection, required check, action pin, runner, permissions, or secrets wiring. A body or inspected path that mentions .github/workflows, a workflow run invocation, or GitHub Actions stays location evidence. Saved #220 unit M-3 names workflow run invocation claims; that mention does not classify the unit as CI_PIPELINE unless the repair must edit workflow files. A repair that only reads workflow files stays CODEBASE when the defect is in source, tests, pins, or scripts. A repair that must edit .github/workflows stays CI_PIPELINE and non-automatable. Never edit .github/workflows during this repair or during a later Converge."
    status: pending
    phase: execute
    depends_on: [T3]
  - id: T11
    content: "Record the observation owner when a body names another repository plan, report, or rule without a linked issue id. In issue_ingest.py, extract Quantum-L9 repository names that appear as owner/repo, as a repository slug in a plan, report, or rule citation, or as a GitHub blob URL, and store them on observation_owners. Do not fetch a missing issue for an observation owner. Keep linked_issues limited to owner/repo#number and GitHub issue URLs. Keep unresolved_refs for shorthand such as CG#1716, CEG#742, Cursor-Governance#1848, CG#1855, and CG#1623 on saved #185. Saved #218 names l9-constellation-topology in the Topology v4.1.1 publication plan, so that repository is an observation owner. Saved #220 names the L3-CI-CONST REPORT in l9-constellation-topology, so that repository is an observation owner. In cluster_rank.py, copy observation_owners onto the cluster and do not union issues merely because they share an observation owner. Update references/cross-repo-routing.md so observation owners are recorded and are not treated as mutation owners unless the existing ownership evidence also names that repository as the defect owner."
    status: pending
    phase: execute
    depends_on: [T2]
  - id: T12
    content: "Skip comments on leave-standing surfaces, keep comments for classified held closed or patched issues, and allow a structured evidence block. Update breadcrumb law so a leave_standing issue is reported and is not commented unless this run closed it. The saved run commented on #185, #186, and #219; after this repair those standing surfaces receive no remediator comment. Keep comments for classified, held, closed, or patched issues, including architecture holds and contract holds. In post_issue_comment.py, accept an optional --evidence-json object with tip_sha, inspected_paths, observed, architecture_reason, contract_holds, and citations. Render that object as a structured evidence block in the comment. Redact secret values before posting. Keep the existing --evidence string. Keep idempotent duplicate detection. Allow the punctuation required by paths, SHAs, and citations, and continue to refuse control characters, angle brackets, and bare mentions. A retry does not post a second identical breadcrumb. Update references/unblock-breadcrumb.md to the standing-surface skip and the structured evidence block. Do not post live comments during this repair."
    status: pending
    phase: execute
    depends_on: [T6, T7]
  - id: T13
    content: "Require the memory write receipt at closeout and record namespace_used from that receipt. In converge_run.py memory_breadcrumb, emit the planned namespace and mark namespace_used as pending until the write receipt exists. Closeout names l9-memory write as the shell form of the agent lane, and names memory.write_agent as the MCP form. Require the write receipt before recording closeout as written. Copy namespace_used from the receipt namespace, not from the planned namespace. The saved run recorded namespace_used cursor-governance from the planned session namespace; after this repair the recorded namespace is the receipt namespace. When the write is authorized for the owning repository, the receipt namespace is that owning repository. Otherwise the receipt namespace is the session namespace. A failed memory write is reported, still allows issue comments, and does not rewrite a verified resolution as unresolved. A missing receipt leaves memory closeout unwritten and reports the missing receipt. Update references/unblock-breadcrumb.md to require the receipt. Do not write provider memory directly."
    status: pending
    phase: execute
    depends_on: [T12]
  - id: T14
    content: "Update skill references, registries, Claude projection, and the additive AGENTS.md fragment. Update references/issue-verify.md, references/ownership-boundary.md, references/human-blocker-mcq.md, references/finding-classifier.md, references/convergence-loop.md, references/validation-checklist.md, references/diagnose-workflow.md, references/fix-engine.md, references/cross-repo-routing.md, and references/unblock-breadcrumb.md so they describe full-body classification, bound verification, derived architecture holds, contract holds, finding units, non-automatable holds, mutation completeness, counted nightly candidates, standing-surface comment skip, structured evidence, observation owners, workflow-read classification, verified severity, and memory write receipts. Keep recommended A first in human-blocker-mcq.md. Append a named AGENTS.md fragment for the 1.7.0 meta-injector lesson repairs and leave historical paragraphs unchanged. Regenerate ops/generated/skill-registry.json and environment/agents/adapters/claude-code/generated/skill-registry.json. Refresh the Claude projection and re-attest environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json when the projection changes. The projected Claude SKILL.md version is 1.7.0. Probe whether that destination resolves under the execution worktree or the user skill directory, and fail the wiring check if the projected version is not 1.7.0."
    status: pending
    phase: execute
    depends_on: [T1, T9, T10, T11, T13]
  - id: T15
    content: "Add behavioral tests for every lesson repair, then run tests and lint. Extend skills/l9-issue-remediation/scripts/self_test.py and tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py. Cover stale-pack refusal for a version other than 1.7.0. Cover full redacted body persistence and classification of the #218 Scope decision past character 800. Cover refusal of a verification record that lacks tip SHA, observed facts, or existing inspected paths, and cover owning_source_class alone failing to prove CODEBASE. Cover derived architecture hold for #218 without an agent architecture flag, and derived contract hold for required skip behavior. Cover finding units M-1, M-2, and M-3 on one issue. Cover automatable false for architecture and contract holds, and drained completeness for ask_human, leave_standing, leave_ci, and leave_contract. Cover mutation completeness without explicit dry-run, and INCOMPLETE_CONVERGE for an unpatched automatable patch. Cover omission of lint/ advisory notes, retention of counted findings, and credential-like candidates without secret values. Cover severity raise from verified blocking impact and standing clusters ranking after ask_human and patch clusters. Cover workflow-read staying CODEBASE and workflow-edit staying CI_PIPELINE. Cover observation owners without a linked issue id, and unresolved shorthand remaining unfetched. Cover skipped comments on leave-standing surfaces and a structured evidence block. Cover memory closeout requiring the write receipt and recording namespace_used from that receipt. Run python3 skills/l9-issue-remediation/scripts/self_test.py and python3 -m pytest tests/skills/l9_issue_remediation -q. Run changed-file hooks and locked ruff from .pre-commit-config.yaml. Format Python with ruff."
    status: pending
    phase: execute
    depends_on: [T14]
  - id: T16
    content: "Qualify saved l9-meta-injector evidence and saved l9-repo-template evidence through the runner without mutating GitHub. If the saved meta-injector artifacts under .l9/issue-converge-meta-injector are gitignored, copy issues, verification, and issue bodies into tests/skills/l9_issue_remediation fixtures before qualification. Run converge_run.py on the saved meta-injector issues and verification with explicit dry-run so qualification stays read-only. Expect #218 to hold as ask_human without an agent architecture flag, with architecture_reason citing the held-entity decision, and with automatable false. Expect #220 to split into M-1, M-2, and M-3, with contract holds returning leave_contract where the skip is required contract behavior, and with automatable false for held units. Expect #185, #186, and #219 to stay leave_standing, non-automatable, and open. Expect #219 candidates to omit lint/ notes and keep counted findings. Expect standing surfaces to receive no comment plan. Expect no GitHub mutation. Then qualify saved l9-repo-template evidence through cluster_rank.py and expect #82, #83, and #305 to stay in separate clusters, with standing surfaces non-automatable. Record the qualification output beside the fixtures or under the worktree qualification directory. Do not close, comment, or reopen live issues."
    status: pending
    phase: execute
    depends_on: [T15]
  - id: T17
    content: "Scoped-commit authored paths, authorize L4 release, publish against the PR 2088 branch, and show the opened PR URL. Stage only the authored repair paths and the plan artifacts with pathspecs. Commit on agent/cursor/issue-remediation-lessons. Run l4_local.py authorize-release after the commit. Publish with PR_BASE=origin/agent/cursor/issue-remediation-lessons PR_REMEDIATE=0 make pr. Set L9_TASK_BASE_AUTHORIZED only if the gate requires an authorized non-main base. Do not use raw git push, gh pr create, make push, or MCP pull-request creation. Do not merge. Do not mix the change into feat/l9-feedback-gateway. The finish report shows the opened PR URL. Without that URL the Build is incomplete."
    status: pending
    phase: execute
    depends_on: [T16]
isProject: false
kind: simple
execute_via: cursor-build
status: current
---

# PLAN: Improve issue remediation from the meta-injector Converge lessons

> **Projected by** `scripts/render_plan_pe_autonomy.py` from validated PLAN_DOCUMENT JSON.

> **First-class SSOT (git):** `environment/contracts/execution/templates/canonical.template.executable_plan.v1.plan.md` · metadata sidecar `*.meta.md` · registered in `environment/contracts/execution/MANIFEST.yaml`. Skill path is a symlink; `.cursor/plans/_TEMPLATE.plan.md` is a local mirror only.
> **Schema:** `canonical.schema.plan_document.v1` (status: fill → `executable` only when law holds)
> **Parameters:** every value is projected from PLAN_DOCUMENT. A value reading `unknown — …` or `unbound — …` is absent from PLAN_DOCUMENT and must be resolved before status becomes `executable`.
> **Execute:** when status is `executable`, press **Build**, stack on the unique open-PR tip if any open PR exists (`PR_STACK=auto`; never `origin/main`), then `PR_STACK=auto PR_REMEDIATE=0 make pr` and display the PR URL. Do **not** run `make campaign`, admit a Program Lock, or free-form mutate from this markdown alone.
> **Cursor todos:** frontmatter `todos` project to Build todos. Body is the binding contract.
> **File name:** `improve_issue_remediation_from_the_meta_injector_converge_lessons_6cb0cf68.plan.md`
> **Law:** executable only when baseline matches, capability probes pass, invariants match, and envelope is respected. Markdown completeness alone is insufficient.

## Execute via Cursor Build

Press **Build**. Plan on the current workspace. Execute on the unique open-PR chain tip.

- If any open PR exists: **never** branch from `origin/main`. Start from the unique chain tip (`PR_STACK=auto`). Use `agent_worktree_start.sh` when this checkout is not already that tip. Sibling open-PR chains fail closed.
- If the board is empty: `origin/main` is allowed.
- Do not run `make campaign`.
- Do not admit a Program Lock or Controller lease.
- Do not write `Lock: origin/main = <sha>`.
- Do not open a new worktree from tip as a **planning** requirement.
- After Build todos complete: scoped-commit (pathspecs), `l4_local.py authorize-release`, then `PR_STACK=auto PR_REMEDIATE=0 make pr`. Do not skip `make pr`.
- The finish reply **must** display the opened PR URL as proof. Without that URL the Build is incomplete.

## Metadata

| Field | Value |
|-------|-------|
| plan_id | `plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| name | Improve issue remediation from the meta-injector Converge lessons |
| overview | Repair skills/l9-issue-remediation from version 1.6.0 to 1.7.0 so the next Converge run derives architecture holds, contract holds, verification binding, finding units, completeness, counted nightly candidates, standing-surface comments, observation owners, and load-path version checks from evidence rather than agent-authored flags. Execute in /Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-lessons on branch agent/cursor/issue-remediation-lessons at PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f. Extend the existing runner and modules in place. Do not add a second skill, registry, state system, or global semantic primitive. Do not mutate live GitHub issues during the repair. |
| schema_version | `1.0.0` |
| status | `draft` — planning convergence is `partial`; remaining unknowns: U1, U2, U3 |
| is_project | `false` |
| owner | igor_beylin |
| created_at | 2026-12-13T05:46:41+00:00 |
| updated_at | 2026-12-13T05:46:41+00:00 |
| depth | `deep` |
| estimate | 1 Build |

## Architect framing

| Field | Value |
|-------|-------|
| planning_ssot | validated PLAN_DOCUMENT JSON (`validate_plan_document.py`) |
| plan_class | `bounded_execution_contract` — PLAN_DOCUMENT mode `plan` |
| redesign_allowed | `false` |
| follow_on_schema_evolution_separate | `true` |
| framing_notes | Execute via Cursor Build; stacked make pr if any open PR exists; no redesign unless plan_class requires it |

## Immutable baseline

| Field | Value |
|-------|-------|
| captured_at | `2026-12-13T05:46:41+00:00` |
| repository | `Quantum-L9/Cursor-Governance` |
| workspace | `/Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-lessons` |
| branch | `agent/cursor/issue-remediation-lessons` |
| commit_sha | `ef198565494653d09974d05f51f643258cdd7d3f` |
| dirty | `true` |
| artifact_hashes | `{}` — none pinned by PLAN_DOCUMENT |
| allowed_local_dirt | none |
| overlap_policy | `stop_if_dirty_overlaps_may_modify` |
| verification_rule | `reverify_at_execution_start` |
| on_drift | `stop_and_replan` |

## Objective

### Mission

Repair skills/l9-issue-remediation from version 1.6.0 to 1.7.0 so the next Converge run derives architecture holds, contract holds, verification binding, finding units, completeness, counted nightly candidates, standing-surface comments, observation owners, and load-path version checks from evidence rather than agent-authored flags. Execute in /Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-lessons on branch agent/cursor/issue-remediation-lessons at PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f. Extend the existing runner and modules in place. Do not add a second skill, registry, state system, or global semantic primitive. Do not mutate live GitHub issues during the repair.

### Scope in

- skills/l9-issue-remediation pack at version 1.6.0 in the lessons worktree, including SKILL.md, agents/meta.yaml, scripts/issue_ingest.py, scripts/ownership.py, scripts/converge_run.py, scripts/converge_action.py, scripts/cluster_rank.py, scripts/post_issue_comment.py, scripts/open_issues_gate.py, scripts/self_test.py, and the skill references
- commands/issues.md, commands/_archived/l9-issue-remediation.md, skills/AUTONOMY_MANIFEST.yaml reason text, AGENTS.md append-only fragment, generated skill registries, Claude projection baseline, and tests/skills/l9_issue_remediation
- read-only qualification fixtures copied from .l9/issue-converge-meta-injector and the saved l9-repo-template evidence
- lesson evidence from Quantum-L9/l9-meta-injector issues #185, #186, #218, #219, and #220 at main 67fccdbd9542962e4b5eff50dd1a6ca8955e53dc

### Success properties

Each property's proof is the `final_validation` entry it names (by id or by script/file). A property with no proving validation, or only skipped / not_applicable ones, blocks `executable`.

| id | property | evidence_type | proof | blocking |
|----|----------|---------------|-------|----------|
| SP-01 | V1 self_test.py passes against the repaired modules and asserts version 1.7.0 | `quality_gate` | V1: `python3 skills/l9-issue-remediation/scripts/self_test.py` → PASS: l9-issue-remediation self_test | `true` |
| SP-02 | V2 pytest tests/skills/l9_issue_remediation passes including architecture holds, contract holds, finding units, verification binding, completeness, counted nightly candidates, standing comments, severity ranking, workflow-read classification, observation owners, memory receipts, and stale-pack refusal | `quality_gate` | V2: `python3 -m pytest tests/skills/l9_issue_remediation -q` → pytest exits 0 including the lesson cases | `true` |
| SP-03 | V3 read-only qualification of saved l9-meta-injector evidence holds #218 and #220 without an agent architecture flag, keeps #185 #186 and #219 standing, records only counted nightly findings, and does not mutate GitHub issues | `quality_gate` | V3: `python3 skills/l9-issue-remediation/scripts/converge_run.py` → saved l9-meta-injector evidence holds #218 and #220 without an agent architecture flag, keeps standing surfaces non-automatable, and records only counted nightly findings | `true` |
| SP-04 | V4 read-only qualification of saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters and keeps standing surfaces non-automatable | `quality_gate` | V4: `python3 skills/l9-issue-remediation/scripts/cluster_rank.py` → saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters and keeps standing surfaces non-automatable | `true` |
| SP-05 | V5 .pre-commit-config.yaml remains the hook catalog for this code change | `quality_gate` | V5: `.pre-commit-config.yaml` → changed-file hooks and locked ruff pass on the repair changeset | `true` |
| SP-06 | V6 later publication uses PR_BASE=origin/agent/cursor/issue-remediation-lessons PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL | `quality_gate` | V6: `PR_REMEDIATE=0 make pr` → publication succeeds and the finish report shows the opened PR URL | `true` |

## Capability preflight

`schema_ref:` `canonical.schema.capability_preflight.v1`
`instance_binding:` `capability_preflight_ref` → `preflight.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1`

| Field | Value |
|-------|-------|
| preflight_id | `preflight.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| source_ref | `plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| phase_id | `preflight` |
| blocking | `true` |
| immutable_baseline_ref | `baseline.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| baseline_verified | `false` — reverify at execution start |
| drift_detected | `false` — baseline captured at render |

### Probes (from PLAN_DOCUMENT `pre_validation`; failed blocking probe → status `preflight_blocked`)

| id | capability | command_or_action | pass_criteria | blocking |
|----|------------|-------------------|---------------|----------|
| P0 | pre-validation (status `passed`) | `bind execution worktree agent/cursor/issue-remediation-lessons at PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f` | skill version 1.6.0 and the meta-injector lesson gaps still reproduce | `true` |
| P1 | pre-validation (status `passed`) | `inventory architecture hold, contract hold, verification binding, finding unit, completeness, nightly candidate, standing comment, severity, workflow-read, observation-owner, memory receipt, and load-path surfaces` | files listed and current behavior bound | `true` |
| P2 | pre-validation (status `passed`) | `confirm saved meta-injector artifacts remain under .l9/issue-converge-meta-injector with issues.json, verification.json, actions.json, and issue-185.json through issue-220.json` | saved evidence is readable and qualification can copy it into test fixtures without a live GitHub mutation | `true` |

## Execution envelope

Mutations outside this envelope are forbidden (PLAN-SCHEMA-004).

### Filesystem

- **write_allow:** `skills/l9-issue-remediation/`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`, `environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json`, `tests/skills/l9_issue_remediation/`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.md`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.json`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-decision.json`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-run.json`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.section-receipt.json`
- **write_deny:** `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py`
- **delete_allow:** none — no Delete todo

### Commands

- **allow:** `python3 skills/l9-issue-remediation/scripts/self_test.py`, `python3 -m pytest tests/skills/l9_issue_remediation -q`, `.pre-commit-config.yaml`, `python3 skills/l9-issue-remediation/scripts/converge_run.py`, `python3 skills/l9-issue-remediation/scripts/cluster_rank.py`, `PR_REMEDIATE=0 make pr`
- **deny:** `git push --force`, `git reset --hard`, admin merge, committing secrets

### Network

| Field | Value |
|-------|-------|
| mode | `named_services_only` |
| allowed_services | `github.com`, `api.github.com` |

### Secrets

| Field | Value |
|-------|-------|
| access | `runtime_injected_only` |
| redaction_required | `true` |

### Autonomous merge

`autonomous_merge:` `false` always. This plan confers no merge authority.

### Preserved contracts

- architecture approval
- recommended-A human questions
- three-cycle cap
- verify-before-trust
- ban on editing .github/workflows
- issue skill never merges
- standing surfaces stay non-automatable
- open PR is not closure
- nightly findings stay candidates

## Side effects and idempotency

Required for every destructive / external-write TODO (PLAN-SCHEMA-005). One row per todo.

| todo_id | side_effects | idempotency | retry | compensation | irreversible |
|---------|--------------|-------------|-------|--------------|--------------|
| T1 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md commands/issues.md commands/_archived/l9-issue-remediation.md skills/AUTONOMY_MANIFEST.yaml skills/l9-issue-remediation/agents/meta.yaml skills/l9-issue-remediation/scripts/self_test.py` | `false` |
| T2 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/issue_ingest.py skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/secret_redact.py` | `false` |
| T3 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/references/issue-verify.md` | `false` |
| T4 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/converge_action.py skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/references/ownership-boundary.md skills/l9-issue-remediation/references/human-blocker-mcq.md` | `false` |
| T5 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/converge_action.py` | `false` |
| T6 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/cluster_rank.py skills/l9-issue-remediation/scripts/converge_action.py skills/l9-issue-remediation/scripts/converge_run.py` | `false` |
| T7 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/scripts/converge_action.py` | `false` |
| T8 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/converge_run.py` | `false` |
| T9 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/scripts/cluster_rank.py` | `false` |
| T10 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/ownership.py skills/l9-issue-remediation/references/ownership-boundary.md` | `false` |
| T11 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/issue_ingest.py skills/l9-issue-remediation/scripts/cluster_rank.py skills/l9-issue-remediation/references/cross-repo-routing.md` | `false` |
| T12 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/post_issue_comment.py skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/references/unblock-breadcrumb.md skills/l9-issue-remediation/SKILL.md` | `false` |
| T13 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/references/unblock-breadcrumb.md skills/l9-issue-remediation/SKILL.md` | `false` |
| T14 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/references/ skills/l9-issue-remediation/SKILL.md AGENTS.md ops/generated/skill-registry.json environment/agents/adapters/claude-code/generated/skill-registry.json environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json` | `false` |
| T15 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/self_test.py tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py` | `false` |
| T16 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/scripts/converge_run.py skills/l9-issue-remediation/scripts/cluster_rank.py tests/skills/l9_issue_remediation/` | `false` |
| T17 | `filesystem_mutation` | `safe_with_dedupe` | `retry_once` | `git restore -- skills/l9-issue-remediation/SKILL.md docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.md docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.json docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-decision.json docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-run.json docs/plans/issue_meta_injector_lessons_7c4e91b2.section-receipt.json` | `false` |

## Architecture impact

| todo_id | bounded_context | layer | owning_contract | prohibited |
|---------|-----------------|-------|-----------------|------------|
| T1 | `repository root` | `docs` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T2 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T3 | `skills/l9-issue-remediation` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T4 | `skills/l9-issue-remediation` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T5 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T6 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T7 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T8 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T9 | `skills/l9-issue-remediation/scripts` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T10 | `skills/l9-issue-remediation` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T11 | `skills/l9-issue-remediation` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T12 | `skills/l9-issue-remediation` | `control_plane` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T13 | `skills/l9-issue-remediation` | `memory` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T14 | `repository root` | `docs` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T15 | `repository root` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T16 | `repository root` | `assurance` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |
| T17 | `repository root` | `ops` | `architecture approval`, `recommended-A human questions`, `three-cycle cap`, `verify-before-trust`, `ban on editing .github/workflows`, `issue skill never merges`, `standing surfaces stay non-automatable`, `open PR is not closure`, `nightly findings stay candidates` | `.github/workflows/`, `environment/program-execution/`, `CANONICAL_LAW.md`, `ops/graphiti/hydration/redaction.py` |

## Rollback

`schema_ref:` `canonical.schema.rollback_contract.v1`
`instance_binding:` `rollback_contract_ref` → `rollback.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1`

| Field | Value |
|-------|-------|
| rollback_id | `rollback.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| source_execution_ref | `plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| supported | `true` |
| automatic_allowed | `false` |
| approval_required | `false` |
| trigger_conditions | C1 fails (a policy hold returns ask_human or leave_contract without an agent architecture flag, and a mutation Converge without explicit dry-run checks completeness) → stop and repair the module that still encodes the lesson gap; C2 fails (advisory lint notes are omitted from candidates, standing surfaces are not commented, and memory closeout records the write receipt) → stop and repair the closeout module that still encodes the lesson gap; C3 fails (self_test.py and pytest pass, and qualification stays read-only) → block publication and keep issues unmutated |

### Strategies (typed — PLAN-SCHEMA-009)

| domain | mode | notes |
|--------|------|-------|
| code | `git_restore_scoped_paths` | revert the lessons branch to PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f; leave GitHub issues unchanged |
| data | `none` | PLAN_DOCUMENT declares no data mutation |
| external_state | `none` | PLAN_DOCUMENT declares no external write |
| local_state | `git_restore_scoped_paths` | scoped to todo files |

### Irreversible operations

- none — no todo is marked `irreversible` (PLAN-SCHEMA-010)

### Rollback verification

- re-run `python3 skills/l9-issue-remediation/scripts/self_test.py`
- re-run `python3 -m pytest tests/skills/l9_issue_remediation -q`
- re-run `.pre-commit-config.yaml`
- re-run `python3 skills/l9-issue-remediation/scripts/converge_run.py`
- re-run `python3 skills/l9-issue-remediation/scripts/cluster_rank.py`
- re-run `PR_REMEDIATE=0 make pr`

## Complexity and uncertainty

| Field | Value |
|-------|-------|
| complexity | `high` — highest todo risk across 17 todo(s) |
| uncertainty | `medium` — 3 unknown(s), 0 blocking |
| blast_radius | `high` — a partial repair leaves the next Converge run patching contract holds, treating architecture as an agent flag, and reporting a mutation run complete without draining the automatable queue |
| architectural_boundaries_crossed | `issue remediation skill pack`, `AGENTS.md additive fragment`, `generated skill registries` |
| external_systems_touched | `GitHub Issues API`, `GitHub Pull Requests API` |
| migration_required | `false` |
| unknown_dependency_count | `3` |

## Inventory and classification *(optional — activate if retire/migrate/replace)*

Not activated — PLAN_DOCUMENT declares no retire / migrate / replace inventory.

## Gated write pipeline *(optional — irreversible or external writes)*

Not activated — PLAN_DOCUMENT declares no irreversible or external write.

## Regeneration extinguishment *(optional — retirement/deprecation)*

Not activated — PLAN_DOCUMENT declares no retirement or deprecation.

## Execution DAG

`schema_ref:` `canonical.schema.dependency_topology.v1`
`instance_binding:` `dependency_topology_ref` → `dag.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1`
Must be acyclic before status may become `executable` (PLAN-SCHEMA-007).

| Field | Value |
|-------|-------|
| topology_id | `dag.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| topology_kind | `execution` |
| graph_type | `directed_acyclic_graph` |

### Nodes / edges

| id | task | owner | risk | effort | depends_on | outputs |
|----|------|-------|------|--------|------------|---------|
| T1 | Bump the skill to 1.7.0 and refuse a stale pack whose SKILL.md version does not match this contract. Set metadata.version to 1.7.0 in skills/l9-issue-remediation/SKILL.md and set updated to 2026-12-13. Update the load sentence so Converge uses the pack whose SKILL.md version matches this contract, and until 1.7.0 is on main the command names the execution checkout that contains this pack. Refuse a 1.3.0, 1.5.0, or 1.6.0 copy for this contract. Update commands/issues.md so the load sentence names 1.7.0. Update commands/_archived/l9-issue-remediation.md to the same load rule. Update skills/AUTONOMY_MANIFEST.yaml reason text so the routed pack is 1.7.0. Update skills/l9-issue-remediation/agents/meta.yaml short_description only if the 1.7.0 contract changes the displayed capability. Make self_test.py assert version: 1.7.0. Add a load-path check that fails when the loaded SKILL.md version is not 1.7.0. Keep the attached Claude copy and the home projection out of the live contract until projection regenerates them in T14. | Cursor Build agent | `medium` | M | `[]` | `skills/l9-issue-remediation/SKILL.md`, `commands/issues.md`, `commands/_archived/l9-issue-remediation.md`, `skills/AUTONOMY_MANIFEST.yaml`, `skills/l9-issue-remediation/agents/meta.yaml`, `skills/l9-issue-remediation/scripts/self_test.py` |
| T2 | Persist the full redacted issue body and classify, extract candidates, and detect architecture evidence from that body. In issue_ingest.py _normalize, keep body_excerpt as body[:800] for display, and add body_redacted holding the full redact_secrets result. Classification, candidate extraction, standing-surface detection, severity raise, architecture-hold detection, and finding-unit split read body_redacted when present, then body, then body_excerpt. Preserve hexadecimal revisions through secret_redact.redact_secrets. On the saved #218 body of 1023 characters, the Scope section and the sentence that records Master CTO decision M-ANS-MEM-02, leave the entity held, and make no change in the current Topology lane, sit past character 800 and become visible to classification. On the saved #220 body of 1355 characters, the M-1, M-2, and M-3 table rows past the excerpt remain available to the finding-unit split. On the saved #219 body of 65470 characters, candidate extraction reads the full redacted body. Do not store an unredacted body. Do not change ops/graphiti/hydration/redaction.py. | Cursor Build agent | `high` | M | `[T1]` | `skills/l9-issue-remediation/scripts/issue_ingest.py`, `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/secret_redact.py` |
| T3 | Bind verification records to the inspected tip SHA, observed facts, and existing inspected paths, and reject an agent-supplied source class as proof. Add bind_verification in ownership.py and call it from apply_verification and from converge_run.py before classify_after_verification. A usable verification record names the issue, carries tip_sha or default_branch_sha equal to the inspected default-branch tip, carries a nonempty observed object of facts read from the inspected paths, and lists inspected_paths that exist at that tip. Refuse a record that omits the tip, omits observed facts, names a missing path, or names a path that does not exist. owning_source_class alone does not prove CODEBASE. The saved #185 and #186 records inspect src/repository_model.ts with owning_source_class source and verdict unresolved; those paths are not evidence for the standing registry body, so the bound record does not reclassify a standing surface as CODEBASE. The saved #218 record inspects src/repository_model.ts and src/extractors/codeowners.ts. The saved #220 record inspects src/extractors/structured.ts and src/mutation_policy.ts. The saved #219 record inspects src/archive_execution.ts and src/archives.ts. Keep the current verdict set: exists, already-fixed, unresolved, duplicate, superseded, not-reproducible, and does-not-exist. An unbound record stays unverified and does not authorize patch, close, or architecture hold derivation. | Cursor Build agent | `high` | L | `[T2]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/references/issue-verify.md` |
| T4 | Derive architecture holds and contract_holds from verified policy, invariant, decision, and make-no-change evidence, and write architecture_reason. Do not treat an agent-supplied architecture true flag as the hold gate. After a bound verification, derive_holds reads the full redacted body, comments, and observed facts. An architecture hold is present when verified evidence cites a policy, invariant, recorded decision, or make-no-change instruction that leaves the entity held or forbids the current repair. Write architecture_reason with the cited identifier and the inspected paths. For saved #218, derive the hold from invariant owner_ids_are_never_promoted, from CODEOWNERS remaining declared evidence under ADR-082, and from M-ANS-MEM-02 leave the entity held and make no change in the current Topology lane. Return ask_human for that architecture hold and do not return patch. A contract hold is present when exists describes required contract behavior rather than an unfixed defect. Write contract_holds with the cited decision or invariant. For saved #220 unit M-1, DEC-RC-093 skips [project.optional-dependencies] in src/extractors/structured.ts, so that unit returns leave_contract when the skip is the required contract behavior. For saved #220 unit M-2, src/mutation_policy.ts hard-skips .l9/, so that unit returns leave_contract when the skip is the required contract behavior. Unit M-3 stays a separate finding unit and receives its own hold or defect verdict from its own evidence. An agent architecture flag may confirm a derived hold and cannot create one. Architecture approval stays human. Do not implement the held architecture. | Cursor Build agent | `high` | L | `[T3]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/converge_action.py`, `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/references/ownership-boundary.md`, `skills/l9-issue-remediation/references/human-blocker-mcq.md` |
| T5 | Split an issue that names independent defects into finding units, each with its own verdict, ownership, and next action. Add split_finding_units in converge_run.py and call it after bound verification and before next_action. Split only when the body names independent defect ids or table rows with distinct evidence. Saved #220 names M-1, M-2, and M-3 in one table, each with its own defect, evidence, and blocked questions, so the split yields three units. M-1 evidence is Intelligence pyproject.toml optional-dependencies versus the package.dependency claims. M-2 evidence is .l9/bindings.yaml carrying zero claims. M-3 evidence is the open T-5 D1, D2, and D3 predicate inventory. Each unit carries unit_id, parent issue id, verdict, ownership, architecture_reason or contract_holds when derived, and next_action. Do not split one defect that uses several labels. The parent issue stays open until every unit is resolved, held, or left as a contract hold. Cluster membership stays on the parent issue id. The cluster next_action prefers patch, then ask_human, then leave_contract, then the remaining drained actions, so one held unit does not hide an automatable sibling unit. | Cursor Build agent | `high` | L | `[T4]` | `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/converge_action.py` |
| T6 | Mark architecture and contract holds non-automatable, and treat ask_human, leave_standing, leave_ci, and leave_contract as drained. In cluster_rank.py _cluster_ownership, a member with a derived architecture hold or a nonempty contract_holds sets automatable false even when ownership is CODEBASE. The saved run left #218 and #220 as CODEBASE with automatable true after next_action became ask_human; after this repair those clusters are non-automatable. In converge_action.py next_action, return ask_human when a derived architecture hold is present, return leave_contract when contract_holds is nonempty and no architecture hold requires a human letter, return leave_standing for a standing surface, and return leave_ci for CI_PIPELINE. In converge_complete, treat ask_human, leave_standing, leave_ci, and leave_contract as drained for that cluster or unit. A held cluster does not become INCOMPLETE_CONVERGE merely because it was not patched. An automatable patch unit remains subject to the completeness check in T7. Standing surfaces #185, #186, and #219 stay non-automatable and stay open. | Cursor Build agent | `high` | M | `[T4, T5]` | `skills/l9-issue-remediation/scripts/cluster_rank.py`, `skills/l9-issue-remediation/scripts/converge_action.py`, `skills/l9-issue-remediation/scripts/converge_run.py` |
| T7 | Require completeness on a mutation Converge unless dry-run is explicit, and mark an unpatched automatable patch incomplete. In converge_run.py main, stop treating a plan without --apply or --require-complete as a dry run. Set dry_run true only when --dry-run is present or intent is diagnose. A mutation Converge without explicit dry-run calls converge_complete with dry_run false. The saved meta-injector run reported completeness REPORT_ALLOWED and complete true with mutated false; a later mutation Converge of the same shape checks completeness. An automatable exists unit whose next_action is patch and whose recorded actions contain no close, commit, or landed PR returns INCOMPLETE_CONVERGE with exit code 2. An automatable already-fixed unit whose next_action is close and that was not closed also returns INCOMPLETE_CONVERGE. Explicit --dry-run still returns REPORT_ALLOWED. Diagnose still returns REPORT_ALLOWED. --apply still closes only when next_action is close and evidence plus confirmation were supplied, and --apply still does not patch. After --apply, recompute completeness with dry_run false. | Cursor Build agent | `high` | M | `[T6]` | `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/scripts/converge_action.py` |
| T8 | Record only counted nightly findings, exclude advisory lint notes, and keep credential-like candidates without secret values. In ownership.py candidate_findings, keep a finding only when the nightly tracker names it as counted. Omit a rule whose name starts with lint/. Omit advisory tool rows that the tracker reports and never counts, including biome advisory notes. The saved #219 body produced 409 candidate findings, of which 327 were advisory lint/ notes and 82 were counted-like findings; after this repair the candidate list keeps the counted findings and omits the 327 lint/ notes. Keep CodeQL rules such as js/insecure-temporary-file when they are counted. Keep credential-like candidates, including generic-api-key, l9-private-key-header, and l9-postgres-url-password, as rule, path, and alert_id only. Do not copy a secret value, token, or credential string into the candidate record. The tracker stays standing, stays open, and stays non-automatable. Do not open GitHub issues from candidate findings and do not patch from the standing tracker. | Cursor Build agent | `medium` | M | `[T2]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/converge_run.py` |
| T9 | Raise severity from verified blocking impact and rank ask_human and patch clusters ahead of standing surfaces. In raise_verified_severity, raise a low severity only when bound verification observed facts show blocking impact, such as a held publication, a blocked witness answer confirmed by inspection, or a blocked activation. Do not raise severity from the table header Questions it blocks alone. The saved #220 row became high because the body contains blocks; after this repair that phrase without verified blocking impact leaves the prior severity, and verified blocked witness impact raises it. The saved #218 row stayed low; a verified held publication raises it. Standing surfaces stay at their current severity. In cluster_rank.py cluster_issues, rank critical severity and credential exposure first, then ask_human and patch clusters, then other non-standing clusters, then standing surfaces. A standing registry or nightly tracker does not rank ahead of a held defect or an automatable patch. Keep stable cluster ids. | Cursor Build agent | `medium` | M | `[T6, T8]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/scripts/cluster_rank.py` |
| T10 | Treat a workflow path as location evidence unless the repair itself must edit workflow files. Keep _requires_ci_edit true only when verification sets repair_requires_workflow_edit or repair_requires_ci_edit, or when repair_target names .github/workflows or a CI edit phrase such as branch protection, required check, action pin, runner, permissions, or secrets wiring. A body or inspected path that mentions .github/workflows, a workflow run invocation, or GitHub Actions stays location evidence. Saved #220 unit M-3 names workflow run invocation claims; that mention does not classify the unit as CI_PIPELINE unless the repair must edit workflow files. A repair that only reads workflow files stays CODEBASE when the defect is in source, tests, pins, or scripts. A repair that must edit .github/workflows stays CI_PIPELINE and non-automatable. Never edit .github/workflows during this repair or during a later Converge. | Cursor Build agent | `medium` | S | `[T3]` | `skills/l9-issue-remediation/scripts/ownership.py`, `skills/l9-issue-remediation/references/ownership-boundary.md` |
| T11 | Record the observation owner when a body names another repository plan, report, or rule without a linked issue id. In issue_ingest.py, extract Quantum-L9 repository names that appear as owner/repo, as a repository slug in a plan, report, or rule citation, or as a GitHub blob URL, and store them on observation_owners. Do not fetch a missing issue for an observation owner. Keep linked_issues limited to owner/repo#number and GitHub issue URLs. Keep unresolved_refs for shorthand such as CG#1716, CEG#742, Cursor-Governance#1848, CG#1855, and CG#1623 on saved #185. Saved #218 names l9-constellation-topology in the Topology v4.1.1 publication plan, so that repository is an observation owner. Saved #220 names the L3-CI-CONST REPORT in l9-constellation-topology, so that repository is an observation owner. In cluster_rank.py, copy observation_owners onto the cluster and do not union issues merely because they share an observation owner. Update references/cross-repo-routing.md so observation owners are recorded and are not treated as mutation owners unless the existing ownership evidence also names that repository as the defect owner. | Cursor Build agent | `medium` | M | `[T2]` | `skills/l9-issue-remediation/scripts/issue_ingest.py`, `skills/l9-issue-remediation/scripts/cluster_rank.py`, `skills/l9-issue-remediation/references/cross-repo-routing.md` |
| T12 | Skip comments on leave-standing surfaces, keep comments for classified held closed or patched issues, and allow a structured evidence block. Update breadcrumb law so a leave_standing issue is reported and is not commented unless this run closed it. The saved run commented on #185, #186, and #219; after this repair those standing surfaces receive no remediator comment. Keep comments for classified, held, closed, or patched issues, including architecture holds and contract holds. In post_issue_comment.py, accept an optional --evidence-json object with tip_sha, inspected_paths, observed, architecture_reason, contract_holds, and citations. Render that object as a structured evidence block in the comment. Redact secret values before posting. Keep the existing --evidence string. Keep idempotent duplicate detection. Allow the punctuation required by paths, SHAs, and citations, and continue to refuse control characters, angle brackets, and bare mentions. A retry does not post a second identical breadcrumb. Update references/unblock-breadcrumb.md to the standing-surface skip and the structured evidence block. Do not post live comments during this repair. | Cursor Build agent | `medium` | M | `[T6, T7]` | `skills/l9-issue-remediation/scripts/post_issue_comment.py`, `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/references/unblock-breadcrumb.md`, `skills/l9-issue-remediation/SKILL.md` |
| T13 | Require the memory write receipt at closeout and record namespace_used from that receipt. In converge_run.py memory_breadcrumb, emit the planned namespace and mark namespace_used as pending until the write receipt exists. Closeout names l9-memory write as the shell form of the agent lane, and names memory.write_agent as the MCP form. Require the write receipt before recording closeout as written. Copy namespace_used from the receipt namespace, not from the planned namespace. The saved run recorded namespace_used cursor-governance from the planned session namespace; after this repair the recorded namespace is the receipt namespace. When the write is authorized for the owning repository, the receipt namespace is that owning repository. Otherwise the receipt namespace is the session namespace. A failed memory write is reported, still allows issue comments, and does not rewrite a verified resolution as unresolved. A missing receipt leaves memory closeout unwritten and reports the missing receipt. Update references/unblock-breadcrumb.md to require the receipt. Do not write provider memory directly. | Cursor Build agent | `medium` | M | `[T12]` | `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/references/unblock-breadcrumb.md`, `skills/l9-issue-remediation/SKILL.md` |
| T14 | Update skill references, registries, Claude projection, and the additive AGENTS.md fragment. Update references/issue-verify.md, references/ownership-boundary.md, references/human-blocker-mcq.md, references/finding-classifier.md, references/convergence-loop.md, references/validation-checklist.md, references/diagnose-workflow.md, references/fix-engine.md, references/cross-repo-routing.md, and references/unblock-breadcrumb.md so they describe full-body classification, bound verification, derived architecture holds, contract holds, finding units, non-automatable holds, mutation completeness, counted nightly candidates, standing-surface comment skip, structured evidence, observation owners, workflow-read classification, verified severity, and memory write receipts. Keep recommended A first in human-blocker-mcq.md. Append a named AGENTS.md fragment for the 1.7.0 meta-injector lesson repairs and leave historical paragraphs unchanged. Regenerate ops/generated/skill-registry.json and environment/agents/adapters/claude-code/generated/skill-registry.json. Refresh the Claude projection and re-attest environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json when the projection changes. The projected Claude SKILL.md version is 1.7.0. Probe whether that destination resolves under the execution worktree or the user skill directory, and fail the wiring check if the projected version is not 1.7.0. | Cursor Build agent | `medium` | L | `[T1, T9, T10, T11, T13]` | `skills/l9-issue-remediation/references/`, `skills/l9-issue-remediation/SKILL.md`, `AGENTS.md`, `ops/generated/skill-registry.json`, `environment/agents/adapters/claude-code/generated/skill-registry.json`, `environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json` |
| T15 | Add behavioral tests for every lesson repair, then run tests and lint. Extend skills/l9-issue-remediation/scripts/self_test.py and tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py. Cover stale-pack refusal for a version other than 1.7.0. Cover full redacted body persistence and classification of the #218 Scope decision past character 800. Cover refusal of a verification record that lacks tip SHA, observed facts, or existing inspected paths, and cover owning_source_class alone failing to prove CODEBASE. Cover derived architecture hold for #218 without an agent architecture flag, and derived contract hold for required skip behavior. Cover finding units M-1, M-2, and M-3 on one issue. Cover automatable false for architecture and contract holds, and drained completeness for ask_human, leave_standing, leave_ci, and leave_contract. Cover mutation completeness without explicit dry-run, and INCOMPLETE_CONVERGE for an unpatched automatable patch. Cover omission of lint/ advisory notes, retention of counted findings, and credential-like candidates without secret values. Cover severity raise from verified blocking impact and standing clusters ranking after ask_human and patch clusters. Cover workflow-read staying CODEBASE and workflow-edit staying CI_PIPELINE. Cover observation owners without a linked issue id, and unresolved shorthand remaining unfetched. Cover skipped comments on leave-standing surfaces and a structured evidence block. Cover memory closeout requiring the write receipt and recording namespace_used from that receipt. Run python3 skills/l9-issue-remediation/scripts/self_test.py and python3 -m pytest tests/skills/l9_issue_remediation -q. Run changed-file hooks and locked ruff from .pre-commit-config.yaml. Format Python with ruff. | Cursor Build agent | `medium` | L | `[T14]` | `skills/l9-issue-remediation/scripts/self_test.py`, `tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py` |
| T16 | Qualify saved l9-meta-injector evidence and saved l9-repo-template evidence through the runner without mutating GitHub. If the saved meta-injector artifacts under .l9/issue-converge-meta-injector are gitignored, copy issues, verification, and issue bodies into tests/skills/l9_issue_remediation fixtures before qualification. Run converge_run.py on the saved meta-injector issues and verification with explicit dry-run so qualification stays read-only. Expect #218 to hold as ask_human without an agent architecture flag, with architecture_reason citing the held-entity decision, and with automatable false. Expect #220 to split into M-1, M-2, and M-3, with contract holds returning leave_contract where the skip is required contract behavior, and with automatable false for held units. Expect #185, #186, and #219 to stay leave_standing, non-automatable, and open. Expect #219 candidates to omit lint/ notes and keep counted findings. Expect standing surfaces to receive no comment plan. Expect no GitHub mutation. Then qualify saved l9-repo-template evidence through cluster_rank.py and expect #82, #83, and #305 to stay in separate clusters, with standing surfaces non-automatable. Record the qualification output beside the fixtures or under the worktree qualification directory. Do not close, comment, or reopen live issues. | Cursor Build agent | `medium` | M | `[T15]` | `skills/l9-issue-remediation/scripts/converge_run.py`, `skills/l9-issue-remediation/scripts/cluster_rank.py`, `tests/skills/l9_issue_remediation/` |
| T17 | Scoped-commit authored paths, authorize L4 release, publish against the PR 2088 branch, and show the opened PR URL. Stage only the authored repair paths and the plan artifacts with pathspecs. Commit on agent/cursor/issue-remediation-lessons. Run l4_local.py authorize-release after the commit. Publish with PR_BASE=origin/agent/cursor/issue-remediation-lessons PR_REMEDIATE=0 make pr. Set L9_TASK_BASE_AUTHORIZED only if the gate requires an authorized non-main base. Do not use raw git push, gh pr create, make push, or MCP pull-request creation. Do not merge. Do not mix the change into feat/l9-feedback-gateway. The finish report shows the opened PR URL. Without that URL the Build is incomplete. | Cursor Build agent | `medium` | S | `[T16]` | `skills/l9-issue-remediation/SKILL.md`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.md`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.json`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-decision.json`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-run.json`, `docs/plans/issue_meta_injector_lessons_7c4e91b2.section-receipt.json` |

**Critical path:** T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8 → T9 → T10 → T11 → T12 → T13 → T14 → T15 → T16 → T17

**Forbidden edges:** any edge not listed above; any todo writing outside `write_allow`.

### Milestones

| id | outcome | unlocks |
|----|---------|---------|
| M1 | full body, bound verification, architecture holds, contract holds, finding units, non-automatable holds, and mutation completeness enforce the lesson contract | candidate, ranking, routing, comment, and memory closeout repairs |
| M2 | counted candidates, severity ranking, workflow-read classification, observation owners, standing comments, and memory receipts enforce the closeout contract | surface alignment and behavioral tests |
| M3 | behavioral suites pass and read-only qualification records the required evidence | publication of the meta-injector lessons repair |

### Checkpoints

| id | after | evidence_required | no_go_action |
|----|-------|-------------------|--------------|
| C1 | M1 | a policy hold returns ask_human or leave_contract without an agent architecture flag, and a mutation Converge without explicit dry-run checks completeness | stop and repair the module that still encodes the lesson gap |
| C2 | M2 | advisory lint notes are omitted from candidates, standing surfaces are not commented, and memory closeout records the write receipt | stop and repair the closeout module that still encodes the lesson gap |
| C3 | M3 | self_test.py and pytest pass, and qualification stays read-only | block publication and keep issues unmutated |

### Leverage

- **Ranked todos:** `T4`, `T3`, `T5`, `T6`, `T7`, `T2`, `T8`, `T12`, `T9`, `T1`, `T10`, `T11`, `T13`, `T14`, `T15`, `T16`, `T17`
- **Shared causes:** architecture holds depend on an agent-supplied flag; exists treats required contract behavior as an unfixed bug; verification records are unbound agent claims; one issue with several defects receives one next action; mutation completeness defaults to report mode; classification reads an 800-character excerpt
- **Deletions / consolidations:** stop treating an agent architecture flag as the only hold gate; stop recording advisory lint notes as counted nightly candidates; stop commenting on leave-standing registries

### Doc / root surface impact

| surface | action | todo_ids | reason |
|---------|--------|----------|--------|
| AGENTS.md | `update` | `T14` | append a named fragment for the meta-injector Converge lesson repairs |
| CANONICAL_LAW.md | `n_a` | — | this repair does not change constitutional law |
| TODO.md | `n_a` | — | this repair does not own the Cursor-Governance task-queue file |

## Property evidence matrix

`schema_ref:` `canonical.schema.validation_evidence.v1`
`instance_binding:` `validation_evidence_refs` / `property_evidence_matrix_ref`
Exit-0 alone is insufficient when property needs structural/runtime proof (PLAN-SCHEMA-008).

| evidence_id | claim_id / SP | evidence_kind | method | command | expected_positive | status |
|-------------|---------------|---------------|--------|---------|-------------------|--------|
| E-V1 | SP-01 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/self_test.py` | PASS: l9-issue-remediation self_test | `not_run` |
| E-V2 | SP-02 | `quality_gate_evidence` | command | `python3 -m pytest tests/skills/l9_issue_remediation -q` | pytest exits 0 including the lesson cases | `not_run` |
| E-V3 | SP-03 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/converge_run.py` | saved l9-meta-injector evidence holds #218 and #220 without an agent architecture flag, keeps standing surfaces non-automatable, and records only counted nightly findings | `not_run` |
| E-V4 | SP-04 | `quality_gate_evidence` | command | `python3 skills/l9-issue-remediation/scripts/cluster_rank.py` | saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters and keeps standing surfaces non-automatable | `not_run` |
| E-V5 | SP-05 | `quality_gate_evidence` | command | `.pre-commit-config.yaml` | changed-file hooks and locked ruff pass on the repair changeset | `not_run` |
| E-V6 | SP-06 | `quality_gate_evidence` | command | `PR_REMEDIATE=0 make pr` | publication succeeds and the finish report shows the opened PR URL | `not_run` |

## Stress and disconfirm

### Disconfirming cases

- Can a policy hold still return patch when the agent omits the architecture flag?
- Can a required invariant still be treated as an unfixed exists defect?
- Can one issue with independent defect ids still receive one next action?
- Can a mutation Converge still report complete without checking completeness?
- Can advisory lint notes still enter candidate_findings?
- Can a standing registry still receive a remediator comment?
- Can classification still miss a recorded decision that sits past the first 800 characters?
- Can owning_source_class alone still prove CODEBASE?
- Can a bare blocks phrase still raise severity without verified blocking impact?
- Can a workflow read still classify a source repair as CI_PIPELINE?
- Can memory closeout still record a planned namespace without the write receipt?

### Assumption failure conditions

- qualification mutates GitHub issues or pull requests
- the repair is mixed into feat/l9-feedback-gateway
- a task-queue-only pull request is opened on another repository
- nightly candidate findings open new GitHub issues or become an automatic patch queue
- architecture approval is taken by the agent without a human letter
- the repair implements the held meta-injector architecture

### Blast radius notes

- a partial repair leaves the next Converge run patching contract holds, treating architecture as an agent flag, and reporting a mutation run complete without draining the automatable queue

### Rollback constraints

- revert the lessons branch to PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f; leave GitHub issues unchanged

### Risks

| risk | mitigation |
|------|------------|
| contract_holds could hide a real defect that only looks like policy | require cited policy, invariant, decision, or make-no-change evidence bound to inspected paths at the tip |
| finding-unit splits could fragment one defect that uses several labels | split only when the body names independent defect ids or table rows with distinct evidence |
| stricter verification binding could refuse a valid exists record | require tip SHA, observed facts, and existing paths while keeping the current verdict set |
| AGENTS.md is additive-only | append a named fragment beside the existing issue fragments and leave historical paragraphs unchanged |
| full-body persistence could retain a secret that the excerpt previously dropped | store only the redact_secrets result and keep credential-like nightly candidates free of secret values |

## Out of scope

- Live issue close, comment, or reopen during this repair
- Workflow edits, branch protection, and org secrets policy
- Merges from the issue skill
- Closing standing registries or nightly trackers
- Opening GitHub issues from nightly candidate findings
- Patching nightly findings from a standing tracker
- Changing ops/graphiti/hydration/redaction.py
- Creating the task-queue file or opening a task-queue-only pull request
- Mixing the change into feat/l9-feedback-gateway
- Implementing architecture changes in l9-meta-injector
- Answering the unanswered architecture letters for #218 and #220
- Editing the dirty workspace /Users/ib-mac/Cursor-Governance
- Architecture redesign (unless plan_class + redesign_allowed)
- Force-push, hard-reset, admin-merge, secret exfil
- Weakening scanners / gates to obtain PASS
- Follow-on schema/platform evolution

## Follow-on milestone *(optional — keep separate; PLAN-SCHEMA-014)*

Not activated — PLAN_DOCUMENT declares no follow-on milestone; separate_plan_required `true` for any follow-on.

## Convergence

`schema_ref:` `canonical.schema.convergence_contract.v1`
`instance_binding:` `convergence_contract_ref` → `conv.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1`
Convergence requires all blocking evidence + gates (PLAN-SCHEMA-015).

| Field | Value |
|-------|-------|
| convergence_id | `conv.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| source_ref | `plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1` |
| current_state | `draft` |
| implementation_ready | `false` |

### Gates

- **executable_when:**
  - baseline locked + reverified
  - blocking capability probes pass
  - DAG acyclic
  - envelope + side-effect matrix complete for mutate todos
  - no blocking unknowns
- **complete_when:**
  - all blocking success-property evidence `passed`
  - rollback contract still valid / unused-or-verified
  - out_of_scope respected (diff hygiene)
- **blocking_conditions:**
  - `preflight_blocked`
  - envelope breach
  - baseline drift
  - failed blocking property

### Evidence

- **required_evidence_refs:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6
- **observed_evidence_refs:** none
- **missing_evidence:** E-V1, E-V2, E-V3, E-V4, E-V5, E-V6

### Blockers / unknowns

| kind | id | note | resolution |
|------|----|------|------------|
| `unknown` | U1 | Does the projected Claude skill destination resolve under the execution worktree or the user skill directory? — wiring reads the projected SKILL.md and fails if version is not 1.7.0 | `probe` |
| `unknown` | U2 | Will publication against the PR 2088 branch require an authorized non-main base? — set L9_TASK_BASE_AUTHORIZED only if the gate requires it | `probe` |
| `unknown` | U3 | Are the saved l9-meta-injector run artifacts still present under the gitignored qualification directory? — copy the saved evidence into test fixtures before read-only qualification | `probe` |
| `open_blocker` | stop_reason | plan admitted for Build; implementation and qualification have not run | planning convergence `partial` |

### Next

| Field | Value |
|-------|-------|
| next_convergence_gate | `executable_when` |
| minimum_safe_next_action | When law holds and status=`executable`, press **Build**, stack if any open PR exists (`PR_STACK=auto`), then `make pr` and display the PR URL — do not free-form execute |
| execute_via | Cursor Build; stacked PR if any open PR exists; display PR URL |
| next_skill | Build then stacked make pr |
| broader_work_requires_separate_contract | `true` |

---

## Machine stub (optional YAML instance seed)

Projected from PLAN_DOCUMENT; keep in sync with the sections above.

```yaml
schema_id: "canonical.schema.plan_document.v1"
schema_version: "1.0.0"
metadata:
  plan_id: "plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1"
  name: "Improve issue remediation from the meta-injector Converge lessons"
  overview: "Repair skills/l9-issue-remediation from version 1.6.0 to 1.7.0 so the next Converge run derives architecture holds, contract holds, verification binding, finding units, completeness, counted nightly candidates, standing-surface comments, observation owners, and load-path version checks from evidence rather than agent-authored flags. Execute in /Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-lessons on branch agent/cursor/issue-remediation-lessons at PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f. Extend the existing runner and modules in place. Do not add a second skill, registry, state system, or global semantic primitive. Do not mutate live GitHub issues during the repair."
  status: "draft"
  is_project: false
  owner: "igor_beylin"
architect_framing:
  planning_ssot: "PLAN_DOCUMENT"
  plan_class: "bounded_execution_contract"
  redesign_allowed: false
  follow_on_schema_evolution_separate: true
immutable_baseline:
  repository: "Quantum-L9/Cursor-Governance"
  commit_sha: "ef198565494653d09974d05f51f643258cdd7d3f"
  dirty: "true"
  overlap_policy: "stop_if_dirty_overlaps_may_modify"
  verification_rule: "reverify_at_execution_start"
  on_drift: "stop_and_replan"
objective:
  mission: "Repair skills/l9-issue-remediation from version 1.6.0 to 1.7.0 so the next Converge run derives architecture holds, contract holds, verification binding, finding units, completeness, counted nightly candidates, standing-surface comments, observation owners, and load-path version checks from evidence rather than agent-authored flags. Execute in /Users/ib-mac/.l9/gov-worktrees/cursor__issue-remediation-lessons on branch agent/cursor/issue-remediation-lessons at PR 2088 head ef198565494653d09974d05f51f643258cdd7d3f. Extend the existing runner and modules in place. Do not add a second skill, registry, state system, or global semantic primitive. Do not mutate live GitHub issues during the repair."
  success_properties:
    - id: "SP-01"
      property: "V1 self_test.py passes against the repaired modules and asserts version 1.7.0"
      evidence_type: "quality_gate"
      proof: ["V1"]
      blocking: true
    - id: "SP-02"
      property: "V2 pytest tests/skills/l9_issue_remediation passes including architecture holds, contract holds, finding units, verification binding, completeness, counted nightly candidates, standing comments, severity ranking, workflow-read classification, observation owners, memory receipts, and stale-pack refusal"
      evidence_type: "quality_gate"
      proof: ["V2"]
      blocking: true
    - id: "SP-03"
      property: "V3 read-only qualification of saved l9-meta-injector evidence holds #218 and #220 without an agent architecture flag, keeps #185 #186 and #219 standing, records only counted nightly findings, and does not mutate GitHub issues"
      evidence_type: "quality_gate"
      proof: ["V3"]
      blocking: true
    - id: "SP-04"
      property: "V4 read-only qualification of saved l9-repo-template evidence keeps #82 #83 and #305 in separate clusters and keeps standing surfaces non-automatable"
      evidence_type: "quality_gate"
      proof: ["V4"]
      blocking: true
    - id: "SP-05"
      property: "V5 .pre-commit-config.yaml remains the hook catalog for this code change"
      evidence_type: "quality_gate"
      proof: ["V5"]
      blocking: true
    - id: "SP-06"
      property: "V6 later publication uses PR_BASE=origin/agent/cursor/issue-remediation-lessons PR_REMEDIATE=0 make pr and the finish report shows the opened PR URL"
      evidence_type: "quality_gate"
      proof: ["V6"]
      blocking: true
capability_preflight_ref: "preflight.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1"
execution_envelope:
  filesystem:
    write_allow: ["skills/l9-issue-remediation/", "commands/issues.md", "commands/_archived/l9-issue-remediation.md", "skills/AUTONOMY_MANIFEST.yaml", "AGENTS.md", "ops/generated/skill-registry.json", "environment/agents/adapters/claude-code/generated/skill-registry.json", "environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json", "tests/skills/l9_issue_remediation/", "docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.md", "docs/plans/issue_meta_injector_lessons_7c4e91b2.plan.json", "docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-decision.json", "docs/plans/issue_meta_injector_lessons_7c4e91b2.gar-run.json", "docs/plans/issue_meta_injector_lessons_7c4e91b2.section-receipt.json"]
    write_deny: [".github/workflows/", "environment/program-execution/", "CANONICAL_LAW.md", "ops/graphiti/hydration/redaction.py"]
  commands:
    allow: ["python3 skills/l9-issue-remediation/scripts/self_test.py", "python3 -m pytest tests/skills/l9_issue_remediation -q", ".pre-commit-config.yaml", "python3 skills/l9-issue-remediation/scripts/converge_run.py", "python3 skills/l9-issue-remediation/scripts/cluster_rank.py", "PR_REMEDIATE=0 make pr"]
  network:
    mode: "named_services_only"
  secrets:
    access: "runtime_injected_only"
    redaction_required: true
  autonomous_merge: false
side_effects_and_idempotency:
  - todo_id: "T1"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T2"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T3"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T4"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T5"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T6"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T7"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T8"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T9"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T10"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T11"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T12"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T13"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T14"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T15"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T16"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
  - todo_id: "T17"
    side_effects: "filesystem_mutation"
    idempotency: "safe_with_dedupe"
    retry: "retry_once"
rollback_contract_ref: "rollback.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1"
dependency_topology_ref: "dag.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1"
validation_evidence_refs: ["E-V1", "E-V2", "E-V3", "E-V4", "E-V5", "E-V6"]
stress_and_disconfirm:
  disconfirming_cases: ["Can a policy hold still return patch when the agent omits the architecture flag?", "Can a required invariant still be treated as an unfixed exists defect?", "Can one issue with independent defect ids still receive one next action?", "Can a mutation Converge still report complete without checking completeness?", "Can advisory lint notes still enter candidate_findings?", "Can a standing registry still receive a remediator comment?", "Can classification still miss a recorded decision that sits past the first 800 characters?", "Can owning_source_class alone still prove CODEBASE?", "Can a bare blocks phrase still raise severity without verified blocking impact?", "Can a workflow read still classify a source repair as CI_PIPELINE?", "Can memory closeout still record a planned namespace without the write receipt?"]
  assumption_failure_conditions: ["qualification mutates GitHub issues or pull requests", "the repair is mixed into feat/l9-feedback-gateway", "a task-queue-only pull request is opened on another repository", "nightly candidate findings open new GitHub issues or become an automatic patch queue", "architecture approval is taken by the agent without a human letter", "the repair implements the held meta-injector architecture"]
out_of_scope: ["Live issue close, comment, or reopen during this repair", "Workflow edits, branch protection, and org secrets policy", "Merges from the issue skill", "Closing standing registries or nightly trackers", "Opening GitHub issues from nightly candidate findings", "Patching nightly findings from a standing tracker", "Changing ops/graphiti/hydration/redaction.py", "Creating the task-queue file or opening a task-queue-only pull request", "Mixing the change into feat/l9-feedback-gateway", "Implementing architecture changes in l9-meta-injector", "Answering the unanswered architecture letters for #218 and #220", "Editing the dirty workspace /Users/ib-mac/Cursor-Governance"]
convergence_contract_ref: "conv.plan.simple.improve_issue_remediation_from_the_meta_injector_converge_lessons.v1"
execute_via:
  pipeline: cursor-build
  mention_program: "Cursor Build"
  command_ref: PR_STACK=auto make pr
  authority_order:
    - plan_document
    - cursor_build
todos:
  - id: "T1"
    content: "Bump the skill to 1.7.0 and refuse a stale pack whose SKILL.md version does not match this contract. Set metadata.version to 1.7.0 in skills/l9-issue-remediation/SKILL.md and set updated to 2026-12-13. Update the load sentence so Converge uses the pack whose SKILL.md version matches this contract, and until 1.7.0 is on main the command names the execution checkout that contains this pack. Refuse a 1.3.0, 1.5.0, or 1.6.0 copy for this contract. Update commands/issues.md so the load sentence names 1.7.0. Update commands/_archived/l9-issue-remediation.md to the same load rule. Update skills/AUTONOMY_MANIFEST.yaml reason text so the routed pack is 1.7.0. Update skills/l9-issue-remediation/agents/meta.yaml short_description only if the 1.7.0 contract changes the displayed capability. Make self_test.py assert version: 1.7.0. Add a load-path check that fails when the loaded SKILL.md version is not 1.7.0. Keep the attached Claude copy and the home projection out of the live contract until projection regenerates them in T14."
    status: "pending"
  - id: "T2"
    content: "Persist the full redacted issue body and classify, extract candidates, and detect architecture evidence from that body. In issue_ingest.py _normalize, keep body_excerpt as body[:800] for display, and add body_redacted holding the full redact_secrets result. Classification, candidate extraction, standing-surface detection, severity raise, architecture-hold detection, and finding-unit split read body_redacted when present, then body, then body_excerpt. Preserve hexadecimal revisions through secret_redact.redact_secrets. On the saved #218 body of 1023 characters, the Scope section and the sentence that records Master CTO decision M-ANS-MEM-02, leave the entity held, and make no change in the current Topology lane, sit past character 800 and become visible to classification. On the saved #220 body of 1355 characters, the M-1, M-2, and M-3 table rows past the excerpt remain available to the finding-unit split. On the saved #219 body of 65470 characters, candidate extraction reads the full redacted body. Do not store an unredacted body. Do not change ops/graphiti/hydration/redaction.py."
    status: "pending"
  - id: "T3"
    content: "Bind verification records to the inspected tip SHA, observed facts, and existing inspected paths, and reject an agent-supplied source class as proof. Add bind_verification in ownership.py and call it from apply_verification and from converge_run.py before classify_after_verification. A usable verification record names the issue, carries tip_sha or default_branch_sha equal to the inspected default-branch tip, carries a nonempty observed object of facts read from the inspected paths, and lists inspected_paths that exist at that tip. Refuse a record that omits the tip, omits observed facts, names a missing path, or names a path that does not exist. owning_source_class alone does not prove CODEBASE. The saved #185 and #186 records inspect src/repository_model.ts with owning_source_class source and verdict unresolved; those paths are not evidence for the standing registry body, so the bound record does not reclassify a standing surface as CODEBASE. The saved #218 record inspects src/repository_model.ts and src/extractors/codeowners.ts. The saved #220 record inspects src/extractors/structured.ts and src/mutation_policy.ts. The saved #219 record inspects src/archive_execution.ts and src/archives.ts. Keep the current verdict set: exists, already-fixed, unresolved, duplicate, superseded, not-reproducible, and does-not-exist. An unbound record stays unverified and does not authorize patch, close, or architecture hold derivation."
    status: "pending"
  - id: "T4"
    content: "Derive architecture holds and contract_holds from verified policy, invariant, decision, and make-no-change evidence, and write architecture_reason. Do not treat an agent-supplied architecture true flag as the hold gate. After a bound verification, derive_holds reads the full redacted body, comments, and observed facts. An architecture hold is present when verified evidence cites a policy, invariant, recorded decision, or make-no-change instruction that leaves the entity held or forbids the current repair. Write architecture_reason with the cited identifier and the inspected paths. For saved #218, derive the hold from invariant owner_ids_are_never_promoted, from CODEOWNERS remaining declared evidence under ADR-082, and from M-ANS-MEM-02 leave the entity held and make no change in the current Topology lane. Return ask_human for that architecture hold and do not return patch. A contract hold is present when exists describes required contract behavior rather than an unfixed defect. Write contract_holds with the cited decision or invariant. For saved #220 unit M-1, DEC-RC-093 skips [project.optional-dependencies] in src/extractors/structured.ts, so that unit returns leave_contract when the skip is the required contract behavior. For saved #220 unit M-2, src/mutation_policy.ts hard-skips .l9/, so that unit returns leave_contract when the skip is the required contract behavior. Unit M-3 stays a separate finding unit and receives its own hold or defect verdict from its own evidence. An agent architecture flag may confirm a derived hold and cannot create one. Architecture approval stays human. Do not implement the held architecture."
    status: "pending"
  - id: "T5"
    content: "Split an issue that names independent defects into finding units, each with its own verdict, ownership, and next action. Add split_finding_units in converge_run.py and call it after bound verification and before next_action. Split only when the body names independent defect ids or table rows with distinct evidence. Saved #220 names M-1, M-2, and M-3 in one table, each with its own defect, evidence, and blocked questions, so the split yields three units. M-1 evidence is Intelligence pyproject.toml optional-dependencies versus the package.dependency claims. M-2 evidence is .l9/bindings.yaml carrying zero claims. M-3 evidence is the open T-5 D1, D2, and D3 predicate inventory. Each unit carries unit_id, parent issue id, verdict, ownership, architecture_reason or contract_holds when derived, and next_action. Do not split one defect that uses several labels. The parent issue stays open until every unit is resolved, held, or left as a contract hold. Cluster membership stays on the parent issue id. The cluster next_action prefers patch, then ask_human, then leave_contract, then the remaining drained actions, so one held unit does not hide an automatable sibling unit."
    status: "pending"
  - id: "T6"
    content: "Mark architecture and contract holds non-automatable, and treat ask_human, leave_standing, leave_ci, and leave_contract as drained. In cluster_rank.py _cluster_ownership, a member with a derived architecture hold or a nonempty contract_holds sets automatable false even when ownership is CODEBASE. The saved run left #218 and #220 as CODEBASE with automatable true after next_action became ask_human; after this repair those clusters are non-automatable. In converge_action.py next_action, return ask_human when a derived architecture hold is present, return leave_contract when contract_holds is nonempty and no architecture hold requires a human letter, return leave_standing for a standing surface, and return leave_ci for CI_PIPELINE. In converge_complete, treat ask_human, leave_standing, leave_ci, and leave_contract as drained for that cluster or unit. A held cluster does not become INCOMPLETE_CONVERGE merely because it was not patched. An automatable patch unit remains subject to the completeness check in T7. Standing surfaces #185, #186, and #219 stay non-automatable and stay open."
    status: "pending"
  - id: "T7"
    content: "Require completeness on a mutation Converge unless dry-run is explicit, and mark an unpatched automatable patch incomplete. In converge_run.py main, stop treating a plan without --apply or --require-complete as a dry run. Set dry_run true only when --dry-run is present or intent is diagnose. A mutation Converge without explicit dry-run calls converge_complete with dry_run false. The saved meta-injector run reported completeness REPORT_ALLOWED and complete true with mutated false; a later mutation Converge of the same shape checks completeness. An automatable exists unit whose next_action is patch and whose recorded actions contain no close, commit, or landed PR returns INCOMPLETE_CONVERGE with exit code 2. An automatable already-fixed unit whose next_action is close and that was not closed also returns INCOMPLETE_CONVERGE. Explicit --dry-run still returns REPORT_ALLOWED. Diagnose still returns REPORT_ALLOWED. --apply still closes only when next_action is close and evidence plus confirmation were supplied, and --apply still does not patch. After --apply, recompute completeness with dry_run false."
    status: "pending"
  - id: "T8"
    content: "Record only counted nightly findings, exclude advisory lint notes, and keep credential-like candidates without secret values. In ownership.py candidate_findings, keep a finding only when the nightly tracker names it as counted. Omit a rule whose name starts with lint/. Omit advisory tool rows that the tracker reports and never counts, including biome advisory notes. The saved #219 body produced 409 candidate findings, of which 327 were advisory lint/ notes and 82 were counted-like findings; after this repair the candidate list keeps the counted findings and omits the 327 lint/ notes. Keep CodeQL rules such as js/insecure-temporary-file when they are counted. Keep credential-like candidates, including generic-api-key, l9-private-key-header, and l9-postgres-url-password, as rule, path, and alert_id only. Do not copy a secret value, token, or credential string into the candidate record. The tracker stays standing, stays open, and stays non-automatable. Do not open GitHub issues from candidate findings and do not patch from the standing tracker."
    status: "pending"
  - id: "T9"
    content: "Raise severity from verified blocking impact and rank ask_human and patch clusters ahead of standing surfaces. In raise_verified_severity, raise a low severity only when bound verification observed facts show blocking impact, such as a held publication, a blocked witness answer confirmed by inspection, or a blocked activation. Do not raise severity from the table header Questions it blocks alone. The saved #220 row became high because the body contains blocks; after this repair that phrase without verified blocking impact leaves the prior severity, and verified blocked witness impact raises it. The saved #218 row stayed low; a verified held publication raises it. Standing surfaces stay at their current severity. In cluster_rank.py cluster_issues, rank critical severity and credential exposure first, then ask_human and patch clusters, then other non-standing clusters, then standing surfaces. A standing registry or nightly tracker does not rank ahead of a held defect or an automatable patch. Keep stable cluster ids."
    status: "pending"
  - id: "T10"
    content: "Treat a workflow path as location evidence unless the repair itself must edit workflow files. Keep _requires_ci_edit true only when verification sets repair_requires_workflow_edit or repair_requires_ci_edit, or when repair_target names .github/workflows or a CI edit phrase such as branch protection, required check, action pin, runner, permissions, or secrets wiring. A body or inspected path that mentions .github/workflows, a workflow run invocation, or GitHub Actions stays location evidence. Saved #220 unit M-3 names workflow run invocation claims; that mention does not classify the unit as CI_PIPELINE unless the repair must edit workflow files. A repair that only reads workflow files stays CODEBASE when the defect is in source, tests, pins, or scripts. A repair that must edit .github/workflows stays CI_PIPELINE and non-automatable. Never edit .github/workflows during this repair or during a later Converge."
    status: "pending"
  - id: "T11"
    content: "Record the observation owner when a body names another repository plan, report, or rule without a linked issue id. In issue_ingest.py, extract Quantum-L9 repository names that appear as owner/repo, as a repository slug in a plan, report, or rule citation, or as a GitHub blob URL, and store them on observation_owners. Do not fetch a missing issue for an observation owner. Keep linked_issues limited to owner/repo#number and GitHub issue URLs. Keep unresolved_refs for shorthand such as CG#1716, CEG#742, Cursor-Governance#1848, CG#1855, and CG#1623 on saved #185. Saved #218 names l9-constellation-topology in the Topology v4.1.1 publication plan, so that repository is an observation owner. Saved #220 names the L3-CI-CONST REPORT in l9-constellation-topology, so that repository is an observation owner. In cluster_rank.py, copy observation_owners onto the cluster and do not union issues merely because they share an observation owner. Update references/cross-repo-routing.md so observation owners are recorded and are not treated as mutation owners unless the existing ownership evidence also names that repository as the defect owner."
    status: "pending"
  - id: "T12"
    content: "Skip comments on leave-standing surfaces, keep comments for classified held closed or patched issues, and allow a structured evidence block. Update breadcrumb law so a leave_standing issue is reported and is not commented unless this run closed it. The saved run commented on #185, #186, and #219; after this repair those standing surfaces receive no remediator comment. Keep comments for classified, held, closed, or patched issues, including architecture holds and contract holds. In post_issue_comment.py, accept an optional --evidence-json object with tip_sha, inspected_paths, observed, architecture_reason, contract_holds, and citations. Render that object as a structured evidence block in the comment. Redact secret values before posting. Keep the existing --evidence string. Keep idempotent duplicate detection. Allow the punctuation required by paths, SHAs, and citations, and continue to refuse control characters, angle brackets, and bare mentions. A retry does not post a second identical breadcrumb. Update references/unblock-breadcrumb.md to the standing-surface skip and the structured evidence block. Do not post live comments during this repair."
    status: "pending"
  - id: "T13"
    content: "Require the memory write receipt at closeout and record namespace_used from that receipt. In converge_run.py memory_breadcrumb, emit the planned namespace and mark namespace_used as pending until the write receipt exists. Closeout names l9-memory write as the shell form of the agent lane, and names memory.write_agent as the MCP form. Require the write receipt before recording closeout as written. Copy namespace_used from the receipt namespace, not from the planned namespace. The saved run recorded namespace_used cursor-governance from the planned session namespace; after this repair the recorded namespace is the receipt namespace. When the write is authorized for the owning repository, the receipt namespace is that owning repository. Otherwise the receipt namespace is the session namespace. A failed memory write is reported, still allows issue comments, and does not rewrite a verified resolution as unresolved. A missing receipt leaves memory closeout unwritten and reports the missing receipt. Update references/unblock-breadcrumb.md to require the receipt. Do not write provider memory directly."
    status: "pending"
  - id: "T14"
    content: "Update skill references, registries, Claude projection, and the additive AGENTS.md fragment. Update references/issue-verify.md, references/ownership-boundary.md, references/human-blocker-mcq.md, references/finding-classifier.md, references/convergence-loop.md, references/validation-checklist.md, references/diagnose-workflow.md, references/fix-engine.md, references/cross-repo-routing.md, and references/unblock-breadcrumb.md so they describe full-body classification, bound verification, derived architecture holds, contract holds, finding units, non-automatable holds, mutation completeness, counted nightly candidates, standing-surface comment skip, structured evidence, observation owners, workflow-read classification, verified severity, and memory write receipts. Keep recommended A first in human-blocker-mcq.md. Append a named AGENTS.md fragment for the 1.7.0 meta-injector lesson repairs and leave historical paragraphs unchanged. Regenerate ops/generated/skill-registry.json and environment/agents/adapters/claude-code/generated/skill-registry.json. Refresh the Claude projection and re-attest environment/agents/adapters/claude-code/baseline/claude-projection-baseline.json when the projection changes. The projected Claude SKILL.md version is 1.7.0. Probe whether that destination resolves under the execution worktree or the user skill directory, and fail the wiring check if the projected version is not 1.7.0."
    status: "pending"
  - id: "T15"
    content: "Add behavioral tests for every lesson repair, then run tests and lint. Extend skills/l9-issue-remediation/scripts/self_test.py and tests/skills/l9_issue_remediation/test_issue_remediation_behavior.py. Cover stale-pack refusal for a version other than 1.7.0. Cover full redacted body persistence and classification of the #218 Scope decision past character 800. Cover refusal of a verification record that lacks tip SHA, observed facts, or existing inspected paths, and cover owning_source_class alone failing to prove CODEBASE. Cover derived architecture hold for #218 without an agent architecture flag, and derived contract hold for required skip behavior. Cover finding units M-1, M-2, and M-3 on one issue. Cover automatable false for architecture and contract holds, and drained completeness for ask_human, leave_standing, leave_ci, and leave_contract. Cover mutation completeness without explicit dry-run, and INCOMPLETE_CONVERGE for an unpatched automatable patch. Cover omission of lint/ advisory notes, retention of counted findings, and credential-like candidates without secret values. Cover severity raise from verified blocking impact and standing clusters ranking after ask_human and patch clusters. Cover workflow-read staying CODEBASE and workflow-edit staying CI_PIPELINE. Cover observation owners without a linked issue id, and unresolved shorthand remaining unfetched. Cover skipped comments on leave-standing surfaces and a structured evidence block. Cover memory closeout requiring the write receipt and recording namespace_used from that receipt. Run python3 skills/l9-issue-remediation/scripts/self_test.py and python3 -m pytest tests/skills/l9_issue_remediation -q. Run changed-file hooks and locked ruff from .pre-commit-config.yaml. Format Python with ruff."
    status: "pending"
  - id: "T16"
    content: "Qualify saved l9-meta-injector evidence and saved l9-repo-template evidence through the runner without mutating GitHub. If the saved meta-injector artifacts under .l9/issue-converge-meta-injector are gitignored, copy issues, verification, and issue bodies into tests/skills/l9_issue_remediation fixtures before qualification. Run converge_run.py on the saved meta-injector issues and verification with explicit dry-run so qualification stays read-only. Expect #218 to hold as ask_human without an agent architecture flag, with architecture_reason citing the held-entity decision, and with automatable false. Expect #220 to split into M-1, M-2, and M-3, with contract holds returning leave_contract where the skip is required contract behavior, and with automatable false for held units. Expect #185, #186, and #219 to stay leave_standing, non-automatable, and open. Expect #219 candidates to omit lint/ notes and keep counted findings. Expect standing surfaces to receive no comment plan. Expect no GitHub mutation. Then qualify saved l9-repo-template evidence through cluster_rank.py and expect #82, #83, and #305 to stay in separate clusters, with standing surfaces non-automatable. Record the qualification output beside the fixtures or under the worktree qualification directory. Do not close, comment, or reopen live issues."
    status: "pending"
  - id: "T17"
    content: "Scoped-commit authored paths, authorize L4 release, publish against the PR 2088 branch, and show the opened PR URL. Stage only the authored repair paths and the plan artifacts with pathspecs. Commit on agent/cursor/issue-remediation-lessons. Run l4_local.py authorize-release after the commit. Publish with PR_BASE=origin/agent/cursor/issue-remediation-lessons PR_REMEDIATE=0 make pr. Set L9_TASK_BASE_AUTHORIZED only if the gate requires an authorized non-main base. Do not use raw git push, gh pr create, make push, or MCP pull-request creation. Do not merge. Do not mix the change into feat/l9-feedback-gateway. The finish report shows the opened PR URL. Without that URL the Build is incomplete."
    status: "pending"
```

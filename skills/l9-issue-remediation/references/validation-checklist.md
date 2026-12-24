<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: validation_checklist
tags: [issues, validation, done-when]
owner: igor_beylin
status: active
version: 1.3.0
updated: 2026-12-24
/L9_META -->

# Validation Checklist

## Pack structure

- [ ] `SKILL.md` frontmatter: name, description, audit fields under `metadata:`, `disable-model-invocation: true`
- [ ] Loaded `SKILL.md` version equals `CONTRACT_VERSION`; a stale pack is refused
- [ ] Verification records bind tip SHA, observed facts, and existing paths
- [ ] Architecture holds and contract holds are derived from evidence
- [ ] Independent defects split into finding units
- [ ] Mutation Converge checks completeness unless dry-run is explicit
- [ ] `agents/meta.yaml` present; no `agents/openai.yaml`
- [ ] Every `references/` file linked from `SKILL.md`
- [ ] Every `scripts/` file named in SKILL.md or linked refs
- [ ] Zero stub / TBD / unfinished sections

## Diagnose (auditor)

- [ ] `fleet_discover.py` returns non-archived Quantum-L9 repos and marks a full page incomplete until a short or empty following page
- [ ] `issue_ingest.py` produces secret-free JSON, pages to completeness, and fetches redacted comments
- [ ] Verdict emitted only after ingest + live `gh issue view` verify
- [ ] Already-resolved / phantom close allowed only when corrected evidence rules pass
- [ ] Diagnose refuses a weak close
- [ ] No commit / push / fix
- [ ] Never chains `/l9-pr-remediation`
- [ ] Partial inventory is not reported as CLEAN

## Converge (remediator)

- [ ] `max_clusters_per_invoke: all` — leverage-ranked queue, not sticky ≤ 1
- [ ] `verify_before_trust: true` — recreate live issue; close verified resolved defects; remediate only if `exists`
- [ ] Do not stop between issues; a HUMAN/ARCHITECTURE/EXTERNAL issue is BLOCKED with blocker, owner and unblocking action, and nothing waits
- [ ] Every counted tracker finding has its own row; a bot-managed issue is never closed by hand
- [ ] A workflow defect is handed off with an ACCEPTED receipt, not a comment
- [ ] After a merge `post_merge.py` settles each issue the run recorded for that pull request
- [ ] Inputs come from `--template` and match `schemas/`; friction is recorded when it happens
- [ ] Ownership classified after verification before edit; HUMAN / EXTERNAL / standing registries / nightly trackers / true CI_PIPELINE stay non-automatable
- [ ] After verification, an unlabeled source, test, pin, or script defect becomes CODEBASE when the repair does not edit workflows
- [ ] Linked Quantum-L9 issues are fetched before clustering
- [ ] Linked issues cluster only when they share one defect
- [ ] Already-fixed confirmation includes observed facts and satisfied done criteria when a hold condition is named
- [ ] An unclosed already-fixed issue is incomplete
- [ ] Standing leftovers are reported as standing
- [ ] Git revisions survive issue-skill redaction
- [ ] Converge takes close or patch after verification; a report-only mutation run with automatable `exists` issues is incomplete
- [ ] CROSS_REPO fixed at obvious owner only when the shared cause is a codebase defect
- [ ] Cycles ≤ 3 per cluster; land on matching open PR by exact issue identity, else `origin/main`
- [ ] No workflow/CI infra edits; no merge; no force-push
- [ ] `/l9-pr-remediation` may start for PRs this run created; leftovers stay reported
- [ ] Verified resolved issues are CLOSED only with issue-bound revision evidence
- [ ] Memory breadcrumb through `ops.memory`; issue comments include evidence and retry idempotently
- [ ] `TODO.md` updated only when pre-existing; a failed update is reported

## Wiring

- [ ] `l9-wire-into-repo` PASS
- [ ] `AUTONOMY_MANIFEST.yaml` `explicit_only` row present
- [ ] `/issues` remediator Converge-by-default; `/issues diagnose` auditor
- [ ] `/l9-issue-remediation` slash exists and matches Converge
- [ ] `scripts/self_test.py` PASS

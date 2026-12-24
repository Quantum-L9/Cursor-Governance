<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: ownership_boundary
tags: [issues, ownership, codebase, cross-repo]
owner: igor_beylin
status: active
version: 1.3.0
updated: 2026-12-24
/L9_META -->

# Ownership Boundary

Classify before any edit. Resolve ownership before automation. This skill
repairs **codebase** defects at the **obvious owning repo** only.

Unknown, HUMAN, EXTERNAL, and CI_PIPELINE are not automatable. Missing
ownership stays UNKNOWN and is not edited until verification classifies it.

After the live check, call `classify_after_verification` and write the
result onto the issue row before clustering. A defect in source, tests,
pins, or scripts whose fix does not require a workflow edit becomes
CODEBASE, including an unlabeled issue that names `scripts/`, `tests/`,
`src/`, a pin file, or a package manifest. A workflow path in the body is
location evidence unless the repair itself must edit `.github/workflows/**`.
Standing surfaces stay non-automatable: label `l9-cto-registry`, title
`L9 CTO lane registry`, title `Nightly findings (Core central scan)`, and a
body that begins with `<!-- l9-nightly-findings -->`. A defect that only
mentions a tracker is not one. The scripts mark them at ingest from
the row itself; do not write a verification record for one. A nightly tracker
stays standing. Each finding it counts gets its own row in the run receipt and
is verified and routed like an issue; until then it reads `UNVERIFIED` and
keeps the run incomplete.
Advisory findings are not counted. The runner does not
close the tracker and does not open new GitHub issues.

An issue whose body has the line
`<!-- l9-remediation-item/v1 kind=run|security key={sha256} -->` and whose creator
is its publisher (`l9-nightly-dispatch[bot]`, or `github-actions[bot]` in
l9-deploy) is bot-managed. Only the body counts, never a comment.
Fix its cause when that is CODEBASE. Its pull request carries `Refs`, not
`Fixes`, and nobody closes it by hand.

A workflow path in the body, a workflow `run:` invocation, or a GitHub
Actions mention stays location evidence unless the repair itself must edit
`.github/workflows/**`. A repair that only reads workflow files stays
CODEBASE when the defect is in source, tests, pins, or scripts. A repair
that must edit workflow files stays CI_PIPELINE and non-automatable.

After bound verification, derive architecture holds and `contract_holds`
from policy, invariant, recorded decision, and make-no-change evidence.
Write `architecture_reason` with the cited identifier and the inspected
paths. An agent architecture flag may confirm a derived hold and cannot
create one. An architecture hold returns `ask_human`. A contract hold
returns `leave_contract` when no architecture hold requires a human letter.
Architecture and contract holds are non-automatable. Architecture approval
stays human.

## CODEBASE

Defect in source, tests, fixtures, package dependencies, or normal runtime
artifacts in a single repo that owns the behavior.

**Action:** fix in that repo; local verify; one commit/push per cycle.

## CROSS_REPO

Same root cause spans multiple Quantum-L9 repos (shared package drift, duplicate
contracts, consumer vs SSOT mismatch). Example: SEO-Bot#5 llm-router divergence.

CROSS_REPO is automatable only when the shared cause is a codebase defect.
Any unknown or non-codebase member keeps the cluster out of the mutation queue.
Linked HUMAN and EXTERNAL issues across repositories stay non-automatable.

**Action:** pick owner via [cross-repo-routing.md](cross-repo-routing.md). Fix
once at the owner. Breadcrumb **all** linked issues. Do not patch every consumer
ad hoc.

## CI_PIPELINE

Repair would change CI orchestration, infra, or enforcement.

Read-only surfaces (never edit here): `.github/workflows/**`, action pins,
runners, permissions, secrets wiring, branch protection, required checks.

**Action:** no workflow edits here. A label or a workflow path in the text is a
hint, so an unverified issue still has to be verified. A verified defect in
`.github/workflows/**` or `.github/actions/**` is handed to `l9-pr-remediation`
([handoff-to-pr-remediation.md](handoff-to-pr-remediation.md)), which may patch
those files (CANONICAL_LAW §6.2.24). Branch protection, rulesets, required-check
settings and secrets are BLOCKED with an owner.

## HUMAN

Needs product, architecture, legal, or security-exception judgment (e.g. where
PostHog credentials should live).

**Action:** record the blocker, owner and unblocking action; breadcrumb; leave
issue open; continue other issues; do not fake-close.

Mixed HUMAN plus CODEBASE stays HUMAN and is not automatable.

## EXTERNAL

Third-party outage, missing org secret provisioning, upstream package registry
auth the agent cannot create (e.g. `NODE_AUTH_TOKEN` grant).

**Action:** document sourcing guidance without inventing secret values; breadcrumb.

## FALSE_POSITIVE

Current evidence disproves the issue on current main.

FALSE_POSITIVE may be automated only after disproof evidence.

**Action:** comment with evidence. Close-now law (SKILL.md + issue-verify.md)
wins when verify emits verified `already-fixed` / `duplicate` / `superseded`
or a disproved defect: close in this turn via `close_resolved_issue.py`
with `--reason` and issue-bound evidence. User confirm is required only when
ownership is FALSE_POSITIVE and verify cannot emit one of those reasons.

## UNKNOWN

Ownership could not be resolved from labels, title, body, comments, or paths.

**Action:** after verification, classify from the owning source. If the
source shows a codebase defect, set CODEBASE and edit. If it cannot be
edited, keep UNKNOWN, record `cannot_edit_reason`, and keep the cluster
out of the mutation queue. Standing registries and nightly trackers stay
UNKNOWN and non-automatable.

## Decision Test

1. Fixable by changing normal source/tests/fixtures/deps?
2. Is there a clearer shared owner than the issue’s repo?
3. Would the fix touch CI_PIPELINE surfaces?
4. Is it HUMAN/EXTERNAL/UNKNOWN?

Edit only when (1) yes, (3) no, and (4) no. Unknown ownership → do not edit.

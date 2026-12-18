<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: ownership_boundary
tags: [pr, ownership, codebase, ci-pipeline, edit-axis]
owner: igor_beylin
status: active
version: 3.5.0
updated: 2026-09-07
/L9_META -->

# Ownership Boundary

Classify before any edit. This skill repairs **codebase and pipeline** defects on the PR that carries them (CANONICAL_LAW §6.2.24, ADR-0060). It never patches the secret plane or review ownership.

**This file is the edit axis and nothing else.** Path prefixes are `scripts/protocol.py` `edit_axis` (CODEBASE vs CI_PIPELINE), and `protocol.may_patch` answers the one question ownership asks: may I patch this file? `may_patch` is false only for the secret plane (`ops/secrets/**`, `.env*`, `*.pem`, `*.key`) and `CODEOWNERS`. HUMAN / FALSE_POSITIVE / ENVIRONMENT-from-error stay judgment here. Ownership never decides what happens to the pull request. That
verdict — `merge` / `fix` / `wait` / `leftover` — comes from
`ops/autonomy/pr_board.py`, which reads required-check identity and conflicted
paths. Reading these classes as PR outcomes is
what parked six mergeable PRs on 2026-08-30.

## CODEBASE

Defect in source, tests, fixtures, package dependencies, or normal runtime artifacts.

Examples: type errors, implementation bugs, stale fixtures, missing imports, lint/format violations in source, dependency bumps that do not change CI policy, build failures caused by repo code.

## CI_PIPELINE

The defect is in a workflow, an action or other CI code in the repository: `.github/workflows/**`, `.github/actions/**`, reusable workflows, action pins, CI-only scripts, rendered CI files (a canary re-render, a pin mirror). In a repository like l9-ci-core these files are the product.

**Action:** fix it, on the PR that carries it, like any other file (CANONICAL_LAW §6.2.24). The fix repairs the defect; it never weakens the check: no `continue-on-error`, no skip condition, no disabled job, no lowered threshold, no removed test. Regenerate a rendered file with its own tool (`tools/promotion_canary.py render`, `tools/render_sdk_pins.py`), never by hand.

Still out of reach, because they are not files in the repository or are the secret plane: branch protection and rulesets, required-check names in repository settings, secrets and their provisioning, OIDC and environments, third-party outages. A failing **required** check that only such a change can fix is declared (`pr_board.py --unfixable-check "{name}"`), its thread replied `acknowledged` with the evidence and resolved, and the issue handed to `l9-issue-remediation` ([issue-handoff.md](issue-handoff.md)). If the check is not in the required set, it never blocked merge.

## ENVIRONMENT

Interpreter, arch, ABI, or venv failure (cryptography native-ext import, Rosetta miniconda on arm64, broken SSOT `.venv`). Not a source defect.

**Action:** run the venv preflight once ([run-contract.md](run-contract.md)). Export `UV_PYTHON` to uv-managed **native** CPython. Do not use `uv python find --system` (conda `base` wins). Do not edit source. Do not unpin lock pins. Do not symlink a failing SSOT venv. Do not edit the Makefile from this skill. If it is still broken after that one preflight, open the issue handoff ([issue-handoff.md](issue-handoff.md)). Continue every independent codebase cluster.

## HUMAN

Needs product, architecture, legal, or security-exception judgment.

**Action: decide it** (CANONICAL_LAW §6.2.24, operator decision 2026-12-18). Choose the narrowest option consistent with repository law and the PR's stated intent: withdrawing or relabelling what nothing runs beats expanding policy; following an existing law section beats amending it. Implement the decision on the PR in the same cycle, reply `decided` naming the decision and the law or evidence it follows (ledger field `decision`), and resolve the thread. Do not open an issue, do not ask the human, do not leave `isResolved: false`. The decision stays reversible: the reply says what the alternative was, so a reviewer can choose it instead.

## Code-review agents

Validated `github-code-quality[bot]` / Copilot findings that are real source defects are **CODEBASE**. They are review comments, not a separate scanner class and not skippable chatter. See [code-review-agents.md](code-review-agents.md).

## FALSE_POSITIVE

Current evidence disproves the signal on the evaluated head.

**Action:** reply with evidence; resolve when appropriate. Code-review agent false positives still require a Disagreed reply — do not drop the thread.

## Decision Test

1. Is the root cause in a file of this repository (source, tests, fixtures, deps, workflows, actions, rendered CI files)?
2. Is that file outside the secret plane and `CODEOWNERS` (`protocol.may_patch`)?
3. Does the fix repair the defect rather than skip, suppress or weaken the check?
4. Is the failure instead in credentials, settings, rulesets or a third party?

Edit when (1), (2) and (3) are yes. (4) yes → declare it and hand it off (CI_PIPELINE above). Unknown root cause → diagnose further; do not edit on a guess.

## Mixed Jobs

Split one failed job into multiple root causes and repair every one that is a file of this repository, workflow pieces included. Never modify CI to expose or bypass a code failure.

---
name: l9-pr-remediation
description: diagnose or converge github prs — read audit findings from the pr's comments, fix every defect in place on its PR via make pr without waiting for ci and never duplicate a ci run, reply to and resolve every thread as the only github output, then merge each ready PR stack-safe under human authorization bound to its exact head (a typed /l9-pr-remediation is that authorization), else MERGE_PENDING; or stop at merge-ready with no merge. use when /l9-pr-remediation, fix, babysit, or merge failing prs.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, pr, ci, code-review, github-code-quality, copilot, diagnose, sonarcloud, codeql, debt, remediation, concurrent, subagents, github, makefile]
  owner: igor_beylin
  status: active
  version: 6.3.0
  updated: 2026-12-24
  tier: exemplary
---

# PR Remediation

Use this file only as the host bootloader. It keeps what every run needs: purpose, intent, the deterministic owners and the merge rule. Everything else is loaded from `runtime/MANIFEST.yaml` when its condition holds.

## Purpose

One pack, two intents: **Diagnose** (read-only readiness) or **Converge** (behind → caught up, failing → green → merged), with a **Converge (no merge)** mode that stops at merge-ready. Straight line, no campaign, no Program Execution, no packaging theater.

| Intent | Mutates | Triggers | Behavior |
|--------|---------|----------|----------|
| **Diagnose** | no | review / readiness / blockers / `/pr` / “ready to merge?” | Read each PR's audit state from its comments; fetch PR+reviews+CI; overlap advisory; slim verdict; **never** commit/push/merge |
| **Converge** | yes | `/l9-pr-remediation` / fix / remediate / babysit / merge failing PRs | Fleet plan → catch-up (`catch_up.py`, parent before child) → audit-eligible then independent remediations in parallel, fixing without waiting for CI → thread replies the moment each lane's push lands → oldest-safe merge trains through the one merge command |
| **Converge (no merge)** | yes, never merges | "do not merge" / "no merge" / `--no-merge` with a Converge trigger | Same run with `pr_fleet.py plan --no-merge` (`merge_disabled: true`): catch-up and remediation run, every merge lane is skipped; end state is every open PR merge-ready |

### Intent precedence (hard)

1. If `/l9-pr-remediation` or mutate language is present (`fix`, `remediate`, `babysit`, `push`, `merge` failing PRs, autonomy packet) → **Converge**; with "do not merge", "no merge" or `--no-merge` as well → **Converge (no merge)**.
2. Else if review/readiness/blockers/`/pr` → **Diagnose** only.
3. Ambiguous mixed ask without mutate verbs → **Diagnose**; ask one question before Converge.

## Merge rule (one rule, every mode)

Every merge or enqueue is `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {live} --run`, nothing else, in any mode.

- "Any mode" is every value of `ops/config/merge-authority.json` and every base: on a base whose rules carry a merge queue that same command enqueues the PR, and its batch forms are the same executor.
- **More than one ready PR is one call per base**, never one by one (CANONICAL_LAW §6.2.20 item 3): a base with a merge queue takes `--train {n} ...`, a base **without** one takes `--batch {n}@{head} ...`. `pr_fleet.py plan` prints it as `merge_commands`. `--batch` merges exact heads in order through `--run`, changes no branch, runs no test and starts no CI run; what it leaves out is reported with the reason.
- Never `gh pr merge`, never a hand-built REST or GraphQL merge or auto-merge call, never an MCP merge tool, never `--admin`, never force-push or hard reset. GitHub's required checks and thread resolution still apply.
- Merge each ready PR (`pr_board.py` says `merge`) oldest-first, parents before children.
- Except a PR whose merge starts a release: it brings a new version, or what a version on the default branch still lacks to be released. Invoking this skill is not enough for that merge (CANONICAL_LAW §6.2.25 item 9). Leave it open, report it, and use `l9-release-publication` when the operator asks for the release.
- Read `ops/config/merge-authority.json` once. `"enforcement": "disabled"` (the shipped default, CANONICAL_LAW §6.2.16): merge authorization is **not checked** on any surface, and any agent (parent or merge worker) may run the command when the operator invokes this skill or asks for merges. `strict`: load the `strict_merge_authority` entry of the manifest before any merge step; its rules are added to this one and change who may cause the command to merge, never the command.

## Deterministic owners (this host)

Prose never recomputes what these helpers compute. Each one is read-only advice or a bounded executor; none of them is a scheduler, a lease store, or a campaign (autonomy doctrine: `environment/contracts/autonomy`).

| Concern | Owner | Never |
|---|---|---|
| Fleet inventory, stack edges, path overlap, merge order, safe waves, assignments, result acceptance | `ops/autonomy/pr_fleet.py` (`plan` / `assign` / `accept` / `model`) | edit, push, merge |
| Board verdict per PR (`merge` / `fix` / `wait` / `leftover`) | `ops/autonomy/pr_board.py` | merge |
| Bounded live wait for one PR (`board=wait`) | `ops/autonomy/pr_watch.py` via `l9-watch` | merge, edit, treat a stale board receipt as live GitHub |
| What CI already proved about a commit: its checks, and Core's nightly full-suite receipt | `ops/autonomy/ci_receipts.py` | re-run a suite or a CI job, read `not_proven` as a pass |
| Catch-up where GitHub requires an up-to-date head, never for a PR that is only behind: update-branch pinned to the live head, parents before children, base into head; skips merge-queue bases and squash-orphan children; receipt `.l9/pr/catch-up.json` | `scripts/catch_up.py` (named by `pr_board.py` on a BEHIND `fix` verdict) | merge a PR, merge a child into its parent, force-push |
| Merge execution and stack safety | `ops/autonomy/stack_safe_merge.py --head-sha {sha} --run` behind `ops/autonomy/merge_gate.py` (rechecks the live head; exit 3 = MERGE_PENDING, not merged; exit 4 = merge call returned but GitHub does not show it merged) | never `--admin`, never a hand-typed `--squash`, never any other merge or enqueue transport |
| Concurrency caps | `pr_fleet.py` `skill_caps` passes through the execution profile | inventing a remediator clamp |
| Subagent roles, result schema, acceptance | `environment/agents/cursor-subagents/` + `environment/agents/results/` (called by `pr_fleet.py accept`) | narrative completion |
| The one remediation commit per PR and cycle, its message, and the publish receipt | `scripts/publish_cycle.py` (`.l9/pr/cycle-{pr}.json`; publish is that receipt's `make pr` command) | a hand-typed `git add` / `commit` / `push`, a second commit in a cycle |
| Thread replies and resolutions, the run's only GitHub output, posted the moment the lane's own push landed | `scripts/reply_threads.py --converge --push-receipt` | per-thread `gh` loops, a summary or ad-hoc PR comment |
| Unified PR ingest (CI + reviews + CRA + scanner snapshots) | `scripts/ingest_signals.py` | reconstructing `gh api` loops |
| Path edit-axis + reviewer class + plan/gate schema | `scripts/protocol.py` | judging HUMAN / FALSE_POSITIVE / disposition from a path |
| Plan gate (every ingested id has a disposition) | `scripts/validate_plan.py` | editing mid-census |
| Gate A–F latch | `scripts/gate_receipt.py` | checklist-only progress |
| Answer to a handoff from `l9-issue-remediation` (its PRs, workflow defects) | `scripts/accept_issue_handoff.py` | starting on a stale head or an unanswered handoff |
| Above-paygrade issue body / create | `scripts/issue_handoff.py` | asking the human to unblock |
| Audit state per PR, from its comments first and an audit file second; the merge hold; one PR bound as its audit lands | `scripts/require_audit.py` + `pr_fleet.py apply-bind [--pr N]` | merge a held PR; hold a PR for being `unaudited`; hold the fleet for one PR; a fleet re-plan to start one PR |
| Is this PR still open at my head (one REST read) | `scripts/pr_live.py check` | test or publish onto a merged, closed, or moved PR |
| Carry a parent fix up its stack | `scripts/stack_propagate.py` | hand-merge layers, or test them in series |
| Subagent hydrate before write | host `subagentStart` → `ops/hooks/graphiti-prefetch.sh` | spawn a mutating Task without prefetch |
| Subagent governed close | host `subagentStop` → `ops/hooks/graphiti-session-end.sh` | skip close / invent a second write path |

## Load contract

1. Read `runtime/MANIFEST.yaml`.
2. Load every artifact in `load_order` (`references/run-contract.md`, `references/ownership-boundary.md`).
3. Load each `optional_load` artifact only when its `when` holds, and not before: `diagnose` for Diagnose; `converge` for Converge, then `converge_step_3` … `converge_step_9` as each hot-path step runs; `merge` when a PR is in `merge_now`; `merge_queue` when that PR's base carries a merge queue; a scanner entry (`sonar`, `codeql`, `semgrep`, `debt`) only on its signal; `strict_merge_authority` only in strict mode.
4. A reference that is not loaded does not bind the run. Reject an unresolved manifest path rather than inventing the missing text.

## Diagnose

Read-only. Read each PR's audit state (`scripts/require_audit.py`; no audit is not STOP), ingest once with `scripts/ingest_signals.py`, then follow the manifest's `diagnose` entry. Never commit, push, edit or merge.

## Converge — Inputs → Actions

The audit comes first, and it lives on the pull request. `scripts/require_audit.py` reads each open PR's review comments first, then any audit file, and gives every PR one state: `findings_open`, `findings_resolved`, `audit_clean`, `unaudited` or `unknown`. Only `findings_open` and `unknown` hold, and only the PRs they name (`hold_merge`); `merge_now` already leaves those out. An open finding is remediated first. No comment and no audit file: fix the CI failure if there is one; if there is none, the PR is `unaudited`, which is reported and never blocks (founder rule, 2026-12-24). Every other signal arrives through `scripts/ingest_signals.py` (CI, reviews, code-review agents, scanners). The laws, the hot path, the defaults and the failure rules are the manifest's `converge` entry; the signal table is in that entry's laws reference.

## Pack validation

Exemplary tier, compiled through the `l9-skill-compiler` pipeline (`parse_source → extract_expertise → compress_expertise → design_skill → validate`); the judgment lives in `expertise_model.yaml` and `skill_intelligence_report.yaml` (manifest entry `intelligence_layer`). Gates per `skills/l9-skill-compiler/references/enforcement-gates.md` (structural, contract, execution, evidence, operator, regression). Record only what ran.

```bash
# pack self_test is stdlib-only (structural + wiring + manifest + merge-only + activation precision). Prefer the locked interpreter.
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-pr-remediation/scripts/self_test.py
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-skill-compiler/scripts/validate_skill_pack.py skills/l9-pr-remediation
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-skill-compiler/scripts/validate_exemplary_skill.py skills/l9-pr-remediation
"${GOV_PY:-$PWD/.venv/bin/python}" -m pytest -q tests/ops/autonomy/test_pr_fleet.py tests/skills/l9_pr_remediation/test_runtime_manifest.py
```

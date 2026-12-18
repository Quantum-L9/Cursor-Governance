---
name: l9-pr-remediation
description: diagnose or converge github prs — bind same-head /l9-pr-audit findings first, publish remediations as stacked PRs via make pr, launch capped concurrent remediations when claims do not overlap, poll, then merge each ready PR stack-safe under human authorization bound to its exact head (a typed /l9-pr-remediation is that authorization for the repo's open PRs), else MERGE_PENDING. use when /l9-pr-remediation, fix, babysit, or merge failing prs.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, pr, ci, code-review, github-code-quality, copilot, diagnose, sonarcloud, codeql, debt, remediation, concurrent, subagents, github, makefile]
  owner: igor_beylin
  status: active
  version: 6.1.0
  updated: 2026-12-18
  tier: exemplary
---

# PR Remediation

Use this file only as the host bootloader. It keeps what every run needs: purpose, intent, the deterministic owners and the merge rule. Everything else is loaded from `runtime/MANIFEST.yaml` when its condition holds.

## Purpose

One pack, two intents: **Diagnose** (read-only readiness) or **Converge** (failing → green → merged). Straight line, no campaign, no Program Execution, no packaging theater.

| Intent | Mutates | Triggers | Behavior |
|--------|---------|----------|----------|
| **Diagnose** | no | review / readiness / blockers / `/pr` / “ready to merge?” | Bind same-head audit when present; fetch PR+reviews+CI; overlap advisory; slim verdict; **never** commit/push/merge |
| **Converge** | yes | `/l9-pr-remediation` / fix / remediate / babysit / merge failing PRs | Fleet plan → audit-eligible then independent remediations in parallel → oldest-safe merge trains through the one merge command |

### Intent precedence (hard)

1. If `/l9-pr-remediation` or mutate language is present (`fix`, `remediate`, `babysit`, `push`, `merge` failing PRs, autonomy packet) → **Converge**.
2. Else if review/readiness/blockers/`/pr` → **Diagnose** only.
3. Ambiguous mixed ask without mutate verbs → **Diagnose**; ask one question before Converge.

## Merge rule (one rule, every mode)

Every merge or enqueue is `"$HOME/.cursor-governance/.venv/bin/python" "$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr {n} --head-sha {live} --run`, nothing else, in any mode.

- "Any mode" is every value of `ops/config/merge-authority.json` and every base: on a base whose rules carry a merge queue that same command enqueues the PR, and its batch forms (`--queue`, `--train`) are the same executor.
- Never `gh pr merge`, never a hand-built REST or GraphQL merge or auto-merge call, never an MCP merge tool, never `--admin`, never force-push or hard reset. GitHub's required checks and thread resolution still apply.
- Merge each ready PR (`pr_board.py` says `merge`) oldest-first, parents before children.
- Read `ops/config/merge-authority.json` once. `"enforcement": "disabled"` (the shipped default, CANONICAL_LAW §6.2.16): merge authorization is **not checked** on any surface, and any agent (parent or merge worker) may run the command when the operator invokes this skill or asks for merges. `strict`: load the `strict_merge_authority` entry of the manifest before any merge step; its rules are added to this one and change who may cause the command to merge, never the command.

## Deterministic owners (this host)

Prose never recomputes what these helpers compute. Each one is read-only advice or a bounded executor; none of them is a scheduler, a lease store, or a campaign (autonomy doctrine: `environment/contracts/autonomy`).

| Concern | Owner | Never |
|---|---|---|
| Fleet inventory, stack edges, path overlap, merge order, safe waves, assignments, result acceptance | `ops/autonomy/pr_fleet.py` (`plan` / `assign` / `accept` / `model`) | edit, push, merge |
| Board verdict per PR (`merge` / `fix` / `wait` / `leftover`) | `ops/autonomy/pr_board.py` | merge |
| Merge execution and stack safety | `ops/autonomy/stack_safe_merge.py --head-sha {sha} --run` behind `ops/autonomy/merge_gate.py` (rechecks the live head; exit 3 = MERGE_PENDING, not merged; exit 4 = merge call returned but GitHub does not show it merged) | never `--admin`, never a hand-typed `--squash`, never any other merge or enqueue transport |
| Concurrency caps | `pr_fleet.py` `skill_caps` passes through the execution profile | inventing a remediator clamp |
| Subagent roles, result schema, acceptance | `environment/agents/cursor-subagents/` + `environment/agents/results/` (called by `pr_fleet.py accept`) | narrative completion |
| The one remediation commit per PR and cycle, its message, and the publish receipt | `scripts/publish_cycle.py` (`.l9/pr/cycle-{pr}.json`; publish is that receipt's `make pr` command) | a hand-typed `git add` / `commit` / `push`, a second commit in a cycle |
| Thread replies, posted only after the one push landed | `scripts/reply_threads.py --push-receipt` | per-thread `gh` loops |
| Unified PR ingest (CI + reviews + CRA + scanner snapshots) | `scripts/ingest_signals.py` | reconstructing `gh api` loops |
| Path edit-axis + reviewer class + plan/gate schema | `scripts/protocol.py` | judging HUMAN / FALSE_POSITIVE / disposition from a path |
| Plan gate (every ingested id has a disposition) | `scripts/validate_plan.py` | editing mid-census |
| Gate A–F latch | `scripts/gate_receipt.py` | checklist-only progress |
| Above-paygrade issue body / create | `scripts/issue_handoff.py` | asking the human to unblock |
| Same-head audit bind / merge hold; one PR bound as its audit lands | `scripts/require_audit.py` + `pr_fleet.py apply-bind [--pr N]` | merge while `hold_merge`; a fleet re-plan to start one PR |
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

Read-only. Bind a same-head `/l9-pr-audit` packet when one exists (`scripts/require_audit.py`; absent or stale is not STOP), ingest once with `scripts/ingest_signals.py`, then follow the manifest's `diagnose` entry. Never commit, push, edit or merge.

## Converge — Inputs → Actions

The audit handoff comes first: `scripts/require_audit.py` sets `hold_merge`, and `hold_merge: true` blocks every merge lane until the same-head `mutation_eligible` units are published. Every other signal arrives through `scripts/ingest_signals.py` (CI, reviews, code-review agents, scanners). The laws, the hot path, the defaults and the failure rules are the manifest's `converge` entry; the signal table is in that entry's laws reference.

## Pack validation

Exemplary tier, compiled through the `l9-skill-compiler` pipeline (`parse_source → extract_expertise → compress_expertise → design_skill → validate`); the judgment lives in `expertise_model.yaml` and `skill_intelligence_report.yaml` (manifest entry `intelligence_layer`). Gates per `skills/l9-skill-compiler/references/enforcement-gates.md` (structural, contract, execution, evidence, operator, regression). Record only what ran.

```bash
# pack self_test is stdlib-only (structural + wiring + manifest + merge-only + activation precision). Prefer the locked interpreter.
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-pr-remediation/scripts/self_test.py
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-skill-compiler/scripts/validate_skill_pack.py skills/l9-pr-remediation
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-skill-compiler/scripts/validate_exemplary_skill.py skills/l9-pr-remediation
"${GOV_PY:-$PWD/.venv/bin/python}" -m pytest -q tests/ops/autonomy/test_pr_fleet.py tests/skills/l9_pr_remediation/test_runtime_manifest.py
```

---
name: l9-issue-remediation
description: remediator for open github issues across all non-archived quantum-l9 repos — verify each issue is real before trusting it, drain clusters until a human architecture blocker, ask a recommended multiple-choice (A first), then resume. close phantoms; land real fixes on a matching or stacked pr. use when the user runs /issues or /l9-issue-remediation, or asks to fix, remediate, unblock, or converge open issues.
disable-model-invocation: true
metadata:
  skill_schema: 1
  layer: control_plane
  role: skill_entrypoint
  tags: [l9, issues, github, diagnose, remediation, cross-repo, unblock, graphiti, fleet]
  owner: igor_beylin
  status: active
  version: 1.8.0
  updated: 2026-12-24
---

# Issue Remediation

## Purpose

Sibling to `l9-pr-remediation` for **GitHub Issues** across the Quantum-L9 fleet.
Two intents: **Diagnose** (auditor) or **Converge** (remediator). No packaging
theater. Converge runs at **max autonomy**: verify every issue, drain all
automatable clusters, do not stop between them. Stop only when a human
(architecture / product / external) is required — then ask a recommended
multiple-choice (**A** first) and resume.

| Intent | Mutates | Triggers | Behavior |
|--------|---------|----------|----------|
| **Diagnose** | already-resolved close only when corrected evidence rules pass | `/issues diagnose` / readiness / “what’s blocking?” | Fleet ingest + rank; report inventory, classification, and close eligibility; close only verified already-fixed, duplicate, superseded, or disproved defects; **never** commit/push/fix; **never** chain `/l9-pr-remediation` |
| **Converge** | yes | `/issues` / `/l9-issue-remediation` / fix / remediate / unblock / babysit | Hot path; land on PRs; **close in the same turn when evidence names the issue and the owning revision contains the fix**; chain remediator for PRs this run created while HUMAN/EXTERNAL/CI_PIPELINE leftovers stay open and reported; **never** `gh pr merge` |

### Intent precedence (hard)

1. `/issues`, `/l9-issue-remediation`, or mutate language (`fix`, `remediate`,
   `unblock`, `babysit`, `push`, autonomy packet) → **Converge**.
2. `diagnose` / readiness / “what’s blocking?” → **Diagnose** only.
3. Ambiguous bare “issues” → **Converge**.

An inspection request must not widen into mutation.

Converge uses the pack whose `SKILL.md` version equals `CONTRACT_VERSION` in
`scripts/ownership.py`. Any other version is a stale pack and the load path
refuses it. A pack that is not on `main` yet is used only from the execution
checkout the command names.

## Host-native Task admission

If this pack is launched as a Cursor Task from the remediator, the Task MUST
carry a managed `subagent_type` (`l9-issue-remediation` or `generalPurpose`)
and, when a recorded assignment exists, the prompt MUST contain
`assignment_id: <id>`. Do not launch a prose-only Task. Do not set
`L9_SURFACE_GUARD=0`. The host-native gate stays fail-closed.

## Fleet law

Default fleet = **all non-archived `Quantum-L9/*` repositories** discovered via `gh`
(`scripts/fleet_discover.py`). Not `ops/graphiti/group_registry.yaml`.
Where the organization listing is refused, as in a cloud session, the script
derives the fleet from issue search: every non-archived repository with an open
issue. `source` in `fleet.json` names the route; do not hand-build a fleet.

User may narrow to `{owner}/{repo}` or `{owner}/{repo}#{n}`.

Inventory pages until a short or empty following page. A count equal to the
requested limit is incomplete. Record per-repo errors and a completeness flag.
A partial inventory cannot be reported as empty, CLEAN, or eligible for
PR-remediation handoff.

## Target

Resolve **issue-clusters**: one primary `{owner}/{repo}#{issue}` plus linked
cross-repo issues that share the same root cause. Default Converge batch =
**all** automatable clusters (`max_clusters_per_invoke: all`), ranked by
`scripts/cluster_rank.py`. Cluster ids are stable hashes of sorted member
issue ids.

## Breadcrumb law (Converge closeout — mandatory)

Before claiming Converge done:

1. **Memory breadcrumb** — write through `ops.memory` / `l9-graphite-memory`
   (`l9-memory write` or `memory.write_agent`). Closeout requires the write
   receipt and records `namespace_used` from that receipt. A missing receipt
   leaves memory closeout unwritten. A failed memory write is reported and
   does not rewrite a verified resolution as unresolved.
2. **Issue comment** — required on classified, held, closed, or patched
   issues in each touched cluster
   ([references/unblock-breadcrumb.md](references/unblock-breadcrumb.md)).
   A `leave_standing` issue is reported and is not commented unless this run
   closed it. Include the evidence reference. A comment may carry a
   structured evidence block with tip SHA, inspected paths, observed facts,
   architecture reason, contract holds, and citations. A retry must not post
   a second identical breadcrumb.
3. **Close-now law** — close verified `already-fixed` / `duplicate` /
   `superseded` / disproved defects in this turn via
   `scripts/close_resolved_issue.py`. Do not close because a fix is only on
   an open PR. For `already-fixed`, a merged PR or default-branch commit
   qualifies when it names that issue, including a parenthetical mention
   such as `(#82)`, and current-code confirmation bound to the current
   default-branch tip shows the defect is gone. Confirmation must include a
   nonempty `observed` object of facts read from the inspected paths. If the
   issue body or comments say the issue stays open until a named condition,
   confirmation must include satisfied `done_criteria`. A live close reads
   each inspected path at the current tip and refuses a missing path. The
   close comment includes the tip, inspected paths, and observed facts.
   `Fixes`, `Closes`, and `Resolves` stay the landing identity for a new fix
   PR. A nonempty string is not proof. Re-read issue state after close.
4. **Root session-reference markdown** (`TODO.md`) — update **only if the file
   already exists** in that repo. Never create it. Update it only in a
   checkout this run already owns. If the file exists and no such checkout is
   part of this run, report `todo_update_deferred`. Do not open a TODO-only
   pull request. A failed or deferred `TODO.md` update is reported and does
   not rewrite a verified resolution as unresolved.

## Diagnose

Load [references/diagnose-workflow.md](references/diagnose-workflow.md).

**Forbidden in Diagnose:** commit, push, fix worktrees, chain
`/l9-pr-remediation`, alignment %, gap matrix, deep-eval theater.

**Allowed in Diagnose:** inventory, classification, close eligibility, and
already-resolved close only when the corrected evidence rules pass. Diagnose
refuses a weak close. A stale backup copy of this skill that says “Diagnose
never close” is not authority.

## Converge — Inputs → Actions

| Signal | Source | Action |
|--------|--------|--------|
| Open issues | `fleet_discover` + `issue_ingest --fetch-linked` + `converge_run.py` | Fetch linked Quantum-L9 issues, verify, then run the Converge runner to classify, cluster by shared defect, choose the next action, and report completeness |
| Cross-repo links | body refs, titles, labels, comments | Route owner via [cross-repo-routing.md](references/cross-repo-routing.md) |
| Codebase defects | owning repo source/tests | Fix at obvious owner; local verify; land on PR |
| Fix belongs on open PR | [pr-landing.md](references/pr-landing.md) | Push that branch when identity matches |
| Else | no identity match | `PR_REMEDIATE=0 make pr` against `origin/main`; stack only on a genuine unmerged parent |
| PRs this run created | `open_issues_gate.py --intent converge --issues issues.json --created-prs N --corrective-prs corrective-prs.json` | Chain **`l9-pr-remediation`** for those PRs only when remaining open issues are HUMAN/EXTERNAL/CI_PIPELINE leftovers; report those leftovers |
| Human/external / architecture | product/secrets/SSOT move | Drain other clusters; then [human-blocker-mcq.md](references/human-blocker-mcq.md) (**A** = recommended); resume after the letter |
| Phantom / stale / already-fixed issue | [issue-verify.md](references/issue-verify.md) | Close in this turn only with issue-bound revision evidence; keep unreproducible failures open |

## Converge — Outputs (per cycle that changes code)

- One commit, landed on the matching open PR or a new PR against `origin/main`
- Canonical issue comments with evidence + close when evidence qualifies
- Short convergence status (what fixed, `open_issues`, breadcrumb state)

No tarballs, run-report schemas, or issue-file bundles.

## Authority Order

1. Latest user instruction and explicit repo/issue scope
2. Current repository source and tests in the owning repo
3. GitHub Issues / search evidence
4. Cross-repo routing evidence (imports, package ownership, issue links)
5. This skill + references
6. Unknown — do not invent; note and continue independent work

## Laws (Converge)

1. **Max autonomy.** Default `max_clusters_per_invoke: all`, highest
   leverage first. Do not stop between issues. Per-cluster max 3 cycles.
   Never start cycle 4 on one cluster. Stop the invoke only when the next
   step is impossible without a human — then
   [human-blocker-mcq.md](references/human-blocker-mcq.md) and resume.
2. **Verify before trust.** Recreate the live GitHub issue and prove the
   defect in the owning repo ([issue-verify.md](references/issue-verify.md))
   before any patch. Close verified already-fixed, duplicate, superseded,
   and disproved defects. Keep missing host context, inaccessible paths,
   and intermittent failures open, with the missing condition recorded.
   Agents invent issues — do not assume OPEN means correct.
3. **Codebase only** in owning repo(s). Never edit `.github/workflows/**`,
   branch protection, org secrets policy, or CI-only infra. Note and skip.
4. **Ownership before edit.** Load [ownership-boundary.md](references/ownership-boundary.md).
   Classify after verification with `classify_after_verification`. An
   unlabeled defect in source, tests, pins, or scripts becomes CODEBASE
   when the repair does not require a workflow edit. A workflow path in the
   body is location evidence. HUMAN, EXTERNAL, standing registries, nightly
   trackers, and a repair that must edit `.github/workflows/**` stay
   non-automatable. UNKNOWN after verification is classified from the owning
   source, then fixed or recorded as non-editable.
5. **Obvious owner.** Shared package/SSOT before ad-hoc consumer edits.
6. **One commit per cycle** in the mutated owning repo. Zero if nothing safe.
7. **PR landing.** Matching open PR wins by exact same-repo issue identity
   with a number boundary. Else open against `origin/main`. Stack only when
   this fix depends on an unmerged parent. See [pr-landing.md](references/pr-landing.md).
8. **Local verify blocks publish.** ≤5 re-diag iterations.
9. **No gate weakening / suppressions** as “fixes.”
10. **Never** force-push, merge PRs, expose secrets, or mass-close HUMAN
    issues. Evidence-close only as
    superseded|duplicate|already-fixed|not-reproducible|does-not-exist.
11. **`/l9-pr-remediation` may start for PRs this run created.**
    HUMAN/EXTERNAL/CI_PIPELINE leftovers stay open and reported.
    [handoff-to-pr-remediation.md](references/handoff-to-pr-remediation.md).
12. **Breadcrumb law** is part of Done When. A failed memory write or
    `TODO.md` update is reported and does not undo a verified resolution.
13. **Do not invent** root session-reference markdown files.
14. **Architecture stays human.** Recommend the optimal path as **A**; do not
    implement a new architecture until they pick a letter.

## Hot Path (Converge)

0. **Bind target + resume.** Fleet or explicit repo. Reuse cycle markers
   (`<!-- l9-issue-remediation:... -->`).
1. **Discover gates (read-only)** in the owning repo.
2. **Ingest + linked fetch** — `issue_ingest.py --fetch-linked`, then verify,
   then `scripts/converge_run.py`. The runner classifies after verification,
   clusters linked issues only when they share one defect, chooses
   `next_action`, and reports completeness. Refresh changed issues between
   cycles. Do not renumber stable clusters.
3. **Verify** each issue in the current cluster
   ([issue-verify.md](references/issue-verify.md)). Close verified resolved
   items; skip 404/already-CLOSED. Do not patch until `exists`.
4. **Next action** — `scripts/converge_action.py`. After verification the
   next step is close or patch. `already-fixed` with qualifying evidence
   closes in that turn. `exists` and codebase-owned opens a worktree,
   applies the smallest fix, verifies locally, commits once, and lands on a
   matching open PR or a new PR against `origin/main`. A Converge mutation
   run with automatable `exists` issues and no close, commit, or landed PR
   is `INCOMPLETE_CONVERGE`. An automatable already-fixed issue whose next
   action is close and that was not closed is also `INCOMPLETE_CONVERGE`.
5. **Fix** only `exists` items (concurrent when independent).
   [fix-engine.md](references/fix-engine.md) (**Lesson Recall**).
6. **Local verify** → commit with trailer
   `Issue-Remediation-Cycle: {owner}/{repo}#{n}/cycle-{N}`.
7. **Land on PR** — [pr-landing.md](references/pr-landing.md).
8. **Breadcrumbs** — memory + comments with evidence + **close if evidence qualifies** + conditional session-ref.
9. **Re-ingest + gate** — [convergence-loop.md](references/convergence-loop.md).
   Next automatable cluster immediately. HUMAN/ARCHITECTURE leftover →
   [human-blocker-mcq.md](references/human-blocker-mcq.md), then resume.
   Chain `/l9-pr-remediation` when `open_issues_gate.py` says `chain: true`.
   A report is the closeout after the automatable queue is drained.

## Done When (Converge)

- Automatable clusters drained (verified, closed, or fixed)
- Remaining HUMAN / ARCHITECTURE / EXTERNAL / CI_PIPELINE presented as
  recommended-A questions or reported leftovers; queue resumes after letters
- Every verified resolved issue is CLOSED on GitHub in the same turn when
  evidence names that issue and current-code confirmation shows the defect
  is gone
- Linked issues commented; memory breadcrumb written or the failure reported
- Session-ref updated only where `TODO.md` pre-existed
- Worktree clean in mutated repos
- `/l9-pr-remediation` invoked for PRs this run created; leftovers reported

## Resource Map

### Diagnose
- [references/diagnose-workflow.md](references/diagnose-workflow.md)
- [scripts/fleet_discover.py](scripts/fleet_discover.py)
- [scripts/issue_ingest.py](scripts/issue_ingest.py)
- [scripts/cluster_rank.py](scripts/cluster_rank.py)
- [scripts/close_resolved_issue.py](scripts/close_resolved_issue.py)
- [scripts/open_issues_gate.py](scripts/open_issues_gate.py)
- [scripts/ownership.py](scripts/ownership.py)
- [scripts/converge_action.py](scripts/converge_action.py)
- [scripts/converge_run.py](scripts/converge_run.py)
- [scripts/session_ref.py](scripts/session_ref.py)
- [scripts/secret_redact.py](scripts/secret_redact.py)
- [references/issue-verify.md](references/issue-verify.md)

### Converge
- [references/issue-verify.md](references/issue-verify.md)
- [references/human-blocker-mcq.md](references/human-blocker-mcq.md)
- [references/ownership-boundary.md](references/ownership-boundary.md)
- [references/finding-classifier.md](references/finding-classifier.md)
- [references/cross-repo-routing.md](references/cross-repo-routing.md)
- [references/fix-engine.md](references/fix-engine.md)
- [references/pr-landing.md](references/pr-landing.md)
- [references/convergence-loop.md](references/convergence-loop.md)
- [references/handoff-to-pr-remediation.md](references/handoff-to-pr-remediation.md)
- [references/unblock-breadcrumb.md](references/unblock-breadcrumb.md)
- [references/validation-checklist.md](references/validation-checklist.md)
- [scripts/post_issue_comment.py](scripts/post_issue_comment.py)
- [scripts/close_resolved_issue.py](scripts/close_resolved_issue.py)
- [scripts/cluster_rank.py](scripts/cluster_rank.py)
- [scripts/pr_landing.py](scripts/pr_landing.py)
- [scripts/open_issues_gate.py](scripts/open_issues_gate.py)
- [scripts/converge_action.py](scripts/converge_action.py)
- [scripts/converge_run.py](scripts/converge_run.py)
- [scripts/session_ref.py](scripts/session_ref.py)
- [scripts/self_test.py](scripts/self_test.py)

## Defaults

```yaml
org: Quantum-L9
fleet: non_archived_via_gh
max_clusters_per_invoke: all
max_autonomy: until_human_blocker
recommend_letter: A
verify_before_trust: true
max_cycles: 3
max_local_verify_iterations: 5
make_pr: true
chain_pr_remediation: after_created_prs
close_resolved: true
close_now_same_turn: true
breadcrumb:
  memory_write: ops.memory
  issue_comment: required
  close_if_fixed: required
  close_now_same_turn: required
  session_ref_todo_md: only_if_exists
pr_policy: land_then_chain_created_prs  # never merge here
```

## Failure Handling

### Diagnose
- `gh` auth / org list fails → STOP; report BLOCKED
- Zero open issues on a complete inventory → verdict CLEAN; YNP idle
- Partial or errored inventory → report partial; never CLEAN
- Rate limit → honor reset, retry once, else partial inventory with note

### Converge
- Unknown owning repo → do not mutate; ask or Diagnose escalate
- Memory write fails → report the failure; still post comments; do not rewrite a verified resolution
- `status=fixed` still OPEN after a qualifying close → re-read state and retry close
- HUMAN / EXTERNAL / CI_PIPELINE leftovers remain OPEN and reported; chain
  `/l9-pr-remediation` for PRs this run created
- Fix breaks local gate → revert that fix, defer with reason
- Max cycles on a cluster → continue other clusters; do not start cycle 4 on that one

## Final Status (required)

### Diagnose
Verdict · top blockers · cross-repo clusters · already-closed · warnings · YNP

### Converge
Cycles run · owning repo(s) · commits/PRs · fixed clusters · `open_issues` ·
chain (`CHAIN_PR_REMEDIATION` / leftovers reported) · breadcrumb state

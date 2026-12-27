<!-- L9_META
l9_schema: 1
parent: l9-pr-remediation
layer: reference
role: issue_handoff
tags: [pr, issues, handoff, l9-issue-remediation, cursor-subagents, autonomy]
owner: igor_beylin
status: active
version: 1.2.0
updated: 2026-12-24
/L9_META -->

# Above-paygrade issue handoff

The remediator does **not** stop to ask the human to unblock. After it has
done its own best-effort fix (codebase cycles, venv preflight, required-check

Validate the output path before `gh issue create`. Reconcile a matching open or completed issue before creating another, and reconcile an ambiguous timeout before retry. Parallel retries wait on an exclusive lock and create at most one issue. Keep the parent pull request, finding, and owner link.
board), anything still above this pack's edit axis is a GitHub issue plus a
downstream `l9-issue-remediation` launch. Independent PRs stay on the train.

Authority for this edge:

- `environment/contracts/autonomy/MANIFEST.yaml` (surface doctrine + merge gate)
- `environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml`
  (`above_paygrade_handoff`)
- Specialized owner: `skills/l9-issue-remediation` (not a sixth Cursor role)

## When (after best-effort only)

| Class | Best-effort first | Then |
|-------|-------------------|------|
| `HUMAN` | Not handed off in Converge: decided, implemented, replied `decided` and resolved (CANONICAL_LAW §6.2.24) | — |
| Required check only a settings / secrets / ruleset / third-party change can fix | Fix every repository file first (workflows included); attempt merge if the check is not required | `gh issue create`; `pr_board.py --unfixable-check`; reply `acknowledged` and resolve; continue |
| `ENVIRONMENT` still broken after one venv preflight | Export `UV_PYTHON`; do not unpin locks | `gh issue create`; continue other PRs |

Do not open an issue for a required check that is still **in progress**
(`board=wait`). Poll it. Do not open an issue for optional red checks.

## How

1. Open one issue per distinct root cause (not per comment) via `scripts/issue_handoff.py`:

```bash
"${GOV_PY:-$PWD/.venv/bin/python}" skills/l9-pr-remediation/scripts/issue_handoff.py \
  --repo {owner}/{repo} --pr {n} --class HUMAN \
  --title "{one-line root cause}" --head {sha} \
  --best-effort "{what this remediator already tried}" \
  --why "{named decision or unfixable required check}" \
  --output issue-handoff.json --create
```

Dry-run omits `--create` and still writes the body. `gh issue create` is the helper, not a hand-typed heredoc.

2. Record the issue number on the thread reply (HUMAN Deferred) and in the
   cycle status.
3. Launch `l9-issue-remediation` Converge as one background Task
   (`DELEGATION_CONTRACT.above_paygrade_handoff`: `launch_as: generalPurpose`
   under the `pr_remediation` role rules — the specialised issue skill, not a
   sixth Cursor role and not a remediator lane). The Task MUST set
   `subagent_type` to `generalPurpose` or `l9-issue-remediation`. If a fleet
   assignment exists, the prompt MUST contain `assignment_id: <id>` from that
   receipt. A Task with neither a managed type nor `assignment_id` is denied
   — do not infer admission from prose. Bound it to the new issue and
   `{owner}/{repo}`. It returns a result document like any lane. Continue the
   PR train immediately. Do not idle for that subagent.
4. This skill still does **not** merge from the issue agent, and the issue
   agent still never runs `gh pr merge`. The issue pack may invoke this
   skill for PRs that issue run created. HUMAN, EXTERNAL, and CI_PIPELINE
   leftovers stay open and reported.

## Inbound: work the issue pack hands over

`l9-issue-remediation` hands its corrective pull requests and verified workflow
defects over as `pr-handoff.json`. Answer it before Converge:

```bash
python3 skills/l9-pr-remediation/scripts/accept_issue_handoff.py --handoff pr-handoff.json
```

The receipt answers each item ACCEPTED, MERGED, REFUSED or UNREAD with the reason
and the next step. An accepted `workflow_defect` carries a work order: the files to
patch, where the fix lands, the issue line the pull request carries and the publish
command. No pull request carries such a defect yet, so the fix may open one.

## Forbidden

- Asking the human to unblock, click GitHub UI, or answer before continuing
- Parking the whole train because one PR is `leftover`
- Opening an issue instead of a codebase cycle that still remains
- Editing `.github/workflows/**` to "finish" the handoff

<!-- L9_META
l9_schema: 1
parent: l9-issue-remediation
layer: reference
role: unblock_breadcrumb
tags: [issues, pickup, memory, session-reference, comment, close]
owner: igor_beylin
status: active
version: 1.5.0
updated: 2026-12-24
/L9_META -->

# Unblock Breadcrumb Contract

Mandatory Converge closeout. Order: **memory write → issue comments → close if
evidence qualifies → conditional session-ref**.

## 1. Memory breadcrumb

Write through `ops.memory` / `l9-graphite-memory` (`l9-memory write` or
`memory.write_agent`) after **one** prefetch of the owning repository (the
repo the issue lives in — not Cursor-Governance unless that is the owning
repo). Closeout requires the write receipt and records `namespace_used` from
that receipt. A missing receipt leaves memory closeout unwritten and reports
the missing receipt.
Do not restore `graphiti_memory_client.py`. Do not use
`python -m ops.memory.cli write` as the model write path.

Shape:

```text
PICKUP|date=YYYY-MM-DD|task={what was unblocked}|files={paths}|next={resume action}|blocker={remaining or none}|gmps={ids or none}|outcome={fixed|partial|blocked}
```

Make one attempt. If it fails, pass the error to `converge_run.py
--memory-error`; the receipt then reads `memory: UNKNOWN {error}`. No retry loop
and no other route. Still post issue comments. A failed
memory write does not rewrite a verified resolution as unresolved. The
runner emits the pickup body and the owning repository. The memory write
uses that owning repository namespace when the write is authorized.
Otherwise it writes to the session namespace. The recorded namespace is the
receipt namespace, not the planned namespace.

## 2. Issue comment (required on classified, held, closed, or patched issues)

A `leave_standing` issue is reported and is not commented unless this run
closed it. `--evidence-json` may carry `tip_sha`, `inspected_paths`,
`observed`, `architecture_reason`, `contract_holds`, and `citations`,
rendered as a structured evidence block after secret redaction.

Use `scripts/post_issue_comment.py`. Body template:

```markdown
## l9-issue-remediation unblock

**Cluster:** {cluster_id}
**Ownership:** {CODEBASE|CROSS_REPO|…}
**Owning repo:** {owner}/{repo}
**Change:** {commit_sha or PR url or "none — HUMAN/EXTERNAL"}
**Unblocked for resume:** {next agent action in one line}
**Remaining:** {none | HUMAN/EXTERNAL note}
**Evidence:** {merged PR or commit, tip SHA, inspected paths, observed facts}

<!-- l9-issue-remediation: cluster={cluster_id}; cycle={N}; status={fixed|partial|blocked} -->
```

Never include secret values, tokens, bearer values, or `.env` contents.
A retry must not post a second identical breadcrumb.

## 3. Close if resolved (required when evidence qualifies)

If verify said already-fixed / duplicate / superseded / disproved, close in
the **same turn** only when evidence names that issue and the owning revision
contains the fix. Do not close because a fix is only on an open PR.

Use `scripts/close_resolved_issue.py` (comment, close as completed,
then re-read issue state). It uses `gh api`, so it needs no token of its own. An
issue a merge already closed still gets the evidence comment. For a merged pull
request of this run use `scripts/post_merge.py`, which builds the confirmation.

- Converge: close an already-fixed issue when a merged PR or default-branch
  commit names the issue and current-code confirmation bound to the current
  default-branch tip shows the defect is gone. `--on-pr` alone is never
  sufficient.
- Diagnose: close already-resolved in the same turn only when the corrected
  evidence rules pass. Diagnose refuses a weak close.
- HUMAN / EXTERNAL: refuse unless `--reason superseded|duplicate|already-fixed|not-reproducible|does-not-exist`
  plus issue-bound proof.

## 4. Root session-reference markdown (conditional)

Path: repo-root `TODO.md`. `converge_run.py` decides per touched repository and writes
`session_refs` to the plan: `update`, `skip`, `todo_update_deferred`, or `unknown` with
GitHub's answer. Name each checkout this run owns with `--checkout {path}`; the script
reads its repository from `origin`.

- **If the file exists:** prepend (or refresh) a **session reference** section:

```markdown
## Issue unblock (session reference)

**Cluster:** {owner}/{repo}#{n} (+ linked)
**Owning fix:** {commit or PR}
**Next:** {resume action}
**Pickup:** memory breadcrumb written {date}
```

- **If the file does not exist:** skip. Do not create `TODO.md`.
- **If the file exists and this run already has a checkout of that
  repository:** refresh the session-reference section.
- **If the file exists and no such checkout is part of this run:** report
  `todo_update_deferred` with the repository and path. Do not open a pull
  request that changes only `TODO.md`.

Idempotent: refresh the same heading body; do not spawn duplicate sections.
A failed `TODO.md` update is reported and does not rewrite a verified
resolution as unresolved.

## Done-when interaction

| Breadcrumb | Missing | Converge status |
|------------|---------|-----------------|
| Memory write | failed | report failure; verified resolution stays resolved |
| Issue comment | failed | not converged |
| evidence qualifies and issue still OPEN | close skipped | not converged |
| Session-ref | file absent | ok (skipped) |
| Session-ref | file present, update failed | report failure; verified resolution stays resolved |

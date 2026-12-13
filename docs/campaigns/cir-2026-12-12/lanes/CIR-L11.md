# CIR-L11 — stack_safe_merge --queue enqueues through REST merge-async

Campaign `cir-2026-12-12` (CTO-CI-RELIABILITY). CTO ASSIGN CIR-A27 (amendment CIR-D2),
REBIND CIR-A33. Brief sha256:
`f9f3a58edf177aee5b105a836fbfb73777067d2528f8671aac2e3f9e83fa88ce` (original brief plus
CIR-D2; the amendment wins where they conflict).

Base: `origin/main` @ `431e3db2`. Governing projection:
`l9.projection/coding-agent-execution@1`, bundle `@acbd296b0714`, authority checkout
`Quantum-L9/.github` @ `56e0bb25`. Relevant contracts: `l9.contract/unknown-and-degradation@1`
(no silent fallback, unknown stays unknown) and `l9.contract/authority-boundary@1`
(a transport confers no merge authority).

## Problem

On 2026-12-12 `stack_safe_merge.py --queue` refused every PR with "enqueue refused
(PUT ccr/auto_merge failed)". GitHub returned 422 "Auto merge is not allowed for this
repository". Cursor-Governance `main` has a `merge_queue` rule (ruleset 20855699), and the
REST-only enqueue went only through auto-merge. Cursor-Governance has since set
`allow_auto_merge=true`, but auto-merge stays the wrong transport for a queue: an armed
auto-merge waits, and it binds no head.

## Upstream contract (verified)

Source: docs.github.com/en/rest/pulls/pulls, "Merge a pull request asynchronously" and "Get
the result of an asynchronous merge".

- **Request:** `PUT /repos/{o}/{r}/pulls/{n}/merge-async`. Body fields used:
  - `sha`: the head the PR must match.
  - `merge_action`: one of `default`, `direct_merge` or `merge_queue`. We send
    `merge_queue`, which adds the PR to the merge queue.
  - `bypass_rules`: boolean, default false. We send it explicitly as `false`.
- **Responses:** body `status` is `pending`, `merged`, `enqueued` or `failed`, plus
  `details` (`uuid`, `expected_head_sha`, `merge_action`, `bypass_rules`, `message`).

  | Code | Meaning |
  |---|---|
  | 200 | Already merged, or already queued |
  | 202 | Accepted; runs in the background |
  | 409 | A request is already pending; returns its uuid |
  | 400 | Not mergeable (e.g. closed) |
  | 403 | Forbidden |
  | 404 | Not found |
  | 422 | Validation failed |

- **Result:** `GET /repos/{o}/{r}/pulls/{n}/merge-async/{uuid}`, kept 24 hours.
- **Dequeue: UNKNOWN.** I found no REST route that removes a PR from a merge queue, and the
  sync merge endpoint "does not support … merging with a merge queue". The REST withdraw is
  unchanged (`DELETE ccr/auto_merge`, UNKNOWN ii in the module docstring). Where GraphQL is
  served, `dequeuePullRequest` still runs.

## Change

### `ops/autonomy/stack_safe_merge.py`

`enqueue_call` is extended in place. There is no new merge engine.

- **GraphQL surface:** `enqueuePullRequest` with `expectedHeadOid`, unchanged.
- **REST-only surface:** `merge_async_enqueue`:
  - Sends `PUT merge-async` with `sha=<granted head>`, `merge_action=merge_queue`,
    `bypass_rules=false`.
  - A 202 or 409 is `pending` and is reconciled through the documented GET of the result,
    bounded at `MERGE_ASYNC_POLLS` × `MERGE_ASYNC_POLL_SECONDS`.
  - Any other non-zero result raises a refusal naming the HTTP status, and so does a
    `failed` result.
  - It returns the reconciled outcome; nothing is taken as a queue entry.
- **`enqueue_one` still reads membership back.** It adds three outcomes:
  - A request bound to a head other than the grant is `UNBOUND_QUEUE_ENTRY`, never
    accepted.
  - An `enqueued` result whose `expected_head_sha` is the granted head, while the REST
    membership read is unknown (`None`), is `QUEUED`. This is the documented result read,
    and the record carries `membership`.
  - A request still `pending` (or unreadable) after reconciliation is
    `UNBOUND_QUEUE_ENTRY`. GitHub documents no cancel, so it can still run; the repository
    stops enqueuing until it settles.
- **Auto-merge enqueue retired.** `PUT ccr/auto_merge` is removed as an enqueue transport
  (the CIR-D2 "remove after qualification" branch). It qualified on:
  - this lane's tests;
  - a live negative probe through this session's gateway, below.

### `ops/autonomy/merge_gate.py`

- **New denial, ahead of authority evaluation in `evaluate`.** A write (any method other
  than GET or HEAD, or no method with a body flag) to `pulls/{n}/merge-async` is denied by
  `MERGE_ASYNC_DENY_REASON`. That covers `gh api`, curl and wrapped shells. MCP merge tools
  that are async or carry `merge_action` are denied the same way.
- **Scope of the denial.** It holds in both merge-authority modes, under the
  `L9_MERGE_AUTHORIZED` breakglass, and with a grant for the exact head.
- **Still allowed:** GET of `merge-async/{uuid}`.
- **Sanctioned path:** the `stack_safe_merge.py` invocation, judged by its existing rules.
  A swarm child's merge-async write is a merge attempt and gets the swarm-child reason.

### Unchanged

- Queue-tip probe, ejection and requeue handling.
- Authorization checks, and the `--run` refusal on a queue base.
- The watcher and withdraw path.
- The GraphQL transport.

### Review round 1 (Codex, PR #2117)

- **Native stacks.** GitHub documents that merge-async "includes all open downstack pull
  requests". `_refuse_downstack` sends nothing unless the PR's base is the repository's
  default branch. A trunk-based PR has no downstack members, so no stack member is ever
  enqueued without its own grant. An unreadable base is refused too.
- **Pending blockers.** `unbound_blockers` no longer clears an entry that recorded a
  merge-async request merely because the PR is not queued. It reads that request's
  documented result and keeps the blocker while the result is `pending`, unreadable, or
  has no uuid.
- **curl uploads.** In the gate, curl `-T` / `--upload-file` (an implicit PUT) counts as a
  write.

### Audit round 1 (AUDIT FAIL F1, CTO REMEDIATE CIR-A36)

- **F1: inline interpreter programs.** `merge_gate._inline_program_writes` now reads the
  raw command text. It covers an interpreter run with `-c`/`-e`/`-E` or a heredoc (for
  example `python3 -c …` or `python3 - <<'PY'`). A program that names a literal
  `pulls/{n}/merge-async` route together with a write is denied with
  `MERGE_ASYNC_DENY_REASON`, in every mode. A write means any of:
  - a quoted write method;
  - a method flag naming one;
  - `method=`;
  - `.put(` / `.post(` / `.patch(`;
  - a quoted body or upload flag.
- **The auditor's test, unchanged.** It is appended to
  `tests/ops/autonomy/test_merge_gate.py`, and the file's sha256 is
  `2b76561134e3b31da9aec72ac9c3056110eb1438a348331b776858af1a0a38f0`.
- **Fix-first.** The pre-existing `PUT ccr/auto_merge` denial had the same gap and now
  uses the same mechanism:
  - `_command_enables_auto_merge` returns `AUTO_MERGE_DENY_REASON`;
  - on a listed queue base `_enqueue_route_reason` returns `MERGE_QUEUE_ROUTE_DENIED`,
    breakglass included.
- **Allowed.** An inline program that only reads (no write token) stays allowed.
- **Out of scope.** A route assembled at run time from a shell or program variable is
  beyond a static reader, and this lane does not claim it.
- **Nit, not fixed here.** `skills/l9-pr-remediation/references/merge-advise.md:154` still
  names `ccr/auto_merge`. The ADR-0052 footprint check refused the edit as a scope
  expansion of this open PR, so it is left for a CTO grant or a stacked PR.

## Qualification evidence

Live negative probe, 2026-12-13, this session's REST gateway. Neither call can enqueue.

- **Enqueue route reachable, refusal parsed.**
  `PUT repos/Quantum-L9/Cursor-Governance/pulls/2107/merge-async` was sent against a
  closed PR, with `sha` all zeros, `merge_action=merge_queue` and `bypass_rules=false`.
  It returned HTTP 400 with body
  `{"status":"failed","details":{"message":"Pull request is closed."}}`.
- **Result route reachable.** `GET …/pulls/2107/merge-async/<zero uuid>` returned the
  documented 404.

## Duplicate entrypoints (CIR-D2)

I searched `ops/`, `skills/`, `environment/`, `.github/workflows/` and `commands/` for merge
or enqueue routes:

- **No duplicate.** No executable merge or enqueue entrypoint exists outside
  `stack_safe_merge.py`. `git_guardrails.py` names `DELETE ccr/auto_merge` only as a disarm
  classification.
- **Nothing to absorb.** This lane owns no other open branch, so there are no tests to
  absorb.

## Tests (targeted; full suite NOT RUN (gate))

- **`tests/ops/autonomy/test_stack_safe_merge_queue.py`:**
  - the merge-async argv binds `sha`, `merge_action` and `bypass_rules`;
  - a 202 is reconciled through the result route;
  - 400, 404 and 422 are refusals, with no fallback tried;
  - a `failed` result is a refusal;
  - a 409 is reconciled, bounded, and never success;
  - `enqueued` at the granted head is `QUEUED`;
  - another head, or an unresolved request, is `UNBOUND_QUEUE_ENTRY`;
  - a moved head is withdrawn;
  - enqueuing a parent never enqueues an unauthorized stacked child.
- **`tests/ops/autonomy/test_merge_gate.py`:**
  - merge-async writes are denied in disabled and strict modes, with and without the
    breakglass, across gh api, curl, `env` and `bash -c` spellings and a body without a
    method;
  - MCP spellings are denied;
  - GET of the result stays allowed;
  - the merge-tool invocation is not a merge-async route.

## Residual risk

- REST queue membership after enqueue still depends on the timeline or the merge-async
  result; module docstring UNKNOWN iii stands.
- REST dequeue stays UNKNOWN (ii). An entry that the REST withdraw cannot remove is still
  `DEQUEUE_UNSUPPORTED` / `UNBOUND_QUEUE_ENTRY`, as before.

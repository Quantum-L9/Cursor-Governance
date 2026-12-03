# Lane MERGE-PRECONDITION: audit verdict and live required checks as a merge precondition (report mode)

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. CTO ASSIGN, master ruling 2026-12-02 14:17Z (G02 / G19 / D10).
- Builds on G20 (#1364, `ops/autonomy/audit_verdict.py`, the verdict record and `verify`), G02 (declared merge
  method and stacked-child rules in `stack_safe_merge.py`) and G19 (merge-gate routes). D10 is "a verdict as a merge
  precondition"; this lane ships it in report mode only.
- Process: builder codes first; the auditor then adds failing tests to this same PR.

## Objective

Before `stack_safe_merge.py` merges or enqueues a pull request, it checks two things itself and says what it finds:

1. an audit verdict exists for the PR at its live head (`audit_verdict.verify(repo, pr, live_head)`), and
2. the required checks at the live head, re-read by the tool, are all passing, and agree with the verdict's
   `Required CI` line.

The auditor's statement is not the evidence; the tool's own reads are.

## Build

(a) On `--run` and `--queue`, `stack_safe_merge.py` calls `audit_verdict.verify(repo, pr, live_head)`.
`audit_verdict.py` is not edited (owned by G27).

(b) In `report` and `enforce`, the tool re-reads required checks at the live head: the required contexts from the
base branch's rules and rulesets over REST (classic protection included, as G34 reads them), then check runs and
commit statuses at the live sha. It compares that count with the verdict's `Required CI at <sha>: <n>/<m> success`
line. `off` makes no call (see (d)).

(c) New `ops/autonomy/merge_policy.py` and `ops/config/merge-policy.json` (schema
`ops/config/merge-policy.schema.json`): a mode per repository, `off | report | enforce`. Shipped: `report` for
`Quantum-L9/Cursor-Governance`, `off` for every other repository (the default). No repository ships `enforce`.

(d) Modes:
- `off`: no call; the merge path is exactly as today.
- `report`: print exactly what it would have refused and why, then merge as today. The reasons are: no verdict;
  verdict not at the live head; `Required CI` line missing or mismatched; live required checks not all passing;
  any other `verify` refusal, with its machine reason.
- `enforce`: refuse with `MERGE_PENDING` (exit 3) for any of those reasons. Code and tests only; shipped nowhere.

(e) A verdict at an earlier head is not carried forward. In report mode it is reported with the reason
"re-post the PASS at the live head". There is no carry-proof code.

## Paths

`ops/autonomy/stack_safe_merge.py`, `ops/autonomy/merge_policy.py` (new), `ops/config/merge-policy.json` and
`ops/config/merge-policy.schema.json` (new), new tests, this spec. Not `ops/autonomy/merge_gate.py`, not
`ops/autonomy/audit_verdict.py`.

## Tests

Fixtures are synthesised; REST is read through injectable clients, so no test reaches GitHub. Run targeted, including
every test file importing `stack_safe_merge`.

## Non-goals

Turning on `enforce` anywhere; changing who may merge (merge gate, merge authority); changing `audit_verdict.py`.

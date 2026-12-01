# Lane G02: `stack_safe_merge.py`: declared method, repo merge settings, stacked-child stop, audit verdict

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G02` (MERGE_TOOL_CORE), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: T18, approved addition 6, S33; operator merge-tool ruling.
- Dependencies: G20 (verdict verifier).

## OBJECTIVE

The one merge tool guesses its method from the PRs open at merge time (it squashed declared stack parents Constellation.Gate#57 and Governance#1193), ignores the repository's allowed merge methods (on Enrichment.Inference.Engine #433/#434 a merge-commit refusal failed on both transports with no reason), cannot honour a CTO-declared method, and its own stack check is invisible to the gate.

Operator instruction (verbatim): "Merge tool should be safe merge Py script. Same used by all. Pr remediation calls it. Wire that as the merge tool remove whatever's there now."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/stack_safe_merge.py:152-153`, `:471-529` (method from open children/containers/long-lived only; no `allow_*_merge` read anywhere in `ops/autonomy/`).
- `ops/autonomy/stack_safe_merge.py:642-697` `_execute`: REST first (`:654`), CLI retry (`:663-669`), `FAIL: merge failed on both transports` (`:675-676`) returning gh's raw exit; no distinct code.
- `ops/autonomy/stack_safe_merge.py:1188-1194` CLI has no method input; `:1211-1270` main flow.
- `ops/autonomy/merge_gate.py:1449-1453`: the hook cannot see the tool's inner `gh` subprocesses, so `_stack_safety_reason` (`:667-690`) never judges `--run`.
- `ops/autonomy/cto_train.py:421-435` builds the tool's argv; `:681-685` maps failure to DEFERRED; `governance/cto-mode/schemas/train.schema.json` has no `method`.
- `skills/l9-pr-remediation/SKILL.md:180,205,210-219` already calls the tool (law 10, step 10).

## PROPOSED FIX (one bounded change)

(1) `--method {merge,squash,rebase}` that a CTO declares; recorded in the selection JSON next to the computed method. A declared method can strengthen to `merge` freely; a declared `squash`/`rebase` for a PR with open children or containers is refused. (2) `--stack-parent` (alias of `--method merge`): never guess squash for a declared parent; keep its head. (3) Read `GET repos/{o}/{r}` `allow_*_merge` before running: if the needed method is not allowed and the PR has a stacked child, stop before any call with exit 5 and `RETARGET_CHILD: retarget child #<n> to <base> first, then merge`; if no allowed method is safe, exit 5 with the reason. (4) Move the stack-safety check into the tool's `--run` path so it holds for the one sanctioned transport. (5) `--run` refuses without a valid audit verdict where the merge policy requires one (calls G20's verifier; fail closed). (6) `cto_train run` passes the declared method from the train record and ends with a tree-hash check of the merged base against the tested tree (S33).

## WRITE PATHS

- `ops/autonomy/stack_safe_merge.py`
- `ops/autonomy/cto_train.py`
- `governance/cto-mode/schemas/train.schema.json`
- `tests/ops/autonomy/test_stack_safe_merge.py`
- `tests/ops/autonomy/test_cto_train.py`

## TESTS

- declared parent with no open child ⇒ `merge`, head kept, override recorded
- repo `allow_merge_commit=false` + stacked child ⇒ exit 5 `RETARGET_CHILD`, no merge call made
- declared `squash` with an open child ⇒ refused
- `--run` without a verdict where policy requires one ⇒ refused; with a stale verdict ⇒ refused
- train run with an altered base tree ⇒ MISMATCH

## DECISION

none for (1)-(4), (6). Part (5) changes merge authority: D10.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.

## Amendment 2026-12-01 (master directive): declared method ignored, third occurrence

Earlier sections stand. This section adds evidence, a binding requirement and tests. Code citations were read on
`main` @ `4e5c78a2`.

### Evidence

- cryptoxdog/IB-Odoo_19 #689: the Odoo CTO declared `method=merge` for a stack parent. `stack_safe_merge.py`
  squashed it. The child PR #694 (base `Staging`) contained only an **older** head of the parent, so no containment
  was detected. The child now has to reconcile a squash against the parent's original commits. Reported by the Odoo
  CTO through the master; IB-Odoo_19 was not read from this lane.
- This is the third occurrence, after Constellation.Gate #57 and Cursor-Governance #1193 (OBJECTIVE above).

Why the tool chose squash, traced in the code on `4e5c78a2`:

| Step | Code | Effect on #689 |
|---|---|---|
| No method input | `ops/autonomy/stack_safe_merge.py:1165-1193` (CLI arguments: `--repo`, `--pr`, mode, `--head-sha`, `--long-lived-base`) | The declared `method=merge` on the ready line had no way into the tool. |
| Stacked children | `ops/autonomy/merge_gate.py:554-573` (`_stacked_children_rest`: open PRs whose **base** is the parent's head branch) | #694's base is `Staging`, not the parent's branch, so it is not a child. |
| Containment | `ops/autonomy/stack_safe_merge.py:384-405` (`containing_prs`): `compare_status(repo, head_sha, sha)` against the parent's **current** `head_sha` only; `CONTAINS_STATUSES = {"ahead", "identical"}` at `:162-163` | #694 holds an older parent head, so compare from the current head does not report `ahead`/`identical`; no container is found. |
| Method | `ops/autonomy/stack_safe_merge.py:484-486`: `ANCESTRY_SAFE if children or long_lived or containers or containment_error else UNSTACKED`; `UNSTACKED = "squash"` at `:153` | No child, not long-lived, no container, no probe error ⇒ `squash`. |

### Requirement (binding on this lane)

1. A method declared on the ready line must be honoured, or the tool must STOP and say why. It must never silently
   choose another method. This tightens PROPOSED FIX (1): a declared method is either used as declared or refused
   with a stated reason and no merge call.
2. Containment detection must treat a child that contains **any ancestor head** of the parent, not only its current
   head, as stacked. Example: a PR whose head contains a commit that is in the parent's history but absent from the
   parent's base counts as a container.

### TESTS (added)

- Declared `merge` and a child that contains only an older head of the parent ⇒ a merge commit or an explicit
  refusal with a reason; never `squash`.
- A PR (any base) whose head contains an older head of the parent, with no method declared ⇒ detected as a
  container; method `merge`.
- A declared method the tool will not use (for example `merge` where the repository disallows merge commits) ⇒ STOP
  before any merge call, with the reason printed; never a different method.

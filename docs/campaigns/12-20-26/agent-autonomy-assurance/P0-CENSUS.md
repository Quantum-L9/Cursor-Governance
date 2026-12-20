# Agent autonomy, assurance and protocol convergence: P0 census and first findings

Campaign `l9-agent-autonomy-assurance-convergence-2026-12-20`. One coding agent
executes P0 to P8 in order; the Founder is acting CTO. This file records what
was observed on 2026-12-20, with the source of each fact. It grants nothing and
changes no gate. Statuses use the campaign's own vocabulary: QUALIFIED,
NOT_QUALIFIED, BLOCKED, NOT_APPLICABLE_WITH_PROOF, IN_PROGRESS.

## Founder decisions recorded for this run (2026-12-20)

1. Cursor qualification is attempted unless the environment prevents it.
2. The 2026-12-18 auditor hold is lifted for the two pilot pull requests only.
   The coding agent launches no auditor.
3. Per-task branches `agent/claude-code/<task>` are allowed in the six writable
   repositories, started with `ops/scripts/agent_worktree_start.sh` and
   published with `make pr`.

## B01: refs, pins and protections (QUALIFIED)

Remote `main` equals the pack's pinned commit in all eleven repositories
(`gh api repos/<o>/<r>/commits/main`, 2026-12-20):

| Repository | main |
|---|---|
| .github | `218057b03a76` |
| Cursor-Governance | `78165e3878aa` |
| l9-ci-core | `1456918879ad` |
| l9-ci-sdk | `85b47988ba97` |
| l9-conformance | `7115e2e74384` |
| l9-harness | `2849072d14ab` |
| l9-assurance | `58d78b658f34` |
| l9-ci-debt-intelligence | `d458c1fd255d` |
| l9-ci-debt-resolver | `2bb85f22eea2` |
| l9-ci-debt-lsp | `cfab42659685` |
| l9-pr-repair | `30883a5ed77c` |

Branch rules on `main` (`gh api repos/<o>/<r>/rules/branches/main`): every
writable repository runs the organization required workflow
`l9-ci-core/.github/workflows/org-ci.yml@main` and requires the status
`Analyze (central Core)`. Cursor-Governance also requires `Lint and Type Check`,
`Test Suite`, `Root-file append-only gate`, `governance-self-check` and
`repo-hygiene`. l9-ci-sdk also requires `Lint, type-check, test, coverage`. No
repository requires an approving review.

`ops/config/merge-authority.json` reads `"enforcement": "disabled"`. This
campaign merges nothing unless the Founder asks for a named pull request.

## B02: open pull requests that overlap the campaign (QUALIFIED)

None was opened by this campaign, so none is pushed to by it.

| Pull request | Subject | State | Campaign relation |
|---|---|---|---|
| l9-ci-core #696 | register l9-ci-sdk in PR test scope, shadow | ready, clean | P1 scope cohort; sequence after it |
| l9-ci-core #698 | scope and age bound every receipt-reuse path | ready, clean | P1 rows C05 to C07; sequence after it |
| l9-ci-core #699 | evaluate one pull request's Analyze receipt independently | draft | P2 per-PR shadow; sequence after it |
| Cursor-Governance #2221 | one pytest run per pull request | draft, behind | P1 row C10 for Cursor-Governance |
| Cursor-Governance #2240 | command-center read-only MCP access | ready | P3 optional read surface |
| Cursor-Governance #2242 | projection binding to the admitted head | ready, checks unstable | none |
| l9-ci-sdk #207 | scan-scope evidence, marked do not merge | open | none |

l9-conformance, l9-harness and l9-assurance had no open pull request before
this campaign.

## B03: independent reviewer route (WAIVED by the Founder for the pilots)

The existing route is real and already gated in code:

- Law: `CANONICAL_LAW.md` §6.2.22 admits a tests-only contribution to the
  lane's own pull request only when identity, assignment, authorization and
  evidence all agree, and says a self-declared role acquires nothing.
- Gate: `ops/autonomy/first_publication_gate.py` (`_verified_auditor_tests`,
  kind `auditor_contribution`) admits only new `tests/**/test_*.py` from an
  auditor that a CTO registered in the committed `cto-grants.json` at the
  remote's own `main`, holding an assignment receipt.
- Mode: `governance/auditor-mode/MODE.yaml` forbids auditing a change the same
  session produced.

So a pilot red criterion needs a registered auditor in a separate session,
which the coding agent can neither register nor launch. On 2026-12-20 the
Founder ruled "Waive auditor" for this campaign's pilots. Consequences, stated
so the waiver is never read as a pass:

- Rows L02, L03, the independent half of H01 to H05, and V01 to V06 are
  NOT_QUALIFIED: no independent red-to-green proof exists.
- No audit gate, verdict rule or merge control is changed by this campaign.
- P6 (auditor contraction) and P7 (CTO contraction) are not executed, because
  their precondition is independent equivalence proof on both hosts.

## B04: baseline observations

### CI class promotion, Cursor-Governance and l9-ci-core (HOLD, genuine)

Source: l9-ci-core run 50626851407, job 156216611501, and tracking issue
l9-ci-core #421 as scanned 2026-12-20T12:45:07Z.

- Cursor-Governance: 5 docs-classed runs, 5 clean, 4 distinct clean docs pull
  requests, 0 mismatch, 0 unknown, window 27.8 h. Threshold is 48 h and 10.
- l9-ci-core: 0 docs-classed runs.
- Decision: HOLD. Only real elapsed time and real docs pull requests can move
  it. Nothing is padded.

### Finding F1: the "base-unavailable" fallbacks are historic (already satisfied)

The pack asked for base availability to be repaired first, on the strength of
"51 base-unavailable fallbacks". Evidence that this is already repaired:

- `tools/pr_class.py` `_base_commit` fetches a base the clone lacks before
  classifying (CI-CLASS-BASE-FETCH, 2026-12-02). After that change the reason
  `base <sha> is not in this clone` can only follow a fetch that succeeded
  without yielding the commit.
- In issue #421 all 51 (and l9-ci-core's 8) sit in the snapshot's folded
  aggregate. None of the individually listed recent runs is a fallback.
- `tools/shadow_mismatch.py`: `COUNTED = ("clean", "mismatch", "unknown")`.
  The retirement step moves only counted verdicts to "prior rules" when the
  rules change, so a fallback recorded since the 2026-12-02 back-read start is
  carried forever in the current row. The exit criterion does not read the
  fallback count.
- Sampled Organization CI runs in Cursor-Governance from 2026-12-18 (three
  pull-request runs, three merge-queue runs) show no fallback reason.

Disposition: already satisfied. Residual: the report row presents a lifetime
fallback tally beside a windowed count, which is what misled the baseline.
Owner l9-ci-core, reporting only; no promotion decision depends on it.

### Nightly Assurance shadow (run 50612203896, job 156182507023)

Aggregate: agreement 17, disagreement 0, inconclusive-evidence 11. For the
campaign's in-scope subjects:

| Subject | Result | Cause |
|---|---|---|
| l9-ci-sdk, l9-conformance, l9-harness, l9-ci-debt-*, l9-pr-repair | agreement | L9.CI.TESTS pass, receipt verdict pass |
| .github | agreement, fail | read-only owner; not this campaign's to change |
| l9-assurance | indeterminate, CONTROL_EVIDENCE_ERROR | Finding F2 |
| Cursor-Governance | indeterminate, CONTROL_EVIDENCE_ERROR | Finding F3 |

The chain itself behaves correctly in both indeterminate cases: Core's receipt
says `verdict.result: incomplete` with `collection_complete: unsatisfied`, the
SDK (`l9_ci/integration/tests_observation.py` `receipt_tests_status`) projects
that as status `error`, and Assurance (`controls/evaluate.py`) refuses to call
an errored observation a pass. No threshold or trusted range needs changing.

### Finding F2: l9-assurance receipt incomplete by 19 tests (fix published)

Three modules under `tests/cross_repo/` called `pytest.skip` at module level
when `l9_ci` was not importable. That stops collection, so 19 expected tests
were never collected (receipt artifact 17360646344: expected 129, collected
110). Fixed at the owner in l9-assurance #79: the modules set a skip marker, so
the tests are collected and each reports skipped; required mode still raises.
Local proof: without the SDK 42 passed and 19 skipped; with the SDK in required
mode 61 passed; required mode without the SDK gives 3 collection errors.
Qualification needs the next nightly after merge.

### Finding F3: Cursor-Governance receipt incomplete by 726 tests (routed, policy conflict)

Receipt artifact 17361867857: expected 13790, collected 13064. Classified from
the receipt's own missing list:

| Count | Location | Why the nightly `test` phase does not report it |
|---|---|---|
| 523 | `environment/program-execution/**` (adapters, campaigns, compiler, core, integrations, mission, peer_execution) | kept off the recursive root run on purpose: `CANONICAL_LAW.md` "Program Execution test roots run in the bounded PR selection (2026-12-03)" item 3 |
| 58 | `_archived` trees under `skills/`, `ops/secrets/`, `commands/` | `pyproject.toml` `norecursedirs` |
| 54 | `skills/*/scripts/**` | owned by the `skill-contracts` suite, which runs its own scripts, not pytest |
| 47 | `docs/campaigns/cg-drain-12-16/evidence/**` | `pyproject.toml` `norecursedirs` (`docs`) |
| 38 | `environment/agents/generated-data/tests` | `subagent-generated-data-wave3` suite, a custom runner |
| 6 | Program Execution controller template tests | `program-execution-controller` suite, run file by file outside pytest |

Two statements of record disagree. Core declares for this repository the roots
`tests/**`, `**/tests/**`, `**/test_*.py`, `**/*_test.py` and its contract says
nothing narrows that set (`l9-ci-core/docs/analyze-receipt.md`). This
repository's law keeps most Program Execution tests out of the root run, and
its configuration excludes archived trees and `docs`. Each is deliberate, so
neither is a defect to patch: it is a policy conflict. Disposition: routed to
the Founder as one decision (below). Until it is made, L9.CI.TESTS stays
indeterminate for Cursor-Governance and its enforcement stays HOLD; nothing
was skipped, deleted or allowlisted to make the counts agree.

Decision needed, either:

1. Core's declared roots for Cursor-Governance name only the roots its full
   suite is meant to collect (owner l9-ci-core `.l9/pr-classes.json`), or
2. Cursor-Governance's nightly `test` phase collects the Program Execution
   roots and reports the custom-runner suites through pytest (owner
   Cursor-Governance; amends the 2026-12-03 law section).

## Host surfaces

- This run is Claude Code hosted (`CLAUDE_CODE_REMOTE=true`, entrypoint
  `remote_mobile`).
- The container holds a `claude` binary; not exercised as a CLI surface
  (H03 NOT_QUALIFIED, untested).
- The container holds no Cursor runtime. The Founder runs
  `CURSOR-QUALIFICATION-PROMPT.md` in Cursor; rows H01 and H02 are BLOCKED
  until that result exists.
- `governance/host-bindings/cursor.yaml` and `claude-code.yaml` say nothing
  about pull-request activity. `ops/autonomy/surface_profile.yaml`
  (`post_push.pr_watch: subscribe_pr_activity_events_only`) states that GitHub
  events wake the session; that is witnessed below for hosted Claude Code only.

## Hosted Claude Code witness (rows H04, R02; partial L01)

| Field | Evidence |
|---|---|
| Host | Claude Code hosted, governance `main@78165e3`, resumed three times by worker restart |
| Pull request | l9-assurance #79, base `58d78b6`, head `00bb5f8` |
| Subscription | `subscribe_pr_activity` accepted 2026-12-20T15:50:27Z |
| Events delivered to the idle session | four bot review comments at 15:51:24Z; `check_suite.completed` at 15:53:41Z; own-reply echoes at 15:55:49Z |
| Action without relay | read each comment, judged it a false positive against the code, replied on each thread (comments 4993764952, 4993765062, 4993765193, 4993765312) and resolved all four through `pulls/79/ccr/comments/<id>/resolve` |
| Evidence read directly | Organization CI run 50646297308, receipt artifact 17374003323: verdict pass, collection complete, 19 of 19 |
| Second pull request | Cursor-Governance #2243, `check_suite.completed` delivered 16:14:20Z after a session restart |
| CTO or operator relays | 0 |
| Not shown | a red CI event repaired by a pushed fix (no check failed on either pull request), so L01 is NOT_QUALIFIED; duplicate, stale and untrusted-event rows L04 to L08 not exercised |

## Owner test witnesses (fixture level, not live operation)

| Rows | Repository at commit | Command scope | Result |
|---|---|---|---|
| C05 to C09, C04 logic | l9-ci-core `1456918` | `tests/tools/test_receipt_reuse.py`, `test_analyze_receipt.py`, `test_pr_class_promotion.py`, `test_pr_test_scope.py`, `test_pr_test_scope_collection.py`, `test_shadow_mismatch.py` | 323 passed, 281 subtests |
| A01 to A05 | l9-assurance `58d78b6` | `tests` | 177 passed, 3 module skips (the F2 defect) |
| A06, A07 | l9-conformance `7115e2e` | whole suite | 391 passed |
| A08 | l9-harness `2849072` | whole suite | 187 passed |

These prove tested behavior on the pinned commits. They do not prove a live
reuse on a real pull request, an admitted Conformance receipt for a campaign
subject, or a Harness replay of campaign evidence.

## Stage status

| Stage | Status | Note |
|---|---|---|
| P0 | QUALIFIED except B04 | B01, B02 qualified; B03 waived by the Founder; latency and relay baselines not measured |
| P1 | NOT_QUALIFIED | F1 already satisfied; class promotion HOLD on real time and volume; C01 to C03 and C10 not exercised on live pull requests; l9-ci-core #696, #698, #699 still open under their own owner |
| P2 | NOT_QUALIFIED | F2 fixed in l9-assurance #79, awaiting merge and the next nightly; F3 routed as a policy conflict |
| P3 | NOT_QUALIFIED | hosted Claude Code reads checks, artifacts and threads directly (witness above); no change made to the readiness report; Cursor untested |
| P4 | NOT_QUALIFIED | direct event to action shown on review threads; no red CI repair; reviewer rows waived |
| P5 | BLOCKED | Cursor run pending; CLI untested |
| P6, P7 | NOT_STARTED, will not run | precondition (independent equivalence on both hosts) is absent; every existing gate stays |
| P8 | NOT_STARTED | final report follows the Cursor result |

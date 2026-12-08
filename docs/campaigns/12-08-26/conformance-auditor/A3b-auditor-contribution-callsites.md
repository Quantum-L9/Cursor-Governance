# A3b — Wire the auditor contribution decision into publication (SPEC)

Campaign `conformance-auditor-2026-12-08`, lane A3b, CTO session
`session_01X2K62GWdheSYeusfD9UQQJ`. Builder session `session_01X2K62LPPVghdKyumpmzNSn`.
Base `origin/main` `0f0cc434feaf26e8e7e8cccfe2934e7362587f08` (A3 phase 1, #1637, merged).

**One-time exception to one-PR-per-lane (master ruling CA-Q5, CTO ANSWER M-A3-10).** Lane A3
shipped in two pull requests: #1637 (phase 1, merged) and this one (phase 2). The exception
covers this split only and sets no precedent.

Governing projection: `l9.projection/coding-agent-execution@1`, bundle `acbd296b0714`,
`Quantum-L9/.github` `aa10386465ed4945be11b1ce4c37678c8219fd39` (mode ACTIVE,
`ADMITTED_AND_CURRENT`). Cited: L9-AUTH-001, L9-ADMISSION-001, L9-COORD-001,
L9-UNKNOWN-001, L9-VALIDATION-001, `l9.contract/independent-audit@1`,
`l9.contract/evidence-and-receipt@1`.

Status: **implemented and INERT (master ruling CA-Q7, CTO ANSWER M-A3-14).** The decision
additionally requires a host-attestation capability (`session_role.host_attestation`). That
capability does not exist yet, so every assignment decision, and with it every contribution
admission, denies with `HOST_ATTESTATION_UNAVAILABLE`. **This PR does not retire
placeholder-first**; #1484 and #1266 stay open, and the blocker is #1623 (extended). Tests that
exercise the admit path patch the capability in-process and are labelled as the future path. The
INERT tests prove that, unpatched, complete valid evidence is denied.

GATE-FX #1620 has merged. Its `assignment_store_decision` protects `$HOME/.l9/cto/assignments`
as the hook process sees `HOME`, while the decision reads `<account home>/.l9/cto/assignments`.
These are the same directory when the hook's `HOME` is the account's home
(`test_the_store_the_binding_gate_protects_is_the_one_the_decision_reads`). When they differ, the
protected store is not the one read: UNKNOWN, reported (§5 item 6).

## 1. What phase 1 left unwired

Phase 1 (#1637) shipped, in `ops/autonomy/session_role.py`:

- `assignment_decision(lane_pr)`: the session is that PR's assigned auditor, re-derived from
  the host transcript (A3 SPEC §2.4, audit F1 fix).
- `contribution_scope_reasons(changes, read_bytes)`: only added, collected `tests/**/test_*.py`
  that do not skip or neutralise themselves.

Nothing calls them, so the ADR-0052 file-scope check still refuses every new file on an open PR,
and placeholder-first (`AGENTS.md:2750-2777`, #1484, #1266) remains the only route.

## 2. One decision, three call sites

### 2.1 The decision (`first_publication_gate.contribution_admission`)

```
contribution_admission(root, branch, remote="origin") -> {
  "admitted": bool, "reasons": [str], "pr": "<owner>/<repo>#<n>",
  "remote_tip": "<sha>", "contributed": [paths]}
```

Computed from the repository and GitHub at call time. Any value it cannot read is a reason, so
the result is not admitted (L9-UNKNOWN-001):

1. **PR identity:** the open PR for `branch` over REST (`pulls?head=`) and its complete file
   list (every page, as `_rest_open_pr_files`). An unreadable or partial list denies.
2. **Remote tip:** `_remote_branch_rev`; the diff is `git diff --name-status -M <tip>..HEAD`,
   restricted to files the branch changes against `origin/main` (as `_scope_expanding_files`).
3. **Contribution scope:** out-of-footprint, non-generated changes go through
   `contribution_scope_reasons`, with bytes read from `HEAD` (`git show HEAD:<path>`).
4. **Implementation untouched:** an in-footprint change is admitted only if it is a test path
   that is already auditor-authored (`session_role.auditor_authored`). Any other in-footprint
   change (product code, config, a builder test) is a reason.
5. **Identity + assignment:** `session_role.assignment_decision("<owner>/<repo>#<n>")`.
6. **Current coordinates:** the remote tip is read again at the end; if it moved, the result is
   `remote head moved during evaluation; re-evaluate` and not admitted.

A CLI mode `first_publication_gate.py contribution --root <ws> --branch <b> [--remote origin]`
prints that JSON and exits 0 only when admitted. It is the only interface the shell call sites
use.

### 2.2 Raw push (`first_publication_verdict`, PreToolUse plane)

Where `_scope_expanding_files` returns a non-empty list today, the verdict denies. After A3b:
if, and only if, this session holds an assignment receipt (`session_role.assignment_path` of the
current host session exists), `contribution_admission` decides instead. Admitted → the push is
in scope. Not admitted → deny, naming the reasons. A session without a receipt (every builder)
gets exactly today's denial (CA-Q3 Q2).

### 2.3 Publisher (`open_pr_after_gate.sh`, `_push_with_bounded_recover`)

Before every push attempt, after `_refuse_push_to_queued_pr` and so also on the bounded-recover
retry after fetch and merge: when `pr_number` is set and the session holds a receipt, run the
CLI. Not admitted → `FAIL`, nothing pushed. A session without a receipt sees no change (CA-Q3
Q2; the general gap is #1616, not fixed here).

A tip that moves between the check and the push makes the push non-fast-forward; the existing
recover path fetches and merges, and the loop re-runs the decision on the new tree. A stale
decision is therefore never reused (L9-ADMISSION-001).

### 2.4 Expected-red (`run_pr_gate.sh`, `_gate_run_pytest`)

Scoped per CA-Q3 Q3. Only when the scoped pytest run fails **and** the session holds a receipt
**and** `contribution_admission` admits **and** every newly contributed test file:

- runs with exit 1 (tests failed), never 2/3/4/5 (collection error, interrupt, usage, nothing
  collected): a broken file is not a criterion;
- while the same scoped run with every contributed file `--ignore`d exits 0: the failure is
  confined to the contributed criteria.

Then the stage prints `EXPECTED-RED: <files> fail on this head (implementation REJECTED;
criterion contributed)`, writes no PASS gate receipt (`.l9/pr/gate-receipt.json` is not
reusable for this tree), and lets publication proceed. CI on the PR stays red. Nothing is marked
green, nothing is skipped, and no merge gate is waived. Every other failure fails the stage as
today.

## 3. Negative controls (advisory source §10, M-A3-4)

`tests/ops/autonomy/test_auditor_contribution_publication.py` drives
`first_publication_gate.first_publication_verdict` and `contribution_admission` against a real
git repository with a bare remote. Only the GitHub REST reads are stubbed.

| Witness | Expected |
|---|---|
| assigned auditor adds a new `tests/**/test_*.py` to its lane PR | admitted; raw push allowed |
| builder (no receipt) adds the same file | today's ADR-0052 denial, unchanged |
| builder self-registered as auditor, no receipt | denied |
| receipt + transcript the builder wrote (M-A3-4, audit F1) | denied |
| valid auditor, receipt assigns another PR | denied |
| auditor adds product code, or modifies an in-footprint implementation file | denied |
| auditor adds `conftest.py` / `pytest.ini`, or a test that skips itself | denied |
| remote tip moves during evaluation | not admitted; re-evaluated |
| PR file list unreadable | denied (unknown is not admission) |
| intentionally failing contributed test | admitted for publication; it still fails (implementation REJECTED) |

Shell-level tests run the real shell functions:

- `tests/ops/autonomy/test_open_pr_after_gate_contribution.py` covers the publisher. A session
  with no receipt is unchanged. Admitted pushes. Refused or failed (1, 2, 127) pushes nothing. A
  retry after a rejected push is judged again. No PR number means no decision.
- `tests/ops/autonomy/test_run_pr_gate_expected_red.py` covers expected-red, with real pytest per
  file. Admitted plus failing gives expected-red. Each of these stays red: no receipt, refused,
  broken file (collection error), passing file, failure outside the contribution, nothing
  contributed. A structural check confirms the end of the gate writes no PASS receipt and no
  latch.

## 4. Non-goals

No law text (A2), no launch role (A1), no verdict or ready check (A4), no auditor registry, no
second publisher, no raw-push exception for builders, no change to the general `make pr`
footprint gap (#1616). #1484 and #1266 close only when this PR merges and a real auditor
contribution has published through it.

## 5. Residual gaps (deny / UNKNOWN; none weakened)

1. **Store integrity rests on GATE-FX #1620.** Until `assignment_store_decision` protects the
   receipt store, a session that can write the host transcript and the receipt directly could
   construct admissible evidence. The F1 fix confines the reader to the host's own transcript,
   which narrows this but does not close it. This PR must not merge before #1620.
2. **"Registered CTO" is checked as equality** (A3 SPEC §6 gap 2): UNKNOWN, reported.
3. **Evidence locations: fixed (audit F1 at `955a77f`).** The decision runs in processes the
   agent launches, so the agent sets `HOME`, `L9_SESSION_ROLE_DIR` and
   `L9_SESSION_ASSIGNMENT_DIR`, and a complete forged set built in such a tree was admitted. The
   observer and the decision now read the role record, the receipt store and the host transcript
   only under the account's home from the password database (`account_home.account_home`, the
   anchor the merge-authority stores use), never from `HOME` or an override
   (`session_role.evidence_role_path`, `evidence_assignment_path`, `host_transcript(sid,
   _account_home())`). Witness:
   `test_a_contribution_forged_in_a_relocated_home_is_not_admitted`. The session id is still
   process environment, but a session id names nothing outside the account's own tree.
5. **UNKNOWN: a model-invoked observer is indistinguishable from the host's (CTO-QUESTION).**
   `session_role.observe_assignment` is a Python function any process in the container can call,
   and the real host transcript under `~/.claude/projects` is model-writable. #1620 protects the
   receipt store only against command text that names it. So a session could append forged
   tool-call lines to its own host transcript and call the observer in-process to write a
   matching receipt. Nothing in this repository can tell a host-invoked observer from a
   model-invoked one; only server-side evidence the model cannot reach would. This precludes a
   PASS claim for identity strength beyond "as strong as the container's file integrity". It is
   reported, not worked around.
4. **The general `make pr` footprint gap stays open** (#1616). A3b only adds a decision for
   receipt-holding sessions and changes nothing for others (CA-Q3 Q2).
6. **Store root alignment rests on the hook's `HOME`.** `coding_agent_binding_gate.assignment_store_roots`
   (#1620) derives its root from `Path.home()` in the hook process. That file is outside this
   lane, so the account-derived root is not added there. Equal in the host case; UNKNOWN otherwise.


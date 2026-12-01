# Lane MQ-a: `stack_safe_merge.py` queue fixes

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`. Released for build by the master's GATE of 2026-12-01 (operator decision M10, "MQ: confirmed": MQ1 merge method MERGE; MQ2 orphan queue ref deleted by the operator; MQ3 `stack_safe_merge.py --queue/--run` is the sole sanctioned enqueue; the operator activates the queue last).
- Order: after G34 merges (same file, one writer). MQ-f follows this lane on the same file.
- Source: merge-queue readiness audit, `facts/merge-queue-readiness.md` (reported by the memory master, not verified by us). Function line numbers checked on `main` @ `78cc3748`: `select_merge_method` 471, `queue_state` 768, `disarm_call` 837, `dequeue_call` 850, `admit_for_queue` 936, `_withdrawn` 988, `withdraw` 1001, `main` 1163.

## Objective

The queue path of `ops/autonomy/stack_safe_merge.py` reports what actually happened and uses the declared merge method.

1. Dequeue is honest: on a surface where the REST call (`DELETE …/ccr/auto_merge`) does not remove a PR from the queue, `withdraw` re-reads the queue and reports `DEQUEUE_UNSUPPORTED` (non-zero exit), never success.
2. `_withdrawn` does not treat `queued=None` as withdrawn: `pulls/{n}.auto_merge` is null while a PR sits in a merge queue. Unknown queue membership is unknown, not withdrawn.
3. `queue_state` reads the whole issue timeline (paginated `per_page=100&page=N` until empty) and re-reads once before a decision.
4. Every `MERGED` record carries `merge_commit_sha` and `merged_by`, read back from the API.
5. `--run` on the queue path prints one top-level status line (`QUEUED`, `MERGED`, `REFUSED <reason>`, `DEQUEUE_UNSUPPORTED`) as the last line of output.
6. `admit_for_queue` goes through `select_merge_method`: a queue whose method is SQUASH never squashes a stack parent. The parent is refused with the reason, and the same rule applies as on the direct path.

## Paths (exclusive)

- `ops/autonomy/stack_safe_merge.py` (builder)
- `tests/ops/autonomy/test_stack_safe_merge_queue.py` (new; auditor writes it first; the builder never edits it)

## Tests first (auditor)

One failing case per objective item, through the module's existing seams with the `gh` transport mocked. Red evidence is recorded against `origin/main` before the builder starts.

## Non-goals

G34's rules check (kept as is); G02's declared-method and stacked-child design (G02 builds on this); `cto_train.py` (MQ-b); `merge_gate.py` (MQ-c, G19).

## runtime-impact

Every session on the account runs this tool. After merge, the only queue-path behaviour that changes is that the tool now reports failures it used to report as success. A session that relied on a silent dequeue sees `DEQUEUE_UNSUPPORTED`. The direct (non-queue) merge path is unchanged apart from the added `merge_commit_sha`/`merged_by` fields.

## What breaks if the queue is activated without it

A dequeue reports success while the PR stays queued. A queued PR reads as withdrawn. A long timeline is misread. Merge records lack their sha. Queue `--run` gives no status. A stack parent can be squashed.

## Amendment 2026-12-01: non-queue merging stays byte-identical

Operator constraint (2026-12-01, verbatim, binding on MQ-a/b/c/e/f and G34): "it's important to NOT break merging without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other repo's stay as they are".

1. Queue detection is per repository and base branch, read live.
2. A non-queue base behaves byte-identically to today. `--queue` on a non-queue base refuses: no silent fallback, no auto-merge.
3. A detection failure fails closed for that one merge only.
4. MQ-c denies enqueue routes only.
5. Regression fixtures for every non-queue repository shape (organization rules only: CEG, Constellation.Gate, .github, Gate_SDK; l9-ci-core; EIE; l9-ci-sdk strict with two checks; Cursor-Governance strict with several checks and no queue) give identical decisions and merge calls before and after; the auditor generates the expected values from the pre-change tree.
6. G34: on a non-strict base, behind plus `mergeable`/`unstable` still merges (fixture).
7. Only the operator activates the queue, on Cursor-Governance `main` only ([runbook](../facts/merge-queue-activation-runbook.md)).

## Amendment 2026-12-01: fixture table approved (master, 20:57Z)

Approved for build once G34 (#1302) merges. Fixtures come from the master's live rule reads at 2026-12-01T19:59:33Z
(classic protection 404 on all seven repositories; organization ruleset 21895545 everywhere). Expected values: run the
pre-MQ-a `stack_safe_merge.main --run` (with G34) under G34's fake `gh`; each fixture records exit code, status,
reason, the selected merge method, and the ordered `gh` write calls. Cross-cutting cases: a workflow run in progress
with the contexts green and `blocked`; required check on page 2; duplicate and superseded runs; `--head-sha` mismatch;
draft, closed, merged; `mergeable` null or `dirty`; feature-branch base; skipped passes, neutral and absent refuse;
unreadable rules refuse; the existing base set (clean, stacked child, long-lived head, dead base). Open finding: if the
pre-MQ-a tree merges on "workflow in progress, contexts green", that is a CTO-QUESTION, not a fixture to build to.

## Amendment 2026-12-01: auditor tests (lane-g, red-first)

Written by the auditor (lane-g) per the master's approved table. Two modules, each carried verbatim
below because a red test cannot pass the `make pr` gate on its own (the G31/G33/G34 practice). The
builder creates both files byte-for-byte from these blocks and never edits them; the auditor diffs
them at the builder's head.

**Test file name (CTO-QUESTION, raised).** "Paths (exclusive)" names
`tests/ops/autonomy/test_stack_safe_merge_queue.py` as new, but that file already exists on `main`
(the queue-mode suite with its `merge_gate` admission cases). Overwriting it would delete coverage. The
auditor's red tests therefore go in a new file, `tests/ops/autonomy/test_stack_safe_merge_queue_mqa.py`,
and the existing file stays read-only for the builder and green. Builder write paths become:

- `ops/autonomy/stack_safe_merge.py` (the fix)
- `tests/ops/autonomy/test_stack_safe_merge_queue_mqa.py` (verbatim, red first)
- `tests/ops/autonomy/test_stack_safe_merge_nonqueue_fixtures.py` (verbatim, green before and after)

**Pre-MQ-a tree.** G34 (#1302) had not merged when this was written, so "pre-MQ-a" is #1302's head
`66f3b75ad4db11bee0b1dc8729f190c6e7bf57d7` (G34 on `main` `a60a2abd`). The builder starts after #1302
merges; both modules assume G34 is present. On `main` without G34 the fixture module fails by design
(it pins G34's decisions).

### Results on the pre-MQ-a tree (`66f3b75a`)

| module | result |
|---|---|
| `test_stack_safe_merge_queue_mqa.py` | **12 failed, 4 passed** (every objective item red on its own assertion; the 4 controls pass) |
| `test_stack_safe_merge_nonqueue_fixtures.py` | **33 passed** (32 pinned cases + the completeness check) |
| `tests/ops/scripts/test_core_contract.py::test_no_functional_file_carries_the_literal_name` with both files present | 1 passed (the Core check name is read through `core_contract`) |

Red cases, by objective item: (1) `test_withdraw_reports_dequeue_unsupported_when_the_pr_stays_queued`
(today `UNBOUND_QUEUE_ENTRY`), `test_queue_run_exits_non_zero_with_dequeue_unsupported_last`;
(2) `test_unknown_membership_is_not_withdrawn`; (3) `test_queue_state_reads_every_timeline_page` (today one
page, `queued=None`), `test_queue_state_decides_on_a_re_read`; (4)
`test_queue_merged_record_carries_sha_and_merged_by`, `test_direct_merged_record_carries_merged_by`;
(5) `test_queue_run_prints_one_status_line_last` [merged, queued, dequeue-unsupported, refused]; (6)
`test_squash_queue_refuses_a_stack_parent`. Controls: `test_known_removal_is_still_withdrawn`,
`test_merge_queue_admits_a_stack_parent`, `test_squash_queue_admits_a_leaf`,
`test_queue_on_a_non_queue_base_refuses_without_enqueue` (amendment item 2, already true today).

A fix was NOT prototyped by the auditor for this lane; satisfiability of the six items was checked by
reading the seams each case drives, not by running a fix.

### How the fixtures were generated

Each case runs `stack_safe_merge.main --run` under a fake `gh` (every read served from the fixture,
every call logged) with authorization real and the merge-authority switch as shipped (`disabled`; the
root `conftest.py:149` forces `strict` for tests, so the module sets it back). The observed exit code,
record status, reason, method and ordered `gh` write calls were captured on `66f3b75a` and pinned
verbatim in `EXPECTED`. Repository shapes follow the master's reads of 2026-12-01T19:59:33Z as relayed
(lane-d's table): organization rules only (CEG, Constellation.Gate, .github, Gate_SDK), l9-ci-core, EIE,
l9-ci-sdk, Cursor-Governance without a queue. Context names other than the Core check are placeholders.

### Open findings: observed, NOT pinned (CTO-QUESTIONs)

1. **Workflow in progress, contexts green, `blocked`** (organization-only shape; a run of the required
   `org-ci.yml` workflow still `in_progress`, the Core context `success`, `mergeable_state` `blocked`):
   the pre-MQ-a tree **merges** (exit 0, `PUT …/merge`). G34 evaluates required contexts but not the
   organization `workflows` rule. Per the approved table this is a CTO-QUESTION, not a fixture to build to.
2. **Required check from the wrong app** (l9-ci-sdk; `sdk-check-b` is required with
   `integration_id: 15368`, but its run comes from app 99999): the pre-MQ-a tree **merges**. G34 matches
   contexts by name and ignores `integration_id`; a non-bypassing actor would be refused. Pinning it
   would pin a bug, so the case is excluded.

Pinned as today, recorded here so nobody reads them as endorsed: a **draft**, **closed** or
**already-merged** PR reaches the merge call (the tool does not check `state`/`draft`; GitHub refuses),
and **`mergeable: null`** merges. A **`dirty`** PR is attempted on REST, then on the CLI, and exits 1
(GitHub refuses both).

### TEST (verbatim: create `tests/ops/autonomy/test_stack_safe_merge_queue_mqa.py`)

```python
"""MQ-a: the merge tool's queue path reports what happened and uses the declared method.

One failing case per objective item of ``lanes/MQa_QUEUE_TOOL_FIXES.md`` (red against the pre-MQ-a
tree, G34 #1302 at ``66f3b75ad4db11bee0b1dc8729f190c6e7bf57d7``), plus controls that pass before and
after. Every GitHub read and write goes through the module's own seams (``_gh_rest_json``,
``_rest_only``, ``queue_state``, ``enqueue_call``, ``dequeue_call``, ``disarm_call``, ...), so no
network is touched and no real queue is entered.

1. A dequeue that does not remove the PR is reported as ``DEQUEUE_UNSUPPORTED``, never success.
2. Unknown queue membership (``queued=None``) is not "withdrawn".
3. ``queue_state`` reads the whole issue timeline and re-reads once before deciding.
4. Every ``MERGED`` record carries ``merge_commit_sha`` and ``merged_by`` read back from the API.
5. ``--run`` on the queue path ends its output with one status line.
6. A SQUASH queue never squashes a stack parent: admission goes through ``select_merge_method``.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import stack_safe_merge as ssm  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
PR = "53"
A = "a" * 40
B = "b" * 40
MERGE_COMMIT = "e" * 40
STATUS_WORDS = ("QUEUED", "MERGED", "REFUSED", "DEQUEUE_UNSUPPORTED")


def _authorized(repo: str, pr: str, sha: str, **_: Any) -> dict[str, Any]:
    return {"status": "AUTHORIZED", "repo": repo, "pr": int(pr), "head_sha": sha, "reason": "ok"}


@pytest.fixture
def queue_base(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """A queue-protected ``main`` with a granted, board=merge leaf PR at head A."""
    calls: dict[str, Any] = {"enqueue": 0, "dequeue": 0, "disarm": 0}
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(ssm, "_unbound_ledger_path", lambda: tmp_path / ssm.UNBOUND_LEDGER_NAME)
    monkeypatch.setattr(ssm, "QUEUE_POLL_SECONDS", 0)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(
        ssm,
        "queue_rule",
        lambda repo, base, pr="": {"type": "merge_queue", "parameters": {"merge_method": "MERGE"}},
    )
    monkeypatch.setattr(ssm, "authorization_status", _authorized)
    monkeypatch.setattr(ssm, "board_verdict", lambda repo, pr: {"board": "merge"})
    monkeypatch.setattr(ssm, "live_head_sha", lambda repo, pr: A)
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        ssm, "long_lived_head", lambda repo, pr, head: {"long_lived": False, "reasons": []}
    )
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [])

    def _count(name: str):
        def call(*args: Any, **kwargs: Any) -> None:
            calls[name] += 1

        return call

    monkeypatch.setattr(ssm, "enqueue_call", _count("enqueue"))
    monkeypatch.setattr(ssm, "dequeue_call", _count("dequeue"))
    monkeypatch.setattr(ssm, "disarm_call", _count("disarm"))
    return calls


def _states(monkeypatch: pytest.MonkeyPatch, *states: dict[str, Any]) -> None:
    """``queue_state`` answers these in order, repeating the last one."""
    seq = list(states)

    def _state(repo: str, pr: str) -> dict[str, Any]:
        return dict(seq.pop(0) if len(seq) > 1 else seq[0])

    monkeypatch.setattr(ssm, "queue_state", _state)


def _last_line(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1].strip() if lines else ""


# --- 1. a dequeue that does not dequeue is reported, never success ------------------------


def test_withdraw_reports_dequeue_unsupported_when_the_pr_stays_queued(
    queue_base, monkeypatch
) -> None:
    # REST surface: DELETE ccr/auto_merge returns success but the PR is still in the queue.
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    _states(monkeypatch, {"queued": True, "head": B, "armed": False, "merged": False})
    outcome = ssm.withdraw(REPO, PR, A, "head moved to " + B, observed_head=B)
    assert outcome["status"] == "DEQUEUE_UNSUPPORTED", outcome


def test_queue_run_exits_non_zero_with_dequeue_unsupported_last(
    queue_base, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    _states(
        monkeypatch,
        {"queued": True, "head": A, "entry_head": None, "armed": False, "merged": False},
        {"queued": True, "head": B, "entry_head": None, "armed": False, "merged": False},
    )
    code = ssm.main(["--repo", REPO, "--queue", f"{PR}@{A}"])
    out = capsys.readouterr().out
    assert code != 0
    assert _last_line(out) == "DEQUEUE_UNSUPPORTED", out


# --- 2. unknown membership is not "withdrawn" ---------------------------------------------


def test_unknown_membership_is_not_withdrawn() -> None:
    # pulls/{n}.auto_merge is null while a PR sits in a merge queue: armed=False says nothing.
    assert ssm._withdrawn({"queued": None, "armed": False}) is False


def test_known_removal_is_still_withdrawn() -> None:  # control
    assert ssm._withdrawn({"queued": False, "armed": False}) is True


# --- 3. the whole timeline, re-read once before a decision ----------------------------------


def _timeline_router(pages_per_read: list[list[list[dict[str, Any]]]], log: list[str]):
    """REST answers: pulls/{n}, and the timeline paged; each full re-read gets the next set."""
    reads = {"n": 0}

    def _get(path: str) -> Any:
        log.append(path)
        parsed = urllib.parse.urlsplit(path)
        if parsed.path == f"repos/{REPO}/pulls/{PR}":
            return {"head": {"sha": A}, "merged": False, "auto_merge": None}
        if parsed.path == f"repos/{REPO}/issues/{PR}/timeline":
            page = int((urllib.parse.parse_qs(parsed.query).get("page") or ["1"])[0])
            pages = pages_per_read[min(reads["n"], len(pages_per_read) - 1)]
            chunk = pages[page - 1] if page - 1 < len(pages) else []
            if not chunk:
                reads["n"] += 1
            return chunk
        raise RuntimeError(f"unexpected REST path {path}")

    return _get


def test_queue_state_reads_every_timeline_page(monkeypatch) -> None:
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    filler = [{"event": "commented"} for _ in range(100)]
    full = [filler, [{"event": "added_to_merge_queue"}]]
    log: list[str] = []
    monkeypatch.setattr(ssm, "_gh_rest_json", _timeline_router([full, full], log))
    state = ssm.queue_state(REPO, PR)
    assert state["queued"] is True, (state, log)


def test_queue_state_decides_on_a_re_read(monkeypatch) -> None:
    # The first full read is stale (removed); the re-read before deciding shows it re-added.
    monkeypatch.setattr(ssm, "_rest_only", lambda: True)
    stale = [[{"event": "added_to_merge_queue"}, {"event": "removed_from_merge_queue"}]]
    fresh = [
        [
            {"event": "added_to_merge_queue"},
            {"event": "removed_from_merge_queue"},
            {"event": "added_to_merge_queue"},
        ]
    ]
    log: list[str] = []
    monkeypatch.setattr(ssm, "_gh_rest_json", _timeline_router([stale, fresh], log))
    state = ssm.queue_state(REPO, PR)
    assert state["queued"] is True, (state, log)


# --- 4. MERGED records carry merge_commit_sha and merged_by ---------------------------------


def _merged_pull(monkeypatch) -> None:
    def _get(path: str) -> Any:
        if urllib.parse.urlsplit(path).path == f"repos/{REPO}/pulls/{PR}":
            return {
                "head": {"sha": A},
                "merged": True,
                "state": "closed",
                "merge_commit_sha": MERGE_COMMIT,
                "merged_by": {"login": "operator"},
            }
        raise RuntimeError(f"unexpected REST path {path}")

    monkeypatch.setattr(ssm, "_gh_rest_json", _get)


def test_queue_merged_record_carries_sha_and_merged_by(queue_base, monkeypatch) -> None:
    _merged_pull(monkeypatch)
    _states(monkeypatch, {"queued": False, "head": A, "armed": False, "merged": True})
    outcome = ssm.watch_step(REPO, PR, A)
    assert outcome is not None and outcome["status"] == "MERGED", outcome
    assert outcome.get("merge_commit_sha") == MERGE_COMMIT, outcome
    assert outcome.get("merged_by") == "operator", outcome


def test_direct_merged_record_carries_merged_by(monkeypatch, capsys) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        ssm, "long_lived_head", lambda repo, pr, head: {"long_lived": False, "reasons": []}
    )
    monkeypatch.setattr(ssm, "containing_prs", lambda repo, pr: [])
    monkeypatch.setattr(ssm, "dead_base", lambda repo, pr, long_lived_bases=(): None)
    monkeypatch.setattr(ssm, "authorization_status", _authorized)
    monkeypatch.setattr(ssm, "branch_rules_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    monkeypatch.setattr(ssm, "pr_base", lambda repo, pr: "main")
    monkeypatch.setattr(ssm, "_execute", lambda selection, delete_branch, head_sha="": 0)
    _merged_pull(monkeypatch)
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", A])
    out = capsys.readouterr().out
    assert code == 0, out
    record, _ = json.JSONDecoder().raw_decode(out.lstrip())
    assert record["status"] == "MERGED"
    assert record.get("merge_commit_sha") == MERGE_COMMIT, record
    assert record.get("merged_by") == "operator", record


# --- 5. --run on the queue path ends with one status line -----------------------------------


def _run_on_queue(queue_base, monkeypatch, capsys, outcome: dict[str, Any]) -> tuple[int, str]:
    monkeypatch.setattr(ssm, "dead_base", lambda repo, pr, long_lived_bases=(): None)
    monkeypatch.setattr(ssm, "branch_rules_refusal", lambda repo, pr, head: None)
    monkeypatch.setattr(ssm, "run_queue", lambda repo, items, **kw: [dict(outcome)])
    code = ssm.main(["--repo", REPO, "--pr", PR, "--run", "--head-sha", A])
    return code, capsys.readouterr().out


@pytest.mark.parametrize(
    ("outcome", "line"),
    [
        ({"status": "MERGED", "pr": 53, "granted_head": A}, "MERGED"),
        ({"status": "QUEUED", "pr": 53, "granted_head": A}, "QUEUED"),
        ({"status": "DEQUEUE_UNSUPPORTED", "pr": 53, "granted_head": A}, "DEQUEUE_UNSUPPORTED"),
        (
            {"status": "MERGE_PENDING", "pr": 53, "granted_head": A, "reason": "board is fix: red"},
            "REFUSED board is fix: red",
        ),
    ],
    ids=["merged", "queued", "dequeue-unsupported", "refused"],
)
def test_queue_run_prints_one_status_line_last(
    queue_base, monkeypatch, capsys, outcome, line
) -> None:
    _, out = _run_on_queue(queue_base, monkeypatch, capsys, outcome)
    assert _last_line(out) == line, out
    status_lines = [
        raw.strip() for raw in out.splitlines() if raw.strip().split(" ", 1)[0] in STATUS_WORDS
    ]
    assert status_lines == [line], out


# --- 6. a SQUASH queue never squashes a stack parent ----------------------------------------


def _queue_method(monkeypatch, method: str) -> None:
    monkeypatch.setattr(
        ssm,
        "queue_rule",
        lambda repo, base, pr="": {"type": "merge_queue", "parameters": {"merge_method": method}},
    )


def test_squash_queue_refuses_a_stack_parent(queue_base, monkeypatch) -> None:
    _queue_method(monkeypatch, "SQUASH")
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/parent", [54]))
    refusal = ssm.admit_for_queue(REPO, PR, A)
    assert refusal is not None, "a SQUASH queue would squash the stack parent #53"
    assert "squash" in str(refusal.get("reason", "")).lower(), refusal
    assert queue_base["enqueue"] == 0


def test_merge_queue_admits_a_stack_parent(queue_base, monkeypatch) -> None:  # control
    _queue_method(monkeypatch, "MERGE")
    monkeypatch.setattr(ssm, "_stacked_children", lambda repo, pr: ("fix/parent", [54]))
    assert ssm.admit_for_queue(REPO, PR, A) is None


def test_squash_queue_admits_a_leaf(queue_base, monkeypatch) -> None:  # control
    _queue_method(monkeypatch, "SQUASH")
    assert ssm.admit_for_queue(REPO, PR, A) is None


# --- non-queue amendment item 2: --queue on a non-queue base refuses --------------------------


def test_queue_on_a_non_queue_base_refuses_without_enqueue(queue_base, monkeypatch) -> None:
    monkeypatch.setattr(ssm, "queue_rule", lambda repo, base, pr="": None)
    refusal = ssm.admit_for_queue(REPO, PR, A)
    assert refusal is not None and "no merge_queue rule" in refusal["reason"], refusal
    assert queue_base["enqueue"] == 0
```

### TEST (verbatim: create `tests/ops/autonomy/test_stack_safe_merge_nonqueue_fixtures.py`)

```python
"""MQ-a: non-queue merging stays byte-identical (operator constraint, 2026-12-01).

"it's important to NOT break merging without que since it's repo specific and i'll add it to
Cursor-Governance ONLY to start and test - other repo's stay as they are" (operator, verbatim).

Each fixture runs ``stack_safe_merge.main --run`` on a base with no merge queue and pins what it
did: exit code, record status, reason, merge method and the ordered ``gh`` write calls. The
expected values were generated by running the pre-MQ-a tree (G34 #1302 at
``66f3b75ad4db11bee0b1dc8729f190c6e7bf57d7``, the merge tool as it stands before MQ-a) under this
module's fake ``gh``. MQ-a and every later merge-tool lane must keep them byte-identical; a change
here is a CTO-QUESTION, never a fix (lane spec ``lanes/MQa_QUEUE_TOOL_FIXES.md``).

Repository shapes are the master's live rule reads of 2026-12-01T19:59:33Z (classic protection
404 everywhere; organization ruleset 21895545 everywhere): organization rules only (CEG,
Constellation.Gate, .github, Gate_SDK), l9-ci-core, EIE, l9-ci-sdk and Cursor-Governance without a
queue. Context names other than the Core check are placeholders; only their shape (strict or not,
integration id, count) matters to the tool.

Seam: the ``gh`` executable. A fake ``gh`` on ``PATH`` serves every read from a fixture and records
every call. Authorization runs for real with the merge-authority switch as shipped
(``disabled``; no grant file), so a ``--head-sha`` that is not the live head is refused the way it
is today. Only
``_stacked_children`` is patched: the fixture names the open children directly.
"""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_contract  # noqa: E402
import stack_safe_merge  # noqa: E402

#: The organization's required Core check, read from the Core contract, never spelled here.
CORE_CHECK = core_contract.required_check_name()

PR = "53"
SHA = "a" * 40
OTHER_SHA = "f" * 40
BASE_SHA = "b" * 40
MERGE_COMMIT = "e" * 40

CG_CONTEXTS = [
    "Lint and Type Check",
    "Test Suite",
    "Root-file append-only gate",
    "governance-self-check",
    "repo-hygiene",
]
SDK_CONTEXTS = [{"context": "sdk-check-a"}, {"context": "sdk-check-b", "integration_id": 15368}]

ORG_RULES: list[dict[str, Any]] = [
    {
        "type": "workflows",
        "ruleset_source_type": "Organization",
        "ruleset_id": 21895545,
        "parameters": {
            "do_not_enforce_on_create": True,
            "workflows": [
                {
                    "repository_id": 1,
                    "path": ".github/workflows/org-ci.yml",
                    "ref": "refs/heads/main",
                }
            ],
        },
    },
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Organization",
        "ruleset_id": 21895545,
        "parameters": {
            "strict_required_status_checks_policy": False,
            "do_not_enforce_on_create": True,
            "required_status_checks": [{"context": CORE_CHECK}],
        },
    },
]


def _pull_request_rule(threads: bool) -> dict[str, Any]:
    return {
        "type": "pull_request",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "required_approving_review_count": 0,
            "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": False,
            "require_last_push_approval": False,
            "required_review_thread_resolution": threads,
            "allowed_merge_methods": ["merge", "squash", "rebase"],
        },
    }


def _repo_rule(kind: str) -> dict[str, Any]:
    return {"type": kind, "ruleset_source_type": "Repository", "ruleset_id": 1}


def _strict(contexts: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "required_status_checks",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "strict_required_status_checks_policy": True,
            "do_not_enforce_on_create": False,
            "required_status_checks": contexts,
        },
    }


#: name -> (slug, rules, required contexts as (name, app id or None))
SHAPES: dict[str, tuple[str, list[dict[str, Any]], list[tuple[str, int | None]]]] = {
    "org-only-CEG": ("Quantum-L9/CEG", ORG_RULES, [(CORE_CHECK, None)]),
    "org-only-Constellation.Gate": (
        "Quantum-L9/Constellation.Gate",
        ORG_RULES,
        [(CORE_CHECK, None)],
    ),
    "org-only-.github": ("Quantum-L9/.github", ORG_RULES, [(CORE_CHECK, None)]),
    "org-only-Gate_SDK": ("Quantum-L9/Gate_SDK", ORG_RULES, [(CORE_CHECK, None)]),
    "l9-ci-core": (
        "Quantum-L9/l9-ci-core",
        [
            *ORG_RULES,
            _repo_rule("deletion"),
            _repo_rule("non_fast_forward"),
            _pull_request_rule(threads=False),
        ],
        [(CORE_CHECK, None)],
    ),
    "EIE": (
        "Quantum-L9/EIE",
        [*ORG_RULES, _repo_rule("required_linear_history"), _pull_request_rule(threads=True)],
        [(CORE_CHECK, None)],
    ),
    "l9-ci-sdk": (
        "Quantum-L9/l9-ci-sdk",
        [*ORG_RULES, _strict(SDK_CONTEXTS)],
        [(CORE_CHECK, None), ("sdk-check-a", None), ("sdk-check-b", 15368)],
    ),
    "Cursor-Governance": (
        "Quantum-L9/Cursor-Governance",
        [
            *ORG_RULES,
            _repo_rule("deletion"),
            _repo_rule("non_fast_forward"),
            _pull_request_rule(threads=True),
            _strict([{"context": c} for c in CG_CONTEXTS]),
        ],
        [(CORE_CHECK, None), *[(c, None) for c in CG_CONTEXTS]],
    ),
}

FAKE_GH = r'''#!__PYTHON__
"""Fake gh for test_stack_safe_merge_nonqueue_fixtures.py: fixture reads, recorded writes."""
import json
import os
import sys
import urllib.parse

ROUTES = os.environ["MQA_FAKE_GH_ROUTES"]
LOG = os.environ["MQA_FAKE_GH_LOG"]
STATE = os.environ["MQA_FAKE_GH_STATE"]
VALUE_FLAGS = {"--method", "-X", "-f", "-F", "--field", "--raw-field", "-H", "--header",
               "--jq", "-q", "--input", "--template", "-t", "--hostname", "--cache",
               "--repo", "-R"}

args = sys.argv[1:]
with open(LOG, "a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\n")
with open(ROUTES, encoding="utf-8") as fh:
    routes = json.load(fh)
merged = os.path.exists(STATE)


def emit(value):
    sys.stdout.write(json.dumps(value))
    sys.exit(0)


def fail(stderr, stdout="", code=1):
    sys.stdout.write(stdout)
    sys.stderr.write(stderr + "\n")
    sys.exit(code)


def mark_merged():
    with open(STATE, "w", encoding="utf-8") as fh:
        fh.write("merged")


if args[:2] == ["pr", "merge"]:
    if routes.get("__merge_refused__"):
        fail("gh: Pull request is not mergeable (HTTP 405)")
    mark_merged()
    sys.exit(0)
if not args or args[0] != "api":
    fail("fake gh: unsupported command " + " ".join(args))

method = None
path = None
fields = []
has_jq = False
i = 1
while i < len(args):
    a = args[i]
    if a in VALUE_FLAGS:
        value = args[i + 1] if i + 1 < len(args) else ""
        if a in ("--method", "-X"):
            method = value.upper()
        elif a in ("-f", "-F", "--field", "--raw-field"):
            fields.append(value)
        elif a in ("--jq", "-q", "--template", "-t"):
            has_jq = True
        i += 2
        continue
    if a.startswith("-"):
        i += 1
        continue
    if path is None:
        path = a
    i += 1

if path is None:
    fail("fake gh: no path")
if method is None:
    method = "POST" if fields else "GET"
if has_jq:
    fail("fake gh: --jq/--template is not served by this fixture")

if path == "graphql":
    query = " ".join(f for f in fields if f.startswith("query="))
    if "mutation" in query:
        if "merge" in query.lower():
            mark_merged()
        emit({"data": {}})
    if "reviewThreads" in query:
        nodes = routes.get("__graphql_threads__", [])
        emit({"data": {"repository": {"pullRequest": {"reviewThreads": {
            "nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None},
            "totalCount": len(nodes)}}}}})
    emit({"data": {}})

if method != "GET":
    if method == "PUT" and path.rstrip("/").endswith("/merge"):
        if routes.get("__merge_refused__"):
            fail("gh: Pull Request is not mergeable (HTTP 405)",
                 json.dumps({"message": "Pull Request is not mergeable", "status": "405"}))
        mark_merged()
        emit({"merged": True, "sha": "__MERGE__", "message": "Pull Request successfully merged"})
    emit({})

parsed = urllib.parse.urlsplit(path.lstrip("/"))
bare = urllib.parse.unquote(parsed.path.rstrip("/"))
page = int((urllib.parse.parse_qs(parsed.query).get("page") or ["1"])[0])

if merged and bare in routes.get("__merged_overrides__", {}):
    value = routes["__merged_overrides__"][bare]
elif bare in routes:
    value = routes[bare]
else:
    prefixes = [k for k in routes if not k.startswith("__") and bare.startswith(k + "/")]
    if not prefixes:
        fail("gh: Not Found (HTTP 404)", json.dumps({"message": "Not Found", "status": "404"}))
    value = routes[max(prefixes, key=len)]

if isinstance(value, dict) and "__error__" in value:
    err = value["__error__"]
    fail(err.get("stderr", "gh: error"), err.get("stdout", ""))
if isinstance(value, dict) and "__pages__" in value:
    pages = value["__pages__"]
    value = pages[page - 1] if page - 1 < len(pages) else value["__empty__"]
elif page > 1:
    if isinstance(value, list):
        value = []
    elif isinstance(value, dict):
        value = {k: ([] if isinstance(v, list) else v) for k, v in value.items()}
emit(value)
'''

NOT_PROTECTED = {
    "__error__": {
        "stdout": json.dumps({"message": "Branch not protected", "status": "404"}),
        "stderr": "gh: Branch not protected (HTTP 404)",
    }
}


def _check_run(
    name: str,
    *,
    status: str = "completed",
    conclusion: str | None = "success",
    app_id: int | None = None,
    run_id: int = 1,
    completed_at: str = "2026-12-01T19:00:00Z",
) -> dict[str, Any]:
    return {
        "id": run_id,
        "name": name,
        "head_sha": SHA,
        "status": status,
        "conclusion": conclusion if status == "completed" else None,
        "started_at": "2026-12-01T18:50:00Z",
        "completed_at": completed_at if status == "completed" else None,
        "app": {"id": app_id or 15368, "slug": "github-actions"},
    }


def _routes(
    slug: str,
    rules: Any,
    runs: list[dict[str, Any]],
    *,
    head_ref: str = "fix/leaf",
    base: str = "main",
    pull_overrides: dict[str, Any] | None = None,
    unresolved_threads: int = 0,
    base_compare: str = "ahead",
    check_run_pages: list[list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    pull = {
        "number": int(PR),
        "state": "open",
        "draft": False,
        "merged": False,
        "merge_commit_sha": None,
        "merged_by": None,
        "mergeable": True,
        "mergeable_state": "clean",
        "auto_merge": None,
        "head": {"ref": head_ref, "sha": SHA, "repo": {"full_name": slug}},
        "base": {"ref": base, "sha": BASE_SHA, "repo": {"full_name": slug}},
        **(pull_overrides or {}),
    }
    merged_pull = {
        **pull,
        "state": "closed",
        "merged": True,
        "merge_commit_sha": MERGE_COMMIT,
        "merged_by": {"login": "operator"},
    }
    threads_rest = [
        {"path": "x.py", "line": n + 1, "resolved": False, "comment_ids": [1000 + n]}
        for n in range(unresolved_threads)
    ]
    threads_gql = [
        {"isResolved": False, "isOutdated": False, "path": "x.py", "line": n + 1}
        for n in range(unresolved_threads)
    ]
    if check_run_pages is not None:
        runs_route: Any = {
            "__pages__": [
                {"total_count": sum(len(p) for p in check_run_pages), "check_runs": p}
                for p in check_run_pages
            ],
            "__empty__": {"total_count": 0, "check_runs": []},
        }
    else:
        runs_route = {"total_count": len(runs), "check_runs": runs}
    routes: dict[str, Any] = {
        f"repos/{slug}": {"full_name": slug, "default_branch": "main"},
        f"repos/{slug}/pulls": [
            {"number": int(PR), "head": {"sha": SHA, "ref": head_ref}, "base": {"ref": base}}
        ],
        f"repos/{slug}/pulls/{PR}": pull,
        f"repos/{slug}/pulls/{PR}/reviews": [],
        f"repos/{slug}/pulls/{PR}/comments": [],
        f"repos/{slug}/pulls/{PR}/ccr/review_threads": threads_rest,
        "__graphql_threads__": threads_gql,
        f"repos/{slug}/rules/branches/{base}": rules,
        f"repos/{slug}/rules/branches/{head_ref}": [],
        f"repos/{slug}/branches/{base}": {"name": base, "protected": True},
        f"repos/{slug}/branches/{head_ref}": {"name": head_ref, "protected": False},
        f"repos/{slug}/branches/{base}/protection": NOT_PROTECTED,
        f"repos/{slug}/branches/{head_ref}/protection": NOT_PROTECTED,
        f"repos/{slug}/commits/{SHA}/check-runs": runs_route,
        f"repos/{slug}/commits/{SHA}/status": {
            "state": "pending",
            "sha": SHA,
            "total_count": 0,
            "statuses": [],
        },
        f"repos/{slug}/commits/{SHA}/statuses": [],
        f"repos/{slug}/compare/main...{base}": {"status": base_compare},
        f"repos/{slug}/compare": {"status": "ahead", "ahead_by": 1, "behind_by": 0},
        "__merged_overrides__": {f"repos/{slug}/pulls/{PR}": merged_pull},
    }
    return routes


def _green(contexts: list[tuple[str, int | None]]) -> list[dict[str, Any]]:
    return [_check_run(name, app_id=app, run_id=n + 1) for n, (name, app) in enumerate(contexts)]


def _case(shape: str, **kw: Any) -> dict[str, Any]:
    slug, rules, contexts = SHAPES[shape]
    runs = kw.pop("runs", None)
    return {
        "slug": slug,
        "routes": _routes(slug, rules, _green(contexts) if runs is None else runs, **kw),
    }


def _cases() -> dict[str, dict[str, Any]]:
    cg = SHAPES["Cursor-Governance"][2]
    cases: dict[str, dict[str, Any]] = {}
    for shape in SHAPES:
        cases[f"{shape}:clean"] = _case(shape)
    org = "org-only-CEG"
    cases["org-only:behind"] = _case(org, pull_overrides={"mergeable_state": "behind"})
    cases["org-only:unstable"] = _case(
        org,
        pull_overrides={"mergeable_state": "unstable"},
        runs=[
            *_green([(CORE_CHECK, None)]),
            _check_run("optional", conclusion="failure", run_id=9),
        ],
    )
    cases["l9-ci-core:unresolved-thread-no-rule"] = _case("l9-ci-core", unresolved_threads=1)
    cases["EIE:unresolved-thread"] = _case(
        "EIE", unresolved_threads=1, pull_overrides={"mergeable_state": "blocked"}
    )
    cases["l9-ci-sdk:behind"] = _case("l9-ci-sdk", pull_overrides={"mergeable_state": "behind"})
    cases["Cursor-Governance:behind"] = _case(
        "Cursor-Governance", pull_overrides={"mergeable_state": "behind"}
    )
    filler = [_check_run(f"filler-{n}", run_id=100 + n, conclusion="success") for n in range(100)]
    cases["Cursor-Governance:required-check-on-page-2"] = _case(
        "Cursor-Governance",
        check_run_pages=[filler, _green(cg)],
    )
    cases["Cursor-Governance:superseded-failure-then-success"] = _case(
        "Cursor-Governance",
        runs=[
            *_green([c for c in cg if c[0] != "Test Suite"]),
            _check_run(
                "Test Suite",
                conclusion="failure",
                run_id=50,
                completed_at="2026-12-01T18:00:00Z",
            ),
            _check_run("Test Suite", run_id=51, completed_at="2026-12-01T19:30:00Z"),
        ],
    )
    cases["Cursor-Governance:superseded-success-then-failure"] = _case(
        "Cursor-Governance",
        runs=[
            *_green([c for c in cg if c[0] != "Test Suite"]),
            _check_run("Test Suite", run_id=50, completed_at="2026-12-01T18:00:00Z"),
            _check_run(
                "Test Suite",
                conclusion="failure",
                run_id=51,
                completed_at="2026-12-01T19:30:00Z",
            ),
        ],
    )
    cases["Cursor-Governance:head-sha-mismatch"] = {**_case("Cursor-Governance"), "head": OTHER_SHA}
    for state in ("draft", "closed", "merged"):
        overrides: dict[str, Any] = {"draft": True} if state == "draft" else {"state": "closed"}
        if state == "merged":
            overrides.update(merged=True, merge_commit_sha=MERGE_COMMIT)
        cases[f"org-only:{state}"] = _case(org, pull_overrides=overrides)
    cases["org-only:mergeable-null"] = _case(
        org, pull_overrides={"mergeable": None, "mergeable_state": "unknown"}
    )
    dirty = _case(org, pull_overrides={"mergeable": False, "mergeable_state": "dirty"})
    dirty["routes"]["__merge_refused__"] = True
    cases["org-only:mergeable-dirty"] = dirty
    cases["org-only:feature-branch-base"] = _case(org, base="feature/x", base_compare="ahead")
    cases["org-only:dead-base"] = _case(org, base="feature/x", base_compare="behind")
    cases["Cursor-Governance:required-skipped"] = _case(
        "Cursor-Governance",
        runs=[
            *_green([c for c in cg if c[0] != "repo-hygiene"]),
            _check_run("repo-hygiene", conclusion="skipped", run_id=70),
        ],
    )
    cases["Cursor-Governance:required-neutral"] = _case(
        "Cursor-Governance",
        runs=[
            *_green([c for c in cg if c[0] != "repo-hygiene"]),
            _check_run("repo-hygiene", conclusion="neutral", run_id=70),
        ],
    )
    cases["Cursor-Governance:required-absent"] = _case(
        "Cursor-Governance", runs=_green([c for c in cg if c[0] != "repo-hygiene"])
    )
    for shape in ("org-only-CEG", "Cursor-Governance"):
        broken = _case(shape)
        slug = broken["slug"]
        broken["routes"][f"repos/{slug}/rules/branches/main"] = {
            "__error__": {"stderr": "gh: Server Error (HTTP 502)", "stdout": ""}
        }
        cases[f"{shape}:rules-unreadable"] = broken
    cases["org-only:stacked-parent"] = {**_case(org), "children": [54]}
    cases["org-only:long-lived-head"] = _case(org, head_ref="release/2026.12")
    return cases


CASES = _cases()


def _record(stdout: str) -> dict[str, Any]:
    """The first JSON object main printed (its decision record), or {}."""
    text = stdout.lstrip()
    if not text.startswith("{"):
        return {}
    try:
        record, _ = json.JSONDecoder().raw_decode(text)
    except json.JSONDecodeError:
        return {}
    return record if isinstance(record, dict) else {}


def _writes(calls: list[list[str]]) -> list[list[str]]:
    """Every gh call that is not a plain read, in order."""
    out = []
    for argv in calls:
        if argv[:2] == ["pr", "merge"]:
            out.append(argv)
            continue
        if not argv or argv[0] != "api":
            continue
        methods = [argv[i + 1].upper() for i, a in enumerate(argv[:-1]) if a in ("--method", "-X")]
        if "graphql" in argv:
            if "mutation" in " ".join(argv):
                out.append(argv)
            continue
        if methods and methods[-1] != "GET":
            out.append(argv)
    return out


def run_case(name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> dict[str, Any]:
    case = CASES[name]
    workdir = tmp_path / "gh"
    bindir = workdir / "bin"
    bindir.mkdir(parents=True)
    fake = bindir / "gh"
    fake.write_text(FAKE_GH.replace("__PYTHON__", sys.executable), encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    routes_path = workdir / "routes.json"
    routes_path.write_text(json.dumps(case["routes"]), encoding="utf-8")
    log = workdir / "gh-calls.jsonl"
    log.touch()
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("MQA_FAKE_GH_ROUTES", str(routes_path))
    monkeypatch.setenv("MQA_FAKE_GH_LOG", str(log))
    monkeypatch.setenv("MQA_FAKE_GH_STATE", str(workdir / "merged"))
    for var in ("L9_STACK_PROBE_FILE", "L9_STACK_SAFE_MERGE_DRY_RUN", "L9_PR_BOARD_PROBE_FILE"):
        monkeypatch.delenv(var, raising=False)
    # The shipped switch (ops/config/merge-authority.json) is "disabled"; the root conftest
    # forces "strict" for tests. These fixtures pin merge decisions, not authorization.
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    monkeypatch.setattr(stack_safe_merge, "_account_grant_path", lambda: workdir / "no-grant.json")
    head_ref = case["routes"][f"repos/{case['slug']}/pulls/{PR}"]["head"]["ref"]
    children = list(case.get("children", []))
    monkeypatch.setattr(
        stack_safe_merge, "_stacked_children", lambda repo, pr: (head_ref, children)
    )
    capsys.readouterr()
    head = case.get("head", SHA)
    code = stack_safe_merge.main(["--repo", case["slug"], "--pr", PR, "--run", "--head-sha", head])
    out = capsys.readouterr().out
    calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line]
    record = _record(out)
    return {
        "exit": code,
        "status": record.get("status"),
        "reason": record.get("reason"),
        "method": record.get("method"),
        "writes": _writes(calls),
    }


#: Generated by running the pre-MQ-a tree (G34 #1302 at 66f3b75a) under this module's fake gh,
#: then pinned. Never edit to match new behaviour: a difference is a CTO-QUESTION.
EXPECTED: dict[str, dict[str, Any]] = {
    "Cursor-Governance:behind": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules not met: head is behind its base and "
        "the rules require strict up-to-date checks",
        "method": "squash",
        "writes": [],
    },
    "Cursor-Governance:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/Cursor-Governance/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            [
                "api",
                "--method",
                "DELETE",
                "repos/Quantum-L9/Cursor-Governance/git/refs/heads/fix/leaf",
            ],
        ],
    },
    "Cursor-Governance:head-sha-mismatch": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "head moved: requested "
        "ffffffffffffffffffffffffffffffffffffffff, "
        "live aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "method": "squash",
        "writes": [],
    },
    "Cursor-Governance:required-absent": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules not met: required context "
        "'repo-hygiene' is absent at "
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "method": "squash",
        "writes": [],
    },
    "Cursor-Governance:required-check-on-page-2": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/Cursor-Governance/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            [
                "api",
                "--method",
                "DELETE",
                "repos/Quantum-L9/Cursor-Governance/git/refs/heads/fix/leaf",
            ],
        ],
    },
    "Cursor-Governance:required-neutral": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules not met: required context "
        "'repo-hygiene' is neutral at "
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "method": "squash",
        "writes": [],
    },
    "Cursor-Governance:required-skipped": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/Cursor-Governance/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            [
                "api",
                "--method",
                "DELETE",
                "repos/Quantum-L9/Cursor-Governance/git/refs/heads/fix/leaf",
            ],
        ],
    },
    "Cursor-Governance:rules-unreadable": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules could not be read: branch "
        "rules on 'main': gh: Server Error (HTTP 502)",
        "method": "squash",
        "writes": [],
    },
    "Cursor-Governance:superseded-failure-then-success": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/Cursor-Governance/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            [
                "api",
                "--method",
                "DELETE",
                "repos/Quantum-L9/Cursor-Governance/git/refs/heads/fix/leaf",
            ],
        ],
    },
    "Cursor-Governance:superseded-success-then-failure": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules not met: "
        "required context 'Test Suite' "
        "is failure at "
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "method": "squash",
        "writes": [],
    },
    "EIE:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/EIE/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/EIE/git/refs/heads/fix/leaf"],
        ],
    },
    "EIE:unresolved-thread": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules not met: 1 unresolved review thread(s) "
        "and the rules require thread resolution",
        "method": "squash",
        "writes": [],
    },
    "l9-ci-core:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/l9-ci-core/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/l9-ci-core/git/refs/heads/fix/leaf"],
        ],
    },
    "l9-ci-core:unresolved-thread-no-rule": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/l9-ci-core/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/l9-ci-core/git/refs/heads/fix/leaf"],
        ],
    },
    "l9-ci-sdk:behind": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules not met: head is behind its base and the rules "
        "require strict up-to-date checks",
        "method": "squash",
        "writes": [],
    },
    "l9-ci-sdk:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/l9-ci-sdk/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/l9-ci-sdk/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only-.github:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/.github/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/.github/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only-CEG:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only-CEG:rules-unreadable": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base-branch rules could not be read: branch rules "
        "on 'main': gh: Server Error (HTTP 502)",
        "method": "squash",
        "writes": [],
    },
    "org-only-Constellation.Gate:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/Constellation.Gate/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            [
                "api",
                "--method",
                "DELETE",
                "repos/Quantum-L9/Constellation.Gate/git/refs/heads/fix/leaf",
            ],
        ],
    },
    "org-only-Gate_SDK:clean": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/Gate_SDK/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/Gate_SDK/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:behind": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:closed": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:dead-base": {
        "exit": 3,
        "status": "MERGE_PENDING",
        "reason": "base 'feature/x' is already contained in the default branch "
        "'main' (behind); merging here lands #53 only on a branch "
        "nothing promotes",
        "method": "squash",
        "writes": [],
    },
    "org-only:draft": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:feature-branch-base": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:long-lived-head": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "merge",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=merge",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ]
        ],
    },
    "org-only:mergeable-dirty": {
        "exit": 1,
        "status": None,
        "reason": None,
        "method": None,
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            [
                "pr",
                "merge",
                "53",
                "--repo",
                "Quantum-L9/CEG",
                "--squash",
                "--match-head-commit",
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "--delete-branch",
            ],
        ],
    },
    "org-only:mergeable-null": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:merged": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
    "org-only:stacked-parent": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "merge",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=merge",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ]
        ],
    },
    "org-only:unstable": {
        "exit": 0,
        "status": "MERGED",
        "reason": None,
        "method": "squash",
        "writes": [
            [
                "api",
                "--method",
                "PUT",
                "repos/Quantum-L9/CEG/pulls/53/merge",
                "-f",
                "merge_method=squash",
                "-f",
                "sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            ],
            ["api", "--method", "DELETE", "repos/Quantum-L9/CEG/git/refs/heads/fix/leaf"],
        ],
    },
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_non_queue_decision_is_unchanged(name: str, tmp_path, monkeypatch, capsys) -> None:
    observed = run_case(name, tmp_path, monkeypatch, capsys)
    assert observed == EXPECTED[name]


def test_every_case_has_an_expectation() -> None:
    assert sorted(CASES) == sorted(EXPECTED)
```

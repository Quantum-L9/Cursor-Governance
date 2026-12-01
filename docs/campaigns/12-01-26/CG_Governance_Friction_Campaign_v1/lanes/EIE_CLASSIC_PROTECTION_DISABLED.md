# Lane EIE-CLASSIC: "classic protection disabled" is no classic protection

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `EIE-CLASSIC`, P0 (CTO ASSIGN, 2026-12-01). Red test by the
  auditor (lane-g); builder lane-d. The builder never edits the test.
- Base: `main` @ `810224eea0c9ba5a97f37ede6c3df773ba10b5a8`.

## Defect

`_classic_protection` (`ops/autonomy/stack_safe_merge.py:762-773` on `810224ee`) treats only the 404 body
"Branch not protected" as "no classic protection" (`:768`). Enrichment.Inference.Engine answers
`GET branches/main/protection` with HTTP 404 "Branch protection has been disabled on this repository.", so
`--run` refuses every EIE pull request with MERGE_PENDING "base-branch rules could not be read" (master run
2026-12-01T23:10Z on EIE #471). EIE's rulesets read fine.

`ops/autonomy/pr_board.py` reads the same endpoint through `_protection_source_is_silent` (`:422-438`),
which already treats every 404 as silent, so it does not have this defect. One control pins that.

## Fix boundary

- Write: `ops/autonomy/stack_safe_merge.py` (`_classic_protection` only) and the test file below, verbatim.
- A 404 whose message is exactly one of GitHub's two "no classic protection" messages means None; every
  other 404 ("Not Found" included), the same text on a non-404, a 403 and a 5xx stay `RulesUnreadable`.
- Non-goal: `pr_board.py` (its looser every-404-is-silent rule is unchanged here).

## Red output on `810224ee`

`.venv/bin/python -m pytest tests/ops/autonomy/test_stack_safe_merge_classic_protection_disabled.py -q`:
**3 failed, 8 passed**.

```text
/root/.l9/gov-worktrees/lane-g__eie-classic/tests/ops/autonomy/test_stack_safe_merge_classic_protection_disabled.py:138: AssertionError: {
/root/.l9/gov-worktrees/lane-g__eie-classic/tests/ops/autonomy/test_stack_safe_merge_classic_protection_disabled.py:146: AssertionError: {
FAILED ...::test_404_protection_disabled_means_no_classic_protection
FAILED ...::test_eie_clean_pr_merges
FAILED ...::test_eie_unresolved_thread_is_refused_by_the_thread_rule
3 failed, 8 passed
```

Passing today and after (unchanged behaviour): the "Branch not protected" case, the six fail-closed cases
(404 Not Found, another 404, the disabled text on a 403, 403, 500, 502) and the `pr_board` control.
`test_core_contract.py::test_no_functional_file_carries_the_literal_name` passes with the file present.
A fix was not prototyped by the auditor.

## Effect on MQ-a's non-queue fixtures (#1321)

No pinned fixture moves. #1321's fixture module serves classic protection as 404 "Branch not protected"
for every shape, EIE included, so its EIE cases (`EIE:clean` merges, `EIE:unresolved-thread` refused by
the thread rule) already took the path this fix opens. They did not reproduce EIE's real answer. After
this lane merges, the auditor adds an EIE case with the "disabled" body to the MQ-a fixtures (expected:
the same decisions as `EIE:clean`), as a follow-up to #1321.

## TEST (verbatim: create `tests/ops/autonomy/test_stack_safe_merge_classic_protection_disabled.py`)

sha256 `de05b1d0685de0a7a4f03988125a5d36f3f109031f2fce5fc4937fcab25a55c0`.

```python
"""EIE-CLASSIC: "classic protection disabled" is no classic protection, not unreadable rules.

Defect (campaign CG-GOV-FRICTION-2026-12-01-v1, P0 EIE-CLASSIC): ``_classic_protection`` in
``ops/autonomy/stack_safe_merge.py`` treats only the 404 body "Branch not protected" as "no classic
protection". Enrichment.Inference.Engine's ``GET branches/main/protection`` answers HTTP 404 with
"Branch protection has been disabled on this repository.", so ``--run`` refuses every EIE pull
request with MERGE_PENDING "base-branch rules could not be read" (master run, 2026-12-01T23:10Z,
EIE #471), although EIE's rulesets read fine.

Contract: a 404 carrying exactly either of GitHub's two "no classic protection" messages means
None; every other 404, a 403 and a 5xx stay ``RulesUnreadable`` (fail closed, unchanged). An
end-to-end ``--run`` on an EIE-shaped base reaches the normal rules decision.

``ops/autonomy/pr_board.py`` reads the same endpoint through ``_protection_source_is_silent``,
which already treats every 404 as silent; one case pins that it keeps doing so for this message.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(HERE))

import pr_board  # noqa: E402
import stack_safe_merge  # noqa: E402
import test_stack_safe_merge_strict_rules as g34  # noqa: E402  (G34's fake-gh harness, read-only)

EIE = "Quantum-L9/Enrichment.Inference.Engine"
DISABLED = "Branch protection has been disabled on this repository."
NOT_PROTECTED = "Branch not protected"


def _gh_error(message: str, status: int) -> str:
    """The detail ``_gh_rest_json`` raises with: gh's last stderr line."""
    return f"gh: {message} (HTTP {status})"


def _classic(monkeypatch: pytest.MonkeyPatch, detail: str) -> Any:
    def _get(path: str) -> Any:
        assert path == f"repos/{EIE}/branches/main/protection", path
        raise RuntimeError(detail)

    monkeypatch.setattr(stack_safe_merge, "_gh_rest_json", _get)
    return stack_safe_merge._classic_protection(EIE, "main")


# --- (a) the defect ---------------------------------------------------------------------------


def test_404_protection_disabled_means_no_classic_protection(monkeypatch) -> None:
    assert _classic(monkeypatch, _gh_error(DISABLED, 404)) is None


# --- (b) unchanged: the existing "not protected" message ---------------------------------------


def test_404_branch_not_protected_still_means_no_classic_protection(monkeypatch) -> None:
    assert _classic(monkeypatch, _gh_error(NOT_PROTECTED, 404)) is None


# --- (c), (d) unchanged: everything else fails closed ------------------------------------------


@pytest.mark.parametrize(
    "detail",
    [
        _gh_error("Not Found", 404),
        _gh_error("Branch protection is weird today", 404),
        _gh_error(DISABLED, 403),
        _gh_error("Resource not accessible by integration", 403),
        _gh_error("Server Error", 500),
        _gh_error("Bad Gateway", 502),
    ],
    ids=["404-not-found", "404-other", "disabled-text-on-403", "403", "500", "502"],
)
def test_other_failures_stay_unreadable(monkeypatch, detail: str) -> None:
    with pytest.raises(stack_safe_merge.RulesUnreadable):
        _classic(monkeypatch, detail)


# --- (e) end to end: an EIE-shaped base reaches the normal decision -----------------------------

EIE_RULES: list[dict[str, Any]] = [
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Organization",
        "ruleset_id": 21895545,
        "parameters": {
            "strict_required_status_checks_policy": False,
            "do_not_enforce_on_create": True,
            "required_status_checks": [{"context": g34.CORE_CHECK}],
        },
    },
    {"type": "required_linear_history", "ruleset_source_type": "Repository", "ruleset_id": 1},
    {
        "type": "pull_request",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "required_approving_review_count": 0,
            "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": False,
            "require_last_push_approval": False,
            "required_review_thread_resolution": True,
            "allowed_merge_methods": ["merge", "squash", "rebase"],
        },
    },
]

PROTECTION_DISABLED = {
    "__error__": {
        "stdout": json.dumps({"message": DISABLED, "status": "404"}),
        "stderr": _gh_error(DISABLED, 404),
    }
}


def _eie(**kw: Any) -> dict[str, Any]:
    return g34._scenario(
        rules=EIE_RULES,
        runs=[g34._check_run(g34.CORE_CHECK)],
        protection=PROTECTION_DISABLED,
        slug=EIE,
        **kw,
    )


def test_eie_clean_pr_merges(tmp_path, monkeypatch, capsys) -> None:
    code, calls, output = g34._run_merge(tmp_path, monkeypatch, _eie(), capsys, slug=EIE)
    assert "could not be read" not in output, output
    assert code == 0, output
    assert len(g34._merges(calls)) == 1, calls


def test_eie_unresolved_thread_is_refused_by_the_thread_rule(tmp_path, monkeypatch, capsys) -> None:
    routes = _eie(mergeable_state="blocked", unresolved_threads=1)
    code, calls, output = g34._run_merge(tmp_path, monkeypatch, routes, capsys, slug=EIE)
    assert "could not be read" not in output, output
    g34._assert_refused(code, calls, output, "thread")


# --- pr_board: the same endpoint, already silent on every 404 (control) -------------------------


def test_pr_board_treats_protection_disabled_as_silent(monkeypatch) -> None:
    def _json(args: list[str]) -> Any:
        raise RuntimeError(_gh_error(DISABLED, 404))

    monkeypatch.setattr(pr_board, "_gh_json", _json)
    assert pr_board.protection_required(EIE, "main") == ([], False)
```

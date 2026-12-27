"""MC-A544: a merge read back by stack_safe_merge --run dispatches its release.

Only a declared repository whose merge commit is an untagged version bump is
dispatched, exactly once, through l9_release.dispatch. A non-bump merge, a merge
that finds the version already waiting, an already-tagged head and an undeclared
repository are not. A dispatch failure never changes the MERGED result: it is
logged (RELEASE-DISPATCH) and recorded in the merge receipt.

Each end-to-end case runs stack_safe_merge.main() in process over a probe file,
as tests/ops/autonomy/test_stack_safe_merge.py does; the probe entry supplies
the release plan and the dispatch outcome, so nothing is fetched or dispatched.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import merge_release_dispatch as mrd  # noqa: E402
import stack_safe_merge  # noqa: E402

SLUG = "Quantum-L9/SEO-Bot"
SHA = "c" * 40
MERGE_COMMIT = "e" * 40
BASE = "b" * 40
RUN = "https://github.com/Quantum-L9/l9-repo-template/actions/runs/1"

BUMP = {
    "commit": MERGE_COMMIT,
    "version": "1.4.0",
    "exact_tag": "v1.4.0",
    "create_tag": "true",
    "work_pending": "true",
    "reason": "",
}
TAGGED = {**BUMP, "create_tag": "false", "work_pending": "false", "reason": ""}
NOT_A_BUMP = {
    **BUMP,
    "create_tag": "false",
    "work_pending": "false",
    "reason": "v1.4.0 already exists at ffff; this push is not a new release",
}


def _entry(**release: object) -> dict:
    return {
        f"{SLUG}#53": {
            "head": "fix/leaf",
            "children": [],
            "sha": SHA,
            "merged": True,
            "merge_commit_sha": MERGE_COMMIT,
            **release,
        }
    }


def _merge(
    tmp_path: Path, monkeypatch, capsys, probe: dict, rest: int = 0
) -> tuple[int, dict, str]:
    path = tmp_path / "stack-probe.json"
    path.write_text(json.dumps(probe), encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(path))
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(stack_safe_merge, "_account_grant_path", lambda: tmp_path / "none.json")
    # The REST merge ends with ``rest``; the CLI behind it always succeeds.
    monkeypatch.setattr(
        stack_safe_merge, "_run", lambda argv: 0 if argv[:3] == ["gh", "pr", "merge"] else rest
    )
    monkeypatch.setattr(
        stack_safe_merge,
        "_github_authorization",
        lambda repo, pr, sha: {
            "authorized": True,
            "reason": "human GitHub approved_review matches the live head",
            "channel": "approved_review",
            "authorizer": "operator",
        },
    )
    code = stack_safe_merge.main(["--repo", SLUG, "--pr", "53", "--head-sha", SHA, "--run"])
    captured = capsys.readouterr()
    start = captured.out.index("{")
    return code, json.loads(captured.out[start:]), captured.err


def _dispatch_lines(err: str) -> list[str]:
    return [line for line in err.splitlines() if line.startswith("RELEASE-DISPATCH ")]


def test_a_merged_untagged_bump_dispatches_once(tmp_path, monkeypatch, capsys) -> None:
    code, receipt, err = _merge(
        tmp_path,
        monkeypatch,
        capsys,
        _entry(release_plan=BUMP, release_dispatch={"run": RUN}),
    )
    assert code == 0
    assert receipt["status"] == "MERGED"
    assert receipt["release_dispatch"] == {
        "slug": SLUG,
        "head": MERGE_COMMIT,
        "status": "dispatched",
        "reason": "untagged version bump to v1.4.0",
        "run": RUN,
    }
    [line] = _dispatch_lines(err)
    assert f"slug={SLUG} head={MERGE_COMMIT} result=dispatched run={RUN}" in line


@pytest.mark.parametrize(
    ("plan", "reason"),
    [
        (NOT_A_BUMP, "this push is not a new release"),
        ({"exit": 1}, "release plan refused"),
        ({"configured": "false"}, ".l9/release.json absent"),
    ],
)
def test_a_non_bump_or_undeclared_merge_does_not_dispatch(
    tmp_path, monkeypatch, capsys, plan: dict, reason: str
) -> None:
    code, receipt, err = _merge(
        tmp_path,
        monkeypatch,
        capsys,
        _entry(release_plan=plan, release_dispatch={"error": "must not be called"}),
    )
    assert code == 0
    assert receipt["release_dispatch"]["status"] == "skipped"
    assert reason in receipt["release_dispatch"]["reason"]
    assert "run" not in receipt["release_dispatch"]
    [line] = _dispatch_lines(err)
    assert "result=skipped" in line


def test_a_merge_that_finds_the_version_waiting_does_not_dispatch(
    tmp_path, monkeypatch, capsys
) -> None:
    """Its release stopped or was never asked for; it may deploy, so only an order starts it."""
    code, receipt, err = _merge(
        tmp_path,
        monkeypatch,
        capsys,
        _entry(
            release_plan=BUMP,
            release_plan_before={**BUMP, "commit": BASE},
            release_dispatch={"error": "must not be called"},
        ),
    )
    assert code == 0
    assert receipt["release_dispatch"] == {
        "slug": SLUG,
        "head": MERGE_COMMIT,
        "status": "skipped",
        "reason": (
            "v1.4.0 was waiting for its release before this merge, which starts nothing; "
            "`l9 release DISPATCH=1` starts it when no run for it is under way"
        ),
    }
    [line] = _dispatch_lines(err)
    assert "result=skipped" in line


@pytest.mark.parametrize(
    "before",
    [
        {**TAGGED, "version": "1.3.0", "exact_tag": "v1.3.0"},
        {**BUMP, "version": "1.3.1", "exact_tag": "v1.3.1"},
        {"exit": 1},
        {"configured": "false"},
    ],
    ids=["released", "another version waiting", "refused", "undeclared"],
)
def test_a_merge_that_brings_the_version_dispatches_whatever_was_before(
    tmp_path, monkeypatch, capsys, before: dict
) -> None:
    entry = _entry(release_plan=BUMP, release_plan_before=before, release_dispatch={"run": RUN})
    _, receipt, _ = _merge(tmp_path, monkeypatch, capsys, entry)
    assert receipt["release_dispatch"]["status"] == "dispatched"


def test_an_unreadable_plan_before_the_merge_does_not_dispatch(
    tmp_path, monkeypatch, capsys
) -> None:
    entry = _entry(
        release_plan=BUMP,
        release_plan_before={"exit": 2},
        release_dispatch={"error": "must not be called"},
    )
    code, receipt, _ = _merge(tmp_path, monkeypatch, capsys, entry)
    assert (code, receipt["status"]) == (0, "MERGED")
    assert receipt["release_dispatch"]["status"] == "failed"
    assert "cannot plan the commit before this merge" in receipt["release_dispatch"]["reason"]


@pytest.mark.parametrize(
    ("before", "status"),
    [(True, "skipped"), (False, "dispatched")],
    ids=["merged before", "merged by this call, its answer lost"],
)
def test_a_repeated_merge_call_does_not_dispatch_again(
    tmp_path, monkeypatch, capsys, before: bool, status: str
) -> None:
    """The REST merge fails on a merged pull request, and ``gh pr merge`` then succeeds."""
    entry = _entry(release_plan=BUMP, release_dispatch={"run": RUN}, merged_before=before)
    code, receipt, _ = _merge(tmp_path, monkeypatch, capsys, entry, rest=1)
    assert (code, receipt["status"]) == (0, "MERGED")
    assert receipt["release_dispatch"]["status"] == status


@pytest.mark.parametrize(
    ("answer", "expected"),
    [({"merged": True}, True), ({"merged": False}, False), (RuntimeError("HTTP 502"), None)],
    ids=["merged", "open", "unreadable"],
)
def test_whether_a_pull_request_is_merged_already_comes_from_github(
    monkeypatch, answer: dict | Exception, expected: bool | None
) -> None:
    def read(path: str) -> dict:
        assert path == f"repos/{SLUG}/pulls/53"
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.setattr(stack_safe_merge, "_gh_rest_json", read)
    assert stack_safe_merge._merged_already(SLUG, "53") is expected


@pytest.mark.parametrize(
    ("rest", "status"), [(0, "dispatched"), (1, "failed")], ids=["REST merged it", "only gh did"]
)
def test_an_unread_state_matters_only_when_the_rest_merge_did_not_succeed(
    tmp_path, monkeypatch, capsys, rest: int, status: str
) -> None:
    monkeypatch.setattr(stack_safe_merge, "_merged_already", lambda repo, pr: None)
    entry = _entry(release_plan=BUMP, release_dispatch={"run": RUN})
    code, receipt, _ = _merge(tmp_path, monkeypatch, capsys, entry, rest=rest)
    assert (code, receipt["status"]) == (0, "MERGED")
    assert receipt["release_dispatch"]["status"] == status


def test_both_commits_are_planned_by_the_same_engine(monkeypatch) -> None:
    """The schedule that names the engine can be unreadable for one of two reads."""
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    engines = iter(["a" * 40, "b" * 40])
    used = []

    def plan(repo: str, sha: str, pin: dict) -> tuple[int, dict | None, str]:
        used.append(pin["revision"])
        return 0, BUMP, ""

    monkeypatch.setattr(mrd.l9_release, "load_pin", lambda path=None: {"revision": "0" * 40})
    monkeypatch.setattr(
        mrd.l9_release, "released_pin", lambda pin: {**pin, "revision": next(engines)}
    )
    monkeypatch.setattr(mrd, "live_plan", plan)
    github = {
        f"repos/{SLUG}/pulls/53": {"base": {"ref": "main", "repo": {"default_branch": "main"}}},
        f"repos/{SLUG}/commits/{MERGE_COMMIT}": {"parents": [{"sha": BASE}]},
    }
    monkeypatch.setattr(mrd.l9_release, "_api", github.__getitem__)
    record = mrd.after_merge(SLUG, "53", MERGE_COMMIT, dispatcher=lambda *a: pytest.fail("asked"))
    assert record["status"] == "skipped"
    assert used == ["a" * 40] * 2


def test_a_refusal_is_reported_in_the_words_of_the_engine(monkeypatch) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    said = (
        "l9-release: refused: no dated CHANGELOG section '## 1.4.0 - YYYY-MM-DD' for this release"
    )
    record = mrd.after_merge(SLUG, "53", MERGE_COMMIT, planner=lambda *a: (1, None, said + "\n"))
    assert (record["status"], record["reason"]) == ("skipped", f"release plan refused: {said}")


def test_the_record_is_one_line_whatever_git_wrote(monkeypatch, capsys) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)

    def broken(*args: object) -> None:
        raise RuntimeError("cannot check out: error: RPC failed\nfatal: early EOF\n")

    mrd.after_merge(SLUG, "53", MERGE_COMMIT, planner=broken)
    [line] = capsys.readouterr().err.splitlines()
    assert line.endswith(
        "reason=RuntimeError: cannot check out: error: RPC failed fatal: early EOF"
    )


def test_a_merge_nobody_can_attribute_does_not_dispatch() -> None:
    record = mrd.after_merge(
        SLUG,
        "53",
        MERGE_COMMIT,
        planner=lambda *a: pytest.fail("planned"),
        dispatcher=lambda *a: pytest.fail("dispatched"),
        merged_before=None,
    )
    assert record["status"] == "failed"
    assert "cannot tell whether this call merged" in record["reason"]


@pytest.mark.parametrize(
    ("code", "status"), [(1, "skipped"), (2, "failed"), (0, "failed")], ids=str
)
def test_a_plan_without_a_decision_is_a_failure_unless_the_engine_refused(
    monkeypatch, code: int, status: str
) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.setattr(mrd.l9_release, "load_pin", lambda path=None: {"pin": "x"})
    record = mrd.after_merge(
        SLUG,
        "53",
        MERGE_COMMIT,
        planner=lambda *a: (code, None, ""),
        dispatcher=lambda *a: pytest.fail("dispatched"),
    )
    assert record["status"] == status


def test_an_already_tagged_head_does_not_dispatch(tmp_path, monkeypatch, capsys) -> None:
    code, receipt, _ = _merge(
        tmp_path,
        monkeypatch,
        capsys,
        _entry(release_plan=TAGGED, release_dispatch={"error": "must not be called"}),
    )
    assert code == 0
    assert receipt["release_dispatch"]["status"] == "skipped"
    assert "v1.4.0 already exists" in receipt["release_dispatch"]["reason"]


def test_a_dispatch_failure_still_reports_the_merge(tmp_path, monkeypatch, capsys) -> None:
    code, receipt, err = _merge(
        tmp_path,
        monkeypatch,
        capsys,
        _entry(release_plan=BUMP, release_dispatch={"error": "HTTP 403 dispatch refused"}),
    )
    assert code == 0
    assert receipt["status"] == "MERGED"
    assert receipt["merge_commit_sha"] == MERGE_COMMIT
    assert receipt["release_dispatch"]["status"] == "failed"
    assert "HTTP 403 dispatch refused" in receipt["release_dispatch"]["reason"]
    [line] = _dispatch_lines(err)
    assert f"slug={SLUG} head={MERGE_COMMIT} result=failed" in line


def test_a_probe_without_a_release_plan_is_offline_and_skipped(
    tmp_path, monkeypatch, capsys
) -> None:
    code, receipt, _ = _merge(tmp_path, monkeypatch, capsys, _entry())
    assert code == 0
    assert receipt["release_dispatch"]["status"] == "skipped"


def _live(
    monkeypatch, before: dict | None, into: str = "main", default: str = "main"
) -> tuple[dict, list[tuple]]:
    """``after_merge`` on a merge of ``BUMP`` made on a commit whose plan is ``before``."""
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.setattr(mrd.l9_release, "load_pin", lambda path=None: {"pin": "x"})
    github = {
        f"repos/{SLUG}/pulls/53": {"base": {"ref": into, "repo": {"default_branch": default}}},
        # A merge commit's first parent is the base; the second is the merged head.
        f"repos/{SLUG}/commits/{MERGE_COMMIT}": {"parents": [{"sha": BASE}, {"sha": SHA}]},
    }
    monkeypatch.setattr(mrd.l9_release, "_api", github.__getitem__)
    plans = {MERGE_COMMIT: BUMP, BASE: before}
    calls: list[tuple] = []
    record = mrd.after_merge(
        SLUG,
        "53",
        MERGE_COMMIT,
        planner=lambda repo, sha, pin: (0, plans[sha], ""),
        dispatcher=lambda pin, slug: calls.append((pin, slug)) or {"html_url": RUN, "id": 42},
    )
    return record, calls


#: The plan of the version before ``BUMP``, which is released.
RELEASED = {**TAGGED, "version": "1.3.0", "exact_tag": "v1.3.0"}


def test_live_path_dispatches_through_l9_release_dispatch_once(monkeypatch, capsys) -> None:
    record, calls = _live(monkeypatch, RELEASED)
    assert calls == [({"pin": "x"}, SLUG)]
    assert (record["status"], record["run"]) == ("dispatched", RUN)
    assert f"result=dispatched run={RUN}\n" in capsys.readouterr().err


def test_a_repository_released_by_its_own_receipt_is_never_dispatched(monkeypatch) -> None:
    """Core's runner would tag Memory without the receipt that admits the version."""
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    called: list[tuple] = []
    record = mrd.after_merge(
        "Quantum-L9/l9-graphiti-memory",
        "415",
        MERGE_COMMIT,
        planner=lambda *a: called.append(a) or (0, BUMP, ""),
        dispatcher=lambda *a: called.append(a) or {"html_url": RUN},
    )
    assert (record["status"], called) == ("skipped", [])
    assert "its merged release receipt" in record["reason"]


def test_live_path_leaves_a_version_that_was_waiting_alone(monkeypatch) -> None:
    record, calls = _live(monkeypatch, {**BUMP, "commit": BASE})
    assert calls == []
    assert record["status"] == "skipped"
    assert "waiting for its release before this merge" in record["reason"]


def test_live_path_ignores_a_merge_into_another_branch(monkeypatch) -> None:
    """The runner releases the default branch, so whatever waits there would be released."""
    record, calls = _live(monkeypatch, RELEASED, into="feat/parent")
    assert calls == []
    assert record["status"] == "skipped"
    assert record["reason"] == "merged into feat/parent; a release is made from main"


def test_live_path_reads_the_default_branch_from_github(monkeypatch) -> None:
    record, calls = _live(monkeypatch, RELEASED, into="trunk", default="trunk")
    assert (record["status"], len(calls)) == ("dispatched", 1)


def test_live_path_without_a_decision_for_the_base_starts_nothing(monkeypatch) -> None:
    record, calls = _live(monkeypatch, None)
    assert (record["status"], calls) == ("failed", [])


@pytest.mark.parametrize(
    ("engine", "code"),
    [
        ('sys.exit(print("l9-release: refused: no dated section", file=sys.stderr) or 1)', 1),
        ('raise ConnectionResetError("while reading the answer")', 2),
    ],
    ids=["refused", "crashed"],
)
def test_a_crash_of_the_engine_is_not_a_refusal(tmp_path, monkeypatch, engine, code) -> None:
    """Python exits 1 on an uncaught exception, as the engine does when it refuses."""
    spec = importlib.util.spec_from_file_location("_real_merge_release_dispatch", mrd.__file__)
    assert spec and spec.loader
    real = importlib.util.module_from_spec(spec)  # conftest.py stubs live_plan on mrd
    spec.loader.exec_module(real)
    (tmp_path / "engine_stub").mkdir()
    (tmp_path / "engine_stub" / "__main__.py").write_text(f"import sys\n{engine}\n")
    monkeypatch.setattr(real.l9_release, "released_pin", lambda pin: pin)
    monkeypatch.setattr(real.l9_release, "materialize_core", lambda pin: tmp_path)
    monkeypatch.setattr(real, "_checkout", lambda repo, sha, into: None)
    assert real.live_plan(SLUG, BASE, {"engine_module": "engine_stub"})[0] == code


def test_an_exception_anywhere_is_a_failed_record_never_a_raise(monkeypatch, capsys) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)

    def broken(path=None):
        raise OSError("pin unreadable")

    monkeypatch.setattr(mrd.l9_release, "load_pin", broken)
    record = mrd.after_merge(SLUG, "53", MERGE_COMMIT)
    assert record["status"] == "failed"
    assert "pin unreadable" in record["reason"]
    assert "result=failed" in capsys.readouterr().err


def test_no_merge_commit_means_no_plan_and_no_dispatch(monkeypatch, capsys) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    record = mrd.after_merge(
        SLUG,
        "53",
        None,
        planner=lambda *a: pytest.fail("planned without a merge commit"),
        dispatcher=lambda *a: pytest.fail("dispatched without a merge commit"),
    )
    assert record["status"] == "skipped"


@pytest.mark.parametrize(
    ("code", "plan", "release"),
    [
        (0, BUMP, True),
        (0, TAGGED, False),
        (0, NOT_A_BUMP, False),
        (0, {"configured": "false"}, False),
        (0, None, False),
        (1, None, False),
        (2, None, False),
    ],
)
def test_decide(code: int, plan: dict | None, release: bool) -> None:
    assert mrd.decide(code, plan)[0] is release


def test_plan_json_reads_the_engines_last_object() -> None:
    text = "l9-release: planning\n" + json.dumps(BUMP, indent=2)
    assert mrd._plan_json(text) == BUMP
    assert mrd._plan_json("no json here") is None


# --- would_release: the same question before the merge (stack_safe_merge --batch) ----------

NEW = {"configured": "true", "create_tag": "true", "exact_tag": "v2.0.0"}
SAME = {"configured": "true", "create_tag": "false", "exact_tag": "v1.0.0"}
PLANNED = (0, NEW, "")
REFUSED = (1, None, "l9-release: refused: no changelog section")


@pytest.mark.parametrize(
    ("head", "base", "starts", "why"),
    [
        pytest.param(PLANNED, (0, SAME, ""), True, "v2.0.0", id="brings-the-version"),
        pytest.param(PLANNED, REFUSED, True, "v2.0.0", id="brings-what-the-version-lacked"),
        pytest.param(PLANNED, PLANNED, False, "already waiting", id="was-waiting-before"),
        pytest.param((0, SAME, ""), None, False, "v1.0.0", id="no-new-version"),
        pytest.param((0, {"configured": "false"}, ""), None, False, "no release", id="undeclared"),
        pytest.param(REFUSED, None, False, "no changelog section", id="refused-by-the-engine"),
    ],
)
def test_would_release_agrees_with_what_the_merge_would_do(
    monkeypatch, head, base, starts: bool, why: str
) -> None:
    monkeypatch.setattr(mrd.l9_release, "receipt_gate", lambda repo: "")
    monkeypatch.setattr(mrd.l9_release, "load_pin", lambda: {})
    monkeypatch.setattr(mrd.l9_release, "released_pin", lambda pin: pin)
    answers = {"h" * 40: head, "main": base}
    found, reason = mrd.would_release(
        "o/r", "h" * 40, "main", planner=lambda repo, sha, pin: answers[sha]
    )
    assert found is starts and why in reason


@pytest.mark.parametrize("failed", ["head", "main"])
def test_would_release_raises_when_the_engine_gives_no_decision(monkeypatch, failed: str) -> None:
    monkeypatch.setattr(mrd.l9_release, "receipt_gate", lambda repo: "")
    monkeypatch.setattr(mrd.l9_release, "load_pin", lambda: {})
    monkeypatch.setattr(mrd.l9_release, "released_pin", lambda pin: pin)
    with pytest.raises(RuntimeError):
        mrd.would_release(
            "o/r",
            "head",
            "main",
            planner=lambda repo, sha, pin: (2, None, "boom") if sha == failed else PLANNED,
        )

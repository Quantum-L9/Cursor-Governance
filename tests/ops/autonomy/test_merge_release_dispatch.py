"""MC-A544: a merge read back by stack_safe_merge --run dispatches its release.

Only a declared repository whose merge commit is an untagged version bump is
dispatched, exactly once, through l9_release.dispatch. A non-bump merge, an
already-tagged head and an undeclared repository are not. A dispatch failure
never changes the MERGED result: it is logged (RELEASE-DISPATCH) and recorded
in the merge receipt.

Each end-to-end case runs stack_safe_merge.main() in process over a probe file,
as tests/ops/autonomy/test_stack_safe_merge.py does; the probe entry supplies
the release plan and the dispatch outcome, so nothing is fetched or dispatched.
"""

from __future__ import annotations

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


def _merge(tmp_path: Path, monkeypatch, capsys, probe: dict) -> tuple[int, dict, str]:
    path = tmp_path / "stack-probe.json"
    path.write_text(json.dumps(probe), encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(path))
    monkeypatch.delenv("L9_STACK_SAFE_MERGE_DRY_RUN", raising=False)
    monkeypatch.setattr(stack_safe_merge, "_account_grant_path", lambda: tmp_path / "none.json")
    monkeypatch.setattr(stack_safe_merge, "_run", lambda argv: 0)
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


def test_live_path_dispatches_through_l9_release_dispatch_once(monkeypatch, capsys) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.setattr(mrd.l9_release, "load_pin", lambda path=None: {"pin": "x"})
    calls: list[tuple] = []
    record = mrd.after_merge(
        SLUG,
        "53",
        MERGE_COMMIT,
        planner=lambda repo, sha, pin: (0, BUMP, ""),
        dispatcher=lambda pin, slug: calls.append((pin, slug)) or {"html_url": RUN, "id": 42},
    )
    assert calls == [({"pin": "x"}, SLUG)]
    assert (record["status"], record["run"]) == ("dispatched", RUN)
    assert f"result=dispatched run={RUN}\n" in capsys.readouterr().err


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

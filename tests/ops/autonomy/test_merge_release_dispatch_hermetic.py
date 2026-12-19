"""Regression guard: no merge-driving unit test reaches the network through MC-A544.

``stack_safe_merge --run`` calls ``merge_release_dispatch.after_merge`` once it reads a merge
back. Without a probe file that ran ``live_plan``: a real ``git fetch`` of the pinned Core and
of the merged head, with no timeout. Fixtures that drive a merge without a probe file
(``_run_merge`` in test_stack_safe_merge_strict_rules.py, ``run_case`` in
test_stack_safe_merge_nonqueue_fixtures.py) passed locally only because
``~/.cache/l9-release/core`` was warm, and hung past pytest-timeout in CI.

The autouse ``_merge_release_dispatch_offline`` fixture in this directory's conftest.py
replaces the planner, refuses a real dispatch and fails any network git on the release path.
These tests prove each of those is in force, and that a full merge goes through the stub.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(HERE))

import merge_release_dispatch as mrd  # noqa: E402
import test_stack_safe_merge_classic_protection_disabled as cpd  # noqa: E402
import test_stack_safe_merge_strict_rules as g34  # noqa: E402

PIN = {
    "schema": "l9.release-core-pin/v1",
    "repository": "Quantum-L9/l9-ci-core",
    "runner_repository": "Quantum-L9/l9-repo-template",
    "revision": "a" * 40,
    "engine_module": "tools.l9_release",
    "runner_workflow": "release.yml",
    "runner_ref": "main",
    "runner_input": "repository",
}


def test_the_live_planner_is_replaced_in_every_autonomy_test() -> None:
    assert mrd.live_plan.__name__ == "offline_release_planner"
    assert mrd.live_plan.__module__.endswith("conftest")
    code, plan, _ = mrd.live_plan("o/r", "b" * 40, PIN)
    assert (code, plan) == (0, {"configured": "false"})
    release, reason = mrd.decide(code, plan)
    assert release is False
    assert reason == "repository declares no release (.l9/release.json absent)"


@pytest.mark.parametrize("subcommand", ["fetch", "clone", "ls-remote", "pull", "push"])
def test_network_git_on_the_release_path_fails_the_test(tmp_path: Path, subcommand: str) -> None:
    with pytest.raises(pytest.fail.Exception, match="hermetic violation"):
        mrd.l9_release._git(tmp_path, subcommand, "https://github.com/Quantum-L9/l9-ci-core")


def test_local_git_on_the_release_path_still_runs(tmp_path: Path) -> None:
    assert mrd.l9_release._git(tmp_path, "init", "--quiet").returncode == 0


def test_a_real_release_dispatch_fails_the_test() -> None:
    with pytest.raises(pytest.fail.Exception, match="hermetic violation"):
        mrd.l9_release.dispatch(PIN, "o/r")


def test_the_unstubbed_live_plan_is_caught_before_it_fetches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real ``live_plan``, called anyway, stops at its first fetch: cold cache or warm."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cold-cache"))
    spec = importlib.util.spec_from_file_location(
        "_unstubbed_merge_release_dispatch", REPO / "ops" / "autonomy" / "merge_release_dispatch.py"
    )
    assert spec and spec.loader
    real = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(real)
    assert real.l9_release is mrd.l9_release  # the guarded module, not a fresh copy
    with pytest.raises(pytest.fail.Exception, match=r"hermetic violation: .*git fetch"):
        real.live_plan("Quantum-L9/Cursor-Governance", "b" * 40, PIN)


def test_a_driven_merge_plans_through_the_offline_stub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """End to end: the shared ``_run_merge`` helper merges, and the release step stays offline."""
    planned: list[tuple[str, str]] = []

    def recording_planner(repo: str, sha: str, pin: dict[str, str]):
        planned.append((repo, sha))
        return 0, {"configured": "false"}, ""

    monkeypatch.setattr(mrd, "live_plan", recording_planner)
    code, calls, output = g34._run_merge(tmp_path, monkeypatch, cpd._eie(), capsys, slug=cpd.EIE)
    assert code == 0, output
    assert len(g34._merges(calls)) == 1, calls
    assert [repo for repo, _ in planned] == [cpd.EIE]
    assert f"RELEASE-DISPATCH slug={cpd.EIE}" in output
    assert "result=skipped" in output
    assert _merged_receipt(output)["release_dispatch"]["status"] == "skipped"


def _merged_receipt(output: str) -> dict:
    """The MERGED receipt stack_safe_merge prints (indented JSON) among other output."""
    decoder = json.JSONDecoder()
    for index, char in enumerate(output):
        if char != "{" or (index and output[index - 1] != "\n"):
            continue
        try:
            document, _ = decoder.raw_decode(output, index)
        except ValueError:
            continue
        if isinstance(document, dict) and document.get("status") == "MERGED":
            return document
    raise AssertionError(f"no MERGED receipt in output:\n{output}")

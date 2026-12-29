"""The nightly full suite of ``L9 Lint and Test`` must not share a cancelling
concurrency group with ``push`` to main.

Runs 48004909613 (2026-12-08) and 48731931607 (2026-12-11) were scheduled
full-suite runs cancelled seconds after a push run on ``refs/heads/main`` was
queued into the same group with ``cancel-in-progress: true``: the nightly never
reported. The scheduled and on-demand runs therefore carry their own group and
are never cancelled in progress; push / pull_request / merge_group keep
cancelling superseded runs.

Since 2026-12-29 the scheduled run holds only the whole-tree mypy: Core's
nightly-full-suite.yml owns the nightly test run.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "l9-lint-test.yml"


def _concurrency() -> dict:
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    concurrency = document["concurrency"]
    assert isinstance(concurrency, dict), concurrency
    return concurrency


def test_the_workflow_still_runs_on_both_schedule_and_push_to_main() -> None:
    triggers = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))[True]
    assert "schedule" in triggers
    assert "main" in triggers["push"]["branches"]


def test_scheduled_runs_get_a_group_of_their_own() -> None:
    group = str(_concurrency()["group"])
    assert "github.ref" in group
    assert "github.event_name" in group, (
        "the group must differ between schedule and push, or a push to main "
        "replaces or cancels the nightly run"
    )
    assert "'schedule'" in group
    assert "'workflow_dispatch'" in group


def test_scheduled_runs_are_never_cancelled_in_progress() -> None:
    cancel = _concurrency()["cancel-in-progress"]
    assert cancel is not True, "a literal true cancels the nightly full suite"
    text = str(cancel)
    assert "github.event_name != 'schedule'" in text
    assert "github.event_name != 'workflow_dispatch'" in text


def test_the_schedule_type_checks_the_whole_tree() -> None:
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    (mypy,) = [step for step in jobs["lint"]["steps"] if step.get("name") == "mypy"]
    assert "github.event_name == 'schedule'" in mypy["env"]["SCOPE"]
    assert "if" not in jobs["lint"]
    assert "if" not in mypy

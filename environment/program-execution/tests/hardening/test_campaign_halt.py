"""`pec halt` stops a campaign, and `pec resume` gives back what it took.

Everything runs offline on a made-up campaign in a temporary folder: the real
Controller CLI, a real git worktree, a real root-autonomy grant and the real
effect authorizer a worker's tool calls go through.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

_PE_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _PE_ROOT.parents[1]
_INTEGRATION = _PE_ROOT / "integrations" / "autonomy-control-plane"
_PEC_SCRIPTS = _PE_ROOT / "core" / "program-execution-controller-template" / "scripts"
_TUNNEL_ENV = ("L9_CAMPAIGN_TUNNEL", "L9_ALLOW_PEC_DIRECT")
_BY = ("--reason", "test", "--actor", "operator")


def _load(name: str, path: Path) -> Any:
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# APPEND, never insert(0): see peer_execution.imports.pe_script.
for _root in (_REPO_ROOT, _PE_ROOT, _PEC_SCRIPTS):
    if str(_root) not in sys.path:
        sys.path.append(str(_root))

helpers = _load("campaign_halt_helpers", _PEC_SCRIPTS / "tests" / "helpers.py")
authority_module = _load("campaign_halt_authority", _INTEGRATION / "program_authority.py")
grant_module = _load("campaign_halt_grant", _INTEGRATION / "grant.py")


def _pec_direct(*args: str) -> tuple[int, dict[str, Any]]:
    """The Controller CLI as an operator types it: no campaign variable set."""
    env = {key: value for key, value in os.environ.items() if key not in _TUNNEL_ENV}
    done = subprocess.run(
        [sys.executable, str(_PEC_SCRIPTS / "pec.py"), *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=45,
        env=env,
    )
    return done.returncode, json.loads(done.stdout)


class Campaign:
    """One made-up campaign with TASK-001 started under a root grant."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        _, self.repo, self.workspace = helpers.bootstrap_repo(root, two_tasks=True)
        self.contracts: dict[str, dict[str, Any]] = {}
        self._prepare("TASK-001", "docs/result.txt")
        self.grant = self.request_grant("TASK-001")
        self.run("start", "TASK-001", "--actor", "worker")

    def run(self, command: str, *args: str, expect: int = 0) -> dict[str, Any]:
        """A Controller command inside the campaign entrance."""
        value: dict[str, Any] = helpers.run_cli(
            command, *args, "--workspace", str(self.workspace), expect=expect
        )
        return value

    def _prepare(self, task_id: str, output: str) -> None:
        helpers.register_contract(self.root, self.workspace, task_id=task_id, output=output)
        self.run("claim", task_id, "--holder", "worker")
        self.run("prepare", task_id)
        rendered = self.run("render-contract", task_id)
        self.contracts[task_id] = json.loads(Path(rendered["contract"]).read_text("utf-8"))

    def prepare_second(self) -> None:
        self._prepare("TASK-002", "docs/second.txt")

    def request_grant(self, task_id: str) -> dict[str, Any]:
        value: dict[str, Any] = grant_module.grant_task_mutation(
            _REPO_ROOT, self.workspace, self.contracts[task_id]
        )
        return value

    def act(self, tool: str = "Write", **arguments: str) -> Any:
        """One tool call of the running worker, as its hook authorizes it."""
        worktree = self.workspace / "worktrees" / "TASK-001"
        arguments = arguments or {"file_path": str(worktree / "docs" / "result.txt")}
        authorizer = authority_module.ProgramBoundEffectAuthorizer(self.grant["autonomy_authority"])
        return authorizer.authorize(tool_name=tool, arguments=arguments)

    def halt(self) -> None:
        self.run("halt", *_BY)

    def resume(self) -> None:
        self.run("resume", *_BY)

    def task(self, task_id: str) -> tuple[Any, ...]:
        """State, lease and attempt count, from the Controller's own record."""
        connection = sqlite3.connect(self.workspace / "runtime" / "state.sqlite")
        try:
            row = connection.execute(
                "SELECT runtime_state, lease_id, attempts FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
        finally:
            connection.close()
        return tuple(row)

    def sql(self, statement: str, *values: str) -> None:
        connection = sqlite3.connect(self.workspace / "runtime" / "state.sqlite")
        try:
            with connection:
                connection.execute(statement, values)
        finally:
            connection.close()


@pytest.fixture
def campaign(tmp_path: Path) -> Campaign:
    return Campaign(tmp_path / "one")


def test_only_halt_runs_without_the_campaign_entrance(monkeypatch: pytest.MonkeyPatch) -> None:
    from pec import cli  # noqa: PLC0415
    from pec.controller import ControllerError  # noqa: PLC0415

    for name in _TUNNEL_ENV:
        monkeypatch.delenv(name, raising=False)
    cli.require_campaign_tunnel("halt")
    guarded = (
        "bootstrap relock fresh-workspace recover-execution reconcile reconcile-legacy "
        "draft-contract register-contract claim prepare render-contract start bind-dispatch "
        "record-attempt verify complete fail release-lease recover add-approval set-decision "
        "set-unknown evaluate-gate resume export-handoff close replan-propose replan-verify "
        "replan-activate replan-reject project-replan"
    ).split()
    for command in guarded:
        with pytest.raises(ControllerError, match="not a live campaign front door"):
            cli.require_campaign_tunnel(command)


@pytest.fixture
def runner(monkeypatch: pytest.MonkeyPatch) -> Any:
    """The campaign runner, bound to the peer that the test's grant names."""
    monkeypatch.setenv("L9_PE_AGENT_REF", "claude-code")
    monkeypatch.setenv("L9_PE_SURFACE", "claude-code-cli")
    monkeypatch.delenv("L9_PE_PROVIDER_REF", raising=False)
    return _load("campaign_halt_runner", _PE_ROOT / "scripts" / "run_campaign.py")


def test_work_halt_refused_resume_work(campaign: Campaign) -> None:
    """One campaign from start to end, with the halt typed as an operator types it."""
    where = ("--workspace", str(campaign.workspace))
    written = campaign.workspace / "worktrees/TASK-001/docs/result.txt"
    source = ("--source", "git:repo-a@HEAD:README.md", "--dest", "docs/result.txt")
    assert campaign.act().allowed
    running = campaign.task("TASK-001")
    assert running[0] == "EXECUTING"

    code, value = _pec_direct("halt", *where, *_BY)
    assert (code, value.get("global_halt")) == (0, True), value
    calls: list[tuple[str, dict[str, str]]] = [
        ("Write", {}),
        ("Read", {"file_path": "README.md"}),
        ("Bash", {"command": "python3 -m pytest docs"}),
    ]
    for tool, arguments in calls:
        decision = campaign.act(tool, **arguments)
        assert (decision.allowed, decision.code) == (False, "PROGRAM_HALTED"), decision
        assert "halted" in decision.message
    with pytest.raises(grant_module.AutonomyGrantError, match="PROGRAM_HALTED"):
        campaign.request_grant("TASK-001")
    refused = campaign.run("claim", "TASK-002", "--holder", "worker", expect=2)
    assert "global_halt" in refused["error"]
    for command in (
        ("write-from-git", "TASK-001", *source),
        ("run-generator", "TASK-001", "--generator", "0"),
    ):
        assert "halted" in campaign.run(*command, expect=2)["error"], command
    assert not written.exists()

    code, value = _pec_direct("resume", *where, *_BY)
    assert code == 2 and "not a live campaign front door" in value["error"]
    assert not campaign.act().allowed
    campaign.resume()
    assert campaign.act().allowed
    assert campaign.task("TASK-001") == running
    assert campaign.request_grant("TASK-001")["lease_id"] == campaign.grant["lease_id"]
    campaign.run("write-from-git", "TASK-001", *source)
    assert written.is_file()


def test_a_claimed_task_waits_for_resume_and_the_runner_does_not_fail_it(
    campaign: Campaign, runner: Any
) -> None:
    campaign.prepare_second()
    before = campaign.task("TASK-002")
    contract = campaign.contracts["TASK-002"]

    campaign.halt()
    with pytest.raises(runner.CampaignError, match="halted") as caught:
        runner._grant_root_authority(campaign.workspace, "TASK-002", contract, trace=None)
    assert caught.value.error_code == "PROGRAM_HALTED"
    refused = campaign.run("start", "TASK-002", "--actor", "worker", expect=2)
    assert "halted" in refused["error"]
    assert campaign.task("TASK-002") == before

    campaign.resume()
    grant = runner._grant_root_authority(campaign.workspace, "TASK-002", contract, trace=None)
    assert grant["authorized"]
    campaign.run("start", "TASK-002", "--actor", "worker")


def _prepare_batch(
    campaign: Campaign, runner: Any, monkeypatch: pytest.MonkeyPatch, second: Any
) -> Any:
    """The runner's batch loop over TASK-001, already prepared, and then `second`."""
    unit = {"task_id": "TASK-001", "already_submitted": False, "grant": campaign.grant}
    monkeypatch.setattr(runner, "enforce_fan_in_barrier", lambda *_args, **_kw: set())
    monkeypatch.setattr(runner, "scope_disjoint_lineage_limit", lambda: 1)
    monkeypatch.setattr(runner, "_plan_peer_task_batch", lambda *_args: ["TASK-001", "TASK-002"])
    monkeypatch.setattr(
        runner,
        "_prepare_peer_unit",
        lambda _workspace, task, *, trace: unit if task["id"] == "TASK-001" else second(),
    )
    with pytest.raises(runner.CampaignError) as caught:
        runner._default_execute_peer(campaign.workspace, "halt", hooks=None, live_prs=False)
    return caught.value


def test_a_halt_while_a_batch_is_prepared_keeps_the_prepared_tasks(
    campaign: Campaign, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(command: Any) -> tuple[Any, Any]:
        """(error, TASK-002 before it) when the halt arrives just before `command`."""
        before = campaign.task("TASK-002")

        def second() -> Any:
            campaign.halt()
            return command()

        return _prepare_batch(campaign, runner, monkeypatch, second), before

    def pec(*args: str) -> Any:
        return lambda: runner.pec_cmd(campaign.workspace, *args)

    def grant() -> Any:
        return runner._grant_root_authority(
            campaign.workspace, "TASK-002", campaign.contracts["TASK-002"], trace=None
        )

    running = campaign.task("TASK-001")
    steps = (
        (pec("claim", "TASK-002", "--holder", "make-campaign"), campaign.prepare_second),
        (grant, lambda: None),
        (pec("start", "TASK-002", "--actor", "make-campaign"), lambda: None),
    )
    for command, after_resume in steps:
        error, before = refused(command)
        assert error.error_code == "PROGRAM_HALTED", error
        assert "PROGRAM_HALTED: the campaign at" in str(error)
        assert campaign.task("TASK-001") == running
        assert campaign.task("TASK-002") == before
        assert grant_module.grant_lease_status(campaign.grant) == "ACTIVE"
        campaign.resume()
        assert campaign.act().allowed
        after_resume()


def test_any_other_refusal_in_a_batch_still_fails_the_prepared_tasks(
    campaign: Campaign, runner: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = _prepare_batch(
        campaign,
        runner,
        monkeypatch,
        lambda: runner.pec_cmd(campaign.workspace, "start", "TASK-002", "--actor", "make-campaign"),
    )
    assert error.error_code == "PEC_START_FAILED"
    assert campaign.task("TASK-001")[:2] == ("FAILED", None)
    assert grant_module.grant_lease_status(campaign.grant) == "REVOKED"


def test_an_expired_lease_goes_the_normal_way_after_resume(campaign: Campaign, runner: Any) -> None:
    campaign.prepare_second()
    campaign.halt()
    past = (datetime.now(tz=UTC) - timedelta(minutes=1)).isoformat()
    campaign.sql("UPDATE leases SET expires_at=?", past)
    assert campaign.act().code == "PROGRAM_HALTED"

    campaign.resume()
    assert campaign.act().code == "PROGRAM_PARENT_EXPIRED"
    # Any refusal but the halt still fails the task in the runner.
    with pytest.raises(runner.CampaignError, match="PROGRAM_PARENT_EXPIRED"):
        runner._grant_root_authority(
            campaign.workspace, "TASK-002", campaign.contracts["TASK-002"], trace=None
        )
    assert campaign.task("TASK-002")[:2] == ("FAILED", None)


def test_an_unreadable_halt_record_refuses(campaign: Campaign) -> None:
    assert campaign.act().allowed
    for damage in (
        "UPDATE meta SET value='not json' WHERE key='global_halt'",
        "UPDATE meta SET value='0' WHERE key='global_halt'",
        "DELETE FROM meta WHERE key='global_halt'",
        "DROP TABLE meta",
    ):
        campaign.sql(damage)
        decision = campaign.act()
        assert (decision.allowed, decision.code) == (False, "PROGRAM_HALT_UNREADABLE"), damage
        with pytest.raises(grant_module.AutonomyGrantError, match="PROGRAM_HALT_UNREADABLE"):
            campaign.request_grant("TASK-001")


def test_another_campaign_and_root_go_on(campaign: Campaign, tmp_path: Path) -> None:
    other = Campaign(tmp_path / "two")

    def root_answers() -> list[tuple[int, str, str]]:
        """Root's execution gate, as a root session's hook asks it."""
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("L9_AUTONOMY_", "L9_PE_"))
        }
        answers = []
        for command in ("git status", "git push --force origin main"):
            event = {
                "hook_event_name": "PreToolUse",
                "session_id": "campaign-halt-root",
                "cwd": str(campaign.repo),
                "tool_name": "Bash",
                "tool_input": {"command": command},
            }
            done = subprocess.run(
                [
                    sys.executable,
                    str(_REPO_ROOT / "ops/autonomy/local_execution_gate.py"),
                    "claude",
                ],
                input=json.dumps(event),
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
                env=env,
            )
            answers.append((done.returncode, done.stdout, done.stderr))
        return answers

    before = root_answers()
    assert before[0] != before[1]
    campaign.halt()
    assert root_answers() == before
    assert not campaign.act().allowed
    assert other.act().allowed
    assert other.request_grant("TASK-001")["lease_id"] == other.grant["lease_id"]
    other.run("claim", "TASK-002", "--holder", "worker", expect=2)

"""cto_land.py: one landing through the sanctioned merge tool, gated in process."""

from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import cto_land  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
SHA = "a" * 40
MERGE_SHA = "b" * 40


class Runner:
    def __init__(self, rc: int = 0, stdout: str = "", stderr: str = "") -> None:
        self.rc = rc
        self.stdout = stdout
        self.stderr = stderr
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str]) -> tuple[int, str, str]:
        self.calls.append(list(argv))
        return self.rc, self.stdout, self.stderr


class Gate:
    def __init__(self, reason: str | None = None) -> None:
        self.reason = reason
        self.commands: list[str] = []

    def __call__(self, command: str) -> str | None:
        self.commands.append(command)
        return self.reason


def _merged(**extra: Any) -> str:
    record = {
        "status": "MERGED",
        "repo": REPO,
        "pr": 7,
        "head_sha": SHA,
        "merge_commit_sha": MERGE_SHA,
        "method": "merge",
    }
    record.update(extra)
    return json.dumps(record, indent=2)


def _land(**kwargs: Any) -> tuple[int, dict[str, Any]]:
    kwargs.setdefault("repo", REPO)
    kwargs.setdefault("pr", "7")
    kwargs.setdefault("head_sha", SHA)
    return cto_land.land(**kwargs)


# --- argv -------------------------------------------------------------------


def test_argv_runs_the_one_merge_tool_at_the_exact_head() -> None:
    argv = cto_land.build_argv(REPO, "7", SHA)
    assert Path(argv[1]).resolve() == (REPO_ROOT / "ops/autonomy/stack_safe_merge.py").resolve()
    assert argv[2:] == ["--repo", REPO, "--pr", "7", "--head-sha", SHA, "--run"]


def test_argv_carries_keep_branch_and_long_lived_bases() -> None:
    argv = cto_land.build_argv(REPO, "7", SHA, keep_branch=True, long_lived_bases=("Staging",))
    assert "--keep-branch" in argv
    assert argv[argv.index("--long-lived-base") + 1] == "Staging"


def test_argv_never_carries_admin_or_force() -> None:
    argv = cto_land.build_argv(REPO, "7", SHA, keep_branch=True, long_lived_bases=("x",))
    assert not {"--admin", "--force", "-f"} & set(argv)


# --- validation -------------------------------------------------------------


@pytest.mark.parametrize(
    ("repo", "pr", "sha"),
    [
        ("not-a-repo", "7", SHA),
        ("a/b/c", "7", SHA),
        (REPO, "seven", SHA),
        (REPO, "0", SHA),
        (REPO, "7", "a" * 39),
        (REPO, "7", "A" * 40),
        (REPO, "7", ""),
        (REPO, "7", "g" * 40),
    ],
)
def test_invalid_input_refuses_before_gate_and_executor(repo: str, pr: str, sha: str) -> None:
    gate, runner = Gate(), Runner(stdout=_merged())
    code, record = cto_land.land(repo, pr, sha, gate=gate, runner=runner)
    assert code == 2
    assert record["status"] == "USAGE"
    assert gate.commands == []
    assert runner.calls == []


def test_long_lived_base_with_spaces_is_refused() -> None:
    gate, runner = Gate(), Runner(stdout=_merged())
    code, _ = _land(long_lived_bases=("a b",), gate=gate, runner=runner)
    assert code == 2
    assert runner.calls == []


# --- gate -------------------------------------------------------------------


def test_gate_is_asked_about_the_exact_command_before_running() -> None:
    gate, runner = Gate(), Runner(stdout=_merged())
    _land(gate=gate, runner=runner)
    assert gate.commands == [shlex.join(runner.calls[0])]


def test_gate_denial_never_runs_the_executor() -> None:
    gate, runner = Gate("swarm child never merges"), Runner(stdout=_merged())
    code, record = _land(gate=gate, runner=runner)
    assert code == cto_land.GATE_DENIED_EXIT
    assert record["status"] == "GATE_DENIED"
    assert "swarm child" in record["reason"]
    assert runner.calls == []


def test_default_gate_is_merge_gate_evaluate(monkeypatch: pytest.MonkeyPatch) -> None:
    import merge_gate

    seen: list[tuple[str, dict[str, Any]]] = []

    def fake_evaluate(tool_name: str, tool_input: dict[str, Any], **_: Any) -> str | None:
        seen.append((tool_name, tool_input))
        return "denied by merge_gate"

    monkeypatch.setattr(merge_gate, "evaluate", fake_evaluate)
    runner = Runner(stdout=_merged())
    code, record = _land(runner=runner)
    assert code == cto_land.GATE_DENIED_EXIT
    assert record["reason"] == "denied by merge_gate"
    assert seen and seen[0][0] == "Bash"
    assert "stack_safe_merge.py" in seen[0][1]["command"]
    assert "--run" in seen[0][1]["command"]
    assert runner.calls == []


def test_default_gate_denies_a_registered_swarm_child(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import session_role

    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path))
    for name in session_role.SESSION_ENVS:
        monkeypatch.setenv(name, "child-session")
    session_role.register_child("cto-session", session_id="child-session")
    runner = Runner(stdout=_merged())
    code, _ = _land(runner=runner)
    assert code == cto_land.GATE_DENIED_EXIT
    assert runner.calls == []


def test_gate_exception_fails_closed() -> None:
    def broken(command: str) -> str | None:
        raise RuntimeError("probe down")

    runner = Runner(stdout=_merged())
    code, record = _land(gate=broken, runner=runner)
    assert code == cto_land.GATE_DENIED_EXIT
    assert "probe down" in record["reason"]
    assert runner.calls == []


# --- result mapping ---------------------------------------------------------


def test_merged_record_is_reported_with_merge_commit() -> None:
    code, record = _land(gate=Gate(), runner=Runner(stdout=_merged()))
    assert code == 0
    assert record["schema"] == "l9.cto-land.v1"
    assert record["status"] == "MERGED"
    assert record["merge_commit_sha"] == MERGE_SHA
    assert record["head_sha"] == SHA
    assert record["grants_permission"] is False


def test_queue_merge_record_is_reported() -> None:
    queued = json.dumps(
        {
            "repo": REPO,
            "queue": [
                {
                    "status": "MERGED",
                    "pr": "7",
                    "granted_head": SHA,
                    "merge_commit_sha": MERGE_SHA,
                }
            ],
        }
    )
    code, record = _land(gate=Gate(), runner=Runner(stdout=queued))
    assert code == 0
    assert record["status"] == "MERGED"
    assert record["merge_commit_sha"] == MERGE_SHA


def test_exit_zero_without_a_merged_record_is_not_merged() -> None:
    code, record = _land(gate=Gate(), runner=Runner(stdout="dry run argv only\n"))
    assert code == cto_land.MERGE_UNVERIFIED_EXIT
    assert record["status"] == "MERGE_UNVERIFIED"


def test_merged_record_for_another_head_is_not_merged() -> None:
    code, record = _land(gate=Gate(), runner=Runner(stdout=_merged(head_sha="c" * 40)))
    assert code == cto_land.MERGE_UNVERIFIED_EXIT
    assert record["status"] == "MERGE_UNVERIFIED"


@pytest.mark.parametrize(
    ("rc", "status"),
    [(3, "MERGE_PENDING"), (4, "MERGE_UNVERIFIED"), (5, "UNBOUND_QUEUE"), (1, "FAIL"), (2, "FAIL")],
)
def test_executor_exit_codes_map_and_pass_through(rc: int, status: str) -> None:
    stdout = json.dumps({"status": "MERGE_PENDING", "reason": "no authorization"})
    code, record = _land(gate=Gate(), runner=Runner(rc=rc, stdout=stdout, stderr="why"))
    assert code == rc
    assert record["status"] == status
    assert record["executor_rc"] == rc
    assert record["merge_commit_sha"] is None
    assert "why" in record["stderr"]


# --- CLI --------------------------------------------------------------------


def test_cli_rejects_admin() -> None:
    with pytest.raises(SystemExit) as exc:
        cto_land.main(["land", "--repo", REPO, "--pr", "7", "--head-sha", SHA, "--admin"])
    assert exc.value.code == 2


def test_cli_requires_head_sha() -> None:
    with pytest.raises(SystemExit) as exc:
        cto_land.main(["land", "--repo", REPO, "--pr", "7"])
    assert exc.value.code == 2


def test_cli_prints_one_json_record(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cto_land, "_default_gate", lambda command: None)
    monkeypatch.setattr(cto_land, "_default_runner", Runner(stdout=_merged()))
    code = cto_land.main(["land", "--repo", REPO, "--pr", "7", "--head-sha", SHA])
    assert code == 0
    assert json.loads(capsys.readouterr().out)["status"] == "MERGED"


def test_module_never_calls_a_merge_transport_itself() -> None:
    text = (REPO_ROOT / "ops/autonomy/cto_land.py").read_text(encoding="utf-8")
    assert " ".join(("gh", "pr", "merge")) not in text
    assert "/merge" not in text
    assert "auto_merge" not in text


# --- identity is observed, never invented -----------------------------------


def _unverified(record: dict[str, Any]) -> None:
    rc, out = _land(gate=Gate(), runner=Runner(stdout=json.dumps(record)))
    assert rc == cto_land.MERGE_UNVERIFIED_EXIT
    assert out["status"] == "MERGE_UNVERIFIED"
    assert out["head_sha"] == SHA
    assert out["merge_commit_sha"] is None


@pytest.mark.parametrize(
    "record",
    [
        {"status": "MERGED", "repo": REPO, "pr": 7, "merge_commit_sha": MERGE_SHA},
        {
            "status": "MERGED",
            "repo": "other/repo",
            "pr": 8,
            "head_sha": SHA,
            "merge_commit_sha": MERGE_SHA,
        },
        {"status": "MERGED", "repo": REPO, "pr": 7, "head_sha": SHA},
        {
            "repo": REPO,
            "queue": [
                {
                    "status": "MERGED",
                    "pr": 7,
                    "granted_head": "c" * 40,
                    "merge_commit_sha": MERGE_SHA,
                }
            ],
        },
    ],
)
def test_land_never_invents_or_rebinds_executor_identity(record: dict[str, Any]) -> None:
    _unverified(record)


def test_valid_queue_granted_head_is_merged() -> None:
    record = {
        "repo": REPO,
        "queue": [
            {
                "status": "MERGED",
                "repo": REPO,
                "pr": 7,
                "granted_head": SHA,
                "merge_commit_sha": MERGE_SHA,
                "merged_by": "operator",
            }
        ],
    }
    rc, out = _land(gate=Gate(), runner=Runner(stdout=json.dumps(record)))
    assert rc == 0
    assert out["status"] == "MERGED"
    assert out["head_sha"] == SHA
    assert out["merge_commit_sha"] == MERGE_SHA


def test_queue_envelope_for_another_repo_is_not_merged() -> None:
    _unverified(
        {
            "repo": "other/repo",
            "queue": [
                {
                    "status": "MERGED",
                    "repo": REPO,
                    "pr": 7,
                    "granted_head": SHA,
                    "merge_commit_sha": MERGE_SHA,
                }
            ],
        }
    )


def test_duplicate_matching_queue_rows_are_not_merged() -> None:
    row = {
        "status": "MERGED",
        "repo": REPO,
        "pr": 7,
        "granted_head": SHA,
        "merge_commit_sha": MERGE_SHA,
    }
    _unverified({"repo": REPO, "queue": [row, dict(row)]})


def test_invalid_merge_sha_is_not_merged() -> None:
    _unverified(
        {
            "status": "MERGED",
            "repo": REPO,
            "pr": 7,
            "head_sha": SHA,
            "merge_commit_sha": "not-a-sha",
        }
    )

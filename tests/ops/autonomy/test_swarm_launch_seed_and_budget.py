"""FACTORY-RELIABILITY-01 SWARM-LAUNCH: the launch carries its brief, and the gate decides in 5 s.

Spec: docs/campaigns/FACTORY-RELIABILITY-01/lanes/SWARM-LAUNCH.md.

1. ``cto_mode.py launch-spec --brief B`` emits ``create_session.prompt`` equal to B's text, so
   the CTO passes ``create_session`` unchanged and never pastes the brief by hand.
2. The swarm role gate's hold decision lands inside the 5 s budget, end to end through the
   registered launcher, while the registry hangs; a slow registry is a deny, never an allow.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CTO_MODE = ROOT / "ops" / "autonomy" / "cto_mode.py"
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import projection_mode  # noqa: E402  (read-only: the expected stub revision)


def _this_checkouts(name: str):  # noqa: ANN202
    """This checkout's module, loaded by path under a private name: another test in the same
    worker can import the live governance clone's copy under the bare name first."""
    spec = importlib.util.spec_from_file_location(
        f"_swarm_launch_{name}", ROOT / "ops" / "autonomy" / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


swarm_role_gate = _this_checkouts("swarm_role_gate")

BUDGET_S = 5.0
PREFIX = "mcp__claude-code-remote__"
REPOS = [f"o/r{index}" for index in range(9)]

BUILDER = """# Lane X: an example builder lane
Brief-Kind: builder

## WRITE PATHS
- ops/autonomy/example.py

## SPEC
docs/campaigns/x/lanes/X_EXAMPLE.md
- launch-spec carries the brief as the seed prompt

## PUBLISH
Finish with `PR_REMEDIATE=0 make pr`, then write CTO-STATUS: ready-to-merge.
"""

AUDITOR = """# Auditor for campaign X
Brief-Kind: auditor

Audit every lane PR against its spec.
"""


def _stub_env() -> dict[str, str]:
    env = dict(os.environ)
    env["L9_STUB_REVISION"] = projection_mode.launch_preflight({}, Path("/nonexistent"))[
        "stub_revision_expected"
    ]
    for name in (
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_SESSION_ID",
        "L9_SESSION_ID",
        "CLAUDE_CODE_REMOTE_SESSION_ID",
    ):
        env.pop(name, None)
    return env


def _launch_spec(tmp_path: Path, brief_text: str | None, *extra: str) -> dict:
    workspace = tmp_path / "ws"
    workspace.mkdir(exist_ok=True)
    argv = [
        sys.executable,
        str(CTO_MODE),
        "launch-spec",
        "--cto-session",
        "session_cto_seed",
        "--lane-repo",
        "acme/lane",
        "--model",
        "child-model-x",
        "--workspace",
        str(workspace),
        *extra,
    ]
    if brief_text is not None:
        brief = tmp_path / "BRIEF.md"
        brief.write_text(brief_text, encoding="utf-8")
        argv += ["--brief", str(brief)]
    done = subprocess.run(argv, capture_output=True, text=True, env=_stub_env(), timeout=120)
    assert done.returncode == 0, (done.returncode, done.stdout, done.stderr)
    return json.loads(done.stdout)


# --- (1) launch-spec seeds the child with its brief ----------------------------------------------


def test_a_builder_launch_carries_the_brief_as_create_session_prompt(tmp_path: Path) -> None:
    spec = _launch_spec(tmp_path, BUILDER)
    assert spec["create_session"]["prompt"] == BUILDER


def test_an_auditor_launch_carries_its_brief_as_create_session_prompt(tmp_path: Path) -> None:
    spec = _launch_spec(tmp_path, AUDITOR, "--role", "auditor")
    assert spec["create_session"]["prompt"] == AUDITOR


def test_the_seed_prompt_is_the_brief_the_spec_hashes(tmp_path: Path) -> None:
    spec = _launch_spec(tmp_path, BUILDER)
    prompt = spec["create_session"]["prompt"]
    assert hashlib.sha256(prompt.encode("utf-8")).hexdigest() == spec["brief"]["sha256"]


def test_a_launch_without_a_brief_has_no_seed_prompt(tmp_path: Path) -> None:
    """--role cto takes no brief, so there is nothing to seed and no empty prompt is sent."""
    spec = _launch_spec(tmp_path, None, "--role", "cto")
    assert "prompt" not in spec["create_session"]


# --- (2) the gate decides inside the 5 s budget ---------------------------------------------------


def _swarm_hook_timeout(settings: Path) -> float:
    data = json.loads(settings.read_text(encoding="utf-8"))
    for group in data["hooks"]["PreToolUse"]:
        for hook in group["hooks"]:
            if "swarm_role_gate_wrap.py" in hook["command"]:
                return float(hook["timeout"])
    raise AssertionError("swarm_role_gate_wrap.py is not registered")


def test_the_hold_deadline_leaves_the_decision_inside_the_budget() -> None:
    # Interpreter start-up and the launcher must fit in what the deadline leaves of 5 s.
    assert swarm_role_gate.HOLD_DEADLINE_S <= BUDGET_S - 1.0


def test_the_registered_hook_denies_a_hanging_registry_inside_5s(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / ".cursor-governance").symlink_to(ROOT)
    stub = tmp_path / "bin"
    stub.mkdir()
    gh = stub / "gh"
    gh.write_text("#!/bin/sh\nsleep 60\n", encoding="utf-8")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    ws = tmp_path / "ws"
    ws.mkdir()
    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{stub}:{os.environ['PATH']}",
        "L9_SESSION_ROLE_DIR": str(tmp_path / "roles"),
        "L9_CTO_POOL_DIR": str(tmp_path / "pools"),
        "L9_HOLD_CACHE_DIR": str(tmp_path / "hold-cache"),
        "CLAUDE_CODE_SESSION_ID": "cto-budget",
        "CLAUDE_CODE_ENTRYPOINT": "cli",
    }
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "ops" / "autonomy" / "cto_campaign.py"),
            "--workspace",
            str(ws),
            "init",
            "--campaign",
            "CG-BUDGET",
            "--cto-session",
            "cto-budget",
            *[arg for repo in REPOS for arg in ("--repo", repo)],
        ],
        check=True,
        capture_output=True,
        env=env,
        cwd=ws,
    )
    event = {
        "tool_name": PREFIX + "create_session",
        "session_id": "cto-budget",
        "cwd": str(ws),
        "tool_input": {
            "append_system_prompt": swarm_role_gate.CHILD_REPORTING_SENTINEL + ": transcript only."
        },
    }
    adapter = ROOT / "environment" / "agents" / "adapters" / "claude-code"
    timeout = _swarm_hook_timeout(adapter / "settings.template.json")
    started = time.monotonic()
    done = subprocess.run(
        [
            "bash",
            str(adapter / "hooks" / "l9_hook_exec.sh"),
            "--class",
            "gate",
            "swarm_role_gate_wrap.py",
        ],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
        cwd=ws,
        timeout=timeout,
    )
    elapsed = time.monotonic() - started
    decision = json.loads(done.stdout)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny", done.stdout
    assert "cannot be read" in decision["permissionDecisionReason"]
    assert elapsed < BUDGET_S, f"decided in {elapsed:.2f}s, budget {BUDGET_S}s"


# --- (3) #1667's killed-hook gap: the gate always answers before the host can kill it ---------


def test_a_gate_that_cannot_decide_denies_inside_the_budget(tmp_path: Path) -> None:
    """Whatever stalls evaluate(), main() answers deny inside 5 s, so the host never kills a
    hook that has not decided (a killed hook is non-blocking to the host: it runs the tool)."""
    script = tmp_path / "stall.py"
    gate = str(ROOT / "ops" / "autonomy" / "swarm_role_gate.py")
    script.write_text(
        "import importlib.util, sys, time\n"
        f"spec = importlib.util.spec_from_file_location('g', {gate!r})\n"
        "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
        "g.evaluate = lambda *a, **k: time.sleep(60)\n"
        "raise SystemExit(g.main())\n",
        encoding="utf-8",
    )
    event = {"tool_name": PREFIX + "create_session", "session_id": "s", "tool_input": {}}
    started = time.monotonic()
    done = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "PYTHONPATH": str(ROOT / "ops" / "autonomy")},
    )
    elapsed = time.monotonic() - started
    assert done.returncode == 0, (done.returncode, done.stderr)
    decision = json.loads(done.stdout)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny", done.stdout
    assert "did not decide" in decision["permissionDecisionReason"]
    assert elapsed < BUDGET_S, f"answered in {elapsed:.2f}s, budget {BUDGET_S}s"


def test_a_decided_gate_prints_exactly_one_answer(tmp_path: Path) -> None:
    """The watchdog never adds a second answer to a gate that decided in time."""
    event = {"tool_name": "Read", "session_id": "s", "tool_input": {}}
    done = subprocess.run(
        [sys.executable, str(ROOT / "ops" / "autonomy" / "swarm_role_gate.py")],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "", done.stdout


# --- (4) launch-spec's spec refusal names the form it expects ------------------------------------


def test_the_spec_refusal_names_the_expected_spec_file_form(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    brief = tmp_path / "BRIEF.md"
    brief.write_text(BUILDER.replace("docs/campaigns/x/lanes/X_EXAMPLE.md\n", ""), "utf-8")
    done = subprocess.run(
        [
            sys.executable,
            str(CTO_MODE),
            "launch-spec",
            "--cto-session",
            "session_cto_seed",
            "--lane-repo",
            "acme/lane",
            "--model",
            "m",
            "--workspace",
            str(workspace),
            "--brief",
            str(brief),
        ],
        capture_output=True,
        text=True,
        env=_stub_env(),
        timeout=120,
    )
    assert done.returncode == 4, (done.stdout, done.stderr)
    verdict = json.loads(done.stdout)
    assert verdict["reason"] == "BRIEF_SPEC_ACCEPTANCE_MISSING"
    assert "## SPEC" in verdict["expected"]
    assert "Spec file: docs/campaigns/<campaign>/lanes/<LANE>.md" in verdict["expected"]
    # The named form is itself admitted: following the hint clears the refusal.
    fixed = BUILDER.replace(
        "docs/campaigns/x/lanes/X_EXAMPLE.md\n", "Spec file: docs/campaigns/c/lanes/L.md\n"
    )
    (tmp_path / "ok").mkdir()
    assert _launch_spec(tmp_path / "ok", fixed)["brief"]["kind"] == "builder"


# --- (5) liveness reads the host's real list_sessions rows ------------------------------------
# Shapes observed on 2026-12-09 from list_sessions(mine): the host wraps the page in "ccr",
# spells states SESSION_STATUS_BUCKET_* / SESSION_STATUS_*, and reports the run state in
# "session_status". A child created and never started has updated_at within moments of
# created_at and no task_summary or post_turn_summary.

_POOL = [
    {"session": "session_ns", "lane": "L-NS", "state": "assigned"},
    {"session": "session_fail", "lane": "L-F", "state": "working"},
    {"session": "session_idle", "lane": "L-I", "state": "working"},
    {"session": "session_live", "lane": "L-L", "state": "working"},
    {"session": "session_fresh", "lane": "L-FR", "state": "assigned"},
]
_NOW = "2026-12-09T00:30:00Z"


def _row(session: str, status: str, bucket: str, created: str, updated: str, **extra) -> dict:
    return {
        "id": session,
        "session_status": f"SESSION_STATUS_{status}",
        "status_bucket": f"SESSION_STATUS_BUCKET_{bucket}",
        "created_at": created,
        "updated_at": updated,
        **extra,
    }


def _host_dump() -> dict:
    return {
        "ccr": {
            "data": [
                _row(
                    "session_ns",
                    "IDLE",
                    "COMPLETED",
                    "2026-12-09T00:00:00.910816Z",
                    "2026-12-09T00:00:00.930811Z",
                ),
                _row(
                    "session_fail",
                    "IDLE",
                    "FAILED",
                    "2026-12-09T00:00:00Z",
                    "2026-12-09T00:20:00Z",
                    task_summary="ran",
                ),
                _row(
                    "session_idle",
                    "IDLE",
                    "REVIEW_READY",
                    "2026-12-09T00:00:00Z",
                    "2026-12-09T00:20:00Z",
                    task_summary="ran",
                ),
                _row(
                    "session_live",
                    "RUNNING",
                    "WORKING",
                    "2026-12-09T00:00:00Z",
                    "2026-12-09T00:29:00Z",
                    task_summary="working",
                ),
                _row(
                    "session_fresh",
                    "RUNNING",
                    "WORKING",
                    "2026-12-09T00:29:00Z",
                    "2026-12-09T00:29:00Z",
                ),
            ],
            "has_more": False,
        }
    }


def _liveness() -> list[str]:
    import importlib.util as util

    spec = util.spec_from_file_location(
        "_swarm_launch_cto_campaign", ROOT / "ops" / "autonomy" / "cto_campaign.py"
    )
    assert spec and spec.loader
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from datetime import datetime

    now = datetime.fromisoformat(_NOW.replace("Z", "+00:00"))
    return module.stalled_children(_host_dump(), _POOL, now=now)


def test_a_child_created_and_never_started_is_reported() -> None:
    lines = _liveness()
    assert any(line.startswith("NEVER-STARTED session_ns (lane L-NS)") for line in lines), lines


def test_a_just_created_child_is_not_yet_never_started() -> None:
    assert not any("session_fresh" in line for line in _liveness())


def test_host_spelled_failed_and_idle_states_are_stalled() -> None:
    lines = _liveness()
    assert "STALLED session_fail failed (lane L-F); wake it" in lines, lines
    assert any(line.startswith("STALLED session_idle idle with open work") for line in lines)
    assert not any("session_live" in line for line in lines)

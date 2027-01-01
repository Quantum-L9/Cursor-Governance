"""FACTORY-RELIABILITY-01 SWARM-LAUNCH: the launch carries its brief, and the gate decides in 5 s.

Spec: docs/campaigns/FACTORY-RELIABILITY-01/lanes/SWARM-LAUNCH.md.

1. ``cto_mode.py launch-spec --brief B`` emits ``create_session.prompt`` equal to B's text, so
   the CTO passes ``create_session`` unchanged and never pastes the brief by hand.
2. The swarm role gate's hold decision lands inside the 5 s budget, end to end through the
   registered launcher, while the registry hangs; a slow registry is a deny, never an allow.
"""

from __future__ import annotations

import fcntl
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
import pytest  # noqa: E402
import session_role  # noqa: E402
import session_state  # noqa: E402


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
Finish with `PR_REMEDIATE=1 make pr`, then write CTO-STATUS: ready-to-merge.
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


@pytest.mark.parametrize(
    "raw",
    [
        BUILDER.encode("utf-8"),
        BUILDER.replace("\n", "\r\n").encode("utf-8"),
        ("\ufeff" + BUILDER + "- non-ASCII stays exact: \u2014 \u00e9 \U0001f680  \t").encode(
            "utf-8"
        ),
        BUILDER.rstrip("\n").encode("utf-8"),
    ],
    ids=["lf", "crlf", "bom-unicode-trailing-space", "no-final-newline"],
)
def test_the_seed_prompt_is_byte_for_byte_the_brief_file(tmp_path: Path, raw: bytes) -> None:
    """Digest fidelity: the prompt the child receives encodes to exactly the brief file's bytes,
    so sha256(prompt) is the recorded brief.sha256 and the file's own sha256."""
    workspace = tmp_path / "ws"
    workspace.mkdir()
    brief = tmp_path / "BRIEF.md"
    brief.write_bytes(raw)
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
    assert done.returncode == 0, (done.stdout, done.stderr)
    spec = json.loads(done.stdout)
    prompt = spec["create_session"]["prompt"]
    assert prompt.encode("utf-8") == raw
    digest = hashlib.sha256(raw).hexdigest()
    assert spec["brief"]["sha256"] == digest
    assert hashlib.sha256(prompt.encode("utf-8")).hexdigest() == digest


SEED_UUID = "5eed0000-0000-4000-8000-00000000c0de"
MASTER = "session_cto_seed"  # the --cto-session _launch_spec passes
CTO_LAUNCHES = pytest.mark.parametrize(
    "mode",
    [(), pytest.param(("--mode", "lcto-pec"), marks=pytest.mark.optional_consumer)],
    ids=["lcto", "lcto-pec"],
)


def _commission_reason(seed: str, issuer: str) -> str | None:
    """The auditor's own check, on ``seed`` as the server records a create_session message."""
    message = {"content": seed, "role": "user"}
    catchall = {"message": message, "inbound_origin": session_role.SEED_ORIGIN}
    user = {"uuid": SEED_UUID, "internal_anthropic_catchall": catchall}
    response = json.dumps({"ccr": {"data": [{"user": user}]}})
    return session_role.seed_commission_event_reason(response, SEED_UUID, issuer)


@CTO_LAUNCHES
def test_a_cto_launch_is_seeded_with_its_registration_command(
    tmp_path: Path, mode: tuple[str, ...]
) -> None:
    """--role cto takes no brief: the seed is the registration command its auditor looks for."""
    spec = _launch_spec(tmp_path, None, "--role", "cto", *mode)
    create = spec["create_session"]
    seed = create["prompt"]
    head = "<role_registration>FIRST ACTION, ROLE REGISTRATION: run "
    tail = ".</role_registration>\n\n"
    command = seed.removeprefix(head).removesuffix(tail)
    assert seed == f"{head}{command}{tail}"
    # With no assignment the seed names no objective, so State waits for a later prompt.
    assert session_state.objective_of(seed) == ""
    assert command.endswith(f'/session_role.py" register-cto --reports-to {MASTER}')
    assert command in create["append_system_prompt"]  # the contract's own command, not a copy
    assert _commission_reason(seed, MASTER) is None
    assert _commission_reason(seed, "session_other_master") == (
        f"launch seed reports to ['{MASTER}'], not session_other_master"
    )


@CTO_LAUNCHES
def test_an_assignment_appended_to_the_cto_seed_keeps_it_valid(
    tmp_path: Path, mode: tuple[str, ...]
) -> None:
    spec = _launch_spec(tmp_path, None, "--role", "cto", *mode)
    assert "Append the assignment to the end of create_session.prompt" in spec["assignment"]
    seed = spec["create_session"]["prompt"] + "Campaign: C-1\nLane: L-1\n\nCoordinate acme/lane.\n"
    assert _commission_reason(seed, MASTER) is None
    assert _commission_reason(seed, "session_other_master") is not None
    # The assignment's binding lines are still read from the seed's head.
    assert session_state.binding_of(seed) == ({"campaign": "C-1", "lane": "L-1"}, None)
    # Replacing the seed, which is what the note forbids, is what breaks the commission.
    assert _commission_reason("Coordinate acme/lane.", MASTER) == (
        "launch seed carries no register-cto --reports-to line"
    )


@pytest.mark.parametrize("prompt", ["", 'run "/p" "/x/session_role.py" register-cto'])
def test_a_launch_prompt_without_the_registration_command_is_refused(prompt: str) -> None:
    with pytest.raises(
        projection_mode.ContractError, match="REPORTING_CTO_REGISTRATION_COMMAND_UNRESOLVED"
    ):
        projection_mode.reporting_cto_seed(prompt, MASTER)


@pytest.mark.parametrize("brief", [BUILDER, AUDITOR], ids=["coding-agent", "auditor"])
def test_other_launches_carry_no_assignment_note(tmp_path: Path, brief: str) -> None:
    role = "auditor" if brief == AUDITOR else "coding-agent"
    assert "assignment" not in _launch_spec(tmp_path, brief, "--role", role)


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


#: The registry as the gate meets it: hanging, refusing the connection, or answering 503.
UNAVAILABLE_REGISTRIES = {
    "hanging": "#!/bin/sh\nsleep 60\n",
    "connection-refused": (
        "#!/bin/sh\necho 'dial tcp 140.82.112.6:443: connect: connection refused' >&2\nexit 1\n"
    ),
    "http-503": (
        '#!/bin/sh\necho \'{"message":"Service Unavailable"}\'\n'
        "echo 'gh: Service Unavailable (HTTP 503)' >&2\nexit 1\n"
    ),
}


@pytest.mark.parametrize("registry", sorted(UNAVAILABLE_REGISTRIES))
def test_the_registered_hook_denies_an_unavailable_registry_inside_5s(
    tmp_path: Path, registry: str
) -> None:
    """A registry that hangs or is unavailable denies the launch, through the real launcher,
    inside the 5 s budget; never an allow by default."""
    home = tmp_path / "home"
    home.mkdir()
    (home / ".cursor-governance").symlink_to(ROOT)
    stub = tmp_path / "bin"
    stub.mkdir()
    gh = stub / "gh"
    gh.write_text(UNAVAILABLE_REGISTRIES[registry], encoding="utf-8")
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


def _slow_ledger_gate(
    tmp_path: Path, authority: str, seconds: float, hook_age: float | None = 0.0
) -> dict[str, object]:
    """Run main() with a ledger whose reads take ``seconds``; shortened deadlines.

    ``hook_age``: how long the hook had already been running (the launcher's venv wait).
    """
    script = tmp_path / "slow_ledger.py"
    gate = str(ROOT / "ops" / "autonomy" / "swarm_role_gate.py")
    script.write_text(
        "import importlib.util, sys, time, types\n"
        f"spec = importlib.util.spec_from_file_location('g', {gate!r})\n"
        "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)\n"
        "g.WATCHDOG_S, g.LEDGER_WATCHDOG_S = 1.0, 3.0\n"
        "class LedgerError(Exception): pass\n"
        "ledger = types.SimpleNamespace(LedgerError=LedgerError,\n"
        f"    ledger_authority=lambda ws: {authority!r})\n"
        "def evaluate(*a, **k):\n"
        "    g._allow_state_ledger_time(ledger, None)\n"
        f"    time.sleep({seconds!r})\n"
        "    return 'decided'\n"
        "g.evaluate = evaluate\n"
        f"raise SystemExit(g.main({hook_age!r}))\n",
        encoding="utf-8",
    )
    event = {"tool_name": PREFIX + "create_session", "session_id": "s", "tool_input": {}}
    done = subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "PYTHONPATH": str(ROOT / "ops" / "autonomy")},
    )
    assert done.returncode == 0, (done.returncode, done.stderr)
    assert len(done.stdout.splitlines()) == 1, done.stdout
    return json.loads(done.stdout)["hookSpecificOutput"]


def test_a_state_held_ledger_gets_time_to_decide(tmp_path: Path) -> None:
    decision = _slow_ledger_gate(tmp_path, "state", 1.6)
    assert decision["permissionDecisionReason"] == "decided"


def test_a_state_held_ledger_that_misses_its_deadline_is_still_denied(tmp_path: Path) -> None:
    decision = _slow_ledger_gate(tmp_path, "state", 20.0)
    assert decision["permissionDecision"] == "deny"
    assert "did not decide within 3s" in str(decision["permissionDecisionReason"])


def test_a_git_held_ledger_keeps_the_short_deadline(tmp_path: Path) -> None:
    decision = _slow_ledger_gate(tmp_path, "git", 20.0)
    assert "did not decide within 1s" in str(decision["permissionDecisionReason"])


def test_time_spent_before_the_gate_started_counts_against_the_deadline(tmp_path: Path) -> None:
    """The host's timeout covers the launcher's venv wait, so the gate must count it too."""
    began = time.monotonic()
    late = _slow_ledger_gate(tmp_path, "state", 20.0, hook_age=2.0)  # 1 s of 3 s is left
    assert "did not decide within 3s" in str(late["permissionDecisionReason"])
    spent = _slow_ledger_gate(tmp_path, "git", 20.0, hook_age=30.0)  # nothing is left
    assert "did not decide within 3s" in str(spent["permissionDecisionReason"])
    assert time.monotonic() - began < 2 * 3.0  # counting from main() would need 3 s + 1 s more


def test_an_unknown_hook_start_never_extends_the_deadline(tmp_path: Path) -> None:
    decision = _slow_ledger_gate(tmp_path, "state", 20.0, hook_age=None)
    assert "did not decide within 1s" in str(decision["permissionDecisionReason"])


@pytest.mark.skipif(not Path("/proc/self/stat").is_file(), reason="process age needs Linux /proc")
def test_the_hook_age_includes_the_wait_for_the_venv_lock(tmp_path: Path) -> None:
    """The real lock helper waits, then execs the interpreter: the age keeps the wait."""
    lock = tmp_path / "uv-environment.lock"
    lock.touch()
    probe = tmp_path / "age.py"
    probe.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT / 'ops' / 'autonomy')!r})\n"
        "import swarm_role_gate\n"
        "print(swarm_role_gate.hook_age_s())\n",
        encoding="utf-8",
    )
    helper = str(ROOT / "ops" / "scripts" / "uv_environment_lock.py")
    command = [sys.executable, helper, "exec-shared", "--lock", str(lock), "--wait", "10", "--"]
    with lock.open() as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        running = subprocess.Popen(
            [*command, sys.executable, str(probe)], stdout=subprocess.PIPE, text=True
        )
        time.sleep(1.5)
        assert running.poll() is None, "the helper did not wait for the held lock"
        fcntl.flock(held, fcntl.LOCK_UN)
        out, _ = running.communicate(timeout=20)
    assert 1.4 <= float(out) < 15, out


@pytest.mark.skipif(not Path("/proc/self/stat").is_file(), reason="process age needs Linux /proc")
def test_the_registered_entry_point_passes_the_hook_age(tmp_path: Path) -> None:
    """Run as the wrapper runs it (``runpy``, ``__main__``) in a process that looks 1000 s old."""
    script = tmp_path / "aged.py"
    gate = str(ROOT / "ops" / "autonomy" / "swarm_role_gate.py")
    script.write_text(
        "import runpy, time\n"
        "real = time.clock_gettime\n"
        "time.clock_gettime = lambda clock: real(clock) + 1000\n"
        f"runpy.run_path({gate!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    running = subprocess.Popen(
        [sys.executable, str(script)],
        stdin=subprocess.PIPE,  # held open and empty: only the watchdog can answer
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "ops" / "autonomy")},
    )
    assert running.stdin and running.stdout
    try:
        answer = json.loads(running.stdout.readline())["hookSpecificOutput"]
    finally:
        running.stdin.close()
        running.wait(timeout=20)
        running.stdout.close()
    assert answer["permissionDecision"] == "deny"
    assert "did not decide within 11s" in answer["permissionDecisionReason"]


def test_an_impossible_process_age_is_unknown_never_negative(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A negative age would push the deadline past the host's kill, so it must read as unknown."""
    gate = _this_checkouts("swarm_role_gate")

    def age(start_ticks: int, now: float) -> float | None:
        stat_text = "7 (a) b) S " + "0 " * 18 + f"{start_ticks} 0"
        fake = type("Stat", (), {"read_text": lambda self, encoding: stat_text})
        with monkeypatch.context() as patch:
            patch.setattr(gate, "Path", lambda _name: fake())
            patch.setattr(gate.time, "CLOCK_BOOTTIME", 7, raising=False)
            patch.setattr(gate.time, "clock_gettime", lambda _clock: now, raising=False)
            return gate.hook_age_s()

    hertz = os.sysconf("SC_CLK_TCK")
    assert age(10 * hertz, 12.5) == 2.5
    assert age(10 * hertz, 9.0) is None  # started in the future
    assert age(0, 9.0) is None  # a host that reports no start time


def test_the_ledger_check_asks_for_the_state_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The wiring: a dispatch judged against a State-held ledger extends the watchdog first."""
    gate = _this_checkouts("swarm_role_gate")
    import cto_campaign  # noqa: PLC0415

    order: list[object] = []
    target = {"workspace": tmp_path, "kind": "LAUNCH", "recipient": "new"}
    monkeypatch.setattr(gate, "ledger_dispatch_target", lambda *a: target)
    monkeypatch.setattr(gate, "_target_ids", lambda *a: ("L-1", "X-1"))
    monkeypatch.setattr(gate, "_arm_watchdog", lambda *a: order.append(a))
    monkeypatch.setattr(gate, "_timer", object())
    monkeypatch.setattr(gate, "_hook_started_at", 5.0)
    monkeypatch.setattr(cto_campaign, "ledger_authority", lambda ws: "state")
    monkeypatch.setattr(
        cto_campaign, "ledger_gate_denial", lambda *a, **k: order.append("judged") or "no"
    )
    assert gate._ledger_dispatch_reason("create_session", {}, "s") == "no"
    assert order == [(gate.LEDGER_WATCHDOG_S, 5.0), "judged"]


def test_the_ledger_deadline_ends_before_the_host_kills_the_hook() -> None:
    """A killed hook runs the tool unjudged, so the gate must answer first, with room to start."""
    spec = importlib.util.spec_from_file_location(
        "_gate_deadlines", ROOT / "ops" / "autonomy" / "swarm_role_gate.py"
    )
    assert spec and spec.loader
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    template = ROOT / "environment" / "agents" / "adapters" / "claude-code"
    settings = json.loads((template / "settings.template.json").read_text(encoding="utf-8"))
    timeouts = [
        hook["timeout"]
        for entry in settings["hooks"]["PreToolUse"]
        for hook in entry["hooks"]
        if "swarm_role_gate" in hook["command"]
    ]
    assert timeouts and gate.WATCHDOG_S < gate.LEDGER_WATCHDOG_S <= min(timeouts) - 3

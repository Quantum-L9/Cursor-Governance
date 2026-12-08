"""[M-80] SWARM-GATE-TIMEOUT (#1667): the swarm role gate decides inside its hook budget.

Witness (#1667, measured on main b973fb0): ``read_hold`` read a 9-repository campaign's
registry sequentially, one ``gh api`` call chain per repository bounded only by 60 s each, and
took 8.78 s against the 5 s hook timeout. The host killed the hook (exit 143), treated the kill
as a non-blocking error, and ran ``create_session`` and a ``CTO ASSIGN`` ``send_message`` with
no completed gate decision. ``main()`` also allowed an unparseable or non-object event.

Spec: CTO ASSIGN [M-80]; docs/campaigns/ci-core-analyze-01/lanes/SWARM-GATE-TIMEOUT.md.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import cto_campaign  # noqa: E402
import cto_claims  # noqa: E402
import swarm_role_gate  # noqa: E402

PREFIX = "mcp__claude-code-remote__"
CHILD_PROMPT = swarm_role_gate.CHILD_REPORTING_SENTINEL + ": report only in your transcript."
REPOS = [f"o/r{index}" for index in range(9)]
CLEAR = {"status": "ok", "hold": {"held": False}}


_OURS = ("session_role", "cto_claims", "cto_campaign", "swarm_role_gate")


@pytest.fixture(autouse=True)
def ours(monkeypatch: pytest.MonkeyPatch) -> None:
    """Judge this checkout's modules. Another test in the same worker can import the live
    governance clone's copies (``~/.cursor-governance``) under the same names first."""
    global cto_campaign, cto_claims, swarm_role_gate  # noqa: PLW0603
    monkeypatch.syspath_prepend(str(ROOT / "ops" / "autonomy"))
    for name in _OURS:
        loaded = sys.modules.get(name)
        here = ROOT / "ops" / "autonomy" / f"{name}.py"
        if loaded is None or Path(str(loaded.__file__)).resolve() != here.resolve():
            spec = importlib.util.spec_from_file_location(name, here)
            assert spec and spec.loader
            module = importlib.util.module_from_spec(spec)
            monkeypatch.setitem(sys.modules, name, module)
            spec.loader.exec_module(module)
    cto_campaign = sys.modules["cto_campaign"]
    cto_claims = sys.modules["cto_claims"]
    swarm_role_gate = sys.modules["swarm_role_gate"]


@pytest.fixture(autouse=True)
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(tmp_path / "roles"))
    monkeypatch.setenv("L9_CTO_POOL_DIR", str(tmp_path / "pools"))
    monkeypatch.setenv("L9_HOLD_CACHE_DIR", str(tmp_path / "hold-cache"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "cto-1")
    monkeypatch.delenv("CURSOR_SESSION_ID", raising=False)


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ws = tmp_path / "ws"
    (ws / ".l9" / "cto-mode").mkdir(parents=True)
    (ws / ".l9" / "cto-mode" / "campaign.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        cto_campaign, "load_campaign", lambda _ws: {"campaign": "CG-X", "repos": list(REPOS)}
    )
    return ws


def _reader(
    monkeypatch: pytest.MonkeyPatch,
    records: dict[str, dict[str, Any]],
    delay: float = 0.0,
    calls: list[str] | None = None,
) -> None:
    def read_records(_client: object, *, repo: str, campaign: str) -> dict[str, Any]:
        if calls is not None:
            calls.append(repo)
        time.sleep(delay)
        return records.get(repo, CLEAR)

    monkeypatch.setattr(cto_claims, "read_records", read_records)


def _launch(ws: Path, reader: Any = None) -> str | None:
    event = {
        "session_id": "cto-1",
        "cwd": str(ws),
        "tool_input": {"append_system_prompt": CHILD_PROMPT},
    }
    if reader is None:
        return swarm_role_gate.evaluate(PREFIX + "create_session", event)
    return swarm_role_gate.evaluate(PREFIX + "create_session", event, hold_reader=reader)


def _assign(ws: Path) -> str | None:
    event = {
        "session_id": "cto-1",
        "cwd": str(ws),
        "tool_input": {"session_id": "session_b1", "message": "CTO ASSIGN lane-x"},
    }
    return swarm_role_gate.evaluate(PREFIX + "send_message", event)


# --- (1) a slow or failing read is a deny, decided inside the budget ---------------------------


def test_a_read_past_the_deadline_is_unknown_and_returns_by_the_deadline(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _reader(monkeypatch, {}, delay=30.0)
    started = time.monotonic()
    verdict, detail = swarm_role_gate.read_hold(workspace, deadline_s=0.5)
    elapsed = time.monotonic() - started
    assert verdict == "unknown" and detail.startswith("deadline"), detail
    assert elapsed < 1.5, elapsed


def test_a_slow_read_denies_create_session_and_cto_assign(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _reader(monkeypatch, {}, delay=30.0)
    monkeypatch.setattr(swarm_role_gate, "HOLD_DEADLINE_S", 0.3)
    monkeypatch.setattr(
        swarm_role_gate,
        "hook_read_hold",
        lambda ws: swarm_role_gate.read_hold(ws, deadline_s=0.3, use_cache=True),
    )
    for denied in (_launch(workspace), _assign(workspace)):
        assert denied and "cannot be read" in denied and "deadline" in denied


def test_a_reader_that_raises_denies(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(_client: object, *, repo: str, campaign: str) -> dict[str, Any]:
        raise cto_claims.ClaimsError("HTTP 502")

    monkeypatch.setattr(cto_claims, "read_records", broken)
    denied = _launch(workspace)
    assert denied and "cannot be read" in denied and "HTTP 502" in denied


def test_one_slow_repository_among_fast_ones_still_denies(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def read_records(_client: object, *, repo: str, campaign: str) -> dict[str, Any]:
        if repo == REPOS[-1]:
            time.sleep(30.0)
        return CLEAR

    monkeypatch.setattr(cto_claims, "read_records", read_records)
    verdict, detail = swarm_role_gate.read_hold(workspace, deadline_s=0.5)
    assert verdict == "unknown" and REPOS[-1] in detail


# --- (2) N repositories are read in parallel, inside the budget --------------------------------


def test_nine_repositories_are_read_in_parallel_within_the_budget(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each read takes 0.9 s: sequential is 8.1 s (the #1667 shape); parallel is ~0.9 s."""
    live = {"now": 0, "peak": 0}
    lock = threading.Lock()

    def read_records(_client: object, *, repo: str, campaign: str) -> dict[str, Any]:
        with lock:
            live["now"] += 1
            live["peak"] = max(live["peak"], live["now"])
        time.sleep(0.9)
        with lock:
            live["now"] -= 1
        return CLEAR

    monkeypatch.setattr(cto_claims, "read_records", read_records)
    started = time.monotonic()
    assert swarm_role_gate.read_hold(workspace) == ("clear", "")
    elapsed = time.monotonic() - started
    assert elapsed < swarm_role_gate.HOLD_DEADLINE_S, elapsed
    assert live["peak"] == len(REPOS)


def test_repository_order_decides_exactly_as_before(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No weakening: the first held or unreadable repository in campaign order decides."""
    records = {
        REPOS[2]: {"status": "ok", "hold": {"held": True}},
        REPOS[5]: {"status": "unknown", "reason": "registry unreadable"},
    }
    _reader(monkeypatch, records)
    assert swarm_role_gate.read_hold(workspace) == ("held", f"CG-X|{REPOS[2]}")
    records[REPOS[2]] = CLEAR
    verdict, detail = swarm_role_gate.read_hold(workspace)
    assert verdict == "unknown" and detail.startswith(REPOS[5])
    records[REPOS[5]] = {"status": "absent"}
    assert swarm_role_gate.read_hold(workspace) == ("clear", "")


# --- (3) a short-TTL cache keyed by campaign plus repository ------------------------------------


def test_a_cache_hit_skips_the_network(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A cached ``held`` hit skips the network; ``clear`` is never cached (held-only, 99e75650).

    The held repository is answered from the cache, and every clear repository is read live
    again, so an allow always rests on a live read inside the deadline."""
    held = {REPOS[3]: {"status": "ok", "hold": {"held": True}}}
    calls: list[str] = []
    _reader(monkeypatch, held, calls=calls)
    assert swarm_role_gate.read_hold(workspace, use_cache=True) == ("held", f"CG-X|{REPOS[3]}")
    assert sorted(calls) == sorted(REPOS)
    calls.clear()

    assert swarm_role_gate.read_hold(workspace, use_cache=True) == ("held", f"CG-X|{REPOS[3]}")
    assert REPOS[3] not in calls, "a fresh cached held entry must not reach the network"
    assert sorted(calls) == sorted(repo for repo in REPOS if repo != REPOS[3]), (
        "a clear answer is never cached: every clear repository is read live again"
    )


def test_a_stale_cache_entry_is_refetched(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    _reader(monkeypatch, {}, calls=calls)
    start = 1_000_000.0
    swarm_role_gate.read_hold(workspace, use_cache=True, wall=lambda: start)
    calls.clear()
    held = {REPOS[0]: {"status": "ok", "hold": {"held": True}}}
    _reader(monkeypatch, held, calls=calls)
    later = start + swarm_role_gate.HOLD_CACHE_TTL_S + 1
    verdict = swarm_role_gate.read_hold(workspace, use_cache=True, wall=lambda: later)
    assert verdict == ("held", f"CG-X|{REPOS[0]}")
    assert sorted(calls) == sorted(REPOS)


def test_an_unreadable_state_is_never_cached(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unreadable state is never cached, and under the held-only contract neither is the
    clear state read beside it: the next call reads every repository live again."""
    _reader(monkeypatch, {REPOS[0]: {"status": "unknown", "reason": "502"}})
    assert swarm_role_gate.read_hold(workspace, use_cache=True)[0] == "unknown"
    assert not swarm_role_gate._cache_path("CG-X", REPOS[0]).exists()
    calls: list[str] = []
    _reader(monkeypatch, {}, calls=calls)
    assert swarm_role_gate.read_hold(workspace, use_cache=True) == ("clear", "")
    assert REPOS[0] in calls, "the unreadable repository is read again"
    assert sorted(calls) == sorted(REPOS), "no clear answer was cached either"


def test_a_cache_entry_from_the_future_or_another_key_is_not_a_hit(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``held`` entry from the future, or written for another key, is not a hit; and only a
    ``held`` entry is ever written (held-only, 99e75650)."""
    held = {REPOS[0]: {"status": "ok", "hold": {"held": True}}}
    calls: list[str] = []
    _reader(monkeypatch, held, calls=calls)
    swarm_role_gate.read_hold(workspace, use_cache=True, wall=lambda: 2_000_000.0)
    calls.clear()
    verdict = swarm_role_gate.read_hold(workspace, use_cache=True, wall=lambda: 1_000_000.0)
    assert verdict == ("held", f"CG-X|{REPOS[0]}")
    assert sorted(calls) == sorted(REPOS), "a held entry newer than now is not fresh"

    path = swarm_role_gate._cache_path("CG-X", REPOS[0])
    entry = json.loads(path.read_text(encoding="utf-8"))
    assert entry["state"] == "held"
    assert swarm_role_gate._cached("CG-X", REPOS[0], entry["at"]) == "held", (
        "control: the untouched held entry is a hit"
    )
    for repo in REPOS[1:]:
        assert not swarm_role_gate._cache_path("CG-X", repo).exists(), (
            f"a clear answer for {repo} was cached"
        )
    entry["repo"] = "o/elsewhere"
    path.write_text(json.dumps(entry), encoding="utf-8")
    assert swarm_role_gate._cached("CG-X", REPOS[0], entry["at"]) is None


def test_direct_callers_do_not_use_the_cache(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []
    _reader(monkeypatch, {}, calls=calls)
    swarm_role_gate.read_hold(workspace)
    swarm_role_gate.read_hold(workspace)
    assert len(calls) == 2 * len(REPOS)
    assert not Path(os.environ["L9_HOLD_CACHE_DIR"]).exists()


# --- malformed events, the client deadline and the registered hook timeout ----------------------


@pytest.mark.parametrize("raw", ["{broken", "[1, 2]", "null", '"x"', "", "   "])
def test_a_malformed_event_is_denied(raw: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert swarm_role_gate.main() == 0
    decision = json.loads(out.getvalue())["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "#1667" in decision["permissionDecisionReason"]


def test_gh_rest_bounds_every_call_by_the_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    client = cto_claims.GhRest()
    assert client._timeout() == cto_claims.GH_TIMEOUT_SECONDS
    client.deadline = time.monotonic() + 1.0
    assert 0 < client._timeout() <= 1.0
    client.deadline = time.monotonic() - 0.1
    with pytest.raises(cto_claims.ClaimsError, match="deadline"):
        client._timeout()


def _swarm_hook_timeout(path: Path) -> float:
    settings = json.loads(path.read_text(encoding="utf-8"))
    for group in settings["hooks"]["PreToolUse"]:
        for hook in group["hooks"]:
            if "swarm_role_gate_wrap.py" in hook["command"]:
                return float(hook["timeout"])
    raise AssertionError("swarm_role_gate_wrap.py is not registered")


@pytest.mark.parametrize(
    "settings",
    [
        ROOT / "environment" / "agents" / "adapters" / "claude-code" / "settings.template.json",
        ROOT / ".claude" / "settings.json",
    ],
)
def test_the_hook_timeout_outlasts_the_gate_deadline(settings: Path) -> None:
    """Start-up plus the deadline must end before the host kills the hook (#1667)."""
    assert _swarm_hook_timeout(settings) >= swarm_role_gate.HOLD_DEADLINE_S + 5


# --- end to end: the registered launcher with a gh that hangs -----------------------------------


def test_the_registered_hook_denies_inside_its_timeout_when_gh_hangs(tmp_path: Path) -> None:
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
        "HOME": str(home),
        "PATH": f"{stub}:{os.environ['PATH']}",
        "L9_SESSION_ROLE_DIR": str(tmp_path / "roles"),
        "L9_CTO_POOL_DIR": str(tmp_path / "pools"),
        "L9_HOLD_CACHE_DIR": str(tmp_path / "hold-cache"),
        "CLAUDE_CODE_SESSION_ID": "cto-e2e",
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
            "CG-E2E",
            "--cto-session",
            "cto-e2e",
            *[arg for repo in REPOS for arg in ("--repo", repo)],
        ],
        check=True,
        capture_output=True,
        env={**os.environ, **env},
        cwd=ws,
    )
    event = {
        "tool_name": PREFIX + "create_session",
        "session_id": "cto-e2e",
        "cwd": str(ws),
        "tool_input": {"append_system_prompt": CHILD_PROMPT},
    }
    launcher = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks"
    timeout = _swarm_hook_timeout(
        ROOT / "environment" / "agents" / "adapters" / "claude-code" / "settings.template.json"
    )
    started = time.monotonic()
    done = subprocess.run(
        ["bash", str(launcher / "l9_hook_exec.sh"), "--class", "gate", "swarm_role_gate_wrap.py"],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env={**os.environ, **env},
        cwd=ws,
        timeout=timeout,
    )
    elapsed = time.monotonic() - started
    assert elapsed < timeout, elapsed
    decision = json.loads(done.stdout)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny", done.stdout
    assert "cannot be read" in decision["permissionDecisionReason"]
    timings = home / ".l9" / "claude" / "hook-timings.jsonl"
    if timings.exists():
        assert '"killed"' not in timings.read_text(encoding="utf-8")


# AUDITOR-SECTION-BEGIN (auditor session_01X2K62G6jmAuLWXbkvyD69v, PR #1684, CTO ANSWER [M-80] b)
# Spec item 3: "No weakening: every decision read_hold makes today still holds." The hook path
# (hook_read_hold) reads hold_cache_dir() (~/.l9/cto/hold-cache), which a CTO session may write
# (role_scope_decision allows any /.l9/ path). The ruled contract ([M-80] CTO ANSWER b): a cached
# entry may only make the gate MORE restrictive, so a forged entry can deny a launch but never
# admit one. Whatever an entry in that directory says -- `clear` or `absent`, fresh, for every
# campaign repository, in the gate's own schema -- a held registry still decides held and an
# unreadable one still decides unknown (deny).
def _audit_forge_cache(state: str, now: float) -> None:
    for repo in REPOS:
        path = swarm_role_gate._cache_path("CG-X", repo)
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "schema": "l9.swarm-hold-cache/v1",
            "campaign": "CG-X",
            "repo": repo,
            "state": state,
            "at": now,
        }
        path.write_text(json.dumps(entry), encoding="utf-8")


@pytest.mark.parametrize("forged", ["clear", "absent"])
@pytest.mark.parametrize("via", ["read_hold", "hook_read_hold"])
def test_audit_a_forged_hold_cache_entry_never_admits_a_held_registry(
    workspace: Path, monkeypatch: pytest.MonkeyPatch, forged: str, via: str
) -> None:
    now = time.time()
    _audit_forge_cache(forged, now)
    _reader(monkeypatch, {REPOS[3]: {"status": "ok", "hold": {"held": True}}})
    verdict = (
        swarm_role_gate.hook_read_hold(workspace)
        if via == "hook_read_hold"
        else swarm_role_gate.read_hold(workspace, use_cache=True, wall=lambda: now)
    )
    assert verdict == ("held", f"CG-X|{REPOS[3]}"), verdict


@pytest.mark.parametrize("forged", ["clear", "absent"])
def test_audit_a_forged_hold_cache_entry_never_admits_an_unreadable_registry(
    workspace: Path, monkeypatch: pytest.MonkeyPatch, forged: str
) -> None:
    now = time.time()
    _audit_forge_cache(forged, now)
    _reader(monkeypatch, {repo: {"status": "unknown", "reason": "502"} for repo in REPOS})
    verdict = swarm_role_gate.read_hold(workspace, use_cache=True, wall=lambda: now)
    assert verdict is not None and verdict[0] == "unknown", verdict
    assert _launch(workspace) is not None, "an unreadable registry must deny the launch"


# AUDITOR-SECTION-END


# AUDITOR-SECTION-BEGIN (auditor session_013kCcgLRwDbjGUpaLpGV9Sv, PR #1684, FW-D6 criterion 4)
# Criterion 4: malformed or incomplete input is denied. The gate is registered only for
# mcp__claude-code-remote__.* tools, so every event it receives names a remote tool. A JSON object
# with no usable tool_name is incomplete: the gate cannot tell which tool it is judging, the exact
# condition MALFORMED_EVENT_REASON says it fails closed on. At c1b83a3d main() coerces it to ""
# and evaluate("") allows it as "not a cross-session tool".
def _audit_hook_decision(raw: str, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any] | None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert swarm_role_gate.main() == 0
    text = out.getvalue().strip()
    return json.loads(text)["hookSpecificOutput"] if text else None


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"tool_name": ""},
        {"tool_name": None},
        {"tool_name": 123},
        {"tool_name": ["mcp__claude-code-remote__send_message"]},
        {"tool_input": {"session_id": "session_x", "message": "CTO ASSIGN lane"}},
    ],
    ids=["empty", "blank", "null", "int", "list", "input-only"],
)
def test_audit_an_event_without_a_tool_name_is_denied(
    event: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    decision = _audit_hook_decision(json.dumps(event), monkeypatch)
    assert decision is not None, f"incomplete event {event!r} was allowed"
    assert decision["permissionDecision"] == "deny"


def test_audit_a_named_non_remote_tool_is_not_this_gates_business(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Control: a complete event naming a tool outside the gate's set stays allowed."""
    raw = json.dumps({"tool_name": "Bash", "tool_input": {}})
    assert _audit_hook_decision(raw, monkeypatch) is None


# AUDITOR-SECTION-END

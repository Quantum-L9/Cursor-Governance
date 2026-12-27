"""Tests for ops/scripts/emit_claude_readiness.py.

Readiness is evidence. These tests pin the truth rules: a skipped projection is
not PASS, a blocked required component forces overall BLOCKED, and overall is
READY only when every required dimension is READY. The integration test builds a
fake governance clone (git + Makefile facade + stub probe/merge/dispatcher) and
a fake $HOME with projection/bootstrap receipts, so no network or real clone is
touched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import emit_claude_readiness as er  # noqa: E402


@pytest.fixture(autouse=True)
def _no_ambient_ceremony(monkeypatch) -> None:
    """A SessionStart ceremony id in the runner's env must not bind these reads."""
    monkeypatch.delenv("L9_BOOTSTRAP_ID", raising=False)
    # Nor may a hosted runner's own session hooks be expected of a fake home.
    monkeypatch.delenv("CLAUDE_CODE_REMOTE", raising=False)


@pytest.fixture(autouse=True)
def _no_live_healthz(monkeypatch) -> None:
    """Unit tests never reach the network: the healthz GET is always a fake."""

    def _offline(_url: str) -> bytes:
        raise OSError("no live network in unit tests")

    monkeypatch.setattr(er, "_fetch_healthz", _offline)
    monkeypatch.delenv("L9_READINESS_HEALTHZ", raising=False)


def _bootstrap_receipt(*, mcp: str = "READY", ceremony: str = "ceremony-1", written=None) -> dict:
    """A bootstrap receipt the reader classifies as current (installer shape)."""
    from datetime import UTC, datetime

    stamp = written or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "schema": "l9.claude-bootstrap.v1",
        "state": "READY",
        "generated_at": stamp,
        "ttl_seconds": 86400,
        "bootstrap_id": ceremony,
        **{key: "READY" for key in er.bootstrap_receipt.COMPONENTS},
        "mcp": mcp,
    }


READY, DEGRADED, BLOCKED, UNKNOWN = er.READY, er.DEGRADED, er.BLOCKED, er.UNKNOWN


# --- Pure aggregation + parsing -----------------------------------------------


def test_aggregate_ready_only_when_all_ready() -> None:
    assert er._aggregate({"a": READY, "b": READY}) == READY


def test_aggregate_blocked_dominates() -> None:
    assert er._aggregate({"a": READY, "b": DEGRADED, "c": BLOCKED}) == BLOCKED


def test_aggregate_degraded_when_any_degraded() -> None:
    assert er._aggregate({"a": READY, "b": DEGRADED}) == DEGRADED


def test_aggregate_unknown_never_reports_pass() -> None:
    assert er._aggregate({"a": READY, "b": UNKNOWN}) == DEGRADED


def test_projection_skipped_is_not_pass() -> None:
    receipt = {
        "domains": [
            {"domain": "plugins", "status": "skipped"},
            {"domain": "skills", "status": "ok"},
        ]
    }
    out = er._projection_statuses(receipt)
    assert out["plugins"] == DEGRADED
    assert out["skills"] == READY


def test_plugin_marketplace_skip_is_ready() -> None:
    receipt = {
        "domains": [
            {
                "domain": "plugins",
                "status": "skipped",
                "detail": {"reason": "marketplace disabled by the platform"},
            }
        ]
    }
    out = er._projection_statuses(receipt)
    assert out["plugins"] == READY


def test_projection_missing_receipt_is_unknown() -> None:
    out = er._projection_statuses(None)
    assert set(out.values()) == {UNKNOWN}


def test_memory_health_classifies_probe_not_broker() -> None:
    """Memory compact health is the canonical readiness probe, not a broker /whoami."""
    status, note = er._memory_health({"ok": False, "primary_blocker": "store"})
    assert status == DEGRADED
    assert "store" in note
    assert er._memory_health({"ok": True})[0] == READY
    assert er._memory_health({})[0] == UNKNOWN
    # Unknown blocker vocabulary is mapped away: no probe-derived text is printed.
    _, other = er._memory_health({"ok": False, "primary_blocker": "ghs_leaked_token_value"})
    assert "ghs_leaked_token_value" not in other
    assert "unknown" in other


def test_configured_mcp_is_not_loaded_mcp() -> None:
    # No bootstrap word: a rendered projection alone is not a loaded server.
    status, _ = er._mcp_status(None, READY)
    assert status == DEGRADED


def test_mcp_note_names_every_gated_out_server_except_memory() -> None:
    """The cause of an absent server reaches the printed note, not just the receipt.

    `gated_out_servers` was read and then used for the memory server alone, so
    a hosted session saw context7 missing with its cause recorded on disk and
    printed nowhere. The memory server keeps its own dimension and is not
    repeated here; the verdict is untouched — gating annotates, never upgrades.
    """
    gated = frozenset({"context7", er._MEMORY_MCP_SERVER})
    current = {"state": "ready", "components": {"mcp": "READY"}}
    for bootstrap, proj in ((None, READY), (current, READY), (None, DEGRADED)):
        status, note = er._mcp_status(bootstrap, proj, gated_out=gated)
        assert status == er._mcp_status(bootstrap, proj)[0]
        assert "context7" in note
        assert "_requires_env" in note
        assert er._MEMORY_MCP_SERVER not in note
    _, plain = er._mcp_status(None, READY, gated_out=frozenset({er._MEMORY_MCP_SERVER}))
    assert "_requires_env" not in plain
    assert er._gated_out_note(frozenset()) == ""


def test_sanitize_remote_strips_embedded_credential() -> None:
    # A token-authenticated clone must never leak its credential into the receipt.
    got = er._sanitize_remote("https://x-access-token:ghs_SECRET@github.com/o/r.git")
    assert got == "https://github.com/o/r.git"
    assert "ghs_SECRET" not in got
    assert "x-access-token" not in got


def test_sanitize_remote_passes_clean_urls() -> None:
    assert er._sanitize_remote("https://github.com/o/r.git") == "https://github.com/o/r.git"
    assert er._sanitize_remote("git@github.com:o/r.git") == "git@github.com:o/r.git"


def test_uv_version_parses_the_build_suffix(monkeypatch) -> None:
    # uv reports "uv 0.8.0 (<commit> <date> <triple>)". A consumer comparing
    # against `required-version` should not have to parse that.
    monkeypatch.setattr(
        er, "_run", lambda *a, **k: (0, "uv 0.8.0 (3cdf50e09 2026-06-19 x86_64-linux-gnu)", "")
    )
    assert er._uv_version() == "0.8.0"


def test_uv_version_is_empty_when_uv_cannot_report(monkeypatch) -> None:
    # "not observed" must stay distinguishable from "an old version".
    monkeypatch.setattr(er, "_run", lambda *a, **k: (127, "", "not found"))
    assert er._uv_version() == ""


def _levels(**overrides: str) -> dict[str, str]:
    base = {f"R{i}": "pass" for i in range(10)}
    base["R5"] = "skipped"
    base.update(overrides)
    return base


def _stub_interpreter(
    tmp_path: Path, *, carries_package: bool = True, name: str = "python"
) -> Path:
    """A REAL executable standing in for a bound interpreter.

    READY must mean "actually runnable": the previous fixtures exported a
    nonexistent `/venv/bin/python` and still expected READY, which positively
    encoded the false-ready the emitter exists to prevent (PR #548 review,
    F-548-005). The stub answers the package probe the emitter asks of it.
    """
    venv_bin = tmp_path / "venv" / "bin"
    venv_bin.mkdir(parents=True, exist_ok=True)
    stub = venv_bin / name
    stub.write_text(f"#!/bin/sh\nexit {0 if carries_package else 1}\n", encoding="utf-8")
    stub.chmod(0o755)
    return stub


def tmp_path_of(gov: Path) -> Path:
    """The pytest tmp dir a fake gov lives in (`_init_fake_gov` puts it at tmp/gov)."""
    return gov.parent


_WRAPPER_REF = "${HOME}/.cursor-governance/ops/memory/run_memory_mcp.sh"


def _install_spawn_wrapper(home: Path) -> Path:
    wrapper = home / ".cursor-governance" / "ops" / "memory" / "run_memory_mcp.sh"
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    wrapper.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    wrapper.chmod(0o755)
    return wrapper


def _render_memory_server(workspace: Path, command: str = _WRAPPER_REF) -> None:
    (workspace / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"l9-graphite-memory": {"command": command}}}),
        encoding="utf-8",
    )


def _render_conforming_mcp(workspace: Path) -> None:
    """Source-conformant project file: context7 only, no Memory server."""
    (workspace / ".mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "context7": {
                        "command": "${HOME}/.cursor-governance/ops/secrets/run_vault_mcp_bridge.sh",
                        "args": ["context7"],
                    }
                }
            }
        ),
        encoding="utf-8",
    )


def _ready_mcp(workspace: Path, home: Path, monkeypatch) -> Path:
    """Source-conformant MCP file. Native activation stays UNKNOWN."""
    monkeypatch.setenv("HOME", str(home))
    stub = _stub_interpreter(workspace)
    monkeypatch.setenv("L9_MEMORY_INTERPRETER", str(stub))
    _render_conforming_mcp(workspace)
    return stub


def test_ready_without_parent_interpreter_when_binding_resolves(
    tmp_path: Path, monkeypatch
) -> None:
    """A project Memory server is rejected. A file without one is source-READY."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    _render_memory_server(tmp_path)
    assert er._claude_mcp_health(tmp_path)[0] == DEGRADED
    _render_conforming_mcp(tmp_path)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == READY
    assert "UNKNOWN" in note


def test_resolve_memory_interpreter_forwards_environ(monkeypatch) -> None:
    """A custom environ must reach resolve_runtime_binding; os.environ is not a stand-in."""
    seen: dict[str, object] = {}

    class _Binding:
        status = "exact"
        interpreter = "/tmp/bound-python"

    def fake_resolve(*, env=None, **_kw):
        seen["env"] = env
        return _Binding()

    import ops.memory.runtime_binding as rb

    monkeypatch.setattr(rb, "resolve_runtime_binding", fake_resolve)
    custom = {"HOME": "/tmp/custom-home", "PATH": "/bin"}
    assert er._resolve_memory_interpreter(custom) == "/tmp/bound-python"
    assert seen["env"] is custom


def test_resolve_memory_interpreter_explicit_env_skips_resolver(monkeypatch) -> None:
    def boom(**_kw):
        raise AssertionError("resolver must not run when L9_MEMORY_INTERPRETER is set")

    import ops.memory.runtime_binding as rb

    monkeypatch.setattr(rb, "resolve_runtime_binding", boom)
    assert (
        er._resolve_memory_interpreter({er._MEMORY_INTERPRETER_ENV: "/explicit/python"})
        == "/explicit/python"
    )


def test_resolve_memory_interpreter_narrows_resolver_errors(monkeypatch) -> None:
    import ops.memory.runtime_binding as rb

    def boom(**_kw):
        raise OSError("no bind")

    monkeypatch.setattr(rb, "resolve_runtime_binding", boom)
    assert er._resolve_memory_interpreter({"HOME": "/x"}) == ""


def test_memory_layers_map_to_three_dimensions(tmp_path: Path, monkeypatch) -> None:
    """R0/R1 -> cli, R2/R3 -> control plane; mcp is Claude .mcp.json + env, not R4.

    SessionStart readiness is health-only: R6 (hydrate) is SKIPPED by the probe
    and never decides the control-plane verdict, so a skipped or failed R6 does
    not turn a healthy store and service into DEGRADED.
    """
    assert er._memory_cli_health(_levels())[0] == READY
    assert er._memory_control_plane_health(_levels())[0] == READY
    status, note = er._memory_cli_health(_levels(R0="fail"))
    assert status == DEGRADED and "unbound" in note
    status, note = er._memory_control_plane_health(_levels(R2="fail"))
    assert status == DEGRADED and "store" in note
    status, note = er._memory_control_plane_health(_levels(R3="fail"))
    assert status == DEGRADED and "service" in note
    assert er._memory_control_plane_health(_levels(R6="skipped"))[0] == READY
    assert er._memory_control_plane_health(_levels(R6="fail"))[0] == READY
    # An unrunnable readiness report is UNKNOWN, never PASS.
    assert er._memory_cli_health(None)[0] == UNKNOWN
    assert er._memory_control_plane_health(None)[0] == UNKNOWN

    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("L9_MEMORY_INTERPRETER", raising=False)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == DEGRADED and "mcp.json" in note
    _render_memory_server(tmp_path)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == DEGRADED and "rejected" in note
    _ready_mcp(tmp_path, tmp_path / "home", monkeypatch)
    assert er._claude_mcp_health(tmp_path)[0] == READY


# --- F-548-005: readiness is executable binding truth, not configuration presence


def test_nonexistent_interpreter_is_not_ready(tmp_path: Path, monkeypatch) -> None:
    """The exact fixture the old tests accepted: an exported path that does not exist."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    _install_spawn_wrapper(home)
    monkeypatch.setenv("L9_MEMORY_INTERPRETER", "/venv/bin/python")
    _render_memory_server(tmp_path)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == DEGRADED
    assert "rejected" in note and "mcp_config" in note


def test_non_executable_interpreter_is_not_ready(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    _install_spawn_wrapper(home)
    stub = _stub_interpreter(tmp_path)
    stub.chmod(0o644)
    monkeypatch.setenv("L9_MEMORY_INTERPRETER", str(stub))
    _render_memory_server(tmp_path)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == DEGRADED and "rejected" in note


def test_rendered_command_not_the_spawn_wrapper_is_not_ready(tmp_path: Path, monkeypatch) -> None:
    """Any project Memory server is rejected, including the old wrapper command."""
    _render_memory_server(tmp_path, command="/usr/bin/python3")
    status, note = er._claude_mcp_health(tmp_path)
    assert status == DEGRADED and "rejected" in note
    _render_memory_server(
        tmp_path, command="${HOME}/.cursor-governance/ops/memory/run_memory_mcp.sh"
    )
    assert er._claude_mcp_health(tmp_path)[0] == DEGRADED


def test_stale_interpreter_without_the_package_is_not_ready(tmp_path: Path, monkeypatch) -> None:
    """An interpreter that runs but no longer carries l9_graphite_memory is a stale binding."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    _install_spawn_wrapper(home)
    stub = _stub_interpreter(tmp_path, carries_package=False)
    monkeypatch.setenv("L9_MEMORY_INTERPRETER", str(stub))
    _render_memory_server(tmp_path)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == DEGRADED and "rejected" in note


def test_interpreter_probe_that_cannot_run_is_unknown_never_ready(
    tmp_path: Path, monkeypatch
) -> None:
    _ready_mcp(tmp_path, tmp_path / "home", monkeypatch)
    monkeypatch.setattr(er, "_interpreter_carries_memory_package", lambda _p: None)
    status, note = er._claude_mcp_health(tmp_path)
    assert status == READY and "UNKNOWN" in note


def test_the_package_probe_asks_the_bound_interpreter_itself(tmp_path: Path) -> None:
    """Executed, not inferred: the probe runs the interpreter and reads its exit."""
    yes = _stub_interpreter(tmp_path, carries_package=True, name="yes-python")
    no = _stub_interpreter(tmp_path, carries_package=False, name="no-python")
    assert er._interpreter_carries_memory_package(yes) is True
    assert er._interpreter_carries_memory_package(no) is False
    assert er._interpreter_carries_memory_package(tmp_path / "missing") is None


def test_memory_probe_reads_no_provider_url(monkeypatch) -> None:
    """Stage C9: the probe is the canonical readiness report, not an HTTP front door."""
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R4="fail"))
    monkeypatch.delenv("L9_MEMORY_INTERPRETER", raising=False)
    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    probe = er.memory_probe(Path("/nowhere"))
    assert probe["cli"]["status"] == READY
    assert probe["control_plane"]["status"] == READY
    assert probe["mcp"]["status"] == DEGRADED
    assert not hasattr(er, "_graphiti_mcp_http_health")
    assert not hasattr(er, "graphiti_mcp_url")
    assert not hasattr(er, "_memory_mcp_health")


def test_claude_mcp_ready_when_cursor_r4_would_fail(tmp_path: Path, monkeypatch) -> None:
    """Claude mcp is workspace .mcp.json + wrapper, not Cursor diagnostics R4."""
    _ready_mcp(tmp_path, tmp_path / "home", monkeypatch)
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R4="fail"))
    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    probe = er.memory_probe(tmp_path, tmp_path)
    assert probe["mcp"]["status"] == READY
    assert probe["cli"]["status"] == READY
    assert probe["control_plane"]["status"] == READY


def test_memory_probe_skip_env_honors_both_names(monkeypatch) -> None:
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R0="fail"))
    monkeypatch.delenv("L9_MEMORY_PROBE_SKIP", raising=False)
    monkeypatch.setenv("L9_GRAPHITI_PROBE_SKIP", "1")
    assert er.memory_probe(Path("/nowhere"))["cli"]["status"] == READY
    monkeypatch.delenv("L9_GRAPHITI_PROBE_SKIP", raising=False)
    monkeypatch.setenv("L9_MEMORY_PROBE_SKIP", "1")
    assert er.memory_probe(Path("/nowhere"))["cli"]["status"] == READY


def test_bound_cli_and_missing_mcp_entry_are_not_one_word(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R4="fail"))
    receipt = er.build_receipt(gov=gov, workspace=str(gov))
    assert receipt["memory_cli_status"] == READY
    assert receipt["memory_control_plane_status"] == READY
    assert receipt["memory_mcp_status"] == DEGRADED
    assert receipt["overall_readiness"] == DEGRADED


def test_a_missing_memory_server_is_degraded_and_names_gating(tmp_path: Path, monkeypatch) -> None:
    """The Claude authority over `.mcp.json` is the projection, not `~/.cursor`.

    R4 asks the memory package for `client cursor status`, which reads
    `~/.cursor/mcp.json`; grading a Claude surface from a Cursor artifact was
    a permanent false DEGRADED on Web and Mobile, and R4 is no longer read.
    An absent Memory server is source-conformant. ``gated_out`` only annotates.
    Native activation stays UNKNOWN and is not an overall BLOCKED.
    """
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / ".mcp.json").write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
    gated = frozenset({er._MEMORY_MCP_SERVER})
    status, note = er._claude_mcp_health(tmp_path, gated_out=gated)
    assert status == READY
    assert "UNKNOWN" in note and "retired" in note
    _ready_mcp(tmp_path, tmp_path / "home", monkeypatch)
    assert er._claude_mcp_health(tmp_path, gated_out=gated)[0] == READY
    assert er._claude_mcp_health(tmp_path, gated_out=frozenset({"context7"}))[0] == READY


def test_r4_is_never_consulted_for_the_claude_mcp_verdict(tmp_path: Path, monkeypatch) -> None:
    """The Cursor client-config level cannot degrade or pass a Claude surface."""
    _ready_mcp(tmp_path, tmp_path / "home", monkeypatch)
    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R4="fail"))
    assert er.memory_probe(tmp_path, tmp_path)["mcp"]["status"] == READY
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R4="pass"))
    monkeypatch.setattr(er, "_resolve_memory_interpreter", lambda _env: "")
    assert er.memory_probe(tmp_path, tmp_path)["mcp"]["status"] == READY


def test_gated_out_servers_are_read_from_the_receipt_not_the_environment(monkeypatch) -> None:
    """Same discipline as the plugins carve-out: evidence where the claim is made."""
    monkeypatch.delenv("L9_MEMORY_INTERPRETER", raising=False)
    assert er._gated_out_servers(None) == frozenset()
    assert er._gated_out_servers({"domains": [{"domain": "mcp", "status": "ok"}]}) == frozenset()
    receipt = {
        "domains": [
            {"domain": "mcp", "status": "ok", "detail": {"gated_out_servers": ["context7"]}}
        ]
    }
    assert er._gated_out_servers(receipt) == frozenset({"context7"})


def test_probe_without_a_projection_lets_r4_decide_alone() -> None:
    """No ambient $HOME read: an unsupplied projection means no gating is known."""
    import inspect

    source = inspect.getsource(er.memory_probe)
    assert "Path.home()" not in source


def test_gated_memory_entry_is_degraded_and_names_the_gating(tmp_path: Path, monkeypatch) -> None:
    """An absent Memory server is source-conformant. Activation stays UNKNOWN."""
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY", gated_out=[er._MEMORY_MCP_SERVER, "context7"])
    monkeypatch.setenv("HOME", str(home))
    (gov / ".mcp.json").write_text(json.dumps({"mcpServers": {}}), encoding="utf-8")
    monkeypatch.setattr(er, "_resolve_memory_interpreter", lambda _env: "")
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels(R4="fail"))
    receipt = _build_with_levels(gov, home, monkeypatch)
    assert receipt["memory_mcp_status"] == READY
    assert receipt["memory_native_activation"] == er.UNKNOWN
    assert receipt["overall_readiness"] != er.BLOCKED
    assert "memory_native_activation" not in receipt.get("dims", {})


def test_a_rendered_but_unbound_memory_entry_still_degrades(tmp_path: Path, monkeypatch) -> None:
    """The cascade that arms the repair stays available for a real defect."""
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY", gated_out=[])
    monkeypatch.setenv("HOME", str(home))
    _install_spawn_wrapper(home)
    monkeypatch.setenv("L9_MEMORY_INTERPRETER", str(_stub_interpreter(tmp_path)))
    _render_memory_server(gov, command="/usr/bin/python3")
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels())
    receipt = _build_with_levels(gov, home, monkeypatch)
    assert receipt["memory_mcp_status"] == DEGRADED
    assert receipt["overall_readiness"] == DEGRADED
    assert any("rejected" in w for w in receipt["warnings"])


def test_ready_requires_a_real_executable_binding_end_to_end(tmp_path: Path, monkeypatch) -> None:
    """A project Memory server is not READY. Removing it is source-READY."""
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setenv("HOME", str(home))
    _render_memory_server(gov)
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels())
    receipt = _build_with_levels(gov, home, monkeypatch)
    assert receipt["memory_mcp_status"] == DEGRADED
    assert receipt["overall_readiness"] != READY
    _render_conforming_mcp(gov)
    receipt = _build_with_levels(gov, home, monkeypatch)
    assert receipt["memory_mcp_status"] == READY
    assert receipt["memory_native_activation"] == er.UNKNOWN
    assert receipt["overall_readiness"] == READY, receipt["warnings"]


def test_memory_probe_does_not_call_broker(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    called = {"broker": False}

    def _no_broker(*_a, **_k):
        called["broker"] = True
        raise AssertionError("probe_broker must not run")

    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels())
    monkeypatch.setattr(er, "_broker_probe", _no_broker, raising=False)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    receipt = er.build_receipt(gov=gov, workspace=str(gov))
    assert called["broker"] is False
    assert receipt["memory_control_plane_status"] == READY


# --- Integration: build a fake governance clone + fake $HOME -------------------


def _init_fake_gov(
    tmp_path: Path, *, merge_denies: bool = True, interpreter_ok: bool = True
) -> Path:
    gov = tmp_path / "gov"
    (gov / "ops" / "scripts").mkdir(parents=True)
    (gov / "ops" / "secrets").mkdir(parents=True)
    (gov / "ops" / "autonomy").mkdir(parents=True)

    # CI-009 importability probe: readiness runs gov/.venv/bin/python3 to import
    # the core deps. A working interpreter execs the real test-runner python (a
    # symlink would relocate sys.prefix into the empty fake .venv and break
    # imports); a broken one exits non-zero on import.
    venv_bin = gov / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    fake_py = venv_bin / "python3"
    if interpreter_ok:
        fake_py.write_text(f'#!/usr/bin/env bash\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    else:
        fake_py.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    fake_py.chmod(0o755)

    (gov / "Makefile").write_text(
        "l9-consumer-safe-list:\n\t@echo start pr improve\n", encoding="utf-8"
    )
    # The emitter imports merge_gate.evaluate() in-process (the CLI needs a git
    # work tree it does not have). A deny is a returned reason string; an allow
    # is None. merge_denies=False models the regression: the env boolean alone
    # authorizing a merge (evaluate returns None).
    reason = "None" if not merge_denies else '"env boolean is not an authority"'
    (gov / "ops" / "autonomy" / "merge_gate.py").write_text(
        f"def evaluate(tool_name, tool_input, *, root=None):\n    return {reason}\n",
        encoding="utf-8",
    )
    (gov / "ops" / "scripts" / "install_l9_dispatcher.sh").write_text(
        "#!/usr/bin/env bash\necho 'l9 dispatcher: OK'\nexit 0\n", encoding="utf-8"
    )
    (gov / "ops" / "scripts" / "install_l9_dispatcher.sh").chmod(0o755)

    subprocess.run(["git", "-C", str(gov), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(gov), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(gov), "config", "user.name", "t"], check=True)
    subprocess.run(["git", "-C", str(gov), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(gov), "commit", "-qm", "init"], check=True)
    subprocess.run(
        ["git", "-C", str(gov), "remote", "add", "origin", "https://example/gov.git"], check=True
    )
    # Fresh: origin/main == HEAD.
    subprocess.run(
        ["git", "-C", str(gov), "update-ref", "refs/remotes/origin/main", "HEAD"], check=True
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(gov),
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            "refs/remotes/origin/main",
        ],
        check=True,
    )
    return gov


def _fake_home(tmp_path: Path, *, mcp: str = "READY", gated_out: list[str] | None = None) -> Path:
    home = tmp_path / "home"
    cl = home / ".l9" / "claude"
    cl.mkdir(parents=True)
    domains: list[dict] = [
        {"domain": d, "status": "ok"}
        for d in ("skills", "commands", "rules", "settings", "hooks", "plugins", "mcp")
    ]
    if gated_out is not None:
        for entry in domains:
            if entry["domain"] == "mcp":
                entry["detail"] = {"gated_out_servers": list(gated_out), "managed_servers": []}
    (cl / "projection-receipt.json").write_text(json.dumps({"domains": domains}), encoding="utf-8")
    (cl / "bootstrap-state.json").write_text(
        json.dumps(_bootstrap_receipt(mcp=mcp)), encoding="utf-8"
    )
    return home


def _build(gov: Path, home: Path, monkeypatch) -> dict:
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("L9_MEMORY_INTERPRETER", str(_stub_interpreter(tmp_path_of(gov))))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    _render_conforming_mcp(gov)
    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(er, "_memory_levels", lambda _gov: _levels())
    return er.build_receipt(gov=gov, workspace=str(gov))


def _build_with_levels(gov: Path, home: Path, monkeypatch) -> dict:
    """`_build` without pinning the memory levels, so a caller can choose them."""
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    for name in er._MEMORY_PROBE_SKIP_ENVS:
        monkeypatch.delenv(name, raising=False)
    return er.build_receipt(gov=gov, workspace=str(gov))


def test_ready_only_when_all_components_pass(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["merge_authority_status"] == READY
    assert receipt["Makefile_facade_status"] == READY
    assert receipt["dispatcher_status"] == READY
    assert receipt["memory_control_plane_status"] == READY
    assert receipt["interpreter_importable_status"] == READY
    assert receipt["overall_readiness"] == READY, receipt["warnings"]
    # Required fields present.
    for field in (
        "schema_version",
        "governance_repository",
        "governance_default_branch",
        "governance_SHA",
        "workspace",
        "failures",
        "warnings",
    ):
        assert field in receipt


def test_old_uv_is_an_observation_not_a_readiness_verdict(tmp_path: Path, monkeypatch) -> None:
    # The whole point of recording uv is that the version is EVIDENCE. An old uv
    # is a fact about the environment, not a defect, so it must never reach
    # _aggregate — a version field that can turn a healthy session DEGRADED
    # would make operators stop reading the receipt.
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setattr(er, "_uv_version", lambda: "0.8.0")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["uv_version"] == "0.8.0"
    assert receipt["overall_readiness"] == READY, receipt["warnings"]
    assert not any("uv" in w for w in receipt["warnings"])
    assert not any("uv" in f for f in receipt["failures"])


def test_unobserved_uv_neither_degrades_nor_prints_blank(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setattr(er, "_uv_version", lambda: "")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["uv_version"] == ""
    assert receipt["overall_readiness"] == READY, receipt["warnings"]
    # Legible in a pasted SessionStart block rather than a dangling "uv_version=".
    assert "uv_version=unobserved" in er._compact(receipt)


def test_compact_prints_uv_version_when_observed(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setattr(er, "_uv_version", lambda: "0.11.23")
    receipt = _build(gov, home, monkeypatch)
    assert "uv_version=0.11.23" in er._compact(receipt)


def test_blocked_when_merge_authority_regresses(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=False)  # env boolean authorized a merge
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["merge_authority_status"] == BLOCKED
    assert receipt["overall_readiness"] == BLOCKED
    assert any("merge_authority" in f for f in receipt["failures"])


def test_ready_when_merge_authority_enforcement_is_disabled(tmp_path: Path, monkeypatch) -> None:
    """§6.2.16: a disabled switch allows the merge. That is not the env-boolean regression."""
    monkeypatch.delenv("L9_MERGE_AUTHORITY_MODE", raising=False)
    gov = _init_fake_gov(tmp_path, merge_denies=False)
    switch = gov / "ops" / "config"
    switch.mkdir(parents=True)
    (switch / "merge-authority.json").write_text(
        json.dumps({"enforcement": "disabled"}),
        encoding="utf-8",
    )
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["merge_authority_status"] == READY
    assert receipt["notes"]["merge_authority_status"] == "switch disabled (§6.2.16)"
    assert receipt["overall_readiness"] == READY, receipt["warnings"]
    assert not any("merge_authority" in f for f in receipt["failures"])


def test_degraded_when_interpreter_cannot_import(tmp_path: Path, monkeypatch) -> None:
    # CI-009: an environment whose interpreter cannot import core deps must not
    # report READY — the importability dimension is DEGRADED and drags overall.
    gov = _init_fake_gov(tmp_path, merge_denies=True, interpreter_ok=False)
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["interpreter_importable_status"] == DEGRADED
    assert receipt["overall_readiness"] != READY


def test_unknown_when_venv_interpreter_missing(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    # Remove the fake interpreter so the probe cannot determine importability.
    (gov / ".venv" / "bin" / "python3").unlink()
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["interpreter_importable_status"] == UNKNOWN
    assert receipt["overall_readiness"] != READY


def test_degraded_when_mcp_not_loaded(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="DEGRADED")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["MCP_status"] == DEGRADED
    assert receipt["overall_readiness"] == DEGRADED


def test_stale_sha_prevents_ready(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    # Move origin/main ahead of HEAD → stale runtime clone.
    subprocess.run(
        ["git", "-C", str(gov), "commit", "-q", "--allow-empty", "-m", "ahead"], check=True
    )
    ahead = subprocess.run(
        ["git", "-C", str(gov), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    subprocess.run(
        ["git", "-C", str(gov), "update-ref", "refs/remotes/origin/main", ahead], check=True
    )
    subprocess.run(["git", "-C", str(gov), "reset", "-q", "--hard", "HEAD~1"], check=True)
    receipt = _build(gov, home, monkeypatch)
    assert receipt["overall_readiness"] != READY
    assert any("freshness" in w for w in receipt["warnings"])


def test_memory_transport_is_a_posture_not_a_measured_credential(
    tmp_path: Path, monkeypatch
) -> None:
    """Selected transport is native HTTP. Activation is UNKNOWN, not a bearer probe.

    The receipt reports the transport as a constant observation and never a
    dimension, and the retired provider fields never come back under any
    spelling — a token in the environment changes nothing, because nothing on
    this surface reads one.
    """
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["memory_transport"] == er.MEMORY_TRANSPORT == "native-mcp-streamable-http"
    assert receipt["memory_native_activation"] == er.UNKNOWN
    assert receipt["memory_control_plane_status"] == READY
    assert receipt["overall_readiness"] == READY, receipt["warnings"]

    monkeypatch.setenv("GRAPHITI_MCP_TOKEN", "probe-only-not-a-real-token")
    again = _build(gov, home, monkeypatch)
    assert again["memory_transport"] == "native-mcp-streamable-http"
    assert again["memory_native_activation"] == er.UNKNOWN

    for retired in (
        "Graphiti_reachability",
        "Graphiti_authenticated_health",
        "graphiti_transport_auth",
    ):
        assert retired not in receipt
        assert retired not in receipt["notes"]
    assert "authenticated" not in str(receipt["notes"].get("memory_control_plane_status", ""))


def test_receipt_carries_a_write_time_and_expires(tmp_path: Path, monkeypatch) -> None:
    """A receipt whose age is unknowable must not be reported as current.

    Historical `timestamp` was git %cI (commit date) and read like a write
    time, so freshness inverted. Both clocks are now the UTC write instant;
    commit date lives under governance_committed_at.
    """
    from datetime import UTC, datetime, timedelta

    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    receipt = _build(gov, home, monkeypatch)

    assert receipt["generated_at"], "receipt must record when it was written"
    assert receipt["timestamp"] == receipt["generated_at"]
    assert receipt["ttl_seconds"] == er.RECEIPT_TTL_SECONDS
    datetime.strptime(receipt["generated_at"], er._TIMESTAMP_FORMAT)

    commit_date = subprocess.run(
        ["git", "-C", str(gov), "log", "-1", "--format=%cI"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert receipt["governance_committed_at"] == commit_date

    assert er.receipt_freshness(receipt)["state"] == er.FRESH

    written = datetime.strptime(receipt["generated_at"], er._TIMESTAMP_FORMAT).replace(tzinfo=UTC)
    later = written + timedelta(seconds=er.RECEIPT_TTL_SECONDS + 1)
    assert er.receipt_freshness(receipt, now=later)["state"] == er.EXPIRED

    # Absence is a distinct state from expiry.
    assert er.receipt_freshness(None)["state"] == er.NEVER_RAN
    # So is a receipt predating generated_at — unknowable age is never fresh.
    assert er.receipt_freshness({"schema_version": er.SCHEMA_VERSION})["state"] == er.EXPIRED


# --- SessionStart reuse: the receipt is handed back only while it is believable


#: The bootstrap receipt identity a reusable readiness receipt is bound to.
_WRITTEN = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
_BINDING = f"ceremony-1@{_WRITTEN}"


def _seed_bootstrap_receipt(home: Path, ceremony: str = "ceremony-1") -> None:
    """The bootstrap receipt this ceremony generated, matching ``_BINDING``."""
    state = home / ".l9" / "claude" / "bootstrap-state.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(
        json.dumps(_bootstrap_receipt(ceremony=ceremony, written=_WRITTEN)), encoding="utf-8"
    )


def _fresh_receipt(sha: str = "abc123", workspace: str = "/ws") -> dict:
    from datetime import UTC, datetime

    return {
        "bootstrap_receipt": _BINDING,
        "schema_version": er.SCHEMA_VERSION,
        "generated_at": datetime.now(UTC).strftime(er._TIMESTAMP_FORMAT),
        "ttl_seconds": er.RECEIPT_TTL_SECONDS,
        "governance_SHA": sha,
        "workspace": workspace,
        "overall_readiness": READY,
        "governance_default_branch": "main",
        "memory_transport": er.MEMORY_TRANSPORT,
        "memory_native_activation": er.UNKNOWN,
        **dict.fromkeys(er._SESSION_FIELDS, READY),
    }


def test_reusable_receipt_requires_fresh_same_workspace_and_live_sha(
    tmp_path: Path, monkeypatch
) -> None:
    """Deterministic invalidation: TTL, workspace, and the checked-out SHA.

    The SessionStart hook re-ran every probe (~6 s, 5.3 s of it the memory
    diagnostics) on every startup, resume and compaction to re-measure a
    receipt that already declares its own validity window. Reuse is allowed
    only inside that window and only for the same workspace and revision.
    """
    from datetime import UTC, datetime, timedelta

    gov = tmp_path / "gov"
    monkeypatch.setenv("HOME", str(tmp_path))
    _seed_bootstrap_receipt(tmp_path)
    monkeypatch.setattr(er, "_git", lambda _g, *a: "abc123" if a == ("rev-parse", "HEAD") else "")
    receipt = _fresh_receipt()

    assert er.reusable_receipt(receipt, gov=gov, workspace="/ws") is receipt
    assert er.reusable_receipt(receipt, gov=gov, workspace="/elsewhere") is None
    assert er.reusable_receipt(_fresh_receipt(sha="def456"), gov=gov, workspace="/ws") is None
    stale = datetime.now(UTC) - timedelta(seconds=er.RECEIPT_TTL_SECONDS + 1)
    expired = {**receipt, "generated_at": stale.strftime(er._TIMESTAMP_FORMAT)}
    assert er.reusable_receipt(expired, gov=gov, workspace="/ws") is None
    assert er.reusable_receipt(None, gov=gov, workspace="/ws") is None
    assert er.reusable_receipt({**receipt, "schema_version": "x"}, gov=gov, workspace="/ws") is None

    # No bootstrap receipt on disk: nothing this ceremony generated to bind to.
    (tmp_path / ".l9" / "claude" / "bootstrap-state.json").unlink()
    assert er.reusable_receipt(receipt, gov=gov, workspace="/ws") is None
    _seed_bootstrap_receipt(tmp_path)

    # An unknowable live SHA is not a match — a missing probe must not
    # manufacture reuse out of a receipt that may describe another revision.
    monkeypatch.setattr(er, "_git", lambda _g, *a: "")
    assert er.reusable_receipt(receipt, gov=gov, workspace="/ws") is None
    monkeypatch.setattr(er, "_git", lambda _g, *a: "abc123" if a == ("rev-parse", "HEAD") else "")
    stdio = {**receipt, "memory_transport": "stdio-control-plane"}
    claimed = {**receipt, "memory_native_activation": "READY"}
    assert er.reusable_receipt(stdio, gov=gov, workspace="/ws") is None
    assert er.reusable_receipt(claimed, gov=gov, workspace="/ws") is None


def test_reusable_receipt_is_bound_to_the_bootstrap_receipt_on_disk(
    tmp_path: Path, monkeypatch
) -> None:
    """A readiness receipt built from an earlier bootstrap receipt is not reused.

    Every bootstrap ceremony generates a new bootstrap receipt, and MCP_status
    is read from it. Reusing a readiness receipt across that boundary would
    report the previous bootstrap's receipt as this one's.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("L9_BOOTSTRAP_ID", raising=False)
    monkeypatch.setattr(er, "_git", lambda _g, *a: "abc123" if a == ("rev-parse", "HEAD") else "")
    _seed_bootstrap_receipt(tmp_path)
    built_here = _fresh_receipt()
    assert er.reusable_receipt(built_here, gov=tmp_path, workspace="/ws") is built_here

    _seed_bootstrap_receipt(tmp_path, ceremony="ceremony-2")
    assert er.reusable_receipt(built_here, gov=tmp_path, workspace="/ws") is None
    # A readiness receipt predating the binding cannot vouch for any bootstrap.
    unbound = {k: v for k, v in _fresh_receipt().items() if k != "bootstrap_receipt"}
    assert er.reusable_receipt(unbound, gov=tmp_path, workspace="/ws") is None


def test_a_bootstrap_receipt_the_reader_rejects_binds_nothing(tmp_path: Path, monkeypatch) -> None:
    """An expired, foreign-ceremony or other-workspace receipt is not evidence.

    The emitter used to json.load the receipt and trust it raw; the reader's
    verdict is the only thing that may license MCP_status or reuse.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(er, "_git", lambda _g, *a: "abc123" if a == ("rev-parse", "HEAD") else "")
    _seed_bootstrap_receipt(tmp_path)
    # Another ceremony is running: the receipt on disk is not its receipt.
    monkeypatch.setenv("L9_BOOTSTRAP_ID", "ceremony-9")
    verdict = er._bootstrap_verdict(tmp_path, "/ws")
    assert verdict["state"] == "unknown"
    assert er._bootstrap_binding(verdict) == ""
    status, note = er._mcp_status(verdict, READY)
    assert status == DEGRADED
    assert "not generated by this bootstrap" in note
    assert er.reusable_receipt(_fresh_receipt(), gov=tmp_path, workspace="/ws") is None


def test_a_partial_bootstrap_receipt_binds_nothing(tmp_path: Path, monkeypatch) -> None:
    """A verdict missing its id or timestamp is no binding at all.

    Formatting the fields blind produced "@" / "id@", a non-empty identity that
    matched another equally empty binding and licensed reuse.
    """
    ready = {"state": "ready"}
    assert er._bootstrap_binding({}) == ""
    assert er._bootstrap_binding({**ready, "bootstrap_id": "c-1"}) == ""
    assert er._bootstrap_binding({**ready, "generated_at": "2026-09-23T17:00:00Z"}) == ""
    assert er._bootstrap_binding({**ready, "bootstrap_id": " ", "generated_at": " "}) == ""

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("L9_BOOTSTRAP_ID", raising=False)
    monkeypatch.setattr(er, "_git", lambda _g, *a: "abc123" if a == ("rev-parse", "HEAD") else "")
    state = tmp_path / ".l9" / "claude" / "bootstrap-state.json"
    state.parent.mkdir(parents=True)
    state.write_text("{}", encoding="utf-8")
    forged = {**_fresh_receipt(), "bootstrap_receipt": "@"}
    assert er.reusable_receipt(forged, gov=tmp_path, workspace="/ws") is None


def test_compact_names_the_receipt_source() -> None:
    receipt = _fresh_receipt()
    assert "receipt_source=rebuilt" in er._compact(receipt)
    assert "receipt_source=reused" in er._compact(receipt, source=er.REUSED)


def test_reuse_fresh_skips_every_probe_and_leaves_the_file_untouched(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """With a believable receipt on disk, `--read --reuse-fresh` runs no probe."""
    path = tmp_path / "readiness-receipt.json"
    receipt = _fresh_receipt(workspace=str(tmp_path))
    path.write_text(json.dumps(receipt) + "\n", encoding="utf-8")
    before = path.read_bytes()
    monkeypatch.setenv("HOME", str(tmp_path))
    _seed_bootstrap_receipt(tmp_path)
    monkeypatch.setenv("L9_READINESS_RECEIPT_FILE", str(path))
    monkeypatch.setattr(er, "_git", lambda _g, *a: "abc123" if a == ("rev-parse", "HEAD") else "")

    def _must_not_run(**_kwargs):  # pragma: no cover - the assertion IS the call
        raise AssertionError("build_receipt ran despite a reusable receipt")

    monkeypatch.setattr(er, "build_receipt", _must_not_run)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "emit_claude_readiness.py",
            "--root",
            str(tmp_path),
            "--workspace",
            str(tmp_path),
            "--read",
            "--reuse-fresh",
        ],
    )
    assert er.main() == 0
    out = capsys.readouterr().out
    assert "receipt_source=reused" in out
    assert "receipt_freshness=fresh" in out
    assert path.read_bytes() == before, "reuse must not rewrite the receipt"


def test_reuse_fresh_rebuilds_when_the_sha_moved(tmp_path: Path, monkeypatch, capsys) -> None:
    path = tmp_path / "readiness-receipt.json"
    path.write_text(json.dumps(_fresh_receipt(sha="old", workspace=str(tmp_path))) + "\n")
    monkeypatch.setenv("L9_READINESS_RECEIPT_FILE", str(path))
    monkeypatch.setattr(er, "_git", lambda _g, *a: "new" if a == ("rev-parse", "HEAD") else "")
    calls: list[dict] = []

    def _fake_build(**kwargs):
        calls.append(kwargs)
        return _fresh_receipt(sha="new", workspace=str(tmp_path))

    monkeypatch.setattr(er, "build_receipt", _fake_build)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "emit_claude_readiness.py",
            "--root",
            str(tmp_path),
            "--workspace",
            str(tmp_path),
            "--read",
            "--reuse-fresh",
        ],
    )
    assert er.main() == 0
    assert len(calls) == 1, "a moved SHA must rebuild"
    assert "receipt_source=rebuilt" in capsys.readouterr().out
    assert json.loads(path.read_text(encoding="utf-8"))["governance_SHA"] == "new"


@pytest.mark.parametrize(
    ("env", "status", "fragment"),
    [
        (
            {"L9_INFISICAL_CLIENT_ID": "id", "L9_INFISICAL_CLIENT_SECRET": "s"},
            "READY",
            "Infisical machine identity present",
        ),
        ({}, "READY", "no Infisical machine identity in this environment"),
        ({"L9_INFISICAL_CLIENT_ID": "id"}, "DEGRADED", "L9_INFISICAL_CLIENT_SECRET unset"),
    ],
)
def test_secret_boundary_reports_the_machine_identity_it_finds(
    env: dict[str, str], status: str, fragment: str
) -> None:
    """#865: the note said "no Infisical secret" while capability_bind used the identity."""
    got_status, note = er._secret_boundary_status(env)
    assert (got_status, fragment in note) == (status, True), note
    assert note.startswith("model-controlled")
    for value in env.values():  # names are reported, never values
        assert f"={value}" not in note


def test_session_start_prints_the_receipts_boundary_not_a_constant() -> None:
    hook = (
        Path(__file__).resolve().parents[3]
        / "environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh"
    ).read_text(encoding="utf-8")
    assert "no broker/Infisical/Graphiti secret in this environment" not in hook
    assert 'notes.get("secret_boundary_status")' in hook


# --- G5: connector tool presence and hosted service version ----------------


def _onboarding_gov(tmp_path: Path, resource: str = "https://memory.example.invalid/mcp") -> Path:
    gov = tmp_path / "gov-onboarding"
    target = gov / "ops" / "config" / "memory-auth0-onboarding.yaml"
    target.parent.mkdir(parents=True)
    target.write_text(f"resource:\n  identifier: {resource}\n", encoding="utf-8")
    return gov


def test_connector_tools_unobserved_is_unknown_never_absent() -> None:
    status, reason = er.connector_tool_presence(None)
    assert status == er.UNKNOWN
    assert reason == er.TOOLS_UNOBSERVABLE


@pytest.mark.parametrize("prefix", er.CONNECTOR_TOOL_PREFIXES)
def test_connector_tools_present_under_either_prefix(prefix: str) -> None:
    status, reason = er.connector_tool_presence(["Read", prefix + "memory_hydrate"])
    assert status == READY
    assert prefix in reason


#: Connector servers observed in a hosted cloud session's tool list on
#: 2026-12-10 (CONNECTOR-PREFIX evidence): a docs connector and a database
#: connector, each under mcp__<connector-uuid>__. Neither is L9 Memory.
OBSERVED_HOSTED_OTHER_TOOLS = [
    "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__batch",
    "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__guide",
    "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__update",
    "mcp__69aa048e-0094-4183-94e1-110fbcfe1f9a__execute_sql",
    "mcp__69aa048e-0094-4183-94e1-110fbcfe1f9a__list_projects",
]
#: Synthetic uuid: the Memory connector's own uuid is account-specific and was
#: not in the observed session; only its shape matters to recognition.
MEMORY_UUID_PREFIX = "mcp__0d7c2b3e-5a41-4c8e-9f02-6b1e7a9d4c55__"


def test_connector_tools_present_under_an_opaque_hosted_prefix() -> None:
    tools = ["Read", "Bash", *OBSERVED_HOSTED_OTHER_TOOLS] + [
        MEMORY_UUID_PREFIX + t
        for t in ("memory_health", "memory_hydrate", "memory_write_agent", "memory_search")
    ]
    status, reason = er.connector_tool_presence(tools)
    assert status == READY
    assert MEMORY_UUID_PREFIX in reason
    assert "1a59c906" not in reason and "69aa048e" not in reason
    assert er.OPAQUE_PREFIX_ALLOW_GAP in reason


def test_other_hosted_connectors_alone_are_not_the_memory_connector() -> None:
    status, reason = er.connector_tool_presence(["Read", *OBSERVED_HOSTED_OTHER_TOOLS])
    assert status == DEGRADED
    assert "mcp__<uuid>__" in reason


@pytest.mark.parametrize(
    "tools",
    [
        # One signature tool is not the connector's tool set.
        [MEMORY_UUID_PREFIX + "memory_hydrate"],
        # The signature split across two servers is not one server carrying it.
        [
            MEMORY_UUID_PREFIX + "memory_health",
            MEMORY_UUID_PREFIX + "memory_hydrate",
            "mcp__1a59c906-04da-521d-bda7-7f71b9f9e01c__memory_write_agent",
        ],
        # A named local server (the retired stdio server) is not the opaque form.
        [
            "mcp__l9-graphite-memory__" + t
            for t in ("memory_health", "memory_hydrate", "memory_write_agent")
        ],
    ],
)
def test_opaque_recognition_needs_the_whole_signature_on_one_uuid_server(
    tools: list[str],
) -> None:
    status, _ = er.connector_tool_presence(tools)
    assert status == DEGRADED


def test_connector_tools_absent_from_an_observed_list_is_degraded() -> None:
    status, reason = er.connector_tool_presence(["Read", "mcp__context7__query-docs"])
    assert status == DEGRADED
    assert "2 tools" in reason


def test_connector_prefixes_match_the_settings_template() -> None:
    root = Path(__file__).resolve().parents[3]
    template = json.loads(
        (root / "environment/agents/adapters/claude-code/settings.template.json").read_text(
            encoding="utf-8"
        )
    )
    allow = template["permissions"]["allow"]
    for prefix in er.CONNECTOR_TOOL_PREFIXES:
        assert prefix + "memory_hydrate" in allow


def test_read_observed_tools_accepts_a_list_or_sdk_init(tmp_path: Path) -> None:
    flat = tmp_path / "flat.json"
    flat.write_text(json.dumps(["Read", "mcp__L9-Memory__memory_hydrate"]), encoding="utf-8")
    init = tmp_path / "init.json"
    init.write_text(json.dumps({"type": "system", "subtype": "init", "tools": ["Bash"]}), "utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"tools": [1, 2]}), encoding="utf-8")
    assert er.read_observed_tools(flat) == ["Read", "mcp__L9-Memory__memory_hydrate"]
    assert er.read_observed_tools(init) == ["Bash"]
    assert er.read_observed_tools(bad) is None
    assert er.read_observed_tools(tmp_path / "missing.json") is None
    assert er.read_observed_tools(None) is None


def test_healthz_url_is_derived_from_the_onboarding_resource(tmp_path: Path) -> None:
    assert er._healthz_url(_onboarding_gov(tmp_path)) == "https://memory.example.invalid/healthz"
    assert er._healthz_url(tmp_path / "nowhere") is None
    plain = _onboarding_gov(tmp_path / "p", resource="http://memory.example.invalid/mcp")
    assert er._healthz_url(plain) is None


def test_service_version_ok(tmp_path: Path, monkeypatch) -> None:
    seen: list[str] = []

    def _ok(url: str) -> bytes:
        seen.append(url)
        return json.dumps({"status": "ok", "package_version": "3.0.0"}).encode()

    monkeypatch.setattr(er, "_fetch_healthz", _ok)
    assert er.memory_service_version(_onboarding_gov(tmp_path), env={}) == (READY, "3.0.0")
    assert seen == ["https://memory.example.invalid/healthz"]


@pytest.mark.parametrize("exc", [TimeoutError("timed out"), OSError("refused"), ValueError("host")])
def test_service_version_unreachable_is_unknown(tmp_path: Path, monkeypatch, exc) -> None:
    def _fail(_url: str) -> bytes:
        raise exc

    monkeypatch.setattr(er, "_fetch_healthz", _fail)
    status, reason = er.memory_service_version(_onboarding_gov(tmp_path), env={})
    assert status == er.UNKNOWN
    assert type(exc).__name__ in reason


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        json.dumps({"package_version": "3.0.0; rm -rf /"}).encode(),
        json.dumps({"package_version": "<script>"}).encode(),
        json.dumps({"package_version": 3}).encode(),
        json.dumps({"status": "ok"}).encode(),
        json.dumps(["3.0.0"]).encode(),
    ],
)
def test_service_version_malformed_is_degraded_and_never_echoed(
    tmp_path: Path, monkeypatch, body: bytes
) -> None:
    monkeypatch.setattr(er, "_fetch_healthz", lambda _url: body)
    status, reason = er.memory_service_version(_onboarding_gov(tmp_path), env={})
    assert status == DEGRADED
    assert "rm -rf" not in reason and "<script>" not in reason


def test_service_version_non_200_is_degraded(tmp_path: Path, monkeypatch) -> None:
    def _503(_url: str) -> bytes:
        raise er.HealthzAnswered("HTTP 503")

    monkeypatch.setattr(er, "_fetch_healthz", _503)
    assert er.memory_service_version(_onboarding_gov(tmp_path), env={}) == (
        DEGRADED,
        "healthz answered HTTP 503",
    )


def test_service_version_disabled_or_unresolved_never_fetches(tmp_path: Path, monkeypatch) -> None:
    def _must_not_run(_url: str) -> bytes:
        raise AssertionError("fetched")

    monkeypatch.setattr(er, "_fetch_healthz", _must_not_run)
    gov = _onboarding_gov(tmp_path)
    assert er.memory_service_version(gov, env={"L9_READINESS_HEALTHZ": "0"})[0] == er.UNKNOWN
    assert er.memory_service_version(tmp_path / "nowhere", env={})[0] == er.UNKNOWN


@pytest.mark.parametrize(
    ("tools", "service", "expected"),
    [
        (READY, READY, READY),
        (er.UNKNOWN, READY, er.UNKNOWN),
        (READY, er.UNKNOWN, er.UNKNOWN),
        (DEGRADED, READY, DEGRADED),
        (READY, DEGRADED, DEGRADED),
        (er.UNKNOWN, er.UNKNOWN, er.UNKNOWN),
    ],
)
def test_activation_is_ready_only_when_both_are_observed_good(tools, service, expected) -> None:
    assert er.memory_native_activation((tools, ""), (service, "")) == expected


def test_receipt_activation_from_observed_tools_and_service(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(
        er,
        "memory_service_observation",
        lambda _gov: (READY, "3.0.0", {"package_version": "3.0.0"}),
    )

    unobserved = er.build_receipt(gov=gov, workspace=str(gov))
    assert unobserved["memory_native_activation"] == er.UNKNOWN
    assert unobserved["memory_connector_tools"]["status"] == er.UNKNOWN
    assert unobserved["memory_service_version"] == {"status": READY, "value": "3.0.0", "reason": ""}
    assert "memory_native_activation" not in unobserved.get("dims", {})

    observed = er.build_receipt(
        gov=gov, workspace=str(gov), observed_tools=["mcp__claude_ai_L9-Memory__memory_hydrate"]
    )
    assert observed["memory_native_activation"] == READY
    block = er._compact(observed)
    assert "memory_native_activation=READY" in block
    assert "memory_service_version=3.0.0" in block

    # A receipt that observed activation is never handed back by reuse: the
    # next SessionStart must observe it again rather than inherit it.
    assert er.reusable_receipt(observed, gov=gov, workspace=str(gov)) is None


# --- lane MEM-FOLLOW-DEPLOYED: judge the pin against the deployed service ------

_CONTRACT = "memory-control-plane/v1"


def _binding_gov(tmp_path: Path, pinned: str = "3.4.7") -> Path:
    gov = _onboarding_gov(tmp_path)
    shipped = Path(er.__file__).resolve().parents[2] / "ops" / "config" / "memory-binding.json"
    raw = json.loads(shipped.read_text(encoding="utf-8"))
    raw["expected_package_version"] = pinned
    raw["expected_contract_version"] = _CONTRACT
    (gov / "ops" / "config" / "memory-binding.json").write_text(json.dumps(raw), encoding="utf-8")
    return gov


def _serve(monkeypatch, payload: dict) -> None:
    monkeypatch.setattr(er, "_fetch_healthz", lambda _url: json.dumps(payload).encode())


def test_live_binding_lag_is_reported_not_degraded(tmp_path: Path, monkeypatch) -> None:
    gov = _binding_gov(tmp_path, "3.4.7")
    _serve(monkeypatch, {"package_version": "3.4.8", "contract_version": _CONTRACT})
    status, note, payload = er.memory_service_observation(gov, env={})
    assert (status, note) == (READY, "3.4.8")
    live = er.memory_live_binding(gov, payload)
    assert live["status"] == READY
    assert live["verdict"] == "lagging"
    assert live["degraded"] is False
    assert live["bump_required"] is True


def test_live_binding_contract_mismatch_fails_closed(tmp_path: Path, monkeypatch) -> None:
    gov = _binding_gov(tmp_path, "3.4.7")
    _serve(monkeypatch, {"package_version": "3.4.7", "contract_version": "memory-control-plane/v2"})
    _status, _note, payload = er.memory_service_observation(gov, env={})
    live = er.memory_live_binding(gov, payload)
    assert live["status"] == DEGRADED
    assert live["verdict"] == "contract_mismatch"


def test_live_binding_unobserved_or_unjudgeable_is_unknown(tmp_path: Path) -> None:
    assert er.memory_live_binding(tmp_path, None)["status"] == er.UNKNOWN
    # No manifest under this gov: cannot judge, so never READY.
    live = er.memory_live_binding(tmp_path / "nowhere", {"contract_version": _CONTRACT})
    assert live["status"] == er.UNKNOWN


def test_live_binding_never_echoes_a_malformed_contract(tmp_path: Path) -> None:
    gov = _binding_gov(tmp_path)
    live = er.memory_live_binding(
        gov, {"package_version": "3.4.7", "contract_version": "<script>/v1; rm -rf /"}
    )
    assert live["status"] == DEGRADED
    assert "<script>" not in json.dumps(live) and "rm -rf" not in json.dumps(live)


def test_receipt_contract_mismatch_degrades_service_and_lag_does_not(
    tmp_path: Path, monkeypatch
) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path, mcp="READY")
    monkeypatch.setenv("HOME", str(home))
    binding_gov = _binding_gov(tmp_path / "b", "3.4.7")
    real_judge = er.memory_live_binding
    monkeypatch.setattr(er, "memory_live_binding", lambda _gov, p: real_judge(binding_gov, p))

    monkeypatch.setattr(
        er,
        "memory_service_observation",
        lambda _gov: (READY, "3.4.8", {"package_version": "3.4.8", "contract_version": _CONTRACT}),
    )
    lagging = er.build_receipt(gov=gov, workspace=str(gov))
    assert lagging["memory_service_version"] == {"status": READY, "value": "3.4.8", "reason": ""}
    assert lagging["memory_live_binding"]["bump_required"] is True
    assert "memory_live_binding=lagging (READY) bump_required" in er._compact(lagging)

    monkeypatch.setattr(
        er,
        "memory_service_observation",
        lambda _gov: (
            READY,
            "3.4.7",
            {"package_version": "3.4.7", "contract_version": "memory-control-plane/v2"},
        ),
    )
    mismatched = er.build_receipt(gov=gov, workspace=str(gov))
    assert mismatched["memory_service_version"]["status"] == DEGRADED
    assert mismatched["memory_service_version"]["value"] == ""
    assert mismatched["memory_live_binding"]["verdict"] == "contract_mismatch"


# --- What the hooks beside the installer did ----------------------------------


def _head(gov: Path) -> str:
    done = subprocess.run(
        ["git", "-C", str(gov), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def _dead_pid() -> int:
    child = subprocess.Popen([sys.executable, "-c", ""])
    child.wait()
    return child.pid


def _write_state(home: Path, name: str, record: dict) -> None:
    (home / ".l9" / "claude" / name).write_text(json.dumps(record), encoding="utf-8")


def test_session_fields_ready_when_every_hook_succeeded(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    _write_state(home, "deps-status.json", {"status": "PROVEN", "proven": ["a"], "unproven": []})
    bound = {"status": "BOUND", "governance_revision": _head(gov)}
    _write_state(home, "host-binding.json", bound)
    receipt = _build(gov, home, monkeypatch)
    assert receipt["repo_deps_status"] == READY
    assert receipt["host_binding_status"] == READY
    assert receipt["state_client_status"] == er.NOT_APPLICABLE  # this clone pins no State client
    assert receipt["overall_readiness"] == READY, receipt["warnings"]


@pytest.mark.parametrize(
    "name, record, field, says",
    [
        (
            "deps-status.json",
            {"status": "UNPROVEN", "proven": ["a"], "unproven": ["l9-state"]},
            "repo_deps_status",
            "l9-state",
        ),
        ("deps-status.json", {"status": "RUNNING"}, "repo_deps_status", "stopped before"),
        (
            "host-binding.json",
            {"status": "NOT_BOUND", "reason": "STALE"},
            "host_binding_status",
            "STALE",
        ),
        ("host-binding.json", {"status": "RUNNING"}, "host_binding_status", "stopped before"),
    ],
)
def test_a_failed_or_dead_hook_degrades_the_receipt(
    tmp_path: Path, monkeypatch, name: str, record: dict, field: str, says: str
) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path)
    _write_state(home, name, {"pid": _dead_pid(), "governance_revision": _head(gov), **record})
    receipt = _build(gov, home, monkeypatch)
    assert receipt[field] == DEGRADED
    assert receipt["overall_readiness"] == DEGRADED
    assert any(field in line and says in line for line in receipt["warnings"])


def test_a_running_hook_is_pending_and_the_receipt_is_not_reused(
    tmp_path: Path, monkeypatch
) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path)
    for name in ("deps-status.json", "host-binding.json"):
        _write_state(home, name, {"status": "RUNNING", "pid": os.getpid()})
    receipt = _build(gov, home, monkeypatch)
    assert receipt["repo_deps_status"] == receipt["host_binding_status"] == er.PENDING
    assert receipt["overall_readiness"] == READY, receipt["warnings"]
    assert "host_binding_status=PENDING (the binding is still verifying" in er._compact(receipt)
    assert er.reusable_receipt(receipt, gov=gov, workspace=str(gov)) is None
    settled = {**receipt, "repo_deps_status": READY, "host_binding_status": READY}
    assert er.reusable_receipt(settled, gov=gov, workspace=str(gov)) is settled


def test_a_binding_of_another_revision_is_not_this_ones(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path)
    _write_state(home, "host-binding.json", {"status": "BOUND", "governance_revision": "0" * 40})
    assert _build(gov, home, monkeypatch)["host_binding_status"] == UNKNOWN


@pytest.mark.parametrize("hosted, expected", [(True, UNKNOWN), (False, er.NOT_APPLICABLE)])
def test_an_absent_record_counts_only_where_the_hook_runs(
    tmp_path: Path, monkeypatch, hosted: bool, expected: str
) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    home = _fake_home(tmp_path)
    if hosted:
        monkeypatch.setenv("CLAUDE_CODE_REMOTE", "true")
    receipt = _build(gov, home, monkeypatch)
    assert receipt["repo_deps_status"] == receipt["host_binding_status"] == expected
    assert receipt["overall_readiness"] == (DEGRADED if hosted else READY)


@pytest.mark.parametrize(
    "found, expected",
    [(("0.1.3", "a" * 64), READY), (("0.1.2", "b" * 64), DEGRADED), (None, DEGRADED)],
)
def test_state_client_status_is_the_pinned_wheel(
    tmp_path: Path, monkeypatch, found: tuple[str, str] | None, expected: str
) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    (gov / "ops" / "config").mkdir(parents=True)
    pin = {
        "repository": "o/l9-state",
        "package": "l9-state",
        "expected_package_version": "0.1.3",
        "wheel_sha256": "a" * 64,
        "release": {"tag": "v0.1.3", "asset": "x.whl"},
    }
    (gov / "ops" / "config" / "state-binding.json").write_text(json.dumps({"state": pin}))
    monkeypatch.setattr(er.state_client, "_installed_digest", lambda *_args: found)
    assert er._state_client_status(gov)[0] == expected


def test_the_receipt_reuses_only_its_own_ceremonys_ready_probe(tmp_path: Path, monkeypatch) -> None:
    gov = _init_fake_gov(tmp_path, merge_denies=True)
    state = tmp_path / "state"
    good = {part: {"status": READY, "reason": "ok"} for part in ("cli", "control_plane", "mcp")}
    er._save_probe(gov, "/ws", good, state)
    assert not state.exists()  # outside a ceremony nothing is left behind
    monkeypatch.setenv("L9_BOOTSTRAP_ID", "ceremony-1")
    er._save_probe(gov, "/ws", good, state)
    assert er._ceremony_probe(gov, "/ws", state) == good
    assert er._ceremony_probe(gov, "/other", state) is None
    monkeypatch.setenv("L9_BOOTSTRAP_ID", "ceremony-2")
    assert er._ceremony_probe(gov, "/ws", state) is None
    bad = {**good, "control_plane": {"status": DEGRADED, "reason": "down"}}
    er._save_probe(gov, "/ws", bad, state)
    assert er._ceremony_probe(gov, "/ws", state) is None  # a bad probe is asked again

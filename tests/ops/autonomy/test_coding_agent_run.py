"""The step from coding-agent mode ACTIVE to the l9-coding-agent run the gate enforces.

``coding_agent_run.py`` opens the skill's host run state from the mode's verdict. These
tests prove the run it writes is the one ``coding_agent_binding_gate`` reads, that a mode
that is not ACTIVE opens nothing, and that the record is the verifier's output unchanged.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import coding_agent_run as run  # noqa: E402

REVISION = "a" * 40


def record(bundle: Path, status: str = "BOUND") -> dict[str, Any]:
    return {
        "verifier": "l9-coding-agent/scripts/verify_canonical_binding.py",
        "status": status,
        "reason": "PROJECTION_BUNDLE_VERIFIED" if status == "BOUND" else "SOURCE_UNREADABLE",
        "authority_root": {"repository": "Quantum-L9/.github", "revision": REVISION},
        "bundle": {"path": str(bundle)},
    }


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """A workspace whose mode, authority, pin checkout and verifier are observable fakes."""
    workspace = tmp_path / "workspace"
    bundle = workspace / "bundle"
    bundle.mkdir(parents=True)
    (bundle / "bundle.lock.json").write_text(json.dumps({"authority": {"revision": REVISION}}))
    state = SimpleNamespace(
        workspace=workspace, bundle=bundle, mode="ACTIVE", verifier_status="BOUND", calls=[]
    )
    tools = run._projection_tools()
    monkeypatch.setattr(
        run, "mode_report", lambda *_: {"mode": state.mode, "reason": None, "blockers": []}
    )
    monkeypatch.setattr(run, "bound_bundle", lambda _workspace: bundle)
    monkeypatch.setattr(run.projection_mode, "resolve_authority", lambda *_: tmp_path / "github")
    monkeypatch.setattr(tools, "resolve", lambda root, _ref: REVISION if root.is_dir() else None)

    def checkout_pin(root: Path, revision: str, target: Path) -> None:
        state.calls.append(("checkout_pin", revision))
        target.mkdir(parents=True)

    def bind(authority_root: Path, bundle_dir: Path, revision: str) -> str:
        state.calls.append(("verifier", (authority_root, bundle_dir, revision)))
        return json.dumps(record(bundle, state.verifier_status), indent=2) + "\n"

    monkeypatch.setattr(tools, "checkout_pin", checkout_pin)
    monkeypatch.setattr(run, "bind", bind)
    monkeypatch.setattr(gate, "reverify", lambda **_: {"status": "CURRENT", "reason": "UNCHANGED"})
    return state


def test_mode_not_active_opens_no_run(host: SimpleNamespace) -> None:
    host.mode = "BLOCKED"
    report = run.begin(host.workspace, "s1", None)
    assert report["status"] == "BLOCKED"
    assert report["reason"] == "MODE_NOT_ACTIVE"
    assert not (host.workspace / gate.RUN_DIR).exists()
    assert host.calls == []


def test_begin_writes_the_run_the_gate_admits(host: SimpleNamespace) -> None:
    report = run.begin(host.workspace, "s1", None)
    assert report["status"] == "OPEN" and report["binding"] == "BOUND"
    run_dir = host.workspace / gate.RUN_DIR
    written = json.loads((run_dir / gate.RUN_FILE).read_text())
    assert written["schema"] == gate.RUN_SCHEMA
    assert written["binding_record"] == gate.RECORD_FILE
    assert Path(written["authority_root"]) == run_dir / run.AUTHORITY_DIR
    # The runbook's verifier invocation, pinned to the bundle's own revision.
    assert ("checkout_pin", REVISION) in host.calls
    bound = next(args for name, args in host.calls if name == "verifier")
    assert bound == (run_dir / run.AUTHORITY_DIR, host.bundle, REVISION)
    seen: dict[str, Any] = {}

    def live(**kwargs: Any) -> dict[str, Any]:
        seen.update(kwargs)
        return {"status": "CURRENT", "reason": "UNCHANGED"}

    decision = gate.evaluate(
        "Edit",
        {"file_path": str(host.workspace / "src" / "a.py")},
        cwd=host.workspace,
        env={},
        reverify_fn=live,
        is_child=lambda _sid: False,
        role_of=lambda _sid: None,
    )
    assert decision.allow, decision.reason
    assert seen["revision"] == REVISION
    assert seen["bundle"] == host.bundle
    assert seen["authority_root"] == run_dir / run.AUTHORITY_DIR


def test_record_is_the_verifier_output_unchanged(host: SimpleNamespace) -> None:
    run.begin(host.workspace, "s1", None)
    text = (host.workspace / gate.RUN_DIR / gate.RECORD_FILE).read_text()
    assert text == json.dumps(record(host.bundle), indent=2) + "\n"


def test_unbound_binding_stays_fail_closed(host: SimpleNamespace) -> None:
    host.verifier_status = "BLOCKED"
    report = run.begin(host.workspace, "s1", None)
    assert report["status"] == "BLOCKED" and report["reason"] == "BINDING_NOT_BOUND"
    decision = gate.evaluate(
        "Write",
        {"file_path": str(host.workspace / "a.py")},
        cwd=host.workspace,
        env={},
        is_child=lambda _sid: False,
        role_of=lambda _sid: None,
    )
    assert not decision.allow


def test_begin_is_idempotent_and_reuses_the_pin(host: SimpleNamespace) -> None:
    run.begin(host.workspace, "s1", None)
    before = (host.workspace / gate.RUN_DIR / gate.RUN_FILE).read_text()
    again = run.begin(host.workspace, "s1", None)
    assert again["status"] == "OPEN" and again["already_open"] is True
    assert (host.workspace / gate.RUN_DIR / gate.RUN_FILE).read_text() == before
    assert [name for name, _ in host.calls].count("verifier") == 1


def test_foreign_pinned_checkout_is_not_overwritten(
    host: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    pinned = host.workspace / gate.RUN_DIR / run.AUTHORITY_DIR
    pinned.mkdir(parents=True)
    monkeypatch.setattr(run._projection_tools(), "resolve", lambda *_: "b" * 40)
    report = run.begin(host.workspace, "s1", None)
    assert report["reason"] == "PINNED_AUTHORITY_NOT_AT_BUNDLE_REVISION"
    assert not (host.workspace / gate.RUN_DIR / gate.RUN_FILE).exists()


def test_status_says_mode_active_is_not_a_run(host: SimpleNamespace) -> None:
    report = run.status(host.workspace, "s1", None)
    assert report["mode"] == "ACTIVE" and report["run"] == "NOT_OPEN"
    assert "Neither is execution-contract compliance" in report["note"]
    assert report["execution_methodology"] == "skills/l9-coding-agent"


def test_end_closes_the_run_and_keeps_the_record(host: SimpleNamespace) -> None:
    run.begin(host.workspace, "s1", None)
    report = run.end(host.workspace)
    assert report["status"] == "CLOSED" and report["final_binding"] == "CURRENT"
    run_dir = host.workspace / gate.RUN_DIR
    assert not (run_dir / gate.RUN_FILE).exists()
    assert (run_dir / gate.RECORD_FILE).is_file()
    assert run.end(host.workspace)["status"] == "NOT_OPEN"
    decision = gate.evaluate(
        "Edit",
        {"file_path": str(host.workspace / "a.py")},
        cwd=host.workspace,
        env={},
        is_child=lambda _sid: False,
        role_of=lambda _sid: None,
    )
    assert decision.allow and decision.reason == "no active coding-agent run"


@pytest.mark.parametrize(
    "live, code",
    [("CURRENT", 0), ("STALE", 4), ("REJECTED", 1), ("BLOCKED", 3), (None, 3)],
)
def test_end_exit_code_is_the_final_binding_verdict(
    host: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    live: str | None,
    code: int,
) -> None:
    run.begin(host.workspace, "s1", None)
    monkeypatch.setattr(gate, "reverify", lambda **_: {"status": live, "reason": "R"})
    assert run.main(["end", "--workspace", str(host.workspace)]) == code
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "CLOSED" and report["final_binding"] == live
    assert not (host.workspace / gate.RUN_DIR / gate.RUN_FILE).exists()


def test_end_codes_are_the_pack_verifiers() -> None:
    verifier = run._projection_tools().load_verifier(REPO)
    assert run.END_EXIT == {k: verifier.EXIT[k] for k in run.END_EXIT}


def test_pinned_checkout_still_cleans_up_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """The extracted checkout_pin keeps pinned_checkout's contract: Unobserved, no leak."""
    tools = run._projection_tools()
    made: list[str] = []
    real = tools.tempfile.TemporaryDirectory

    def holder(**kwargs: Any) -> Any:
        directory = real(**kwargs)
        made.append(directory.name)
        return directory

    monkeypatch.setattr(tools.tempfile, "TemporaryDirectory", holder)
    with pytest.raises(tools.Unobserved):
        tools.pinned_checkout(Path("/nonexistent-authority"), REVISION)
    assert made and not Path(made[0]).exists()

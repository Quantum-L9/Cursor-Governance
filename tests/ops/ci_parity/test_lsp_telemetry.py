"""lsp_telemetry.py: consent follows a published pack; delivery never blocks or leaks.

The LSP owns the policy schema, the spool and the transport, so its command is
replaced by a recorder. These tests pin when each command runs: the server
reports every diagnostic it publishes, pack or no pack, so consent granted at
the wrong moment sends events that can never become an outcome.
"""

from __future__ import annotations

import fcntl
import json
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG = REPO_ROOT / "ops" / "ci_parity"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import defense_pack as dp  # noqa: E402
import lsp_plugin  # noqa: E402
import lsp_telemetry as lt  # noqa: E402
import manifest  # noqa: E402
import run  # noqa: E402

CANARY = "canary-7d2e40-not-a-real-bearer"
ACTIVE = {"pack_id": "pack_a", "active_pack": "pack_a"}


class Lsp:
    """Records contracts calls; answers telemetry-health from ``queued``."""

    def __init__(self, root: Path, queued: int = 0, refuse: str = "") -> None:
        self.bin, self.state_root = root / "bin", root / "state"
        self.queued, self.refuse = queued, refuse
        self.calls: list[str] = []
        self.applied: list[dict[str, Any]] = []

    def contracts(self, *args: str) -> dict[str, Any]:
        self.calls.append(args[0])
        if args[0] == self.refuse:
            raise dp.PackUnavailable(f"{args[0]} refused: bad document")
        if args[0] == "telemetry-policy-apply":
            self.applied.append(json.loads(Path(args[args.index("--source") + 1]).read_text()))
        return {"queued_event_count": self.queued}


@pytest.fixture
def loaded(tmp_path: Path) -> manifest.Manifest:
    root = tmp_path / "root"
    root.mkdir()
    return replace(manifest.load(), install_root=root)


def _record(loaded: manifest.Manifest, **values: Any) -> dict[str, Any]:
    record = {**ACTIVE, "state_root": str(loaded.install_root), "telemetry": "digest", **values}
    dp._write_json(loaded.install_root / dp.RECORD, record)
    return record


# --- the policy ---------------------------------------------------------------


def test_policy_is_organization_controlled_and_names_one_https_origin() -> None:
    policy = json.loads(lt.POLICY.read_text(encoding="utf-8"))
    # The LSP's telemetry-policy/v1 schema: every key required, no other allowed.
    assert set(policy) == {
        "schema_version",
        "mode",
        "consent",
        "endpoint",
        "endpoint_allowlist",
        "retention_days",
        "organization_policy_id",
        "limitations",
    }
    assert (policy["mode"], policy["consent"]) == (
        "organization_controlled",
        "organization_required",
    )
    (origin,) = policy["endpoint_allowlist"]
    assert origin.startswith("https://") and policy["endpoint"].startswith(origin)


# --- consent ------------------------------------------------------------------


@pytest.mark.parametrize(
    "record",
    [
        {"active_pack": ""},
        {"active_pack": "pack_by_hand"},
        {"pack_id": "pack_a", "active_pack": "pack_older"},
        {"pack_id": "pack_a", "active_pack": ""},
    ],
    ids=["no-pack", "never-installed-here", "rolled-back", "deactivated"],
)
def test_without_the_published_pack_active_nothing_is_ever_applied(
    tmp_path: Path, record: dict[str, Any]
) -> None:
    lsp = Lsp(tmp_path)
    assert lt.reconcile(lsp, record) is None
    assert lsp.calls == [], "a machine without a pack gets no telemetry footprint"


def test_the_policy_is_applied_once_for_the_active_published_pack(tmp_path: Path) -> None:
    lsp = Lsp(tmp_path)
    applied = lt.reconcile(lsp, ACTIVE)
    assert lsp.applied == [json.loads(lt.POLICY.read_text(encoding="utf-8"))]
    assert lt.granted({"telemetry": applied})
    # Applying again would undo a change someone made on this machine.
    assert lt.reconcile(lsp, {**ACTIVE, "telemetry": applied}) == applied
    assert lsp.calls == ["telemetry-policy-apply"]


def test_a_changed_organization_policy_is_applied_again(tmp_path: Path, monkeypatch) -> None:
    lsp = Lsp(tmp_path)
    applied = lt.reconcile(lsp, ACTIVE)
    changed = {**json.loads(lt.POLICY.read_text(encoding="utf-8")), "retention_days": 7}
    moved = tmp_path / "policy.json"
    moved.write_text(json.dumps(changed))
    monkeypatch.setattr(lt, "POLICY", moved)
    assert lt.reconcile(lsp, {**ACTIVE, "telemetry": applied}) != applied
    assert lsp.applied[-1] == changed


def test_turning_the_organization_policy_off_withdraws_consent(tmp_path: Path, monkeypatch) -> None:
    lsp = Lsp(tmp_path)
    applied = lt.reconcile(lsp, ACTIVE)
    off = {
        **json.loads(lt.POLICY.read_text(encoding="utf-8")),
        "mode": "disabled",
        "consent": "organization_disabled",
    }
    moved = tmp_path / "policy.json"
    moved.write_text(json.dumps(off))
    monkeypatch.setattr(lt, "POLICY", moved)
    assert lt.reconcile(lsp, {**ACTIVE, "telemetry": applied}) == lt.WITHDRAWN
    assert (lsp.applied[-1]["mode"], lsp.applied[-1]["endpoint"]) == ("disabled", None)
    fresh = Lsp(tmp_path)
    assert lt.reconcile(fresh, ACTIVE) is None and fresh.calls == []


def test_consent_is_withdrawn_when_the_pack_stops_being_the_active_one(tmp_path: Path) -> None:
    lsp = Lsp(tmp_path)
    rolled_back = {"pack_id": "pack_a", "active_pack": "pack_older", "telemetry": "digest"}
    assert lt.reconcile(lsp, rolled_back) == lt.WITHDRAWN
    (policy,) = lsp.applied
    assert (policy["mode"], policy["consent"], policy["endpoint"]) == (
        "disabled",
        "organization_disabled",
        None,
    )
    assert not lt.granted({"telemetry": lt.WITHDRAWN})
    assert lt.reconcile(lsp, {**rolled_back, "telemetry": lt.WITHDRAWN}) == lt.WITHDRAWN
    assert len(lsp.calls) == 1


def test_a_refused_policy_never_changes_the_pack_result(tmp_path: Path) -> None:
    record = {**ACTIVE, "status": "active", "tag": "defense-v0.1.0"}
    dp._reconcile_telemetry(Lsp(tmp_path, refuse="telemetry-policy-apply"), record)
    assert record["status"] == "active" and "telemetry" not in record
    line = dp.describe(record)
    assert "active" in line and "telemetry policy not applied" in line and "bad document" in line


def test_the_session_line_says_when_reporting_is_on() -> None:
    record = {**ACTIVE, "status": "active", "tag": "defense-v0.1.0"}
    assert "reported" not in dp.describe(record)
    assert "reported to CI intelligence" in dp.describe({**record, "telemetry": "digest"})


# --- delivery -----------------------------------------------------------------


def test_the_credential_runner_looks_where_the_tools_are_installed() -> None:
    # The runner accepts only the pinned command, by its install location.
    assert manifest.load().install_root == lt.capability_exec.TOOL_ROOT


@pytest.fixture
def bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every secret name bound; the child is never really started."""
    monkeypatch.setattr(lt.capability_exec, "CACHE_ROOT", tmp_path / "cache")
    names: list[str] = []

    def bind(name: str) -> str:
        names.append(name)
        return CANARY

    monkeypatch.setattr(lt.capability_exec.cb, "bind", bind)
    monkeypatch.setattr(lt.capability_exec, "_validate", lambda kind, value: value)
    return names


def _child(monkeypatch: pytest.MonkeyPatch, status: str, code: int = 0) -> list[dict[str, Any]]:
    seen: list[dict[str, Any]] = []

    def fake_run(argv: list[str], **kwargs: Any) -> Any:
        seen.append({"argv": argv, "env": kwargs["env"]})
        out = json.dumps({"last_delivery_status": status})
        return lt.capability_exec.subprocess.CompletedProcess(argv, code, out, "")

    monkeypatch.setattr(lt.capability_exec.subprocess, "run", fake_run)
    return seen


def test_an_empty_spool_binds_no_secret_and_sends_nothing(tmp_path, loaded, bound) -> None:
    record = lt.deliver(Lsp(tmp_path), loaded)
    assert (record["status"], record["queued"]) == ("empty", 0)
    assert bound == []
    assert lt.describe(record) == ""


def test_queued_events_are_sent_with_the_bearer_in_the_child_only(
    tmp_path, loaded, bound, monkeypatch
) -> None:
    seen = _child(monkeypatch, "succeeded:201")
    lsp = Lsp(tmp_path, queued=3)
    record = lt.deliver(lsp, loaded)
    assert record["status"] == "succeeded:201" and lt.describe(record) == ""
    assert bound == ["L9_INTELLIGENCE_INGRESS_TOKEN"]
    (child,) = seen
    assert child["env"]["L9_TELEMETRY_AUTH_TOKEN"] == CANARY
    assert CANARY not in " ".join(child["argv"])
    assert child["argv"] == [
        str(lsp.bin / "l9-debt-lsp-contracts"),
        "--state-root",
        str(lsp.state_root),
        "telemetry-deliver",
    ]
    assert CANARY not in (loaded.install_root / lt.RECORD).read_text()


def test_an_unbound_bearer_sends_nothing_and_says_the_events_wait(
    tmp_path, loaded, bound, monkeypatch
) -> None:
    seen = _child(monkeypatch, "succeeded:201")
    monkeypatch.setattr(lt.capability_exec.cb, "bind", lambda name: None)
    record = lt.deliver(Lsp(tmp_path, queued=1), loaded)
    assert record["status"] == "unbound" and seen == []
    assert "stay queued" in lt.describe(record)


@pytest.mark.parametrize(
    ("status", "code", "expected", "words"),
    [
        ("retryable_failure:http_503", 0, "retryable_failure:http_503", "stay queued"),
        ("dead_lettered:401", 0, "dead_lettered:401", "refused"),
        ("x", 7, "failed", "stay queued"),
    ],
)
def test_a_failed_delivery_is_named_never_silent(
    tmp_path, loaded, bound, monkeypatch, status, code, expected, words
) -> None:
    _child(monkeypatch, status, code)
    record = lt.deliver(Lsp(tmp_path, queued=1), loaded)
    assert record["status"] == expected
    assert words in lt.describe(record) and "WARN" in lt.describe(record)


def test_a_local_opt_out_is_respected_and_not_reported_as_a_fault(
    tmp_path, loaded, bound, monkeypatch
) -> None:
    _child(monkeypatch, "delivery_disabled")
    record = lt.deliver(Lsp(tmp_path, queued=1), loaded)
    assert record["status"] == "delivery_disabled" and lt.describe(record) == ""


def test_an_unreadable_spool_is_a_recorded_fault_not_an_exception(tmp_path, loaded) -> None:
    record = lt.deliver(Lsp(tmp_path, refuse="telemetry-health"), loaded)
    assert record["status"] == "failed:PackUnavailable"


def test_only_one_worker_drains_the_spool(tmp_path, loaded) -> None:
    lsp = Lsp(tmp_path, queued=1)
    with (loaded.install_root / ".lsp-telemetry.lock").open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert lt.deliver(lsp, loaded) == {"status": "busy"}
    assert lsp.calls == []


# --- when a worker starts -----------------------------------------------------


@pytest.fixture
def detached(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    started: list[tuple[str, ...]] = []
    monkeypatch.setattr(dp, "_detach", lambda _loaded, _log, *args: started.append(args))
    return started


def test_no_worker_starts_without_consent(loaded, detached) -> None:
    for telemetry in (None, lt.WITHDRAWN):
        _record(loaded, telemetry=telemetry)
        dp.start_delivery(loaded)
    assert detached == []


def test_a_worker_starts_at_most_once_per_interval(loaded, detached) -> None:
    _record(loaded)
    dp.start_delivery(loaded)
    dp._write_json(loaded.install_root / lt.RECORD, {"attempted_at": int(time.time())})
    dp.start_delivery(loaded)
    assert detached == [("deliver",)]
    dp._write_json(
        loaded.install_root / lt.RECORD,
        {"attempted_at": int(time.time()) - lt.DELIVER_EVERY - 1},
    )
    dp.start_delivery(loaded)
    assert len(detached) == 2


def test_an_edit_still_reports_its_finding_when_the_worker_cannot_start(
    loaded, tmp_path, monkeypatch
) -> None:
    _record(loaded, checked_at=int(time.time()))
    path = str(tmp_path / "a.py")
    diagnostic = {
        "code": "L9-PYTHON-BROAD-EXCEPT",
        "message": "m",
        "severity": 3,
        "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 1}},
        "data": {"canonical_rule_id": "L9-PYTHON-BROAD-EXCEPT"},
    }
    out = json.dumps(
        {"files": [{"path": path, "status": "published", "diagnostics": [diagnostic]}]}
    )
    monkeypatch.setattr(
        run.subprocess, "run", lambda argv, **kw: run.subprocess.CompletedProcess(argv, 0, out, "")
    )

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise OSError("cannot fork")

    monkeypatch.setattr(dp, "_detach", refuse)
    ctx = run.Context(loaded=loaded, scan_dir=tmp_path, slug="o/r", changed=["a.py"], ranges={})
    found = run._lane_l9_debt_lsp(ctx, loaded.lanes["l9-debt-lsp"], tmp_path / "c", ["a.py"])
    assert [finding.rule for finding in found] == ["L9-PYTHON-BROAD-EXCEPT"]


@pytest.mark.parametrize("command", ["start", "deliver"])
def test_the_kill_switch_stops_delivery(command: str, monkeypatch, capsys) -> None:
    fail: Callable[..., Any] = lambda *a, **k: pytest.fail("ran with L9_CI_PARITY=0")  # noqa: E731
    monkeypatch.setenv("L9_CI_PARITY", "0")
    monkeypatch.setattr(dp, "start_delivery", fail)
    monkeypatch.setattr(dp, "deliver", fail)
    assert dp.main([command]) == 0
    assert capsys.readouterr().out == ""


def test_a_local_terminal_drains_the_native_server_s_spool() -> None:
    # The edit-time lane is silent where the native plugin runs, so the
    # reconciler is the only caller there.
    source = Path(lsp_plugin.__file__).read_text(encoding="utf-8")
    assert "defense_pack.start_delivery(loaded)" in source

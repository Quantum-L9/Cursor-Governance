"""Producer readers: each source is consumed through its owner's interface, and an
unavailable, unauthorized or unverifiable source is never shown as healthy or zero."""

from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ops.autonomy import cto_state_backend as backend
from ops.command_center import derive_progressive, receipts_source

AT = "2026-12-16T12:00:00Z"


def by_id(observations: list[dict[str, Any]], metric: str) -> dict[str, Any]:
    return next(o for o in observations if o["metric_id"] == metric)


# --- State (through Gate only) ------------------------------------------------------------


class FakeStore:
    def __init__(self, records: dict[str, Any], broken: set[str] = frozenset()) -> None:
        self.records, self.broken, self.calls = records, broken, []

    def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
        self.calls.append((scope, object_id))
        campaign = scope.rsplit("/", 1)[-1]
        if campaign in self.broken:
            raise backend.StateUnavailable(f"state.get {scope}: FORBIDDEN")
        return self.records.get(campaign)


def choice(store: Any, name: str = "state", skipped: list | None = None) -> Any:
    return lambda: backend.BackendChoice(name, skipped or [], store)


def test_state_switch_off_is_not_configured_never_healthy() -> None:
    source = receipts_source.state_runtime(
        AT, ["c1"], choice(None, "local", [("state", "off (L9_CTO_STATE_BACKEND not set)")])
    )
    assert source["state"] == "unavailable" and source["availability"] == "not_configured"
    tile = by_id(derive_progressive.infrastructure(AT, local={"state": source}), "infra.state")
    assert tile["state"] == "unavailable" and tile["value"] is None
    assert "L9_CTO_STATE_BACKEND" in tile["reason"]


def test_state_unreachable_is_distinct_from_not_configured() -> None:
    source = receipts_source.state_runtime(
        AT, ["c1"], choice(None, backend.UNAVAILABLE, [("state", "unavailable: Gate client")])
    )
    assert source["availability"] == "unavailable"


def test_state_reads_only_campaign_records_through_the_port() -> None:
    store = FakeStore({"c1": {"state_ref": {"revision": 4, "state_digest": "sha256:ab"}}})
    source = receipts_source.state_runtime(AT, ["c1", "c2"], choice(store))
    # C6: the campaign aggregate and the master ledger record, each through state.get only.
    assert store.calls == [
        ("l9.cto.campaign/c1", "campaign"),
        ("l9.cto.campaign/c1", "ledger"),
        ("l9.cto.campaign/c2", "campaign"),
        ("l9.cto.campaign/c2", "ledger"),
    ]
    assert source["state"] == "available"
    assert source["items"] == [
        {
            "campaign": "c1",
            "present": True,
            "revision": 4,
            "state_digest": "sha256:ab",
            "ledger": {"present": False},
        },
        {
            "campaign": "c2",
            "present": False,
            "revision": None,
            "state_digest": None,
            "ledger": {"present": False},
        },
    ]
    tile = by_id(derive_progressive.infrastructure(AT, local={"state": source}), "infra.state")
    assert tile["state"] == "available" and tile["value"] == 1


class LedgerStore:
    """A campaign with a master ledger record (C6): counts only reach the Command Center."""

    def read(self, scope: str, object_id: str) -> dict[str, Any] | None:
        if object_id == "campaign":
            return {"state_ref": {"revision": 2, "state_digest": "sha256:cd"}}
        items = [
            {"id": "L-1", "state": "done", "authorization": {"status": "approved"}},
            {"id": "L-2", "state": "recorded", "authorization": {"status": "requested"}},
            {
                "id": "L-3",
                "state": "dispatched",
                "authorization": {"status": "approved"},
                "dispatches": [{"send": "M-1", "attempted_at_utc": "t", "sent_at_utc": None}],
                "request": "secret request text",
            },
        ]
        return {
            "state_ref": {"revision": 9},
            "payload": {"kind": "cto.ledger", "ledger": {"items": items}, "items": {}},
        }


def test_the_ledger_summary_is_counts_only() -> None:
    source = receipts_source.state_runtime(AT, ["c1"], choice(LedgerStore()))
    assert source["items"][0]["ledger"] == {
        "present": True,
        "revision": 9,
        "items": 3,
        "open": 2,
        "awaiting_approval": 1,
        "unconfirmed_dispatches": 1,
    }
    assert "secret request text" not in json.dumps(source)


def test_state_refused_reads_are_partial_or_unreachable() -> None:
    partial = receipts_source.state_runtime(
        AT, ["ok", "bad"], choice(FakeStore({"ok": {"state_ref": {}}}, {"bad"}))
    )
    assert partial["state"] == "partial" and "bad" in partial["reason"]
    none = receipts_source.state_runtime(AT, ["bad"], choice(FakeStore({}, {"bad"})))
    assert none["state"] == "unavailable"
    assert none["availability"] == "unauthorized_or_unreachable"


# --- l9-deploy and CI Debt Intelligence ---------------------------------------------------


def test_deployments_unavailable_without_a_receipts_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_DEPLOY_RECEIPTS_ROOT", raising=False)
    source = receipts_source.deployment_receipts(AT)
    tile = by_id(
        derive_progressive.infrastructure(AT, local={"deployments": source}), "infra.deployments"
    )
    assert tile["state"] == "unavailable" and tile["value"] is None


def test_deployment_receipts_are_copied_verbatim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = {
        "schema": "l9.deployment-receipt/v1",
        "receipt_id": "r1",
        "project_id": "cursor-governance",
        "environment": "production",
        "status": "failed",
        "completed_at": "2026-12-16T10:00:00Z",
        "source_commit_sha": "a" * 40,
        "image_ref": "ghcr.io/x@sha256:1",
        "receipt_digest": "sha256:2",
        "unknowns": [],
    }
    (tmp_path / "latest").mkdir()
    (tmp_path / "latest" / "deployment.json").write_text(json.dumps(receipt))
    (tmp_path / "other.json").write_text(json.dumps({"schema": "something-else"}))
    (tmp_path / "empty").mkdir()
    monkeypatch.setenv("L9_DEPLOY_RECEIPTS_ROOT", str(tmp_path))
    source = receipts_source.deployment_receipts(AT)
    assert [i["status"] for i in source["items"]] == ["failed"]
    tile = by_id(
        derive_progressive.infrastructure(AT, local={"deployments": source}), "infra.deployments"
    )
    assert tile["detail"]["by_status"] == {"failed": 1}
    monkeypatch.setenv("L9_DEPLOY_RECEIPTS_ROOT", str(tmp_path / "empty"))
    assert receipts_source.deployment_receipts(AT)["state"] == "unavailable"


def test_debt_intelligence_reads_the_channel_index_or_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("L9_INTELLIGENCE_ROOT", raising=False)
    assert receipts_source.debt_intelligence(AT)["state"] == "unavailable"
    index = {
        "schema_version": "l9.defense-channel-index/v1",
        "channel": "stable",
        "active": {"pack_id": "p1", "pack_version": "1.2.0", "archive_sha256": "ab"},
        "previous": None,
        "history": [{}],
    }
    (tmp_path / "channel.json").write_text(json.dumps(index))
    monkeypatch.setenv("L9_INTELLIGENCE_ROOT", str(tmp_path))
    source = receipts_source.debt_intelligence(AT)
    assert source["items"][0]["active_pack_version"] == "1.2.0"
    tile = by_id(
        derive_progressive.ci_producers({"debt_intelligence": source}, AT), "ci.debt_intelligence"
    )
    assert tile["state"] == "available" and tile["value"] == 1


# --- CI Core ------------------------------------------------------------------------------


def _archive(receipt: dict[str, Any] | None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        if receipt is not None:
            archive.writestr(receipts_source.ANALYZE_RECEIPT_FILE, json.dumps(receipt))
    return buffer.getvalue()


def _artifact(ident: int, **extra: Any) -> dict[str, Any]:
    return {
        "id": ident,
        "name": f"l9-core-analyze-receipt-{ident}-1-org-semgrep",
        "created_at": AT,
        "expired": False,
        "size_in_bytes": 100,
        "workflow_run": {"id": ident, "head_sha": "a" * 40, "head_branch": "main"},
        **extra,
    }


def test_analyze_receipts_copy_core_verdicts_and_never_guess() -> None:
    listings = {
        "repos/o/a/actions/artifacts?per_page=100": {
            "artifacts": [
                _artifact(1),
                _artifact(2),
                _artifact(3, expired=True),
                {"id": 9, "name": "unrelated"},
            ]
        },
        "repos/o/none/actions/artifacts?per_page=100": {"artifacts": []},
    }
    archives = {
        "repos/o/a/actions/artifacts/1/zip": _archive(
            {
                "schema": "l9.core-analyze-receipt/v4",
                "mode": "required",
                "core_sha": "c" * 40,
                "tested_revision": "d" * 40,
                "verdict": {"result": "fail", "failure_kind": "tests"},
                "errors": ["x"],
            }
        ),
        "repos/o/a/actions/artifacts/2/zip": b"not a zip",
    }
    source = receipts_source.analyze_receipts(
        AT, ["o/a", "o/none", "o/denied"], listings.get, archives.get
    )
    assert source["state"] == "partial" and "o/denied" in source["reason"]
    assert source["repositories_without_receipt"] == ["o/none"]
    assert [i["receipt"] for i in source["items"]] == ["read", "not readable", "expired"]
    assert source["items"][0]["result"] == "fail"
    tile = by_id(
        derive_progressive.ci_producers({"analyze_receipts": source}, AT), "ci.analyze_receipts"
    )
    assert tile["state"] == "partial" and tile["value"] == 1
    assert len(tile["detail"]["not_read"]) == 2


def test_analyze_receipts_unreadable_everywhere_is_unavailable_not_zero() -> None:
    source = receipts_source.analyze_receipts(AT, ["o/a"], lambda _p: None, lambda _p: None)
    tile = by_id(
        derive_progressive.ci_producers({"analyze_receipts": source}, AT), "ci.analyze_receipts"
    )
    assert tile["state"] == "unavailable" and tile["value"] is None


def test_oversized_receipt_archive_is_not_downloaded() -> None:
    called: list[str] = []
    listing = {
        "artifacts": [_artifact(1, size_in_bytes=receipts_source.MAX_RECEIPT_ARCHIVE_BYTES + 1)]
    }
    source = receipts_source.analyze_receipts(
        AT, ["o/a"], lambda _p: listing, lambda p: called.append(p)
    )
    assert called == [] and source["items"][0]["receipt"].startswith("not read (archive")


def test_core_bindings_are_declared_values_only() -> None:
    doc = (
        "schema: l9.bindings/v1\nbindings:\n"
        "  - {id: core, producer: Quantum-L9/l9-ci-core, channel: v2, auto_merge: false}\n"
    )
    body = {"content": base64.b64encode(doc.encode()).decode()}
    source = receipts_source.core_bindings(
        AT, ["o/a", "o/b"], lambda p: body if "o/a" in p else None
    )
    assert source["items"][0]["producer"] == "Quantum-L9/l9-ci-core"
    assert source["no_declaration_read"] == ["o/b"]
    assert receipts_source.core_bindings(AT, ["o/b"], lambda _p: None)["state"] == "unavailable"


# --- Conformance and Foundation -----------------------------------------------------------


def test_conformance_verifier_decides_and_absence_is_not_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def verifier(receipt: dict[str, Any]) -> None:
        if not receipt.get("ok"):
            raise ValueError("receipt_digest mismatch")

    assert receipts_source._verify_conformance(tmp_path, {"ok": True}, verifier) == "verified"
    assert receipts_source._verify_conformance(tmp_path, {}, verifier).startswith(
        "invalid (ValueError"
    )
    monkeypatch.setattr(receipts_source, "_conformance_verifier", lambda _root: None)
    assert receipts_source._verify_conformance(tmp_path, {"ok": True}).startswith("not verified")


def test_consumer_bindings_report_the_bound_foundation_revisions() -> None:
    source = receipts_source.consumer_bindings(AT)
    assert source["state"] == "available"
    row = next(i for i in source["items"] if i["domain"] == "coding_agent_execution")
    assert row["authority_repository"] == "Quantum-L9/.github"
    assert len(row["authority_revision"]) == 40
    tile = by_id(
        derive_progressive.semantics({"consumer_bindings": source}, AT),
        "semantics.consumer_bindings",
    )
    assert tile["state"] == "available" and tile["value"] >= 1


def test_registry_reads_and_producer_reads_stay_get_only() -> None:
    source = (
        Path(receipts_source.__file__).read_text() + Path(derive_progressive.__file__).read_text()
    )
    for verb in ('"POST"', '"PUT"', '"PATCH"', '"DELETE"', ".send("):
        assert verb not in source
    assert SimpleNamespace  # imported for fixtures above

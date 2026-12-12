"""MEM-ON (CANONICAL_LAW MEMORY_ON_V1): SessionStart reads are bounded; receipts name the store.

- Cursor sessionStart hydrates through ``cursor-session-start`` within that
  envelope's read bound and injects the sections as resume context.
- The hydrate document names the hydrate call's transport and canonical receipt
  id, and the plan-prefetch receipt carries the hosted receipt id (item 8).
- The automatic memory switches are ON through configuration: the governed
  Claude settings env sets each to ``1``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ops.memory.hook_envelope import envelope_for  # noqa: E402

ORCHESTRATOR = ROOT / "ops" / "hooks" / "session_start_memory_orchestrator.sh"
TEMPLATE = ROOT / "environment" / "agents" / "adapters" / "claude-code" / "settings.template.json"
PROJECT_SETTINGS = ROOT / ".claude" / "settings.json"
HOSTED_ID = "11111111-1111-1111-1111-111111111111"
MEMORY_SWITCHES = (
    "L9_MEMORY_SESSION_END_WRITES",
    "L9_MEMORY_PR_PUBLISH_WRITES",
    "L9_PLAN_MEMORY_PREFETCH",
    "L9_MEMORY_PE_INGEST_WRITES",
)


def test_cursor_session_start_hydrates_within_its_read_bound() -> None:
    text = ORCHESTRATOR.read_text(encoding="utf-8")
    assert "canonical_hydrate(" in text
    assert 'surface="cursor-session-start"' in text
    envelope = envelope_for("cursor-session-start")
    assert f"token_budget={envelope.max_token_budget}" in text.replace(" ", "")
    assert f"max_records={envelope.max_read_records}" in text.replace(" ", "")
    assert "### memory resume" in text


def test_governed_claude_settings_turn_every_memory_switch_on() -> None:
    for path in (TEMPLATE, PROJECT_SETTINGS):
        env = json.loads(path.read_text(encoding="utf-8"))["env"]
        for switch in MEMORY_SWITCHES:
            assert env.get(switch) == "1", (path.name, switch)
        # Unchanged by MEMORY_ON_V1: native host memory stays off, write gates stay off.
        assert env.get("CLAUDE_CODE_DISABLE_AUTO_MEMORY") == "1", path.name
        assert "L9_MEMORY_WRITE_GATES" not in env, path.name


def _hydration(receipts: tuple[dict[str, Any], ...]) -> Any:
    from ops.memory.hydration import CanonicalHydration

    return CanonicalHydration(
        status="OK",
        namespace_context=SimpleNamespace(as_dict=lambda: {}),  # type: ignore[arg-type]
        requested_namespaces=("cursor-governance",),
        repository_state_digest=None,
        task_signature=None,
        integration_receipts=receipts,
    )


def test_hydrate_document_names_the_hydrate_transport_and_receipt() -> None:
    doc = _hydration(
        (
            {"operation": "health", "transport": "cli", "canonical_receipt_id": "h"},
            {"operation": "hydrate", "transport": "hosted-mcp", "canonical_receipt_id": HOSTED_ID},
            {"operation": "search", "transport": "hosted-mcp", "canonical_receipt_id": "s"},
        )
    ).as_dict()
    assert doc["hydrate_transport"] == "hosted-mcp"
    assert doc["hydrate_receipt_id"] == HOSTED_ID
    assert _hydration(()).as_dict()["hydrate_receipt_id"] is None


def _plan_prefetch(tmp_path: Path, hydrate_doc: dict[str, Any]) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT / "ops" / "hooks"))
    import plan_memory_prefetch as hook

    def fake_run(argv: list[str], *, cwd: Path, timeout: float = 0.0) -> SimpleNamespace:
        if "hydrate" in argv:
            return SimpleNamespace(returncode=0, stdout=json.dumps(hydrate_doc), stderr="")
        return SimpleNamespace(returncode=0, stdout=json.dumps({"receipt": {}}), stderr="")

    return hook.prefetch(
        workspace=tmp_path,
        gov_root=tmp_path,
        task="plan the memory lane",
        skills=["l9-plan-simple"],
        runner=fake_run,
    )


def test_plan_prefetch_receipt_carries_the_hosted_receipt_id(tmp_path: Path) -> None:
    body = _plan_prefetch(
        tmp_path,
        {
            "status": "OK",
            "ok": True,
            "hydrate_transport": "hosted-mcp",
            "hydrate_receipt_id": HOSTED_ID,
        },
    )
    assert body["hydrate"]["transport"] == "hosted-mcp"
    assert body["hydrate"]["hosted_receipt_id"] == HOSTED_ID
    saved = json.loads((tmp_path / ".l9" / "memory" / "plan-prefetch.json").read_text())
    assert saved["hydrate"]["hosted_receipt_id"] == HOSTED_ID


def test_plan_prefetch_receipt_has_no_hosted_id_off_the_hosted_carrier(tmp_path: Path) -> None:
    body = _plan_prefetch(
        tmp_path,
        {"status": "OK", "ok": True, "hydrate_transport": "cli", "hydrate_receipt_id": "x"},
    )
    assert body["hydrate"]["transport"] == "cli"
    assert body["hydrate"]["hosted_receipt_id"] is None

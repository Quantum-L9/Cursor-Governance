"""How many M2M tokens the hosted hook carrier asks the issuer for.

The ``l9-memory-hooks`` client-credentials grant is metered per calendar month
(the tenant's M2M quota); exhausting it parks every hook record in the relay
outbox. CANONICAL_LAW §8.12 item 3 keeps the token in-process only, so
issuance is bounded by *when a process asks*, not by sharing a token across
processes. These tests count token requests against a fake issuer: no
network, no real credential.

What is proved:

- a turn with nothing to send asks for no token and binds no credential;
- one process carrying many records asks once;
- a refused token request is not repeated inside the same process (an
  exhausted quota does not clear within a hook's lifetime);
- a transport failure parks every record; nothing is lost.
"""

from __future__ import annotations

import importlib.util
import json
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from ops.memory import hosted_hook_transport as hht
from ops.memory import relay
from ops.memory.hook_carrier import HOOK_CLIENT_ID, HOOK_CLIENT_SECRET

ROOT = Path(__file__).resolve().parents[3]
NS = "cursor-governance"
REPO = "Quantum-L9/Cursor-Governance"
RESOURCE = "https://memory.example.test/mcp"
ISSUER = "https://issuer.example.test/"
TOKEN_ENDPOINT = "https://issuer.example.test/oauth/token"
ACCESS_TOKEN = "tok-SHOULD-NEVER-APPEAR-ANYWHERE"
CLIENT_SECRET_VALUE = "csec-SHOULD-NEVER-APPEAR-ANYWHERE"
ONBOARDING = {
    "issuer": {"domain": "issuer.example.test", "issuer_url": ISSUER},
    "resource": {"identifier": RESOURCE},
}
QUOTA = {
    "error": "invalid_request",
    "error_description": "M2M quota has been fully utilized for this calendar month",
}


def _credential(name: str) -> str | None:
    return {HOOK_CLIENT_ID: "cid-hook", HOOK_CLIENT_SECRET: CLIENT_SECRET_VALUE}.get(name)


class Issuer:
    """A fake Auth0 issuer and Memory MCP endpoint that count token grants."""

    def __init__(self) -> None:
        self.token_requests = 0
        self.token_status = 200
        self.mcp_status = 200
        self.tool_calls = 0

    def __call__(
        self, method: str, url: str, headers: Mapping[str, str], body: bytes | None, timeout: float
    ) -> hht.HttpReply:
        if url == f"{ISSUER}.well-known/openid-configuration":
            return self._json(200, {"issuer": ISSUER, "token_endpoint": TOKEN_ENDPOINT})
        if url == TOKEN_ENDPOINT:
            self.token_requests += 1
            if self.token_status != 200:
                return self._json(self.token_status, QUOTA)
            return self._json(200, {"access_token": ACCESS_TOKEN, "expires_in": 86400})
        if url == RESOURCE:
            message = json.loads((body or b"{}").decode("utf-8"))
            if message.get("method") == "initialize":
                return self._json(
                    200,
                    {"jsonrpc": "2.0", "id": message["id"], "result": {}},
                    {"mcp-session-id": "s-1"},
                )
            if message.get("method") == "notifications/initialized":
                return hht.HttpReply(202, {}, b"")
            self.tool_calls += 1
            if self.mcp_status != 200:
                return self._json(self.mcp_status, {})
            receipt: dict[str, Any] = {
                "receipt_id": str(uuid.uuid4()),
                "status": "admitted",
                "namespace": NS,
                "record_id": "r",
            }
            if message["params"]["name"] == "memory.close":
                receipt.update(status="complete", write_receipt_id=str(uuid.uuid4()))
            return self._json(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": message["id"],
                    "result": {"structuredContent": receipt, "isError": False},
                },
            )
        return hht.HttpReply(404, {}, b"")

    @staticmethod
    def _json(status: int, payload: Any, headers: dict[str, str] | None = None) -> hht.HttpReply:
        return hht.HttpReply(
            status,
            {"content-type": "application/json", **(headers or {})},
            json.dumps(payload).encode("utf-8"),
        )


@pytest.fixture(autouse=True)
def _fresh_caches() -> None:
    hht.reset_caches()
    yield
    hht.reset_caches()


@pytest.fixture(autouse=True)
def _resolved_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    """These workspaces are bare temp dirs with no origin remote, so pin the repository the
    client would resolve from a real checkout (Memory ADR-111 requires provenance.repository)."""
    from ops.memory import control_plane_client as cpc  # noqa: PLC0415

    monkeypatch.setattr(cpc, "_repository_of", lambda _workspace, explicit=None: explicit or REPO)


@pytest.fixture(autouse=True)
def _publish_path_writes_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """Setup only (MEM-G12, CTO answer MEM-Q13): keep the switch-on behaviour.

    The Stop-hook hosted relay flush is default off since MEM16 (CANONICAL_LAW
    §8.18). These tests verify its token budget when it runs, so they set
    ``L9_MEMORY_PR_PUBLISH_WRITES=1``.
    """
    monkeypatch.setenv("L9_MEMORY_PR_PUBLISH_WRITES", "1")


@pytest.fixture
def issuer() -> Issuer:
    return Issuer()


def _transport(issuer: Issuer) -> hht.HostedHookTransport:
    return hht.HostedHookTransport(http=issuer, onboarding=ONBOARDING, credential=_credential)


def _repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / ".git").mkdir(exist_ok=True)
    return path


def _owe(root: Path, content: str) -> str:
    entry = relay.enqueue(
        root,
        surface="claude-governance-handoff",
        operation="write",
        arguments={"namespace": NS, "repository": REPO, "content": content},
    )
    return str(entry["id"])


def _stop_hook() -> Any:
    path = ROOT / "environment/agents/adapters/claude-code/hooks/memory_writeback.py"
    spec = importlib.util.spec_from_file_location("memory_writeback_under_test", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


# --- nothing to send, nothing asked -------------------------------------------


def test_a_constructed_transport_asks_for_nothing(issuer: Issuer) -> None:
    _transport(issuer)
    assert issuer.token_requests == 0


def test_draining_an_empty_outbox_asks_for_no_token(issuer: Issuer, tmp_path: Path) -> None:
    report = hht.drain(_repo(tmp_path), transport=_transport(issuer))
    assert report == {"acked": [], "rejected": [], "remaining": 0, "stopped": None}
    assert issuer.token_requests == 0


def test_stop_turns_with_an_empty_outbox_never_resolve_a_carrier(
    issuer: Issuer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """N ordinary turns: zero token requests, and the credential is never bound."""
    hook = _stop_hook()
    root = _repo(tmp_path / "repo")
    resolved: list[str] = []
    monkeypatch.setattr(hook, "_relay_roots", lambda _ws: [root])
    monkeypatch.setattr(hook, "_hosted_carrier_active", lambda: resolved.append("x") or True)
    monkeypatch.setattr(hook, "_hosted_transport", lambda: _transport(issuer))
    for _turn in range(10):
        hook._relay_gate(root)
    assert resolved == []
    assert issuer.token_requests == 0


# --- one process, one token ---------------------------------------------------


def test_one_process_carrying_many_records_asks_once(issuer: Issuer, tmp_path: Path) -> None:
    root = _repo(tmp_path)
    owed = [_owe(root, f"record {n}") for n in range(5)]
    report = hht.drain(root, transport=_transport(issuer))
    assert report["acked"] == owed
    assert issuer.token_requests == 1


def test_separate_transports_in_one_process_share_the_token(issuer: Issuer, tmp_path: Path) -> None:
    """A hook builds one transport per client; the in-process cache still holds."""
    first, second = _repo(tmp_path / "a"), _repo(tmp_path / "b")
    _owe(first, "one")
    _owe(second, "two")
    hht.drain(first, transport=_transport(issuer))
    hht.drain(second, transport=_transport(issuer))
    assert issuer.token_requests == 1


# --- a refusal is asked once per process --------------------------------------


def test_a_refused_token_request_is_not_repeated_in_the_process(
    issuer: Issuer, tmp_path: Path
) -> None:
    issuer.token_status = 400
    roots = [_repo(tmp_path / name) for name in ("a", "b", "c")]
    for root in roots:
        _owe(root, f"record for {root.name}")
    reasons = [hht.drain(root, transport=_transport(issuer))["stopped"] for root in roots]
    assert issuer.token_requests == 1
    assert all(reason and "HTTP 400 (invalid_request)" in reason for reason in reasons)
    assert issuer.tool_calls == 0


def test_a_refusal_is_forgotten_with_the_process(issuer: Issuer, tmp_path: Path) -> None:
    """The memo is in-process only: a new process (reset caches) asks again."""
    root = _repo(tmp_path)
    _owe(root, "record")
    issuer.token_status = 400
    hht.drain(root, transport=_transport(issuer))
    hht.reset_caches()
    issuer.token_status = 200
    report = hht.drain(root, transport=_transport(issuer))
    assert issuer.token_requests == 2
    assert report["remaining"] == 0


# --- failure parks, never loses -------------------------------------------------


def test_a_transport_failure_leaves_every_record_owed(issuer: Issuer, tmp_path: Path) -> None:
    root = _repo(tmp_path)
    owed = [_owe(root, f"record {n}") for n in range(3)]
    issuer.mcp_status = 503
    report = hht.drain(root, transport=_transport(issuer))
    assert report["acked"] == [] and report["rejected"] == []
    assert [entry["id"] for entry in relay.pending(root)] == owed
    assert issuer.token_requests == 1


def test_a_quota_refusal_leaves_every_record_owed(issuer: Issuer, tmp_path: Path) -> None:
    root = _repo(tmp_path)
    owed = [_owe(root, f"record {n}") for n in range(3)]
    issuer.token_status = 400
    hht.drain(root, transport=_transport(issuer))
    assert [entry["id"] for entry in relay.pending(root)] == owed


def test_no_token_or_secret_reaches_the_outbox_or_a_reason(issuer: Issuer, tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _owe(root, "record")
    issuer.mcp_status = 503
    report = hht.drain(root, transport=_transport(issuer))
    text = json.dumps(report) + "".join(
        p.read_text(encoding="utf-8") for p in root.rglob("*") if p.is_file()
    )
    assert ACCESS_TOKEN not in text and CLIENT_SECRET_VALUE not in text


# --- bounded batching (CTO HOOK-TOKEN option 1) --------------------------------
#
# A surface that cannot close (claude-governance-handoff,
# pe-sgd-ingest) queues its hosted record; the closing surface's close flushes
# the queue through the token it already holds. Each "turn" below is a separate
# hook process, simulated by forgetting the in-process caches.


def _client(bound: Any, fake_cli: Any, issuer: Issuer, surface: str) -> Any:
    from ops.memory.control_plane_client import MemoryControlPlaneClient

    return MemoryControlPlaneClient(
        bound,
        runner=fake_cli.run,
        session_id="sess-1",
        surface=surface,
        hosted_transport=_transport(issuer),
    )


def _publish(client: Any, root: Path, turn: int) -> Any:
    return client.write(
        f"Published PR #{turn}.",
        workspace=str(root),
        namespace=NS,
        memory_class="observation",
        tags=("session_continuation",),
        idempotency_key=f"publish-{turn}",
        source_id=f"pr:{turn}",
    )


def _close(client: Any, root: Path) -> Any:
    return client.close(
        workspace=str(root), namespace=NS, summary="closed", idempotency_key="close:1"
    )


@pytest.fixture
def hosted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_MEMORY_HOOK_CARRIER", "hosted")


@pytest.mark.usefixtures("hosted")
def test_records_spread_over_turns_cost_one_token_at_the_close(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    from ops.memory.control_plane_client import OutcomeStatus

    root = _repo(tmp_path / "repo")
    turns = 6
    for turn in range(turns):
        hht.reset_caches()  # a new hook process per turn
        outcome = _publish(
            _client(bound, fake_cli, issuer, "claude-governance-handoff"), root, turn
        )
        assert outcome.status is OutcomeStatus.RELAYED, outcome.error
    assert issuer.token_requests == 0
    assert len(relay.pending(root)) == turns

    hht.reset_caches()
    closed = _close(_client(bound, fake_cli, issuer, "claude-session-end"), root)
    assert closed.status is OutcomeStatus.OK, closed.error
    assert issuer.token_requests == 1
    assert relay.pending(root) == []
    assert issuer.tool_calls == turns + 1


@pytest.mark.usefixtures("hosted")
def test_a_batched_record_is_queued_with_its_reason_and_carrier(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    root = _repo(tmp_path)
    _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, 1)
    (entry,) = relay.pending(root)
    assert entry["carrier"] == "hosted"
    assert entry["reason"] == hht.BATCH_REASON
    assert entry["tool"] == "memory.write_agent"
    assert "carrier:hosted" in entry["arguments"]["tags"]
    # The server stamps the hook surface (l9-graphite-memory 3.2.0); the client sends none.
    assert not any(t.startswith("hook-surface:") for t in entry["arguments"]["tags"])


@pytest.mark.usefixtures("hosted")
def test_a_closing_surface_still_sends_at_once(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    from ops.memory.control_plane_client import OutcomeStatus

    root = _repo(tmp_path)
    closed = _close(_client(bound, fake_cli, issuer, "claude-session-end"), root)
    assert closed.status is OutcomeStatus.OK, closed.error
    assert issuer.tool_calls == 1 and issuer.token_requests == 1


@pytest.mark.usefixtures("hosted")
def test_a_failed_close_flush_parks_every_record(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    from ops.memory.control_plane_client import OutcomeStatus

    root = _repo(tmp_path)
    for turn in range(3):
        _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, turn)
    queued = [entry["id"] for entry in relay.pending(root)]
    issuer.mcp_status = 503
    closed = _close(_client(bound, fake_cli, issuer, "claude-session-end"), root)
    assert closed.status is OutcomeStatus.RELAYED
    owed = [entry["id"] for entry in relay.pending(root)]
    assert set(queued) <= set(owed) and len(owed) == 4  # the close itself is parked too
    assert issuer.token_requests == 1


def _entry(age_s: float, now: Any) -> dict[str, Any]:
    from datetime import timedelta

    return {"id": f"e{age_s}", "created_at": (now - timedelta(seconds=age_s)).isoformat()}


def test_flush_is_due_on_age_or_count_and_never_twice_per_window() -> None:
    from datetime import UTC, datetime, timedelta

    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    young = [_entry(60, now)]
    assert hht.flush_due([], None, now) is None
    assert hht.flush_due(young, None, now) is None
    assert hht.flush_due([_entry(hht.FLUSH_AGE_S, now)], None, now)
    assert hht.flush_due([_entry(1, now)] * hht.FLUSH_RECORDS, None, now)
    recent = (now - timedelta(seconds=hht.FLUSH_AGE_S - 1)).isoformat()
    assert hht.flush_due([_entry(9999, now)] * hht.FLUSH_RECORDS, recent, now) is None
    stale = (now - timedelta(seconds=hht.FLUSH_AGE_S)).isoformat()
    assert hht.flush_due([_entry(9999, now)], stale, now)
    assert hht.flush_due([{"id": "x", "created_at": "garbage"}], "garbage", now)


def test_claim_flush_grants_one_process_per_window(tmp_path: Path) -> None:
    from datetime import UTC, datetime, timedelta

    root = _repo(tmp_path)
    _owe(root, "old record")
    now = datetime.now(UTC) + timedelta(seconds=hht.FLUSH_AGE_S + 1)
    assert hht.claim_flush(root, now=now)
    assert hht.claim_flush(root, now=now + timedelta(seconds=1)) is None
    later = now + timedelta(seconds=hht.FLUSH_AGE_S)
    assert hht.claim_flush(root, now=later)
    state = json.loads((root / ".l9/memory" / hht.FLUSH_STATE_NAME).read_text(encoding="utf-8"))
    assert set(state) == {"attempted_at"}


def test_a_stuck_record_costs_at_most_one_token_per_window(
    issuer: Issuer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ordinary Stops while a record keeps failing: one attempt per window, not per turn."""
    hook = _stop_hook()
    root = _repo(tmp_path / "repo")
    _owe(root, "record the service keeps failing")
    old = json.loads((root / ".l9/memory/relay/outbox.jsonl").read_text().splitlines()[0])
    assert old["created_at"]
    issuer.mcp_status = 503
    monkeypatch.setattr(hook, "_relay_roots", lambda _ws: [root])
    monkeypatch.setattr(hook, "_hosted_carrier_active", lambda: True)
    monkeypatch.setattr(hook, "_hosted_transport", lambda: _transport(issuer))
    monkeypatch.setattr(hht, "FLUSH_AGE_S", 0.0)  # the record is already "old"
    hook._relay_gate(root)
    monkeypatch.setattr(hht, "FLUSH_AGE_S", 3600.0)  # the next turns fall in the window
    for _turn in range(10):
        hht.reset_caches()  # each Stop is its own process
        hook._relay_gate(root)
    assert issuer.token_requests == 1
    assert len(relay.pending(root)) == 1


def test_an_ordinary_stop_does_not_flush_a_young_batch(
    issuer: Issuer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hook = _stop_hook()
    root = _repo(tmp_path / "repo")
    _owe(root, "young record")
    monkeypatch.setattr(hook, "_relay_roots", lambda _ws: [root])
    monkeypatch.setattr(hook, "_hosted_carrier_active", lambda: True)
    monkeypatch.setattr(hook, "_hosted_transport", lambda: _transport(issuer))
    for _turn in range(5):
        hook._relay_gate(root)
    assert issuer.token_requests == 0
    hook._flush_at_close(root)
    assert issuer.token_requests == 1
    assert relay.pending(root) == []


# --- each flush trigger, counted (D7) ------------------------------------------


def _age_outbox(root: Path, seconds: float) -> None:
    """Back-date every queued record, as if it had waited ``seconds``."""
    from datetime import UTC, datetime, timedelta

    outbox = root / ".l9/memory/relay/outbox.jsonl"
    stamp = (datetime.now(UTC) - timedelta(seconds=seconds)).isoformat()
    rows = [json.loads(line) for line in outbox.read_text(encoding="utf-8").splitlines() if line]
    outbox.write_text(
        "".join(json.dumps({**row, "created_at": stamp}) + "\n" for row in rows), encoding="utf-8"
    )


@pytest.mark.usefixtures("hosted")
def test_trigger_age_flushes_once_the_oldest_record_is_15_minutes_old(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    root = _repo(tmp_path)
    _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, 1)
    assert issuer.token_requests == 0
    _age_outbox(root, hht.FLUSH_AGE_S + 1)
    hht.reset_caches()  # the next hook process
    _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, 2)
    assert issuer.token_requests == 1
    assert relay.pending(root) == []


@pytest.mark.usefixtures("hosted")
def test_trigger_count_flushes_at_20_records_and_stays_bounded(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    root = _repo(tmp_path)
    peak = 0
    for turn in range(45):
        hht.reset_caches()  # one hook process per record
        _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, turn)
        peak = max(peak, len(relay.pending(root)))
    assert issuer.token_requests == 2  # at the 20th and the 40th record
    assert peak == hht.FLUSH_RECORDS - 1
    assert len(relay.pending(root)) == 5


@pytest.mark.usefixtures("hosted")
def test_trigger_close_flushes_with_the_close_token(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    from ops.memory.control_plane_client import OutcomeStatus

    root = _repo(tmp_path)
    for turn in range(3):
        hht.reset_caches()
        _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, turn)
    hht.reset_caches()
    closed = _close(_client(bound, fake_cli, issuer, "claude-session-end"), root)
    assert closed.status is OutcomeStatus.OK, closed.error
    assert issuer.token_requests == 1
    assert relay.pending(root) == []


@pytest.mark.usefixtures("hosted")
def test_a_reclaimed_container_risks_at_most_one_window(
    bound: Any, fake_cli: Any, issuer: Issuer, tmp_path: Path
) -> None:
    """Records written before the container vanishes: everything older than one
    window (15 min or 20 records) has reached the store; only the window is lost."""
    from datetime import UTC, datetime

    root = _repo(tmp_path)
    for turn in range(23):
        hht.reset_caches()
        _publish(_client(bound, fake_cli, issuer, "claude-governance-handoff"), root, turn)
        if turn == 10:
            _age_outbox(root, hht.FLUSH_AGE_S + 1)  # a quiet quarter of an hour
    at_risk = relay.pending(root)
    stored = issuer.tool_calls
    # The container is reclaimed here: the outbox goes with it, no close runs.
    assert stored + len(at_risk) == 23
    assert len(at_risk) < hht.FLUSH_RECORDS
    now = datetime.now(UTC)
    assert all(
        (now - datetime.fromisoformat(entry["created_at"])).total_seconds() < hht.FLUSH_AGE_S
        for entry in at_risk
    )
    assert len(at_risk) == 11  # turns 12..22; turns 0..11 went in the age flush
    assert issuer.token_requests == 1

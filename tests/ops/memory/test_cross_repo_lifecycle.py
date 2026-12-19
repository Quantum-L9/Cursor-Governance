"""Exact-head cross-repo lifecycle proof (plan §35), against a real memory runtime.

Runs when a real memory runtime is bound: ``L9_MEMORY_DEV_CHECKOUT`` names a
``l9-graphiti-memory`` checkout whose ``.venv`` carries the package
(``runtime_mode=development_checkout``), or ``L9_MEMORY_INTERPRETER`` names an
interpreter with the pinned wheel installed (``runtime_mode=pinned_environment``,
what CI does). That is the one condition a unit environment cannot construct:
it needs the other repository's installed runtime. Everything else (store,
state, config) is disposable and isolated per test.

``L9_MEMORY_CROSS_REPO_REQUIRED=1`` turns "no runtime bound" from a skip into a
failure (audit P2-02): the required CI job
(``.github/workflows/memory-cross-repo.yml``) installs the exact wheel of the
binding's ``source.ref`` and must never pass by skipping. When
``L9_MEMORY_CROSS_REPO_EVIDENCE`` names a file, the proof records the Cursor
head, the bound memory version and runtime mode, and the wheel digest it was
handed, so the job summary is evidence and not a claim.

Sequence: bind → health → hydrate no-hit → admit a continuation capsule →
hydrate retrieves it → close (dry run, then commit, then replay) → stale
capsule loses to current repository state; then task isolation, refinement
supersession, refused supersession, lost-response retry and replay drift.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from ops.graphiti.hydration import close_session as cs
from ops.graphiti.hydration.session_latches import load_close_receipt
from ops.memory.canonical_validation import (
    ENV_REQUIRE_VALIDATION as ENV_REQUIRE_CANONICAL_VALIDATION,
)
from ops.memory.control_plane_client import (
    DISTILL_CLI_OPTIONS,
    RECORDED_AFTER_OPTION,
    MemoryControlPlaneClient,
    OutcomeStatus,
)
from ops.memory.hook_envelope import REJECTED_PREFIX
from ops.memory.hydration import canonical_hydrate
from ops.memory.namespace_context import (
    ORG_NAMESPACE,
    repository_state_digest,
    resolve_namespace_context,
)
from ops.memory.receipts import DistillationReceipt
from ops.memory.runtime_binding import (
    ENV_DEV_CHECKOUT,
    ENV_INTERPRETER,
    STATUS_COMPATIBLE,
    STATUS_EXACT,
    BindingManifest,
    default_runner,
    resolve_runtime_binding,
)
from ops.memory.session_contracts import (
    ContinuationCapsuleV2,
    continuation_from_record_metadata,
)

_SURFACE_MARKERS = (
    "CURSOR_AGENT",
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_CODE_REMOTE",
    "L9_MEMORY_AGENT_ID",
)


@pytest.fixture(autouse=True)
def _cursor_surface(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests model the Cursor lane (agent_id="cursor"). The identity is
    derived from host markers (ops/memory/agent_identity.py), so the surface is
    stated rather than inherited from whichever machine runs the suite."""
    for name in _SURFACE_MARKERS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CURSOR_AGENT", "1")


ROOT = Path(__file__).resolve().parents[3]
#: provenance.repository for the raw MCP writes below. From memory 3.4.10 every
#: write tool (write_agent, write_governed, ingest) refuses a call without it
#: (Memory ADR-111): one organization namespace holds every repository.
PROOF_REPOSITORY = "Quantum-L9/Cursor-Governance"
ENV_REQUIRED = "L9_MEMORY_CROSS_REPO_REQUIRED"
ENV_EVIDENCE = "L9_MEMORY_CROSS_REPO_EVIDENCE"
ENV_WHEEL_SHA256 = "L9_MEMORY_WHEEL_SHA256"
ACCEPTED_MODES = frozenset({"development_checkout", "pinned_environment"})


def _required() -> bool:
    return os.environ.get(ENV_REQUIRED, "").strip() in {"1", "true", "yes"}


def _runtime_named() -> bool:
    return bool(os.environ.get(ENV_DEV_CHECKOUT) or os.environ.get(ENV_INTERPRETER))


# Optional locally (a unit environment has no memory runtime); mandatory under
# L9_MEMORY_CROSS_REPO_REQUIRED=1, where an absent runtime fails the module
# instead of skipping it — the required job must never go green by skipping.
pytestmark = pytest.mark.skipif(
    not _runtime_named() and not _required(),
    reason=(
        f"{ENV_DEV_CHECKOUT} / {ENV_INTERPRETER} unset: the cross-repo proof needs a real "
        f"memory runtime (set {ENV_REQUIRED}=1 to make that a failure, as CI does)"
    ),
)


def _cursor_head() -> str:
    for key in ("GITHUB_SHA", "L9_CURSOR_HEAD"):
        value = os.environ.get(key, "").strip()
        if value:
            return value
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return result.stdout.strip() or "unknown"


def _record_evidence(binding, *, test: str) -> None:
    target = os.environ.get(ENV_EVIDENCE, "").strip()
    if not target:
        return
    manifest = BindingManifest.load()
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict = {}
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            existing = {}
    existing.setdefault("schema", "cursor.memory-cross-repo-proof/v1")
    existing.update(
        {
            "cursor_head": _cursor_head(),
            "memory_source_ref": manifest.source_ref,
            "memory_expected_version": manifest.expected_package_version,
            "memory_bound_version": binding.memory_version,
            "runtime_mode": binding.runtime_mode,
            "binding_status": binding.status,
            "artifact_provenance": binding.artifact_provenance,
            "installed_artifact_digest": binding.installed_artifact_digest,
            "expected_artifact_digest": binding.expected_artifact_digest,
            "contract_schema_digest": binding.schema_digest,
            "memory_cli": binding.memory_cli,
            "wheel_sha256": os.environ.get(ENV_WHEEL_SHA256) or None,
            "required": _required(),
            "provider_env_absent": not any(
                key in os.environ for key in ("GRAPHITI_MCP_URL", "GRAPHITI_MCP_TOKEN")
            ),
            "recorded_at": datetime.now(UTC).isoformat(),
        }
    )
    tests = list(existing.get("tests") or [])
    if test not in tests:
        tests.append(test)
    existing["tests"] = tests
    path.write_text(json.dumps(existing, indent=2, sort_keys=True) + "\n", encoding="utf-8")


@pytest.fixture
def runtime(
    tmp_path: Path, request, monkeypatch: pytest.MonkeyPatch
) -> tuple[MemoryControlPlaneClient, dict[str, str]]:
    # The proof runs in the namespace the resolver returns by default: the organization
    # namespace of Memory ADR-111. A namespace request inherited from the caller's shell
    # would move the proof off that default, so it is removed here. The legacy per-repository
    # namespace is proved separately (test_legacy_repository_namespace_stays_usable).
    monkeypatch.delenv("L9_MEMORY_NAMESPACE_REQUEST", raising=False)
    monkeypatch.delenv("GRAPHITI_GROUP_ID", raising=False)
    env = {
        **os.environ,
        "L9_MEMORY_DATA_DIR": str(tmp_path / "data"),
        "L9_MEMORY_STATE_DIR": str(tmp_path / "state"),
        "L9_MEMORY_JSON_LOGS": "0",
        # The point of the proof: production Cursor code runs with no provider
        # connection material in its environment (plan §34, egress tests).
    }
    env.pop("GRAPHITI_MCP_URL", None)
    env.pop("GRAPHITI_MCP_TOKEN", None)
    if not _runtime_named():
        pytest.fail(
            f"{ENV_REQUIRED}=1 but neither {ENV_DEV_CHECKOUT} nor {ENV_INTERPRETER} names a "
            "memory runtime: the required cross-repo proof cannot run, and must not skip"
        )
    if _required():
        # Every receipt must satisfy the bound release's own contract
        # (CG-P1-02): an unvalidatable receipt fails its call rather than
        # degrading to structural acceptance.
        env[ENV_REQUIRE_CANONICAL_VALIDATION] = "1"
        # ENV_REQUIRE_EXACT is deliberately NOT set here. In-place artifact
        # proof needs a PEP 610 archive hash, which pip/uv record for index
        # and URL installs but not for the local-file install this job
        # performs — so the binding cannot prove the artifact in place and
        # honestly reports `compatible`. The artifact is proved instead by
        # the job itself, and more strongly: it rebuilds the wheel from
        # source.ref and refuses any sha256 but the audited one before
        # installing. That is asserted below.
    binding = resolve_runtime_binding(env=env)
    assert binding.ok, binding.reasons
    assert binding.runtime_mode in ACCEPTED_MODES, binding.runtime_mode
    if _required():
        # The required job proves the *pinned* artifact; a development checkout
        # would prove whatever is on disk there.
        assert binding.runtime_mode == "pinned_environment", (
            f"{ENV_REQUIRED}=1 requires the pinned wheel via {ENV_INTERPRETER}, "
            f"got runtime_mode={binding.runtime_mode}"
        )
        # The artifact claim, proved where it can be: the job rebuilt the
        # wheel from the bound source ref and refused any digest but the
        # audited one, then installed exactly that.
        manifest = BindingManifest.load()
        built = os.environ.get(ENV_WHEEL_SHA256, "").strip()
        assert built and built == manifest.artifact_sha256, (
            "the job must install the audited artifact: it built "
            f"{built or '(nothing)'}, the binding records {manifest.artifact_sha256}"
        )
        # And the binding must not *claim* more than it proved: with no PEP 610
        # provenance available it reports compatible, never exact.
        assert binding.status in {STATUS_EXACT, STATUS_COMPATIBLE}, binding.status
        if not binding.is_exact:
            assert any("PEP 610" in r for r in binding.reasons), binding.reasons
        # The unit suite validates against a stand-in schema set; only this
        # proof sees the real release's contracts.
        #
        # It deliberately does NOT assert that every name in
        # CANONICAL_RECEIPT_MODELS is exported: that list is what Cursor
        # *requests*, derived from its own view classes, and a name Cursor
        # guessed wrong is not a defect in the release. The enforcement that
        # matters is behavioural and runs below — with
        # L9_MEMORY_REQUIRE_CANONICAL_VALIDATION=1 set above, any operation
        # whose receipt has no canonical schema returns VALIDATION_UNAVAILABLE
        # and fails the lifecycle assertions, naming the model. The binding
        # reasons list what the release does export, so a wrong name is
        # diagnosable rather than mute.
        assert binding.contract_schemas, (
            "the bound release exported no canonical receipt schemas, so the proof would "
            "validate nothing"
        )
    _record_evidence(binding, test=request.node.name)
    calls: list[list[str]] = []

    def recording_runner(argv, **kwargs):
        # The real CLI runs; the proof only keeps the argv so it can assert on
        # exactly what crossed the boundary (never a payload).
        calls.append([str(a) for a in argv])
        return default_runner(argv, **kwargs)

    client = MemoryControlPlaneClient(
        binding, env=env, session_id="proof-session", runner=recording_runner
    )
    client._proof_calls = calls  # type: ignore[attr-defined]
    return client, env


def test_lifecycle_against_the_real_memory_runtime(runtime, tmp_path: Path, monkeypatch) -> None:
    client, _env = runtime
    context = resolve_namespace_context(ROOT)
    namespace = context.write_namespace_hint
    assert namespace == ORG_NAMESPACE
    workspace = str(ROOT)
    head = repository_state_digest(ROOT)
    assert head

    health = client.health()
    assert health.ok, health.error
    assert health.receipt.contract_version == "memory-control-plane/v1"
    # CG-P1-02, end to end: this receipt was validated against the schema the
    # bound release itself exported, not merely parsed by Cursor's view. Under
    # L9_MEMORY_REQUIRE_CANONICAL_VALIDATION=1 an unvalidatable receipt would
    # already have failed the call above; this pins that it validated
    # canonically rather than degrading.
    if _required():
        assert health.integration_receipt["canonical_validation"] == "canonical", (
            "health was accepted without canonical validation: "
            f"{health.integration_receipt['canonical_validation']}"
        )
        assert health.integration_receipt["contract_schema_digest"]

    empty = client.hydrate(
        "Realign memory control plane",
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
    )
    assert empty.status is OutcomeStatus.NO_HITS, empty.error

    capsule = ContinuationCapsuleV2(
        session_id="proof-session",
        repository_identity=context.repository_identity or "Quantum-L9/Cursor-Governance",
        objective="Realign memory control plane",
        next_action="Cut over SessionStart to canonical hydrate",
        repository_state_digest=head,
        producer_version="2.0.0",
        unfinished_work=("C4 hydration cutover",),
    )
    candidate = capsule.to_governed_candidate(
        namespace=namespace, source_sha=head, agent_id="cursor"
    )
    admitted = client.ingest_candidate(candidate, workspace=workspace)
    assert admitted.ok, admitted.error
    assert admitted.receipt.record_id
    replay = client.ingest_candidate(candidate, workspace=workspace)
    assert replay.ok and replay.receipt.status == "duplicate"
    assert replay.receipt.record_id == admitted.receipt.record_id

    hit = client.hydrate(
        "Realign memory control plane",
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
    )
    assert hit.ok, hit.error
    assert admitted.receipt.record_id in hit.receipt.record_ids

    # The stored record carries the capsule losslessly and current git state wins.
    raw_get = client._invoke(
        ["get", admitted.receipt.record_id, "--group-id", namespace], cwd=workspace
    )
    assert raw_get.payload is not None
    recovered = continuation_from_record_metadata(raw_get.payload["metadata"])
    assert recovered == capsule
    assert recovered.is_stale_for(head) is False
    assert recovered.is_stale_for("0" * 40) is True

    dry = client.close(
        workspace=workspace, namespace=namespace, summary="proof close", dry_run=True
    )
    assert dry.status is OutcomeStatus.NOT_COMMITTED
    committed = client.close(
        workspace=workspace,
        namespace=namespace,
        summary="proof close",
        capsule_digest=capsule.digest(),
        idempotency_key="close:proof-session",
    )
    assert committed.ok, committed.error
    assert committed.receipt.committed and committed.receipt.replayed is False
    again = client.close(
        workspace=workspace,
        namespace=namespace,
        summary="proof close",
        capsule_digest=capsule.digest(),
        idempotency_key="close:proof-session",
    )
    assert again.ok and again.receipt.replayed is True
    assert again.receipt.record_id == committed.receipt.record_id

    # Memory ADR-111 filter-and-report (3.4.10): a read never fails whole for one
    # namespace the caller may not read. The ungranted one is not searched and is
    # reported refused; only a read with no authorized namespace is refused whole.
    mixed = client.hydrate(
        "anything",
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace, "some-other-repo"),
    )
    assert mixed.status in {OutcomeStatus.OK, OutcomeStatus.NO_HITS}, mixed.error
    assert mixed.receipt is not None
    assert "some-other-repo" in mixed.receipt.namespaces_refused
    assert "some-other-repo" not in mixed.receipt.namespaces_authorized
    denied = client.hydrate(
        "anything",
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=("some-other-repo",),
    )
    assert denied.status is OutcomeStatus.UNAUTHORIZED_NAMESPACE, (
        denied.receipt.raw if denied.receipt else denied.error
    )

    # The read hints a workspace requests (C2); the shared fan-in was retired by ADR-111.
    shared = client.hydrate(
        "anything",
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=tuple(context.read_namespace_hints),
    )
    assert shared.status in {OutcomeStatus.OK, OutcomeStatus.NO_HITS}, shared.error
    assert "l9-workspace" not in context.read_namespace_hints  # fan-in retired (ADR-111)

    # Steps 20-23 (plan §35): a new session hydrates canonically, recovers the
    # continuation in the right namespace, and current repository truth wins
    # over a newer but stale capsule. The resume names the same task the
    # capsule was written for (audit P1-02: selection is task-scoped).
    resumed = canonical_hydrate(
        ROOT, task="Realign memory control plane", client=client, session_id="next"
    )
    assert resumed.status == "OK", resumed.error
    assert resumed.continuation is not None
    assert resumed.continuation.selection == "task_match"
    assert resumed.task_signature == capsule.task_signature
    assert resumed.namespace_context.write_namespace_hint == namespace
    assert resumed.continuation is not None
    assert resumed.continuation.record_id == admitted.receipt.record_id
    assert resumed.continuation.capsule == capsule
    assert resumed.continuation.stale is False
    assert resumed.repository_state_digest == head

    stale_capsule = ContinuationCapsuleV2(
        session_id="proof-session-2",
        repository_identity=capsule.repository_identity,
        objective="Realign memory control plane",
        next_action="Edit a file that has since moved on",
        repository_state_digest="0" * 40,
        producer_version="2.0.0",
    )
    stale_admitted = client.ingest_candidate(
        stale_capsule.to_governed_candidate(
            namespace=namespace, source_sha=head, agent_id="cursor"
        ),
        workspace=workspace,
    )
    assert stale_admitted.ok, stale_admitted.error
    resumed_again = canonical_hydrate(
        ROOT, task="Realign memory control plane", client=client, session_id="next-2"
    )
    assert resumed_again.continuation is not None
    assert resumed_again.continuation.record_id == stale_admitted.receipt.record_id
    assert resumed_again.continuation.stale is True
    assert resumed_again.continuation_candidates == 2
    # Steps 15-18 through the real close path (stage C6): capsule admitted,
    # memory.close committed, local obligation CLOSED_CANONICALLY, and a second
    # SessionEnd is one logical close.
    project = tmp_path / "proof-workspace"
    project.mkdir()
    monkeypatch.setattr(cs, "resolve_namespace_context", lambda *_a, **_k: context)
    monkeypatch.setattr(cs, "repository_state_digest", lambda _p: head)
    excerpt = (
        "user: finish C6\n"
        "assistant: Decision: the close is idempotent by key. "
        "Lesson: use the bound CLI, never PATH.\n"
    )
    monkeypatch.setattr(cs, "load_transcript_excerpt", lambda **_k: (excerpt, "test"))
    # The automatic session-end hook runs under its *own* envelope (ADR-0033
    # B7), not the operator form this fixture otherwise models. The proof
    # therefore closes through the real `cursor-session-end` surface. MEM-G6:
    # the memory server forbids distill for every hook principal, so that
    # surface does not admit it and the close reports the distill SKIPPED.
    hook = _hook_client(client, cs.DEFAULT_CLOSE_SURFACE)
    assert hook.envelope is not None and "distill" not in hook.envelope.allowed_operations
    report = cs.close_session(
        project_dir=project,
        session_id="proof-close",
        agent_id="cursor",
        client=hook,
        surface=cs.DEFAULT_CLOSE_SURFACE,
    )
    assert report["status"] == "closed_canonically", report["warnings"]
    assert report["continuation"]["status"] == "admitted"
    assert report["close"]["replayed"] is False
    # MEM-G6: on a hook surface the close is the whole lifecycle write. Distill
    # is SKIPPED (named, not a fault, not OK), leaves no write entry, and no
    # `l9-memory distill` argv ever reaches the bound CLI.
    assert report["distill"]["status"] == cs.DISTILL_SKIPPED, report["distill"]
    assert any(w.startswith("distill skipped: hook surface") for w in report["warnings"])
    assert all(w["kind"] != "distill" for w in report["writes"])
    assert _distill_argvs(hook) == []
    assert hook._records_committed == 1 + 1
    refused = hook.distill(
        workspace=str(project), namespace=namespace, source_path=tmp_path / "unused.md"
    )
    assert refused.status is OutcomeStatus.REJECTED, refused.error
    assert (refused.error or "").startswith(REJECTED_PREFIX)
    assert _distill_argvs(hook) == []
    # ADR-0033: distillation of the redacted excerpt stays memory's own
    # cognition through the bound release's `l9-memory distill`, on the
    # operator lane. A re-run against the same excerpt is a replay, not a
    # second set of records: memory keys each atomic write by the source digest.
    distill_source = tmp_path / "excerpt.md"
    distill_source.write_text(excerpt, encoding="utf-8")
    first_distill = client.distill(
        workspace=str(project),
        namespace=namespace,
        source_path=distill_source,
        repository=repository_identity_for(context),
    )
    assert first_distill.ok, first_distill.error
    assert first_distill.receipt.extractor
    assert first_distill.receipt.candidate_count >= 1
    record_ids = list(first_distill.receipt.record_ids)
    assert first_distill.receipt.written_count == len(record_ids) >= 1
    parser_options = _bound_distill_options(client)
    assert "--max-records" not in parser_options, "the bound release grew an input cap; rebind"
    for argv in _distill_argvs(client):
        emitted = {a for a in argv[2:] if a.startswith("--")}
        assert emitted <= parser_options, (emitted, parser_options)
        assert emitted <= DISTILL_CLI_OPTIONS, emitted
    for record_id in record_ids:
        assert _record_state(client, record_id, namespace) == "active"
    again_distill = client.distill(
        workspace=str(project),
        namespace=namespace,
        source_path=distill_source,
        repository=repository_identity_for(context),
    )
    assert again_distill.ok, again_distill.error
    assert set(again_distill.receipt.record_ids) == set(record_ids)
    obligation = load_close_receipt(project, "proof-close")
    assert obligation["status"] == "closed_canonically"
    assert obligation["canonical_operation_id"]
    again = cs.close_session(
        project_dir=project, session_id="proof-close", agent_id="cursor", client=client
    )
    assert again["status"] == "idempotent_skip"
    # The obligation retained the exact close request (audit P2-01); replaying
    # it is one logical close that memory proves payload-identical.
    assert obligation["close_summary"] and obligation["close_capsule_digest"]
    replay = client.close(
        workspace=str(project),
        namespace=namespace,
        summary=obligation["close_summary"],
        session_id="proof-close",
        capsule_digest=obligation["close_capsule_digest"],
        idempotency_key=obligation["close_idempotency_key"],
    )
    assert replay.ok and replay.receipt.replayed is True
    assert replay.receipt.replay_payload_matched is True, replay.receipt.raw
    assert replay.receipt.payload_drifted is False
    # A replay under the same key with a different summary is NOT a successful
    # close (audit CG-P1-01). This assertion used to read `drifted.ok`, which
    # is the defect written down as an expectation: memory preserves the first
    # commit and returns that record, so the receipt looks committed, and
    # treating it as this request's success lets a close that never committed
    # discharge a close obligation. Against the real runtime the outcome is an
    # idempotency conflict, and memory's own forensics are what prove it.
    drifted = client.close(
        workspace=str(project),
        namespace=namespace,
        summary="a different summary under the same key",
        session_id="proof-close",
        capsule_digest=obligation["close_capsule_digest"],
        idempotency_key=obligation["close_idempotency_key"],
    )
    assert drifted.status is OutcomeStatus.IDEMPOTENCY_CONFLICT, drifted.status
    assert drifted.ok is False
    assert "already committed a different close" in (drifted.error or "")
    assert drifted.receipt.replayed is True
    assert drifted.receipt.replay_payload_matched is False
    assert drifted.receipt.payload_drifted is True
    assert drifted.receipt.stored_digest != drifted.receipt.replay_digest
    assert any("differs" in w for w in drifted.receipt.warnings), drifted.receipt.raw
    # Memory is right to keep the first close, and it is still the record it
    # returns — it is simply not this request's.
    assert drifted.receipt.committed is True
    assert drifted.receipt.record_id == replay.receipt.record_id
    # The conflict does not consume the key: the originally committed request
    # still replays as one logical close.
    settled = client.close(
        workspace=str(project),
        namespace=namespace,
        summary=obligation["close_summary"],
        session_id="proof-close",
        capsule_digest=obligation["close_capsule_digest"],
        idempotency_key=obligation["close_idempotency_key"],
    )
    assert settled.ok and settled.receipt.replay_payload_matched is True
    # The next session of the same task recovers exactly that capsule; a
    # SessionStart with no task falls back to the newest repository capsule
    # and says so.
    resumed_close = canonical_hydrate(
        ROOT, task="Continue work in proof-workspace", client=client, session_id="after"
    )
    assert resumed_close.continuation is not None
    assert resumed_close.continuation.capsule.session_id == "proof-close"
    assert resumed_close.continuation.selection == "task_match"
    session_start = canonical_hydrate(
        ROOT,
        task="Resume session in Cursor-Governance",
        client=client,
        session_id="after-2",
        continuation_policy="repository_fallback",
    )
    assert session_start.continuation is not None
    assert session_start.continuation.selection == "repository_fallback"
    assert any("repository_fallback" in w for w in session_start.warnings)
    strict_unknown = canonical_hydrate(
        ROOT, task="Resume session in Cursor-Governance", client=client, session_id="after-3"
    )
    assert strict_unknown.continuation is None
    assert strict_unknown.continuation_excluded == strict_unknown.continuation_candidates > 0


def _distill_argvs(client: MemoryControlPlaneClient) -> list[list[str]]:
    """Every argv the client handed the real CLI for ``distill``, in order."""
    calls = getattr(client, "_proof_calls", None)
    assert calls is not None, "the proof client did not record its calls"
    return [argv for argv in calls if len(argv) > 1 and argv[1] == "distill"]


def _hook_client(operator: MemoryControlPlaneClient, surface: str) -> MemoryControlPlaneClient:
    """The same bound runtime and recorder under an automatic hook's envelope."""
    hook = MemoryControlPlaneClient(
        operator.binding,
        env=operator._env,
        session_id=operator.session_id,
        runner=operator._run,
        surface=surface,
    )
    hook._proof_calls = operator._proof_calls  # type: ignore[attr-defined]
    return hook


def _bound_distill_options(client: MemoryControlPlaneClient) -> set[str]:
    """The options the exact bound ``l9-memory distill`` parser defines.

    Read from the parser itself (``--help``), not from any Cursor-side list:
    this is the cross-repository contract the hook lane's argv must satisfy.
    """
    assert client.binding.memory_cli is not None
    completed = subprocess.run(
        [client.binding.memory_cli, "distill", "--help"],
        capture_output=True,
        text=True,
        timeout=60,
        env=client._child_env(),
        check=True,
    )
    return set(re.findall(r"(?<![\w-])(--[a-z][\w-]*)", completed.stdout))


def test_hook_distill_record_bound_holds_against_the_exact_bound_cli(
    runtime, tmp_path: Path
) -> None:
    """Audit F-604-DISTILL-CAP closure, as narrowed by MEM-G6, against the real release.

    The memory server forbids distill for every hook principal, so a hook
    surface may write no distilled record at all: the client refuses
    ``distill`` as ``REJECTED:envelope`` before any spawn — not even the
    ``--dry-run`` counting pass reaches the bound CLI — and nothing is
    committed. The operator lane still distills through the bound release.
    """
    operator, _env = runtime
    context = resolve_namespace_context(ROOT)
    namespace = context.write_namespace_hint
    hook = _hook_client(operator, cs.DEFAULT_CLOSE_SURFACE)
    assert hook.envelope is not None
    assert "distill" not in hook.envelope.allowed_operations
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    # One deterministic candidate per sentence (>= 8 chars) on this release.
    sentences = [f"Fact {i} for bound proof {stamp} requires the exact CLI." for i in range(1, 17)]
    excess = tmp_path / "excess.md"
    excess.write_text("\n".join(sentences[:13]) + "\n", encoding="utf-8")
    fits = tmp_path / "fits.md"
    fits.write_text("\n".join(sentences[13:]) + "\n", encoding="utf-8")

    for source in (excess, fits):
        refused = hook.distill(workspace=str(ROOT), namespace=namespace, source_path=source)
        assert refused.status is OutcomeStatus.REJECTED, refused.error
        assert (refused.error or "").startswith(REJECTED_PREFIX)
        assert "'distill'" in refused.error
    assert hook._records_committed == 0
    assert _distill_argvs(hook) == [], "a hook distill must not reach the bound CLI"
    # Nothing was written: an operator distill of the same excerpt admits every
    # candidate fresh — had a refused hook pass persisted anything, memory
    # would answer `duplicate` under the same source-digest idempotency keys.
    proof = operator.distill(workspace=str(ROOT), namespace=namespace, source_path=excess)
    assert proof.ok, proof.error
    assert proof.receipt.candidate_count == 13
    statuses = {w["status"] for w in proof.receipt.raw["write_receipts"]}
    assert statuses == {"admitted"}, statuses
    parser_options = _bound_distill_options(operator)
    for argv in _distill_argvs(operator):
        assert {a for a in argv[2:] if a.startswith("--")} <= parser_options


def test_redistill_of_a_held_source_is_ok_with_no_new_writes(runtime, tmp_path: Path) -> None:
    """3.1.0 distill: a source memory already holds is a success that writes nothing.

    Since 3.1.0 ``written_count`` counts only committing writes; a candidate
    memory already holds under the same source-digest idempotency key is a
    ``duplicate_count``. Re-distilling the same source therefore returns a
    complete receipt with written_count=0 and every candidate accounted for:
    Cursor must classify it OK with zero committed records, never
    INVALID_RECEIPT, and must not invent a record.
    """
    operator, _env = runtime
    namespace = resolve_namespace_context(ROOT).write_namespace_hint
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    source = tmp_path / "held.md"
    source.write_text(
        "\n".join(f"Held fact {i} for redistill proof {stamp} is stable." for i in (1, 2)) + "\n",
        encoding="utf-8",
    )
    first = operator.distill(workspace=str(ROOT), namespace=namespace, source_path=source)
    assert first.status is OutcomeStatus.OK, first.error
    assert first.receipt.candidate_count == first.receipt.written_count == 2
    again = operator.distill(workspace=str(ROOT), namespace=namespace, source_path=source)
    assert again.status is OutcomeStatus.OK, again.error
    held = again.receipt
    assert held.status == "complete"
    assert held.candidate_count == 2
    assert held.written_count == 0
    assert held.duplicate_count == 2
    assert held.quarantined_count == 0
    assert held.all_already_held
    assert not held.wrote_something
    assert {w["status"] for w in held.raw["write_receipts"]} == {"duplicate"}


def _held_receipt(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "status": "complete",
        "source_id": "/w/.l9/memory/distill/s.md",
        "source_digest": "f" * 64,
        "namespace": "cursor-governance",
        "extractor": "deterministic-atomic/v1",
        "candidate_count": 3,
        "written_count": 0,
        "duplicate_count": 2,
        "quarantined_count": 1,
        "rejected_items": [],
        "write_receipts": [],
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize(
    ("overrides", "held"),
    [
        ({}, True),  # 2 duplicate + 1 quarantined == 3 candidates
        ({"duplicate_count": 3, "quarantined_count": 0}, True),
        ({"duplicate_count": 0, "quarantined_count": 3}, True),
        # Counts that do not add up contradict themselves.
        ({"duplicate_count": 1, "quarantined_count": 1}, False),
        ({"duplicate_count": 3, "quarantined_count": 1}, False),
        ({"duplicate_count": -1, "quarantined_count": 4}, False),
        # A 3.0.x receipt carries neither field: nothing is accounted for.
        ({"duplicate_count": None, "quarantined_count": None}, False),
        # Only a complete pass qualifies.
        ({"status": "partial"}, False),
        ({"status": "failed"}, False),
        # A pass that wrote is wrote_something, not all_already_held.
        ({"written_count": 1, "duplicate_count": 2, "quarantined_count": 0}, False),
        ({"candidate_count": 0, "duplicate_count": 0, "quarantined_count": 0}, False),
    ],
)
def test_distill_receipt_accounts_for_every_held_candidate(
    overrides: dict[str, object], held: bool
) -> None:
    payload = _held_receipt(**overrides)
    for key in ("duplicate_count", "quarantined_count"):
        if payload[key] is None:
            payload.pop(key)
    receipt = DistillationReceipt.parse(payload)
    assert receipt.all_already_held is held


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({}, OutcomeStatus.OK),
        ({"duplicate_count": 1, "quarantined_count": 1}, OutcomeStatus.INVALID_RECEIPT),
        ({"duplicate_count": None, "quarantined_count": None}, OutcomeStatus.INVALID_RECEIPT),
    ],
)
def test_client_classifies_a_held_distill_receipt_by_its_counts(
    fake_cli, bound, overrides: dict[str, object], expected: OutcomeStatus
) -> None:
    payload = _held_receipt(**overrides)
    for key in ("duplicate_count", "quarantined_count"):
        if payload[key] is None:
            payload.pop(key)
    fake_cli.reply("distill", 0, payload)
    client = MemoryControlPlaneClient(bound, runner=fake_cli.run)
    outcome = client.distill(
        workspace="/w", namespace="cursor-governance", source_path="/w/.l9/memory/distill/s.md"
    )
    assert outcome.status is expected, outcome.error
    if expected is OutcomeStatus.INVALID_RECEIPT:
        assert "wrote no record" in (outcome.error or "")
    else:
        assert outcome.error is None


def _bound_search_options(client: MemoryControlPlaneClient) -> set[str]:
    """The options the exact bound ``l9-memory search`` parser defines (``--help``)."""
    assert client.binding.memory_cli is not None
    completed = subprocess.run(
        [client.binding.memory_cli, "search", "--help"],
        capture_output=True,
        text=True,
        timeout=60,
        env=client._child_env(),
        check=True,
    )
    return set(re.findall(r"(?<![\w-])(--[a-z][\w-]*)", completed.stdout))


def _search_argvs(client: MemoryControlPlaneClient) -> list[list[str]]:
    return [argv for argv in client._proof_calls if argv[1] == "search"]  # type: ignore[attr-defined]


def test_recency_search_holds_against_the_exact_bound_cli(
    runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 24h agent-lane search, against the real release's parser.

    The unit suite scripts a fake CLI that accepted ``--recorded-after``; the
    pinned 2.4.0 parser does not define it, and every hosted SessionStart then
    lost the agent lane to INVALID_RECEIPT. This proof runs the recency search
    through the exact bound CLI: the search that answers carries only options
    that parser defines, the record written a moment ago is inside the window,
    and a floor in the future excludes it.
    """
    # The client reads this module global at call time, so the patched set is
    # the one it learns the refusal into.
    refused: set[str] = set()
    monkeypatch.setattr("ops.memory.control_plane_client._RECORDED_AFTER_REFUSED", refused)
    client, _env = runtime
    context = resolve_namespace_context(ROOT)
    namespace = context.write_namespace_hint
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    content = f"recency proof {stamp} binds the agent lane to the bound parser"
    written = client.write(
        content,
        workspace=str(ROOT),
        namespace=namespace,
        memory_class="observation",
        tags=("agent:cursor", "recency-proof"),
    )
    assert written.ok, written.error

    window = client.search(
        f"recency proof {stamp}",
        workspace=str(ROOT),
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
        recorded_after=datetime.now(UTC) - timedelta(hours=24),
    )
    assert window.status is OutcomeStatus.OK, window.error
    assert any(hit.record.content == content for hit in window.receipt.hits)

    parser_options = _bound_search_options(client)
    answered = _search_argvs(client)[-1]
    assert {a for a in answered[2:] if a.startswith("--")} <= parser_options, answered
    if RECORDED_AFTER_OPTION in parser_options:
        # A release that grew the selector is asked with it, and nothing is refused.
        assert RECORDED_AFTER_OPTION in answered
        assert not refused
    else:
        # This release refuses it: learned once, then asked without it.
        assert RECORDED_AFTER_OPTION not in answered
        assert client.binding.memory_cli in refused

    future = client.search(
        f"recency proof {stamp}",
        workspace=str(ROOT),
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
        recorded_after=datetime.now(UTC) + timedelta(hours=1),
    )
    assert future.status is OutcomeStatus.NO_HITS, future.error


#: The per-repository namespace Cursor-Governance wrote before Memory ADR-111.
LEGACY_REPOSITORY_NAMESPACE = "cursor-governance"


def test_legacy_repository_namespace_stays_usable(
    runtime, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-111 compatibility: the per-repository namespace still answers.

    The default is the organization namespace, and the rest of this proof runs there. An
    operator who explicitly requests the former per-repository namespace still gets it from
    the resolver, and the bound runtime still admits and returns records in it, both for a
    plain write and for a governed candidate. Records already held there stay reachable.
    """
    client, _env = runtime
    assert resolve_namespace_context(ROOT).write_namespace_hint == ORG_NAMESPACE
    monkeypatch.setenv("L9_MEMORY_NAMESPACE_REQUEST", LEGACY_REPOSITORY_NAMESPACE)
    context = resolve_namespace_context(ROOT)
    namespace = context.write_namespace_hint
    assert namespace == LEGACY_REPOSITORY_NAMESPACE

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    content = f"legacy namespace proof {stamp} stays readable after ADR-111"
    written = client.write(
        content,
        workspace=str(ROOT),
        namespace=namespace,
        memory_class="observation",
        tags=("agent:cursor", "legacy-namespace-proof"),
    )
    assert written.ok, written.error
    found = client.search(
        f"legacy namespace proof {stamp}",
        workspace=str(ROOT),
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
    )
    assert found.status is OutcomeStatus.OK, found.error
    assert any(hit.record.content == content for hit in found.receipt.hits)
    assert namespace in found.receipt.namespaces_authorized

    head = _cursor_head()
    capsule = ContinuationCapsuleV2(
        session_id=f"legacy-namespace-proof-{stamp}",
        repository_identity=repository_identity_for(context),
        objective="Prove the legacy per-repository namespace",
        next_action="none",
        repository_state_digest=head,
        producer_version="2.0.0",
    )
    admitted = client.ingest_candidate(
        capsule.to_governed_candidate(namespace=namespace, source_sha=head, agent_id="cursor"),
        workspace=str(ROOT),
    )
    assert admitted.ok, admitted.error
    assert _record_state(client, admitted.receipt.record_id, namespace) == "active"


def repository_identity_for(context) -> str:
    return context.repository_identity or PROOF_REPOSITORY


def _record_state(client: MemoryControlPlaneClient, record_id: str, namespace: str) -> str:
    raw = client._invoke(["get", record_id, "--group-id", namespace], cwd=str(ROOT))
    assert raw.payload is not None, raw.error_message
    return str(raw.payload["state"])


def test_task_isolation_and_refinement_supersession_against_the_real_runtime(
    runtime, tmp_path: Path, monkeypatch
) -> None:
    """Audit P1-02 / P1-03 / P2-01 against the bound memory runtime.

    Task A and Task B close against the same repository at the same HEAD;
    resuming A selects A (B excluded) and resuming B selects B. A Phase B
    refinement that names the Phase A record leaves exactly one ACTIVE
    continuation (A SUPERSEDED, B ACTIVE); a refused supersession rejects the
    refinement and keeps A ACTIVE. A close whose response was lost is retried
    with the exact recorded request and memory proves it payload-identical.
    """
    client, _env = runtime
    context = resolve_namespace_context(ROOT)
    namespace = context.write_namespace_hint
    assert namespace == ORG_NAMESPACE
    workspace = str(ROOT)
    head = repository_state_digest(ROOT)
    repository = context.repository_identity or "Quantum-L9/Cursor-Governance"

    def capsule(session_id: str, objective: str, next_action: str) -> ContinuationCapsuleV2:
        return ContinuationCapsuleV2(
            session_id=session_id,
            repository_identity=repository,
            objective=objective,
            next_action=next_action,
            repository_state_digest=head,
            producer_version="2.0.0",
        )

    task_a = capsule("session-A", "Task A: realign hydration", "continue task A")
    task_b = capsule("session-B", "Task B: rotate the release pin", "continue task B")
    admitted_a = client.ingest_candidate(
        task_a.to_governed_candidate(namespace=namespace, source_sha=head, agent_id="cursor"),
        workspace=workspace,
    )
    assert admitted_a.ok, admitted_a.error
    admitted_b = client.ingest_candidate(
        task_b.to_governed_candidate(namespace=namespace, source_sha=head, agent_id="cursor"),
        workspace=workspace,
    )
    assert admitted_b.ok, admitted_b.error

    resume_a = canonical_hydrate(
        ROOT, task="Task A: realign hydration", client=client, session_id="resume-A"
    )
    assert resume_a.continuation is not None
    assert resume_a.continuation.record_id == admitted_a.receipt.record_id
    assert resume_a.continuation.capsule.next_action == "continue task A"
    assert resume_a.continuation.selection == "task_match"
    assert resume_a.continuation_excluded >= 1  # B (and any other task) excluded
    resume_b = canonical_hydrate(
        ROOT, task="Task B: rotate the release pin", client=client, session_id="resume-B"
    )
    assert resume_b.continuation is not None
    assert resume_b.continuation.record_id == admitted_b.receipt.record_id

    # Phase B refinement of Task A names the Phase A record: one ACTIVE left.
    refined_a = ContinuationCapsuleV2(
        session_id="session-A",
        repository_identity=repository,
        objective="Task A: realign hydration",
        next_action="continue task A — refined next step",
        repository_state_digest=head,
        producer_version="2.0.0",
        task_signature=task_a.task_signature,
        decisions=("selection is task-scoped",),
    )
    refined = client.ingest_candidate(
        refined_a.to_governed_candidate(
            namespace=namespace,
            source_sha=head,
            agent_id="cursor",
            supersedes=(admitted_a.receipt.record_id,),
        ),
        workspace=workspace,
    )
    assert refined.ok, refined.error
    assert refined.receipt.record_id != admitted_a.receipt.record_id
    assert refined.receipt.superseded_record_ids == (admitted_a.receipt.record_id,)
    assert _record_state(client, admitted_a.receipt.record_id, namespace) == "superseded"
    assert _record_state(client, refined.receipt.record_id, namespace) == "active"
    resume_a_again = canonical_hydrate(
        ROOT, task="Task A: realign hydration", client=client, session_id="resume-A2"
    )
    assert resume_a_again.continuation is not None
    assert resume_a_again.continuation.record_id == refined.receipt.record_id
    assert resume_a_again.continuation.capsule.next_action == "continue task A — refined next step"
    # The superseded Phase A record is no longer retrievable as a continuation:
    # memory's retrieval plane serves ACTIVE records only.
    continuations = client.search(
        "Task A: realign hydration",
        workspace=workspace,
        write_namespace_hint=namespace,
        read_namespace_hints=(namespace,),
        tags=("session_continuation",),
        limit=50,
    )
    assert continuations.ok, continuations.error
    visible = {hit.record.record_id for hit in continuations.receipt.hits}
    assert refined.receipt.record_id in visible
    assert admitted_a.receipt.record_id not in visible

    # A refused supersession (unknown target) rejects the refinement; B stays ACTIVE.
    refused = client.ingest_candidate(
        capsule("session-B", "Task B: rotate the release pin", "refined B").to_governed_candidate(
            namespace=namespace,
            source_sha=head,
            agent_id="cursor",
            supersedes=("00000000-0000-4000-8000-000000000000",),
        ),
        workspace=workspace,
    )
    assert refused.status is OutcomeStatus.REJECTED, refused.status
    assert "supersession refused" in (refused.receipt.reason or "")
    assert _record_state(client, admitted_b.receipt.record_id, namespace) == "active"
    resume_b_again = canonical_hydrate(
        ROOT, task="Task B: rotate the release pin", client=client, session_id="resume-B2"
    )
    assert resume_b_again.continuation is not None
    assert resume_b_again.continuation.record_id == admitted_b.receipt.record_id

    # Lost close response: memory committed, Cursor never saw the receipt. The
    # retry replays the exact recorded request under the recorded key.
    from ops.graphiti.hydration import pickup_write as pw

    project = tmp_path / "lost-response-workspace"
    project.mkdir()
    for module in (cs, pw):
        monkeypatch.setattr(module, "resolve_namespace_context", lambda *_a, **_k: context)
        monkeypatch.setattr(module, "repository_state_digest", lambda _p: head)
    monkeypatch.setattr(cs, "load_transcript_excerpt", lambda **_k: ("user: finish C13", "test"))

    class LostResponse:
        """The real client, except the first close's response never arrives."""

        def __init__(self, inner: MemoryControlPlaneClient) -> None:
            self.inner = inner
            self.lost = False

        def __getattr__(self, name: str):
            return getattr(self.inner, name)

        def close(self, **kwargs):
            outcome = self.inner.close(**kwargs)
            if not self.lost:
                self.lost = True
                return dataclasses.replace(
                    outcome, status=OutcomeStatus.TIMEOUT, receipt=None, error="lost response"
                )
            return outcome

    lossy = LostResponse(client)
    report = cs.close_session(
        project_dir=project, session_id="lost-close", agent_id="cursor", client=lossy
    )
    assert report["status"] == "close_incomplete", report["warnings"]
    obligation = load_close_receipt(project, "lost-close")
    assert obligation["status"] == "close_incomplete"
    assert obligation["close_summary"] and obligation["close_capsule_digest"]
    retried = pw.retry_close(project_dir=project, session_id="lost-close", client=lossy)
    assert retried["status"] == "closed_canonically", retried
    assert retried["replayed"] is True
    assert retried["replay_payload_matched"] is True, retried
    assert not any("drift" in w for w in retried.get("warnings", []))
    assert load_close_receipt(project, "lost-close")["status"] == "closed_canonically"


_HANDOFF_SCRIPT = r"""
import json, os, sys
from pathlib import Path
from uuid import UUID

cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
os.environ.update(cfg["env"])
os.environ.pop("L9_MEMORY_HUMAN_DOOR_SECRET", None)

from l9_graphite_memory.config import MemorySettings
from l9_graphite_memory.contracts import CloseRequest, HydrationRequest, MemorySearchRequest
from l9_graphite_memory.errors import AuthenticationError
from l9_graphite_memory.mcp_tools import MCPToolApplication
from l9_graphite_memory.runtime import build_runtime
from l9_graphite_memory.server import _agent_door_principal
from l9_graphite_memory.version import MEMORY_SCHEMA_VERSION

settings = MemorySettings()
try:
    principal = _agent_door_principal(settings)
except AuthenticationError as exc:
    print(json.dumps({"ok": False, "error": str(exc), "wrote": False}))
    raise SystemExit(0)
if principal is None:
    print(json.dumps({"ok": False, "error": "door returned no principal", "wrote": False}))
    raise SystemExit(0)
if cfg["expect"] == "reject":
    print(json.dumps({"ok": False, "error": "mismatch was accepted", "wrote": False}))
    raise SystemExit(2)

runtime = build_runtime()
try:
    app = MCPToolApplication(runtime.service)
    namespace = cfg["namespace"]
    content = cfg["content"]
    receipt = app.call(
        principal,
        "memory.write_agent",
        {
            "namespace": namespace,
            "content": content,
            "memory_class": "observation",
            "idempotency_key": cfg["idempotency_key"],
            "repository": cfg["repository"],
        },
    )
    record = runtime.service.get(principal, UUID(str(receipt.record_id)))
    closed = runtime.service.close(
        principal,
        CloseRequest(namespace=namespace, summary=content, idempotency_key=cfg["close_key"]),
    )
    close_record = runtime.service.get(principal, closed.record_id)
    hydration = runtime.service.hydrate(
        principal, HydrationRequest(task=content, namespaces=(namespace,))
    )
    search = runtime.service.search(
        principal, MemorySearchRequest(query=content, namespaces=(namespace,), limit=5)
    )
    print(json.dumps({
        "ok": True,
        "wrote": True,
        "agent_id": principal.agent_id,
        "source_agent_id": None if record is None else record.provenance.source_agent_id,
        "close_source_agent_id": (
            None if close_record is None else close_record.provenance.source_agent_id
        ),
        "schema_version": None if record is None else record.schema_version,
        "memory_schema_version": MEMORY_SCHEMA_VERSION,
        "hydrate_status": hydration.status.value,
        "search_ids": [str(hit.record.record_id) for hit in search.hits],
        "record_id": str(receipt.record_id),
    }))
finally:
    runtime.close()
"""


def _git_head(path: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    return result.stdout.strip()


def _authority_receipt_env() -> dict[str, str]:
    """The operator-pinned projection, as 3.4's server requires it.

    3.4 refuses a canonical identity assertion when
    ``L9_MEMORY_IDENTITY_AUTHORITY_RECEIPT_JSON`` is unset. The receipt is the
    projection already committed beside this pin, not a credential.
    """

    import yaml

    payload = yaml.safe_load(
        (ROOT / "generated/governance/canonical_identity.receipt.yaml").read_text(encoding="utf-8")
    )
    if not isinstance(payload, dict):
        raise AssertionError("canonical identity receipt is not a mapping")
    return {
        "L9_MEMORY_IDENTITY_AUTHORITY_RECEIPT_JSON": json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
    }


def _door_env(assertion: dict, *, agent_id: str, signing_key: str) -> dict[str, str]:
    from ops.memory.agent_assertion import identity_assertion_hmac, mint_assertion

    digest = str(assertion["assertion_digest"])
    return {
        **_authority_receipt_env(),
        "L9_MEMORY_AGENTS_DOOR_SECRET": "cross-repo-door-secret",
        "L9_MEMORY_AGENT_ID": agent_id,
        "L9_MEMORY_AGENT_ASSERTION": mint_assertion(agent_id, signing_key),
        "L9_MEMORY_AGENT_SIGNING_KEYS_JSON": json.dumps({agent_id: signing_key}),
        "L9_MEMORY_AGENT_GRANTS_JSON": json.dumps(
            {
                agent_id: {
                    "roles": ["orchestrator"],
                    "read_namespaces": ["identity-handoff"],
                    "write_namespaces": ["identity-handoff"],
                }
            }
        ),
        "L9_MEMORY_IDENTITY_ASSERTION_JSON": json.dumps(assertion),
        "L9_MEMORY_IDENTITY_ASSERTION_HMAC": identity_assertion_hmac(digest, signing_key),
    }


def _run_handoff(interpreter: str, payload: dict, data_dir: Path) -> dict:
    payload_path = data_dir.parent / "handoff.json"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(data_dir.parent),
        "L9_MEMORY_DATA_DIR": str(data_dir),
        "L9_MEMORY_STATE_DIR": str(data_dir.parent / "state"),
        "L9_MEMORY_JSON_LOGS": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    script = data_dir.parent / "handoff.py"
    script.write_text(_HANDOFF_SCRIPT, encoding="utf-8")
    result = subprocess.run(
        [interpreter, str(script), str(payload_path)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_canonical_actor_identity_handoff(runtime, tmp_path: Path) -> None:
    """Cursor evidence becomes the persisted canonical actor, and a mismatch writes nothing.

    This runs against the bound interpreter, including the pinned 2.6.0 wheel.
    A development checkout is additional containment evidence, not the only
    runtime the handoff is allowed to see.
    """

    from ops.memory.print_agent_assertion_env import build_runtime_identity_assertion

    client, _env = runtime
    assert client.binding.interpreter
    checkout_raw = os.environ.get(ENV_DEV_CHECKOUT, "").strip()
    if checkout_raw:
        checkout = Path(checkout_raw).expanduser().resolve()
        assert client.binding.runtime_mode == "development_checkout"
        assert str(checkout) in str(client.binding.module_path)
        assert _git_head(ROOT)
        assert _git_head(checkout)
    cursor_assertion = build_runtime_identity_assertion({"CURSOR_AGENT": "1"})
    fragment = cursor_assertion["resolved_dimensions"]["actor_identity"].rsplit("#", 1)[-1]
    assert fragment == "cursor"
    key = "cross-repo-cursor-signing-key"
    data = tmp_path / "data"
    data.mkdir()
    accepted = _run_handoff(
        client.binding.interpreter,
        {
            "expect": "accept",
            "namespace": "identity-handoff",
            "content": "canonical actor handoff proof",
            "idempotency_key": "identity-handoff-write",
            "close_key": "identity-handoff-close",
            "repository": PROOF_REPOSITORY,
            "env": _door_env(cursor_assertion, agent_id="cursor", signing_key=key),
        },
        data,
    )
    assert accepted["ok"] is True
    assert accepted["agent_id"] == fragment
    assert accepted["source_agent_id"] == fragment
    assert accepted["close_source_agent_id"] == fragment
    assert accepted["schema_version"] == "2.2.0"
    assert accepted["memory_schema_version"] == "2.2.0"
    assert accepted["hydrate_status"] in {"complete", "partial"}
    assert accepted["record_id"] in accepted["search_ids"]

    claude_assertion = build_runtime_identity_assertion(
        {"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli"}
    )
    rejected = _run_handoff(
        client.binding.interpreter,
        {
            "expect": "reject",
            "namespace": "identity-handoff",
            "content": "must not persist",
            "idempotency_key": "identity-handoff-mismatch",
            "close_key": "identity-handoff-mismatch-close",
            "repository": PROOF_REPOSITORY,
            "env": _door_env(claude_assertion, agent_id="cursor", signing_key=key),
        },
        tmp_path / "mismatch-data",
    )
    assert rejected["wrote"] is False
    assert "authenticated agent_id" in rejected["error"]


class _StdioSession:
    """One newline-delimited JSON-RPC session against the bound memory server."""

    def __init__(self, interpreter: str, env: dict[str, str], cwd: Path, stderr_path: Path) -> None:
        self._stderr = stderr_path.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [interpreter, "-m", "l9_graphite_memory.server", "--transport", "stdio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._stderr,
            env=env,
            cwd=str(cwd),
            text=True,
        )
        self._next = 0

    def request(self, method: str, params: dict | None = None) -> dict:
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self._next += 1
        payload = {"jsonrpc": "2.0", "id": self._next, "method": method}
        if params is not None:
            payload["params"] = params
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        assert line, self.stderr_text()
        return json.loads(line)

    def notify(self, method: str) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method}) + "\n")
        self.proc.stdin.flush()

    def tool(self, name: str, arguments: dict | None = None) -> dict:
        response = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        if "error" in response:
            return response
        content = response["result"]["content"]
        body = json.loads(content[0]["text"])
        response["body"] = body
        return response

    def stderr_text(self) -> str:
        self._stderr.flush()
        return Path(self._stderr.name).read_text(encoding="utf-8")

    def close(self) -> None:
        if self.proc.poll() is None and self.proc.stdin is not None:
            self.proc.stdin.close()
            self.proc.wait(timeout=20)
        self._stderr.close()


def _stdio_env(tmp_path: Path, door: dict[str, str]) -> dict[str, str]:
    data = tmp_path / "data"
    state = tmp_path / "state"
    data.mkdir(parents=True, exist_ok=True)
    state.mkdir(parents=True, exist_ok=True)
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(tmp_path),
        "L9_MEMORY_DATA_DIR": str(data),
        "L9_MEMORY_STATE_DIR": str(state),
        "L9_MEMORY_JSON_LOGS": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        **door,
    }


def _cursor_door(namespace: str) -> dict[str, str]:
    from ops.memory.agent_assertion import build_agent_mcp_env
    from ops.memory.print_agent_assertion_env import build_runtime_identity_assertion

    return {
        **_authority_receipt_env(),
        **build_agent_mcp_env(
            agent_id="cursor",
            agents_door_secret="mcp-rebind-agents-door-secret",
            signing_key="mcp-rebind-cursor-signing-key",
            grants={
                "cursor": {
                    "principal_id": "cursor",
                    "roles": ["orchestrator"],
                    "read_namespaces": [namespace],
                    "write_namespaces": [namespace],
                }
            },
            identity_assertion=build_runtime_identity_assertion({"CURSOR_AGENT": "1"}),
        ),
    }


def test_stdio_mcp_write_persists_across_restart(runtime, tmp_path: Path) -> None:
    """The pinned server admits one agent write and a second process reads it back.

    Missing grant, a bad signature, the wrong actor, and an unauthorized
    namespace are refused. The local-operator fallback is not used.
    """

    client, _env = runtime
    interpreter = client.binding.interpreter
    assert interpreter
    namespace = "mcp-rebind-proof"
    store = tmp_path / "store"
    door = _cursor_door(namespace)
    session = _StdioSession(interpreter, _stdio_env(store, door), store, tmp_path / "server-a.err")
    try:
        initialized = session.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "rebind", "version": "0"},
            },
        )
        assert initialized["result"]["protocolVersion"]
        session.notify("notifications/initialized")
        listed = session.request("tools/list")
        names = {tool["name"] for tool in listed["result"]["tools"]}
        for required in (
            "memory.health",
            "memory.search",
            "memory.hydrate",
            "memory.write_agent",
            "memory.phase_lock",
            "memory.write_governed",
        ):
            assert required in names
        health = session.tool("memory.health")
        assert "error" not in health, health.get("error")
        content = "memory 2.6.0 isolated stdio persistence proof"
        written = session.tool(
            "memory.write_agent",
            {
                "namespace": namespace,
                "content": content,
                "memory_class": "observation",
                "idempotency_key": "mcp-rebind-write",
                "repository": PROOF_REPOSITORY,
            },
        )
        assert "error" not in written, written.get("error")
        record_id = written["body"]["record_id"]
        assert record_id
        fetched = session.tool("memory.get", {"record_id": record_id})
        assert fetched["body"]["found"] is True
        assert fetched["body"]["record"]["provenance"]["source_agent_id"] == "cursor"
        found = session.tool(
            "memory.search", {"query": content, "namespaces": [namespace], "limit": 5}
        )
        assert record_id in {hit["record"]["record_id"] for hit in found["body"]["hits"]}
        hydrated = session.tool("memory.hydrate", {"task": content, "namespaces": [namespace]})
        assert hydrated["body"]["status"] in {"complete", "partial"}
        locked = session.tool(
            "memory.phase_lock",
            {"namespace": namespace, "task_signature": "rebind-phase-lock-task"},
        )
        assert locked["body"]["granted"] is True
        governed = session.tool(
            "memory.write_governed",
            {
                "namespace": namespace,
                "content": "governed companion of the stdio proof",
                "memory_class": "observation",
                "task_signature": "rebind-phase-lock-task",
                "idempotency_key": "mcp-rebind-governed",
                "repository": PROOF_REPOSITORY,
            },
        )
        assert "error" not in governed, governed.get("error")
        refused = session.tool(
            "memory.write_agent",
            {
                "namespace": "not-granted",
                "content": "must not persist",
                "memory_class": "observation",
                "idempotency_key": "mcp-rebind-denied",
                # Named, so the refusal proves the namespace grant, not a missing field.
                "repository": PROOF_REPOSITORY,
            },
        )
        if "error" in refused:
            assert refused["error"]["code"] in {-32001, -32010}
        else:
            assert refused["body"]["status"] == "rejected"
            assert refused["body"]["record_id"] is None
    finally:
        session.close()

    again = _StdioSession(interpreter, _stdio_env(store, door), store, tmp_path / "server-b.err")
    try:
        again.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "rebind", "version": "0"},
            },
        )
        again.notify("notifications/initialized")
        reread = again.tool("memory.get", {"record_id": record_id})
        assert reread["body"]["found"] is True
        assert reread["body"]["record"]["provenance"]["source_agent_id"] == "cursor"
    finally:
        again.close()

    def assert_refused(env: dict[str, str], folder: str, needle: str) -> None:
        root = tmp_path / folder
        refused_session = _StdioSession(
            interpreter, _stdio_env(root, env), root, tmp_path / f"{folder}.err"
        )
        try:
            line = ""
            if refused_session.proc.stdin is not None and refused_session.proc.stdout is not None:
                refused_session.proc.stdin.write(
                    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n"
                )
                refused_session.proc.stdin.flush()
                line = refused_session.proc.stdout.readline()
            text = refused_session.stderr_text()
            if line:
                payload = json.loads(line)
                assert "error" in payload
                assert needle in payload["error"]["message"].lower()
            else:
                refused_session.proc.wait(timeout=20)
                assert refused_session.proc.returncode not in (None, 0)
                assert needle in text.lower()
                assert "local-operator" not in text.lower()
        finally:
            refused_session.close()

    missing = dict(door)
    missing.pop("L9_MEMORY_AGENT_GRANTS_JSON", None)
    assert_refused(missing, "missing-grant", "l9_memory_agent_grants_json is missing")

    forged = dict(door)
    forged["L9_MEMORY_AGENT_ASSERTION"] = "not-a-signed-assertion"
    assert_refused(forged, "bad-sig", "authenticationerror")

    from ops.memory.agent_assertion import identity_assertion_hmac, seal_identity_assertion
    from ops.memory.print_agent_assertion_env import build_runtime_identity_assertion

    wrong = dict(door)
    claude = seal_identity_assertion(
        build_runtime_identity_assertion({"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli"})
    )
    wrong["L9_MEMORY_IDENTITY_ASSERTION_JSON"] = json.dumps(claude)
    wrong["L9_MEMORY_IDENTITY_ASSERTION_HMAC"] = identity_assertion_hmac(
        str(claude["assertion_digest"]), "mcp-rebind-cursor-signing-key"
    )
    assert_refused(wrong, "wrong-actor", "agent")


#: Nonsecret: names no real host or account, and only localhost:9 (discard),
#: where nothing listens, so the driver gets a refused connection.
_PG_SENTINEL = "b1-nonsecret-sentinel"
_UNREACHABLE_DSN = (
    "postgresql://b1probe:"
    + _PG_SENTINEL
    + "@127.0.0.1:9/b1_absent?connect_timeout=2&sslmode=disable"
)

#: Runs in the bound interpreter. The real postgres store class has only its
#: connection replaced by an empty store, so the release's own build_store and
#: ADR-077 transition check decide. No database exists or is contacted.
_TRANSITION_SCRIPT = r"""
import json
from l9_graphite_memory.adapters import factory, postgres_store
from l9_graphite_memory.config.loader import load_settings
from l9_graphite_memory.errors import ConfigurationError


class EmptyPostgres(postgres_store.PostgresRecordStore):
    def initialize(self):
        pass

    def stats(self):
        return {"records": 0}

    def close(self):
        pass


postgres_store.PostgresRecordStore = EmptyPostgres
try:
    factory.build_store(load_settings())
except ConfigurationError as exc:
    print(json.dumps({"refused": True, "message": str(exc)}))
else:
    print(json.dumps({"refused": False, "message": ""}))
"""


def _sqlite_files(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*.sqlite3*"))


def _assert_postgres_refused(
    interpreter: str, root: Path, door: dict[str, str], selection: dict[str, str], needle: str
) -> None:
    """The stdio server exits before serving, writes no SQLite ledger, leaks no DSN."""
    env = _stdio_env(root, {**door, **selection})
    assert "L9_MEMORY_ACKNOWLEDGE_BACKEND_TRANSITION" not in env
    proc = subprocess.run(
        [interpreter, "-m", "l9_graphite_memory.server", "--transport", "stdio"],
        input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n",
        capture_output=True,
        text=True,
        env=env,
        cwd=str(root),
        check=False,
        timeout=120,
    )
    assert proc.returncode != 0, root.name
    assert proc.stdout == "", root.name
    assert needle in proc.stderr.lower(), proc.stderr[-600:]
    assert _PG_SENTINEL not in proc.stderr and _PG_SENTINEL not in proc.stdout
    assert _sqlite_files(root) == [], root.name


def test_bound_runtime_reaches_postgres_only_through_the_locked_driver(
    runtime, tmp_path: Path
) -> None:
    """The bound release carries the uv.lock psycopg2 driver, and an unreachable
    store stops the server with no SQLite fallback.

    Mandatory under L9_MEMORY_CROSS_REPO_REQUIRED=1: the required job composes
    its runtime from this checkout's uv.lock. Elsewhere the bound runtime can
    be a donor environment composed from another lock (the make pr isolate
    toolchain is $HOME/.cursor-governance/.venv, i.e. main), which cannot carry
    a dependency this checkout is the one adding; that, and only that, skips.
    No live database exists here, so TLS and store identity are not proven.
    """

    import tomllib

    client, _env = runtime
    interpreter = client.binding.interpreter
    assert interpreter
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    locked = {pkg["name"]: pkg["version"] for pkg in lock["package"]}
    driver = subprocess.run(
        [
            interpreter,
            "-I",
            "-c",
            "import importlib.metadata as m, psycopg2; print(m.version('psycopg2-binary'))",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if driver.returncode != 0 and not _required():
        pytest.skip(
            f"bound runtime {interpreter} has no postgres driver: it was not composed from "
            f"this checkout's uv.lock; {ENV_REQUIRED}=1 (memory-cross-repo) enforces it"
        )
    assert driver.returncode == 0, driver.stderr
    assert driver.stdout.strip() == locked["psycopg2-binary"]

    _assert_postgres_refused(
        interpreter,
        tmp_path / "unreachable",
        _cursor_door("postgres-refusal-proof"),
        {"L9_MEMORY_STORE_BACKEND": "postgres", "L9_MEMORY_POSTGRES_DSN": _UNREACHABLE_DSN},
        "postgres connection failed",
    )


def test_postgres_selection_refuses_without_sqlite_fallback(runtime, tmp_path: Path) -> None:
    """Selecting the shared postgres store never degrades to a local ledger.

    Against the bound release: a missing or blank DSN stops the server before
    it serves anything, with no SQLite ledger; and a populated local ledger
    beside an empty postgres store is refused without the ADR-077
    acknowledgement, leaving the ledger untouched. Neither needs the driver.
    """

    import hashlib

    client, _env = runtime
    interpreter = client.binding.interpreter
    assert interpreter

    namespace = "postgres-refusal-proof"
    door = _cursor_door(namespace)
    for folder, dsn in (("missing-dsn", None), ("blank-dsn", "   ")):
        selection = {"L9_MEMORY_STORE_BACKEND": "postgres"}
        if dsn is not None:
            selection["L9_MEMORY_POSTGRES_DSN"] = dsn
        _assert_postgres_refused(
            interpreter, tmp_path / folder, door, selection, "l9_memory_postgres_dsn"
        )

    # A ledger this deployment really wrote, through the default backend.
    ledger_root = tmp_path / "ledger"
    session = _StdioSession(
        interpreter, _stdio_env(ledger_root, door), ledger_root, tmp_path / "ledger.err"
    )
    try:
        session.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "postgres-refusal", "version": "0"},
            },
        )
        session.notify("notifications/initialized")
        written = session.tool(
            "memory.write_agent",
            {
                "namespace": namespace,
                "content": "local ledger record that must stay where it is",
                "memory_class": "observation",
                "idempotency_key": "postgres-refusal-ledger",
                "repository": PROOF_REPOSITORY,
            },
        )
        assert "error" not in written, written.get("error")
    finally:
        session.close()
    ledgers = [name for name in _sqlite_files(ledger_root) if name.endswith(".sqlite3")]
    assert ledgers, "the default backend wrote no SQLite ledger"
    digests = {
        name: hashlib.sha256((ledger_root / name).read_bytes()).hexdigest() for name in ledgers
    }

    script = tmp_path / "transition.py"
    script.write_text(_TRANSITION_SCRIPT, encoding="utf-8")
    env = _stdio_env(
        ledger_root,
        {"L9_MEMORY_STORE_BACKEND": "postgres", "L9_MEMORY_POSTGRES_DSN": _UNREACHABLE_DSN},
    )
    assert "L9_MEMORY_ACKNOWLEDGE_BACKEND_TRANSITION" not in env
    result = subprocess.run(
        [interpreter, "-I", str(script)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ledger_root),
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    verdict = json.loads(result.stdout.strip().splitlines()[-1])
    assert verdict["refused"] is True, verdict
    assert "prior canonical ledger" in verdict["message"]
    assert _PG_SENTINEL not in result.stdout and _PG_SENTINEL not in result.stderr
    # The release's read-only ledger probe may leave SQLite's -wal/-shm read
    # sidecars; the ledger itself is byte-identical and nothing was appended.
    after = _sqlite_files(ledger_root)
    assert [name for name in after if name.endswith(".sqlite3")] == ledgers
    for name, digest in digests.items():
        assert hashlib.sha256((ledger_root / name).read_bytes()).hexdigest() == digest, name
        wal = ledger_root / f"{name}-wal"
        assert not wal.exists() or wal.stat().st_size == 0, wal

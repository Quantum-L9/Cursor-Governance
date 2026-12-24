"""Organization namespace (Memory ADR-111): CG's hook client and agent-write builder.

Agent and hook memory is one namespace, ``quantum-l9``; repository identity is the record's
``provenance.repository`` (``owner/name``), required by the server on every agent-lane and
hook-lane write. Operator ruling 2026-12-11: "I feel like namespace should be the org. And get
added once. Then repos get treated like you said."

Each test pins one clause of the CG-ORG-NS lane: the resolver collapse, ``repository`` on every
write, the envelope operations, filter-and-report, the ``-32010`` mapping, and
backward-compatible reads.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from ops.memory import agent_write as aw
from ops.memory import control_plane_client as cpc
from ops.memory import hosted_hook_transport as hht
from ops.memory import namespace_context as nc
from ops.memory import receipts
from ops.memory.search_identity import SearchRequest, verify_request_identity
from ops.secrets import provision_memory_hook_principal as principal

REPO = "Quantum-L9/Cursor-Governance"


def _git(path: Path, remote: str | None) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    if remote:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True)
    return path


# --- the resolver collapses to the organization namespace ------------------------------------


def test_the_organization_namespace_is_the_tenant_id() -> None:
    assert nc.ORG_NAMESPACE == "quantum-l9"


def test_every_repository_resolves_to_the_one_namespace_and_names_itself(tmp_path: Path) -> None:
    first = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    second = _git(tmp_path / "b", "git@github.com:Someone/Elsewhere.git")
    one = nc.resolve_namespace_context(first, env={})
    two = nc.resolve_namespace_context(second, env={})
    assert one.write_namespace_hint == two.write_namespace_hint == nc.ORG_NAMESPACE
    assert one.repository == REPO
    assert two.repository == "Someone/Elsewhere"


def test_the_shared_fan_in_is_not_requested(tmp_path: Path) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    context = nc.resolve_namespace_context(repo, env={})
    assert "l9-workspace" not in context.read_namespace_hints
    assert nc.shared_read_namespaces(nc.load_registry()) == ()


def test_old_per_repository_namespaces_stay_readable(tmp_path: Path) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    context = nc.resolve_namespace_context(repo, env={})
    assert context.read_namespace_hints[0] == nc.ORG_NAMESPACE
    assert context.legacy_namespace == "cursor-governance"
    assert "cursor-governance" in context.read_namespace_hints
    # Read-only history: never a write target.
    assert context.write_namespace_hint != context.legacy_namespace


def test_an_unregistered_repository_still_writes_to_the_org_namespace(tmp_path: Path) -> None:
    repo = _git(tmp_path / "x", "git@github.com:Someone/My_Mystery.Repo.git")
    context = nc.resolve_namespace_context(repo, env={})
    assert context.write_namespace_hint == nc.ORG_NAMESPACE
    assert context.repository == "Someone/My_Mystery.Repo"
    assert context.legacy_namespace == "someone-my-mystery-repo"


def test_the_registry_names_the_repository_when_there_is_no_remote(tmp_path: Path) -> None:
    registry = {
        "forbidden_groups": ["main"],
        "repos": {
            "cursor-governance": {
                "github": REPO,
                "path_hints": ["Cursor-Governance"],
            }
        },
    }
    repo = _git(tmp_path / "Cursor-Governance", None)
    context = nc.resolve_namespace_context(repo, registry=registry, env={})
    assert context.repository == REPO
    assert context.write_namespace_hint == nc.ORG_NAMESPACE


def test_no_repository_means_no_write_hint_not_a_guess(tmp_path: Path) -> None:
    registry = {
        "forbidden_groups": ["main"],
        "repos": {"nameless": {"path_hints": ["nameless"]}},
    }
    repo = _git(tmp_path / "nameless", None)
    context = nc.resolve_namespace_context(repo, registry=registry, env={})
    assert context.repository is None
    assert context.write_namespace_hint is None
    assert any("repository identity unresolved" in w for w in context.warnings)


def test_an_explicit_request_stays_the_operators_but_still_names_the_repository(
    tmp_path: Path,
) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    context = nc.resolve_namespace_context(repo, explicit="cursor-governance", env={})
    assert context.write_namespace_hint == "cursor-governance"
    assert context.repository == REPO


def test_an_explicit_request_for_the_org_namespace_is_never_a_contradiction(
    tmp_path: Path,
) -> None:
    """The organization namespace is every repository's: asking for it names no other repo."""
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    context = nc.resolve_namespace_context(repo, explicit=nc.ORG_NAMESPACE, env={})
    assert context.method == nc.METHOD_EXPLICIT
    assert context.write_namespace_hint == nc.ORG_NAMESPACE
    assert not any("contradicts" in w for w in context.warnings)
    assert context.repository == REPO
    # The old per-repository namespace stays readable, as without the request.
    assert context.legacy_namespace == "cursor-governance"
    assert "cursor-governance" in context.read_namespace_hints
    # The same request through the environment resolves identically.
    from_env = nc.resolve_namespace_context(repo, env={nc.ENV_NAMESPACE_REQUEST: nc.ORG_NAMESPACE})
    assert from_env.write_namespace_hint == nc.ORG_NAMESPACE


def test_a_request_for_another_repositorys_namespace_is_still_a_contradiction(
    tmp_path: Path,
) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    context = nc.resolve_namespace_context(repo, explicit="pr-repair", env={})
    assert context.write_namespace_hint is None
    assert any("contradicts" in w for w in context.warnings)


def test_selected_roots_are_told_apart_by_repository_not_namespace(tmp_path: Path) -> None:
    clone = _git(tmp_path / "Cursor-Governance", "https://github.com/Quantum-L9/Cursor-Governance")
    worktree = tmp_path / "Cursor-Governance-wt"
    subprocess.run(
        ["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@t"]
        + ["commit", "-q", "--allow-empty", "-m", "init"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(clone), "worktree", "add", "-q", "--detach", str(worktree)],
        check=True,
    )
    _git(tmp_path / "Other", "git@github.com:Someone/Other.git")
    found = nc.resolve_workspace_namespaces(tmp_path, cap=5)
    repositories = [repo for _, repo in found.repositories]
    # Every root shares the org namespace, so a second checkout of one repository must be
    # caught by identity, not by namespace: it never takes a slot.
    assert sorted(repositories) == ["Quantum-L9/Cursor-Governance", "Someone/Other"]
    assert (str(worktree), nc.DROPPED_DUPLICATE_NAMESPACE) in found.excluded


# --- provenance.repository on every write -----------------------------------------------------


def test_the_agent_builder_requires_and_carries_the_repository() -> None:
    payload = aw.build(
        namespace=nc.ORG_NAMESPACE,
        repository=REPO,
        memory_class="decision",
        content="Agent memory is one organization namespace and repository is provenance",
        agent_id="claude-code",
        tags=["adr-111"],
    )
    assert payload["namespace"] == nc.ORG_NAMESPACE
    assert payload["repository"] == REPO
    assert aw.SCHEMA_ID == "l9.agent_memory_write.v3"
    assert "repository" in aw.REQUIRED


@pytest.mark.parametrize("bad", ["", "Cursor-Governance", "https://github.com/a/b", "a/b/c"])
def test_the_agent_builder_refuses_a_repository_that_is_not_owner_name(bad: str) -> None:
    with pytest.raises(aw.AgentWriteError):
        aw.build(
            namespace=nc.ORG_NAMESPACE,
            repository=bad,
            memory_class="decision",
            content="Agent memory is one organization namespace and repository is provenance",
            agent_id="claude-code",
            tags=["adr-111"],
        )


def test_one_fact_about_two_repositories_is_two_records() -> None:
    same = "Agent memory is one organization namespace and repository is provenance"
    key = {
        r: aw.fact_key(nc.ORG_NAMESPACE, "decision", same, r)
        for r in (REPO, "Quantum-L9/l9-graphiti-memory")
    }
    assert len(set(key.values())) == 2


def test_hosted_write_and_close_require_repository() -> None:
    with pytest.raises(hht.HostedRefused, match="repository"):
        hht.hosted_arguments("write", {"namespace": nc.ORG_NAMESPACE, "content": "x"})
    with pytest.raises(hht.HostedRefused, match="repository"):
        hht.hosted_arguments("close", {"namespace": nc.ORG_NAMESPACE, "summary": "s"})
    write = {"namespace": nc.ORG_NAMESPACE, "repository": REPO, "content": "x"}
    close = {"namespace": nc.ORG_NAMESPACE, "repository": REPO, "summary": "s"}
    assert hht.hosted_arguments("write", write) == write
    assert hht.hosted_arguments("close", close) == close


def test_the_client_resolves_the_repository_from_the_workspace(tmp_path: Path) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    assert cpc._repository_of(repo) == REPO
    assert cpc._repository_of(repo, "Someone/Else") == "Someone/Else"
    assert cpc._repository_of(_git(tmp_path / "b", None)) is None


def test_a_parked_record_without_repository_is_stamped_at_drain(tmp_path: Path) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    entry = {"arguments": {"namespace": nc.ORG_NAMESPACE, "content": "x"}}
    stamped = hht._with_repository("write", entry, repo)
    assert stamped["repository"] == REPO
    # A record that already names its repository is never rewritten, and a read is untouched.
    named = {"arguments": {"namespace": "n", "content": "x", "repository": "A/b"}}
    assert hht._with_repository("write", named, repo)["repository"] == "A/b"
    assert "repository" not in hht._with_repository("ingest_candidate", entry, repo)
    # No resolvable repository: nothing is guessed, the hosted door's refusal is the verdict.
    assert "repository" not in hht._with_repository("write", entry, _git(tmp_path / "b", None))


# --- the hook principal's envelope ------------------------------------------------------------


def test_the_envelope_adds_reads_and_applies_on_the_org_namespace() -> None:
    envelope = principal.ENVELOPE
    # The hook is granted what its hosted transport can call, and nothing else
    # (CANONICAL_LAW HOOK_PRINCIPAL_FIVE_OPERATIONS_V1). Either side growing alone fails.
    assert sorted(envelope["operations"]) == sorted(hht.HOSTED_TOOLS)
    # The post-publish governance handoff is written as this class.
    assert "observation" in envelope["record_classes"]
    assert envelope["read_namespaces"] == [nc.ORG_NAMESPACE]
    assert envelope["write_namespaces"] == [nc.ORG_NAMESPACE]
    assert principal.ORG_NAMESPACE == nc.ORG_NAMESPACE


# --- filter-and-report ------------------------------------------------------------------------


def _search_raw(**extra: Any) -> dict[str, Any]:
    return {
        "receipt_id": "r-1",
        "status": "complete",
        "query": "q",
        "namespaces_authorized": [nc.ORG_NAMESPACE],
        "hits": [],
        **extra,
    }


def test_a_read_reports_the_namespaces_it_refused_without_failing() -> None:
    raw = _search_raw(namespaces_refused=["l9-workspace"])
    receipt = receipts.SearchReceipt.parse(raw)
    assert receipt.namespaces_refused == ("l9-workspace",)
    assert receipt.namespaces_authorized == (nc.ORG_NAMESPACE,)
    # An older release reports no refusal list: absent is empty, never an error.
    assert receipts.SearchReceipt.parse(_search_raw()).namespaces_refused == ()


def test_the_outcome_keeps_the_refused_namespaces_as_evidence() -> None:
    assert cpc._reported({"namespaces_refused": ["a", "b"]}, "namespaces_refused") == ["a", "b"]
    assert cpc._reported({}, "namespaces_refused") == []
    assert cpc._reported(None, "namespaces_refused") == []
    assert cpc._reported({"namespaces_refused": "a"}, "namespaces_refused") == []


def test_legacy_alias_namespaces_are_not_a_contradicted_search() -> None:
    receipt = receipts.SearchReceipt.parse(
        _search_raw(
            namespaces_authorized=[nc.ORG_NAMESPACE, "cursor-governance", "l9-ci-core"],
            query="q",
        )
    )
    request = SearchRequest(
        query="q", namespaces=(nc.ORG_NAMESPACE,), tags=(), limit=5, memory_classes=()
    )
    identity = verify_request_identity(request, receipt, requested_namespaces=(nc.ORG_NAMESPACE,))
    assert "namespaces" not in identity.mismatched


def test_the_alias_never_reaches_the_topology_family() -> None:
    receipt = receipts.SearchReceipt.parse(
        _search_raw(namespaces_authorized=[nc.ORG_NAMESPACE, "l9.constellation/x"])
    )
    request = SearchRequest(
        query="q", namespaces=(nc.ORG_NAMESPACE,), tags=(), limit=5, memory_classes=()
    )
    identity = verify_request_identity(request, receipt, requested_namespaces=(nc.ORG_NAMESPACE,))
    assert "namespaces" in identity.mismatched


# --- -32010 AuthorizationError -> UNAUTHORIZED_NAMESPACE -------------------------------------


def test_an_authorization_error_is_unauthorized_namespace_everything_else_rejected() -> None:
    assert cpc._refusal_status("AuthorizationError") is cpc.OutcomeStatus.UNAUTHORIZED_NAMESPACE
    assert cpc._refusal_status(None) is cpc.OutcomeStatus.REJECTED
    assert cpc._refusal_status("ValidationError") is cpc.OutcomeStatus.REJECTED


@pytest.mark.parametrize(
    "error",
    [
        {"code": -32010, "message": "no"},
        {"code": -32602, "message": "no", "data": {"type": "AuthorizationError"}},
    ],
)
def test_the_transport_recognizes_an_authorization_error(error: dict[str, Any]) -> None:
    assert hht._is_authorization_error(error) is True


@pytest.mark.parametrize("error", [{"code": -32602, "message": "bad"}, "boom", None])
def test_the_transport_does_not_call_other_errors_authorization(error: Any) -> None:
    assert hht._is_authorization_error(error) is False


def test_a_hosted_write_refused_as_unauthorized_carries_the_error_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = hht.HostedHookTransport.__new__(hht.HostedHookTransport)
    transport._clock = lambda: 0.0  # type: ignore[attr-defined]

    def refuse(_tool: str, _arguments: Any) -> dict[str, Any]:
        raise hht.HostedUnauthorized("JSON-RPC error -32010: may not write 'x'")

    monkeypatch.setattr(transport, "_call", refuse, raising=False)
    result = transport.call(
        "write", {"namespace": "x", "repository": REPO, "content": "c", "memory_class": "meta"}
    )
    assert result.refused
    assert result.error_type == "AuthorizationError"
    assert "-32010" in (result.reason or "")


# --- every relay entry names its repository (Memory ADR-111) ----------------------------------


def _relay_client() -> cpc.MemoryControlPlaneClient:
    """A client with only what ``_enqueue`` touches; the outcome is not under test."""

    client = cpc.MemoryControlPlaneClient.__new__(cpc.MemoryControlPlaneClient)
    client.surface = "claude-session-end"  # type: ignore[attr-defined]
    client.envelope = None  # type: ignore[attr-defined]
    client._records_committed = 0  # type: ignore[attr-defined]
    client._outcome = lambda *_a, **_k: None  # type: ignore[method-assign,assignment]
    return client


def _candidate() -> dict[str, Any]:
    return {"source": {"namespace": nc.ORG_NAMESPACE}, "knowledge": {"primary_class": "episodic"}}


@pytest.mark.parametrize(
    ("operation", "arguments"),
    [
        ("write", {"namespace": nc.ORG_NAMESPACE, "content": "x", "memory_class": "meta"}),
        ("close", {"namespace": nc.ORG_NAMESPACE, "summary": "s"}),
        ("ingest_candidate", {"candidate": _candidate()}),
    ],
)
def test_every_relay_entry_carries_the_repository(
    tmp_path: Path, operation: str, arguments: dict[str, Any]
) -> None:
    from ops.memory import relay

    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    _relay_client()._enqueue(
        operation, workspace=str(repo), arguments=arguments, namespaces=(nc.ORG_NAMESPACE,)
    )
    (entry,) = relay.pending(repo)
    sent = entry["arguments"]
    named = sent["candidate"]["source"] if operation == "ingest_candidate" else sent
    assert named["repository"] == REPO


def test_a_relay_entry_that_names_its_repository_is_not_rewritten(tmp_path: Path) -> None:
    from ops.memory import relay

    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    _relay_client()._enqueue(
        "write",
        workspace=str(repo),
        arguments={"namespace": nc.ORG_NAMESPACE, "content": "x", "repository": "A/b"},
        namespaces=(nc.ORG_NAMESPACE,),
    )
    assert relay.pending(repo)[0]["arguments"]["repository"] == "A/b"


def test_the_drain_stamps_a_parked_candidate_too(tmp_path: Path) -> None:
    repo = _git(tmp_path / "a", "git@github.com:Quantum-L9/Cursor-Governance.git")
    entry = {"arguments": {"candidate": _candidate()}}
    stamped = hht._with_repository("ingest_candidate", entry, repo)
    assert stamped["candidate"]["source"]["repository"] == REPO
    # Nothing resolvable: nothing guessed.
    assert (
        hht._with_repository("ingest_candidate", entry, _git(tmp_path / "b", None))
        == entry["arguments"]
    )

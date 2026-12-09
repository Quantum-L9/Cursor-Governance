"""PE-STACK-BASE-HOST: the stack base is resolved on the host, never inside the container.

The PEC container holds no GitHub credential, so ``campaign_stack.resolve_stack``
(a REST GET of the declared pull request through ``gh``) cannot run there: a
stacked campaign failed at arm, or a target had to waive PR_OVERLAP to get
past it. The host, which holds the credential, resolves ``STACK_ON`` /
``targets[].base_ref`` to the exact PR head and branch while it plans the run,
and passes that record into the container as ``PEC_STACK_BASE``. Inside, the
runner binds the campaign to that record and makes no GitHub call. A record
that does not match the declaration is refused, never silently used.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PE = REPO_ROOT / "environment" / "program-execution"
TARGET_REPO = "Quantum-L9/constellation-topology"
SHA = "a" * 40


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


stack = _load("pe_stack_base_host_stack", PE / "scripts" / "campaign_stack.py")
pec = _load("pe_stack_base_host_container", PE / "container" / "pec_container.py")
runner = _load("pe_stack_base_host_runner", PE / "scripts" / "run_campaign.py")


def _pull(number: int = 12, sha: str = SHA, ref: str = "feat/base") -> dict[str, Any]:
    return {
        "number": number,
        "state": "open",
        "head": {"sha": sha, "ref": ref, "repo": {"full_name": TARGET_REPO}},
    }


def _source(**target: Any) -> dict[str, Any]:
    return {"targets": [{"id": "T1", "repository_id": TARGET_REPO, **target}]}


def _host_record(stack_on: str | None = "12", **target: Any) -> dict[str, Any]:
    declaration = stack.declared_stack(_source(**target), stack_on)
    return stack.resolve_stack(declaration, read_pull_request=lambda repo, n: _pull(n))


def _no_github(*_args: Any, **_kwargs: Any) -> Any:
    raise AssertionError("the container must not call GitHub to resolve the stack base")


# -- the host record -----------------------------------------------------------


def test_a_host_record_resolves_the_declaration_it_was_made_for() -> None:
    record = _host_record(base_ref="pull/12/head")
    resolver = stack.host_resolver(json.dumps(record))
    declaration = stack.declared_stack(_source(base_ref="pull/12/head"))
    resolved = resolver(declaration)
    assert (resolved["pull_request"], resolved["head_ref"], resolved["base_sha"]) == (
        12,
        "feat/base",
        SHA,
    )


@pytest.mark.parametrize(
    ("declared", "repository"),
    [("pull/13/head", TARGET_REPO), ("pull/12/head", "Quantum-L9/other")],
)
def test_a_host_record_for_another_base_is_refused(declared: str, repository: str) -> None:
    resolver = stack.host_resolver(json.dumps(_host_record()))
    declaration = {"declared": declared, "repository_id": repository, "kind": "pull"}
    with pytest.raises(stack.StackError) as caught:
        resolver(declaration)
    assert caught.value.code == "STACK_BASE_HOST_MISMATCH"


@pytest.mark.parametrize("raw", ["", "not json", "{}", json.dumps({"schema": "x"})])
def test_a_malformed_host_record_fails_closed(raw: str) -> None:
    with pytest.raises(stack.StackError) as caught:
        stack.host_resolver(raw)
    assert caught.value.code == "STACK_BASE_HOST_RECORD_INVALID"


# -- the host plans the run with the resolved base -------------------------------------


def _plan(tmp_path: Path, environ: dict[str, str], source: dict[str, Any], resolver: Any):
    ws = tmp_path / "ws"
    (ws / ".git").mkdir(parents=True, exist_ok=True)
    campaign = tmp_path / "CAMPAIGN_SOURCE.yaml"
    campaign.write_text(json.dumps(source), encoding="utf-8")
    config = pec.load_config(pec.DEFAULT_CONFIG)
    return pec.build_plan(
        config,
        campaign=campaign,
        workspace=ws,
        workers=None,
        environ={"PATH": os.environ.get("PATH", ""), **environ},
        stack_resolver=resolver,
    )


def test_the_host_passes_the_resolved_stack_base_into_the_container(tmp_path: Path) -> None:
    calls: list[dict[str, Any]] = []

    def resolver(declaration: dict[str, Any]) -> dict[str, Any]:
        calls.append(dict(declaration))
        return stack.resolve_stack(declaration, read_pull_request=lambda repo, n: _pull(n))

    plan = _plan(tmp_path, {"STACK_ON": "12"}, _source(), resolver)
    assert [call["declared"] for call in calls] == ["pull/12/head"]
    record = json.loads(plan.container_env[stack.HOST_RECORD_ENV])
    assert (record["pull_request"], record["base_sha"], record["head_ref"]) == (
        12,
        SHA,
        "feat/base",
    )
    assert "STACK_BASE" not in " ".join(item["code"] for item in plan.blockers)


def test_an_unstacked_campaign_resolves_nothing(tmp_path: Path) -> None:
    plan = _plan(tmp_path, {}, _source(), _no_github)
    assert stack.HOST_RECORD_ENV not in plan.container_env


def test_a_base_the_host_cannot_resolve_blocks_the_run(tmp_path: Path) -> None:
    def resolver(_declaration: dict[str, Any]) -> dict[str, Any]:
        error = pec._stack_module().StackError
        raise error("STACK_BASE_NOT_OPEN", "Quantum-L9/x#12 is 'closed', not open")

    plan = _plan(tmp_path, {"STACK_ON": "12"}, _source(), resolver)
    assert "STACK_BASE_NOT_OPEN" in [item["code"] for item in plan.blockers]
    assert stack.HOST_RECORD_ENV not in plan.container_env


# -- the container binds to it without GitHub ------------------------------------------


@pytest.mark.parametrize(
    ("stack_on", "target"),
    [("12", {}), (None, {"base_ref": "pull/12/head"})],
    ids=["STACK_ON", "base_ref"],
)
def test_the_container_binds_the_host_record_without_calling_github(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stack_on: str | None, target: dict[str, Any]
) -> None:
    record = _host_record(stack_on, **target)
    module = runner.campaign_stack_module()
    monkeypatch.setattr(module, "read_pull", _no_github)
    monkeypatch.setattr(module, "read_open_pulls", _no_github)
    monkeypatch.delenv("STACK_ON", raising=False)
    monkeypatch.setenv(stack.HOST_RECORD_ENV, json.dumps(record))
    workspace = tmp_path / "pec"
    resolved = runner.campaign_stack_base(workspace, _source(**target))
    assert (resolved["pull_request"], resolved["base_sha"]) == (12, SHA)
    assert module.read_record(workspace)["base_sha"] == SHA


def test_the_container_refuses_a_host_record_for_a_different_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = runner.campaign_stack_module()
    monkeypatch.setattr(module, "read_pull", _no_github)
    monkeypatch.delenv("STACK_ON", raising=False)
    # Resolved for base_ref pull/12/head; the campaign now declares pull/13/head.
    host = _host_record(None, base_ref="pull/12/head")
    monkeypatch.setenv(stack.HOST_RECORD_ENV, json.dumps(host))
    with pytest.raises(runner.CampaignError) as caught:
        runner.campaign_stack_base(tmp_path / "pec", _source(base_ref="pull/13/head"))
    assert caught.value.error_code == "STACK_BASE_HOST_MISMATCH"


# -- a substituted or stale record never binds (M-FR01-017) ----------------------------


def _git(repo: Path, *args: str) -> str:
    import subprocess

    done = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True, timeout=60
    )
    return done.stdout.strip()


def _origin_with_pull(tmp_path: Path) -> tuple[Path, Path, str]:
    """A bare origin whose PR #12 head is branch feat/base, plus a clone of it."""
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    seed = tmp_path / "seed"
    _git(tmp_path, "clone", "-q", str(origin), str(seed))
    _git(seed, "config", "user.email", "t@example.invalid")
    _git(seed, "config", "user.name", "t")
    (seed / "README.md").write_text("base\n", encoding="utf-8")
    _git(seed, "add", "README.md")
    _git(seed, "commit", "-q", "-m", "base")
    _git(seed, "push", "-q", "origin", "HEAD:main")
    (seed / "feature.txt").write_text("pr 12\n", encoding="utf-8")
    _git(seed, "add", "feature.txt")
    _git(seed, "commit", "-q", "-m", "pr 12")
    head = _git(seed, "rev-parse", "HEAD")
    _git(seed, "push", "-q", "origin", "HEAD:refs/heads/feat/base", "HEAD:refs/pull/12/head")
    target = tmp_path / "target"
    _git(tmp_path, "clone", "-q", str(origin), str(target))
    return seed, target, head


def _record_at(sha: str) -> dict[str, Any]:
    record = stack.resolve_stack(
        stack.declared_stack(_source(), "12"),
        read_pull_request=lambda repo, n: _pull(n, sha=sha),
    )
    return {**record, "resolved_via": "host"}


def test_a_host_record_that_is_the_pr_head_verifies(tmp_path: Path) -> None:
    _seed, target, head = _origin_with_pull(tmp_path)
    stack.verify_host_record(target, _record_at(head))


def test_a_substituted_base_sha_is_refused(tmp_path: Path) -> None:
    _seed, target, head = _origin_with_pull(tmp_path)
    other = _git(target, "rev-parse", "origin/main")
    assert other != head
    with pytest.raises(stack.StackError) as caught:
        stack.verify_host_record(target, _record_at(other))
    assert caught.value.code == "STACK_BASE_HOST_STALE"


def test_a_record_the_pr_has_moved_past_is_refused(tmp_path: Path) -> None:
    seed, target, head = _origin_with_pull(tmp_path)
    (seed / "feature.txt").write_text("pr 12, moved\n", encoding="utf-8")
    _git(seed, "commit", "-q", "-am", "pr 12 moves")
    _git(seed, "push", "-q", "origin", "HEAD:refs/heads/feat/base", "+HEAD:refs/pull/12/head")
    with pytest.raises(stack.StackError) as caught:
        stack.verify_host_record(target, _record_at(head))
    assert caught.value.code == "STACK_BASE_HOST_STALE"


def test_an_unreachable_origin_leaves_the_record_unverified(tmp_path: Path) -> None:
    _seed, target, head = _origin_with_pull(tmp_path)
    _git(target, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    with pytest.raises(stack.StackError) as caught:
        stack.verify_host_record(target, _record_at(head))
    assert caught.value.code == "STACK_BASE_HOST_UNVERIFIED"


def test_the_container_marks_a_fresh_host_record_for_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = runner.campaign_stack_module()
    monkeypatch.setattr(module, "read_pull", _no_github)
    monkeypatch.delenv("STACK_ON", raising=False)
    monkeypatch.setenv(stack.HOST_RECORD_ENV, json.dumps(_host_record()))
    resolved = runner.campaign_stack_base(tmp_path / "pec", _source())
    assert resolved["resolved_via"] == "host"

"""P4a: a binding's status reader judges the binding whose views load, never another one.

Census finding F1 (campaign scu-2026-12): the coding-projection status reader verified its
hard-coded binding whatever binding the caller loaded views from, so a successor binding
could be reported with the @1 verdict while its own views loaded unverified. These tests
hold the reader to the binding it is given (``--binding``), refuse a bundle lock whose
profile ref is not the binding's, and hold host_binding to passing the entry's binding on
every coding-projection verification.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
for path in (REPO, REPO / "ops" / "autonomy"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import host_binding  # noqa: E402
import projection_mode  # noqa: E402

from ops.scripts import coding_projection_status as status  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is required")

# The classifier fixtures (synthetic authority + workspace) the existing consumer suite uses.
_SPEC = importlib.util.spec_from_file_location(
    "coding_projection_fixtures", REPO / "tests/test_coding_projection.py"
)
assert _SPEC and _SPEC.loader
fixtures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fixtures)

SUCCESSOR_REF = "l9.projection/coding-agent-execution@2"
SUCCESSOR = Path("governance/authority-bindings/coding-agent-execution-v2.yaml")
CODING_BINDING = REPO / status.BINDING_PATH


def _bound_repo(tmp_path: Path) -> tuple[Path, Path]:
    authority = fixtures.make_authority(tmp_path)
    bundle = fixtures.pack.build_bundle(authority, tmp_path / "bundle")
    return fixtures.make_workspace(tmp_path, authority, bundle), authority


def _successor(repo: Path, **bundle: str) -> Path:
    """A second v3 binding: another profile ref, otherwise the @1 binding's shape."""
    doc = yaml.safe_load((repo / status.BINDING_PATH).read_text())
    doc["upstream"]["profile_ref"] = SUCCESSOR_REF
    doc["bundle"].update(bundle)
    (repo / SUCCESSOR).write_text(yaml.safe_dump(doc, sort_keys=False))
    return SUCCESSOR


def _classify(repo: Path, authority: Path, **kwargs: Any) -> dict[str, Any]:
    return status.classify(repo_root=repo, authority_root=authority, workspace=None, **kwargs)


# --- status reader -------------------------------------------------------------------------


def test_the_default_binding_still_verifies_and_names_no_binding(tmp_path: Path) -> None:
    repo, authority = _bound_repo(tmp_path)
    result = _classify(repo, authority)
    assert result["status"] == "BOUND", result
    # No flag: the output shape is unchanged from main (no binding key).
    assert "binding" not in result


def test_a_successor_binding_is_never_given_the_at1_verdict(tmp_path: Path) -> None:
    repo, authority = _bound_repo(tmp_path)
    successor = _successor(repo)
    assert _classify(repo, authority)["status"] == "BOUND"
    judged = _classify(repo, authority, binding_path=successor)
    assert judged["binding"] == str(successor)
    assert judged["profile_ref"] == SUCCESSOR_REF
    assert judged["status"] == "BLOCKED", judged
    assert judged["detail"].startswith("PROFILE_REF_MISMATCH"), judged
    assert "l9.projection/coding-agent-execution@1" in judged["detail"]


def test_a_successor_binding_with_its_own_bundle_path_is_refused_by_name(tmp_path: Path) -> None:
    repo, authority = _bound_repo(tmp_path)
    successor = _successor(repo, path="generated/governance/coding_agent_execution_v2")
    judged = _classify(repo, authority, binding_path=successor)
    assert judged["binding"] == str(successor)
    assert judged["status"] == "BLOCKED", judged
    assert judged["status"] != projection_mode.ADMITTED


def test_a_lock_pinning_another_profile_ref_is_refused(tmp_path: Path) -> None:
    repo, authority = _bound_repo(tmp_path)
    lock_path = repo / fixtures.consumer.BUNDLE_PATH / "bundle.lock.json"
    lock = json.loads(lock_path.read_text())
    lock["projection_profile"]["ref"] = SUCCESSOR_REF
    lock_path.write_text(json.dumps(lock))
    result = _classify(repo, authority)
    assert result["status"] == "BLOCKED", result
    assert result["detail"] == (
        f"PROFILE_REF_MISMATCH: the bundle lock pins {SUCCESSOR_REF}, "
        "not this binding's l9.projection/coding-agent-execution@1"
    )
    # Never mapped onto an admitted verdict.
    assert projection_mode.coding_verdict(result)["status"] != projection_mode.ADMITTED


def test_cli_passes_the_binding_through(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    seen: dict[str, Any] = {}

    def fake(**kwargs: Any) -> dict[str, Any]:
        seen.update(kwargs)
        return {"status": "BOUND", "detail": "x", "binding": str(kwargs["binding_path"])}

    monkeypatch.setattr(status, "classify", fake)
    assert status.main(["--format", "json", "--binding", str(SUCCESSOR)]) == 0
    assert seen["binding_path"] == SUCCESSOR
    assert json.loads(capsys.readouterr().out)["binding"] == str(SUCCESSOR)
    assert status.main(["--format", "json"]) == 0
    assert seen["binding_path"] is None


# --- host_binding --------------------------------------------------------------------------


def _reader_stub(calls: list[list[str]], judged: str | None = None):
    def run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        binding = judged if judged is not None else cmd[cmd.index("--binding") + 1]
        report = {
            "status": "BOUND",
            "detail": "verified",
            "binding": binding,
            "admission": {"status": projection_mode.ADMITTED},
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(report), stderr="")

    return run


@pytest.mark.parametrize("host", ["claude-code", "manus"])
def test_host_binding_passes_the_entry_binding_on_every_call(
    host: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []
    monkeypatch.setattr(host_binding.subprocess, "run", _reader_stub(calls))
    monkeypatch.setattr(host_binding, "resolve_authority", lambda *_a: None)
    report = host_binding.evaluate(host, domains_only=True)
    contract = host_binding.load_contract(host_binding.contract_path(host))
    coding = [
        str(REPO / e["binding"])
        for e in contract["domains"]
        if e["activation"] == "always"
        and yaml.safe_load((REPO / e["binding"]).read_text()).get("schema")
        == projection_mode.CODING_BINDING_SCHEMA
    ]
    assert coding, "the host binds at least one coding-projection binding"
    assert [c[c.index("--binding") + 1] for c in calls] == coding
    assert all("--binding" in c for c in calls)
    for record in report["domains"]:
        if record.get("status") == projection_mode.ADMITTED:
            assert record["judged_binding"] in coding


def test_host_binding_verifies_a_successor_against_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = yaml.safe_load(CODING_BINDING.read_text())
    doc["upstream"]["profile_ref"] = SUCCESSOR_REF
    successor = tmp_path / "coding-agent-execution-v2.yaml"
    successor.write_text(yaml.safe_dump(doc, sort_keys=False))
    calls: list[list[str]] = []
    monkeypatch.setattr(host_binding.subprocess, "run", _reader_stub(calls))
    verdict = host_binding.run_verifier(successor, None)
    assert calls[0][calls[0].index("--binding") + 1] == str(successor)
    assert verdict["binding"] == str(successor)


def test_host_binding_refuses_a_verdict_about_another_binding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = yaml.safe_load(CODING_BINDING.read_text())
    doc["upstream"]["profile_ref"] = SUCCESSOR_REF
    successor = tmp_path / "coding-agent-execution-v2.yaml"
    successor.write_text(yaml.safe_dump(doc, sort_keys=False))
    calls: list[list[str]] = []
    # A reader that ignored --binding and judged the @1 binding instead.
    monkeypatch.setattr(
        host_binding.subprocess, "run", _reader_stub(calls, judged=str(CODING_BINDING))
    )
    verdict = host_binding.run_verifier(successor, None)
    assert verdict["status"] == "BLOCKED"
    assert verdict["reason"].startswith("BINDING_NOT_JUDGED")
    assert verdict["binding"] == str(successor)


def test_host_binding_leaves_domain_bindings_to_the_shared_reader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[Path] = []

    def shared(binding: Path, _root: Path | None) -> dict[str, Any]:
        seen.append(binding)
        return {"status": projection_mode.ADMITTED, "reason": "ADMITTED"}

    monkeypatch.setattr(projection_mode, "run_verifier", shared)
    domain = REPO / "governance/projection-bindings/architecture.yaml"
    assert host_binding.run_verifier(domain, None)["status"] == projection_mode.ADMITTED
    assert seen == [domain]

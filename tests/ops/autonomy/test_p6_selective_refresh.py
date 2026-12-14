"""Lane scu-P6: selective refresh of verified projections (l9.pattern/session-projection-cache@1).

Quantum-L9/.github semantics/architecture_patterns.yaml @ 7ed3ac561c24 (line 560):
``ValidProjection iff GoverningInputDigests == ProjectionInputDigests``; guarantees
``cache_correctness_does_not_depend_on_ttl``, ``changed_governing_input_yields_new_digest``,
``cache_has_zero_authority``.

Applied through the existing run-scoped ``VerdictMemo``
(``ops/scripts/projection_verdict_reuse.py``, CTO directives D8/D9: nothing persisted beyond one
process) and the real ``ProjectionMode.evaluate``. A fixture repository with one three-binding
mode stands in for the governance tree; the verifier is a deterministic fake that counts calls.
Everything between them (key, memo, evaluate) is the real code.

1. unchanged governing input digests are reused without re-running the verifier;
2. changing one input digest re-verifies exactly the affected component and no other;
3. validity is digest equality only, never age;
4. a valid cached verdict satisfies neither authorization to consume nor mission suitability.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "ops" / "autonomy") not in sys.path:
    sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
import projection_mode as pm  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "projection_verdict_reuse_p6", ROOT / "ops" / "scripts" / "projection_verdict_reuse.py"
)
assert _SPEC is not None and _SPEC.loader is not None
reuse = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = reuse
_SPEC.loader.exec_module(reuse)

ADMITTED = "ADMITTED_AND_CURRENT"
MODE = "p6fix"
SID = "p6-session"
NAMES = ("x", "y", "z")


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def advance(authority: Path, message: str) -> None:
    (authority / "law.txt").write_text(message)
    git(authority, "add", "-A")
    git(authority, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", message)
    git(authority, "update-ref", "refs/remotes/origin/main", "HEAD")


class CountingVerify:
    """Deterministic stand-in for ``run_verifier``: every binding verifies ADMITTED."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, binding: Path, authority_root: Path | None) -> dict[str, Any]:
        self.calls.append(binding.stem)
        return {"status": ADMITTED, "reason": f"fixture {binding.stem}"}


def _bundle(root: Path, name: str) -> None:
    bundle = root / f"generated/governance/{name}"
    (bundle / "projections").mkdir(parents=True)
    (bundle / "bundle.lock.json").write_text(json.dumps({"lock": name}))
    (bundle / "composed.json").write_text(json.dumps({"composed": name}))
    (bundle / "projections/a.projection.json").write_text(json.dumps({"payload": name}))
    binding = {
        "input": {
            "authority": {"projection_profile_ref": f"l9.projection/{name}@1"},
            "bundle": {
                "path": f"generated/governance/{name}",
                "lock": "bundle.lock.json",
                "composed_view": "composed.json",
            },
            "verifier": "skills/v/scripts/verify.py",
            "shared_verifier": "skills/core/scripts/shared.py",
        }
    }
    path = root / f"governance/projection-bindings/{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(binding))


def _contract(root: Path, names: tuple[str, ...]) -> None:
    path = root / f"governance/{MODE}-mode/MODE.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {
        "schema": f"l9.cursor-governance.{MODE}-mode/v1",
        "activation": {"default": False, "always_enabled": False},
        "selection": {
            "status": "complete",
            "projections": [
                {
                    "ref": f"l9.projection/{n}@1",
                    "binding": f"governance/projection-bindings/{n}.yaml",
                    "required": True,
                }
                for n in names
            ],
        },
    }
    path.write_text(yaml.safe_dump(doc, sort_keys=False))


@pytest.fixture
def authority(tmp_path: Path) -> Path:
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    advance(root, "law v1")
    return root


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, authority: Path) -> Path:
    root = tmp_path / "repo"
    for rel in (
        "skills/v/scripts/verify.py",
        "skills/core/scripts/shared.py",
        "tools/authority/verify_coding_projection.py",
        "skills/l9-coding-agent/scripts/verify_canonical_binding.py",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("# verifier v1\n")
    for name in NAMES:
        _bundle(root, name)
    _contract(root, NAMES)
    monkeypatch.setattr(pm, "REPO", root)
    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    return root


@pytest.fixture
def workspace(tmp_path: Path, repo: Path) -> Path:
    ws = tmp_path / "workspace"
    pm.ProjectionMode(MODE).request(ws, session_id=SID)
    return ws


def _evaluate(workspace: Path, verify: Any, session_id: str = SID) -> dict[str, Any]:
    return pm.ProjectionMode(MODE).evaluate(workspace, verify=verify, session_id=session_id)


def _loaded(report: dict[str, Any]) -> list[str]:
    return [item["ref"] for item in report["load"]]


# --- 1. unchanged governing inputs are reused --------------------------------------------


def test_1_unchanged_inputs_are_reused_without_rerunning_the_verifier(
    workspace: Path,
) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    first = _evaluate(workspace, verify)
    second = _evaluate(workspace, verify)
    assert first["mode"] == second["mode"] == "ACTIVE"
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    # Verifiers run concurrently (LCTO-FAST-LOAD): each runs once, in no fixed order.
    assert sorted(fake.calls) == sorted(NAMES)
    assert memo.tally() == {"cold": 3, "reused": 3}


# --- 2. one changed input re-verifies exactly the affected component ----------------------


@pytest.mark.parametrize("change", ["component", "lock", "composed_view", "binding"])
def test_2_one_changed_input_reverifies_exactly_that_component(
    repo: Path, workspace: Path, change: str
) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    _evaluate(workspace, verify)
    bundle = repo / "generated/governance/y"
    binding = repo / "governance/projection-bindings/y.yaml"
    {
        "component": lambda: (bundle / "projections/a.projection.json").write_text("{}"),
        "lock": lambda: (bundle / "bundle.lock.json").write_text("{}"),
        "composed_view": lambda: (bundle / "composed.json").write_text("{}"),
        "binding": lambda: binding.write_text(binding.read_text() + "# edit\n"),
    }[change]()
    fake.calls.clear()
    report = _evaluate(workspace, verify)
    assert report["mode"] == "ACTIVE"
    assert fake.calls == ["y"]
    assert memo.tally() == {"cold": 4, "reused": 2}


def test_2_an_input_every_component_shares_reverifies_every_component(
    authority: Path, workspace: Path
) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    _evaluate(workspace, verify)
    advance(authority, "law v2")
    fake.calls.clear()
    _evaluate(workspace, verify)
    # Verifiers run concurrently (LCTO-FAST-LOAD): each runs once, in no fixed order.
    assert sorted(fake.calls) == sorted(NAMES)


# --- 3. validity is digest equality, never age --------------------------------------------


def test_3_an_entry_old_by_any_clock_but_digest_equal_is_valid(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    _evaluate(workspace, verify)
    later = time.time() + 10 * 365 * 24 * 3600
    monkeypatch.setattr(time, "time", lambda: later)
    monkeypatch.setattr(time, "monotonic", lambda: later)
    fake.calls.clear()
    _evaluate(workspace, verify)
    assert fake.calls == []


def test_3_an_entry_fresh_by_any_clock_but_digest_different_is_not_valid(
    repo: Path, workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    frozen = time.time()
    monkeypatch.setattr(time, "time", lambda: frozen)
    monkeypatch.setattr(time, "monotonic", lambda: frozen)
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    _evaluate(workspace, verify)
    (repo / "generated/governance/x/projections/a.projection.json").write_text('{"p": 2}')
    fake.calls.clear()
    _evaluate(workspace, verify)
    assert fake.calls == ["x"]


def test_3_the_key_carries_digests_and_no_time(repo: Path, authority: Path) -> None:
    key = reuse.reuse_key(
        repo / "governance/projection-bindings/x.yaml", authority, MODE, CountingVerify()
    )
    assert key is not None
    assert set(key) == {
        "schema",
        "mode",
        "verify",
        "verify_source",
        "authority_revision",
        "binding",
        "bundle",
        "verifier_code",
    }
    digests = [
        *key["binding"].values(),
        *key["bundle"].values(),
        *key["verifier_code"].values(),
        *key["verify_source"].values(),
    ]
    assert all(d.startswith("sha256:") for d in digests)


# --- 4. a cached verdict grants neither authorization nor suitability ----------------------


def test_4_a_warm_cache_does_not_authorize_another_session(workspace: Path) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    assert _evaluate(workspace, verify)["mode"] == "ACTIVE"
    report = _evaluate(workspace, verify, session_id="another-session")
    assert report["mode"] == "OFF"
    assert report["reason"] == "REQUESTED_IN_ANOTHER_SESSION"
    assert "load" not in report


def test_4_a_warm_cache_does_not_survive_a_changed_mode_contract(
    repo: Path, workspace: Path
) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    _evaluate(workspace, verify)
    _contract(repo, ("x", "y"))
    report = _evaluate(workspace, verify)
    assert report["mode"] == "STALE"
    assert report["reason"] == "MODE_CONTRACT_CHANGED_SINCE_REQUEST"


def test_4_a_cached_verdict_never_makes_an_unselected_projection_suitable(
    repo: Path, workspace: Path
) -> None:
    fake, memo = CountingVerify(), reuse.VerdictMemo()
    verify = memo.wrap(MODE, fake)
    _evaluate(workspace, verify)  # warms x, y and z
    _contract(repo, ("x", "y"))
    pm.ProjectionMode(MODE).request(workspace, session_id=SID)
    fake.calls.clear()
    report = _evaluate(workspace, verify)
    assert report["mode"] == "ACTIVE"
    assert _loaded(report) == ["l9.projection/x@1", "l9.projection/y@1"]
    assert fake.calls == []
    assert memo.tally()["reused"] == 2


def test_4_a_failing_verdict_is_never_stored_so_it_cannot_authorize_later(
    workspace: Path,
) -> None:
    calls: list[str] = []

    def blocked_then_admitted(binding: Path, root: Path | None) -> dict[str, Any]:
        calls.append(binding.stem)
        status = "BLOCKED" if binding.stem == "z" else ADMITTED
        return {"status": status, "reason": "fixture"}

    memo = reuse.VerdictMemo()
    verify = memo.wrap(MODE, blocked_then_admitted)
    assert _evaluate(workspace, verify)["mode"] == "BLOCKED"
    calls.clear()
    assert _evaluate(workspace, verify)["mode"] == "BLOCKED"
    assert calls == ["z"]

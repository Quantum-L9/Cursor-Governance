"""CNV17-REBIND-PRESTAGE: the evidence-provenance domain survives CNV-17 by a bundle rebind.

CNV-17 (Quantum-L9/.github v3.57.0, #369) adds ``artifacts.product_authored_source`` to
``semantics/artifact_model.yaml``. ``l9.projection/evidence-provenance@1`` selects
``$.artifacts``, so a bundle cut before CNV-17 goes STALE (``SOURCE_DIGEST_NOT_CURRENT``,
``content changed under $.artifacts``). The profile, its composition, their digests and every
selector are unchanged, so the rebind is a regeneration at the new authority revision, which
lives in one place, ``bundle.lock.json`` ``authority.revision``. Lane spec:
docs/campaigns/convergence-12-10/lanes/CNV17-REBIND-PRESTAGE.md.

1. The committed bundle carries the CNV-17 member and is no longer the pre-rebind cut.
2. The evidence-provenance domain loads, with that member, in every mode that binds it:
   /architect, /lcto and /planner (one shared ``ProjectionMode`` loader).
3. The pre-rebind lock is STALE against a CNV-17-shaped change, and the rebound lock is current,
   in the real ``selection_currency`` over a hermetic git authority that carries ``.github``'s
   own selector evaluator (the vendored parity fixture). No network and no live authority.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import architect_mode  # noqa: E402
import cto_mode  # noqa: E402
import planner_mode  # noqa: E402
import projection_mode  # noqa: E402

EP = "l9.projection/evidence-provenance@1"
EP_COMPOSE = "l9.compose/evidence-provenance@1"
BINDING = REPO / "governance/projection-bindings/evidence-provenance.yaml"
BUNDLE = REPO / "generated/governance/domain_evidence_provenance"
SOURCE_REF = "l9.source/artifact-model@1"
MEMBER = "product_authored_source"
# The pre-rebind cut (Quantum-L9/.github acbd296b, before CNV-17), for the non-regression check.
PRE_REBIND_REVISION = "acbd296b0714d83000e4262c737e4aa34ace32d3"
PRE_REBIND_ARTIFACT_MODEL_DIGEST = (
    "sha256:21f8bb783d7611ae1b3c60474c6ca31f6096f29d7ef0e94ef81f12e6d2defe09"
)
# l9.projection/evidence-provenance@1's artifact_model selectors, as registered at .github
# semantics/projection_profiles.yaml:3246-3249 (unchanged by #369).
EP_ARTIFACT_SELECTORS = ["$.artifacts", "$.derivation_rules"]
EVALUATOR = (
    REPO
    / "skills/l9-coding-agent/tests/fixtures/selector_evaluator/check_admission_closure.py.fixture"
)
SID = "session-cnv17"


def _lock() -> dict[str, Any]:
    return json.loads((BUNDLE / "bundle.lock.json").read_text(encoding="utf-8"))


def _artifact_model_component() -> dict[str, Any]:
    (component,) = [c for c in _lock()["components"] if c["source_class"] == "artifact_model"]
    return component


def _composed_artifacts(composed_view: Path) -> dict[str, Any]:
    doc = json.loads(composed_view.read_text(encoding="utf-8"))
    return doc["payload"]["artifact_model"]["artifacts"]


# --- 1. the committed bundle is the rebound cut ------------------------------------------


def test_the_bundle_is_rebound_past_the_pre_cnv17_cut() -> None:
    lock = _lock()
    assert lock["authority"]["repository"] == "Quantum-L9/.github"
    assert lock["authority"]["revision"] != PRE_REBIND_REVISION
    assert _artifact_model_component()["source_digest"] != PRE_REBIND_ARTIFACT_MODEL_DIGEST
    assert MEMBER in _composed_artifacts(BUNDLE / "composed.json")


def test_the_profile_pins_are_unchanged_and_agree_with_the_lock() -> None:
    authority = (yaml.safe_load(BINDING.read_text(encoding="utf-8"))["input"])["authority"]
    lock = _lock()
    assert authority["projection_profile_ref"] == EP
    assert authority["composition_profile_ref"] == EP_COMPOSE
    assert lock["projection_profile"] == {
        "ref": EP,
        "digest": authority["projection_profile_digest"],
    }
    assert lock["composition_profile"] == {
        "ref": EP_COMPOSE,
        "digest": authority["composition_profile_digest"],
    }


def test_the_rebound_bundle_matches_its_lock_byte_for_byte() -> None:
    lock = _lock()
    for entry in [*lock["components"], lock["composed"]]:
        raw = (BUNDLE / entry["path"]).read_bytes()
        assert "sha256:" + hashlib.sha256(raw).hexdigest() == entry["sha256"], entry["path"]


# --- 2. the domain loads in every mode that binds it --------------------------------------


def _admitted(_binding: Path, _root: Path | None) -> dict:
    return {"status": projection_mode.ADMITTED, "reason": "ADMITTED"}


# /architect, /lcto and /planner: each module's ProjectionMode, the one loader all three share.
MODES = [architect_mode, cto_mode, planner_mode]


@pytest.mark.parametrize("module", MODES, ids=lambda m: m.__name__)
def test_the_evidence_provenance_domain_loads_with_the_cnv17_member(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, module
) -> None:
    for name in projection_mode.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    module.MODE.request(tmp_path, session_id=SID)
    report = module.MODE.evaluate(tmp_path, verify=_admitted, session_id=SID)
    assert report["mode"] == "ACTIVE", report.get("blockers")
    (entry,) = [item for item in report["load"] if item["ref"] == EP]
    composed = Path(entry["composed_view"])
    assert composed.resolve() == (BUNDLE / "composed.json").resolve()
    assert MEMBER in _composed_artifacts(composed)


# --- 3. pre-rebind is STALE against the CNV-17 change; the rebound lock is current --------


def _verifier():
    path = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
    spec = importlib.util.spec_from_file_location("verify_canonical_binding_cnv17", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _write(root: Path, rel: str, doc: Any) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "--", "semantics", ".claude")
    _git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _digest_at(root: Path, revision: str) -> str:
    raw = subprocess.run(
        ["git", "-C", str(root), "show", f"{revision}:semantics/artifact_model.yaml"],
        check=True,
        capture_output=True,
    ).stdout
    return "sha256:" + hashlib.sha256(raw).hexdigest()


# The pre-CNV-17 artifact_model shape, then the member CNV-17 adds (.github#369
# semantics/artifact_model.yaml:66-89), reduced to what the selection sees.
PRE_CNV17 = {
    "artifacts": {
        "compiled_artifact": {
            "authority_class": "derived",
            "required": ["compiler_version", "compilation_profile_ref", "artifact_digest"],
        },
        "published_profile": {"authority_class": "canonical", "required": ["profile_ref"]},
    },
    "derivation_rules": ["derived_artifacts_do_not_become_canonical_automatically"],
}
CNV17_MEMBER = {
    "authority_class": "evidence",
    "required": [
        "repository",
        "commit",
        "product_topology_digest",
        "path",
        "digest",
        "role",
        "declared_by",
    ],
    "rules": ["product_authored_source_grants_no_authority_and_admits_nothing"],
}


@pytest.fixture
def cnv17_authority(tmp_path: Path) -> tuple[Path, Any, str, str]:
    verifier = _verifier()
    root = tmp_path / "authority"
    root.mkdir()
    _git(root, "init", "-q")
    _write(
        root,
        "semantics/canonical_sources.yaml",
        {"sources": [{"id": SOURCE_REF, "path": "semantics/artifact_model.yaml"}]},
    )
    _write(
        root,
        "semantics/projection_profiles.yaml",
        {
            "projection_profiles": [
                {"id": EP, "sources": {"artifact_model": {"selectors": EP_ARTIFACT_SELECTORS}}}
            ]
        },
    )
    _write(root, "semantics/artifact_model.yaml", PRE_CNV17)
    dest = root / verifier.SELECTOR_EVALUATOR_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(EVALUATOR.read_bytes())
    pre = _commit(root, "pre CNV-17")
    doc = json.loads(json.dumps(PRE_CNV17))
    doc["artifacts"][MEMBER] = CNV17_MEMBER
    _write(root, "semantics/artifact_model.yaml", doc)
    candidate = _commit(root, "CNV-17: artifacts.product_authored_source")
    return root, verifier, pre, candidate


def _currency(verifier, root: Path, lock_revision: str, pin_revision: str) -> dict[str, Any]:
    return verifier.selection_currency(
        root,
        lock_revision=lock_revision,
        pin_revision=pin_revision,
        profile_ref=EP,
        source_class="artifact_model",
        source_ref=SOURCE_REF,
        pinned_source_digest=_digest_at(root, lock_revision),
    )


def test_the_pre_rebind_lock_is_stale_against_the_cnv17_change(cnv17_authority) -> None:
    root, verifier, pre, candidate = cnv17_authority
    with pytest.raises(verifier.Outcome) as caught:
        _currency(verifier, root, pre, candidate)
    outcome = caught.value
    assert (outcome.status, outcome.reason) == ("STALE", "SOURCE_DIGEST_NOT_CURRENT")
    assert outcome.detail["basis"] == "selection"
    assert outcome.detail["changes"] == ["content changed under $.artifacts"]
    assert outcome.detail["source_class"] == "artifact_model"


def test_the_rebound_lock_is_current_at_the_cnv17_revision(cnv17_authority) -> None:
    root, verifier, _pre, candidate = cnv17_authority
    result = _currency(verifier, root, candidate, candidate)
    assert result["basis"] == "unchanged_source"
    assert result["file_changed"] is False

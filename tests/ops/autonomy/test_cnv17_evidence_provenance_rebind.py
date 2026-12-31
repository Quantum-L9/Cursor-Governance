"""CNV17-REBIND-PRESTAGE: the evidence-provenance domain survives CNV-17 by a bundle rebind.

CNV-17 (Quantum-L9/.github v3.57.0, #369) adds ``artifacts.product_authored_source`` to
``semantics/artifact_model.yaml``. ``l9.projection/evidence-provenance@1`` selects
``$.artifacts``, so a bundle cut before CNV-17 goes STALE (``SOURCE_DIGEST_NOT_CURRENT``,
``content changed under $.artifacts``). The profile, its composition, their digests and every
selector are unchanged, so the rebind is a regeneration at the new authority revision, which
lives in one place, ``bundle.lock.json`` ``authority.revision``. Lane spec:
docs/campaigns/convergence-12-10/lanes/CNV17-REBIND-PRESTAGE.md.

In tree (true of the admitted bundle, before and after the rebind):

1. The binding's profile pins agree with the lock, and the bundle matches its lock byte for byte.
2. A pre-CNV-17 lock is STALE against a CNV-17-shaped change, and a lock cut at that change is
   current, in the real ``selection_currency`` over a hermetic git authority that carries
   ``.github``'s own selector evaluator (the vendored parity fixture). No network and no live
   authority.

The assertions that hold only after the rebind (the bundle is past the pre-CNV-17 cut and the
evidence-provenance domain loads with ``product_authored_source`` in /architect, /lcto and
/planner) ship in docs/campaigns/convergence-12-10/lanes/CNV17-REBIND-PRESTAGE/rebind.patch and
are applied on v3.57.0 admission.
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

EP = "l9.projection/evidence-provenance@1"
EP_COMPOSE = "l9.compose/evidence-provenance@1"
BINDING = REPO / "governance/projection-bindings/evidence-provenance.yaml"
BUNDLE = REPO / "generated/governance/domain_evidence_provenance"
SOURCE_REF = "l9.source/artifact-model@1"
MEMBER = "product_authored_source"
# l9.projection/evidence-provenance@1's artifact_model selectors, as registered at .github
# semantics/projection_profiles.yaml:3246-3249 (unchanged by #369).
EP_ARTIFACT_SELECTORS = ["$.artifacts", "$.derivation_rules"]
EVALUATOR = (
    REPO
    / "skills/l9-coding-agent/tests/fixtures/selector_evaluator/check_admission_closure.py.fixture"
)


def _skill_tests_conftest() -> Any:
    path = REPO / "tests/skills/conftest.py"
    spec = importlib.util.spec_from_file_location("cnv17_skill_tests_conftest", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The verifier below opens a git reader per authority folder; the skill tests' autouse fixture
# closes them after each test here too.
close_admission_readers = _skill_tests_conftest().close_admission_readers


def _lock() -> dict[str, Any]:
    return json.loads((BUNDLE / "bundle.lock.json").read_text(encoding="utf-8"))


# --- 1. the committed bundle and its pins ---------------------------------------------------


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


def test_the_bundle_matches_its_lock_byte_for_byte() -> None:
    lock = _lock()
    for entry in [*lock["components"], lock["composed"]]:
        raw = (BUNDLE / entry["path"]).read_bytes()
        assert "sha256:" + hashlib.sha256(raw).hexdigest() == entry["sha256"], entry["path"]


# --- 2. pre-rebind is STALE against the CNV-17 change; the rebound lock is current --------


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

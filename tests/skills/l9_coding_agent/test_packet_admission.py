"""Post-cutover admission on the authority's own packet verdict (no ADR prose).

Above Quantum-L9/.github's cutover a release is admitted by its AdmissionDecisionPacket and the
owner's ADMIT-SUBJECT record; its ADR status line stays "Proposed ... Not accepted". These tests
build a throwaway authority repository whose admission resolver is a stand-in with the real
API (``successor``, ``release_status``, ``admission_commit``, ``Tree``) and prove that
``_admission_authority`` admits only when every packet check holds.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "skills" / "l9-coding-agent" / "scripts" / "verify_canonical_binding.py"
_SPEC = importlib.util.spec_from_file_location("packet_admission_verifier", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
verifier = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = verifier
_SPEC.loader.exec_module(verifier)

SCRIPTS = Path(verifier.SELECTOR_EVALUATOR_PATH).parent
VERSION = "v9.1.0"
DIGEST = "sha256:" + "ab" * 32
ADR = "docs/adr/ADR-901-admission-of-v9.1.0-example.md"

RESOLVER = '''\
"""Stand-in admission resolver: the API the consumer calls, verdict fixed by STATUS."""

import json
import subprocess

STATUS = {status!r}
COMMIT_FILE = "admission_commit.json"


class Tree:
    def __init__(self, repo, revision):
        self.repo, self.revision = repo, revision


def successor(version):
    return version != "v1.0.0"


def release_versions(tree):
    return [{version!r}]


def release_status(tree, version):
    return STATUS


def admission_commit(repo, main, version):
    raw = subprocess.run(
        ["git", "-C", str(repo), "show", f"{{main}}:" + COMMIT_FILE],
        capture_output=True, text=True, check=True,
    ).stdout
    return json.loads(raw)["commit"]


def parse_selector(text):
    return text


def select_payload(selector, payload):
    return payload


class SelectorError(Exception):
    pass
'''


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def authority(
    tmp_path: Path, *, status: str = "ADMITTED", packet_digest: str = DIGEST
) -> tuple[Path, str, str, str]:
    """(root, main tip, admission commit, its semantics tree)."""
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    (root / SCRIPTS).mkdir(parents=True)
    (root / SCRIPTS / "check_admission_closure.py").write_text(
        RESOLVER.format(status=status, version=VERSION), encoding="utf-8"
    )
    (root / "semantics").mkdir()
    (root / "semantics" / "law.yaml").write_text("law: 1\n", encoding="utf-8")
    (root / "docs" / "adr").mkdir(parents=True)
    (root / ADR).write_text(
        f"# ADR-901\n\n**Status:** Proposed for semantic-foundation {VERSION} (ADDITIVE "
        "SUCCESSOR CANDIDATE). Not accepted.\n",
        encoding="utf-8",
    )
    records = root / "docs" / "semantic-foundation" / VERSION
    records.mkdir(parents=True)
    (records / "admission-decision.json").write_text(
        json.dumps({"candidate_digest": packet_digest, "decision": "admit"}), encoding="utf-8"
    )
    admitted = commit(root, "admit")
    tree_oid = git(root, "rev-parse", f"{admitted}:semantics")
    (root / "admission_commit.json").write_text(json.dumps({"commit": admitted}))
    tip = commit(root, "record admission commit")
    return root, tip, admitted, tree_oid


def ref(tree_oid: str, *, version: str = VERSION, digest: str = DIGEST) -> str:
    return (
        f"Quantum-L9/.github ADR-901, Semantic Foundation {version} (ADMIT-SUBJECT {version} "
        f"{tree_oid} {digest} verify=PASS)"
    )


@pytest.fixture(autouse=True)
def _fresh_caches() -> None:
    verifier._ADMISSION_RESOLVERS.clear()
    verifier._EVALUATORS.clear()


def test_a_post_cutover_admission_is_accepted_on_the_packet_verdict(tmp_path: Path) -> None:
    root, tip, admitted, tree_oid = authority(tmp_path)
    assert verifier._admission_authority(root, tip, ref(tree_oid), tip) is None


def test_without_a_main_tip_the_prose_refusal_stands(tmp_path: Path) -> None:
    root, tip, _admitted, tree_oid = authority(tmp_path)
    reason, _ = verifier._admission_authority(root, tip, ref(tree_oid))
    assert reason == "ADMISSION_AUTHORITY_NOT_ACCEPTED"


def test_a_record_without_an_admit_subject_keeps_the_prose_refusal(tmp_path: Path) -> None:
    root, tip, _admitted, _tree = authority(tmp_path)
    plain = f"Quantum-L9/.github ADR-901, Semantic Foundation {VERSION}"
    reason, _ = verifier._admission_authority(root, tip, plain, tip)
    assert reason == "ADMISSION_AUTHORITY_NOT_ACCEPTED"


@pytest.mark.parametrize(
    ("kwargs", "mutate", "expected"),
    [
        ({"status": "CANDIDATE"}, None, "ADMISSION_PACKET_NOT_ADMITTED"),
        ({"packet_digest": "sha256:" + "cd" * 32}, None, "ADMISSION_PACKET_DIGEST_MISMATCH"),
        ({}, "release", "ADMISSION_PACKET_ADR_MISMATCH"),
        ({}, "tree", "ADMISSION_PACKET_TREE_MISMATCH"),
    ],
)
def test_every_packet_check_refuses_on_its_own(
    tmp_path: Path, kwargs: dict[str, str], mutate: str | None, expected: str
) -> None:
    root, tip, _admitted, tree_oid = authority(tmp_path, **kwargs)
    authority_ref = ref(tree_oid)
    if mutate == "release":
        authority_ref = ref(tree_oid, version="v9.0.0")
    if mutate == "tree":
        authority_ref = ref("0" * 40)
    reason, _ = verifier._admission_authority(root, tip, authority_ref, tip)
    assert reason == expected


def test_a_revision_older_than_the_admission_commit_is_refused(tmp_path: Path) -> None:
    root, tip, admitted, tree_oid = authority(tmp_path)
    # A parentless commit over the same tree: it carries the ADR but does not descend from
    # the admission commit.
    older = git(
        root,
        "-c",
        "user.email=t@example.com",
        "-c",
        "user.name=t",
        "commit-tree",
        f"{admitted}^{{tree}}",
        "-m",
        "orphan",
    )
    reason, _ = verifier._admission_authority(root, older, ref(tree_oid), tip)
    assert reason == "ADMISSION_PACKET_REVISION_BEFORE_ADMISSION"


def test_two_admit_subjects_are_ambiguous(tmp_path: Path) -> None:
    root, tip, _admitted, tree_oid = authority(tmp_path)
    reason, _ = verifier._admission_authority(root, tip, ref(tree_oid) + " " + ref(tree_oid), tip)
    assert reason == "ADMISSION_PACKET_SUBJECT_AMBIGUOUS"

"""R3 of the G29 admission rule accepts Quantum-L9/.github's canonical admission ADR form.

Lane ADM-CANONICAL-FORM (docs/campaigns/convergence-12-10/lanes/ADM-CANONICAL-FORM.md).
``_admission_authority`` in skills/l9-coding-agent/scripts/verify_canonical_binding.py used to
require the literal word ``admitted`` in an ADR's ``**Status:**`` line. From ADR-046 on,
.github records admission as ``Accepted for semantic-foundation v<X>. ... confirmed admission
... ADMIT-SUBJECT v<X> ...``, which it cannot rewrite without voiding the admission.

Fixtures under fixtures/admission_adr/ are byte-for-byte copies of the real records:

* ADR-046-admission-of-v3.55.0-cumulative-successor-and-f-hist-01-identities.md from
  Quantum-L9/.github commit 88f6f96c2c1d7b61d7be3ede05df603f2174110b (blob
  00d4d8bd7ffaf9b3b231272f0b014ecbd273e243);
* ADR-047-autonomy-activation-successors-technical-coordination-v2-and-operating-plane-v3.md
  from Quantum-L9/.github main at 8dfbd788cd76d92ee2861ddd891815f8237baaea (the merge of
  Quantum-L9/.github#368; the same blob as that PR's head b7e9e5d907296b3c7bed6ef113a57af03b5baa72),
  blob 921d44ded69c67b5a73eec80b14b7037df6fec66.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CORE = REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures/admission_adr"

ADR_046 = "ADR-046-admission-of-v3.55.0-cumulative-successor-and-f-hist-01-identities.md"
ADR_047 = (
    "ADR-047-autonomy-activation-successors-technical-coordination-v2-and-operating-plane-v3.md"
)
SOURCE_BLOBS = {
    ADR_046: "00d4d8bd7ffaf9b3b231272f0b014ecbd273e243",
    ADR_047: "921d44ded69c67b5a73eec80b14b7037df6fec66",
}
ADR_046_SESSION = "session_0144YsS2u9QRagLBMTLstqma"
ADR_047_SESSIONS = ("session_01X2K62Gh7V5LnmLoJUTdmBV", "session_01X2K62JEPCnCdPGWqxz7JPJ")
BINDING_SESSION = "session_01X2K62G4gz7eGteAusXJhge"


def _ref(adr: str, *sessions: str) -> str:
    return (
        f"Quantum-L9/.github {adr}, admission confirmed by the repository owner in governed "
        f"session {' and '.join(sessions)}; bound for coding-agent mode in governed session "
        f"{BINDING_SESSION}."
    )


def _core():
    spec = importlib.util.spec_from_file_location("verify_canonical_binding_admform", CORE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@invalid", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _authority(tmp_path: Path, name: str, data: bytes) -> tuple[Path, str]:
    """A git repository whose pinned HEAD holds exactly docs/adr/<name> with *data*."""
    root = tmp_path / "authority"
    (root / "docs/adr").mkdir(parents=True)
    (root / "docs/adr" / name).write_bytes(data)
    _git(root, "init", "-q")
    _git(root, "add", "docs")
    _git(root, "commit", "-q", "-m", "adr")
    return root, _git(root, "rev-parse", "HEAD")


def _status_line(data: bytes) -> bytes:
    return next(line for line in data.splitlines() if line.startswith(b"**Status:**"))


def _with_status(data: bytes, old: bytes, new: bytes) -> bytes:
    """*data* with *old* replaced by *new* in its Status line only."""
    line = _status_line(data)
    assert old in line, old
    return data.replace(line, line.replace(old, new), 1)


def _verdict(tmp_path: Path, name: str, data: bytes, ref: str):
    root, head = _authority(tmp_path, name, data)
    return _core()._admission_authority(root, head, ref)


def _real(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@pytest.mark.parametrize("name", sorted(SOURCE_BLOBS))
def test_fixture_is_the_source_record_byte_for_byte(name: str) -> None:
    blob = subprocess.run(
        ["git", "hash-object", "--no-filters", str(FIXTURES / name)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert blob == SOURCE_BLOBS[name]


def test_real_adr_046_canonical_form_is_accepted(tmp_path: Path) -> None:
    data = _real(ADR_046)
    assert b"admitted" not in _status_line(data)  # canonical form only, not the legacy word
    assert _verdict(tmp_path, ADR_046, data, _ref("ADR-046", ADR_046_SESSION)) is None


def test_real_adr_047_canonical_form_is_accepted(tmp_path: Path) -> None:
    data = _real(ADR_047)
    assert b"admitted" not in _status_line(data)
    assert _verdict(tmp_path, ADR_047, data, _ref("ADR-047", *ADR_047_SESSIONS)) is None


def test_legacy_admitted_form_is_still_accepted(tmp_path: Path) -> None:
    session = "session_017xwbxxt7rGKHw3NhwSXSP4"
    data = (
        b"# ADR-033 - domain projection architecture\n\n"
        b"**Status:** Accepted for semantic-foundation v3.36.0. The repository owner admitted "
        b"v3.36.0 on 2026-11-11 by an explicit instruction in a governed Claude Code session "
        b"(`" + session.encode() + b"`).\n"
    )
    name = "ADR-033-domain-projection-architecture-v1.md"
    assert _verdict(tmp_path, name, data, _ref("ADR-033", session)) is None


NOT_ACCEPTED = "ADMISSION_AUTHORITY_NOT_ACCEPTED"


@pytest.mark.parametrize(
    ("case", "old", "new"),
    [
        (
            "not_starting_accepted",
            b"**Status:** Accepted for",
            b"**Status:** Recorded; Accepted for",
        ),
        ("missing_admit_subject", b"`ADMIT-SUBJECT v3.55.0 ", b"`SUBJECT v3.55.0 "),
        ("admit_subject_version_differs", b"ADMIT-SUBJECT v3.55.0 ", b"ADMIT-SUBJECT v3.54.0 "),
        (
            "admit_subject_version_is_a_prefix",
            b"ADMIT-SUBJECT v3.55.0 ",
            b"ADMIT-SUBJECT v3.55.01 ",
        ),
        (
            "admit_subject_version_is_extended",
            b"ADMIT-SUBJECT v3.55.0 ",
            b"ADMIT-SUBJECT v3.55.0.1 ",
        ),
        ("proposed_status", b"**Status:** Accepted for", b"**Status:** Proposed for"),
        (
            "superseded_status",
            b"**Status:** Accepted for",
            b"**Status:** Superseded by ADR-099. Accepted for",
        ),
        ("missing_confirmed_admission", b"confirmed admission", b"noted the request"),
    ],
)
def test_canonical_form_negative_is_refused(
    tmp_path: Path, case: str, old: bytes, new: bytes
) -> None:
    data = _with_status(_real(ADR_046), old, new)
    verdict = _verdict(tmp_path, ADR_046, data, _ref("ADR-046", ADR_046_SESSION))
    assert verdict is not None, case
    assert verdict[0] == NOT_ACCEPTED, case


def test_canonical_form_cited_session_absent_from_status_is_refused(tmp_path: Path) -> None:
    ref = _ref("ADR-046", "session_0144YsNOTTHEADMITTERxxxx")
    verdict = _verdict(tmp_path, ADR_046, _real(ADR_046), ref)
    assert verdict is not None
    reason, detail = verdict
    assert reason == "ADMISSION_AUTHORITY_MISMATCH"
    assert detail["sessions_absent"] == ["session_0144YsNOTTHEADMITTERxxxx"]


def test_adr_047_with_one_of_its_sessions_swapped_is_refused(tmp_path: Path) -> None:
    ref = _ref("ADR-047", ADR_047_SESSIONS[0], "session_01X2K62JNOTRELAYEDxxxxxxx")
    verdict = _verdict(tmp_path, ADR_047, _real(ADR_047), ref)
    assert verdict is not None and verdict[0] == "ADMISSION_AUTHORITY_MISMATCH"

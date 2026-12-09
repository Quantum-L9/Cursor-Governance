"""A Setup stub body change must move the revision the live drift check compares (#903).

``verify_account_env.py`` decides whether the pasted account Setup field is current by
comparing ``L9_STUB_REVISION`` only. If the stub's bytes change while the revision stays,
that check reads "same" against a field that no longer matches its canonical source. Each
released revision is therefore recorded with the checksum of its exact bytes.
"""

from __future__ import annotations

import sys
from pathlib import Path

ADAPTER = Path(__file__).resolve().parents[1]
REPO = ADAPTER.parents[3]
sys.path.insert(0, str(ADAPTER))

import verify_account_env as vae  # noqa: E402


def test_committed_stub_bytes_are_the_ones_recorded_for_its_revision() -> None:
    assert vae.stub_body_drift() == ""
    # SETUP_SCRIPT.md is optional (#1608 removed it); present, it must carry the checksum.
    doc = REPO / "docs" / "account-fields" / "SETUP_SCRIPT.md"
    if doc.is_file():
        assert f"**Checksum:** `{vae.stub_checksum()}`" in doc.read_text(encoding="utf-8")


def test_stub_edit_without_a_revision_bump_is_drift(tmp_path: Path) -> None:
    edited = tmp_path / "setup.bootstrap.sh"
    edited.write_bytes(vae.STUB.read_bytes() + b"echo unreviewed\n")
    problem = vae.stub_body_drift(edited)
    assert "changed without a revision bump" in problem
    assert vae.stub_revision_expected(edited) in problem


def test_unrecorded_stub_revision_is_drift(tmp_path: Path) -> None:
    bumped = tmp_path / "setup.bootstrap.sh"
    current = f'L9_STUB_REVISION="{vae.stub_revision_expected()}"'
    bumped.write_text(
        vae.STUB.read_text(encoding="utf-8").replace(current, 'L9_STUB_REVISION="2099-01-01.1"'),
        encoding="utf-8",
    )
    assert "has no recorded checksum" in vae.stub_body_drift(bumped)


def test_every_retained_stub_fixture_matches_its_recorded_revision() -> None:
    fixtures = sorted((ADAPTER / "tests" / "fixtures").glob("setup.bootstrap.*.sh"))
    assert fixtures
    for fixture in fixtures:
        assert vae.stub_body_drift(fixture) == "", fixture.name

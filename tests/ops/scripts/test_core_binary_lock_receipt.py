"""Install receipts bind `check` to the binary extracted from Core's verified asset (#1389).

Builder tests beside the auditor's criteria in test_core_binary_lock.py (which this lane
must not edit): the receipt written by install() is what `check` trusts, so a binary whose
bytes change after install is refused, a receipt naming another asset is refused, and a
non-file at the install target fails closed instead of raising a traceback.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import test_core_binary_lock as base  # noqa: E402

cbl = base.cbl


def _installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[base.Fixture, Path]:
    fx = base.Fixture(tmp_path)
    fx.serve(monkeypatch, fx.asset)
    return fx, fx.install()


def test_install_writes_a_receipt_for_the_extracted_binary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx, installed = _installed(tmp_path, monkeypatch)
    receipt = json.loads((installed.parent / f"{fx.tool}{cbl.RECEIPT_SUFFIX}").read_text())
    assert receipt["binary_sha256"] == cbl._sha256(installed)
    assert (
        receipt["asset_sha256"] == cbl.load_lock(fx.tool, fx.repo)["platforms"][base.KEY]["sha256"]
    )
    assert receipt["platform"] == base.KEY and receipt["version"] == fx.version


def test_check_refuses_an_installed_binary_whose_bytes_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx, installed = _installed(tmp_path, monkeypatch)
    installed.write_text(installed.read_text(encoding="utf-8") + "# swapped\n", encoding="utf-8")
    with pytest.raises(cbl.LockError, match="not the binary extracted from Core's verified asset"):
        cbl.check(fx.tool, bin_dir=fx.bin, repo=fx.repo)


def test_check_refuses_a_receipt_that_names_another_asset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx, installed = _installed(tmp_path, monkeypatch)
    path = installed.parent / f"{fx.tool}{cbl.RECEIPT_SUFFIX}"
    receipt = json.loads(path.read_text())
    receipt["asset_sha256"] = "0" * 64
    path.write_text(json.dumps(receipt))
    with pytest.raises(cbl.LockError, match="does not record Core's locked"):
        cbl.check(fx.tool, bin_dir=fx.bin, repo=fx.repo)


def test_a_directory_at_the_install_target_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx = base.Fixture(tmp_path)
    fx.serve(monkeypatch, fx.asset)
    blocker = fx.install_root / fx.tool / fx.version / fx.tool
    blocker.mkdir(parents=True)
    with pytest.raises(cbl.LockError, match="is a directory, not a binary"):
        fx.install()
    assert blocker.is_dir(), "an existing directory is never deleted to make room"

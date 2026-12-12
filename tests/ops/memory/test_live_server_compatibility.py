"""The bound pin is judged against the deployed service by contract (lane MEM-FOLLOW-DEPLOYED).

Operator ruling 2026-12-11: the Memory release deployed on C1 is the one every
consumer uses, without hand repinning. A pin that lags C1 on the same
control-plane contract is reported, never degraded, and owes a bump; a
contract mismatch is the one incompatibility and fails closed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ops.memory.runtime_binding import (
    LIVE_AHEAD,
    LIVE_ALIGNED,
    LIVE_CONTRACT_MISMATCH,
    LIVE_LAGGING,
    LIVE_UNKNOWN,
    BindingManifest,
    judge_live_server,
)

REPO = Path(__file__).resolve().parents[3]
CONTRACT = "memory-control-plane/v1"


def _manifest(tmp_path: Path, version: str = "3.4.7", contract: str = CONTRACT) -> BindingManifest:
    raw = json.loads((REPO / "ops" / "config" / "memory-binding.json").read_text(encoding="utf-8"))
    raw["expected_package_version"] = version
    raw["expected_contract_version"] = contract
    path = tmp_path / "memory-binding.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return BindingManifest.load(path)


def test_lagging_version_with_matching_contract_is_reported_not_degraded(tmp_path: Path) -> None:
    judged = judge_live_server(
        _manifest(tmp_path, "3.4.7"),
        {"package_version": "3.4.8", "contract_version": CONTRACT},
    )
    assert judged.verdict == LIVE_LAGGING
    assert judged.compatible is True
    assert judged.degraded is False
    assert judged.bump_required is True
    assert judged.live_version == "3.4.8"
    assert any("reported, not degraded" in reason for reason in judged.reasons)


def test_contract_mismatch_fails_closed(tmp_path: Path) -> None:
    judged = judge_live_server(
        _manifest(tmp_path, "3.4.7"),
        {"package_version": "3.4.7", "contract_version": "memory-control-plane/v2"},
    )
    assert judged.verdict == LIVE_CONTRACT_MISMATCH
    assert judged.compatible is False
    assert judged.degraded is True
    assert judged.bump_required is False


def test_same_release_is_aligned(tmp_path: Path) -> None:
    judged = judge_live_server(
        _manifest(tmp_path), {"package_version": "3.4.7", "contract_version": CONTRACT}
    )
    assert judged.verdict == LIVE_ALIGNED
    assert judged.compatible and not judged.degraded and not judged.bump_required


def test_pin_ahead_of_deployed_is_reported_not_degraded(tmp_path: Path) -> None:
    judged = judge_live_server(
        _manifest(tmp_path, "3.5.0"), {"package_version": "3.4.8", "contract_version": CONTRACT}
    )
    assert judged.verdict == LIVE_AHEAD
    assert judged.compatible and not judged.degraded and not judged.bump_required


def test_lag_is_compared_numerically_not_lexically(tmp_path: Path) -> None:
    judged = judge_live_server(
        _manifest(tmp_path, "3.4.9"), {"package_version": "3.4.10", "contract_version": CONTRACT}
    )
    assert judged.verdict == LIVE_LAGGING


@pytest.mark.parametrize(
    "live",
    [
        None,
        {},
        {"package_version": "3.4.8"},
        {"package_version": "3.4.8", "contract_version": ""},
        {"package_version": "3.4.8", "contract_version": 1},
        {"package_version": "not-a-version", "contract_version": CONTRACT},
        {"contract_version": CONTRACT},
    ],
)
def test_unreadable_live_service_is_never_compatible(tmp_path: Path, live) -> None:
    judged = judge_live_server(_manifest(tmp_path), live)
    assert judged.verdict == LIVE_UNKNOWN
    assert judged.compatible is False
    assert judged.bump_required is False


def test_shipped_manifest_judges_against_its_own_contract() -> None:
    manifest = BindingManifest.load()
    judged = judge_live_server(
        manifest,
        {
            "package_version": manifest.expected_package_version,
            "contract_version": manifest.expected_contract_version,
        },
    )
    assert judged.verdict == LIVE_ALIGNED

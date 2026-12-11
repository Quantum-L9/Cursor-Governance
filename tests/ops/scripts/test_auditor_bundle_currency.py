"""AUDITOR-WORKS-PROOF (a): the auditor bundle currency check never reports STALE as CURRENT."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import auditor_bundle_currency as abc  # noqa: E402


class _Outcome(Exception):
    def __init__(self, status: str, reason: str, **detail: Any) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.detail = detail


class _Core:
    Outcome = _Outcome

    def __init__(self, result: Any) -> None:
        self._result = result

    def verify_profile_bundle(self, *_args: Any, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["currency_revision"] == "a" * 40, (
            "currency must be judged at the admitted head"
        )
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _judge(core: _Core) -> dict[str, Any]:
    return abc.judge_auditor_execution(core, Path("/x"), object(), Path("/b"), "m" * 40, "a" * 40)


def test_a_verified_bundle_is_current() -> None:
    got = _judge(_Core({"entries": {"invariants": {}, "contracts": {}}}))
    assert got["verdict"] == abc.CURRENT
    assert got["components"] == ["contracts", "invariants"]


@pytest.mark.parametrize(
    ("status", "reason", "verdict"),
    [
        ("STALE", "LOCK_REVISION_NOT_IN_PIN_HISTORY", abc.STALE),
        ("REJECTED", "PROFILE_DIGEST_MISMATCH", abc.STALE),
        ("BLOCKED", "BLOCKED_UPSTREAM_PROJECTION_PRODUCER", abc.UNKNOWN),
    ],
)
def test_a_refused_bundle_is_never_current(status: str, reason: str, verdict: str) -> None:
    got = _judge(_Core(_Outcome(status, reason)))
    assert got["verdict"] == verdict
    assert got["reason"] == reason


def _fake_run(payload: dict[str, Any], code: int):
    def run(*_a: Any, **_k: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess([], code, stdout=json.dumps(payload), stderr="")

    return run


def test_pr_audit_current_needs_exit_zero_and_admitted_and_current() -> None:
    ok = abc.judge_pr_audit(Path("/x"), _fake_run({"authority_status": "ADMITTED_AND_CURRENT"}, 0))
    assert ok["verdict"] == abc.CURRENT
    stale = abc.judge_pr_audit(Path("/x"), _fake_run({"authority_status": "STALE"}, 1))
    assert stale["verdict"] == abc.STALE
    # Exit 0 with a status that is not ADMITTED_AND_CURRENT is not current.
    odd = abc.judge_pr_audit(Path("/x"), _fake_run({"authority_status": "BLOCKED"}, 0))
    assert odd["verdict"] == abc.UNKNOWN


def test_unreadable_verifier_output_is_unknown() -> None:
    def run(*_a: Any, **_k: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess([], 0, stdout="not json", stderr="")

    assert abc.judge_pr_audit(Path("/x"), run)["verdict"] == abc.UNKNOWN


def test_a_missing_authority_checkout_is_unknown_and_exits_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = abc.main(["--authority-root", str(tmp_path / "absent"), "--json"])
    assert code == 1
    assert json.loads(capsys.readouterr().out)["verdict"] == abc.UNKNOWN

"""A close switched off on purpose is not a CLOSE_GAP (lane CLOSE-DISABLED).

The automatic SessionEnd close is off by default (``L9_MEMORY_SESSION_END_WRITES`` is not
``1``, CANONICAL_LAW §8.18), and both hosts then write a ``skipped_disabled`` receipt.
That receipt used to count as a failed close, so every SessionStart printed ``CLOSE_GAP``
and ``REPAIR: /end-session`` for a close that failed nothing and owed nothing.

* A disabled close gets its own status (``CLOSE_DISABLED``) and no repair prompt.
* A real failed close (``close_failed``, ``close_incomplete``, ``close_conflicted``,
  ``skipped_cli_missing``, ``skipped_no_project``, or no receipt at all) still reports
  ``CLOSE_GAP`` and ``REPAIR: /end-session``.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PREFETCH = (
    ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks" / "memory_prefetch.py"
)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ops.graphiti.hydration import session_latches as latches  # noqa: E402

FAILED = ("close_failed", "close_incomplete", "close_conflicted", "skipped_cli_missing")


def _prefetch():
    hooks = PREFETCH.parent
    mem = hooks.parent / "memory"
    for path in (str(mem), str(hooks)):
        if path not in sys.path:
            sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location("memory_prefetch_close_disabled", PREFETCH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def project(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    return repo


def _prior(project: Path, status: str | None) -> None:
    """A prior session opened, then closed with ``status`` (None: no receipt at all)."""
    latches.write_open_latch(project, "prior")
    if status is not None:
        if status in latches.RECEIPT_STATUSES and status.startswith(("skipped", "close_failed")):
            latches.record_skip_receipt(project, "prior", status)
        else:
            latches.write_receipt(
                project, "prior", {"status": status, "session_id": "prior", "write_count": 0}
            )


def test_a_disabled_close_is_not_a_close_gap(project: Path) -> None:
    _prior(project, latches.STATUS_CLOSE_DISABLED)
    latches.write_open_latch(project, "current")
    receipt = latches.load_close_receipt(project, "prior")
    assert latches.receipt_is_close_disabled(receipt) is True
    assert latches.receipt_is_close_gap(receipt) is False
    assert latches.close_gap_reason(project, "current") == ""
    reason = latches.close_disabled_reason(project, "current")
    assert "prior session prior" in reason and "skipped_disabled" in reason


def test_session_start_reports_a_disabled_close_with_no_repair_prompt(project: Path) -> None:
    prefetch = _prefetch()
    _prior(project, latches.STATUS_CLOSE_DISABLED)
    gaps, disabled = prefetch._close_report([project], "current")
    assert gaps == []
    assert disabled and disabled[0].startswith("repo: prior session prior close was switched off")
    lines = prefetch.close_lines(gaps, disabled)
    assert [line.split(" ", 1)[0] for line in lines] == ["CLOSE_DISABLED"]
    assert not any(line.startswith(("CLOSE_GAP", "REPAIR")) for line in lines)
    # The CLOSE_GAP reader keeps its own contract: nothing to report.
    assert prefetch._close_gaps([project], "current") == []


@pytest.mark.parametrize("status", [*FAILED, None])
def test_a_failed_close_still_reports_close_gap_and_repair(
    project: Path, status: str | None
) -> None:
    prefetch = _prefetch()
    _prior(project, status)
    gaps, disabled = prefetch._close_report([project], "current")
    assert disabled == []
    assert len(gaps) == 1 and gaps[0].startswith("repo: prior session prior")
    lines = prefetch.close_lines(gaps, disabled)
    assert lines == [f"CLOSE_GAP {gaps[0]}", "REPAIR: /end-session"]
    assert latches.close_disabled_reason(project, "current") == ""


def test_a_successful_close_reports_nothing(project: Path) -> None:
    prefetch = _prefetch()
    latches.write_open_latch(project, "prior")
    latches.write_receipt(
        project,
        "prior",
        {"status": "closed_canonically", "canonical_operation_id": "op", "write_count": 1},
    )
    assert prefetch._close_report([project], "current") == ([], [])
    assert prefetch.close_lines([], []) == []

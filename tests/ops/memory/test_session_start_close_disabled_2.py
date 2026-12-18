"""Follow-ups to CLOSE-DISABLED (#1657, auditor-2): lane CLOSE-DISABLED-2.

(a) Cursor's SessionStart printed nothing for a disabled close, while Claude's printed
    ``CLOSE_DISABLED``. Both hosts now print the same status line.
(b) A close skipped because Graphiti itself is disabled is a different cause from a close
    switched off by ``L9_MEMORY_SESSION_END_WRITES`` (CANONICAL_LAW §8.18). It has its own
    receipt status (``skipped_graphiti_disabled``) and its own SessionStart status line
    (``CLOSE_GRAPHITI_DISABLED``), and is never counted as a disabled close.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ORCH = ROOT / "ops" / "hooks" / "session_start_memory_orchestrator.sh"
PREFETCH = (
    ROOT / "environment" / "agents" / "adapters" / "claude-code" / "hooks" / "memory_prefetch.py"
)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ops.graphiti.hydration import session_latches as latches  # noqa: E402

GRAPHITI_OFF = "skipped_graphiti_disabled"


def _prefetch():
    hooks = PREFETCH.parent
    mem = hooks.parent / "memory"
    for path in (str(mem), str(hooks)):
        if path not in sys.path:
            sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location("memory_prefetch_close_disabled_2", PREFETCH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _orchestrate(project: Path, session_id: str, home: Path) -> str:
    env = {
        **os.environ,
        "HOME": str(home),
        "CURSOR_PROJECT_DIR": str(project),
        "CURSOR_SESSION_ID": session_id,
        "CURSOR_CONVERSATION_ID": session_id,
        "GRAPHITI_MEMORY_ENABLED": "0",
        "L9_MEMORY_GRAPHITI_ENABLED": "0",
    }
    proc = subprocess.run(
        ["bash", str(ORCH)], input="", capture_output=True, text=True, env=env, timeout=120
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["hydrate_markdown"]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    return repo


def _prior(project: Path, status: str) -> None:
    latches.write_open_latch(project, "prior")
    latches.record_skip_receipt(project, "prior", status)


def _status_words(markdown: str) -> list[str]:
    return [line.split(" ", 1)[0] for line in markdown.splitlines() if line.startswith("CLOSE")]


# --- (a) Cursor prints the same CLOSE_DISABLED line as Claude -----------------------------


def test_cursor_session_start_reports_a_disabled_close_with_no_repair_prompt(
    project: Path, tmp_path: Path
) -> None:
    _prior(project, latches.STATUS_CLOSE_DISABLED)
    markdown = _orchestrate(project, "current", tmp_path / "home")
    expected = latches.close_disabled_reason(project, "current")
    assert expected, "the receipt must read as a disabled close"
    assert f"CLOSE_DISABLED {expected}" in markdown.splitlines()
    assert "CLOSE_GAP" not in markdown
    assert "REPAIR: /end-session" not in markdown


def test_cursor_and_claude_print_the_same_disabled_line(project: Path, tmp_path: Path) -> None:
    _prior(project, latches.STATUS_CLOSE_DISABLED)
    markdown = _orchestrate(project, "current", tmp_path / "home")
    cursor = [line for line in markdown.splitlines() if line.startswith("CLOSE_DISABLED ")]
    reason = latches.close_disabled_reason(project, "current")
    claude = _prefetch().close_lines([], [reason])
    assert cursor == claude


# --- (b) a Graphiti-disabled skip is its own cause --------------------------------------------


def test_graphiti_disabled_is_a_receipt_status_of_its_own(project: Path) -> None:
    assert latches.STATUS_GRAPHITI_DISABLED == GRAPHITI_OFF
    assert GRAPHITI_OFF in latches.RECEIPT_STATUSES
    assert GRAPHITI_OFF != latches.STATUS_CLOSE_DISABLED
    _prior(project, GRAPHITI_OFF)
    receipt = latches.load_close_receipt(project, "prior")
    # record_skip_receipt coerces an unknown status to close_failed; this one is kept.
    assert receipt and receipt["status"] == GRAPHITI_OFF


def test_a_graphiti_disabled_skip_is_not_counted_as_a_disabled_close(project: Path) -> None:
    _prior(project, GRAPHITI_OFF)
    latches.write_open_latch(project, "current")
    receipt = latches.load_close_receipt(project, "prior")
    assert latches.receipt_is_close_disabled(receipt) is False
    assert latches.close_disabled_reason(project, "current") == ""
    assert latches.receipt_is_graphiti_disabled(receipt) is True
    assert latches.receipt_is_close_gap(receipt) is False
    assert latches.close_gap_reason(project, "current") == ""
    reason = latches.graphiti_disabled_reason(project, "current")
    assert "prior session prior" in reason and GRAPHITI_OFF in reason


def test_a_switched_off_close_is_not_counted_as_graphiti_disabled(project: Path) -> None:
    _prior(project, latches.STATUS_CLOSE_DISABLED)
    latches.write_open_latch(project, "current")
    receipt = latches.load_close_receipt(project, "prior")
    assert latches.receipt_is_graphiti_disabled(receipt) is False
    assert latches.graphiti_disabled_reason(project, "current") == ""


def test_claude_session_start_reports_graphiti_disabled_under_its_own_status(
    project: Path,
) -> None:
    prefetch = _prefetch()
    _prior(project, GRAPHITI_OFF)
    gaps, disabled, graphiti_off = prefetch._close_status([project], "current")
    assert gaps == [] and disabled == []
    assert graphiti_off and graphiti_off[0].startswith("repo: prior session prior")
    lines = prefetch.close_lines(gaps, disabled, graphiti_off)
    assert [line.split(" ", 1)[0] for line in lines] == ["CLOSE_GRAPHITI_DISABLED"]
    # The two-list report of #1657 keeps its contract: neither a gap nor a disabled close.
    assert prefetch._close_report([project], "current") == ([], [])


def test_cursor_session_start_reports_graphiti_disabled_under_its_own_status(
    project: Path, tmp_path: Path
) -> None:
    _prior(project, GRAPHITI_OFF)
    markdown = _orchestrate(project, "current", tmp_path / "home")
    expected = latches.graphiti_disabled_reason(project, "current")
    assert expected
    assert f"CLOSE_GRAPHITI_DISABLED {expected}" in markdown.splitlines()
    assert _status_words(markdown) == ["CLOSE_GRAPHITI_DISABLED"]
    assert "REPAIR: /end-session" not in markdown


# --- auditor-contributed criteria (CLOSE-DISABLED-2 audit; session_01X2K62G6jmAuLWXbkvyD69v) ---
# AUDITOR-SECTION-BEGIN
# Lane (b): "a close skipped because Graphiti itself is disabled ... has its own receipt
# status (skipped_graphiti_disabled)". The readers know the status, but nothing writes it:
# Cursor's SessionEnd hook still records `skipped_disabled` on its Graphiti-disabled branch,
# and the hydration CLI's `record-skip --status` choices do not include the new status, so
# CLOSE_GRAPHITI_DISABLED can never appear for a real session.


def test_audit_the_record_skip_cli_accepts_the_graphiti_disabled_status(tmp_path: Path) -> None:
    project = tmp_path / "repo"
    project.mkdir()
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "ops.graphiti.hydration.cli",
            "record-skip",
            "--project-dir",
            str(project),
            "--session-id",
            "sess-prior",
            "--status",
            GRAPHITI_OFF,
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    receipt = latches.load_close_receipt(project, "sess-prior")
    assert receipt is not None and receipt.get("status") == GRAPHITI_OFF, receipt


_AUDIT_FAKE_CLI = (
    "import os, sys\n"
    "with open(os.environ['FAKE_CLI_LOG'], 'a', encoding='utf-8') as fh:\n"
    "    fh.write(' '.join(sys.argv[1:]) + '\\n')\n"
)


def test_audit_cursor_session_end_records_graphiti_disabled_under_its_own_status(
    tmp_path: Path,
) -> None:
    gov = tmp_path / "gov"
    hooks = gov / "ops" / "hooks"
    hooks.mkdir(parents=True)
    for name in ("graphiti-session-end.sh", "graphiti_common.sh"):
        (hooks / name).write_bytes((ROOT / "ops" / "hooks" / name).read_bytes())
    hydration = gov / "ops" / "graphiti" / "hydration"
    hydration.mkdir(parents=True)
    for package in (gov / "ops", gov / "ops" / "graphiti", hydration):
        (package / "__init__.py").write_text("", encoding="utf-8")
    (hydration / "cli.py").write_text(_AUDIT_FAKE_CLI, encoding="utf-8")
    (hydration / "archive_transcript.py").write_text("", encoding="utf-8")
    repo = tmp_path / "cursor-repo"
    repo.mkdir()
    log = tmp_path / "cli.log"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path / "home"),
        "CURSOR_PROJECT_DIR": str(repo),
        "CURSOR_CONVERSATION_ID": "conv-1",
        "FAKE_CLI_LOG": str(log),
        "TMPDIR": str(tmp_path),
        "GRAPHITI_MEMORY_ENABLED": "0",
        "L9_MEMORY_SESSION_END_WRITES": "1",
    }
    subprocess.run(
        ["bash", str(hooks / "graphiti-session-end.sh")],
        input="",
        text=True,
        env=env,
        capture_output=True,
        check=False,
        timeout=60,
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    skips = [line for line in calls if line.startswith("record-skip")]
    assert skips, calls
    assert f"--status {GRAPHITI_OFF}" in skips[0], skips


# AUDITOR-SECTION-END


# --- (b) writer side: the session-end hook records the Graphiti cause ----------------------

SESSION_END = ROOT / "ops" / "hooks" / "graphiti-session-end.sh"


def _session_end(project: Path, home: Path, **env: str) -> None:
    subprocess.run(
        ["bash", str(SESSION_END)],
        input=json.dumps({"session_id": "prior", "workspace_roots": [str(project)]}),
        text=True,
        env={
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "CURSOR_PROJECT_DIR": str(project),
            "TMPDIR": str(home),
            **env,
        },
        capture_output=True,
        check=True,
        timeout=120,
    )


def test_session_end_records_graphiti_disabled_under_its_own_status(
    project: Path, tmp_path: Path
) -> None:
    latches.write_open_latch(project, "prior")
    _session_end(project, tmp_path / "home", GRAPHITI_MEMORY_ENABLED="0")
    receipt = latches.load_close_receipt(project, "prior")
    assert receipt and receipt["status"] == GRAPHITI_OFF


def test_session_end_switched_off_close_still_records_skipped_disabled(
    project: Path, tmp_path: Path
) -> None:
    latches.write_open_latch(project, "prior")
    # Default ON since CANONICAL_LAW MEMORY_ON_V1: only an explicit 0 switches the close off.
    _session_end(
        project,
        tmp_path / "home",
        GRAPHITI_MEMORY_ENABLED="1",
        L9_MEMORY_SESSION_END_WRITES="0",
    )
    receipt = latches.load_close_receipt(project, "prior")
    assert receipt and receipt["status"] == latches.STATUS_CLOSE_DISABLED


def test_the_record_skip_cli_accepts_the_graphiti_disabled_status(project: Path) -> None:
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "ops.graphiti.hydration.cli",
            "record-skip",
            "--project-dir",
            str(project),
            "--session-id",
            "prior",
            "--status",
            GRAPHITI_OFF,
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert latches.load_close_receipt(project, "prior")["status"] == GRAPHITI_OFF

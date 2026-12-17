"""Auditor regressions for lane FIX-2187 (PR #2199), written from the lane brief.

Brief obligation: terminal escapes (ESC-introduced and 8-bit C1) are stripped
from a job log *without eating ordinary text*. A GitHub Actions job log is a
sequence of independent, timestamped records, one per line, so an escape that
starts on one record cannot legitimately consume the records after it, and a
stray ESC that survives the strip glues itself to the next token (the CU-R5
failure mode: ``\\x1baddons/x.py`` no longer matches the PR's files).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

import ci_triage  # noqa: E402

PATH = "addons/sale_x/models/order.py"
ERROR_LINE = f"2026-11-22T10:00:01Z {PATH}:3:1: E401 Multiple imports on one line"


@pytest.mark.parametrize(
    "introducer",
    ["\x1b]0;build title", "\x1bPq#0;2;0;0;0", "\x1b_apc payload", "\x9d0;title"],
    ids=["OSC-7bit", "DCS-7bit", "APC-7bit", "OSC-8bit"],
)
def test_unterminated_string_command_does_not_eat_later_log_records(introducer: str) -> None:
    # Record 1 starts a string command and never terminates it on that record
    # (a progress tool killed mid-write). Record 3 later carries a BEL from an
    # unrelated tool. The error record between them is ordinary text.
    log = (
        f"2026-11-22T10:00:00Z {introducer}\n"
        f"{ERROR_LINE}\n"
        "2026-11-22T10:00:02Z bell\x07 done\n"
    )
    out = ci_triage.strip_terminal_escapes(log)
    assert ERROR_LINE in out.splitlines(), out


@pytest.mark.parametrize(
    "prefix",
    ["\x1b\x1b[31m", "\x1b\x7f", "\x1b\x00"],
    ids=["ESC-before-CSI", "ESC-DEL", "ESC-NUL"],
)
def test_stray_esc_is_stripped_not_glued_to_the_path(prefix: str) -> None:
    out = ci_triage.strip_terminal_escapes(f"{prefix}{PATH}:3:1: E401\n")
    assert "\x1b" not in out, repr(out)
    assert out.lstrip("\x7f\x00").startswith(PATH), repr(out)


def test_trailing_lone_esc_is_stripped() -> None:
    out = ci_triage.strip_terminal_escapes(f"{ERROR_LINE}\x1b")
    assert out == ERROR_LINE, repr(out)


def test_ordinary_text_guard() -> None:
    text = "café — naïve ✓ [31m literal brackets ESC ] not an escape\n"
    assert ci_triage.strip_terminal_escapes(text) == text

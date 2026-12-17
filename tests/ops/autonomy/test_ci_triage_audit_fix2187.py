"""Auditor findings for FIX-2187 (#2187, lane PR #2195).

Regression cases from the audit of #2195 (CU-R5). At 12021c7a the strip's
two-byte alternative covered only the Fe range (ESC 0x40-0x5F), so the other
two-byte escapes (Fp: ``ESC 7`` / ``ESC 8`` cursor save/restore, ``ESC =`` /
``ESC >`` keypad; Fs: ``ESC c`` reset) and the nF charset designation
``ESC ( B`` that ``tput sgr0`` emits on xterm survived. A surviving escape is
glued to the next token, so a failing path such as ``addons/x.py`` came back as
``\\x1b(Baddons/x.py``: it no longer matched the PR's files and the owner hint
dropped from ``this_pr`` to ``unknown``. The fix (7cf2be7f) covers these forms.
These cases pin it.

The parity cases below call ``strip_terminal_escapes`` on the fixture
themselves, so they test the pattern, not the wiring. That the strip runs on the
live log read is pinned by ``test_ci_triage_gh_logs.py``, which goes through
``live_fetch`` with a fake gh.

The guards at the end pin that ordinary log text is never eaten.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(ROOT / "ops" / "scripts"))

import ci_triage  # noqa: E402

REPO = "acme/odoo"
PR = 42
HEAD = "a" * 40
BASE = "b" * 40
JOB = 15
PATH = "addons/sale_x/models/order.py"

_PLAIN_RUFF_LOG = (
    "2026-11-22T10:00:00Z Run ruff check .\n"
    f"2026-11-22T10:00:01Z {PATH}:3:1: E401 Multiple imports on one line\n"
    "2026-11-22T10:00:01Z Found 1 error.\n"
    "2026-11-22T10:00:02Z ##[error]Process completed with exit code 1.\n"
)

# Two-byte escapes outside the Fe range, and the nF charset designation.
ESCAPES = {
    "DECSC (ESC 7)": "\x1b7",
    "DECRC (ESC 8)": "\x1b8",
    "DECKPAM (ESC =)": "\x1b=",
    "DECKPNM (ESC >)": "\x1b>",
    "RIS (ESC c)": "\x1bc",
    "G0 ASCII, tput sgr0 (ESC ( B)": "\x1b(B",
}


def _fixture(log_text: str) -> dict[str, Any]:
    run = {
        "id": JOB,
        "name": "lint",
        "head_sha": HEAD,
        "status": "completed",
        "conclusion": "failure",
        "started_at": "2026-11-22T10:00:00Z",
        "completed_at": "2026-11-22T10:05:00Z",
        "details_url": f"https://github.com/{REPO}/actions/runs/9/job/{JOB}",
        "app": {"id": 15368, "slug": "github-actions"},
        "output": {"title": None, "summary": None, "text": None},
    }
    return {
        f"repos/{REPO}/pulls/{PR}": {
            "number": PR,
            "head": {"sha": HEAD, "ref": "feature"},
            "base": {"sha": BASE, "ref": "Staging"},
        },
        f"repos/{REPO}/pulls/{PR}/files?per_page=100&page=1": [{"filename": PATH}],
        f"repos/{REPO}/commits/{HEAD}/check-runs?per_page=100": {
            "total_count": 1,
            "check_runs": [run],
        },
        f"repos/{REPO}/branches/Staging": {"name": "Staging", "commit": {"sha": BASE}},
        f"repos/{REPO}/commits/{BASE}/check-runs?per_page=100": {
            "total_count": 0,
            "check_runs": [],
        },
        f"repos/{REPO}/check-runs/{JOB}/annotations?per_page=100": [],
        f"repos/{REPO}/actions/jobs/{JOB}/logs": log_text,
    }


def _only_check(log_text: str) -> dict[str, Any]:
    doc = ci_triage.classify(REPO, PR, fetch=ci_triage.fixture_fetch(_fixture(log_text)))
    assert len(doc["checks"]) == 1, doc
    return doc["checks"][0]


@pytest.mark.parametrize("seq", list(ESCAPES.values()), ids=list(ESCAPES))
def test_strip_removes_every_two_byte_and_charset_escape(seq: str) -> None:
    text = f"{seq}FAILED tests/x.py::t{seq}\n"
    stripped = ci_triage.strip_terminal_escapes(text)
    assert "\x1b" not in stripped, repr(stripped)
    assert stripped == "FAILED tests/x.py::t\n"


@pytest.mark.parametrize("seq", list(ESCAPES.values()), ids=list(ESCAPES))
def test_escaped_log_keeps_failing_path_and_owner_hint(seq: str) -> None:
    plain = _only_check(_PLAIN_RUFF_LOG)
    assert plain["owner_hint"] == "this_pr"
    escaped_log = _PLAIN_RUFF_LOG.replace(PATH, seq + PATH).replace("Found", seq + "Found")
    escaped = _only_check(ci_triage.strip_terminal_escapes(escaped_log))
    for key in ("verdict", "evidence", "failing_paths", "owner_hint"):
        assert escaped[key] == plain[key], key


@pytest.mark.parametrize(
    "text",
    [
        "[ERROR] a[0] [x] ]]] [[ ]\n",
        "2026-12-17T06:00:00.1234567Z ##[group]Run pytest -q\n",
        "✓ ünïcødé — 日本語 ✗ \u00e9\u0301\n",
        "path\\with\\backslashes and ~tilde ^caret @at _under\n",
    ],
    ids=["brackets", "timestamp-group", "unicode", "punctuation"],
)
def test_ordinary_log_text_is_never_eaten(text: str) -> None:
    assert ci_triage.strip_terminal_escapes(text) == text


# --- Audit of #2199 at 686b7efa (CU-HARVEST-12-17 pool audit; CTO ANSWER CU-A-FMT2) ---
#
# Brief obligation: escapes are stripped "without eating ordinary text". A job log
# is a sequence of independent, timestamped records, one per line, so a string
# command that starts on one record cannot consume the records after it, and a
# stray ESC that survives the strip glues itself to the next token (the CU-R5
# failure mode).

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
    log = f"2026-11-22T10:00:00Z {introducer}\n{ERROR_LINE}\n2026-11-22T10:00:02Z bell\x07 done\n"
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


def test_ordinary_text_with_literal_escape_words_is_kept() -> None:
    text = "café — naïve ✓ [31m literal brackets ESC ] not an escape\n"
    assert ci_triage.strip_terminal_escapes(text) == text

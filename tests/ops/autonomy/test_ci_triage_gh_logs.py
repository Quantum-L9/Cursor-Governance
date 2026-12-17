"""ci_triage.py job-log reads under gh >= 2.106 (#2187).

gh 2.106.1 refuses to print a response that carries terminal escape sequences
unless ``--allow-escape-sequences`` is passed, and GitHub Actions job logs are
ANSI-coloured. These tests drive ``live_fetch`` through a fake ``subprocess.run``
that behaves like that gh, so no network or real gh is involved.
"""

from __future__ import annotations

import subprocess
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

_GH_ESCAPE_REFUSAL = (
    "the response contains terminal escape sequences; pass --allow-escape-sequences "
    "to output it anyway"
)

_PLAIN_RUFF_LOG = (
    "2026-11-22T10:00:00Z Run ruff check .\n"
    "2026-11-22T10:00:01Z addons/sale_x/models/order.py:3:1: "
    "E401 Multiple imports on one line\n"
    "2026-11-22T10:00:01Z Found 1 error.\n"
    "2026-11-22T10:00:02Z ##[error]Process completed with exit code 1.\n"
)

# The same log as a runner colours it: SGR colour codes, a private-mode CSI and
# an OSC 8 hyperlink around the path.
_COLOURED_RUFF_LOG = (
    "2026-11-22T10:00:00Z \x1b[36;1mRun ruff check .\x1b[0m\n"
    "2026-11-22T10:00:01Z \x1b]8;;file:///w/addons/sale_x/models/order.py\x1b\\"
    "addons/sale_x/models/order.py\x1b]8;;\x1b\\:3:1: "
    "\x1b[1;31mE401\x1b[0m Multiple imports on one line\n"
    "2026-11-22T10:00:01Z \x1b[?25lFound 1 error.\x1b[?25h\n"
    "2026-11-22T10:00:02Z ##[error]Process completed with exit code 1.\n"
)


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
        f"repos/{REPO}/pulls/{PR}/files?per_page=100&page=1": [
            {"filename": "addons/sale_x/models/order.py"}
        ],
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


def _only_check(fixture: dict[str, Any], fetch: Any = None) -> dict[str, Any]:
    doc = ci_triage.classify(REPO, PR, fetch=fetch or ci_triage.fixture_fetch(fixture))
    assert len(doc["checks"]) == 1, doc
    return doc["checks"][0]


class _FakeGh:
    """subprocess.run stand-in that behaves like gh 2.106.1 for `gh api`."""

    def __init__(self, stdout: str) -> None:
        self.stdout = stdout
        self.argvs: list[list[str]] = []

    def __call__(self, argv: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.argvs.append(list(argv))
        if "\x1b" in self.stdout and "--allow-escape-sequences" not in argv:
            return subprocess.CompletedProcess(argv, 1, "", _GH_ESCAPE_REFUSAL + "\n")
        return subprocess.CompletedProcess(argv, 0, self.stdout, "")


@pytest.fixture
def fake_gh(monkeypatch: pytest.MonkeyPatch) -> Any:
    def install(stdout: str) -> _FakeGh:
        fake = _FakeGh(stdout)
        monkeypatch.setattr(ci_triage.shutil, "which", lambda _name: "/usr/bin/gh")
        monkeypatch.setattr(ci_triage.subprocess, "run", fake)
        return fake

    return install


def test_log_read_argv_allows_escape_sequences(fake_gh: Any) -> None:
    fake = fake_gh(_COLOURED_RUFF_LOG)
    path = f"repos/{REPO}/actions/jobs/{JOB}/logs"
    ci_triage.live_fetch(path)
    assert fake.argvs == [["gh", "api", "--method", "GET", "--allow-escape-sequences", path]]


def test_coloured_log_classifies_like_plain_log(fake_gh: Any) -> None:
    fake_gh(_COLOURED_RUFF_LOG)
    log_path = f"repos/{REPO}/actions/jobs/{JOB}/logs"
    plain_fixture = _fixture(_PLAIN_RUFF_LOG)
    plain = _only_check(plain_fixture)

    def fetch(path: str) -> Any:
        # The log goes through the live reader (fake gh); everything else is fixture.
        if path == log_path:
            return ci_triage.live_fetch(path)
        return ci_triage.fixture_fetch(plain_fixture)(path)

    coloured = _only_check(plain_fixture, fetch)
    assert plain["verdict"] == "code"
    for key in ("verdict", "evidence", "failing_paths", "owner_hint"):
        assert coloured[key] == plain[key], key
    assert "\x1b" not in ci_triage.live_fetch(log_path), "escapes are stripped"


# Escape families beyond CSI and OSC: two-byte Fp (ESC 0x30-0x3F), Fe
# (ESC 0x40-0x5F), Fs (ESC 0x60-0x7E), and nF (intermediates 0x20-0x2F, final).
_OTHER_ESCAPES = {
    "Fp DECSC": "\x1b7",
    "Fp DECRC": "\x1b8",
    "Fp DECKPAM": "\x1b=",
    "Fp DECKPNM": "\x1b>",
    "Fe IND": "\x1bD",
    "Fs RIS": "\x1bc",
    "nF G0 ASCII (tput sgr0)": "\x1b(B",
    "nF G1 DEC graphics": "\x1b)0",
    "nF DECALN": "\x1b#8",
    "nF two intermediates": "\x1b$(C",
}


@pytest.mark.parametrize("seq", list(_OTHER_ESCAPES.values()), ids=list(_OTHER_ESCAPES))
def test_strip_removes_two_byte_and_nf_escapes(seq: str) -> None:
    assert ci_triage.strip_terminal_escapes(f"{seq}E401{seq} on {seq}x.py\n") == "E401 on x.py\n"


@pytest.mark.parametrize("seq", list(_OTHER_ESCAPES.values()), ids=list(_OTHER_ESCAPES))
def test_escape_before_path_keeps_path_and_owner(fake_gh: Any, seq: str) -> None:
    path = "addons/sale_x/models/order.py"
    fake_gh(_PLAIN_RUFF_LOG.replace(path, seq + path).replace("Found", seq + "Found"))
    log_path = f"repos/{REPO}/actions/jobs/{JOB}/logs"
    plain_fixture = _fixture(_PLAIN_RUFF_LOG)
    plain = _only_check(plain_fixture)
    assert plain["owner_hint"] == "this_pr"

    def fetch(p: str) -> Any:
        if p == log_path:
            return ci_triage.live_fetch(p)
        return ci_triage.fixture_fetch(plain_fixture)(p)

    escaped = _only_check(plain_fixture, fetch)
    for key in ("verdict", "evidence", "failing_paths", "owner_hint"):
        assert escaped[key] == plain[key], key


# String commands (DCS, SOS, PM, APC) carry a payload up to ST; 8-bit C1 forms
# are the single code points U+0080-U+009F (CSI U+009B, DCS U+0090, OSC U+009D,
# ST U+009C) as they arrive in decoded UTF-8 text.
_STRING_AND_C1_ESCAPES = {
    "DCS 7-bit, ST": "\x1bP1$r0m\x1b\\",
    "DCS sixel payload": "\x1bPq#0;2;0;0;0#0~~@@vv\x1b\\",
    "APC 7-bit": "\x1b_Gf=24,a=T;AAAA\x1b\\",
    "PM 7-bit": "\x1b^private\x1b\\",
    "SOS 7-bit": "\x1bXstring\x1b\\",
    "CSI 8-bit": "\x9b1;31m",
    "CSI 8-bit private": "\x9b?25l",
    "DCS 8-bit, C1 ST": "\x90q#0~~\x9c",
    "DCS 8-bit, 7-bit ST": "\x901$r0m\x1b\\",
    "OSC 8-bit hyperlink, C1 ST": "\x9d8;;file:///w/x.py\x9c",
    "OSC 7-bit, C1 ST": "\x1b]0;title\x9c",
    "C1 IND 8-bit": "\x84",
}


@pytest.mark.parametrize(
    "seq", list(_STRING_AND_C1_ESCAPES.values()), ids=list(_STRING_AND_C1_ESCAPES)
)
def test_strip_removes_string_commands_and_c1_forms(seq: str) -> None:
    assert ci_triage.strip_terminal_escapes(f"{seq}E401{seq} on {seq}x.py\n") == "E401 on x.py\n"


@pytest.mark.parametrize(
    "seq", list(_STRING_AND_C1_ESCAPES.values()), ids=list(_STRING_AND_C1_ESCAPES)
)
def test_string_or_c1_escape_before_path_keeps_owner(fake_gh: Any, seq: str) -> None:
    path = "addons/sale_x/models/order.py"
    fake_gh(_PLAIN_RUFF_LOG.replace(path, seq + path).replace("Found", seq + "Found"))
    log_path = f"repos/{REPO}/actions/jobs/{JOB}/logs"
    plain_fixture = _fixture(_PLAIN_RUFF_LOG)
    plain = _only_check(plain_fixture)

    def fetch(p: str) -> Any:
        if p == log_path:
            return ci_triage.live_fetch(p)
        return ci_triage.fixture_fetch(plain_fixture)(p)

    escaped = _only_check(plain_fixture, fetch)
    for key in ("verdict", "evidence", "failing_paths", "owner_hint"):
        assert escaped[key] == plain[key], key


@pytest.mark.parametrize(
    "text",
    [
        "[ERROR] a[0] ]x[ [[ ]] (B) #8 =>\n",
        "Latin-1 \u00a0nbsp \u00a9 \u00ff and P_X^ letters\n",
        "2026-12-17T06:00:00.1234567Z ##[group]Run pytest -q\n",
        "✓ ünïcødé — 日本語 ✗ e\u0301\n",
        "C:\\path\\to and ~ ^ @ _ ` { | }\n",
    ],
    ids=[
        "brackets-and-final-bytes",
        "latin1-above-c1",
        "timestamp-group",
        "unicode",
        "punctuation",
    ],
)
def test_text_without_escape_is_unchanged(text: str) -> None:
    assert ci_triage.strip_terminal_escapes(text) == text


def test_non_log_path_argv_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_json(args: list[str], *_a: Any, **_k: Any) -> Any:
        calls.append(list(args))
        return {"ok": True}

    def no_subprocess(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("a non-log path must not take the log-text read")

    monkeypatch.setattr(ci_triage, "_gh_json", fake_json)
    monkeypatch.setattr(ci_triage.subprocess, "run", no_subprocess)
    path = f"repos/{REPO}/pulls/{PR}"
    assert ci_triage.live_fetch(path) == {"ok": True}
    assert calls == [["api", path]]

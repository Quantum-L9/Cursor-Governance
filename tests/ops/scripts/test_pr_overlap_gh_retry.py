"""Bounded retry for transient GitHub failures in the PR overlap gate (#1276).

A single 502 or reset connection on any page of the REST file listing used to
read as undeterminable collision state and block publication (E6). Transient
failures (5xx, timeouts, connection resets) now get up to three attempts with
1s/2s/4s backoff; a 4xx, a missing binary, or a final failure still fails
closed exactly as before.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
OVERLAP = ROOT / "ops" / "scripts" / "pr_overlap_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("pr_overlap_check_retry", OVERLAP)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def overlap():
    return _load()


class ScriptedRun:
    """Answers successive ``_run`` calls from a script of (rc, stdout, stderr)."""

    def __init__(self, script: list[tuple[int, str, str]]) -> None:
        self.script = list(script)
        self.calls: list[list[str]] = []

    def __call__(self, cmd, cwd=None):
        self.calls.append(list(cmd))
        rc, out, err = self.script.pop(0)
        return subprocess.CompletedProcess(cmd, rc, out, err)


@pytest.fixture
def sleeps(overlap, monkeypatch):
    recorded: list[float] = []
    monkeypatch.setattr(overlap, "_gh_retry_sleep", recorded.append)
    return recorded


@pytest.mark.parametrize(
    "stderr",
    [
        "gh: Bad Gateway (HTTP 502)",
        "gh: Service Unavailable (HTTP 503)",
        'Get "https://api.github.com/...": net/http: TLS handshake timeout',
        "read tcp 10.0.0.1:443: read: connection reset by peer",
        "context deadline exceeded (Client.Timeout exceeded while awaiting headers)",
    ],
)
def test_transient_failure_is_retried_then_succeeds(overlap, monkeypatch, sleeps, stderr) -> None:
    run = ScriptedRun([(1, "", stderr), (0, "a.py\n", "")])
    monkeypatch.setattr(overlap, "_run", run)

    result = overlap.gh("api", "repos/o/r/pulls/1/files?per_page=100&page=1")

    assert result.returncode == 0 and result.stdout == "a.py\n"
    assert len(run.calls) == 2
    assert sleeps == [1.0]


def test_backoff_is_one_two_four_and_final_failure_fails_closed(
    overlap, monkeypatch, sleeps
) -> None:
    run = ScriptedRun([(1, "", "gh: Bad Gateway (HTTP 502)")] * 4)
    monkeypatch.setattr(overlap, "_run", run)

    result = overlap.gh("api", "repos/o/r/pulls/1/files")

    assert result.returncode != 0
    assert len(run.calls) == 4, "one initial attempt plus three retries"
    assert sleeps == [1.0, 2.0, 4.0]


@pytest.mark.parametrize(
    "rc,stderr",
    [
        (1, "gh: Not Found (HTTP 404)"),
        (1, "gh: Resource not accessible by integration (HTTP 403)"),
        (1, "gh: Bad credentials (HTTP 401)"),
        (127, "not found"),
    ],
)
def test_non_transient_failure_is_not_retried(overlap, monkeypatch, sleeps, rc, stderr) -> None:
    run = ScriptedRun([(rc, "", stderr)])
    monkeypatch.setattr(overlap, "_run", run)

    result = overlap.gh("api", "repos/o/r/pulls/1/files")

    assert result.returncode == rc
    assert len(run.calls) == 1
    assert sleeps == []


def test_paged_reader_survives_one_transient_page(overlap, monkeypatch, sleeps) -> None:
    full = "\n".join(f"f{i}.py" for i in range(100)) + "\n"
    run = ScriptedRun(
        [
            (0, full, ""),
            (1, "", "gh: Gateway Timeout (HTTP 504)"),
            (0, "last.py\n", ""),
        ]
    )
    monkeypatch.setattr(overlap, "_run", run)

    files = overlap.pr_files("owner/repo", 7)

    assert files is not None and len(files) == 101
    assert sleeps == [1.0]


def test_paged_reader_still_fails_closed_on_persistent_5xx(overlap, monkeypatch, sleeps) -> None:
    run = ScriptedRun([(1, "", "gh: Bad Gateway (HTTP 502)")] * 4)
    monkeypatch.setattr(overlap, "_run", run)

    assert overlap.pr_files("owner/repo", 7) is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))

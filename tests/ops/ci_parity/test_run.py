"""run.py, edit-time only: the fast lanes on edited files, on the edited lines.

The gate, commit and status modes, receipts, snapshot clones and whole-tree
lanes are retired (2026-12-03, docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md).
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PKG = REPO_ROOT / "ops" / "ci_parity"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import manifest  # noqa: E402
import run  # noqa: E402

# A stand-in shellcheck: reports every line containing BAD as an error and
# counts its invocations.
FAKE_SHELLCHECK = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_COUNT"], "a") as fh:
    fh.write("x\\n")
comments = []
for path in [a for a in sys.argv[1:] if not a.startswith("-")]:
    for n, line in enumerate(open(path), 1):
        if "BAD" in line:
            comments.append(
                {"file": path, "line": n, "level": "error", "code": 1000, "message": "bad"}
            )
print(json.dumps({"comments": comments}))
"""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    fake = tmp_path / "fake-shellcheck"
    fake.write_text(FAKE_SHELLCHECK)
    fake.chmod(0o755)
    count = tmp_path / "count"
    count.write_text("")
    monkeypatch.setenv("FAKE_COUNT", str(count))
    (tmp_path / "inst").mkdir()
    (tmp_path / "inst" / "state.json").write_text(
        json.dumps({"shellcheck": {"version": "1", "path": str(fake)}})
    )
    yml = tmp_path / "tools.yaml"
    yml.write_text(
        "schema: l9.ci-parity.tools.v1\n"
        f"install_root: {tmp_path / 'inst'}\n"
        f"bin_dir: {tmp_path / 'bin'}\n"
        f"cache_root: {tmp_path / 'cache'}\n"
        "tools:\n  shellcheck:\n    version: '1'\n    method: release_binary\n"
        "    url: https://example.invalid/sc\n    sha256: '" + "0" * 64 + "'\n"
        "    binary: shellcheck\n    version_cmd: [--version]\n    expect: '1'\n"
        "lanes:\n  shellcheck:\n    tool: shellcheck\n    tier: fast\n    globs: ['*.sh']\n"
        "    block: [error]\n    weight: 1\n"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "a.sh").write_text("BAD legacy\nok\n")
    _git(repo, "add", "a.sh")
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    return {"loaded": manifest.load(yml), "repo": repo, "base": base, "count": count}


def _calls(world: dict) -> int:
    return len(world["count"].read_text().splitlines())


def test_file_mode_reports_only_the_edited_lines(
    world: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD edited\n")
    assert run.mode_file(world["loaded"], [str(repo / "a.sh")]) == 0
    out = capsys.readouterr().out
    assert "a.sh:3" in out and "a.sh:1" not in out


def test_weighted_semaphore_never_exceeds_capacity() -> None:
    sem = run.WeightedSemaphore(3)
    peak = [0]
    lock = threading.Lock()

    def work(weight: int) -> None:
        taken = sem.acquire(weight)
        with lock:
            peak[0] = max(peak[0], sem.used)
        time.sleep(0.02)
        sem.release(taken)

    threads = [threading.Thread(target=work, args=(w,)) for w in (1, 2, 3, 1, 2, 5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak[0] <= 3 and sem.used == 0


def test_file_mode_names_a_missing_tool_nowhere_and_exits_zero(
    world: dict, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "inst" / "state.json").write_text("{}")
    loaded = manifest.load(tmp_path / "tools.yaml")
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD edited\n")
    assert run.mode_file(loaded, [str(repo / "a.sh")]) == 0
    assert capsys.readouterr().out == ""  # a skip is silent at edit time
    assert _calls(world) == 0


def test_file_mode_reports_a_lane_that_timed_out(
    world: dict, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def slow(*_: object, **__: object) -> list:
        raise subprocess.TimeoutExpired("shellcheck", run.FILE_MODE_TIMEOUT)

    monkeypatch.setitem(run.LANES, "shellcheck", slow)
    repo = world["repo"]
    (repo / "a.sh").write_text("BAD legacy\nok\nBAD edited\n")
    assert run.mode_file(world["loaded"], [str(repo / "a.sh")]) == 0
    assert "shellcheck: timed out after 8s" in capsys.readouterr().out


def test_the_retired_modes_are_gone(capsys: pytest.CaptureFixture[str]) -> None:
    for argv in (["--gate", "HEAD"], ["--commit", "HEAD", "--background"], ["--status"]):
        with pytest.raises(SystemExit) as exc:
            run.main(argv)
        assert exc.value.code == 2, argv
    text = (PKG / "run.py").read_text()
    for gone in ("ensure_snapshot", "clone_lock", "cancel_older", "write_receipts", "WHOLE_TREE"):
        assert gone not in text, gone


def test_kill_switch_disables_file_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], world: dict
) -> None:
    monkeypatch.setenv("L9_CI_PARITY", "0")
    assert run.main(["--file", str(world["repo"] / "a.sh")]) == 0
    assert "disabled" in capsys.readouterr().out
    assert _calls(world) == 0

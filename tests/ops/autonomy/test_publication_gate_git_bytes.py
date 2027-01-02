"""The publication gate reads git output that is not valid UTF-8 without failing.

Seen 2027-01-02 on Quantum-L9/L9-Ops-MCP#86: `git diff-tree --cc` of a merge commit cut a hunk
header's context line inside a box-drawing character, the read raised UnicodeDecodeError, and
both `make pr` and a push onto the open pull request were refused as a gate fault.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import first_publication_gate as fpg  # noqa: E402


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


def test_git_output_with_a_split_character_is_read_not_raised(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.test")
    _git(tmp_path, "config", "user.name", "t")
    # The first two bytes of a three-byte character, then a newline: what git leaves when it
    # cuts a context line at a byte count.
    (tmp_path / "cut.txt").write_bytes(b"path/one.py \xe2\x94\nsecond\n")
    _git(tmp_path, "add", "cut.txt")
    _git(tmp_path, "commit", "-q", "-m", "one")

    out = fpg._git_out(tmp_path, "show", "HEAD:cut.txt")

    assert out is not None and out.startswith("path/one.py ")
    assert out.splitlines()[1] == "second", "the lines after the cut are still read"

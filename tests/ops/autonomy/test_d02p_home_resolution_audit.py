"""Auditor test, lane D02-P (CG-ARC-01 D-02 R4), acceptance 6 (F15): one home for the grant.

With no override, the merge-authorization grant is resolved in three places:

* ``authorize_merge.auth_path("")`` writes it under ``$HOME``;
* ``merge_gate._auth_file_path()`` reads it under ``$HOME``;
* ``stack_safe_merge._account_grant_path()`` reads it under the password-database home.

When ``$HOME`` differs from that home, the gate and the merge tool look at different
files. A grant one of them honours is invisible to the other. The lane spec records F15
as open; this test fails until the three resolve the same file.
"""

from __future__ import annotations

import os
import pwd
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
AUTONOMY = REPO / "ops" / "autonomy"
for extra in (AUTONOMY, REPO / "ops" / "scripts"):
    if str(extra) not in sys.path:
        sys.path.append(str(extra))

import authorize_merge  # noqa: E402
import merge_gate  # noqa: E402
import stack_safe_merge  # noqa: E402


def test_the_gate_and_the_merge_tool_read_one_grant_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    account_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    elsewhere = tmp_path / "another-home"
    elsewhere.mkdir()
    assert elsewhere.resolve() != account_home.resolve()
    monkeypatch.setenv("HOME", str(elsewhere))
    monkeypatch.delenv("L9_MERGE_AUTHORIZATION_FILE", raising=False)
    paths = {
        "authorize_merge.auth_path": authorize_merge.auth_path(""),
        "merge_gate._auth_file_path": merge_gate._auth_file_path(),
        "stack_safe_merge._account_grant_path": stack_safe_merge._account_grant_path(),
    }
    assert len({p.resolve() for p in paths.values()}) == 1, paths

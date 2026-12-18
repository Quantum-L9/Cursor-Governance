"""The l9-pr-audit pack self-test runs under pytest, so it cannot rot unseen.

``skills/l9-pr-audit/scripts/self_test.py`` exercises the validator's positive and negative
fixtures end to end. It used to run only when someone ran it by hand, so a change to the
validator could break it without any CI job noticing.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SELF_TEST = (
    Path(__file__).resolve().parents[3] / "skills" / "l9-pr-audit" / "scripts" / "self_test.py"
)


def test_pack_self_test_passes() -> None:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run(
        [sys.executable, str(SELF_TEST)], capture_output=True, text=True, env=env, timeout=900
    )
    assert done.returncode == 0, (done.stdout + done.stderr)[-4000:]
    assert "PASS: l9-pr-audit self-test passed" in done.stdout

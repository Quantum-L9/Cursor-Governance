"""PEC-DELEG Q3: `make campaign` never writes the operator invocation itself.

ops/make/campaign.mk used to set L9_PE_OPERATOR_INVOCATION="make campaign <plan>"
when a plan path was given and the variable was empty. An invocation the target
writes is fabricated. The operator's own words come from the caller, or inside a
CTO-PEC container from a verified delegation.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
FRAGMENT = REPO / "ops" / "make" / "campaign.mk"
NAME = "L9_PE_OPERATOR_INVOCATION"


def test_the_fragment_never_assigns_or_exports_the_invocation() -> None:
    text = FRAGMENT.read_text(encoding="utf-8")
    recipe = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert not re.search(rf"\b{NAME}\s*[:?+]?=", recipe), "campaign.mk assigns the invocation"
    assert not re.search(rf"\bexport\s+{NAME}\b", recipe), "campaign.mk exports the invocation"


@pytest.mark.skipif(shutil.which("make") is None, reason="make is not installed on this host")
def test_the_recipe_passes_an_absent_invocation_through_unset(tmp_path: Path) -> None:
    fake = tmp_path / "python"
    fake.write_text(f'#!/bin/sh\necho "INVOCATION=[${{{NAME}-<unset>}}]"\n', encoding="utf-8")
    fake.chmod(0o755)
    plan = tmp_path / "lane.plan.md"
    plan.write_text("---\n---\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != NAME}
    done = subprocess.run(
        ["make", "-s", "-f", str(FRAGMENT), "campaign", str(plan), f"PYTHON={fake}"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert "INVOCATION=[<unset>]" in done.stdout, done.stdout + done.stderr

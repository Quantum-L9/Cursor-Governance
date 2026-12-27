""".github/workflows/l9-release.yml publishes the profile's image, holds on C2 (CG-RELEASE-C2)."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

REPOSITORY = Path(__file__).resolve().parents[3]
PROFILE = REPOSITORY / ".l9" / "deployment.yaml"
WORKFLOW = REPOSITORY / ".github" / "workflows" / "l9-release.yml"


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def test_the_workflow_publishes_the_profile_image_and_holds_on_the_c2_variable() -> None:
    profile = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    release = _workflow()["jobs"]["release"]
    publish = next(step for step in release["steps"] if "container-release" in step.get("uses", ""))
    assert publish["with"]["image-repository"] == profile["artifact"]["image"]
    assert publish["with"]["deployment-profile"] == ".l9/deployment.yaml"
    assert "vars.L9_CG_C2_TARGET_CONFIRMED == 'true'" in release["if"]
    assert "compare/main..." in WORKFLOW.read_text(encoding="utf-8")


def test_the_workflow_records_the_commit_the_image_reports_as_its_source() -> None:
    """Without it the image says ``unknown`` and every hosted command and session is refused."""
    steps = _workflow()["jobs"]["release"]["steps"]
    publish = next(step for step in steps if "container-release" in step.get("uses", ""))
    argument = publish["with"]["source-revision-build-arg-name"]
    dockerfile = (REPOSITORY / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(rf"^ARG {argument}\b", dockerfile, re.MULTILINE)
    assert f'ENV L9_SOURCE_REVISION="${{{argument}}}"' in dockerfile


def test_the_workflow_pins_every_action_by_full_sha() -> None:
    for line in WORKFLOW.read_text(encoding="utf-8").splitlines():
        match = re.search(r"uses:\s*(\S+)", line)
        if match:
            assert re.search(r"@[0-9a-f]{40}$", match.group(1)), line

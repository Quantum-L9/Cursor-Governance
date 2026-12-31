"""l9-plan without its optional campaign consumer (campaign lane P1-SKILL).

Program Execution is optional to root. Where it is not installed, the plan projection still
works and says so, and the campaign renderer refuses in one line and changes nothing. The
proofs run in a temporary copy that holds only the files the skill needs.
"""

from __future__ import annotations

import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SKILL = Path("skills") / "l9-plan"
TEMPLATES = Path("environment") / "contracts" / "execution" / "templates"
PLAN = "fixtures/plan_pass.json"
CAMPAIGN = "fixtures/plan_campaign.json"
MESSAGE = "Program Execution is not installed"
PLAN_MD = "---\nname: t\noverview: t\n---\n\n# body\n"


@pytest.fixture
def bare_skill(tmp_path: Path) -> Path:
    """The skill in a governance tree that has no campaign consumer."""
    root = tmp_path / "gov"
    for rel in (SKILL, TEMPLATES):
        shutil.copytree(
            REPO / rel, root / rel, symlinks=True, ignore=shutil.ignore_patterns("__pycache__")
        )
    return root / SKILL


def _script(skill: Path, name: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, f"scripts/{name}", *args], cwd=skill, capture_output=True, text=True
    )


def _project(skill: Path, *args: str) -> str:
    done = _script(skill, "render_plan_pe_autonomy.py", PLAN, *args)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_the_plan_projection_works_and_says_the_consumer_is_missing(bare_skill: Path) -> None:
    assert _script(bare_skill, "validate_plan_document.py", PLAN).returncode == 0
    text = _project(bare_skill)
    frontmatter = yaml.safe_load(text.split("---\n")[1])
    assert frontmatter["execute_via"] == "pe-campaign" and frontmatter["todos"]
    assert f"## Execute: {MESSAGE}" in text
    # Nothing left in the plan sends the reader to a tool that is not there.
    for directive in ("@environment/", "campaign INTENT", "Program Lock"):
        assert directive not in text, directive


@pytest.mark.parametrize("mode", ["cursor-build", "embedded"])
def test_the_other_projections_do_not_depend_on_the_consumer(bare_skill: Path, mode: str) -> None:
    flag = f"--execute-via={mode}"
    assert _project(bare_skill, flag) == _project(REPO / SKILL, flag)


@pytest.mark.parametrize("extra", [[], ["--no-check"], ["--json"]])
def test_the_campaign_renderer_refuses_and_leaves_the_plan_alone(
    bare_skill: Path, tmp_path: Path, extra: list[str]
) -> None:
    plan_md = tmp_path / "t.plan.md"
    plan_md.write_text(PLAN_MD, encoding="utf-8")
    out = tmp_path / "out" / "CAMPAIGN_SOURCE.yaml"
    done = _script(
        bare_skill,
        "render_campaign_source.py",
        *(CAMPAIGN, "--out", str(out), "--plan-md", str(plan_md), *extra),
    )
    assert done.returncode == 1
    if "--json" in extra:
        refusal = json.loads(done.stdout)
        assert refusal["status"] == "REFUSED" and MESSAGE in refusal["errors"][0]
        assert done.stderr == ""
    else:
        assert done.stdout == ""
        (line,) = done.stderr.splitlines()
        assert line.startswith("REFUSED: ") and MESSAGE in line
    assert plan_md.read_text(encoding="utf-8") == PLAN_MD
    assert not out.parent.exists()


def test_leftover_caches_are_not_an_installation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.syspath_prepend(str(REPO / SKILL / "scripts"))
    campaign = importlib.import_module("render_campaign_source")
    projector = importlib.import_module("render_plan_pe_autonomy")
    via = projector.EXECUTE_VIA_PE
    scripts = tmp_path / "scripts"
    (scripts / "__pycache__").mkdir(parents=True)
    monkeypatch.setattr(campaign, "PE_SCRIPTS", scripts)
    # Installed: the unchanged row, so today's output is unchanged.
    module = scripts / "campaign_input.py"
    module.write_text("", encoding="utf-8")
    assert projector.projection_for(via) is projector.PROJECTIONS[via]

    module.unlink()
    assert projector.projection_for(via).executor.startswith("none")
    with pytest.raises(campaign.RenderError, match=MESSAGE):
        campaign.attach_target_validations([], "o/r")
    assert campaign.main([str(REPO / SKILL / CAMPAIGN), "--no-check"]) == 1
    assert MESSAGE in capsys.readouterr().err

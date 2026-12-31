"""The plan hook where the optional campaign consumer is not installed (lane P1-LATCH).

A campaign plan without its stamp latches every plan build until the campaign renderer
stamps it. Without Program Execution that renderer refuses, so the latch could be set and
never cleared, and it held up plans that have nothing to do with a campaign.

The proofs run the hook in a temporary governance tree that holds only the files it needs,
so they run whether or not this checkout has the consumer. The existing hook tests
(tests/skills/test_l9_plan_campaign_source.py) assert on the consumer's own verdict and
cannot.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOK = Path("ops") / "hooks" / "plan_kernel_gate.py"
SKILLS = Path("skills")
CONSUMER = Path("environment") / "program-execution"
RENDERER = "skills/l9-plan/scripts/render_campaign_source.py"
SIMPLE_REPAIR = "skills/l9-plan-simple/scripts/run_plan_pipeline.py"
SCHEMA = "l9.plan.pipeline_required.v1"
NOT_INSTALLED = "Program Execution is not installed, so no campaign can run here."

CAMPAIGN_PLAN = (
    "---\nname: c\noverview: c\nkind: pe\nexecute_via: pe-campaign\nstatus: current\n"
    "---\n\n# campaign\n"
)
OTHER_BUILDS = (
    "python3 workflows/gmp_executor.py",
    "python3 workflows/gmp_executor.py docs/plans/other.plan.md",
    "l9-plan-build docs/plans/other.plan.md",
)
CAMPAIGN_RUNS = (
    "make campaign docs/plans/c.plan.md",
    'make -C "$HOME/.cursor-governance" campaign INTENT=docs/plans/c.plan.md WS="$PWD"',
    "python3 environment/program-execution/scripts/run_campaign.py --intent c",
)

DRIVER = """
import json, sys
sys.path.insert(0, sys.argv[1] + "/ops/hooks")
import plan_kernel_gate as gate
workspace, steps = sys.argv[2], json.loads(sys.argv[3])
answers = []
for kind, value in steps:
    if kind == "write":
        gate.handle_post_tool_use({"cwd": workspace, "tool_input": {"path": value}})
    else:
        answers.append(gate.execute_verdict({"cwd": workspace, "command": value}))
print(json.dumps(answers))
"""


class Tree:
    """A governance tree with the hook, and the workspace a session works in."""

    def __init__(self, tmp: Path) -> None:
        self.gov = tmp / "gov"
        (self.gov / HOOK.parent).mkdir(parents=True)
        shutil.copy(REPO / HOOK, self.gov / HOOK)
        for skill in ("l9-plan", "l9-plan-simple"):
            shutil.copytree(
                REPO / SKILLS / skill,
                self.gov / SKILLS / skill,
                symlinks=True,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        self.driver = tmp / "driver.py"
        self.driver.write_text(DRIVER, encoding="utf-8")
        self.workspace = (tmp / "ws").resolve()
        self.plans = self.workspace / "docs" / "plans"
        self.plans.mkdir(parents=True)
        self.latch = self.workspace / ".l9" / "plan" / "pipeline-required.json"

    def install_consumer(self, name: str = "run_campaign.py", text: str = "") -> None:
        scripts = self.gov / CONSUMER / "scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        (scripts / name).write_text(text, encoding="utf-8")

    def run(self, *steps: tuple[str, str]) -> list[list[str]]:
        done = subprocess.run(
            [
                sys.executable,
                str(self.driver),
                str(self.gov),
                str(self.workspace),
                json.dumps(steps),
            ],
            capture_output=True,
            text=True,
            cwd=self.workspace,
            check=False,
        )
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    def write_plan(self, name: str, text: str) -> Path:
        plan = self.plans / name
        plan.write_text(text, encoding="utf-8")
        assert self.run(("write", str(plan))) == []
        return plan

    def verdicts(self, commands: tuple[str, ...]) -> list[list[str]]:
        return self.run(*(("ask", command) for command in commands))

    def set_latch(self, body: Any) -> None:
        self.latch.parent.mkdir(parents=True, exist_ok=True)
        self.latch.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")

    def set_campaign_latch(self) -> None:
        """What an unstamped campaign plan left while the consumer was installed."""
        self.set_latch(
            {
                "schema": SCHEMA,
                "reason": "campaign plan is not stamped; PEC refuses it (RENDERED_PLAN_REQUIRED)",
                "plan": str(self.plans / "c.plan.md"),
                "repair": RENDERER,
                "written_at": "2026-12-31T00:00:00+00:00",
            }
        )


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    return Tree(tmp_path)


def _latched(reason: str, repair: str) -> list[str]:
    """The refusal text as it was before this lane."""
    return [
        "deny",
        f"plan pipeline latch is set ({reason}). Run {repair}. "
        "The latch clears only after that repair admits the plan.",
    ]


UNSTAMPED = _latched(
    "campaign plan is not stamped; PEC refuses it (RENDERED_PLAN_REQUIRED)", RENDERER
)


# --- the consumer is not installed ---------------------------------------------


def test_an_unstamped_campaign_plan_sets_no_latch(tree: Tree) -> None:
    tree.write_plan("c.plan.md", CAMPAIGN_PLAN)
    assert not tree.latch.exists()
    assert tree.verdicts(OTHER_BUILDS) == [["allow", ""]] * len(OTHER_BUILDS)


def test_an_earlier_campaign_latch_frees_other_plans_until_the_consumer_returns(
    tree: Tree,
) -> None:
    tree.set_campaign_latch()
    before = tree.latch.read_bytes()
    assert tree.verdicts(OTHER_BUILDS) == [["allow", ""]] * len(OTHER_BUILDS)
    assert tree.latch.read_bytes() == before, "asking for a verdict changed the latch"
    tree.install_consumer()
    assert tree.verdicts(OTHER_BUILDS) == [UNSTAMPED] * len(OTHER_BUILDS)


@pytest.mark.parametrize("latched", [False, True])
def test_a_campaign_is_refused_without_naming_a_repair(tree: Tree, latched: bool) -> None:
    if latched:
        tree.set_campaign_latch()
    assert tree.verdicts(CAMPAIGN_RUNS) == [["deny", NOT_INSTALLED]] * len(CAMPAIGN_RUNS)


@pytest.mark.parametrize(
    ("line", "verdict"),
    [
        ("make help\nls TARGET", "allow"),
        ("make help # not TARGET", "allow"),
        ("make help & ls TARGET", "allow"),
        ("make test PLAN=TARGET", "allow"),
        ("make TARGET; echo done", "deny"),
        ("make TARGET&", "deny"),
        ("make -C /gov \\\n  TARGET c.plan.md", "deny"),
        ("make help | cat\nL9=1 make -C /gov TARGET c.plan.md", "deny"),
    ],
)
def test_only_the_target_of_one_make_command_is_a_campaign(
    tree: Tree, line: str, verdict: str
) -> None:
    """TARGET stands for the campaign target; most of these lines run no campaign."""
    ((given, _why),) = tree.verdicts((line.replace("TARGET", "campaign"),))
    assert given == verdict


def test_leftover_caches_are_not_an_installation(tree: Tree) -> None:
    """The renderer's own meaning of absence: no module under the consumer's scripts."""
    (tree.gov / CONSUMER / "scripts" / "__pycache__").mkdir(parents=True)
    tree.set_campaign_latch()
    assert tree.verdicts(OTHER_BUILDS) == [["allow", ""]] * len(OTHER_BUILDS)


# --- latches that keep their effect either way ----------------------------------


@pytest.mark.parametrize("installed", [False, True])
def test_a_simple_plan_latch_keeps_its_full_effect(tree: Tree, installed: bool) -> None:
    if installed:
        tree.install_consumer()
    tree.write_plan("s.plan.md", "# no receipt\n")
    latch = json.loads(tree.latch.read_text(encoding="utf-8"))
    assert latch["repair"] == SIMPLE_REPAIR
    expected = _latched(latch["reason"], SIMPLE_REPAIR)
    assert tree.verdicts(OTHER_BUILDS) == [expected] * len(OTHER_BUILDS)
    assert [verdict for verdict, _why in tree.verdicts(CAMPAIGN_RUNS)] == ["deny"] * 3


def test_a_campaign_plan_does_not_lift_a_simple_latch(tree: Tree) -> None:
    tree.write_plan("s.plan.md", "# no receipt\n")
    before = tree.latch.read_bytes()
    tree.write_plan("c.plan.md", CAMPAIGN_PLAN)
    assert tree.latch.read_bytes() == before
    assert tree.verdicts(OTHER_BUILDS[:1])[0][0] == "deny"


@pytest.mark.parametrize(
    "body",
    [
        "{broken",
        "",
        [],
        {},
        {"repair": RENDERER},
        {"schema": SCHEMA, "repair": RENDERER, "plan": None},
        {"schema": "other.v1", "repair": RENDERER, "plan": "/w/c.plan.md"},
        {"schema": SCHEMA, "plan": "/w/c.plan.md"},
    ],
)
def test_an_unreadable_or_invalid_latch_stays_set(tree: Tree, body: Any) -> None:
    tree.set_latch(body)
    assert [verdict for verdict, _why in tree.verdicts(OTHER_BUILDS)] == ["deny"] * 3


# --- the consumer is installed, partly present, or cannot be asked about ---------


def _latches_as_installed(tree: Tree) -> None:
    tree.write_plan("c.plan.md", CAMPAIGN_PLAN)
    assert json.loads(tree.latch.read_text(encoding="utf-8"))["repair"] == RENDERER
    commands = OTHER_BUILDS + CAMPAIGN_RUNS
    assert tree.verdicts(commands) == [UNSTAMPED] * len(commands)


def test_an_installed_consumer_keeps_every_verdict_and_message(tree: Tree) -> None:
    tree.install_consumer()
    assert tree.verdicts(CAMPAIGN_RUNS) == [["allow", ""]] * len(CAMPAIGN_RUNS)
    _latches_as_installed(tree)


def test_a_partly_present_or_broken_consumer_counts_as_installed(tree: Tree) -> None:
    tree.install_consumer("leftover.py", "this is not python(\n")
    _latches_as_installed(tree)


@pytest.mark.parametrize("text", [None, "raise RuntimeError('boom')\n", "VALUE = 1\n"])
def test_a_check_that_cannot_be_asked_behaves_as_installed(tree: Tree, text: str | None) -> None:
    renderer = tree.gov / RENDERER
    renderer.unlink()
    if text is not None:
        renderer.write_text(text, encoding="utf-8")
    _latches_as_installed(tree)


@pytest.mark.parametrize("installed", [False, True])
def test_the_hook_self_test_passes_with_and_without_the_consumer(
    tree: Tree, installed: bool
) -> None:
    if installed:
        tree.install_consumer()
    done = subprocess.run(
        [sys.executable, str(tree.gov / HOOK), "--self-test"], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr

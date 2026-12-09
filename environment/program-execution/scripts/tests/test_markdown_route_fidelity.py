"""PE-COMPILER (CTO ANSWER FR-M7): the markdown route keeps what the brief declares.

The memo / plan route (brief -> activate seed -> campaign source) dropped three
things the campaign source can carry:

* pe-markdown-no-generators: ``generators`` never reached a task;
* pe-markdown-route-budgets: ``budgets`` never reached the program or a task;
* pe-brief-verification-dropped: a ``## Verification`` section's commands were
  never parsed; tasks got path-derived stand-ins (or an inspection) instead, and
  the section's numbered lines could even become tasks.

A memo declares budgets and generators in its frontmatter and its commands under
``## Verification``; a plan's todos carry their own ``generators``, ``budgets`` and
``validation``. Each must arrive in the emitted ``CAMPAIGN_SOURCE.yaml``.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

PE_ROOT = Path(__file__).resolve().parents[2]
GOV = PE_ROOT.parents[1]
BRIEF_SCRIPT = GOV / "skills/_archived/l9-pe-campaign-activate/scripts/compile_brief.py"
SCHEMA = PE_ROOT / "core/shared/schemas/campaign-source.schema.json"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


BRIEF = _load("compile_brief_markdown_fidelity", BRIEF_SCRIPT)
RC = _load("test_run_campaign_markdown_fidelity", Path(__file__).with_name("test_run_campaign.py"))

GENERATOR = {
    "command": "npm install --package-lock-only --ignore-scripts",
    "outputs": ["package-lock.json"],
    "network": ["registry.npmjs.org"],
}
BUDGETS = {"task_budget_minutes": 30, "validation_timeout_seconds": 600}
VERIFY = ["python3 -m pytest tests/test_router.py -q", "ruff check src/router"]

MEMO = f"""---
budgets:
  task_budget_minutes: {BUDGETS["task_budget_minutes"]}
  validation_timeout_seconds: {BUDGETS["validation_timeout_seconds"]}
generators:
  - command: {GENERATOR["command"]}
    outputs: [package-lock.json]
    network: [registry.npmjs.org]
---
Router hardening

It is:

The router pins every provider and refuses an unpinned one.

1. Release A — Pin the providers

Pin each provider in the router table.

Files:
- `src/router/providers.py`
- `package-lock.json`

2. Release B — Refuse unpinned providers

Reject an unpinned provider at load.

Files:
- `src/router/load.py`

## Verification

```
{VERIFY[0]}
{VERIFY[1]}
```

1. Run the verification commands above on the finished tree.
"""


def _seed(text: str, filename: str = "PE- Router.md") -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as raw:
        brief = Path(raw) / filename
        brief.write_text(text, encoding="utf-8")
        return BRIEF.compile_brief(brief, primed_dir=Path(raw) / "primed")["seed"]


def _commands(task: dict[str, Any]) -> list[str]:
    return [
        str(entry.get("command_or_inspection") or entry.get("command"))
        for entry in task.get("validation") or []
        if entry.get("method") == "command"
    ]


# --- seed level -----------------------------------------------------------------------


def test_memo_verification_commands_reach_every_task() -> None:
    seed = _seed(MEMO)
    assert [task["title"] for task in seed["tasks"]] == [
        "Pin the providers",
        "Refuse unpinned providers",
    ], "the Verification section must not become tasks or leak into a release body"
    for task in seed["tasks"]:
        assert _commands(task) == VERIFY


def test_memo_frontmatter_budgets_reach_the_seed() -> None:
    assert _seed(MEMO)["budgets"] == BUDGETS


def test_memo_frontmatter_generators_reach_each_writing_task() -> None:
    for task in _seed(MEMO)["tasks"]:
        assert task["generators"] == [GENERATOR]


PLAN = """---
name: Router plan
overview: Pin providers and refuse unpinned ones.
budgets:
  dispatch_seconds: 900
todos:
  - id: pin
    content: Pin the providers
    files: [src/router/providers.py, package-lock.json]
    validation: ["python3 -m pytest tests/test_router.py -q"]
    budgets: {task_budget_minutes: 20}
    generators:
      - command: npm install --package-lock-only --ignore-scripts
        outputs: [package-lock.json]
        network: [registry.npmjs.org]
  - id: refuse
    content: Refuse unpinned providers
    files: [src/router/load.py]
    depends_on: [pin]
---
# PLAN: Router plan
"""


def test_plan_todos_keep_generators_budgets_and_validation() -> None:
    seed = _seed(PLAN, "router.plan.md")
    pin, refuse = seed["tasks"]
    assert pin["generators"] == [GENERATOR]
    assert pin["budgets"] == {"task_budget_minutes": 20}
    assert _commands(pin) == ["python3 -m pytest tests/test_router.py -q"]
    assert "generators" not in refuse and "budgets" not in refuse
    assert seed["budgets"] == {"dispatch_seconds": 900}


# --- campaign source (end to end through run_campaign --until activate) --------------


RUN_CAMPAIGN = RC._load("run_campaign_markdown_fidelity", RC.SCRIPT)


def test_the_live_route_consumes_the_patched_archived_compilers() -> None:
    """`make campaign` on a memo loads exactly the two files this lane patched.

    The archived skill directory is live code: run_campaign's defaults load the
    brief compiler and the activation compiler from it by path. If either moved,
    the fixes here would be dead code; this pins the binding.
    """
    archived = GOV / "skills/_archived/l9-pe-campaign-activate/scripts"
    assert RUN_CAMPAIGN.BRIEF_SCRIPT == archived / "compile_brief.py"
    assert RUN_CAMPAIGN.ACTIVATE_SCRIPT == archived / "compile_activation_files.py"
    assert RUN_CAMPAIGN.Hooks().compile_activation is None  # the default is used


def _source_from_memo(text: str) -> dict[str, Any]:
    """Run `run_campaign --until activate` on the memo with the live defaults.

    Only the hooks that need a network or a verified authority checkout are
    stood in (stack proof, projection binding, task output). Brief compilation,
    the plan window and `compile_activation` are the defaults, so the refusal of
    a plan window that is neither Ready nor ConditionallyReady stays in force.
    """
    mod = RUN_CAMPAIGN
    with tempfile.TemporaryDirectory() as raw:
        root = RC._host_repo(Path(raw))
        brief = Path(raw) / "PE- Router.md"
        brief.write_text(text, encoding="utf-8")
        primary = Path(raw) / "other-primary"
        primary.mkdir()
        mod.run_campaign(
            brief,
            until="activate",
            primary=primary,
            repo_root=root,
            l9_root=Path(raw) / "l9",
            hooks=mod.Hooks(
                context7_stack=RC._stack_ok,
                bind_projection=RC._projection_ok,
                write_task_output=RC._write_task_output,
            ),
        )
        sources = list(root.glob("environment/program-execution/campaigns/*/CAMPAIGN_SOURCE.yaml"))
        assert len(sources) == 1, sources
        return yaml.safe_load(sources[0].read_text(encoding="utf-8"))


def test_the_emitted_campaign_source_keeps_all_three() -> None:
    source = _source_from_memo(MEMO)
    errors = [
        e.message for e in Draft202012Validator(json.loads(SCHEMA.read_text())).iter_errors(source)
    ]
    assert errors == []
    assert source["program"]["budgets"] == BUDGETS
    tasks = source["tasks"]
    assert len(tasks) == 2
    for task in tasks:
        assert task["generators"] == [GENERATOR]
        assert _commands(task) == VERIFY


def test_compile_brief_imports_on_its_own() -> None:
    """compile_brief resolves the repository's PE tree, not one under skills/.

    Its PE_ROOT was parents[3] (skills/) after the skill was archived, so it
    imported only when another module had already put the real tree on sys.path;
    run standalone (its own unittest suite) it failed with no program_policy.
    """
    import subprocess

    probe = (
        "import importlib.util,sys;"
        f"spec=importlib.util.spec_from_file_location('cb', {str(BRIEF_SCRIPT)!r});"
        "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);"
        "print(m.PE_ROOT)"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", probe], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    assert Path(done.stdout.strip()) == PE_ROOT

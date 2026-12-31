"""l9-plan renders a PLAN_DOCUMENT as a campaign-source.v2 that make campaign admits.

PROGRAM_EXECUTION_PLANNER_V1. The renderer's self-check is Program Execution's
own front door, compiler and launchability (inference off), so these tests
assert on PE's verdict rather than on a second validator: an admitted render is
one `make campaign` takes on its direct route with nothing synthesized.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

# A refused stamp restores this checkout's own plan pipeline latch, "no latch" included, so
# these tests share one xdist worker with the ones that set it (l9_plan_simple/test_plan_pipeline).
pytestmark = pytest.mark.xdist_group("plan_pipeline_latch")

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "l9-plan"
FIXTURE = SKILL / "fixtures" / "plan_campaign.json"


def _module():
    spec = importlib.util.spec_from_file_location(
        "l9_plan_render_campaign_source_under_test",
        SKILL / "scripts" / "render_campaign_source.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


render = _module()


def _plan() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _write(tmp_path: Path, plan: dict) -> Path:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    return path


def _run(tmp_path: Path, plan: dict, *extra: str, with_plan_md: bool = True) -> tuple[int, Path]:
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    args = [str(_write(tmp_path, plan)), "--out", str(out), "--repo-root", str(REPO)]
    if with_plan_md:
        plan_md = tmp_path / "plan.plan.md"
        if not plan_md.exists():
            plan_md.write_text("---\nname: t\noverview: t\n---\n\n# body\n", encoding="utf-8")
        args += ["--plan-md", str(plan_md)]
    args += list(extra)
    code = render.main(args)
    return code, out


@pytest.mark.optional_consumer
def test_the_fixture_plan_is_admitted_by_program_execution(tmp_path: Path) -> None:
    code, out = _run(tmp_path, _plan())
    assert code == 0
    source = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert source["schema"] == "l9.program-execution.campaign-source.v2"
    assert source["metadata"]["campaign_id"] == "l9-plan-render-proof"
    assert source["targets"][0]["repository_id"] == "Quantum-L9/Cursor-Governance"
    # The front door classifies it as the direct v2 route.
    pe = REPO / "environment" / "program-execution" / "scripts"
    sys.path.insert(0, str(pe))
    spec = importlib.util.spec_from_file_location(
        "l9_plan_test_campaign_input", pe / "campaign_input.py"
    )
    campaign_input = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = campaign_input
    spec.loader.exec_module(campaign_input)
    found = campaign_input.classify(out)
    assert found.kind is campaign_input.CampaignInputKind.CAMPAIGN_SOURCE_V2
    assert campaign_input.preflight(found) == []


@pytest.mark.optional_consumer
def test_the_plans_own_ordering_scope_and_validation_survive(tmp_path: Path) -> None:
    source = render.render(
        _plan(),
        target="Quantum-L9/Cursor-Governance",
        campaign_id="x-plan",
        repo_root=REPO,
    )
    assert {"from": "TASK-001", "to": "TASK-002"} in source["dependency_edges"]
    assert {"from": "TASK-001", "to": "TASK-003"} in source["dependency_edges"]
    assert {"from": "TASK-002", "to": "TASK-003"} in source["dependency_edges"]
    assert [(w["id"], w["task_ids"], w["predecessor_wave_ids"]) for w in source["waves"]] == [
        ("W0", ["TASK-001"], []),
        ("W1", ["TASK-002"], ["W0"]),
        ("W2", ["TASK-003"], ["W1"]),
    ]
    first, second, final = source["tasks"]
    assert first["paths"] == ["docs/program-execution/l9-plan-render-proof/NOTE.md"]
    assert [v["command_or_inspection"] for v in second["validation"]] == [
        "test -s docs/program-execution/l9-plan-render-proof/SUMMARY.md"
    ]
    assert "Operation Create" in first["objective"]
    assert first["acceptance"][0]["validation_ids"] == ["VAL-001-01"]
    assert source["risks"][0]["acceptance_status"] == "open"
    assert source["targets"][0]["expected_revision"] != "UNKNOWN"
    assert len(source["targets"][0]["expected_revision"]) == 40
    assert [v["command_or_inspection"] for v in final["validation"]] == [
        "python3 scripts/self_test.py"
    ]
    assert source["evidence_requirements"][0]["id"] == "EVID-001"
    assert source["gates"][0]["required_evidence_ids"] != ["EVID-001"]
    for task in source["tasks"]:
        ceiling = task["authorization_ceiling"]
        assert not any(
            ceiling[key] for key in ("push", "pull_request", "merge", "deploy_or_migrate")
        )
        assert "dependencies" not in task and "depends_on" not in task


@pytest.mark.optional_consumer
def test_the_terminal_final_validation_task_is_executable(tmp_path: Path) -> None:
    """The Controller leases, contracts and verifies repo_local tasks only.

    Witness pec-witness-wp3: a read_only terminal task was admitted, then the
    run stopped at `pec draft-contract`: "task does not use a repository Source
    Contract". The task stays a non-writer through its ceiling.
    """
    code, out = _run(tmp_path, _plan())
    assert code == 0
    source = yaml.safe_load(out.read_text(encoding="utf-8"))
    final = source["tasks"][-1]
    assert final["title"] == "Prove plan-level final validation"
    assert final["execution_kind"] == "repo_local"
    assert not final["authorization_ceiling"]["local_write"]
    assert not final["authorization_ceiling"]["commit"]
    assert final["paths"] == []
    assert [v["method"] for v in final["validation"]] == ["command"]


@pytest.mark.optional_consumer
def test_final_validations_already_bound_add_no_terminal_task(tmp_path: Path) -> None:
    """A final validation a task already proves needs no task of its own.

    With nothing left to run the terminal task could only be an inspection,
    which no Controller path executes and launchability refuses as repo_local.
    """
    plan = _plan()
    plan["final_validation"] = [
        {
            "id": f"V{number}",
            "command": todo["validation"][0],
            "pass_criteria": "exit 0",
            "status": "pending",
        }
        for number, todo in enumerate(plan["todos"], start=1)
    ]
    plan["code_in_scope"] = False
    code, out = _run(tmp_path, plan)
    assert code == 0
    source = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert [task["id"] for task in source["tasks"]] == ["TASK-001", "TASK-002"]
    assert all(task["execution_kind"] == "repo_local" for task in source["tasks"])
    assert not any(gate["name"] == "final_validation_proved" for gate in source["gates"])


def test_a_writing_todo_without_validation_is_refused(tmp_path: Path) -> None:
    plan = _plan()
    del plan["todos"][1]["validation"]
    with pytest.raises(render.RenderError) as caught:
        render.render(plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan")
    assert "declares no validation command" in str(caught.value)


def test_an_unresolved_blocking_unknown_is_refused() -> None:
    plan = _plan()
    plan["unknowns"] = [
        {"id": "U1", "question": "q", "decision_effect": "e", "resolution": "block"}
    ]
    with pytest.raises(render.RenderError) as caught:
        render.render(plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan")
    assert "U1" in str(caught.value)


def test_a_dependency_on_an_unknown_todo_is_refused() -> None:
    plan = copy.deepcopy(_plan())
    plan["todos"][1]["dependencies"] = ["T9"]
    with pytest.raises(render.RenderError) as caught:
        render.render(plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan")
    assert "unknown todo 'T9'" in str(caught.value)


@pytest.mark.parametrize("campaign_id", ["X", "pe-0123abcd", "Bad_Id"])
def test_an_inadmissible_campaign_id_is_refused(campaign_id: str) -> None:
    with pytest.raises(render.RenderError):
        render.resolve_campaign_id({"title": "t"}, campaign_id)


@pytest.mark.optional_consumer
def test_an_inadmissible_validation_command_is_refused_by_program_execution(
    tmp_path: Path,
) -> None:
    plan = _plan()
    plan["todos"][0]["validation"] = ["test -s a.md && test -s b.md"]
    code, out = _run(tmp_path, plan)
    assert code == 1
    # Refused by PE's own preflight; the file it rendered is not a usable plan.


def test_the_target_comes_from_the_checkouts_origin_when_undeclared() -> None:
    plan = _plan()
    del plan["campaign"]["target_repository"]
    assert render.resolve_target(plan, None, REPO) == "Quantum-L9/Cursor-Governance"


def test_a_blocked_todo_is_refused() -> None:
    plan = _plan()
    plan["todos"][0]["files"] = []
    plan["todos"][0]["blocker"] = "awaiting the vendor schema"
    with pytest.raises(render.RenderError) as caught:
        render.render(plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan")
    assert "is blocked (awaiting the vendor schema)" in str(caught.value)


@pytest.mark.optional_consumer
def test_a_refused_rerender_keeps_the_admitted_source(tmp_path: Path) -> None:
    code, out = _run(tmp_path, _plan())
    assert code == 0
    admitted = out.read_bytes()
    plan = _plan()
    plan["todos"][0]["validation"] = ["test -s a.md && test -s b.md"]
    code, _ = _run(tmp_path, plan)
    assert code == 1
    assert out.read_bytes() == admitted
    assert not [path for path in out.parent.iterdir() if ".staged-" in path.name]


@pytest.mark.optional_consumer
def test_an_admitting_run_without_plan_md_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    code, _ = _run(tmp_path, _plan(), with_plan_md=False)
    assert code == 1
    assert "must stamp" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.optional_consumer
def test_the_handoff_names_the_stamped_plan_only_after_the_stamp(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    plan_md = tmp_path / "stamped.plan.md"
    plan_md.write_text("---\nname: t\noverview: t\n---\n\n# body\n", encoding="utf-8")
    code = render.main(
        [
            str(_write(tmp_path, _plan())),
            "--out",
            str(out),
            "--repo-root",
            str(REPO),
            "--plan-md",
            str(plan_md),
            "--json",
        ]
    )
    assert code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["next"] == [
        f'make -C "$HOME/.cursor-governance" campaign INTENT={plan_md.resolve()} WS="$PWD"'
    ]
    assert (out.parent / "blueprint").is_dir()
    recorded = plan_md.read_text(encoding="utf-8")
    for key in ("campaign_source", "campaign_source_sha256", "campaign_blueprint"):
        assert f"{key}:" in recorded


@pytest.mark.optional_consumer
def test_a_plan_md_without_frontmatter_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    bare = tmp_path / "bare.plan.md"
    bare.write_text("# no frontmatter\n", encoding="utf-8")
    code = render.main(
        [
            str(_write(tmp_path, _plan())),
            "--out",
            str(out),
            "--repo-root",
            str(REPO),
            "--plan-md",
            str(bare),
            "--json",
        ]
    )
    assert code == 1
    result = json.loads(capsys.readouterr().out)
    assert any("frontmatter" in str(error) for error in result["errors"])


@pytest.mark.optional_consumer
def test_persisted_blueprint_keeps_each_validation_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = _plan()
    plan["todos"].append(
        {
            "id": "T3",
            "task": "Confirm the runtime marker is documented",
            "files": [
                "docs/program-execution/l9-plan-render-proof/NOTE.md",
                "docs/program-execution/l9-plan-render-proof/SUMMARY.md",
            ],
            "effort": "S",
            "risk": "medium",
            "dependencies": ["T2"],
            "operation": "Replace",
            "anchor": "existing file",
            "layer": "docs",
            "leverage_rank": 3,
            "shared_root_cause": "prose-only plans",
            "validation": [
                (
                    "grep -q l9_claude_runtime_present "
                    + "docs/program-execution/l9-plan-render-proof/NOTE.md"
                ),
                (
                    "grep -q l9_claude_runtime_present "
                    + "docs/program-execution/l9-plan-render-proof/SUMMARY.md"
                ),
            ],
            "acceptance": "Both docs name the runtime marker.",
        }
    )
    plan_md = tmp_path / "demo.plan.md"
    plan_md.write_text("---\nname: demo\noverview: proof\n---\n\n# body\n", encoding="utf-8")
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    code = render.main(
        [
            str(_write(tmp_path, plan)),
            "--out",
            str(out),
            "--repo-root",
            str(REPO),
            "--plan-md",
            str(plan_md),
            "--json",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.out + captured.err
    result = json.loads(captured.out)
    cards = yaml.safe_load(
        (out.parent / "blueprint" / "TASK_CARDS.yaml").read_text(encoding="utf-8")
    )
    by_id = {task["id"]: task for task in cards["tasks"]}
    expected = {
        "TASK-001": plan["todos"][0]["validation"],
        "TASK-002": plan["todos"][1]["validation"],
        "TASK-003": plan["todos"][2]["validation"],
    }
    for task_id, commands in expected.items():
        found = [
            entry["command_or_inspection"]
            for entry in by_id[task_id]["validation"]
            if entry["method"] == "command"
        ]
        assert found == commands
    recorded = plan_md.read_text(encoding="utf-8")
    assert str(out.resolve()) in recorded
    assert str((out.parent / "blueprint").resolve()) in recorded
    assert "# body" in recorded.split("---", 2)[-1]
    assert result["next"] == [
        f'make -C "$HOME/.cursor-governance" campaign INTENT={plan_md.resolve()} WS="$PWD"'
    ]


def _plan_kernel_gate():
    hooks = REPO / "ops" / "hooks"
    if str(hooks) not in sys.path:
        sys.path.insert(0, str(hooks))
    import plan_kernel_gate

    return plan_kernel_gate


def _self_test_module():
    spec = importlib.util.spec_from_file_location(
        "l9_plan_self_test_stamp_under_coverage",
        SKILL / "scripts" / "self_test.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_plan_kernel_gate_self_test_covers_the_campaign_latch(tmp_path: Path) -> None:
    """The root suite must execute the gate's new latch lines.

    ``plan_kernel_gate._self_test`` is the only in-repo exercise of the campaign
    stamp latch. CI coverage is the root pytest run, which never passes
    ``--self-test``, so those new lines were absent from ``coverage.xml``.
    """
    gate = _plan_kernel_gate()
    assert gate._self_test() == 0
    assert gate.plan_frontmatter(tmp_path) == {}
    missing = tmp_path / "missing.plan.md"
    gate.handle_post_tool_use({"cwd": str(tmp_path), "tool_input": {"path": str(missing)}})
    assert not gate.pipeline_required_path(tmp_path).is_file()


@pytest.mark.optional_consumer
def test_skill_self_test_stamp_contract_is_executed(tmp_path: Path) -> None:
    """Cover the stamp checks that live in the skill self-test, which CI does not collect."""
    module = _self_test_module()
    errors: list[str] = []
    plan_md = module.campaign_stamp_plan(str(tmp_path))
    next_line = f'make -C "$HOME/.cursor-governance" campaign INTENT={plan_md.resolve()} WS="$PWD"'
    module.campaign_stamp_next_line(errors, f"ADMITTED\n{next_line}\n", plan_md)
    assert errors == []
    # The retired form (CL16) no longer satisfies the contract.
    retired: list[str] = []
    module.campaign_stamp_next_line(
        retired, f"ADMITTED\nmake campaign {plan_md.resolve()}\n", plan_md
    )
    assert retired
    module.campaign_stamp_requires_plan_md(errors, str(tmp_path))
    assert errors == []


def test_explicit_campaign_entry_is_the_skill_not_the_archived_command() -> None:
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "disable-model-invocation: true" in skill
    assert "skills/l9-plan/SKILL.md" in skill
    assert not (REPO / "commands" / "l9-plan.md").exists()
    assert not (REPO / "commands" / "_archived" / "l9-plan.md").exists()
    manifest = (REPO / "skills" / "AUTONOMY_MANIFEST.yaml").read_text(encoding="utf-8")
    assert "never ambient routing" in manifest or "explicit /l9-plan only" in manifest
    assert "operator's own words" not in manifest.split("name: l9-plan", 1)[-1][:800]


def test_a_recorded_baseline_that_disagrees_with_head_is_refused(tmp_path: Path) -> None:
    plan_md = tmp_path / "stale.plan.md"
    plan_md.write_text(
        "---\nname: t\noverview: t\n---\n\n| commit_sha | `" + ("0" * 40) + "` |\n",
        encoding="utf-8",
    )
    with pytest.raises(render.RenderError) as caught:
        render.render(
            _plan(),
            target="Quantum-L9/Cursor-Governance",
            campaign_id="x-plan",
            repo_root=REPO,
            plan_md=plan_md,
        )
    assert "does not match checkout HEAD" in str(caught.value)


@pytest.mark.optional_consumer
def test_a_python_write_receives_the_target_validation_defaults() -> None:
    plan = _plan()
    plan["todos"][0]["files"] = ["pec_qual_marker.py"]
    plan["todos"][0]["validation"] = ["python3 -m pytest tests/pec_qual/test_marker.py -q"]
    source = render.render(
        plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
    )
    commands = [item["command_or_inspection"] for item in source["tasks"][0]["validation"]]
    assert "ruff check --no-cache pec_qual_marker.py" in commands
    assert "ruff format --check --no-cache pec_qual_marker.py" in commands
    assert "python3 ops/scripts/validate_python_contract.py" in commands
    assert "bandit -lll -q pec_qual_marker.py" in commands


@pytest.mark.optional_consumer
def test_the_projected_repository_identity_is_accepted(tmp_path: Path) -> None:
    import subprocess

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    plan_md = tmp_path / "same-repo.plan.md"
    plan_md.write_text(
        "---\nname: t\noverview: t\n---\n\n"
        "| repository | `Quantum-L9/Cursor-Governance` |\n"
        f"| commit_sha | `{head}` |\n",
        encoding="utf-8",
    )
    source = render.render(
        _plan(),
        target="Quantum-L9/Cursor-Governance",
        campaign_id="x-plan",
        repo_root=REPO,
        plan_md=plan_md,
    )
    assert source["targets"][0]["expected_revision"] == head


def test_a_github_baseline_repository_that_disagrees_is_refused(tmp_path: Path) -> None:
    import subprocess

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    plan_md = tmp_path / "other-repo.plan.md"
    plan_md.write_text(
        "---\nname: t\noverview: t\n---\n\n"
        "| repository | `Quantum-L9/other-repo` |\n"
        f"| commit_sha | `{head}` |\n",
        encoding="utf-8",
    )
    with pytest.raises(render.RenderError) as caught:
        render.render(
            _plan(),
            target="Quantum-L9/Cursor-Governance",
            campaign_id="x-plan",
            repo_root=REPO,
            plan_md=plan_md,
        )
    assert "conflicts with target" in str(caught.value)


@pytest.mark.optional_consumer
def test_a_matching_baseline_is_the_pinned_revision(tmp_path: Path) -> None:
    import subprocess

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    plan_md = tmp_path / "pinned.plan.md"
    plan_md.write_text(
        f"---\nname: t\noverview: t\n---\n\n| commit_sha | `{head}` |\n",
        encoding="utf-8",
    )
    source = render.render(
        _plan(),
        target="Quantum-L9/Cursor-Governance",
        campaign_id="x-plan",
        repo_root=REPO,
        plan_md=plan_md,
    )
    assert source["targets"][0]["expected_revision"] == head


@pytest.mark.optional_consumer
def test_a_declared_stack_predecessor_is_preserved() -> None:
    plan = _plan()
    plan["campaign"]["source_of_truth"] = "pull/12/head"
    source = render.render(
        plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
    )
    assert source["targets"][0]["base_ref"] == "pull/12/head"
    assert source["targets"][0]["source_of_truth"] == "repository_origin_main"


def test_a_stack_spelling_of_main_is_refused() -> None:
    plan = _plan()
    plan["campaign"]["source_of_truth"] = "origin/main"
    with pytest.raises(render.RenderError) as caught:
        render.render(
            plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
        )
    assert "not a stacked predecessor" in str(caught.value)


def test_a_stack_commit_that_disagrees_with_the_baseline_is_refused() -> None:
    plan = _plan()
    plan["campaign"]["source_of_truth"] = "a" * 40
    with pytest.raises(render.RenderError) as caught:
        render.render(
            plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
        )
    assert "disagrees with expected_revision" in str(caught.value)


def test_missing_architecture_with_declared_boundaries_is_refused() -> None:
    plan = _plan()
    plan["complexity"]["architectural_boundaries_crossed"] = ["program-execution"]
    with pytest.raises(render.RenderError) as caught:
        render.render(
            plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
        )
    assert "architecture is unresolved" in str(caught.value)


@pytest.mark.optional_consumer
def test_a_verified_gar_decision_survives_into_the_campaign(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "l9_plan_test_gar_write",
        REPO / "skills" / "l9-global-architect" / "scripts" / "write_plan_run.py",
    )
    assert spec is not None and spec.loader is not None
    writer = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(writer)
    finally:
        sys.dont_write_bytecode = previous
    run = tmp_path / "plan.gar-run.json"
    writer.write_run(
        run,
        governing_cause="Campaign lowering must keep the accepted architecture identity.",
        intervention="Reuse the verified GAR run file.",
        evidence_paths=["CANONICAL_LAW.md"],
        run_id="gar-plan-run-proof",
        workspace=REPO,
    )
    plan = _plan()
    plan["complexity"]["architectural_boundaries_crossed"] = ["program-execution"]
    source = render.render(
        plan,
        target="Quantum-L9/Cursor-Governance",
        campaign_id="x-plan",
        repo_root=REPO,
        plan_path=tmp_path / "plan.json",
        gar_run=run,
    )
    assert source["decisions"][0]["id"] == "DEC-001"
    assert source["decisions"][0]["status"] == "pending"
    assert "gar-plan-run-proof" in source["evidence_requirements"][-1]["claim"]
    assert source["decisions"][0]["required_evidence_ids"] == [
        source["evidence_requirements"][-1]["id"]
    ]
    assert source["decisions"][0]["authority_id"] == "AUTH-001"
    assert source["decisions"][0]["authority_id"] in {item["id"] for item in source["authorities"]}


@pytest.mark.optional_consumer
def test_a_non_blocking_unknown_is_preserved_and_a_blocking_one_is_refused() -> None:
    plan = _plan()
    plan["unknowns"] = [
        {
            "id": "U2",
            "question": "Which note title is current?",
            "decision_effect": "wording only",
            "resolution": "accept_bounded",
        }
    ]
    source = render.render(
        plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
    )
    assert source["unknowns"][0]["id"] == "UNK-001"
    assert source["unknowns"][0]["status"] == "accepted_risk"
    assert "Which note title is current?" in source["unknowns"][0]["statement"]


def test_a_writing_todo_without_acceptance_is_refused() -> None:
    plan = _plan()
    del plan["todos"][0]["acceptance"]
    with pytest.raises(render.RenderError) as caught:
        render.render(
            plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
        )
    assert "declares no acceptance statement" in str(caught.value)


def test_an_irreversible_todo_is_not_marked_accepted() -> None:
    plan = _plan()
    plan["todos"][0]["risk"] = "irreversible"
    with pytest.raises(render.RenderError) as caught:
        render.render(
            plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
        )
    assert "no accepted risk disposition" in str(caught.value)


@pytest.mark.optional_consumer
def test_a_stale_kernel_receipt_is_refused_and_the_plan_is_restored(tmp_path: Path) -> None:
    plan_md = tmp_path / "kernel.plan.md"
    original = (
        "---\nname: t\noverview: t\nkernel_pass:\n  bound_path: kernel.plan.md\n"
        "  improve:\n    ran_at: '2026-01-01T00:00:00Z'\n    deltas: ['x']\n"
        "  recursive_alignment:\n    ran_at: '2026-01-01T00:01:00Z'\n    deltas: ['x']\n"
        "  validate_repair:\n    ran_at: '2026-01-01T00:02:00Z'\n    deltas: ['x']\n"
        "    body_sha256: '" + ("0" * 64) + "'\n---\n\n# body\n"
    )
    plan_md.write_text(original, encoding="utf-8")
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    code = render.main(
        [
            str(_write(tmp_path, _plan())),
            "--out",
            str(out),
            "--repo-root",
            str(REPO),
            "--plan-md",
            str(plan_md),
        ]
    )
    assert code == 1
    assert plan_md.read_text(encoding="utf-8") == original
    assert not out.exists()
    assert not (out.parent / "blueprint").exists()


@pytest.mark.optional_consumer
def test_a_refused_stamp_restores_the_previously_admitted_artifact_set(tmp_path: Path) -> None:
    code, out = _run(tmp_path, _plan())
    assert code == 0
    admitted_source = out.read_bytes()
    blueprint = out.parent / "blueprint"
    admitted_blueprint = {
        str(path.relative_to(blueprint)): path.read_bytes()
        for path in blueprint.rglob("*")
        if path.is_file()
    }
    plan_md = tmp_path / "kernel.plan.md"
    original = (
        "---\nname: t\noverview: t\nkernel_pass:\n  bound_path: kernel.plan.md\n"
        "  improve:\n    ran_at: '2026-01-01T00:00:00Z'\n    deltas: ['x']\n"
        "  recursive_alignment:\n    ran_at: '2026-01-01T00:01:00Z'\n    deltas: ['x']\n"
        "  validate_repair:\n    ran_at: '2026-01-01T00:02:00Z'\n    deltas: ['x']\n"
        "    body_sha256: '" + ("0" * 64) + "'\n---\n\n# body\n"
    )
    plan_md.write_text(original, encoding="utf-8")
    code = render.main(
        [
            str(_write(tmp_path, _plan())),
            "--out",
            str(out),
            "--repo-root",
            str(REPO),
            "--plan-md",
            str(plan_md),
        ]
    )
    assert code == 1
    assert plan_md.read_text(encoding="utf-8") == original
    assert out.read_bytes() == admitted_source
    restored = {
        str(path.relative_to(blueprint)): path.read_bytes()
        for path in blueprint.rglob("*")
        if path.is_file()
    }
    assert restored == admitted_blueprint


@pytest.mark.optional_consumer
def test_a_refused_stamp_restores_the_pipeline_latch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out = _run(tmp_path, _plan())
    assert code == 0
    # The renderer clears and restores the latch of every workspace it serves:
    # --repo-root and the current directory. Run from a private workspace and
    # assert on its latch. The live checkout's latch is shared with parallel
    # tests that clear it (tests/skills/l9_plan_simple run the plan pipeline
    # with cwd=REPO), which raced this test in Core's xdist run.
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.chdir(workspace)
    latch = workspace / ".l9" / "plan" / "pipeline-required.json"
    bound = (tmp_path / "kernel.plan.md").resolve()
    latch.parent.mkdir(parents=True, exist_ok=True)
    latch.write_text(
        json.dumps(
            {
                "schema": "l9.plan.pipeline_required.v1",
                "reason": "restore proof",
                "plan": str(bound),
                "repair": "skills/l9-plan/scripts/render_campaign_source.py",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    original = (
        "---\nname: t\noverview: t\nkernel_pass:\n  bound_path: kernel.plan.md\n"
        "  improve:\n    ran_at: '2026-01-01T00:00:00Z'\n    deltas: ['x']\n"
        "  recursive_alignment:\n    ran_at: '2026-01-01T00:01:00Z'\n    deltas: ['x']\n"
        "  validate_repair:\n    ran_at: '2026-01-01T00:02:00Z'\n    deltas: ['x']\n"
        "    body_sha256: '" + ("0" * 64) + "'\n---\n\n# body\n"
    )
    bound.write_text(original, encoding="utf-8")
    try:
        code = render.main(
            [
                str(_write(tmp_path, _plan())),
                "--out",
                str(out),
                "--repo-root",
                str(REPO),
                "--plan-md",
                str(bound),
            ]
        )
        assert code == 1
        assert latch.read_text(encoding="utf-8").startswith("{")
        assert "restore proof" in latch.read_text(encoding="utf-8")
    finally:
        latch.unlink(missing_ok=True)


@pytest.mark.optional_consumer
def test_declared_rollback_preflight_and_write_bounds_survive() -> None:
    source = render.render(
        _plan(),
        target="Quantum-L9/Cursor-Governance",
        campaign_id="x-plan",
        repo_root=REPO,
    )
    assert source["tasks"][0]["rollback"]["strategy"] == (
        "revert skill pack to previous tag; keep consumer repos unchanged"
    )
    assert source["tasks"][0]["authorization_ceiling"]["push"] is False
    assert source["tasks"][0]["authorization_ceiling"]["external_message"] is False
    claims = [item["claim"] for item in source["evidence_requirements"]]
    assert any("Preflight P0" in claim for claim in claims)
    assert any("must_not_modify=src/constellation_node_sdk/" in claim for claim in claims)


def test_a_write_inside_must_not_modify_is_refused() -> None:
    plan = _plan()
    plan["todos"][0]["files"] = ["src/constellation_node_sdk/transport.py"]
    with pytest.raises(render.RenderError) as caught:
        render.render(
            plan, target="Quantum-L9/Cursor-Governance", campaign_id="x-plan", repo_root=REPO
        )
    assert "must_not_modify" in str(caught.value)


@pytest.mark.optional_consumer
def test_a_verified_gar_plan_is_admitted_with_authority(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "l9_plan_test_gar_admit",
        REPO / "skills" / "l9-global-architect" / "scripts" / "write_plan_run.py",
    )
    assert spec is not None and spec.loader is not None
    writer = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(writer)
    finally:
        sys.dont_write_bytecode = previous
    run = tmp_path / "plan.gar-run.json"
    writer.write_run(
        run,
        governing_cause="Campaign lowering must keep the accepted architecture identity.",
        intervention="Reuse the verified GAR run file.",
        evidence_paths=["CANONICAL_LAW.md"],
        run_id="gar-plan-run-admit",
        workspace=REPO,
    )
    plan = _plan()
    plan["complexity"]["architectural_boundaries_crossed"] = ["program-execution"]
    plan_md = tmp_path / "plan.plan.md"
    plan_md.write_text("---\nname: t\noverview: t\n---\n\n# body\n", encoding="utf-8")
    out = tmp_path / "CAMPAIGN_SOURCE.yaml"
    code = render.main(
        [
            str(_write(tmp_path, plan)),
            "--out",
            str(out),
            "--repo-root",
            str(REPO),
            "--plan-md",
            str(plan_md),
            "--gar-run",
            str(run),
        ]
    )
    assert code == 0
    source = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert source["decisions"][0]["authority_id"] == "AUTH-001"
    assert source["decisions"][0]["status"] == "pending"
    stamped = plan_md.read_text(encoding="utf-8")
    assert "campaign_source_sha256:" in stamped
    digest = render.hashlib.sha256(out.read_bytes()).hexdigest()
    assert digest in stamped
    assert (out.parent / "blueprint" / "MANIFEST.yaml").is_file()


@pytest.mark.optional_consumer
def test_missing_or_unknown_decision_authority_is_refused(tmp_path: Path) -> None:
    code, out = _run(tmp_path, _plan())
    assert code == 0
    source = yaml.safe_load(out.read_text(encoding="utf-8"))
    source["decisions"] = [
        {
            "id": "DEC-001",
            "question": "Which architecture governs this campaign?",
            "status": "pending",
            "options": [{"id": "OPT-001", "description": "Keep the accepted identity."}],
            "selected_option_id": "OPT-001",
            "required_evidence_ids": [],
            "blocking_task_ids": [],
        }
    ]
    missing = tmp_path / "missing-authority.yaml"
    missing.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
    with pytest.raises(render.RenderError) as caught:
        render.check_admission(missing, REPO, blueprint_dir=tmp_path / "missing-blueprint")
    assert "authority" in str(caught.value).lower()

    source["decisions"][0]["authority_id"] = "AUTH-999"
    unknown = tmp_path / "unknown-authority.yaml"
    unknown.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
    with pytest.raises(render.RenderError) as caught_unknown:
        render.check_admission(unknown, REPO, blueprint_dir=tmp_path / "unknown-blueprint")
    unknown_text = str(caught_unknown.value)
    assert "AUTH-999" in unknown_text or "authority" in unknown_text.lower()


@pytest.mark.optional_consumer
def test_the_stamp_records_the_blueprint_digest(tmp_path: Path) -> None:
    code, out = _run(tmp_path, _plan())
    assert code == 0
    recorded = (tmp_path / "plan.plan.md").read_text(encoding="utf-8")
    assert "campaign_blueprint_sha256:" in recorded
    digest = render.blueprint_digest(out.parent / "blueprint")
    assert digest in recorded


def test_pipeline_latch_clear_is_best_effort(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    plan = tmp_path / "p.plan.md"
    plan.write_text("---\nname: t\noverview: t\n---\n", encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    original_root = render.GOV_ROOT
    render.GOV_ROOT = empty
    try:
        render._clear_plan_pipeline_latch(plan, tmp_path)
    finally:
        render.GOV_ROOT = original_root

    gate = _plan_kernel_gate()

    def _boom(_workspace: Path, _plan: Path) -> None:
        raise OSError("full")

    original_clear = gate.clear_pipeline_required
    gate.clear_pipeline_required = _boom
    try:
        render._clear_plan_pipeline_latch(plan, tmp_path)
    finally:
        gate.clear_pipeline_required = original_clear

    gov = tmp_path / "gov"
    hooks = gov / "ops" / "hooks"
    hooks.mkdir(parents=True)
    (hooks / "plan_kernel_gate.py").write_text("raise RuntimeError('boom')\n", encoding="utf-8")
    saved = sys.modules.pop("plan_kernel_gate", None)
    broken = str(hooks)
    sys.path.insert(0, broken)
    render.GOV_ROOT = gov
    try:
        render._clear_plan_pipeline_latch(plan, tmp_path)
        assert "not checked" in capsys.readouterr().err
    finally:
        render.GOV_ROOT = original_root
        while broken in sys.path:
            sys.path.remove(broken)
        sys.modules.pop("plan_kernel_gate", None)
        if saved is not None:
            sys.modules["plan_kernel_gate"] = saved

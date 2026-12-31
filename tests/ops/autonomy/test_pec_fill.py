"""PEC-VELOCITY: work-conserving fill and the IDLE_CAPACITY check-in finding.

Operator directive (2026-12-08), verbatim: "don't let work that can be done sit in
que needlessly EVER". At every check-in and every container exit the CTO computes
the READY set and launches until running equals the per-host cap; a ready lane
waiting while a slot is free is IDLE_CAPACITY. These tests fail on main, which has
no pec_fill module, no ``tick --pec-queue`` and no ``pec-fill`` subcommand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

AUTONOMY = Path(__file__).resolve().parents[3] / "ops" / "autonomy"
if str(AUTONOMY) not in sys.path:
    sys.path.insert(0, str(AUTONOMY))

import consumer_registry  # noqa: E402
import cto_campaign  # noqa: E402

try:
    pec_fill: Any = consumer_registry.provider(cto_campaign.FILL_POINT)
except consumer_registry.ProviderUnavailable:
    # The root tests here (the subcommand, the /lcto-pec contract and prompt) need no fill.
    # Every test of the fill itself is marked optional_consumer: skipped while the consumer
    # is uninstalled, and otherwise failing on None.
    pec_fill = None


def _lane(lane: str, state: str = "queued", paths=None, **extra: Any) -> dict[str, Any]:
    return {
        "lane": lane,
        "state": state,
        "spec": "specs/lane.md",
        "campaign_source": f"campaigns/{lane}.md",
        "ws": "/tmp/ws",
        "paths": paths or [f"src/{lane.lower()}/"],
        **extra,
    }


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "lane.md").write_text("# spec\n", encoding="utf-8")
    return tmp_path


def _queue(root: Path, lanes: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    # A queue names its repository: without one, open-PR disjointness is unproven.
    extra.setdefault("repo", "o/r")
    return {
        "schema": pec_fill.QUEUE_SCHEMA,
        "grants_permission": False,
        "root": str(root),
        "lanes": lanes,
        **extra,
    }


def _write(root: Path, queue: dict[str, Any]) -> Path:
    path = root / "pec-queue.json"
    path.write_text(json.dumps(queue), encoding="utf-8")
    return path


# --- IDLE_CAPACITY: fires when running < cap and ready > 0, quiet otherwise --------


@pytest.mark.optional_consumer
def test_idle_capacity_fires_when_slots_are_free_and_lanes_are_ready(root: Path) -> None:
    queue = _queue(root, [_lane("A"), _lane("B")])
    result = pec_fill.compute(queue, running=3, cap=8, open_pr_paths={})
    assert result["ready"] == ["A", "B"]
    lines = pec_fill.idle_capacity_lines(result, "q.json")
    assert len(lines) == 1
    assert lines[0].startswith("IDLE_CAPACITY running=3 cap=8 free=5 ready=2: lanes A, B")


@pytest.mark.optional_consumer
def test_idle_capacity_is_quiet_at_the_cap(root: Path) -> None:
    result = pec_fill.compute(_queue(root, [_lane("A")]), running=8, cap=8, open_pr_paths={})
    assert result["ready"] == ["A"] and result["launch"] == []
    assert pec_fill.idle_capacity_lines(result, "q.json") == []


@pytest.mark.optional_consumer
def test_idle_capacity_is_quiet_when_nothing_is_ready(root: Path) -> None:
    lanes = [_lane("A", "running"), _lane("B", depends_on=["A"])]
    result = pec_fill.compute(_queue(root, lanes), running=1, cap=8, open_pr_paths={})
    assert result["ready"] == []
    assert pec_fill.idle_capacity_lines(result, "q.json") == []
    assert result["waiting"] == {"B": "serial: dependency A (running)"}


# --- READY: spec written, dependencies met, paths disjoint ------------------------


@pytest.mark.optional_consumer
def test_a_lane_without_a_written_spec_is_not_ready(root: Path) -> None:
    result = pec_fill.compute(
        _queue(root, [_lane("A", spec="specs/absent.md")]), running=0, cap=8, open_pr_paths={}
    )
    assert result["ready"] == []
    assert result["waiting"]["A"].startswith("not ready: spec not written")


@pytest.mark.optional_consumer
def test_overlap_with_a_running_lane_or_an_open_pr_is_recorded_serial(root: Path) -> None:
    lanes = [
        _lane("A", "running", paths=["ops/autonomy/"]),
        _lane("B", paths=["ops/autonomy/pec_fill.py"]),
        _lane("C", paths=["docs/x.md"]),
        _lane("D", paths=["tests/y/"]),
    ]
    result = pec_fill.compute(
        _queue(root, lanes), running=1, cap=8, open_pr_paths={"o/r#9": ["docs/x.md"]}
    )
    assert result["ready"] == ["D"]
    assert result["waiting"]["B"].startswith("serial: path overlap with lane A")
    assert result["waiting"]["C"].startswith("serial: path overlap with open PR o/r#9")


@pytest.mark.optional_consumer
def test_two_ready_lanes_that_overlap_each_other_do_not_both_launch(root: Path) -> None:
    lanes = [_lane("A", paths=["src/x/"]), _lane("B", paths=["src/x/y.py"])]
    result = pec_fill.compute(_queue(root, lanes), running=0, cap=8, open_pr_paths={})
    assert result["ready"] == ["A"]
    assert result["waiting"]["B"].startswith("serial: path overlap with lane A")


@pytest.mark.optional_consumer
def test_unknown_open_prs_prove_no_disjointness(root: Path) -> None:
    result = pec_fill.compute(_queue(root, [_lane("A")]), running=0, cap=8, open_pr_paths=None)
    assert result["ready"] == []
    assert "open pull request paths unknown" in result["waiting"]["A"]


@pytest.mark.optional_consumer
def test_running_is_at_least_the_queues_own_running_lanes(root: Path) -> None:
    lanes = [_lane(x, "running") for x in "ABC"] + [_lane("D")]
    result = pec_fill.compute(_queue(root, lanes), running=0, cap=3, open_pr_paths={})
    assert result["running"] == 3 and result["launch"] == []


@pytest.mark.optional_consumer
def test_glob_and_dot_paths_overlap_conservatively() -> None:
    assert pec_fill.paths_overlap("src/**/*.py", "src/a/b.py")
    assert pec_fill.paths_overlap(".github/workflows/", ".github/workflows/ci.yml")
    assert not pec_fill.paths_overlap(".github/x", "github/x")
    assert not pec_fill.paths_overlap("src/a/", "src/ab/")
    assert pec_fill.paths_overlap("**", "anything")


# --- fill: launch until running equals the cap; refill on each exit ---------------


def _fill(path: Path, *, running: int, cap: int = 8, **kw: Any):
    launched: list[str] = []

    def launcher(lane, _q):
        launched.append(lane["lane"])
        return {"pid": 1}

    result = pec_fill.fill(
        path,
        launcher=launcher,
        counter=lambda: running,
        cap=cap,
        open_prs=lambda _repo: {},
        **kw,
    )
    return result, launched


@pytest.mark.optional_consumer
def test_fill_launches_the_ready_set_up_to_the_cap(root: Path) -> None:
    path = _write(root, _queue(root, [_lane(x) for x in "ABCDE"]))
    result, launched = _fill(path, running=5)
    assert launched == ["A", "B", "C"]
    assert result["idle_lines"] == []  # the free slots were filled
    states = {x["lane"]: x["state"] for x in json.loads(path.read_text())["lanes"]}
    assert states == {"A": "running", "B": "running", "C": "running", "D": "queued", "E": "queued"}


@pytest.mark.optional_consumer
def test_an_exit_refills_its_slot_at_once_not_in_a_wave(root: Path) -> None:
    lanes = [_lane("A", "running"), _lane("B"), _lane("C", depends_on=["A"])]
    path = _write(root, _queue(root, lanes))
    # One slot frees: A exits. B (independent) and C (dependency now met) are ready.
    _result, launched = _fill(path, running=0, cap=2, exited="A", status="succeeded")
    assert launched == ["B", "C"]
    states = {x["lane"]: x["state"] for x in json.loads(path.read_text())["lanes"]}
    assert states["A"] == "done"


@pytest.mark.optional_consumer
def test_a_failed_exit_is_recorded_and_still_refills(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A", "running"), _lane("B")]))
    _result, launched = _fill(path, running=0, exited="A", status="failed")
    assert launched == ["B"]
    lane = json.loads(path.read_text())["lanes"][0]
    assert (lane["state"], lane["exit_status"]) == ("failed", "failed")


@pytest.mark.optional_consumer
def test_waiting_reasons_are_recorded_in_the_queue(root: Path) -> None:
    lanes = [_lane("A", "running"), _lane("B", depends_on=["A"])]
    path = _write(root, _queue(root, lanes))
    _fill(path, running=1)
    lane = json.loads(path.read_text())["lanes"][1]
    assert lane["wait_reason"] == "serial: dependency A (running)"


@pytest.mark.optional_consumer
def test_dry_run_launches_nothing_and_reports_idle(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")]))
    result, launched = _fill(path, running=0, dry_run=True)
    assert launched == [] and result["idle_lines"]


@pytest.mark.optional_consumer
def test_a_malformed_queue_is_refused_by_name(root: Path) -> None:
    path = _write(root, {"schema": "x", "lanes": [{"lane": "A"}]})
    with pytest.raises(pec_fill.PecFillError, match="queue malformed"):
        _fill(path, running=0)


# --- the check-in tick emits IDLE_CAPACITY ----------------------------------------


def _campaign(workspace: Path) -> None:
    cto_campaign.init_campaign(
        workspace,
        campaign="ci-core-analyze-01",
        cto_session="s1",
        repos=["o/r"],
        train=None,
        cadence_min=7,
        force=False,
    )


def _tick(workspace: Path, queue: Path, running: int) -> dict[str, Any]:
    return cto_campaign.tick(
        workspace,
        observer=lambda _r, _p: {},
        pec_queue=queue,
        pec_counter=lambda: running,
        pec_cap=8,
        pec_open_prs=lambda _repo: {},
    )


@pytest.mark.optional_consumer
def test_tick_emits_idle_capacity_naming_the_lanes(root: Path, tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _campaign(workspace)
    queue = _write(root, _queue(root, [_lane("A"), _lane("B")], repo="o/r"))
    result = _tick(workspace, queue, running=2)
    idle = [line for line in result["liveness"] if line.startswith("IDLE_CAPACITY")]
    assert len(idle) == 1 and "lanes A, B" in idle[0] and "running=2 cap=8" in idle[0]


@pytest.mark.optional_consumer
def test_tick_is_quiet_at_the_cap(root: Path, tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _campaign(workspace)
    queue = _write(root, _queue(root, [_lane("A")]))
    result = _tick(workspace, queue, running=8)
    assert not [line for line in result["liveness"] if line.startswith("IDLE_CAPACITY")]


@pytest.mark.optional_consumer
def test_tick_names_an_unreadable_queue(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _campaign(workspace)
    result = _tick(workspace, tmp_path / "absent.json", running=0)
    assert any(line.startswith("PEC_QUEUE UNKNOWN") for line in result["liveness"])


def test_pec_fill_subcommand_is_registered() -> None:
    args = cto_campaign.build_parser().parse_args(
        ["pec-fill", "--queue", "q.json", "--exited", "A", "--status", "succeeded"]
    )
    assert (args.command, args.exited, args.status) == ("pec-fill", "A", "succeeded")


# --- the lcto-pec contract carries the rule, validated fail closed ----------------


def test_the_lcto_pec_contract_and_prompt_carry_the_work_conserving_rule() -> None:
    import cto_mode  # noqa: PLC0415

    contract = cto_mode.load_lcto_pec_contract()
    block = contract["work_conserving"]
    assert block["check_in_finding"] == "IDLE_CAPACITY"
    assert "max_concurrent_containers" in block["cap_source"]
    assert "needlessly EVER" in block["evidence"]["operator_directive"]
    prompt = cto_mode.render_lcto_pec_prompt(contract, "session_master")
    assert "WORK-CONSERVING" in prompt and "IDLE_CAPACITY" in prompt
    assert "Refill on each exit, never in waves" in prompt


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda d: d.pop("work_conserving"), "LCTO_PEC_CONTRACT_INCOMPLETE"),
        (
            lambda d: d.__setitem__(
                "sub_cto_system_prompt",
                d["sub_cto_system_prompt"].replace("WORK-CONSERVING", "WORK"),
            ),
            "LCTO_PEC_PROMPT_INCOMPLETE",
        ),
    ],
)
def test_dropping_the_rule_fails_the_contract(tmp_path: Path, mutate, reason: str) -> None:
    import cto_mode  # noqa: PLC0415
    import yaml  # noqa: PLC0415

    doc = yaml.safe_load(cto_mode.LCTO_PEC_CONTRACT.read_text(encoding="utf-8"))
    mutate(doc)
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    with pytest.raises(cto_mode.ContractError, match=reason):
        cto_mode.load_lcto_pec_contract(path)


# --- PEC MAXIMUM VELOCITY (operator directive ~14:55Z 2026-12-08) -----------------

PEC_MAX_VELOCITY = "Idle capacity while eligible work remains queued is an orchestration failure."


def _rendered_prompt() -> str:
    import cto_mode  # noqa: PLC0415

    return cto_mode.render_lcto_pec_prompt(cto_mode.load_lcto_pec_contract(), "session_master")


def test_rendered_prompt_carries_the_maximum_velocity_directive_verbatim() -> None:
    assert f'"{PEC_MAX_VELOCITY}"' in _rendered_prompt()


def test_rendered_prompt_carries_proactive_dispatch_to_keep_eight_of_eight() -> None:
    prompt = _rendered_prompt()
    line = next(x for x in prompt.splitlines() if "PROACTIVE DISPATCH" in x)
    assert "proactively identify, prepare and dispatch eligible work" in line
    assert "across the campaigns you are authorized for" in line
    assert "keep 8/8 containers productive" in line
    assert "this widens no campaign" in line


def test_contract_carries_the_directive_and_command_doc_quotes_it() -> None:
    import cto_mode  # noqa: PLC0415

    block = cto_mode.load_lcto_pec_contract()["work_conserving"]
    assert block["pec_maximum_velocity"] == PEC_MAX_VELOCITY
    assert PEC_MAX_VELOCITY in block["rules"]
    doc = (AUTONOMY.parents[1] / "commands" / "lcto-pec.md").read_text(encoding="utf-8")
    assert PEC_MAX_VELOCITY in doc


@pytest.mark.parametrize("token", [PEC_MAX_VELOCITY, "PROACTIVE DISPATCH"])
def test_dropping_the_maximum_velocity_line_fails_the_contract(tmp_path: Path, token) -> None:
    import cto_mode  # noqa: PLC0415
    import yaml  # noqa: PLC0415

    doc = yaml.safe_load(cto_mode.LCTO_PEC_CONTRACT.read_text(encoding="utf-8"))
    doc["sub_cto_system_prompt"] = doc["sub_cto_system_prompt"].replace(token, "")
    path = tmp_path / "MODE.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    with pytest.raises(cto_mode.ContractError, match="LCTO_PEC_PROMPT_INCOMPLETE"):
        cto_mode.load_lcto_pec_contract(path)


# --- audit #1671: a runner that dies without recording its exit cannot hold a slot -----


@pytest.mark.optional_consumer
def test_fill_records_each_runners_pid(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")]))
    _fill(path, running=0, alive=lambda _pid: True)
    lane = json.loads(path.read_text())["lanes"][0]
    assert (lane["state"], lane["runner_pid"]) == ("running", 1)


@pytest.mark.optional_consumer
def test_a_lost_runner_is_released_and_its_slot_refilled(root: Path) -> None:
    lanes = [
        _lane("A", "running", paths=["src/x/"], runner_pid=4242),
        _lane("B", paths=["src/x/y.py"]),
    ]
    path = _write(root, _queue(root, lanes))
    result, launched = _fill(path, running=0, cap=1, alive=lambda pid: pid != 4242)
    assert result["released"] == [{"lane": "A", "pid": 4242}]
    assert launched == ["B"]  # A's slot and its overlapping paths are free again
    lane = json.loads(path.read_text())["lanes"][0]
    assert (lane["state"], lane["exit_status"]) == ("failed", pec_fill.LOST_STATUS)


@pytest.mark.optional_consumer
def test_a_live_runner_and_a_pidless_lane_are_left_running(root: Path) -> None:
    lanes = [_lane("A", "running", runner_pid=7), _lane("B", "running")]
    path = _write(root, _queue(root, lanes))
    result, _launched = _fill(path, running=2, cap=2, alive=lambda _pid: True)
    assert result["released"] == []
    states = [x["state"] for x in json.loads(path.read_text())["lanes"]]
    assert states == ["running", "running"]


@pytest.mark.optional_consumer
def test_tick_names_a_lost_runner(root: Path, tmp_path: Path, monkeypatch) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    _campaign(workspace)
    monkeypatch.setattr(pec_fill, "pid_alive", lambda _pid: False)
    queue = _write(root, _queue(root, [_lane("A", "running", runner_pid=99)]))
    result = _tick(workspace, queue, running=1)
    assert any(line.startswith("PEC-LOST lane A: runner pid 99") for line in result["liveness"])


# --- PE-COMPILER (FACTORY-RELIABILITY-01) finding (f): a halt launches nothing ------
#
# Master handoff #1710, "PEC finding (f)": after operator HALT [M-163] the
# queue-exit refill auto-launched lane T-4A. Every launch path must read the halt.


def _halted_fill(path: Path, **kw: Any) -> tuple[dict[str, Any], list[str]]:
    return _fill(path, running=0, **kw)


@pytest.mark.optional_consumer
def test_a_queue_halt_launches_nothing_at_check_in(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A"), _lane("B")], halt="operator HALT [M-163]"))
    result, launched = _halted_fill(path)
    assert launched == []
    assert result["halted"] == "operator HALT [M-163]"
    assert result["idle_lines"] == []  # a halt is not idle capacity
    states = {x["lane"]: x["state"] for x in json.loads(path.read_text())["lanes"]}
    assert states == {"A": "queued", "B": "queued"}


@pytest.mark.optional_consumer
def test_a_halt_holds_on_queue_exit_and_still_records_the_exit(root: Path) -> None:
    lanes = [_lane("A", "running"), _lane("B"), _lane("C")]
    path = _write(root, _queue(root, lanes, halt="campaign halt"))
    env = {pec_fill.QUEUE_ENV: str(path), pec_fill.LANE_ENV: "A"}
    launched: list[str] = []

    def launcher(lane: dict[str, Any], _queue_path: Path) -> dict[str, Any]:
        launched.append(lane["lane"])
        return {"pid": 1}

    original = pec_fill.fill

    def fill(queue_path: Path, **kw: Any) -> dict[str, Any]:
        return original(
            queue_path,
            launcher=launcher,
            counter=lambda: 0,
            cap=8,
            open_prs=lambda _repo: {},
            **kw,
        )

    pec_fill.fill = fill
    try:
        result = pec_fill.on_container_exit("succeeded", env)
    finally:
        pec_fill.fill = original
    assert launched == []
    assert result is not None and result["halted"] == "campaign halt"
    assert result["refilled"] is False
    lanes_after = {x["lane"]: x for x in json.loads(path.read_text())["lanes"]}
    assert lanes_after["A"]["state"] == "done"  # the exit is still recorded
    assert lanes_after["B"]["state"] == "queued" and lanes_after["C"]["state"] == "queued"


@pytest.mark.optional_consumer
def test_an_operator_halt_file_beside_the_queue_launches_nothing(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")]))
    (path.parent / pec_fill.HALT_FILE).write_text("operator HALT\n", encoding="utf-8")
    result, launched = _halted_fill(path, exited=None)
    assert launched == [] and result["halted"] == "operator HALT"


@pytest.mark.optional_consumer
def test_an_empty_halt_file_still_halts(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")]))
    (path.parent / pec_fill.HALT_FILE).write_text("", encoding="utf-8")
    result, launched = _halted_fill(path)
    assert launched == [] and result["halted"]


@pytest.mark.optional_consumer
def test_the_halt_environment_variable_launches_nothing(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(pec_fill.HALT_ENV, "operator HALT via env")
    path = _write(root, _queue(root, [_lane("A")]))
    result, launched = _halted_fill(path)
    assert launched == [] and result["halted"] == "operator HALT via env"


@pytest.mark.optional_consumer
def test_observe_reports_the_halt_and_no_idle_capacity(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")], halt="hold"))
    result = pec_fill.observe(path, counter=lambda: 0, cap=8, open_prs=lambda _r: {})
    assert result["halted"] == "hold"
    assert result["launch"] == [] and result["idle_lines"] == []


@pytest.mark.optional_consumer
def test_without_a_halt_the_fill_still_launches(root: Path, monkeypatch) -> None:
    monkeypatch.delenv(pec_fill.HALT_ENV, raising=False)
    path = _write(root, _queue(root, [_lane("A")]))
    result, launched = _halted_fill(path)
    assert launched == ["A"] and result["halted"] is None


@pytest.mark.optional_consumer
def test_a_non_string_halt_is_refused_by_name(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")], halt=True))
    with pytest.raises(pec_fill.PecFillError, match="halt"):
        pec_fill.load_queue(path)


# --- PE-COMPILER finding (e): a continuation lane does not collide with its own PR --


@pytest.mark.optional_consumer
def test_a_continuation_lane_is_not_serialised_behind_its_own_pr(root: Path) -> None:
    lane = _lane("A", paths=["ops/x.py"], own_pr="o/r#12")
    queue = _queue(root, [lane], repo="o/r")
    result = pec_fill.compute(
        queue, running=0, cap=8, open_pr_paths={"o/r#12": ["ops/x.py", "tests/test_x.py"]}
    )
    assert result["ready"] == ["A"], result["waiting"]


@pytest.mark.optional_consumer
def test_a_continuation_lane_still_collides_with_another_pr(root: Path) -> None:
    lane = _lane("A", paths=["ops/x.py"], own_pr="o/r#12")
    queue = _queue(root, [lane], repo="o/r")
    result = pec_fill.compute(
        queue,
        running=0,
        cap=8,
        open_pr_paths={"o/r#12": ["ops/x.py"], "o/r#13": ["ops/x.py"]},
    )
    assert result["ready"] == []
    assert result["waiting"]["A"] == (
        "serial: path overlap with open PR o/r#13 (ops/x.py ~ ops/x.py)"
    )


@pytest.mark.optional_consumer
def test_a_lane_without_own_pr_still_collides_with_that_pr(root: Path) -> None:
    queue = _queue(root, [_lane("A", paths=["ops/x.py"])], repo="o/r")
    result = pec_fill.compute(queue, running=0, cap=8, open_pr_paths={"o/r#12": ["ops/x.py"]})
    assert result["ready"] == []


@pytest.mark.optional_consumer
@pytest.mark.parametrize("own_pr", ["#12", "12", 12, "o/r#0", "other/repo#12", ""])
def test_own_pr_must_name_a_pr_of_the_queue_repository(root: Path, own_pr: Any) -> None:
    path = _write(root, _queue(root, [_lane("A", own_pr=own_pr)], repo="o/r"))
    with pytest.raises(pec_fill.PecFillError, match="own_pr"):
        pec_fill.load_queue(path)


@pytest.mark.optional_consumer
def test_a_halt_is_named_in_the_check_in_lines(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")], halt="operator HALT [M-163]"))
    result = pec_fill.observe(path, counter=lambda: 0, cap=8, open_prs=lambda _r: {})
    assert pec_fill.wait_lines(result)[0] == "PEC-HALTED: no lane launches (operator HALT [M-163])"


# --- PE-COMPILER (CTO ANSWER M-FR01-003): the launcher forwards CONFIG= ------------
#
# SCE-REL friction #2 (#1711): make_launcher built the runner argv without CONFIG=, so
# a lane needing a non-default pec-container config ran under the default one.


class _Proc:
    pid = 4242


def _launch_argv(
    root: Path, monkeypatch: pytest.MonkeyPatch, lane: dict[str, Any], **queue_extra: Any
) -> list[str]:
    seen: dict[str, Any] = {}

    def popen(argv: list[str], **_kw: Any) -> _Proc:
        seen["argv"] = argv
        return _Proc()

    monkeypatch.setattr(pec_fill.subprocess, "Popen", popen)
    path = _write(root, _queue(root, [lane], **queue_extra))
    queue = pec_fill.load_queue(path)
    pec_fill.make_launcher(queue["lanes"][0], path, queue)
    return seen["argv"]


@pytest.mark.optional_consumer
def test_the_launcher_forwards_a_lanes_config(root: Path, monkeypatch) -> None:
    argv = _launch_argv(root, monkeypatch, _lane("A", config="/cfg/lane.yaml"))
    assert "CONFIG=/cfg/lane.yaml" in argv


@pytest.mark.optional_consumer
def test_the_launcher_falls_back_to_the_queues_config(root: Path, monkeypatch) -> None:
    argv = _launch_argv(root, monkeypatch, _lane("A"), config="/cfg/queue.yaml")
    assert "CONFIG=/cfg/queue.yaml" in argv


@pytest.mark.optional_consumer
def test_a_lanes_config_wins_over_the_queues(root: Path, monkeypatch) -> None:
    argv = _launch_argv(
        root, monkeypatch, _lane("A", config="/cfg/lane.yaml"), config="/cfg/queue.yaml"
    )
    assert [a for a in argv if a.startswith("CONFIG=")] == ["CONFIG=/cfg/lane.yaml"]


@pytest.mark.optional_consumer
def test_no_config_passes_no_config(root: Path, monkeypatch) -> None:
    argv = _launch_argv(root, monkeypatch, _lane("A"))
    assert not any(a.startswith("CONFIG=") for a in argv)


@pytest.mark.optional_consumer
@pytest.mark.parametrize("where", ["lane", "queue"])
def test_a_malformed_config_is_refused_by_name(root: Path, where: str) -> None:
    lane = _lane("A", config="") if where == "lane" else _lane("A")
    extra = {"config": 7} if where == "queue" else {}
    path = _write(root, _queue(root, [lane], **extra))
    with pytest.raises(pec_fill.PecFillError, match="config"):
        pec_fill.load_queue(path)


@pytest.mark.optional_consumer
def test_fill_hands_the_queues_config_to_the_launcher(root: Path) -> None:
    path = _write(root, _queue(root, [_lane("A")], config="/cfg/queue.yaml"))
    seen: list[Any] = []

    def launcher(lane: dict[str, Any], _queue_path: Path) -> dict[str, Any]:
        seen.append(lane.get("config"))
        return {"pid": 1}

    pec_fill.fill(path, launcher=launcher, counter=lambda: 0, cap=8, open_prs=lambda _r: {})
    assert seen == ["/cfg/queue.yaml"]
    assert "config" not in json.loads(path.read_text())["lanes"][0]  # the queue is not rewritten


# --- PE-COMPILER (CTO ANSWER FR-M7) pe-pec-fill-overlap-open-pr ---------------------
#
# A queue that named no ``repo`` read open pull requests as none at all ({}), so every
# lane was "disjoint" from every open PR and pec-fill launched lanes over them. A
# renamed file was also listed only under its new name.


@pytest.mark.optional_consumer
def test_a_queue_without_a_repo_proves_no_disjointness_and_launches_nothing(root: Path) -> None:
    queue = _queue(root, [_lane("A")])
    queue.pop("repo", None)
    path = _write(root, queue)
    result = pec_fill.fill(
        path,
        launcher=lambda lane, _q: {"pid": 1},
        counter=lambda: 0,
        cap=8,
        open_prs=lambda _repo: {},
    )
    assert result["launched"] == []
    assert result["waiting"]["A"].startswith("not ready: open pull request paths unknown")
    assert "repo" in result["waiting"]["A"]


@pytest.mark.optional_consumer
def test_observe_without_a_repo_reports_the_same_wait(root: Path) -> None:
    queue = _queue(root, [_lane("A")])
    queue.pop("repo", None)
    path = _write(root, queue)
    result = pec_fill.observe(path, counter=lambda: 0, cap=8, open_prs=lambda _r: {})
    assert result["ready"] == [] and result["idle_lines"] == []


@pytest.mark.optional_consumer
def test_a_renamed_files_old_path_is_part_of_the_open_prs_footprint(monkeypatch) -> None:
    pages = {
        "repos/o/r/pulls?state=open&per_page=100&page=1": [{"number": 7}],
        "repos/o/r/pulls/7/files?per_page=100&page=1": [
            {"filename": "src/new.py", "previous_filename": "src/old.py", "status": "renamed"},
            {"filename": "src/other.py", "status": "modified"},
        ],
    }

    class _Done:
        def __init__(self, body: Any) -> None:
            self.returncode, self.stdout, self.stderr = 0, json.dumps(body), ""

    monkeypatch.setattr(pec_fill.subprocess, "run", lambda argv, **_kw: _Done(pages[argv[-1]]))
    assert sorted(pec_fill.gh_open_pr_paths("o/r")["o/r#7"]) == [
        "src/new.py",
        "src/old.py",
        "src/other.py",
    ]

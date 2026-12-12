"""PEC-VELOCITY: per-host container cap, resource floor, per-run receipts, exit refill.

Operator directive (2026-12-08), verbatim: "increase container cap to 8 for higher
velocity and concurrent production using PEC - it's slower so running more
containers concurrently compensates for it's lack of coding speed - but the
tortoise won the race - so steady progress is the key - but don't let work that
can be done sit in que needlessly EVER".

Each test here fails on main before the lane: main has no ``campaign_host`` policy
block, no admission check, one shared ``receipt.json`` and no exit refill.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PE_ROOT = REPO / "environment" / "program-execution"
CONTAINER = PE_ROOT / "container"
POLICY = PE_ROOT / "registry" / "EXECUTION_CONCURRENCY_POLICY.yaml"
VALIDATE_AUTONOMY = PE_ROOT / "peer_execution" / "autonomy" / "validate_autonomy.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module  # dataclasses resolve their module through sys.modules
    spec.loader.exec_module(module)
    return module


pec = _load("pec_container_velocity_under_test", CONTAINER / "pec_container.py")
pec_fill = _load("pec_fill_velocity_under_test", REPO / "ops" / "autonomy" / "pec_fill.py")


def _plan(name: str = "pec-lane-20261208T000000Z-abc123"):
    return pec.Plan(argv=[], container_name=name, image="img", workers=None)


AMPLE = {"available_memory_mb": 1e6, "available_cpus": 64.0}


# --- 1. the cap: 8 per campaign host, the 9th refused by name ---------------------


def test_policy_declares_eight_containers_per_campaign_host() -> None:
    policy = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
    assert policy["campaign_host"]["max_concurrent_containers"] == 8
    cap, floor = pec.host_policy()
    assert cap == 8
    assert set(floor) == {"min_available_memory_mb", "min_available_cpus"}


def test_the_ninth_container_is_refused_by_name() -> None:
    eight = [f"pec-lane-{i}" for i in range(8)]
    plan = _plan()
    pec.launch_admission(plan, count=lambda: eight, resources=lambda: AMPLE)
    codes = [b["code"] for b in plan.blockers]
    assert codes == ["PEC_CONTAINER_CAP_REACHED"]
    assert "#9" in plan.blockers[0]["detail"]
    assert "max_concurrent_containers" in plan.blockers[0]["detail"]


def test_the_eighth_container_is_admitted() -> None:
    plan = _plan()
    seven = [f"pec-{i}" for i in range(7)]
    pec.launch_admission(plan, count=lambda: seven, resources=lambda: AMPLE)
    assert plan.blockers == []


def test_an_uncountable_host_refuses_by_name() -> None:
    plan = _plan()
    pec.launch_admission(plan, count=lambda: None, resources=lambda: AMPLE)
    assert [b["code"] for b in plan.blockers] == ["PEC_CONTAINER_COUNT_UNKNOWN"]


def test_the_count_takes_labelled_and_runner_named_containers_only(monkeypatch) -> None:
    out = "pec-a-1\t\nfoo\tpec-x\nother\t\npostgres\t\n"
    monkeypatch.setattr(
        pec.subprocess,
        "run",
        lambda argv, **_k: subprocess.CompletedProcess(argv, 0, stdout=out, stderr=""),
    )
    assert pec.running_campaign_containers() == ["pec-a-1", "foo"]


def test_every_container_carries_the_campaign_label() -> None:
    assert pec.CAMPAIGN_LABEL == "l9.pec-campaign"
    source = (CONTAINER / "pec_container.py").read_text(encoding="utf-8")
    assert 'argv += ["--label", f"{CAMPAIGN_LABEL}={plan.container_name}"]' in source


def test_the_cap_is_judged_under_the_launch_lock_before_docker_run() -> None:
    source = (CONTAINER / "pec_container.py").read_text(encoding="utf-8")
    body = source[source.index("    with launch_lock():") :]
    body = body[: body.index("status, container_id, code = _start(plan)")]
    assert "launch_admission(plan)" in body


# --- 4. the resource floor refuses by name ---------------------------------------


def test_the_resource_floor_refuses_by_name() -> None:
    plan = _plan()
    pec.launch_admission(
        plan,
        count=lambda: [],
        resources=lambda: {"available_memory_mb": 100.0, "available_cpus": 0.2},
        sleep=lambda _s: None,
    )
    assert [b["code"] for b in plan.blockers] == ["HOST_RESOURCE_FLOOR"]
    detail = plan.blockers[0]["detail"]
    assert "available memory 100 MB < floor" in detail
    assert "available CPUs 0.20 < floor" in detail
    assert "resource_floor" in detail


def test_an_unmeasurable_host_refuses_by_name() -> None:
    plan = _plan()
    pec.launch_admission(
        plan, count=lambda: [], resources=lambda: {"available_memory_mb": None, "available_cpus": 4}
    )
    assert [b["code"] for b in plan.blockers] == ["HOST_RESOURCE_UNKNOWN"]


# --- PEC-HOST-FLOOR-R: idle CPUs from /proc/stat, the floor re-measured ----------


def _stat(tmp_path: Path, *lines: str) -> Path:
    path = tmp_path / "stat"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_proc_stat_idle_fraction_counts_idle_and_iowait(tmp_path) -> None:
    path = _stat(tmp_path, "cpu  100 0 50 800 50 0 0 0 7 7", "cpu0 1 2 3 4 5 6 7 8 0 0")
    # idle = idle + iowait; total = user..steal (guest fields already in user/nice)
    assert pec.read_proc_stat_cpu(path) == (850, 1000)
    first, second = (850, 1000), (850 + 300, 1000 + 400)
    assert pec.idle_cpus_between(first, second, 4) == pytest.approx(3.0)
    assert pec.idle_cpus_between(first, first, 4) is None  # no tick elapsed


def test_available_cpus_measures_instantaneous_idle_from_two_samples(tmp_path) -> None:
    path = tmp_path / "stat"
    samples = iter(["cpu  100 0 0 900 0 0 0 0 0 0", "cpu  200 0 0 1200 0 0 0 0 0 0"])
    path.write_text(next(samples), encoding="utf-8")
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        path.write_text(next(samples), encoding="utf-8")

    cpus, method = pec.available_cpus(
        stat_path=path, sleep=sleep, cpu_count=lambda: 4, loadavg=lambda: (99.0, 0, 0)
    )
    # 300 idle of 400 ticks on 4 CPUs; the lagging load average (99) is not used
    assert (cpus, method) == (pytest.approx(3.0), pec.CPU_METHOD_PROC_STAT)
    assert slept == [pec.CPU_SAMPLE_INTERVAL_S]


def test_available_cpus_falls_back_to_loadavg_without_proc_stat(tmp_path) -> None:
    cpus, method = pec.available_cpus(
        stat_path=tmp_path / "absent",
        sleep=lambda _s: pytest.fail("no sample interval without /proc/stat"),
        cpu_count=lambda: 4,
        loadavg=lambda: (1.5, 0, 0),
    )
    assert (cpus, method) == (pytest.approx(2.5), pec.CPU_METHOD_LOADAVG)


def test_available_cpus_is_none_when_nothing_can_be_read(tmp_path) -> None:
    def no_loadavg():
        raise OSError("unavailable")

    cpus, method = pec.available_cpus(
        stat_path=tmp_path / "absent", cpu_count=lambda: 4, loadavg=no_loadavg
    )
    assert (cpus, method) == (None, pec.CPU_METHOD_NONE)
    plan = _plan()
    pec.launch_admission(
        plan,
        count=lambda: [],
        resources=lambda: {"available_memory_mb": 1e6, "available_cpus": cpus},
        sleep=lambda _s: pytest.fail("an unmeasurable host is refused at once"),
    )
    assert [b["code"] for b in plan.blockers] == ["HOST_RESOURCE_UNKNOWN"]


def _sequence(*cpus: float):
    readings = iter(cpus)
    calls = []

    def measure():
        calls.append(1)
        return {
            "available_memory_mb": 1e6,
            "available_cpus": next(readings),
            "cpu_method": pec.CPU_METHOD_PROC_STAT,
        }

    return measure, calls


def test_a_spike_that_clears_within_the_retry_window_is_admitted() -> None:
    measure, calls = _sequence(0.26, 3.1)
    slept = []
    plan = _plan()
    pec.launch_admission(plan, count=lambda: [], resources=measure, sleep=slept.append)
    assert plan.blockers == []
    assert len(calls) == 2
    assert slept == [pec.FLOOR_BACKOFF_S[0]]


def test_every_sample_below_the_floor_refuses_naming_each_sample() -> None:
    measure, calls = _sequence(0.81, 0.4, 0.26)
    slept = []
    plan = _plan()
    pec.launch_admission(plan, count=lambda: [], resources=measure, sleep=slept.append)
    assert [b["code"] for b in plan.blockers] == ["HOST_RESOURCE_FLOOR"]
    assert len(calls) == pec.FLOOR_ATTEMPTS == 3
    assert slept == list(pec.FLOOR_BACKOFF_S)
    detail = plan.blockers[0]["detail"]
    for sample in ("#1 memory", "CPUs 0.81", "CPUs 0.40", "CPUs 0.26"):
        assert sample in detail
    assert pec.CPU_METHOD_PROC_STAT in detail
    assert "resource_floor" in detail


def test_retry_window_stays_bounded() -> None:
    worst = pec.FLOOR_ATTEMPTS * pec.CPU_SAMPLE_INTERVAL_S + sum(
        pec.FLOOR_BACKOFF_S[: pec.FLOOR_ATTEMPTS - 1]
    )
    assert worst < 30


def test_a_saturated_host_is_still_refused(tmp_path) -> None:
    path = tmp_path / "stat"
    ticks = {"busy": 0, "idle": 0}

    def write():
        path.write_text(f"cpu  {ticks['busy']} 0 0 {ticks['idle']} 0 0 0 0 0 0", encoding="utf-8")

    write()

    def sleep(_seconds):  # every interval: 4 CPUs fully busy, 1% idle
        ticks["busy"] += 396
        ticks["idle"] += 4
        write()

    def measure():
        cpus, method = pec.available_cpus(
            stat_path=path, sleep=sleep, cpu_count=lambda: 4, loadavg=lambda: (0.0, 0, 0)
        )
        return {"available_memory_mb": 1e6, "available_cpus": cpus, "cpu_method": method}

    plan = _plan()
    pec.launch_admission(plan, count=lambda: [], resources=measure, sleep=sleep)
    assert [b["code"] for b in plan.blockers] == ["HOST_RESOURCE_FLOOR"]
    detail = plan.blockers[0]["detail"]
    for attempt in range(1, pec.FLOOR_ATTEMPTS + 1):
        assert f"#{attempt} memory 1000000 MB, CPUs 0.04 (proc_stat_idle)" in detail


def test_a_launch_the_cap_refuses_is_measured_once() -> None:
    measure, calls = _sequence(0.2, 0.2, 0.2)
    plan = _plan()
    eight = [f"pec-{i}" for i in range(8)]
    pec.launch_admission(
        plan, count=lambda: eight, resources=measure, sleep=lambda _s: pytest.fail("no retry")
    )
    assert [b["code"] for b in plan.blockers] == [
        "PEC_CONTAINER_CAP_REACHED",
        "HOST_RESOURCE_FLOOR",
    ]
    assert len(calls) == 1


def test_host_resources_reports_the_cpu_method() -> None:
    have = pec.host_resources()
    assert have["cpu_method"] in {
        pec.CPU_METHOD_PROC_STAT,
        pec.CPU_METHOD_LOADAVG,
        pec.CPU_METHOD_NONE,
    }


# --- the validator: a missing or malformed cap is rejected -----------------------


def _validate(tmp_path: Path, policy: dict) -> list[str]:
    here = tmp_path / "peer_execution" / "autonomy"
    here.mkdir(parents=True)
    for name in ("scope_disjoint.py", "campaign_host.py"):
        shutil.copy(PE_ROOT / "peer_execution" / "autonomy" / name, here)
    (tmp_path / "registry").mkdir()
    (tmp_path / "registry" / "EXECUTION_CONCURRENCY_POLICY.yaml").write_text(
        yaml.safe_dump(policy), encoding="utf-8"
    )
    module = _load("validate_autonomy_velocity", VALIDATE_AUTONOMY)
    module.HERE = here
    return module._concurrency_policy_failures()


def test_validator_accepts_the_shipped_policy(tmp_path: Path) -> None:
    assert _validate(tmp_path, yaml.safe_load(POLICY.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda p: p.pop("campaign_host"), "campaign_host is missing"),
        (lambda p: p["campaign_host"].pop("max_concurrent_containers"), "missing required"),
        (lambda p: p["campaign_host"].__setitem__("max_concurrent_containers", "8"), "integer"),
        (lambda p: p["campaign_host"].__setitem__("max_concurrent_containers", True), "integer"),
        (lambda p: p["campaign_host"].__setitem__("max_concurrent_containers", 0), "integer"),
        (lambda p: p["campaign_host"].__setitem__("max_parallel", 4), "nothing enforces"),
        (lambda p: p["campaign_host"].__setitem__("resource_floor", 3), "mapping"),
        (
            lambda p: p["campaign_host"]["resource_floor"].__setitem__(
                "min_available_memory_mb", -1
            ),
            "non-negative",
        ),
    ],
)
def test_validator_rejects_a_missing_or_malformed_cap(tmp_path: Path, mutate, needle) -> None:
    policy = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
    mutate(policy)
    failures = _validate(tmp_path, policy)
    assert any(needle in item for item in failures), failures


def test_the_runtime_refuses_a_malformed_policy_by_name(tmp_path: Path) -> None:
    policy = yaml.safe_load(POLICY.read_text(encoding="utf-8"))
    policy["campaign_host"]["max_concurrent_containers"] = "eight"
    path = tmp_path / "policy.yaml"
    path.write_text(yaml.safe_dump(policy), encoding="utf-8")
    plan = _plan()
    pec.launch_admission(plan, policy_path=path, count=lambda: [], resources=lambda: AMPLE)
    assert [b["code"] for b in plan.blockers] == ["PEC_CONTAINER_POLICY_INVALID"]


# --- 5. per-run receipts: two concurrent runs on one WS --------------------------


def _payload(name: str, status: str) -> dict:
    return {"container_name": name, "status": status, "schema": pec.RECEIPT_SCHEMA}


def test_two_concurrent_runs_on_one_ws_keep_distinct_receipts(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    runs = [f"pec-lane-20261208T000000Z-{i:06x}" for i in range(2)]
    barrier = threading.Barrier(2)

    def write(name: str) -> None:
        barrier.wait()
        for status in ("running", "succeeded" if name == runs[0] else "failed"):
            pec.write_receipt(ws, _payload(name, status))

    threads = [threading.Thread(target=write, args=(name,)) for name in runs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    first = json.loads(pec.receipt_path(ws, runs[0]).read_text(encoding="utf-8"))
    second = json.loads(pec.receipt_path(ws, runs[1]).read_text(encoding="utf-8"))
    assert (first["container_name"], first["status"]) == (runs[0], "succeeded")
    assert (second["container_name"], second["status"]) == (runs[1], "failed")
    assert pec.run_receipts(ws) == sorted(pec.receipt_path(ws, r) for r in runs)
    # No shared file the last run to finish would overwrite.
    assert not (ws / ".l9" / "pec-container" / "receipt.json").exists()


def test_each_run_resolves_its_own_receipt(tmp_path: Path, capsys) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    for name, status in (("pec-a-1", "succeeded"), ("pec-b-2", "failed")):
        pec.write_receipt(ws, _payload(name, status))
    for name, status in (("pec-a-1", "succeeded"), ("pec-b-2", "failed")):
        assert pec.main(["receipt", "--workspace", str(ws), "--run", name]) == 0
        assert json.loads(capsys.readouterr().out)["status"] == status
    assert pec.main(["receipt", "--workspace", str(ws), "--run", "pec-absent"]) == 1
    assert pec.main(["receipt", "--workspace", str(ws), "--run", "../escape"]) == 2


def test_the_container_knows_its_own_run_and_receipt() -> None:
    source = (CONTAINER / "pec_container.py").read_text(encoding="utf-8")
    assert '"PEC_RUN_ID": plan.container_name,' in source
    assert "RECEIPT_RUNS_RELATIVE}/{plan.container_name}/{RECEIPT_NAME}" in source


def test_no_reader_names_the_shared_receipt_path() -> None:
    """Every reader moved to the per-run path; the old single file is named nowhere."""
    # Built from parts so this test file does not itself name the path it searches for.
    needle = "pec-container/" + "receipt.json"
    proc = subprocess.run(
        # Historical campaign briefs under docs/campaigns are records, not readers.
        [
            "git",
            "-C",
            str(REPO),
            "grep",
            "-l",
            needle,
            "--",
            ".",
            ":(exclude)docs/campaigns",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout.strip() == "", proc.stdout


# --- 3. a container exit triggers the refill computation -------------------------


def _queue(tmp_path: Path) -> Path:
    spec = tmp_path / "spec.md"
    spec.write_text("# lane\n", encoding="utf-8")
    lanes = [
        {"lane": "A", "state": "running", "paths": ["src/a/"]},
        {"lane": "B", "state": "queued", "paths": ["src/b/"]},
    ]
    for lane in lanes:
        lane.update({"spec": "spec.md", "campaign_source": "c.md", "ws": str(tmp_path)})
    path = tmp_path / "queue.json"
    path.write_text(
        json.dumps(
            {
                "schema": pec_fill.QUEUE_SCHEMA,
                "grants_permission": False,
                "root": str(tmp_path),
                # Without a repo, open-PR disjointness is unproven and nothing launches.
                "repo": "o/r",
                "lanes": lanes,
            }
        ),
        encoding="utf-8",
    )
    return path


def test_a_container_exit_triggers_the_refill_computation(tmp_path, monkeypatch) -> None:
    queue = _queue(tmp_path)
    launched: list[str] = []
    monkeypatch.setattr(
        pec_fill, "make_launcher", lambda lane, _q: launched.append(lane["lane"]) or {}
    )
    monkeypatch.setattr(pec_fill, "docker_running_count", lambda: 0)
    monkeypatch.setattr(pec_fill, "container_cap", lambda: 8)
    monkeypatch.setattr(pec_fill, "gh_open_pr_paths", lambda _repo: {})
    monkeypatch.setattr(pec, "_pec_fill_module", lambda: pec_fill)
    monkeypatch.setenv("L9_PEC_QUEUE", str(queue))
    monkeypatch.setenv("L9_PEC_LANE", "A")
    plan = _plan("pec-a-1")
    monkeypatch.setattr(pec, "_follow", lambda _cid, _t: ("succeeded", 0))
    monkeypatch.setattr(pec, "write_receipt", lambda ws, payload: tmp_path / "r.json")
    monkeypatch.setattr(pec, "_receipt", lambda _plan, **fields: fields)
    code = pec._follow_and_record(plan, "cid", 60, workspace=tmp_path, started="t", common={})
    assert code == 0
    state = {x["lane"]: x for x in json.loads(queue.read_text(encoding="utf-8"))["lanes"]}
    assert state["A"]["state"] == "done" and state["A"]["exit_status"] == "succeeded"
    assert launched == ["B"] and state["B"]["state"] == "running"


def test_a_cap_refusal_requeues_and_does_not_refill(tmp_path, monkeypatch) -> None:
    queue = _queue(tmp_path)
    launched: list[str] = []
    monkeypatch.setattr(
        pec_fill, "make_launcher", lambda lane, _q: launched.append(lane["lane"]) or {}
    )
    monkeypatch.setattr(pec_fill, "docker_running_count", lambda: 8)
    monkeypatch.setattr(pec_fill, "container_cap", lambda: 8)
    monkeypatch.setattr(pec_fill, "gh_open_pr_paths", lambda _repo: {})
    monkeypatch.setattr(pec, "_pec_fill_module", lambda: pec_fill)
    monkeypatch.setenv("L9_PEC_QUEUE", str(queue))
    monkeypatch.setenv("L9_PEC_LANE", "A")
    plan = _plan("pec-a-1")
    plan.block("PEC_CONTAINER_CAP_REACHED", "8 running")
    assert pec._refuse(plan, tmp_path, {}, can_write=False) == pec.EXIT_BLOCKED
    state = {x["lane"]: x for x in json.loads(queue.read_text(encoding="utf-8"))["lanes"]}
    assert state["A"]["state"] == "queued" and state["A"]["exit_status"] == "refused"
    assert launched == []


def test_a_run_without_a_queue_never_refills(monkeypatch) -> None:
    monkeypatch.delenv("L9_PEC_QUEUE", raising=False)
    monkeypatch.setattr(pec, "_pec_fill_module", lambda: pytest.fail("no queue, no refill"))
    pec.refill_on_exit("succeeded")


def test_a_refill_failure_is_named_and_never_changes_the_exit(
    monkeypatch, capsys, tmp_path: Path
) -> None:
    # A missing queue under tmp_path, never /nonexistent: pec_fill's lock creates
    # its parent directory, and as root that created /nonexistent for the whole
    # host, breaking every later test that relies on /nonexistent not existing
    # (test_publish_path_gate's `git -C /nonexistent` case).
    monkeypatch.setenv("L9_PEC_QUEUE", str(tmp_path / "absent" / "queue.json"))
    monkeypatch.setattr(pec, "_pec_fill_module", lambda: pec_fill)
    pec.refill_on_exit("succeeded")
    assert "PEC REFILL FAILED" in capsys.readouterr().err


if __name__ == "__main__":  # pragma: no cover
    sys.exit(pytest.main([__file__, "-q"]))

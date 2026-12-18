"""Test-run cache (scripts/run_tests.py), its binding into the audit, one lane per PR and the
quick profile's test selection.

Every git repository here is a throwaway under tmp_path; nothing reaches the network.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "skills" / "l9-pr-audit" / "scripts"


def _load(name: str, alias: str, path: Path):  # noqa: ANN202 - the module object
    spec = importlib.util.spec_from_file_location(alias, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    previous, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


rt = _load("run_tests", "_l9_run_tests", SCRIPTS / "run_tests.py")
pipeline = _load(
    "pipeline", "_l9_pr_audit_pipeline_runtests", Path(__file__).with_name("test_audit_pipeline.py")
)
run_dir = pipeline.run_dir

# Increments the integer in $COUNTER (inherited, so not part of the cache key) and exits.
BUMP = [
    sys.executable,
    "-c",
    "import os,pathlib; p=pathlib.Path(os.environ['COUNTER']); "
    "p.write_text(str(int(p.read_text()) + 1 if p.exists() else 1))",
]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def commit(repo: Path, files: dict[str, str], message: str) -> str:
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """A clone with PR 1 (base main) and PR 2 stacked on it, and the run's frozen set."""
    clone = tmp_path / "clone"
    clone.mkdir()
    git(clone, "init", "-q", "-b", "main")
    base = commit(clone, {"src/a.py": "A = 1\n", "src/b.py": "B = 1\n"}, "base")
    head1 = commit(clone, {"src/a.py": "A = 2\n"}, "pr1")
    git(clone, "checkout", "-q", "-b", "two", base)
    head2 = commit(clone, {"src/b.py": "B = 2\n"}, "pr2")
    git(clone, "update-ref", "refs/remotes/origin/pr/1", head1)
    git(clone, "update-ref", "refs/remotes/origin/pr/2", head2)
    run = tmp_path / "run"
    (run / "snapshots").mkdir(parents=True)
    (run / "frozen-pr-set.json").write_text(
        json.dumps(
            {
                "prs": [{"pr": 1, "head_sha": head1}, {"pr": 2, "head_sha": head2}],
                "external_prs": [],
            }
        )
    )
    for n in (1, 2):
        (run / "snapshots" / f"pr-{n}.json").write_text(json.dumps({"base_sha": base}))
    counter = tmp_path / "counter"
    monkeypatch.setenv("COUNTER", str(counter))
    return {
        "clone": clone,
        "run": run,
        "base": base,
        "heads": {1: head1, 2: head2},
        "count": lambda: int(counter.read_text()) if counter.exists() else 0,
    }


def test_a_tree_and_command_run_once_and_are_reused(audit: dict) -> None:
    first, rec = rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    again, rec2 = rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    assert audit["count"]() == 1
    assert first == again and rec == rec2
    assert rec["result"] == "PASS" and rec["commits"] == [audit["heads"][1]]
    assert (audit["run"] / rec["log_path"]).is_file()


def test_a_commit_and_its_tree_share_one_record(audit: dict) -> None:
    rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    tree = git(audit["clone"], "rev-parse", f"{audit['heads'][1]}^{{tree}}")
    _, rec = rt.run_once(audit["run"], audit["clone"], tree, BUMP)
    assert audit["count"]() == 1 and rec["tree_sha"] == tree


def test_argv_or_env_changes_the_key(audit: dict) -> None:
    rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    rt.run_once(audit["run"], audit["clone"], "pr/1", [*BUMP, "x"])
    rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP, {"K": "v"})
    assert audit["count"]() == 3


def test_fresh_reruns_and_keeps_the_earlier_record(audit: dict) -> None:
    path, _ = rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP, fresh=True)
    assert audit["count"]() == 2
    kept = sorted(p.name for p in path.parent.glob(f"{path.stem}.*.json"))
    assert len(kept) == 1 and path.is_file()


def test_an_interrupted_run_leaves_no_record_and_runs_again(audit: dict) -> None:
    # A holder that died mid-run: its lock remains, its record was never written.
    key = rt.run_key(BUMP, {})
    tree = git(audit["clone"], "rev-parse", f"{audit['heads'][1]}^{{tree}}")
    lock = audit["run"] / "runs" / "tests" / tree / f"{key}.lock"
    lock.mkdir(parents=True)
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    (lock / "pid").write_text(str(dead.pid))
    _, rec = rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    assert audit["count"]() == 1 and rec["exit_code"] == 0


def test_two_concurrent_callers_execute_once(audit: dict) -> None:
    slow = [*BUMP[:2], BUMP[2] + "; import time; time.sleep(1.5)"]
    cmd = [
        sys.executable,
        str(SCRIPTS / "run_tests.py"),
        "--run-dir",
        str(audit["run"]),
        "--clone",
        str(audit["clone"]),
        "--ref",
        "pr/2",
        "--",
        *slow,
    ]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    procs = [subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate()[0] for p in procs]
    assert [p.returncode for p in procs] == [0, 0]
    assert audit["count"]() == 1
    assert outs[0].splitlines()[0] == outs[1].splitlines()[0]  # the same record path


def test_merged_ref_is_the_merge_tree_of_the_heads(audit: dict) -> None:
    _, rec = rt.run_once(audit["run"], audit["clone"], "merged:1+2", BUMP)
    expected = git(audit["clone"], "merge-tree", "--write-tree", *audit["heads"].values())
    assert rec["tree_sha"] == expected.split()[0]
    assert rec["commits"] == [] and rec["merged_from"] == list(audit["heads"].values())
    tree_dir = audit["run"] / "work" / "trees" / rec["tree_sha"]
    assert (tree_dir / "src/a.py").read_text() == "A = 2\n"
    assert (tree_dir / "src/b.py").read_text() == "B = 2\n"


LS_FILES = [
    sys.executable,
    "-c",
    "import subprocess; print(subprocess.run(['git', 'ls-files'], check=True, "
    "capture_output=True, text=True).stdout)",
]


@pytest.mark.parametrize("ref", ["pr/1", "merged:1+2", "base:1"])
def test_git_ls_files_works_inside_the_tree(audit: dict, ref: str) -> None:
    # The tree is a git checkout, not an archive copy: a test that shells out to git sees
    # the tree's own files, as it does in CI.
    _, rec = rt.run_once(audit["run"], audit["clone"], ref, LS_FILES)
    assert rec["exit_code"] == 0 and rec["git_checkout"] is True
    listed = (audit["run"] / rec["log_path"]).read_text().split()
    assert listed == ["src/a.py", "src/b.py"]
    tree_dir = audit["run"] / "work" / "trees" / rec["tree_sha"]
    assert git(tree_dir, "rev-parse", "HEAD^{tree}") == rec["tree_sha"]
    assert git(tree_dir, "status", "--porcelain") == ""  # the stamp is excluded


def test_a_bare_tree_sha_is_checked_out_too(audit: dict) -> None:
    tree = git(audit["clone"], "rev-parse", f"{audit['heads'][2]}^{{tree}}")
    _, rec = rt.run_once(audit["run"], audit["clone"], tree, LS_FILES)
    assert rec["exit_code"] == 0 and rec["commits"] == []


def test_a_shallow_audited_clone_is_checked_out_too(audit: dict, tmp_path: Path) -> None:
    # git ignores `clone --shared` from a shallow repository and copies only its branches,
    # which would leave the PR heads out of the tree checkout.
    shallow = tmp_path / "shallow"
    git(tmp_path, "clone", "-q", "--depth", "1", f"file://{audit['clone']}", str(shallow))
    for n, head in audit["heads"].items():
        # Depth 2 keeps the shared base, which the merged tree needs as its merge base.
        git(shallow, "fetch", "-q", "--depth", "2", "origin", head)
        git(shallow, "update-ref", f"refs/remotes/origin/pr/{n}", head)
    assert (shallow / ".git" / "shallow").is_file()
    for ref in ("pr/1", "merged:1+2"):
        _, rec = rt.run_once(audit["run"], shallow, ref, LS_FILES)
        assert rec["exit_code"] == 0, (audit["run"] / rec["log_path"]).read_text()
        tree_dir = audit["run"] / "work" / "trees" / rec["tree_sha"]
        assert git(tree_dir, "rev-parse", "HEAD^{tree}") == rec["tree_sha"]
        assert git(tree_dir, "status", "--porcelain") == ""


def test_a_tree_that_cannot_be_checked_out_leaves_nothing_behind(audit: dict) -> None:
    mt = rt.scratch_clone(audit["run"], audit["clone"])
    with pytest.raises(SystemExit, match="checkout"):
        rt.extract(audit["run"], mt, "a" * 40, "b" * 40)
    assert [p.name for p in (audit["run"] / "work" / "trees").iterdir()] == []


def test_slots_come_from_the_environment_or_the_cpu_count(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_PR_AUDIT_TEST_SLOTS", raising=False)
    assert rt.slots() == (os.cpu_count() or 1)
    monkeypatch.setenv("L9_PR_AUDIT_TEST_SLOTS", "3")
    assert rt.slots() == 3
    monkeypatch.setenv("L9_PR_AUDIT_TEST_SLOTS", "0")
    assert rt.slots() == 1
    monkeypatch.setenv("L9_PR_AUDIT_TEST_SLOTS", "many")
    with pytest.raises(SystemExit, match="not an integer"):
        rt.slots()


def test_one_slot_never_runs_two_commands_at_once(
    audit: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setenv("L9_PR_AUDIT_TEST_SLOTS", "1")
    spans = tmp_path / "spans"
    spans.mkdir()
    # Different trees, so only the slot (not the per-pair lock) can keep them apart.
    stamp = [
        sys.executable,
        "-c",
        "import os,pathlib,time; d=pathlib.Path(os.environ['SPANS']); a=time.time(); "
        "time.sleep(0.8); (d/str(os.getpid())).write_text(f'{a} {time.time()}')",
    ]
    monkeypatch.setenv("SPANS", str(spans))
    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(
            pool.map(
                lambda ref: rt.run_once(audit["run"], audit["clone"], ref, stamp)[1],
                ["pr/1", "pr/2"],
            )
        )
    assert [r["exit_code"] for r in records] == [0, 0]
    (a0, a1), (b0, b1) = sorted(tuple(map(float, f.read_text().split())) for f in spans.iterdir())
    assert a1 <= b0, "two commands overlapped under one slot"
    assert not any((audit["run"] / "work" / "slots").iterdir())  # every slot was released


def test_a_cached_record_takes_no_slot(audit: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_PR_AUDIT_TEST_SLOTS", "1")
    rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    held = rt.Lock(audit["run"] / "work" / "slots" / "0.lock")
    assert held.try_acquire()  # the only slot is busy
    try:
        _, rec = rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    finally:
        held.__exit__()
    assert rec["result"] == "PASS" and audit["count"]() == 1


def test_the_run_writes_no_object_into_the_audited_clone(audit: dict) -> None:
    before = git(audit["clone"], "count-objects", "-v")
    rt.run_once(audit["run"], audit["clone"], "merged:1+2", BUMP)
    rt.run_once(audit["run"], audit["clone"], "base:1", BUMP)
    assert git(audit["clone"], "count-objects", "-v") == before


def test_pytest_summary_counts_are_parsed() -> None:
    text = "....\n=========== 3 failed, 41 passed, 2 errors in 1.2s ===========\n"
    assert rt.parse_counts(text) == {"passed": 41, "failed": 3, "errors": 2}
    assert rt.parse_counts("no summary") == {"passed": None, "failed": None, "errors": None}


def test_record_matches_its_schema(audit: dict) -> None:
    from jsonschema import Draft202012Validator

    schema = json.loads((SCRIPTS.parent / "schemas" / "test-run.schema.json").read_text())
    _, rec = rt.run_once(audit["run"], audit["clone"], "merged:1+2", BUMP)
    Draft202012Validator(schema).validate(rec)
    _, rec = rt.run_once(audit["run"], audit["clone"], "pr/1", BUMP)
    Draft202012Validator(schema).validate(rec)


# --- binding into the assembled audit (pipeline fixture: lane "all", PRs 1 and 2) ---


def cite_record(run_dir: Path, *, result: str = "PASS", commits: list[str] | None = None) -> str:
    """Write a run_tests.py record for PR 1's head and cite it from PR 1's validation run."""
    tree = "d" * 40
    key = "e" * 32
    rel = f"runs/tests/{tree}/{key}.json"
    record = {
        "schema": rt.SCHEMA,
        "ref": "pr/1",
        "tree_sha": tree,
        "commits": commits if commits is not None else [pipeline.HEAD[1]],
        "merged_from": [],
        "argv": ["pytest", "-q"],
        "command": "pytest -q",
        "env": {},
        "exit_code": 0 if result == "PASS" else 1,
        "result": result,
        "passed": 7,
        "failed": 0 if result == "PASS" else 1,
        "errors": None,
        "duration_s": 1.0,
        "started_at": "2026-12-18T16:00:00+00:00",
        "log_path": f"runs/tests/{tree}/{key}.log",
    }
    (run_dir / rel).parent.mkdir(parents=True, exist_ok=True)
    (run_dir / rel).write_text(json.dumps(record))
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    lane["prs"][0]["validation_runs"][0]["test_run"] = rel
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    return rel


def val_evidence(audit_doc: dict) -> dict:
    return next(e for e in audit_doc["shared_evidence_index"] if e["evidence_id"] == "E-VAL-1-1")


def test_cited_matching_record_is_executed_evidence(run_dir: Path) -> None:
    rel = cite_record(run_dir)
    ev = val_evidence(pipeline.assembled(run_dir))
    assert ev["fact_proven"].startswith(f"executed ({rel}): PASS")
    assert ev["validation_result"] == "PASS"


def test_uncited_run_stays_lane_reported(run_dir: Path) -> None:
    ev = val_evidence(pipeline.assembled(run_dir))
    assert ev["fact_proven"].startswith("lane-reported: ")


def test_record_with_another_result_is_refused(run_dir: Path) -> None:
    cite_record(run_dir, result="FAIL")
    assert "claims PASS" in pipeline.refused(run_dir)


def test_record_of_another_commit_is_refused(run_dir: Path) -> None:
    cite_record(run_dir, commits=["f" * 40])
    assert "is not a commit of" in pipeline.refused(run_dir)


def test_absent_record_is_refused(run_dir: Path) -> None:
    rel = cite_record(run_dir)
    (run_dir / rel).unlink()
    assert "does not exist" in pipeline.refused(run_dir)


def test_record_edited_after_verify_makes_the_receipt_stale(run_dir: Path) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_runtests", SCRIPTS / "run_audit.py")
    rel = cite_record(run_dir)
    receipt = run_dir / "runs" / "verification" / "receipt.json"
    doc = json.loads(receipt.read_text())
    pipeline.seal_fixture_receipt(run_dir)
    doc = json.loads(receipt.read_text())
    doc["test_runs"] = {rel: hashlib.sha256((run_dir / rel).read_bytes()).hexdigest()}
    receipt.write_text(json.dumps(doc))
    assert run_audit.receipt_is_current(run_dir) is None
    record = json.loads((run_dir / rel).read_text())
    record["passed"] = 99
    (run_dir / rel).write_text(json.dumps(record))
    assert "changed" in (run_audit.receipt_is_current(run_dir) or "")


# --- one lane per PR and cross-verification ---


def test_a_stack_of_two_is_two_lanes_that_verify_each_other(tmp_path: Path) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_lanes", SCRIPTS / "run_audit.py")
    frozen = {
        "prs": [
            {"pr": 1, "author": "dev", "stacked_on": None, "overlaps_with": []},
            {
                "pr": 2,
                "author": "dev",
                "stacked_on": 1,
                "overlaps_with": [],
                "stacked_under_external": [3],
            },
        ]
    }
    lanes = run_audit.lane_plan(frozen)
    assert lanes == [
        {"lane": "pr-1", "prs": [1], "merged_with": [2], "stack_group": [1, 2, 3]},
        {"lane": "pr-2", "prs": [2], "merged_with": [1, 3], "stack_group": [1, 2, 3]},
    ]
    selection = {
        1: {"files": ["tests/t1.py"], "dirs": ["tests"]},
        2: {"files": ["tests/t2.py"], "dirs": ["tests"]},
    }
    trees = run_audit.tree_plan(lanes, selection, "quick")
    merged = {
        e["ref"]: e["argv"][-2:] for e in trees["1"] + trees["2"] if e["ref"].startswith("merged")
    }
    # Both lanes ask for the one merged tree of the group (external PR 3 included) with the
    # same command: one run_tests.py execution.
    assert merged == {"merged:1+2+3": ["tests/t1.py", "tests/t2.py"]}
    for n in ("1", "2"):
        assert [e["ref"] for e in trees[n]] == [f"pr/{n}", f"base:{n}", "merged:1+2+3"]


def _stack_of_three(run_audit) -> tuple[list[dict], dict[int, dict]]:  # noqa: ANN001
    frozen = {
        "prs": [
            {"pr": 1, "author": "dev", "stacked_on": None, "overlaps_with": []},
            {"pr": 2, "author": "dev", "stacked_on": 1, "overlaps_with": []},
            {"pr": 3, "author": "dev", "stacked_on": 2, "overlaps_with": []},
            {"pr": 9, "author": "dev", "stacked_on": None, "overlaps_with": []},
        ]
    }
    selection = {n: {"files": [f"tests/t{n}.py"], "dirs": ["tests"]} for n in (1, 2, 3, 9)}
    return run_audit.lane_plan(frozen), selection


def test_a_stack_of_three_plans_one_merged_tree_shared_by_every_lane() -> None:
    run_audit = _load("run_audit", "_l9_run_audit_group", SCRIPTS / "run_audit.py")
    lanes, selection = _stack_of_three(run_audit)
    by = {lane["lane"]: lane for lane in lanes}
    assert [by[f"pr-{n}"]["stack_group"] for n in (1, 2, 3)] == [[1, 2, 3]] * 3
    assert by["pr-9"]["stack_group"] == [] and by["pr-1"]["merged_with"] == [2]
    trees = run_audit.tree_plan(lanes, selection, "quick")
    merged = [e for n in ("1", "2", "3", "9") for e in trees[n] if e["ref"].startswith("merged")]
    assert len(merged) == 3 and all(e == merged[0] for e in merged)
    assert merged[0]["ref"] == "merged:1+2+3" and merged[0]["warm"] is True
    assert merged[0]["argv"][-3:] == ["tests/t1.py", "tests/t2.py", "tests/t3.py"]
    # One warm job for the whole stack, not one per pair.
    jobs = {(e["ref"], tuple(e["argv"])) for es in trees.values() for e in es if e["warm"]}
    assert sum(ref.startswith("merged") for ref, _ in jobs) == 1


def test_a_group_that_does_not_merge_falls_back_to_pairwise_trees() -> None:
    run_audit = _load("run_audit", "_l9_run_audit_fallback", SCRIPTS / "run_audit.py")
    lanes, selection = _stack_of_three(run_audit)
    trees = run_audit.tree_plan(lanes, selection, "quick", {"merged:1+2+3": [[2, 3]]})
    by_ref = {n: {e["ref"]: e for e in trees[n] if e["ref"].startswith("merged")} for n in "123"}
    for n in "123":
        group = by_ref[n]["merged:1+2+3"]
        assert group["warm"] is False
        assert group["merge_conflict"] == {"conflicting_pairs": [[2, 3]]}
    assert set(by_ref["1"]) == {"merged:1+2+3", "merged:1+2"}
    assert set(by_ref["2"]) == {"merged:1+2+3", "merged:1+2", "merged:2+3"}
    assert set(by_ref["3"]) == {"merged:1+2+3", "merged:2+3"}
    clean, conflicted = by_ref["2"]["merged:1+2"], by_ref["2"]["merged:2+3"]
    assert clean["warm"] is True and "merge_conflict" not in clean
    assert clean["argv"][-2:] == ["tests/t1.py", "tests/t2.py"]
    assert conflicted["warm"] is False and conflicted["merge_conflict"]


def test_group_conflicts_are_read_from_the_scratch_clone(audit: dict) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_conflicts", SCRIPTS / "run_audit.py")
    clone, run = audit["clone"], audit["run"]
    lanes = [
        {"lane": "pr-1", "prs": [1], "merged_with": [2], "stack_group": [1, 2, 3]},
        {"lane": "pr-2", "prs": [2], "merged_with": [1, 3], "stack_group": [1, 2, 3]},
        {"lane": "pr-3", "prs": [3], "merged_with": [2], "stack_group": [1, 2, 3]},
    ]
    # PR 3 edits the line PR 2 edits, from the same base: the pair conflicts.
    git(clone, "checkout", "-q", "-b", "three", audit["base"])
    head3 = commit(clone, {"src/b.py": "B = 3\n"}, "pr3")
    git(clone, "update-ref", "refs/remotes/origin/pr/3", head3)
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    frozen["prs"].append({"pr": 3, "head_sha": head3})
    (run / "frozen-pr-set.json").write_text(json.dumps(frozen))
    before = git(clone, "count-objects", "-v")
    assert run_audit.group_conflicts(run, clone, lanes) == {"merged:1+2+3": [[2, 3]]}
    assert git(clone, "count-objects", "-v") == before
    # A group that merges is not listed.
    pair = [{**lane, "stack_group": [1, 2]} for lane in lanes[:1]]
    assert run_audit.group_conflicts(run, clone, pair) == {}


def test_warm_runs_the_stack_tree_once_and_skips_a_conflicted_one(
    audit: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_warm", SCRIPTS / "run_audit.py")
    shared = {"ref": "merged:1+2", "argv": BUMP, "warm": True}
    trees = {
        "1": [shared, {"ref": "merged:1+2+7", "argv": BUMP, "warm": False, "merge_conflict": {}}],
        "2": [dict(shared)],
    }
    run_audit.warm(audit["run"], audit["clone"], trees)
    out = capsys.readouterr().out
    assert audit["count"]() == 1
    assert "warm merged:1+2: PASS" in out
    assert "warm merged:1+2+7: not run (does not merge cleanly" in out


# --- the audit does not repeat CI ---


def test_by_default_ci_owns_the_head_and_the_audit_does_not_rerun_it() -> None:
    run_audit = _load("run_audit", "_l9_run_audit_ci_default", SCRIPTS / "run_audit.py")
    base = ["prepare", "--repo", "o/n", "--clone", "c", "--run-dir", "r"]
    parser = run_audit.build_parser()
    assert parser.parse_args(base).head_tests == "ci"
    assert parser.parse_args([*base, "--head-tests", "run"]).head_tests == "run"
    lanes, selection = _stack_of_three(run_audit)
    trees = run_audit.tree_plan(lanes, selection, "quick", None, "ci")
    heads = [e for es in trees.values() for e in es if e["ref"].startswith("pr/")]
    assert heads and all(e["warm"] is False and e["ci_owned"] is True for e in heads)
    # The opt-out, for a repository with no CI on the head, warms them as before.
    ran = run_audit.tree_plan(lanes, selection, "quick", None, "run")
    heads = [e for es in ran.values() for e in es if e["ref"].startswith("pr/")]
    assert all(e["warm"] is True and "ci_owned" not in e for e in heads)


def test_a_merged_tree_equal_to_a_head_is_ci_owned_and_not_warmed(audit: dict) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_ci_built", SCRIPTS / "run_audit.py")
    clone, run = audit["clone"], audit["run"]
    # PR 3 is stacked linearly on PR 1: merging them gives PR 3's own head, which CI tested.
    git(clone, "checkout", "-q", "-b", "three", audit["heads"][1])
    head3 = commit(clone, {"src/c.py": "C = 1\n"}, "pr3")
    git(clone, "update-ref", "refs/remotes/origin/pr/3", head3)
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    frozen["prs"].append({"pr": 3, "head_sha": head3})
    (run / "frozen-pr-set.json").write_text(json.dumps(frozen))
    trees = {
        "1": [
            {"ref": "merged:1+3", "argv": BUMP, "warm": True},
            {"ref": "merged:1+2", "argv": BUMP, "warm": True},
        ]
    }
    run_audit.mark_ci_built(run, clone, trees)
    linear, diverged = trees["1"]
    assert linear == {
        "ref": "merged:1+3",
        "argv": BUMP,
        "warm": False,
        "ci_owned": True,
        "same_tree_as_pr": 3,
    }
    # PRs 1 and 2 are siblings: no head has their merged tree, so it is the audit's to test.
    assert diverged == {"ref": "merged:1+2", "argv": BUMP, "warm": True}
    run_audit.warm(run, clone, trees)
    assert audit["count"]() == 1


def test_a_ci_owned_head_needs_no_run_and_reports_no_gap(run_dir: Path) -> None:
    # head_tests ci: no head selection to cover, so a lane with no run on the head is accepted
    # and the audit claims no "selected tests only" gap: the head's tests are CI's.
    plan = {
        "profile": "quick",
        "head_tests": "ci",
        "test_selection": {"1": {"files": ["tests/test_missing.py"], "dirs": []}},
    }
    (run_dir / "lanes.plan.json").write_text(json.dumps(plan))
    audit_doc = pipeline.assembled(run_dir)
    assert not [u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == "U-PROFILE-QUICK"]
    # The same plan with the audit running head tests refuses the uncovered selection.
    (run_dir / "lanes.plan.json").write_text(json.dumps({**plan, "head_tests": "run"}))
    cite_record(run_dir)
    assert "never narrow" in pipeline.refused(run_dir)


def test_the_profile_default_is_quick() -> None:
    run_audit = _load("run_audit", "_l9_run_audit_profile", SCRIPTS / "run_audit.py")
    base = ["prepare", "--repo", "o/n", "--clone", "c", "--run-dir", "r"]
    parser = run_audit.build_parser()
    assert parser.parse_args(base).profile == "quick"
    assert parser.parse_args([*base, "--profile", "deep"]).profile == "deep"


def test_verification_plan_assigns_each_finding_to_the_partner_lane(tmp_path: Path) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_vplan", SCRIPTS / "run_audit.py")
    run = tmp_path
    (run / "lanes").mkdir()
    (run / "frozen-pr-set.json").write_text(
        json.dumps({"prs": [{"pr": 1, "head_sha": "1" * 40}, {"pr": 2, "head_sha": "2" * 40}]})
    )
    (run / "judgment.json").write_text("{}")
    for n in (1, 2):
        (run / "lanes" / f"pr-{n}.json").write_text(
            json.dumps({"lane": f"pr-{n}", "prs": [{"pr": n}], "findings": [{"id": f"F-{n}"}]})
        )
    run_audit.required_verifications = lambda _run: {"F-1": [1], "F-2": [2], "F-12": [1, 2]}
    doc = run_audit.write_verification_plan(run)
    by = {f["finding_id"]: f["verifier_lane"] for f in doc["findings"]}
    assert by == {"F-1": "pr-2", "F-2": "pr-1", "F-12": None}


# --- quick profile selection ---


def test_selection_takes_changed_tests_importers_and_the_skill_test_dir(tmp_path: Path) -> None:
    run_audit = _load("run_audit", "_l9_run_audit_select", SCRIPTS / "run_audit.py")
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    head = commit(
        repo,
        {
            "ops/lib/widget.py": "X = 1\n",
            "tests/ops/test_widget.py": "from ops.lib.widget import X\n",
            "tests/ops/test_other.py": "import json\n",
            "tests/ops/test_changed.py": "def test_x(): pass\n",
            "skills/l9-foo/scripts/run.py": "Y = 1\n",
            "tests/skills/l9_foo/test_run.py": "def test_y(): pass\n",
        },
        "head",
    )
    sel = run_audit.select_tests(
        repo,
        head,
        ["ops/lib/widget.py", "tests/ops/test_changed.py", "skills/l9-foo/scripts/run.py"],
    )
    assert sel["files"] == [
        "tests/ops/test_changed.py",
        "tests/ops/test_widget.py",
        "tests/skills/l9_foo/test_run.py",
    ]
    assert sel["dirs"] == ["tests/ops", "tests/skills/l9_foo"]


def test_quick_lane_that_narrows_the_selection_is_refused(run_dir: Path) -> None:
    rel = cite_record(run_dir)
    plan = {
        "profile": "quick",
        "test_selection": {
            "1": {"files": ["tests/test_a.py", "tests/test_missing.py"], "dirs": []}
        },
    }
    (run_dir / "lanes.plan.json").write_text(json.dumps(plan))
    record = json.loads((run_dir / rel).read_text())
    record["argv"] = ["pytest", "-q", "tests/test_a.py"]
    record["command"] = "pytest -q tests/test_a.py"
    (run_dir / rel).write_text(json.dumps(record))
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    lane["prs"][0]["validation_runs"][0]["command"] = record["command"]
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    out = pipeline.refused(run_dir)
    assert "never narrow" in out and "tests/test_missing.py" in out
    # Widening to the directory covers it.
    record["argv"] = ["pytest", "-q", "tests"]
    record["command"] = "pytest -q tests"
    (run_dir / rel).write_text(json.dumps(record))
    lane["prs"][0]["validation_runs"][0]["command"] = record["command"]
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    audit_doc = pipeline.assembled(run_dir)
    quick = next(u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == "U-PROFILE-QUICK")
    assert quick["blocks_readiness"] is False and "selected tests only" in quick["description"]

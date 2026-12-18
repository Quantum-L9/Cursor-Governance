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
        {"lane": "pr-1", "prs": [1], "merged_with": [2]},
        {"lane": "pr-2", "prs": [2], "merged_with": [1, 3]},
    ]
    selection = {
        1: {"files": ["tests/t1.py"], "dirs": ["tests"]},
        2: {"files": ["tests/t2.py"], "dirs": ["tests"]},
    }
    trees = run_audit.tree_plan(lanes, selection, "quick")
    merged = {
        e["ref"]: e["argv"][-2:] for e in trees["1"] + trees["2"] if e["ref"].startswith("merged")
    }
    # Both lanes ask for the same merged tree with the same command: one run_tests.py execution.
    assert merged["merged:1+2"] == ["tests/t1.py", "tests/t2.py"]
    assert [e["argv"][-1] for e in trees["1"] if e["ref"] == "merged:1+2"] == ["tests/t2.py"]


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

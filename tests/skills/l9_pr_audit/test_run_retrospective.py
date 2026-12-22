"""Regressions from the 2026-12-22 audit of 14 cryptoxdog/IB-Odoo_19 pull requests.

That run found real defects and still reported every PR as UNKNOWN. Each test names what went
wrong there. The shared synthetic run and its helpers come from ``test_audit_remediation.py`` and
``test_run_tests.py``, loaded rather than copied; nothing here reaches the network.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest


def _load(name: str):  # noqa: ANN202 - the module object
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(f"_l9_retro_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


remediation = _load("test_audit_remediation")
runs = _load("test_run_tests")
pipeline = remediation.pipeline
run_dir = pipeline.run_dir
audit = runs.audit
SCRIPTS, HEAD = pipeline.SCRIPTS, pipeline.HEAD


def readiness(audit_doc: dict) -> dict[int, str]:
    return {v["pr_number"]: v["merge_readiness"] for v in audit_doc["per_pr_verdicts"]}


def census(run_dir: Path) -> dict:
    return json.loads((run_dir / "runs" / "verification" / "receipt.json").read_text())["census"]


def thread(n: int, comment: int) -> dict:
    return {
        "thread_id": f"RT-{n}-{comment}",
        "is_resolved": False,
        "outdated": False,
        "path": "src/a.py",
        "line": 1,
        "comment_ids": [comment],
    }


def fresh_snapshots(run_dir: Path, threads: dict[int, list[dict]]) -> Path:
    """What GitHub answers at close: the frozen snapshots plus threads opened since."""
    fresh = run_dir / "fresh" / "snapshots"
    fresh.mkdir(parents=True)
    for n in (1, 2):
        snap = json.loads((run_dir / "snapshots" / f"pr-{n}.json").read_text())
        snap["review_threads"] += threads.get(n, [])
        (fresh / f"pr-{n}.json").write_text(json.dumps(snap))
    return fresh


def receipt_of(run_dir: Path, lane: str, comment: int, state: str = "POSTED") -> None:
    out = run_dir / "runs" / "threads"
    out.mkdir(parents=True, exist_ok=True)
    rows = [{"finding_id": "F-1-1", "pr": 1, "p": "P2", "state": state, "comment_id": comment}]
    (out / f"{lane}.posted.json").write_text(json.dumps({"results": rows}))


# ---- the audit's own finding threads must not void its verification


@pytest.mark.parametrize("state", ["POSTED", "RECURRENCE_POSTED", "ALREADY_OPEN"])
def test_a_pr_with_a_posted_finding_can_still_be_ready(run_dir: Path, state: str) -> None:
    # A second post-lane rewrites the receipt as ALREADY_OPEN; the thread is still this run's.
    receipt_of(run_dir, "all", 501, state)
    audit_doc = remediation.produced(
        run_dir, snapshots=fresh_snapshots(run_dir, {1: [thread(1, 501)]})
    )
    assert census(run_dir)["1"] == "REBUILT_IDENTICAL"
    assert readiness(audit_doc)[1] == "READY"


def test_a_thread_someone_else_opened_since_the_freeze_is_still_a_difference(run_dir: Path) -> None:
    receipt_of(run_dir, "all", 501)
    fresh = fresh_snapshots(run_dir, {1: [thread(1, 501), thread(1, 777)]})
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir) == {"1": "DIFFERS", "2": "REBUILT_IDENTICAL"}
    assert readiness(audit_doc)[1] == "UNKNOWN"
    assert remediation.uncovered(run_dir)["census"] == {"1": "DIFFERS"}


# ---- a PR merged while the audit runs must not void the others


def settle(fresh: Path, n: int, head: str) -> None:
    (fresh / f"pr-{n}.json").unlink()  # GitHub no longer lists it as open
    row = {"pr": n, "state": "closed", "merged": True, "head_sha": head}
    (fresh.parent / "settled.json").write_text(json.dumps([row]))


def test_a_pr_merged_at_the_audited_head_keeps_its_verdict(run_dir: Path) -> None:
    fresh = fresh_snapshots(run_dir, {})
    settle(fresh, 1, HEAD[1])
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir) == {"1": "SETTLED", "2": "REBUILT_IDENTICAL"}
    assert readiness(audit_doc)[1] == "READY"
    assert remediation.receipt_unknown(audit_doc) is None


def test_a_pr_merged_at_another_head_withholds_only_itself(run_dir: Path) -> None:
    fresh = fresh_snapshots(run_dir, {})
    settle(fresh, 2, "9" * 40)
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir)["2"] == "SETTLED_MOVED"
    assert readiness(audit_doc)[1] == "READY"
    unknown = next(u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == "U-SETTLED-2")
    assert "merged during the audit at 999999999999" in unknown["description"]
    # Nothing is left to re-audit, so it is reported without blocking the run's convergence.
    assert unknown["affected_prs"] == [2] and unknown["blocks_convergence"] is False
    assert remediation.receipt_unknown(audit_doc) is None


def collector(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *flags: str):  # noqa: ANN202
    """collect_snapshot.main over a fake GitHub where #1 is open and #2 was merged."""
    collect = pipeline.load_script("collect_snapshot")
    ref = {"ref": "f", "sha": "1" * 40}
    open_pr = {"number": 1, "head": ref, "base": {"ref": "main", "sha": "0" * 40}, "body": ""}
    replies = {
        "repos/o/r/pulls?state=open&per_page=100": [open_pr],
        "repos/o/r": {"default_branch": "main"},
        "repos/o/r/pulls/2": {
            "state": "closed",
            "merged_at": "2026-12-22T21:45:00Z",
            "head": {"sha": "2" * 40},
        },
    }
    monkeypatch.setattr(collect, "gh", lambda path: replies[path])
    done = subprocess.CompletedProcess([], 0, stdout=b"", stderr=b"")
    monkeypatch.setattr(collect, "git", lambda *_a: done)
    monkeypatch.setattr(
        collect,
        "snapshot",
        lambda _r, _c, pr: {
            "head_sha": pr["head"]["sha"],
            "base_ref": "main",
            "files": [],
            "intent": {"linked_issues": []},
            "ci_failures": [],
            "review_threads": [],
            "approvals": [],
        },
    )
    argv = ["collect", "--repo", "o/r", "--clone", str(tmp_path), "--out", str(tmp_path / "out")]
    monkeypatch.setattr(sys, "argv", [*argv, "--pr", "1", "--pr", "2", *flags])
    return collect


def test_prepare_still_refuses_a_closed_pr(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert collector(monkeypatch, tmp_path).main() == 2


def test_verify_collects_the_open_prs_and_records_the_settled_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert collector(monkeypatch, tmp_path, "--allow-settled").main() == 0
    settled = json.loads((tmp_path / "out" / "settled.json").read_text())
    assert settled == [{"pr": 2, "state": "closed", "merged": True, "head_sha": "2" * 40}]
    assert [p.name for p in (tmp_path / "out" / "snapshots").iterdir()] == ["pr-1.json"]


def test_verify_defaults_to_the_clone_prepare_recorded(tmp_path: Path) -> None:
    run_audit = pipeline.load_script("run_audit")
    (tmp_path / "lanes.plan.json").write_text(json.dumps({"clone": "/audited/clone"}))
    seen: list[str] = []
    run_audit.step = lambda _label, *cmd, **_kw: seen.extend(map(str, cmd))
    args = argparse.Namespace(fresh_snapshots=None, clone=None)
    run_audit._fresh_snapshots(args, tmp_path, {"repository": "o/r", "prs": [{"pr": 1}]}, tmp_path)
    assert seen[seen.index("--clone") + 1] == "/audited/clone"
    assert "--allow-settled" in seen


# ---- READY and the bundle validator agree about open review threads


def test_an_open_thread_withholds_ready_instead_of_crashing_finalize(run_dir: Path) -> None:
    # No ruleset asks for resolved threads here, yet the validator refuses READY beside one.
    path = run_dir / "snapshots" / "pr-1.json"
    snap = json.loads(path.read_text())
    snap["review_threads"] = [thread(1, 42)]
    path.write_text(json.dumps(snap))
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    lane["prs"][0]["review_threads"] = [
        {"thread_id": "RT-1-42", "semantic_disposition": "OBSOLETE", "evidence": "read on head"}
    ]
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    audit_doc = pipeline.assembled(run_dir)
    assert readiness(audit_doc)[1] == "UNKNOWN"
    why = next(u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == "U-READY-1")
    assert "no unresolved review thread at the freeze (1 open)" in why["description"]


# ---- public threads carry no path of the auditing machine, and no dead link


@pytest.mark.parametrize("field", ["observed", "closure_condition", "locator", "fact", "procedure"])
def test_a_local_path_in_public_text_is_refused_and_named(run_dir: Path, field: str) -> None:
    script = run_dir / "scratch" / "probe.py"
    script.parent.mkdir()
    script.write_text("")
    text = f"ran {script} on the head"
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    f = lane["findings"][0]
    if field == "procedure":
        f["closing_validation"]["procedure"] = text
    elif field in ("locator", "fact"):
        f["evidence"][0][field] = text
    else:
        f[field] = text
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    refusal = pipeline.refused(run_dir)
    assert str(script) in refusal and "F-2-1" in refusal and field in refusal


def test_a_path_the_audited_files_name_or_that_does_not_exist_is_the_subject(
    tmp_path: Path,
) -> None:
    ft = runs._load("finding_threads", "_l9_retro_ft", SCRIPTS / "finding_threads.py")
    here = tmp_path / "state.json"
    here.write_text("{}")
    roots = [Path("/tmp"), tmp_path]
    assert ft.local_paths(f"reads {here}.", roots) == [str(here)]
    assert ft.local_paths(f"reads {here}", roots, audited=f'open("{here}")') == []
    assert ft.local_paths("writes /tmp/l9-no-such-file-here and /etc/passwd", roots) == []
    assert ft.local_paths("https://github.com/o/r/blob/x/tmp/a.py and $HOME/tmp", roots) == []


def test_a_test_record_is_named_not_linked() -> None:
    ft = runs._load("finding_threads", "_l9_retro_ft2", SCRIPTS / "finding_threads.py")
    record = f"runs/tests/{'a' * 40}/{'b' * 32}.json"
    for locator in (record, f"/tmp/x/run/{record}", f"RUN/{record}"):
        assert ft._link("o/r", "c" * 40, locator) == "`audit test record aaaaaaaa/bbbbbbbb`"
    assert ft._link("o/r", "c" * 40, "src/a.py:3").startswith("[`src/a.py:3`](https://github.com/")


# ---- two lanes reporting one defect post one thread


def two_lanes(run_dir: Path, locator: str) -> None:
    """Lane ``all`` posted F-2-1; lane ``twin`` has F-1-1 citing LOCATOR."""
    twin = json.loads((run_dir / "lanes" / "all.json").read_text())
    twin["lane"] = "twin"
    twin["findings"][0].update(id="F-1-1", merge_blocking=False)
    twin["findings"][0]["evidence"][0]["locator"] = locator
    (run_dir / "lanes" / "twin.json").write_text(json.dumps(twin))
    out = run_dir / "runs" / "threads"
    out.mkdir(parents=True)
    rows = [{"finding_id": "F-2-1", "pr": 2, "state": "POSTED", "comment_id": 9}]
    (out / "all.posted.json").write_text(json.dumps({"results": rows}))


def post_lane(run_dir: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    args = ["post-lane", "--run-dir", run_dir, "--lane", "twin", "--no-post", *extra]
    return pipeline.run(SCRIPTS / "run_audit.py", *args)


def test_a_finding_on_a_line_another_lane_posted_is_held(run_dir: Path) -> None:
    two_lanes(run_dir, f"src/b.py:1@{HEAD[2]}")
    held = post_lane(run_dir)
    assert held.returncode == 5, held.stdout + held.stderr
    assert "F-1-1 and F-2-1 (lane all) both cite src/b.py:1" in held.stdout
    assert not (run_dir / "runs" / "threads" / "twin.plan.json").exists()
    assert post_lane(run_dir, "--distinct", "F-1-1").returncode == 0


def test_sharing_only_the_file_holds_nothing(run_dir: Path) -> None:
    two_lanes(run_dir, f"src/b.py:2@{HEAD[2]}")
    done = post_lane(run_dir)
    assert done.returncode == 0, done.stdout + done.stderr


# ---- "the bot missed it" needs a bot review that ran


@pytest.mark.parametrize(
    ("ran", "want"), [(False, "NOT_APPLICABLE"), (True, "MISSED"), (None, "MISSED")]
)
def test_a_skipped_bot_review_missed_nothing(run_dir: Path, ran: bool | None, want: str) -> None:
    path = run_dir / "snapshots" / "pr-2.json"
    snap = json.loads(path.read_text())
    if ran is not None:  # None: a snapshot collected before the field existed
        snap["bot_review_ran"] = ran
    path.write_text(json.dumps(snap))
    audit_doc = pipeline.assembled(run_dir)
    finding = next(f for f in audit_doc["findings"] if f["finding_id"] == "F-2-1")
    assert finding["detection"]["bot_review"] == want
    missed = 1 if want == "MISSED" else 0
    summary = audit_doc["executive_verdict"]["summary"]
    assert f"a bot review ran and missed {missed}, none ran for the other {1 - missed}" in summary


@pytest.mark.parametrize(
    ("check", "review", "ran"),
    [
        (("CodeRabbit", "skipped"), None, False),
        (("CodeRabbit", "neutral"), None, False),  # rate-limited
        (("CodeRabbit", "success"), None, True),
        (("Static Analysis", "success"), None, False),
        (("CodeRabbit", "skipped"), "Bot", True),
        (("Static Analysis", "success"), "User", False),
    ],
)
def test_whether_a_bot_review_ran(check: tuple[str, str], review: str | None, ran: bool) -> None:
    collect = pipeline.load_script("collect_snapshot")
    reviews = [{"user": {"type": review}}] if review else []
    assert collect.bot_review_ran([{"name": check[0], "conclusion": check[1]}], reviews) is ran


# ---- a merged tree is cited by its tree sha


def test_a_merged_tree_run_is_cited_by_its_tree_sha(run_dir: Path) -> None:
    rel = runs.cite_record(run_dir, commits=[])  # as a merged tree is recorded
    refusal = pipeline.refused(run_dir)
    tree = json.loads((run_dir / rel).read_text())["tree_sha"]
    assert f"cite its tree_sha {tree}" in refusal
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    lane["prs"][0]["validation_runs"][0]["tested_revision"] = tree
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))
    pipeline.assembled(run_dir)


# ---- test runs: compiled once, and never CI's work again


def test_bytecode_is_reused_and_stays_out_of_the_tree(
    audit: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")  # a governed session exports it
    argv = [sys.executable, "-c", "import sys; sys.path.insert(0, 'src'); import a"]
    _, rec = runs.rt.run_once(audit["run"], audit["clone"], "pr/1", argv)
    assert rec["result"] == "PASS"
    work = audit["run"] / "work"
    assert list((work / "pycache").rglob("a.*.pyc"))
    assert not list((work / "trees").rglob("__pycache__"))


def test_the_planned_run_of_a_tree_ci_built_is_refused_unless_fresh(audit: dict) -> None:
    argv = [sys.executable, "-c", "pass"]
    entry = {"ref": "pr/1", "argv": argv, "ci_owned": True}
    (audit["run"] / "lanes.plan.json").write_text(json.dumps({"trees": {"1": [entry]}}))

    def cli(*flags: str, command: list[str] = argv) -> subprocess.CompletedProcess[str]:
        base = ["--run-dir", str(audit["run"]), "--clone", str(audit["clone"]), "--ref", "pr/1"]
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "run_tests.py"), *base, *flags, "--", *command],
            capture_output=True,
            text=True,
        )

    refused = cli()
    assert refused.returncode == 2 and "CI already ran this selection" in refused.stderr
    assert cli("--fresh").returncode == 0
    assert cli(command=[*argv, "a probe CI never ran"]).returncode == 0

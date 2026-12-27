"""Regressions from the 2026-12-22 audit of 14 cryptoxdog/IB-Odoo_19 pull requests.

That run found real defects and still reported every PR as UNKNOWN. Each test names what went
wrong there. The shared synthetic run and its helpers come from ``test_audit_remediation.py`` and
``test_run_tests.py``, loaded rather than copied; nothing here reaches the network.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import itertools
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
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
    """Lane ``all`` reports F-1-1 on PR 1, and its receipt has STATE for COMMENT."""
    note_on_pr_1(run_dir)
    out = run_dir / "runs" / "threads"
    out.mkdir(parents=True, exist_ok=True)
    rows = [{"finding_id": "F-1-1", "pr": 1, "p": "P2", "state": state, "comment_id": comment}]
    (out / f"{lane}.posted.json").write_text(json.dumps({"results": rows}))


# ---- the audit's own finding threads must not void its verification


@pytest.mark.parametrize("state", ["POSTED", "RECURRENCE_POSTED"])
def test_a_pr_with_a_posted_finding_can_still_be_ready(run_dir: Path, state: str) -> None:
    receipt_of(run_dir, "all", 501, state)
    audit_doc = remediation.produced(
        run_dir, snapshots=fresh_snapshots(run_dir, {1: [thread(1, 501)]})
    )
    assert census(run_dir)["1"] == "REBUILT_IDENTICAL"
    assert readiness(audit_doc)[1] == "READY_WITH_NON_BLOCKING_NOTES"


def test_a_thread_someone_else_opened_since_the_freeze_is_still_a_difference(run_dir: Path) -> None:
    receipt_of(run_dir, "all", 501)
    fresh = fresh_snapshots(run_dir, {1: [thread(1, 501), thread(1, 777)]})
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir) == {"1": "DIFFERS", "2": "REBUILT_IDENTICAL"}
    assert readiness(audit_doc)[1] == "UNKNOWN"
    assert remediation.uncovered(run_dir)["census"] == {"1": "DIFFERS"}


def test_an_open_thread_this_run_did_not_create_is_a_difference(run_dir: Path) -> None:
    # Another audit's F-1-1, or a copied marker: found open, so nothing was posted (F-2316-2).
    receipt_of(run_dir, "all", 501, "ALREADY_OPEN")
    fresh = fresh_snapshots(run_dir, {1: [thread(1, 501)]})
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir)["1"] == "DIFFERS"
    assert readiness(audit_doc)[1] == "UNKNOWN"


class GitHub:
    """The review threads of every PR, kept between posts as GitHub keeps them."""

    def __init__(self) -> None:
        self.rows: dict[int, list[dict]] = {1: [], 2: []}
        self.ids = itertools.count(900)  # PRs are posted concurrently

    def live_head(self, _repo: str, pr: int) -> str:
        return HEAD[pr]

    def threads(self, _repo: str, pr: int) -> list[dict]:
        return self.rows[pr]

    def post(self, _repo: str, pr: int, payload: dict) -> dict:
        made = next(self.ids)
        row = {"resolved": False, "comment_id": made, "url": "u", "bodies": [payload["body"]]}
        self.rows[pr].append(row)
        return {"id": made, "html_url": "u"}


@pytest.fixture()
def github(monkeypatch: pytest.MonkeyPatch) -> GitHub:
    """run_audit.py posting for real, to a GitHub that lives in this test."""
    monkeypatch.delenv("L9_PR_AUDIT_NO_POST", raising=False)
    fake = GitHub()
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.setattr(importlib.import_module("finding_threads"), "GhRestClient", lambda: fake)
    return fake


def post_for_real(run_dir: Path, lane: str = "all", *distinct: str) -> None:
    args = argparse.Namespace(
        run_dir=run_dir, lane=lane, clone=None, no_post=False, distinct=list(distinct)
    )
    pipeline.load_script("run_audit").post_lane(args)


def note_on_pr_1(run_dir: Path) -> None:
    """Give lane ``all`` a non-blocking F-1-1 on PR 1, beside its F-2-1 on PR 2."""
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    note = json.loads(json.dumps(lane["findings"][0]))
    note.update(id="F-1-1", prs=[1], merge_blocking=False, implementation_surfaces=["src/a.py"])
    note.pop("merge_blocking_basis")
    note["evidence"][0].update(
        locator=f"src/a.py:1@{HEAD[1]}",
        path="src/a.py",
        revision=HEAD[1],
        proves=["implementation_surface", "behavior_mismatch", "finding_origin"],
    )
    lane["findings"].append(note)
    path.write_text(json.dumps(lane))


def test_a_second_post_of_the_same_run_keeps_its_threads(run_dir: Path, github: GitHub) -> None:
    # The lane and the parent both run post-lane, and a resolved thread posts a recurrence: every
    # comment this run made stays its own, whatever the last post answered.
    note_on_pr_1(run_dir)
    post_for_real(run_dir)
    post_for_real(run_dir)
    github.rows[1][0]["resolved"] = True
    post_for_real(run_dir)
    assert [len(rows) for rows in github.rows.values()] == [2, 1]
    fresh = fresh_snapshots(
        run_dir, {n: [thread(n, r["comment_id"]) for r in rows] for n, rows in github.rows.items()}
    )
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir) == {"1": "REBUILT_IDENTICAL", "2": "REBUILT_IDENTICAL"}
    assert readiness(audit_doc)[1] == "READY_WITH_NON_BLOCKING_NOTES"


def fresh_threads(run_dir: Path, github: GitHub) -> Path:
    """The close's snapshots, holding every thread GitHub has, resolved ones marked so."""
    return fresh_snapshots(
        run_dir,
        {
            n: [{**thread(n, r["comment_id"]), "is_resolved": r["resolved"]} for r in rows]
            for n, rows in github.rows.items()
        },
    )


def edit_finding(run_dir: Path, fid: str, change: dict | None) -> None:
    """Update finding FID of lane ``all``, or drop it when CHANGE is None."""
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    if change is None:
        lane["findings"] = [f for f in lane["findings"] if f["id"] != fid]
    else:
        next(f for f in lane["findings"] if f["id"] == fid).update(change)
    path.write_text(json.dumps(lane))


@pytest.mark.parametrize("change", [None, {"prs": [2]}])
@pytest.mark.parametrize("repost", [True, False])
def test_the_open_thread_of_a_withdrawn_finding_withholds_ready(
    run_dir: Path, github: GitHub, repost: bool, change: dict | None
) -> None:
    # The run wrote the thread, but its audit no longer reports the finding on that PR.
    note_on_pr_1(run_dir)
    post_for_real(run_dir)
    edit_finding(run_dir, "F-1-1", change)
    if repost:
        post_for_real(run_dir)
    audit_doc = remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert census(run_dir)["1"] == "DIFFERS" and readiness(audit_doc)[1] == "UNKNOWN"


OTHER_DEFECT = {
    "title": "typo in a comment",
    "expected": "the comment is spelled right",
    "observed": "the comment says teh",
}


@pytest.mark.parametrize(
    ("change", "want"),
    [
        (OTHER_DEFECT, "DIFFERS"),  # the id now names another defect
        ({"severity": "Low", "finding_class": "CORRECTNESS"}, "REBUILT_IDENTICAL"),
        ({"title": "b() changed its signature.", "observed": "B(X)  breaks"}, "REBUILT_IDENTICAL"),
    ],
)
def test_a_reused_finding_id_does_not_stand_for_the_posted_finding(
    run_dir: Path, github: GitHub, change: dict, want: str
) -> None:
    note_on_pr_1(run_dir)
    edit_finding(
        run_dir, "F-1-1", {"merge_blocking": True, "merge_blocking_basis": "LAW forbids it"}
    )
    post_for_real(run_dir)
    edit_finding(run_dir, "F-1-1", {"merge_blocking": False, **change})
    post_for_real(run_dir)
    audit_doc = remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert census(run_dir)["1"] == want
    ready = "UNKNOWN" if want == "DIFFERS" else "READY_WITH_NON_BLOCKING_NOTES"
    assert readiness(audit_doc)[1] == ready


def test_a_replaced_finding_is_cleared_by_resolving_and_posting_again(
    run_dir: Path, github: GitHub
) -> None:
    note_on_pr_1(run_dir)
    post_for_real(run_dir)
    edit_finding(run_dir, "F-1-1", OTHER_DEFECT)
    github.rows[1][0]["resolved"] = True
    post_for_real(run_dir)
    assert OTHER_DEFECT["title"] in github.rows[1][1]["bodies"][0]
    remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert census(run_dir)["1"] == "REBUILT_IDENTICAL"


def test_a_receipt_written_before_identities_goes_by_the_id(run_dir: Path, github: GitHub) -> None:
    note_on_pr_1(run_dir)
    post_for_real(run_dir)
    path = run_dir / "runs" / "threads" / "all.posted.json"
    doc = json.loads(path.read_text())
    assert all(len(r.pop("identity")) == 3 for r in doc["results"])
    path.write_text(json.dumps(doc))
    edit_finding(run_dir, "F-1-1", OTHER_DEFECT)
    remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert census(run_dir)["1"] == "REBUILT_IDENTICAL"


# ``gh api`` over a GitHub kept in files, so separate processes share it. Every call takes a while.
GH = """#!{python}
import json, pathlib, re, sys, time, uuid
args, root = sys.argv[1:], pathlib.Path({root!r})
path = next(a for a in args if a.startswith("repos/"))
pr = int(re.search(r"pulls/(\\d+)", path)[1])
time.sleep(0.05)
if "POST" in args:
    made = {{"id": time.time_ns(), "html_url": "u", "body": json.load(sys.stdin)["body"]}}
    new = root / f"{{pr}}-{{made['id']}}-{{uuid.uuid4().hex}}"
    new.with_suffix(".part").write_text(json.dumps(made))
    new.with_suffix(".part").rename(new.with_suffix(".json"))
    print(json.dumps(made))
elif "/comments" in path or "/review_threads" in path:
    rows = [json.loads(p.read_text()) for p in sorted(root.glob(f"{{pr}}-*.json"))]
    threads = [{{"resolved": False, "comment_ids": [r["id"]]}} for r in rows]
    print(json.dumps(rows if "/comments" in path else threads))
else:
    print(json.dumps({{"head": {{"sha": {heads!r}[pr]}}}}))
"""


def test_two_processes_posting_one_lane_keep_every_comment(run_dir: Path, tmp_path: Path) -> None:
    # The lane and the parent both run post-lane for the same lane (semantic-lane.md, Close-out).
    note_on_pr_1(run_dir)
    path = run_dir / "lanes" / "all.json"
    lane = json.loads(path.read_text())
    note = next(f for f in lane["findings"] if f["id"] == "F-1-1")
    lane["findings"] += [{**note, "id": f"F-1-{k}"} for k in range(2, 7)]
    path.write_text(json.dumps(lane))
    made, bin_dir = tmp_path / "github", tmp_path / "bin"
    made.mkdir()
    bin_dir.mkdir()
    shim = bin_dir / "gh"
    shim.write_text(GH.format(python=sys.executable, root=str(made), heads=HEAD))
    shim.chmod(0o755)
    env = {k: v for k, v in pipeline.ENV.items() if k != "L9_PR_AUDIT_NO_POST"}
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    cmd = [sys.executable, str(SCRIPTS / "run_audit.py"), "post-lane", "--lane", "all"]
    both = [
        subprocess.Popen(
            [*cmd, "--run-dir", str(run_dir)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        for _ in range(2)
    ]
    out = [p.communicate(timeout=120)[0] for p in both]
    assert [p.returncode for p in both] == [0, 0], "\n".join(out)
    folder = run_dir / "runs" / "threads"
    rows = json.loads((folder / "all.posted.json").read_text())["results"]
    comments = [json.loads(p.read_text())["id"] for p in made.glob("*.json")]
    assert len(comments) == 7  # one thread per finding, not one per process
    assert {r["comment_id"] for r in rows if r["state"] == "POSTED"} == set(comments)
    assert not list(folder.glob("*.tmp*"))


def test_an_unreadable_receipt_is_named_with_what_to_do(run_dir: Path, github: GitHub) -> None:
    post_for_real(run_dir)
    path = run_dir / "runs" / "threads" / "all.posted.json"
    path.write_text(path.read_text() + "}")
    with pytest.raises(SystemExit) as stopped:
        post_for_real(run_dir)
    assert "runs/threads/all.posted.json" in str(stopped.value)
    assert "post-lane --lane all" in str(stopped.value)
    done = remediation.verify(
        run_dir, "--fresh-snapshots", fresh_threads(run_dir, github), "--offline"
    )
    text = remediation.output(done)
    assert done.returncode != 0 and "all.posted.json" in text and "Traceback" not in text


def test_resolving_the_thread_of_a_withdrawn_finding_clears_it(
    run_dir: Path, github: GitHub
) -> None:
    note_on_pr_1(run_dir)
    post_for_real(run_dir)
    edit_finding(run_dir, "F-1-1", None)
    github.rows[1][0]["resolved"] = True
    audit_doc = remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert readiness(audit_doc)[1] == "READY"


def test_a_finding_withdrawn_after_verify_makes_the_receipt_stale(
    run_dir: Path, github: GitHub
) -> None:
    note_on_pr_1(run_dir)
    post_for_real(run_dir)
    remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    edit_finding(run_dir, "F-1-1", None)
    done = remediation.finalized(run_dir)
    assert done.returncode != 0 and "F-1-1" in remediation.output(done)


@pytest.mark.parametrize("how", ["timeout", "killed"])
def test_a_post_that_dies_midway_loses_no_comment(
    run_dir: Path, github: GitHub, how: str, capsys: pytest.CaptureFixture[str]
) -> None:
    # GitHub made both comments; the answer for the one on #2 never came back.
    note_on_pr_1(run_dir)
    real, reads = github.post, github.threads

    def lost(repo: str, pr: int, payload: dict) -> dict:
        made = real(repo, pr, payload)
        if pr == 2:
            if how == "killed":
                raise KeyboardInterrupt
            github.threads = lambda *_a: (_ for _ in ()).throw(RuntimeError("still down"))
            raise subprocess.TimeoutExpired("gh", 60)
        return made

    github.post = lost
    with pytest.raises((SystemExit, KeyboardInterrupt)):
        post_for_real(run_dir)
    died = json.loads((run_dir / "runs" / "threads" / "all.posted.json").read_text())
    schema = json.loads((SCRIPTS.parent / "schemas" / "finding-threads.schema.json").read_text())
    jsonschema.validate(died, schema)
    assert "attempt" in next(r for r in died["results"] if r["pr"] == 2)
    run_audit = pipeline.load_script("run_audit")
    (run_dir / "lanes.plan.json").write_text(json.dumps({"lanes": [{"lane": "all"}]}))
    assert run_audit.run_status(run_dir)["next"] == "post-lane"
    github.post, github.threads = real, reads
    post_for_real(run_dir)
    assert "did not write" not in capsys.readouterr().out
    assert [len(rows) for rows in github.rows.values()] == [1, 1]
    remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert census(run_dir) == {"1": "REBUILT_IDENTICAL", "2": "REBUILT_IDENTICAL"}


def test_a_timed_out_post_is_read_back_at_once(run_dir: Path, github: GitHub) -> None:
    real = github.post

    def slow(repo: str, pr: int, payload: dict) -> dict:
        real(repo, pr, payload)
        raise subprocess.TimeoutExpired("gh", 60)

    github.post = slow
    post_for_real(run_dir)  # exits 3 if the finding has no thread
    rows = json.loads((run_dir / "runs" / "threads" / "all.posted.json").read_text())["results"]
    assert [(r["state"], r["comment_id"]) for r in rows] == [("POSTED", 900)]


def test_a_lost_post_never_claims_someone_elses_thread(run_dir: Path, github: GitHub) -> None:
    # The post failed before GitHub made anything; meanwhile someone opened the same finding id.
    note_on_pr_1(run_dir)
    real = github.post

    def refused(repo: str, pr: int, payload: dict) -> dict:
        if pr == 1:
            real(repo, pr, {"body": payload["body"].split("<!-- l9-pr-audit:attempt")[0]})
            raise subprocess.TimeoutExpired("gh", 60)
        return real(repo, pr, payload)

    github.post = refused
    with pytest.raises(SystemExit):
        post_for_real(run_dir)
    github.post = real
    post_for_real(run_dir)
    audit_doc = remediation.produced(run_dir, snapshots=fresh_threads(run_dir, github))
    assert census(run_dir)["1"] == "DIFFERS" and readiness(audit_doc)[1] == "UNKNOWN"


# ---- a PR merged while the audit runs must not void the others


def settle(fresh: Path, n: int, head: str, merged: bool = True) -> None:
    (fresh / f"pr-{n}.json").unlink()  # GitHub no longer lists it as open
    row = {"pr": n, "state": "closed", "merged": merged, "head_sha": head}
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


def test_a_pr_closed_without_merging_is_not_ready(run_dir: Path) -> None:
    fresh = fresh_snapshots(run_dir, {})
    settle(fresh, 1, HEAD[1], merged=False)
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert census(run_dir)["1"] == "SETTLED_CLOSED"
    assert readiness(audit_doc)[1] == "UNKNOWN"
    unknown = next(u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == "U-SETTLED-1")
    assert "#1 was closed without merging during the audit" in unknown["description"]
    assert "Merge #1" not in next_action(audit_doc)


def next_action(audit_doc: dict) -> str:
    return audit_doc["executive_verdict"]["minimum_safe_next_action"]["action"]


@pytest.mark.parametrize(
    "written",
    [
        None,
        "Merge #1, then #2.",
        "Start by merging PR 1.",
        "Merge pull request 1",
        "Squash-merge pr 1",
        "Merge PRs 1 and 2.",
        "Land #1.",
        "Ship #1 now",
        "Merge https://github.com/o/r/pull/1",
    ],
)
def test_no_next_action_merges_a_pr_that_already_merged(run_dir: Path, written: str | None) -> None:
    if written:  # the parent wrote judgment.json before the merge
        path = run_dir / "judgment.json"
        action = {"action": written, "rationale": "first ready", "expected_evidence": "merged"}
        judgment = {**json.loads(path.read_text()), "minimum_safe_next_action": action}
        path.write_text(json.dumps(judgment))
    fresh = fresh_snapshots(run_dir, {})
    settle(fresh, 1, HEAD[1])
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert readiness(audit_doc)[1] == "READY"
    assert next_action(audit_doc) == "Remediate F-2-1."


def test_a_parent_action_that_names_no_settled_pr_is_kept(assembler) -> None:  # noqa: ANN001
    for text in ("Remediate F-1-1 on #2.", "Re-run v1.1 of the 11 checks on PR 21."):
        judgment = {"merge_order": [1, 2], "minimum_safe_next_action": {"action": text}}
        done = assembler.safe_next_action(judgment, ready=[2], settled={1}, prs=[1, 2], blockers=[])
        assert done["action"] == text


def test_the_next_action_when_nothing_is_left_to_merge(assembler) -> None:  # noqa: ANN001
    judgment = {"merge_order": [1, 2, 3]}
    act = lambda **kw: assembler.safe_next_action(judgment, **kw)["action"]  # noqa: E731
    assert act(ready=[1, 2], settled=set(), prs=[1, 2, 3], blockers=[]) == "Merge #1."
    assert act(ready=[1, 2], settled={1}, prs=[1, 2, 3], blockers=[]) == "Merge #2."
    done = act(ready=[1, 2], settled={1, 2, 3}, prs=[1, 2, 3], blockers=[])
    assert "already merged or closed" in done and "#" not in done
    assert act(ready=[1], settled={1}, prs=[1, 2, 3], blockers=["F-9"]) == "Remediate F-9."


def test_the_next_action_of_a_single_pr_audit_merges_it_once_ready(assembler) -> None:  # noqa: ANN001
    """F-2316-10: one PR has no merge order, and the action then asked to remediate nothing."""
    act = lambda ready: assembler.safe_next_action(  # noqa: E731
        {"merge_order": []}, ready=ready, settled=set(), prs=[7], blockers=[]
    )["action"]
    assert act([7]) == "Merge #7."
    assert act([]) == "Remediate the residual Unknowns."


# ---- a stacked PR was tested on its parent's head


@pytest.fixture()
def assembler(monkeypatch: pytest.MonkeyPatch):  # noqa: ANN201 - the module object
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("assemble_audit")


def stack(run_dir: Path, child: int, parent: int) -> None:
    path = run_dir / "frozen-pr-set.json"
    frozen = json.loads(path.read_text())
    next(p for p in frozen["prs"] if p["pr"] == child)["stacked_on"] = parent
    path.write_text(json.dumps(frozen))
    lane = json.loads((run_dir / "lanes" / "all.json").read_text())
    for rec in lane["prs"]:  # an edge makes the merged_tree probe apply
        rec["probes"]["merged_tree"] = {"status": "DONE", "evidence": "tested merged:1+2"}
    (run_dir / "lanes" / "all.json").write_text(json.dumps(lane))


def parent_gone(run_dir: Path, parent: int, how: str) -> Path:
    fresh = fresh_snapshots(run_dir, {})
    if how == "STALE":
        path = fresh / f"pr-{parent}.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "head_sha": "4" * 40}))
    else:
        settle(
            fresh,
            parent,
            "9" * 40 if how == "SETTLED_MOVED" else HEAD[parent],
            how != "SETTLED_CLOSED",
        )
    return fresh


@pytest.mark.parametrize("how", ["STALE", "SETTLED_MOVED", "SETTLED_CLOSED"])
def test_a_moved_stack_parent_withholds_ready_from_its_child(run_dir: Path, how: str) -> None:
    stack(run_dir, child=1, parent=2)
    audit_doc = remediation.produced(run_dir, snapshots=parent_gone(run_dir, 2, how))
    assert census(run_dir) == {"1": "REBUILT_IDENTICAL", "2": how}
    assert readiness(audit_doc)[1] == "UNKNOWN"
    for uid in ("U-RECEIPT", "U-READY-1"):
        why = next(u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == uid)
        assert "#1 is stacked on #2" in why["description"] and 1 in why["affected_prs"]
    assert "Merge #1" not in next_action(audit_doc)


@pytest.mark.parametrize("child", [None, 2])
def test_a_moved_head_leaves_every_pr_not_stacked_on_it_ready(
    run_dir: Path, child: int | None
) -> None:
    if child:  # #2 is stacked on #1: a child that moves says nothing about its parent
        stack(run_dir, child=2, parent=1)
    audit_doc = remediation.produced(run_dir, snapshots=parent_gone(run_dir, 2, "STALE"))
    assert readiness(audit_doc)[1] == "READY"


def overlap(run_dir: Path) -> None:
    path = run_dir / "frozen-pr-set.json"
    frozen = json.loads(path.read_text())
    for pr in frozen["prs"]:
        pr["overlaps_with"] = [3 - pr["pr"]]
    path.write_text(json.dumps(frozen))
    edges = json.loads((run_dir / "lanes" / "all.json").read_text())
    for rec in edges["prs"]:
        rec["probes"]["merged_tree"] = {"status": "DONE", "evidence": "tested merged:1+2"}
    (run_dir / "lanes" / "all.json").write_text(json.dumps(edges))


@pytest.mark.parametrize(
    ("how", "want"), [("SETTLED_MOVED", "UNKNOWN"), ("STALE", "READY"), ("SETTLED_CLOSED", "READY")]
)
def test_an_overlap_partner_that_merged_untested_content_withholds_ready(
    run_dir: Path, how: str, want: str
) -> None:
    overlap(run_dir)
    audit_doc = remediation.produced(run_dir, snapshots=parent_gone(run_dir, 2, how))
    assert census(run_dir)["2"] == how and readiness(audit_doc)[1] == want
    if want == "UNKNOWN":
        why = next(u for u in audit_doc["residual_unknowns"] if u["unknown_id"] == "U-RECEIPT")
        assert "#1 overlaps #2" in why["description"] and why["affected_prs"] == [1]


def test_only_a_merge_at_another_head_reaches_an_overlap_partner(
    assembler,  # noqa: ANN001
) -> None:
    receipt = {
        "census": {"1": "REBUILT_IDENTICAL", "2": "SETTLED_MOVED"},
        "settled": [{"pr": 2, "merged": False, "head_sha": "9" * 40}],
        "missing_verdicts": [],
        "stale": [],
    }
    tested_with = {1: [2], 2: [1]}
    assert not assembler.receipt_gaps(receipt, "", [1, 2], tested_with=tested_with)[1]
    receipt["settled"][0]["merged"] = True
    assert (
        "#1 overlaps #2"
        in assembler.receipt_gaps(receipt, "", [1, 2], tested_with=tested_with)[1][0]
    )


def test_a_merge_at_another_head_reaches_the_whole_group_tested_as_one_tree(
    assembler,  # noqa: ANN001
) -> None:
    receipt = {
        "census": {str(n): "REBUILT_IDENTICAL" for n in (1, 2, 4)} | {"3": "SETTLED_MOVED"},
        "settled": [{"pr": 3, "merged": True, "head_sha": "9" * 40}],
        "missing_verdicts": [],
        "stale": [],
    }
    prs = [1, 2, 3, 4]
    # 1 - 2 - 3 overlap in a chain (an unaudited PR can be the link); 4 is on its own.
    for tested_with in ({1: [2], 2: [1, 3], 3: [2]}, {1: [7], 2: [3], 3: [7]}):
        gaps = assembler.receipt_gaps(receipt, "", prs, tested_with=tested_with)
        assert "#1 was tested in one tree with #3" in gaps[1][0]
        assert "#2 overlaps #3" in gaps[2][0] and not gaps[4]
    # 3 on 2 on 1: a stacked child is called one.
    gaps = assembler.receipt_gaps(receipt, "", prs, stacked_on={2: 1, 3: 2}, tested_with={2: [3]})
    assert "#3 is stacked on #1" in gaps[1][0] and "#3 is stacked on #2" in gaps[2][0]
    # Only that merge reaches the group: a head that merely moved does not.
    receipt["census"]["3"] = "STALE"
    assert not assembler.receipt_gaps(receipt, "", prs, tested_with={1: [2], 2: [3]})[1]


@pytest.mark.parametrize("parent_merged", [True, False])
def test_a_pr_that_merged_at_its_audited_head_keeps_its_verdict_when_its_parent_goes(
    run_dir: Path, parent_merged: bool
) -> None:
    stack(run_dir, child=1, parent=2)
    fresh = fresh_snapshots(run_dir, {})
    for n in (1, 2):
        (fresh / f"pr-{n}.json").unlink()
    head = "9" * 40 if parent_merged else HEAD[2]
    rows = [
        {"pr": 1, "state": "closed", "merged": True, "head_sha": HEAD[1]},
        {"pr": 2, "state": "closed", "merged": parent_merged, "head_sha": head},
    ]
    (fresh.parent / "settled.json").write_text(json.dumps(rows))
    audit_doc = remediation.produced(run_dir, snapshots=fresh)
    assert readiness(audit_doc)[1] == "READY"
    assert remediation.receipt_unknown(audit_doc) is None


def test_a_moved_head_reaches_the_whole_stack_above_it(assembler) -> None:  # noqa: ANN001
    receipt = {
        "census": {"1": "STALE", "2": "REBUILT_IDENTICAL", "3": "REBUILT_IDENTICAL"}
        | dict.fromkeys(("4", "5", "6"), "REBUILT_IDENTICAL"),
        "missing_verdicts": [],
        "stale": [],
    }
    # 1 <- 2 <- 3, and a cycle GitHub allows: 5 <-> 6.
    on = {2: 1, 3: 2, 5: 6, 6: 5}
    gaps = assembler.receipt_gaps(receipt, "present", [1, 2, 3, 4, 5, 6], stacked_on=on)
    assert "#3 is stacked on #1" in gaps[3][0] and "#2 is stacked on #1" in gaps[2][0]
    assert not any(gaps[n] for n in (4, 5, 6))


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


def test_a_force_pushed_head_does_not_stop_the_collection(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """F-2316-8: a rebased PR head is no fast-forward, and git then refused the whole fetch."""

    def git(where: Path, *arguments: str) -> str:
        identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
        done = subprocess.run(
            ["git", "-C", str(where), *identity, *arguments],
            check=True,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    remote, clone = tmp_path / "remote", tmp_path / "clone"
    remote.mkdir()
    git(remote, "init", "-q", "-b", "main")
    git(remote, "commit", "-q", "--allow-empty", "-m", "base")
    first, second = (
        git(remote, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", name)
        for name in ("first", "second")
    )
    git(remote, "update-ref", "refs/pull/1/head", first)
    git(tmp_path, "clone", "-q", str(remote), str(clone))
    git(clone, "fetch", "-q", "origin", "refs/pull/1/head:refs/remotes/origin/pr/1")
    git(remote, "update-ref", "refs/pull/1/head", second)

    real_git = pipeline.load_script("collect_snapshot").git
    collect = collector(monkeypatch, tmp_path, "--allow-settled")
    monkeypatch.setattr(collect, "git", real_git)
    argv = [str(clone) if arg == str(tmp_path) else arg for arg in sys.argv]
    monkeypatch.setattr(sys, "argv", argv)
    assert collect.main() == 0
    assert git(clone, "rev-parse", "refs/remotes/origin/pr/1") == second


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


def test_a_bare_shared_directory_is_no_local_path_but_the_home_folder_is(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """F-2316-9: naming /tmp says nothing about the machine; its home and run folders do."""
    ft = runs._load("finding_threads", "_l9_retro_ft", SCRIPTS / "finding_threads.py")
    monkeypatch.setenv("HOME", str(tmp_path))
    roots = ft.machine_roots(tmp_path / "run")
    assert ft.local_paths("scratch goes under /tmp, /home, /root and /Users", roots) == []
    assert ft.local_paths(f"see {tmp_path}", roots) == [str(tmp_path)]
    assert ft.local_paths(f"see {tmp_path}/run", roots) == [f"{tmp_path}/run"]
    monkeypatch.setenv("HOME", "/root")
    assert ft.local_paths("see /root", roots) == ["/root"]


def test_a_test_record_is_named_not_linked() -> None:
    ft = runs._load("finding_threads", "_l9_retro_ft2", SCRIPTS / "finding_threads.py")
    record = f"runs/tests/{'a' * 40}/{'b' * 32}.json"
    for locator in (record, f"/tmp/x/run/{record}", f"RUN/{record}"):
        assert ft._link("o/r", "c" * 40, locator) == "`audit test record aaaaaaaa/bbbbbbbb`"
    assert ft._link("o/r", "c" * 40, "src/a.py:3").startswith("[`src/a.py:3`](https://github.com/")


def test_a_parent_finding_with_a_local_path_is_refused_like_a_lanes(run_dir: Path) -> None:
    script = run_dir / "scratch" / "probe.py"
    script.parent.mkdir()
    script.write_text("")
    finding = json.loads((run_dir / "lanes" / "all.json").read_text())["findings"][0]
    path = run_dir / "judgment.json"
    judgment = json.loads(path.read_text())
    judgment["parent_findings"] = [{**finding, "id": "F-9-1", "observed": f"ran {script} here"}]
    path.write_text(json.dumps(judgment))
    refusal = pipeline.refused(run_dir)
    assert str(script) in refusal and "F-9-1" in refusal and "observed" in refusal


def test_the_reproduction_line_names_the_command_not_where_it_lives(tmp_path: Path) -> None:
    ft = runs._load("finding_threads", "_l9_retro_ft3", SCRIPTS / "finding_threads.py")
    script = tmp_path / "scratch" / "probe.py"
    script.parent.mkdir()
    script.write_text("")
    # As reproduce_findings.py writes it from the argv lanes.plan.json lists.
    seen = (
        f"`{sys.executable} {script} --root={tmp_path}/scratch tests/a.py` on pr/1 (tree "
        f"{'a' * 12}): FAIL, record runs/tests/{'a' * 40}/{'b' * 32}.json; output matches "
        r"/CONFLICT \(content\)/"
    )
    finding = {"finding_id": "F-1-1", "merge_blocking": True, "severity": "High"}
    verified = [{"locator": seen, "fact_proven": "REPRODUCED: ran it"}]
    anchor = ft.Anchor("src/a.py", 1, None)
    body = ft.render(finding, "P0", "o/r", "c" * 40, "a", [], anchor, verified=verified)
    line = next(x for x in body.splitlines() if x.startswith("**Independently reproduced:**"))
    assert f"`{Path(sys.executable).name} probe.py --root=scratch tests/a.py` on pr/1" in line
    assert "record audit test record aaaaaaaa/bbbbbbbb" in line
    assert line.endswith(r"output matches /CONFLICT \(content\)/")
    assert str(tmp_path) not in body and sys.executable not in body


def test_no_spelling_of_a_local_path_survives_in_the_reproduction_line() -> None:
    ft = runs._load("finding_threads", "_l9_retro_ft4", SCRIPTS / "finding_threads.py")
    for text, want in [
        ("PYTHONPATH=/tmp/x/src:/home/me/lib python a.py", "PYTHONPATH=src:lib python a.py"),
        ("cc -I/tmp/x/inc a.c", "cc -Iinc a.c"),
        ("python ~/work/probe.py", "python probe.py"),
        ("open file:///tmp/x/out.html", "open out.html"),
        ("cat /etc/passwd tests/tmp/x.py", "cat /etc/passwd tests/tmp/x.py"),
        ("curl https://github.com/o/r/tmp/a", "curl https://github.com/o/r/tmp/a"),
        ("ls $HOME/tmp /tmp", "ls $HOME/tmp /tmp"),
    ]:
        assert ft.name_local(text) == want


# ---- two lanes reporting one defect post one thread


def two_lanes(run_dir: Path, locator: str, state: str = "POSTED") -> None:
    """Lane ``all`` posted F-2-1; lane ``twin`` has F-1-1 citing LOCATOR."""
    twin = json.loads((run_dir / "lanes" / "all.json").read_text())
    twin["lane"] = "twin"
    twin["findings"][0].update(id="F-1-1", merge_blocking=False)
    twin["findings"][0]["evidence"][0]["locator"] = locator
    (run_dir / "lanes" / "twin.json").write_text(json.dumps(twin))
    out = run_dir / "runs" / "threads"
    out.mkdir(parents=True)
    rows = [{"finding_id": "F-2-1", "pr": 2, "state": state, "comment_id": 9}]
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


# ALREADY_OPEN on its own is another run's thread: this run never wrote it (F-2316-6).
@pytest.mark.parametrize("state", ["ERROR", "NOT_POSTED", "ALREADY_OPEN"])
def test_a_finding_that_never_reached_the_pr_holds_nothing(run_dir: Path, state: str) -> None:
    two_lanes(run_dir, f"src/b.py:1@{HEAD[2]}", state)
    done = post_lane(run_dir)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("unfinished", ['{"lane": "late", "find', '{"lane": "late"}', ""])
def test_a_lane_file_still_being_written_stops_no_other_lane(
    run_dir: Path, unfinished: str
) -> None:
    two_lanes(run_dir, f"src/b.py:2@{HEAD[2]}")
    (run_dir / "runs" / "verification" / "receipt.json").unlink()  # sealing it reads every lane
    (run_dir / "lanes" / "late.json").write_text(unfinished)
    done = post_lane(run_dir)
    assert done.returncode == 0, done.stdout + done.stderr


def test_an_unreadable_lane_with_findings_on_the_pr_holds_by_name(run_dir: Path) -> None:
    # Its cited lines are unknown while it is repaired, so a duplicate cannot be ruled out.
    two_lanes(run_dir, f"src/b.py:2@{HEAD[2]}")
    (run_dir / "runs" / "verification" / "receipt.json").unlink()  # sealing it reads every lane
    (run_dir / "lanes" / "all.json").write_text('{"lane": "all", "find')
    held = post_lane(run_dir)
    assert held.returncode == 5, held.stdout + held.stderr
    assert "lanes/all.json" in held.stdout and "Traceback" not in held.stderr


def planned_ids(run_dir: Path) -> set[str]:
    doc = json.loads((run_dir / "runs" / "threads" / "plan.json").read_text())
    return {t["finding_id"] for t in doc["threads"]}


def test_close_holds_what_post_lane_holds_until_it_is_marked_distinct(run_dir: Path) -> None:
    two_lanes(run_dir, f"src/b.py:1@{HEAD[2]}")
    assert post_lane(run_dir).returncode == 5
    done = remediation.finalized(run_dir)
    assert done.returncode == 3, remediation.output(done)[-3000:]
    assert "F-1-1 and F-2-1 (lane all) both cite src/b.py:1" in done.stdout
    assert planned_ids(run_dir) == {"F-2-1"}
    assert post_lane(run_dir, "--distinct", "F-1-1").returncode == 0
    assert post_lane(run_dir).returncode == 0  # the mark is kept
    done = remediation.finalized(run_dir)
    assert done.returncode == 0, remediation.output(done)[-3000:]
    assert planned_ids(run_dir) == {"F-1-1", "F-2-1"}


def test_close_plans_the_rest_once_the_duplicate_is_dropped(run_dir: Path) -> None:
    two_lanes(run_dir, f"src/b.py:1@{HEAD[2]}")
    assert remediation.finalized(run_dir).returncode == 3
    path = run_dir / "lanes" / "twin.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "findings": []}))
    done = remediation.finalized(run_dir)
    assert done.returncode == 0, remediation.output(done)[-3000:]
    assert planned_ids(run_dir) == {"F-2-1"}


def test_a_held_finding_is_not_posted_and_the_run_still_owes_it(
    run_dir: Path, github: GitHub
) -> None:
    two_lanes(run_dir, f"src/b.py:1@{HEAD[2]}")
    (run_dir / "lanes.plan.json").write_text(
        json.dumps({"lanes": [{"lane": "all"}, {"lane": "twin"}]})
    )
    assert remediation.finalized(run_dir).returncode == 3  # assembles audit.json, posts nothing
    run_audit = pipeline.load_script("run_audit")
    audit_doc = json.loads((run_dir / "audit.json").read_text())
    args = argparse.Namespace(deliver=None, no_post=False)
    with pytest.raises(SystemExit) as stopped:
        run_audit.publish_findings(args, run_dir, audit_doc, "unused.zip")
    assert stopped.value.code == 3
    assert ["F-2-1" in r["bodies"][0] for r in github.rows[2]] == [True]
    posted = json.loads((run_dir / "runs" / "threads" / "posted.json").read_text())
    held = next(r for r in posted["results"] if r["finding_id"] == "F-1-1")
    assert held["state"] == "NOT_POSTED" and "both cite src/b.py:1" in held["detail"]
    owed = run_audit.run_status(run_dir)
    assert (owed["next"], owed["lanes"]) == ("post-lane", ["twin"])
    post_for_real(run_dir, "twin", "F-1-1")
    run_audit.publish_findings(args, run_dir, audit_doc, "unused.zip")
    assert run_audit.run_status(run_dir)["status"] == "DONE" and len(github.rows[2]) == 2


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

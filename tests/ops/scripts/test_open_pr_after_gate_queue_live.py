"""MQ-E-LIVE: make pr decides queue membership from live evidence (supersedes R10-NOEVENTS).

Lane spec ``docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/MQ_E_LIVE.md``.
Builder-authored tests. Harness: every function ``open_pr_after_gate.sh`` defines is loaded and
``_push_with_bounded_recover`` (the one push site) runs against a local bare origin whose
pre-receive hook counts pushes. ``gh`` is a stub serving three REST reads from a JSON plan, any of
which can be made to fail: the base's rules (``rules/branches/main``), this PR's merge-group refs
(``git/matching-refs/heads/gh-readonly-queue/main/pr-12-``) and its issue timeline.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "open_pr_after_gate.sh"
BRANCH = "agent/x/lane"
PR = "12"
QUEUE_LIST = {"schema": "l9.merge-queue.v1", "queues": [{"repo": "o/r", "base": "main"}]}
RULE = [{"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}]
NO_RULE = [{"type": "pull_request", "parameters": {}}]
REF = "refs/heads/gh-readonly-queue/main/pr-12-" + "6" * 40
FAIL = "__fail__"

STUB = r"""#!/usr/bin/env python3
import json, re, subprocess, sys
args = sys.argv[1:]
joined = " ".join(args)
open(CALLS, "a").write(joined + "\n")
plan = json.load(open(PLAN))
key = None
if "rules/branches/main" in joined:
    key = "rules"
elif "git/matching-refs/heads/gh-readonly-queue/main/pr-12-" in joined:
    key = "refs"
elif "issues/12/timeline" in joined:
    key = "timeline"
if key is None or plan[key] == "__fail__":
    sys.exit("gh: HTTP 403: refused by the stub")
out = plan[key]
if key == "timeline":
    m = re.search(r"\bpage=(\d+)", joined)
    page = int(m.group(1)) if m else 1
    out = out[(page - 1) * 100 : page * 100]
text = json.dumps(out)
jq = next((args[i + 1] for i, a in enumerate(args) if a in ("--jq", "-q")), None)
if jq:
    text = subprocess.run(
        ["jq", "-r", jq], input=text, capture_output=True, text=True, check=True
    ).stdout
print(text.rstrip("\n"))
"""


def _functions() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    blocks = re.findall(r"^[A-Za-z_][A-Za-z0-9_]*\(\) \{\n.*?^\}\n", text, re.M | re.S)
    assert any(b.startswith("_push_with_bounded_recover()") for b in blocks)
    return "".join(blocks)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _autonomy_with_admitting_footprint(target: Path) -> None:
    """The real ``ops/autonomy`` modules, with the #1616 footprint decision as an admitting
    stand-in: this harness is not about the PR footprint, which is tested in
    tests/ops/autonomy/test_open_pr_footprint_1616.py."""
    target.mkdir(parents=True)
    for entry in (ROOT / "ops" / "autonomy").iterdir():
        if entry.name != "first_publication_gate.py":
            (target / entry.name).symlink_to(entry)
    (target / "first_publication_gate.py").write_text(
        'import json\nprint(json.dumps({"allowed": True, "kind": "in_footprint"}))\n',
        encoding="utf-8",
    )


def _run(tmp_path: Path, *, rules: Any, refs: Any, timeline: Any) -> dict[str, Any]:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.com")
    _git(work, "config", "user.name", "t")
    (work / "a.txt").write_text("a\n", encoding="utf-8")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-q", "-m", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    (work / "b.txt").write_text("b\n", encoding="utf-8")
    _git(work, "add", "b.txt")
    _git(work, "commit", "-q", "-m", "published")
    _git(work, "push", "-q", "origin", BRANCH)
    remote_before = _git(origin, "rev-parse", f"refs/heads/{BRANCH}")
    (work / "c.txt").write_text("c\n", encoding="utf-8")
    _git(work, "add", "c.txt")
    _git(work, "commit", "-q", "-m", "new work")

    counter = tmp_path / "pushes.txt"
    hook = origin / "hooks" / "pre-receive"
    hook.write_text(f"#!/bin/sh\necho push >> '{counter}'\nexit 0\n", encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    gov = tmp_path / "gov"
    (gov / "ops" / "scripts").mkdir(parents=True)
    for rel in ("ops/scripts/lib", "ops/config", "skills", ".venv"):
        if (ROOT / rel).exists():
            (gov / rel).symlink_to(ROOT / rel)
    _autonomy_with_admitting_footprint(gov / "ops" / "autonomy")

    queue_file = tmp_path / "merge-queue.json"
    queue_file.write_text(json.dumps(QUEUE_LIST), encoding="utf-8")
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"rules": rules, "refs": refs, "timeline": timeline}), "utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "gh-calls.txt"
    stub = bin_dir / "gh"
    stub.write_text(
        STUB.replace("CALLS", repr(str(calls))).replace("PLAN", repr(str(plan))), "utf-8"
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)

    script = "\n".join(
        [
            "set -u",
            _functions(),
            'fetch_origin_branch() { git -C "$1" fetch -q origin '
            '"+refs/heads/$2:refs/remotes/origin/$2"; }',
            "_reattest_recovered_head() { return 0; }",
            "_prove_template() { return 0; }",
            f'WS="{work}"; GOV_ROOT="{gov}"; SCRIPT_DIR="{gov}/ops/scripts"',
            f'branch="{BRANCH}"; BASE_REF=main; owner=o; name=r; repo=o/r',
            f'pr_number="{PR}"; pr_url="https://x/pull/{PR}"',
            "_push_with_bounded_recover",
        ]
    )
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "L9_MERGE_QUEUE_FILE": str(queue_file),
    }
    env.pop("L9_STACK_PROBE_FILE", None)
    proc = subprocess.run(
        ["bash", "-c", script], cwd=work, env=env, capture_output=True, text=True, timeout=120
    )
    return {
        "rc": proc.returncode,
        "out": proc.stdout + proc.stderr,
        "pushes": len(counter.read_text().splitlines()) if counter.exists() else 0,
        "remote_moved": _git(origin, "rev-parse", f"refs/heads/{BRANCH}") != remote_before,
        "gh_calls": calls.read_text().splitlines() if calls.exists() else [],
    }


def _pushed(result: dict[str, Any]) -> None:
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert result["remote_moved"]


def _refused(result: dict[str, Any]) -> None:
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_moved"]
    assert "Nothing pushed" in result["out"], result["out"]


def test_no_live_rule_and_no_events_pushes_with_the_drift_warning(tmp_path: Path) -> None:
    result = _run(tmp_path, rules=NO_RULE, refs=[], timeline=[])
    _pushed(result)
    assert "WARN:" in result["out"] and "does not report" in result["out"], result["out"]
    assert not any("matching-refs" in c or "timeline" in c for c in result["gh_calls"])


def test_live_rule_and_this_prs_ref_refuses(tmp_path: Path) -> None:
    result = _run(tmp_path, rules=RULE, refs=[{"ref": REF}], timeline=[])
    _refused(result)
    assert "is in the merge queue" in result["out"] and REF in result["out"]


def test_live_rule_no_ref_and_no_events_pushes(tmp_path: Path) -> None:
    """The deadlock R10-NOEVENTS caused: a never-enqueued PR on a queue base can be updated."""
    _pushed(_run(tmp_path, rules=RULE, refs=[], timeline=[{"event": "labeled"}]))


def test_live_rule_and_last_event_removed_pushes(tmp_path: Path) -> None:
    events = [{"event": "added_to_merge_queue"}, {"event": "removed_from_merge_queue"}]
    _pushed(_run(tmp_path, rules=RULE, refs=[], timeline=events))


def test_live_rule_and_last_event_added_refuses(tmp_path: Path) -> None:
    events = [{"event": "removed_from_merge_queue"}, {"event": "added_to_merge_queue"}]
    result = _run(tmp_path, rules=RULE, refs=[], timeline=events)
    _refused(result)
    assert "in the merge queue" in result["out"]


def test_an_add_on_a_later_timeline_page_is_seen(tmp_path: Path) -> None:
    events = [{"event": "labeled"}] * 100 + [{"event": "added_to_merge_queue"}]
    _refused(_run(tmp_path, rules=RULE, refs=[], timeline=events))


@pytest.mark.parametrize(
    ("plan", "word"),
    [
        ({"rules": FAIL, "refs": [], "timeline": []}, "live merge_queue rule"),
        ({"rules": RULE, "refs": FAIL, "timeline": []}, "merge-group refs"),
        ({"rules": RULE, "refs": [], "timeline": FAIL}, "REST issue timeline"),
    ],
    ids=["rule-read-fails", "refs-read-fails", "timeline-read-fails"],
)
def test_each_failed_read_refuses(tmp_path: Path, plan: dict, word: str) -> None:
    result = _run(tmp_path, **plan)
    _refused(result)
    assert word in result["out"], result["out"]


@pytest.mark.parametrize(
    "other",
    [
        "refs/heads/gh-readonly-queue/main/pr-1140-6106fece3ce5469a1c983d27faefdff0dd226482",
        "refs/heads/gh-readonly-queue/main/pr-123-" + "a" * 40,
        "refs/heads/gh-readonly-queue/other/pr-12-" + "b" * 40,
    ],
    ids=["pr-1140-stale", "pr-123-prefix-collision", "other-base"],
)
def test_a_ref_for_another_pr_or_base_does_not_refuse_this_pr(tmp_path: Path, other: str) -> None:
    """Even if the REST prefix match returned it, only this PR's exact ref counts."""
    _pushed(_run(tmp_path, rules=RULE, refs=[{"ref": other}], timeline=[]))


def test_a_malformed_refs_answer_refuses(tmp_path: Path) -> None:
    result = _run(tmp_path, rules=RULE, refs={"message": "Not Found"}, timeline=[])
    _refused(result)
    assert "merge-group refs" in result["out"]

"""MQ-e acceptance, item 1 (as amended): make pr never pushes onto a queued PR.

Auditor-first (lane-h, CG-GOV-FRICTION-2026-12-01-v1). The builder never edits this file.
Spec: docs/campaigns/12-01-26/CG_Governance_Friction_Campaign_v1/lanes/
MQe_QUEUE_AWARE_PUBLISH_AND_BOARD.md, item 1, the 2026-12-01 master ruling (refuse a push to a
queued PR before pushing) and the CTO rulings of 2026-12-01:

- Membership is read before the push from the REST issue timeline
  (``repos/{o}/{r}/issues/{n}/timeline``, paginated; the last ``added_to_merge_queue`` /
  ``removed_from_merge_queue`` wins), and only when the base is a queue base.
- If that read fails on a queue base, the publish is refused with a named reason.
- On a plain base there is no read and behaviour is unchanged.
- GitHub's refusal phrase ("queued for merging … cannot be updated") is the fallback classifier
  only: such a refusal fails fast with that reason instead of a non-fast-forward recovery.

Queue bases come from the committed list ``ops/config/merge-queue.json``, read through
``L9_MERGE_QUEUE_FILE`` (the source the MQ-c gate uses). Harness: every function the script
defines is loaded, and ``_push_with_bounded_recover`` (the script's one push site, first push and
retry alike) runs against a local bare origin whose pre-receive hook counts pushes.
``fetch_origin_branch``, ``_reattest_recovered_head`` and ``_prove_template`` are inert stand-ins.
``gh`` is a stub that serves the REST timeline and records every call. Since MQ-E-LIVE (master
ruling 2026-12-02 15:10Z, which superseded R10-NOEVENTS) it also serves the live branch rules
(``rules/branches/main``: a ``merge_queue`` rule by default) and the queue's matching refs
(``git/matching-refs/heads/gh-readonly-queue/main/pr-12-``: none by default), and can fail any
read on request.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "open_pr_after_gate.sh"
BRANCH = "agent/x/lane"
PR = "12"
QUEUED_REFUSAL = "Pull request #12 is queued for merging and cannot be updated."
ORDINARY_REFUSAL = "Updates were rejected because the tip of your current branch is behind."
QUEUE_LIST = {"queues": [{"repo": "o/r", "base": "main"}]}
EMPTY_LIST: dict = {"queues": []}
FILLER = [{"event": "labeled"}] * 100
QUEUED = [{"event": "added_to_merge_queue"}]
DEQUEUED = [{"event": "added_to_merge_queue"}, {"event": "removed_from_merge_queue"}]
LIVE_RULE = [{"type": "merge_queue", "parameters": {"merge_method": "MERGE"}}]
RULES_READ = "rules/branches/main"
REFS_READ = "git/matching-refs/heads/gh-readonly-queue/main/pr-12-"
TIMELINE_READ = "repos/o/r/issues/12/timeline"


def _functions() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    blocks = re.findall(r"^[A-Za-z_][A-Za-z0-9_]*\(\) \{\n.*?^\}\n", text, re.M | re.S)
    assert any(b.startswith("_push_with_bounded_recover()") for b in blocks)
    return "".join(blocks)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


STUB = """#!/usr/bin/env python3
import json, re, subprocess, sys
args = sys.argv[1:]
joined = " ".join(args)
open(CALLS, "a").write(joined + "\\n")
events = json.loads(EVENTS)
if any(read in joined for read in json.loads(FAIL)):
    sys.exit("gh: HTTP 502: failed by the stub")
if "RULES_READ" in joined:
    out = json.loads(RULES)
elif "REFS_READ" in joined:
    out = json.loads(REFS)
else:
    if events is None or "TIMELINE_READ" not in joined:
        sys.exit("gh: HTTP 403: refused by the stub")
    if isinstance(events, list) and events and isinstance(events[0], list):
        seen = sum(1 for line in open(CALLS) if "timeline" in line)
        events = events[min(seen - 1, len(events) - 1)]
    if "--paginate" in args:
        out = events
    else:
        m = re.search(r"\\bpage=(\\d+)", joined)
        page = int(m.group(1)) if m else 1
        out = events[(page - 1) * 100 : page * 100]
text = json.dumps(out)
jq = next((args[i + 1] for i, a in enumerate(args) if a in ("--jq", "-q")), None)
if jq:
    text = subprocess.run(
        ["jq", "-r", jq], input=text, capture_output=True, text=True, check=True
    ).stdout
print(text.rstrip("\\n"))
"""


def _gh_stub(
    bin_dir: Path,
    events: list[dict] | None,
    calls: Path,
    *,
    rules: list[dict] | None = None,
    refs: list[dict] | None = None,
    fail: tuple[str, ...] = (),
) -> None:
    """Serve ``events`` as PR 12's timeline (``None``: the timeline read fails).

    Pages hold 100 events (``page=N``); ``--paginate`` returns every page. ``rules`` is the live
    rule list for ``main`` (default: one ``merge_queue`` rule) and ``refs`` the queue's matching
    refs for PR 12 (default: none). Any read whose path contains a string in ``fail`` fails.
    """
    stub = bin_dir / "gh"
    body = (
        STUB.replace("CALLS", repr(str(calls)))
        .replace("EVENTS", repr(json.dumps(events)))
        .replace("RULES_READ", RULES_READ)
        .replace("REFS_READ", REFS_READ)
        .replace("TIMELINE_READ", TIMELINE_READ)
        .replace(
            "json.loads(RULES)",
            f"json.loads({json.dumps(json.dumps(LIVE_RULE if rules is None else rules))})",
        )
        .replace("json.loads(REFS)", f"json.loads({json.dumps(json.dumps(refs or []))})")
        .replace("json.loads(FAIL)", f"json.loads({json.dumps(json.dumps(list(fail)))})")
    )
    stub.write_text(body, encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)


#: The first-publication gate's stand-in for these harnesses: it admits every push.
#: These tests are about the queue read and the push/recovery loop, not about what
#: the gate decides; the gate has its own suites. A stand-in keeps the harness free of
#: the real gate's own GitHub reads, so ``gh_calls == []`` here measures the queue
#: logic alone (FOOTPRINT-1616).
ADMITTING_GATE = "import json\nimport sys\nprint(json.dumps({'allowed': True}))\nsys.exit(0)\n"


def _autonomy_with_admitting_gate(dest: Path) -> None:
    """``dest`` holds every real ``ops/autonomy`` entry as a symlink, except
    ``first_publication_gate.py``, which is the admitting stand-in."""
    dest.mkdir(parents=True)
    for entry in (ROOT / "ops" / "autonomy").iterdir():
        if entry.name == "first_publication_gate.py":
            continue
        (dest / entry.name).symlink_to(entry)
    (dest / "first_publication_gate.py").write_text(ADMITTING_GATE, encoding="utf-8")


def _run(
    tmp_path: Path,
    *,
    queues: dict | None,
    events: list | None,
    remote: str,
    pr_number: str = PR,
    present: bool = True,
    raw: str | None = None,
    rules: list[dict] | None = None,
    refs: list[dict] | None = None,
    fail: tuple[str, ...] = (),
) -> dict:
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
    head_before = _git(work, "rev-parse", "HEAD")

    counter = tmp_path / "pushes.txt"
    hook = origin / "hooks" / "pre-receive"
    refusal = {"queued": QUEUED_REFUSAL, "reject": ORDINARY_REFUSAL}.get(remote, "")
    hook.write_text(
        "#!/bin/sh\n"
        f"echo push >> '{counter}'\n"
        + (f"echo 'error: {refusal}' >&2\nexit 1\n" if refusal else "exit 0\n"),
        encoding="utf-8",
    )
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    # A governance root that resolves the package code but has no generated-artifact
    # regenerator, so the recovery path can never rewrite this checkout.
    gov = tmp_path / "gov"
    (gov / "ops" / "scripts").mkdir(parents=True)
    for rel in ("ops/scripts/lib", "ops/config", "skills", ".venv"):
        if (ROOT / rel).exists():
            (gov / rel).symlink_to(ROOT / rel)
    _autonomy_with_admitting_gate(gov / "ops" / "autonomy")

    queue_file = tmp_path / "merge-queue.json"
    if present:
        queue_file.write_text(
            raw if raw is not None else json.dumps(queues if queues is not None else EMPTY_LIST),
            encoding="utf-8",
        )
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "gh-calls.txt"
    _gh_stub(bin_dir, events, calls, rules=rules, refs=refs, fail=fail)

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
            f'pr_number="{pr_number}"; pr_url="{"https://x/pull/12" if pr_number else ""}"',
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
        ["bash", "-c", script],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return {
        "rc": proc.returncode,
        "out": proc.stdout + proc.stderr,
        "pushes": len(counter.read_text().splitlines()) if counter.exists() else 0,
        "remote_moved": _git(origin, "rev-parse", f"refs/heads/{BRANCH}") != remote_before,
        "head_moved": _git(work, "rev-parse", "HEAD") != head_before,
        "gh_calls": calls.read_text().splitlines() if calls.exists() else [],
    }


# --- queue base: the timeline is read before the push ------------------------------------


def test_push_to_a_queued_pr_is_refused_before_pushing(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=QUEUED, remote="accept")
    assert result["rc"] != 0, result["out"]
    assert "queue" in result["out"].lower(), result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_moved"]
    assert not result["head_moved"]
    assert any(f"issues/{PR}/timeline" in call for call in result["gh_calls"]), result["gh_calls"]


def test_membership_on_a_later_timeline_page_is_seen(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=[*FILLER, *QUEUED], remote="accept")
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]


def test_a_dequeued_pr_pushes(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=[*FILLER, *DEQUEUED], remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["remote_moved"]


def test_an_unreadable_timeline_on_a_queue_base_refuses_the_publish(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=QUEUE_LIST, events=None, remote="accept")
    assert result["rc"] != 0, result["out"]
    assert "queue" in result["out"].lower(), result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_moved"]


def test_github_queued_refusal_fails_fast_with_that_reason(tmp_path: Path) -> None:
    """Fallback classifier: the push reached GitHub and was refused as queued."""
    result = _run(tmp_path, queues=QUEUE_LIST, events=DEQUEUED, remote="queued")
    assert result["rc"] != 0, result["out"]
    assert "queued for merging" in result["out"].lower(), result["out"]
    assert result["pushes"] == 1, result["out"]
    assert "recover" not in result["out"], result["out"]
    assert not result["head_moved"], "a queued refusal must not merge the base into the branch"


def test_a_first_publication_needs_no_queue_read(tmp_path: Path) -> None:
    """No open PR yet: nothing can be queued, so the push never depends on a GitHub read."""
    result = _run(tmp_path, queues=QUEUE_LIST, events=None, remote="accept", pr_number="")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1


# --- plain base: no read, behaviour unchanged ---------------------------------------------


def test_a_plain_base_pushes_with_no_github_read(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=EMPTY_LIST, events=None, remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["remote_moved"]
    assert result["gh_calls"] == []


def test_a_base_listed_for_another_repo_or_branch_is_plain(tmp_path: Path) -> None:
    other = {"queues": [{"repo": "x/y", "base": "main"}, {"repo": "o/r", "base": "release"}]}
    result = _run(tmp_path, queues=other, events=None, remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["gh_calls"] == []


def test_an_ordinary_rejection_still_takes_the_recovery_path(tmp_path: Path) -> None:
    """Non-queue behaviour is byte-identical: one recovery, then the bounded failure."""
    result = _run(tmp_path, queues=EMPTY_LIST, events=None, remote="reject")
    assert result["rc"] != 0
    assert result["pushes"] == 2, result["out"]
    assert "WARN: push rejected — recover 2/2" in result["out"], result["out"]
    assert "FAIL: git push failed after 2 attempts (no history rewrite)" in result["out"]
    assert result["gh_calls"] == []


def test_queue_repo_match_is_case_insensitive(tmp_path: Path) -> None:
    listed = {"queues": [{"repo": "O/R", "base": "main"}]}
    result = _run(tmp_path, queues=listed, events=QUEUED, remote="accept")
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert "queue" in result["out"].lower()


def test_a_different_base_letter_case_stays_plain(tmp_path: Path) -> None:
    listed = {"queues": [{"repo": "o/r", "base": "Main"}]}
    result = _run(tmp_path, queues=listed, events=QUEUED, remote="accept")
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["gh_calls"] == []


def test_a_missing_queue_file_is_a_named_refusal(tmp_path: Path) -> None:
    """R10-MISSING (CTO ruling, 2026-12-02): the list ships with the checkout, so its absence is
    a broken install, not "no queue". Ruled intent change: this replaces the former
    ``test_a_missing_queue_file_is_plain`` assertion (rc 0, one push), aligning the publisher
    with the merge gate, which fails closed on the same absence. The publish is refused before
    any push and any GitHub read, and the refusal names the file instead of a traceback."""
    result = _run(tmp_path, queues=None, events=None, remote="accept", present=False)
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0
    assert not result["remote_moved"]
    assert result["gh_calls"] == []
    assert "merge-queue.json" in result["out"], result["out"]
    assert "Traceback" not in result["out"], result["out"]


def test_a_malformed_queue_file_refuses_before_push(tmp_path: Path) -> None:
    result = _run(tmp_path, queues=None, events=None, remote="accept", raw="{")
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0


def test_a_case_insensitive_duplicate_refuses_before_push(tmp_path: Path) -> None:
    listed = {
        "queues": [
            {"repo": "O/R", "base": "main"},
            {"repo": "o/r", "base": "main"},
        ]
    }
    result = _run(tmp_path, queues=listed, events=DEQUEUED, remote="accept")
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0
    assert result["gh_calls"] == []


def test_an_invalid_branch_refuses_before_push(tmp_path: Path) -> None:
    listed = {"queues": [{"repo": "o/r", "base": "not a branch"}]}
    result = _run(tmp_path, queues=listed, events=None, remote="accept")
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0


def test_membership_that_appears_before_the_retry_refuses_the_second_push(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        queues=QUEUE_LIST,
        events=[DEQUEUED, QUEUED],
        remote="reject",
    )
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 1, result["out"]
    assert "queue" in result["out"].lower()

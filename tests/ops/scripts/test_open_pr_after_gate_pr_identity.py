"""MQ-e: an unknown open-PR identity fails closed (#1359 review comment 4765286854; rule 96 E6).

``open_pr_after_gate.sh`` looks the branch's open PR up over GraphQL, then over REST
(``pulls?head=``). When both fail, the publish used to read the empty ``pr_number`` as a first
publication and push with no merge-queue check. ``_resolve_open_pr`` now keeps three states:
``open``, ``none`` (REST answered with an empty list: a confirmed first publication, published
as before) and ``unknown`` (every lookup failed), which refuses before any push on every base.

Harness: the script's real top-level functions run in bash against a bare origin whose
pre-receive hook counts pushes. ``gh`` is a stub; ``gh_graphql`` is always refused, as on a
REST-only surface. The shipped (empty) merge-queue list makes every base a non-queue base.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "ops" / "scripts" / "open_pr_after_gate.sh"
BRANCH = "agent/x/lane"
OPEN_PR = [{"number": 7, "html_url": "https://github.com/o/r/pull/7"}]

GH_STUB = """#!/usr/bin/env python3
import sys
args = sys.argv[1:]
open(CALLS, "a").write(" ".join(args) + "\\n")
if args[:1] == ["api"] and "pulls?head=" in " ".join(args) and REST is not None:
    print(REST)
    sys.exit(0)
sys.exit("gh: HTTP 403: refused by the stub")
"""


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


def _functions() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    blocks = re.findall(r"^[A-Za-z_][A-Za-z0-9_]*\(\) \{\n.*?^\}\n", text, re.M | re.S)
    names = {b.split("(", 1)[0] for b in blocks}
    assert {"_resolve_open_pr", "_pr_field", "_push_with_bounded_recover"} <= names
    return "".join(blocks)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _publish(tmp_path: Path, rest: str | None) -> dict:
    """Run the lookup, then the push, for a branch the origin has never seen.

    ``rest`` is the body the REST ``pulls?head=`` lookup answers with; ``None`` makes it fail.
    """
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
    _git(work, "commit", "-q", "-m", "work")

    counter = tmp_path / "pushes.txt"
    hook = origin / "hooks" / "pre-receive"
    hook.write_text(f"#!/bin/sh\necho push >> '{counter}'\nexit 0\n", encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    gov = tmp_path / "gov"
    (gov / "ops" / "scripts").mkdir(parents=True)
    for rel in ("ops/scripts/lib", "ops/config", ".venv"):
        if (ROOT / rel).exists():
            (gov / rel).symlink_to(ROOT / rel)
    _autonomy_with_admitting_footprint(gov / "ops" / "autonomy")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    calls = tmp_path / "gh-calls.txt"
    stub = bin_dir / "gh"
    stub.write_text(
        GH_STUB.replace("CALLS", repr(str(calls))).replace("REST", repr(rest)), encoding="utf-8"
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)

    script = "\n".join(
        [
            "set -euo pipefail",
            _functions(),
            "gh_graphql() { return 1; }",
            'fetch_origin_branch() { git -C "$1" fetch -q origin '
            '"+refs/heads/$2:refs/remotes/origin/$2"; }',
            "_reattest_recovered_head() { return 0; }",
            "_prove_template() { return 0; }",
            f'WS="{work}"; GOV_ROOT="{gov}"; SCRIPT_DIR="{gov}/ops/scripts"',
            f'branch="{BRANCH}"; BASE_REF=main; owner=o; name=r; repo=o/r',
            "_resolve_open_pr",
            'echo "IDENTITY=${pr_identity} NUMBER=${pr_number} URL=${pr_url}"',
            "_push_with_bounded_recover",
        ]
    )
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    for key in ("L9_MERGE_QUEUE_FILE", "L9_STACK_PROBE_FILE", "pr_identity"):
        env.pop(key, None)
    proc = subprocess.run(
        ["bash", "-c", script], cwd=work, env=env, capture_output=True, text=True, timeout=120
    )
    out = proc.stdout + proc.stderr
    identity = re.search(r"IDENTITY=(\S*) NUMBER=(\S*) URL=(\S*)", out)
    return {
        "rc": proc.returncode,
        "out": out,
        "identity": identity.groups() if identity else None,
        "pushes": len(counter.read_text().splitlines()) if counter.exists() else 0,
        "remote_has_branch": bool(
            subprocess.run(
                ["git", "-C", str(origin), "rev-parse", "--verify", "-q", f"refs/heads/{BRANCH}"],
                capture_output=True,
            ).stdout.strip()
        ),
    }


def test_both_lookups_failing_refuses_before_any_push(tmp_path: Path) -> None:
    result = _publish(tmp_path, rest=None)
    assert result["identity"] == ("unknown", "", ""), result["out"]
    assert result["rc"] != 0, result["out"]
    assert result["pushes"] == 0, result["out"]
    assert not result["remote_has_branch"]
    assert "PR_IDENTITY_UNKNOWN" in result["out"], result["out"]


@pytest.mark.parametrize("rest", ["not json", '{"message": "Bad credentials"}'])
def test_an_unreadable_rest_answer_is_unknown_not_none(tmp_path: Path, rest: str) -> None:
    result = _publish(tmp_path, rest=rest)
    assert result["identity"] == ("unknown", "", ""), result["out"]
    assert result["pushes"] == 0, result["out"]


def test_a_confirmed_empty_lookup_is_a_first_publication_and_pushes(tmp_path: Path) -> None:
    result = _publish(tmp_path, rest="[]")
    assert result["identity"] == ("none", "", ""), result["out"]
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1
    assert result["remote_has_branch"]
    assert "PR_IDENTITY_UNKNOWN" not in result["out"]


def test_an_open_pr_found_over_rest_is_open(tmp_path: Path) -> None:
    result = _publish(tmp_path, rest=json.dumps(OPEN_PR))
    assert result["identity"] == ("open", "7", "https://github.com/o/r/pull/7"), result["out"]
    assert result["rc"] == 0, result["out"]
    assert result["pushes"] == 1

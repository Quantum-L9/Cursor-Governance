#!/usr/bin/env python3
"""Reproduce merge-blocking findings by script, from the check each finding carries.

A lane that reports a merge-blocking finding attaches a ``reproduction``: a check a machine
can run with no judgment. This script runs it on the frozen heads and writes the independent
verdict the audit needs, in place of a second lane re-reading the first one's work:

  command  run ARGV on REF through run_tests.py (cached per tree and command); the finding is
           reproduced when the result is EXPECT_RESULT and, if given, EXPECT_OUTPUT matches
           the log
  source   read PATH at REF; reproduced when PATTERN is PRESENT (or ABSENT), as EXPECT says

  observed == expected            -> REPRODUCED
  observed != expected            -> NOT_REPRODUCED
  the check could not be decided  -> INCONCLUSIVE (tree that will not build, missing file,
                                     bad pattern)

A finding with no ``reproduction`` gets no verdict: it stays blocking and the assembled audit
names it unverified (U-VERIFY-<id>).

  reproduce_findings.py --run-dir RUN [--clone CLONE] [--lane NAME]

One verdict per finding is kept in RUN/runs/verification/machine/<finding>.json, so lanes
finishing at different times never write the same file; a verdict is reused while the
finding's check and heads are unchanged. Without ``--lane`` the verdicts of every current
blocking finding are merged into RUN/lanes/verify-machine.json
(schemas/finding-verification.schema.json), which ``run_audit.py verify`` reads like any
verifier's file. ``machine`` judged no PR, so it may verify every finding.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
VERIFIER = "machine"
MACHINE_DIR = Path("runs") / "verification" / "machine"
SCHEMA = "l9.pr-audit.machine-verdict/v1"
# A ref outside the frozen set, a tree git cannot build, a command that cannot start: the check
# is undecided, never a crash and never a verdict either way.
UNDECIDED = (SystemExit, LookupError, ValueError, OSError, subprocess.SubprocessError)


def _run_tests():  # noqa: ANN202 - the module object
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("run_tests")


def clone_of(run: Path, clone: Path | None) -> Path | None:
    """The audited clone: the one given, else the one ``prepare`` recorded in the plan."""
    if clone is not None:
        return clone
    plan = run / "lanes.plan.json"
    recorded = json.loads(plan.read_text()).get("clone") if plan.is_file() else None
    return Path(recorded) if recorded else None


def blocking_findings(run: Path, lane: str | None = None) -> list[dict[str, Any]]:
    """Every merge-blocking finding of the run (or of one lane), parent findings included."""
    found: list[dict[str, Any]] = []
    for path in sorted((run / "lanes").glob("*.json")):
        if path.name.startswith("verify-") or (lane and path.stem != lane):
            continue
        found += json.loads(path.read_text()).get("findings", [])
    judgment = run / "judgment.json"
    if lane is None and judgment.is_file():
        found += json.loads(judgment.read_text()).get("parent_findings") or []
    unique = {f["id"]: f for f in found if f.get("merge_blocking") and f.get("id")}
    return [unique[k] for k in sorted(unique)]


def _heads(run: Path) -> dict[int, str]:
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    return {p["pr"]: p["head_sha"] for p in frozen["prs"]}


def digest(finding: dict[str, Any], heads: dict[int, str]) -> str:
    """What a verdict is bound to: the check, and the exact head of each PR of the finding."""
    bound = {
        "reproduction": finding.get("reproduction"),
        "heads": {str(n): heads.get(n) for n in sorted(finding.get("prs", []))},
    }
    return hashlib.sha256(json.dumps(bound, sort_keys=True).encode()).hexdigest()


def _command(run: Path, clone: Path, check: dict[str, Any]) -> tuple[str, str]:
    tests = _run_tests()
    try:
        path, record = tests.run_once(
            run, clone, check["ref"], list(check["argv"]), dict(check.get("env") or {})
        )
    except UNDECIDED as exc:
        return "INCONCLUSIVE", f"{check['ref']} could not be tested: {exc!r}"
    rel = path.relative_to(run).as_posix()
    cmd = shlex.join(check["argv"])
    seen = f"`{cmd}` on {check['ref']} (tree {record['tree_sha'][:12]}): {record['result']}, record {rel}"
    if record["result"] != check["expect_result"]:
        return "NOT_REPRODUCED", f"{seen}; the finding expects {check['expect_result']}"
    pattern = check.get("expect_output")
    if pattern:
        try:
            hit = re.search(pattern, (run / record["log_path"]).read_text(errors="replace"), re.M)
        except re.error as exc:
            return "INCONCLUSIVE", f"expect_output is not a valid pattern: {exc}"
        if not hit:
            return "NOT_REPRODUCED", f"{seen}; its output does not match /{pattern}/"
        seen += f"; output matches /{pattern}/"
    return "REPRODUCED", seen


def _source(run: Path, clone: Path, check: dict[str, Any]) -> tuple[str, str]:
    tests = _run_tests()
    try:
        mt = tests.scratch_clone(run, clone)
        target = tests.resolve(run, mt, check["ref"])
    except UNDECIDED as exc:
        return "INCONCLUSIVE", f"{check['ref']} could not be read: {exc!r}"
    at = target["commit_sha"] or target["tree_sha"]
    where = f"{check['path']}@{at[:12]} ({check['ref']})"
    text = tests.git(mt, "show", f"{at}:{check['path']}", check=False)
    if tests.git(mt, "cat-file", "-t", f"{at}:{check['path']}", check=False) != "blob":
        return "INCONCLUSIVE", f"{where} is not a file at that revision"
    try:
        present = re.search(check["pattern"], text, re.M) is not None
    except re.error as exc:
        return "INCONCLUSIVE", f"pattern is not valid: {exc}"
    observed = "PRESENT" if present else "ABSENT"
    seen = f"/{check['pattern']}/ is {observed} in {where}"
    if observed != check["expect"]:
        return "NOT_REPRODUCED", f"{seen}; the finding expects {check['expect']}"
    return "REPRODUCED", seen


KINDS = {"command": _command, "source": _source}


def reproduce(
    run: Path, clone: Path, finding: dict[str, Any], heads: dict[int, str]
) -> dict[str, Any]:
    """One finding's verdict, in finding-verification shape."""
    check = finding["reproduction"]
    verdict, seen = KINDS[check["kind"]](run, clone, check)
    return {
        "finding_id": finding["id"],
        "verdict": verdict,
        "evidence": [seen],
        "rationale": {
            "REPRODUCED": "The finding's own check, run by script on the frozen head, gave the result the finding reports.",
            "NOT_REPRODUCED": "The finding's own check, run by script on the frozen head, did not give the result the finding reports.",
            "INCONCLUSIVE": "The finding's own check could not be decided by script.",
        }[verdict],
        "pr_heads": [{"pr": n, "head_sha": heads[n]} for n in sorted(finding["prs"])],
    }


def run_all(run: Path, clone: Path | None, lane: str | None = None) -> dict[str, str]:
    """Reproduce every blocking finding that has a check and no current verdict.

    Returns finding id -> verdict, with ``UNCHECKED`` for a finding that carries no check.
    """
    tests = _run_tests()
    heads = _heads(run)
    out_dir = run / MACHINE_DIR
    states: dict[str, str] = {}
    todo: list[dict[str, Any]] = []
    for f in blocking_findings(run, lane):
        if not f.get("reproduction") or not set(f.get("prs", [])) <= set(heads):
            states[f["id"]] = "UNCHECKED"
            continue
        kept = out_dir / f"{f['id']}.json"
        if kept.is_file():
            doc = json.loads(kept.read_text())
            if doc.get("digest") == digest(f, heads):
                states[f["id"]] = doc["verification"]["verdict"]
                continue
        todo.append(f)
    if todo and clone is None:
        raise SystemExit(
            "FAIL: reproduce needs the audited clone: pass --clone PATH (prepare records it in "
            "lanes.plan.json for runs it starts)"
        )
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(f: dict[str, Any]) -> tuple[str, str]:
        verification = reproduce(run, clone, f, heads)  # type: ignore[arg-type]
        doc = {"schema": SCHEMA, "digest": digest(f, heads), "verification": verification}
        tmp = out_dir / f".{f['id']}.json.tmp"
        tmp.write_text(json.dumps(doc, indent=1))
        tmp.rename(out_dir / f"{f['id']}.json")
        return f["id"], verification["verdict"]

    if todo:
        with ThreadPoolExecutor(max_workers=min(len(todo), tests.slots())) as pool:
            states.update(pool.map(one, todo))
    return dict(sorted(states.items()))


def merge(run: Path) -> Path | None:
    """lanes/verify-machine.json from the current verdicts; removed when there are none."""
    heads = _heads(run)
    verifications = []
    for f in blocking_findings(run):
        kept = run / MACHINE_DIR / f"{f['id']}.json"
        if not f.get("reproduction") or not kept.is_file():
            continue
        doc = json.loads(kept.read_text())
        if doc.get("digest") == digest(f, heads):
            verifications.append(doc["verification"])
    out = run / "lanes" / f"verify-{VERIFIER}.json"
    if not verifications:
        out.unlink(missing_ok=True)
        return None
    out.write_text(
        json.dumps({"verifier_lane": VERIFIER, "verifications": verifications}, indent=1)
    )
    return out


def summary(states: dict[str, str]) -> str:
    counts: dict[str, int] = {}
    for verdict in states.values():
        counts[verdict] = counts.get(verdict, 0) + 1
    return ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "no merge-blocking findings"


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--clone", type=Path)
    ap.add_argument("--lane", help="reproduce only lanes/<LANE>.json's findings; merge nothing")
    args = ap.parse_args()
    states = run_all(args.run_dir, clone_of(args.run_dir, args.clone), args.lane)
    for fid, verdict in states.items():
        print(f"   {fid}: {verdict}")
    if not args.lane:
        merged = merge(args.run_dir)
        if merged:
            print(f"wrote {merged}")
    print(f"reproduction: {summary(states)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

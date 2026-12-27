#!/usr/bin/env python3
"""One entry point for an l9-pr-audit run: prepare, verify and finalize around the lanes.

  prepare   collect snapshots -> build change ledgers -> bind canonical authority
            -> materialize machine rows -> write lanes.plan.json
  (lanes)   run one semantic lane per PR (references/semantic-lane.md), tests through run_tests.py;
            each writes lanes/<lane>.json; the parent drafts judgment.json
  post-lane after that lane's file passes finalize --check --lane, post its P-rated
            finding threads (runs/threads/<lane>.plan.json / <lane>.posted.json)
  status    the next step the run directory still owes (exit 4 until every finding is posted)
  verify --plan
            write runs/verification/assignments.json: every merge-blocking finding,
            its exact heads, and the lanes that may not verify it
  (verifier) a lane that judged none of a finding's PRs reproduces it on the exact heads,
            into lanes/verify-<lane>.json
  verify    re-collect the heads, rebuild each census byte for byte (without the threads this
            audit posted), check the verdicts and write runs/verification/receipt.json (v2)
            and uncovered.json; a PR merged or closed meanwhile is SETTLED*, not a refusal
  finalize  validate lanes + judgment -> assemble audit.json -> derive -> validate
            -> build the bundle -> verify the bundle -> post any finding still without
            an open thread

Every artifact lives in --run-dir; nothing is written to the audited repository except
PR head refs fetched into the given clone.

Usage:
  run_audit.py prepare  --repo OWNER/NAME --clone PATH --run-dir DIR [--pr N ...] [--authority-root PATH]
                        [--law-file PATH ...]
  run_audit.py post-lane --run-dir DIR --lane NAME [--clone PATH] [--no-post]
  run_audit.py status   --run-dir DIR [--json] [--no-post]   # exit 0 only when DONE
  run_audit.py verify   --run-dir DIR [--clone PATH | --fresh-snapshots DIR] [--plan]
  run_audit.py finalize --run-dir DIR [--autoremediate 0|1] [--check [--lane NAME]]
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
PY = sys.executable
# The sibling modules this imports (assemble_audit, probe_facts, finding_threads) must not leave
# __pycache__ in the skill tree: the pack self-test refuses bytecode residue.
sys.dont_write_bytecode = True


def step(label: str, *cmd: str | Path, out: Path | None = None) -> str:
    print(f"== {label}", end="", flush=True)
    started = time.monotonic()
    result = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    print(f" ({time.monotonic() - started:.1f}s)", flush=True)
    if out is not None:
        out.write_text(result.stdout)
    if result.returncode != 0 and out is None:
        sys.stderr.write(result.stdout[-4000:] + result.stderr[-4000:])
        raise SystemExit(f"FAIL: {label} (exit {result.returncode})")
    return result.stdout


# Refusals of the canonical-authority verifier that the operator can repair locally, and how.
CANONICAL_REMEDIES = {
    "AUTHORITY_CHECKOUT_SHALLOW": "git -C {root} fetch --unshallow",
    # The verifier reads refs/remotes/origin/main; a single-branch clone of another branch lacks it.
    "AUTHORITY_MAIN_UNRESOLVED": "git -C {root} fetch origin main",
}


def canonical_warning(record: dict, authority_root: Path | None) -> str:
    """Say why global law is unbound, what that costs, and the repair, before any lane runs.

    An unbound authority is a designed outcome (law 28: a typed Unknown), so prepare goes on.
    But a run that starts unbound cannot reach CONVERGED or cite global law as CONFIRMED,
    so the operator must learn it now rather than after every lane has run.
    """
    reason = record.get("refusal_reason") or "UNKNOWN"
    root = str(authority_root) if authority_root else "<Quantum-L9/.github checkout>"
    lines = [
        f"WARNING: canonical authority {record.get('status')} ({reason}).",
        "  This run cannot reach CONVERGED or cite global law as CONFIRMED.",
    ]
    remedy = CANONICAL_REMEDIES.get(reason)
    if remedy:
        lines.append(f"  Repair, then re-run prepare: {remedy.format(root=root)}")
    else:
        lines.append("  See SKILL.md law 28 and integrations/CANONICAL_AUTHORITY_BINDING.yaml.")
    return "\n".join(lines)


def ledger_args(run: Path) -> list[str]:
    args: list[str] = []
    for path in sorted((run / "ledgers").glob("pr-*-ledger.json")):
        args += ["--change-ledger", str(path)]
    return args


def lane_plan(frozen: dict) -> list[dict]:
    """One lane per PR; stand-alone dependency-bot PRs share one lane.

    A stacked or overlapping PR still owes the merged_tree probe with its partners, named in
    ``merged_with``. ``stack_group`` is every PR connected to it through those edges (itself
    included, external partners too): the lanes of a group test ONE merged tree of the whole
    group, and run_tests.py runs it once for all of them. A lane judges one PR, so the lane
    of each partner may cross-verify it.
    """
    audited = {p["pr"] for p in frozen["prs"]}
    partners: dict[int, set[int]] = defaultdict(set)
    external: dict[int, set[int]] = defaultdict(set)
    for p in frozen["prs"]:
        for other in [p.get("stacked_on"), *(p.get("overlaps_with") or [])]:
            if other in audited and other != p["pr"]:
                partners[p["pr"]].add(other)
                partners[other].add(p["pr"])
        for other in [p.get("stacked_on_external"), *(p.get("stacked_under_external") or [])]:
            if other is not None:
                external[p["pr"]].add(other)
    edges = {n: partners[n] | external[n] for n in audited}
    for n in audited:
        for other in edges[n]:
            edges.setdefault(other, set()).add(n)
    group: dict[int, list[int]] = {}
    for n in sorted(edges):
        if n in group:
            continue
        seen, todo = {n}, [n]
        while todo:
            for other in edges[todo.pop()] - seen:
                seen.add(other)
                todo.append(other)
        for member in seen:
            group[member] = sorted(seen)
    lanes: list[dict] = []
    deps: list[int] = []
    for p in sorted(frozen["prs"], key=lambda x: x["pr"]):
        n = p["pr"]
        if not partners[n] and p.get("author", "").endswith("[bot]"):
            deps.append(n)
            continue
        lanes.append(
            {
                "lane": f"pr-{n}",
                "prs": [n],
                "merged_with": sorted(edges[n]),
                "stack_group": group[n] if len(group[n]) > 1 else [],
            }
        )
    if deps:
        lanes.append({"lane": "deps", "prs": deps, "merged_with": [], "stack_group": []})
    return sorted(lanes, key=lambda lane: lane["lane"])


TEST_ROOT = "tests"


def _changed_paths(snapshot: dict) -> list[str]:
    return sorted({f["path"] for f in snapshot["files"] if f.get("status") != "removed"})


def select_tests(clone: Path, commit: str, changed: list[str]) -> dict:
    """The tests a change touches, at COMMIT: what the quick profile runs.

    - every changed test file;
    - every test file under tests/ whose import lines name a changed module (its dotted path,
      or its file stem for script-style imports);
    - for a changed skill, its test directory tests/skills/<skill with - as _>/.
    Returns {"files": [...], "dirs": [...]}: dirs are the selection's parent directories, the
    breadth the deep profile runs by default.
    """
    listing = subprocess.run(
        ["git", "-C", str(clone), "ls-tree", "-r", "--name-only", commit, "--", TEST_ROOT],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    tests = [t for t in listing if t.endswith(".py") and Path(t).name.startswith("test_")]
    test_set = set(tests)
    selected = {p for p in changed if p in test_set}
    modules: set[str] = set()
    for path in changed:
        if not path.endswith(".py") or path in test_set:
            continue
        dotted = path[:-3].replace("/", ".")
        stem = Path(path).stem
        if stem == "__init__":
            modules.add(dotted.rsplit(".", 1)[0])
        else:
            modules |= {dotted, stem}
    for path in changed:
        parts = Path(path).parts
        if len(parts) > 1 and parts[0] == "skills":
            prefix = f"{TEST_ROOT}/skills/{parts[1].replace('-', '_')}/"
            selected |= {t for t in tests if t.startswith(prefix)}
    if modules:
        names = "|".join(re.escape(m) for m in sorted(modules))
        hits = subprocess.run(
            [
                "git",
                "-C",
                str(clone),
                "grep",
                "-l",
                "-E",
                "-e",
                rf"^[[:space:]]*(from|import)[[:space:]]+({names})(\.|[[:space:]]|$)",
                commit,
                "--",
                TEST_ROOT,
            ],
            capture_output=True,
            text=True,
        ).stdout.split()
        selected |= {h.split(":", 1)[1] for h in hits} & test_set
    files = sorted(selected)
    return {"files": files, "dirs": sorted({str(Path(f).parent) for f in files})}


def test_argv(paths: list[str]) -> list[str] | None:
    """The plan's test command over PATHS, run inside the extracted tree; None when empty."""
    return [PY, "-m", "pytest", "-q", *paths] if paths else None


def group_ref(group: list[int]) -> str:
    return "merged:" + "+".join(str(n) for n in sorted(group))


def tree_plan(
    lanes: list[dict],
    selection: dict[int, dict],
    profile: str,
    conflicts: dict[str, list[list[int]]] | None = None,
    head_tests: str = "run",
) -> dict[str, list[dict]]:
    """PR -> the trees its probes test and the command for each, as run_tests.py refs.

    HEAD_TESTS ``ci`` (the default of ``prepare``): CI already ran the PR's tests on its head,
    so the head entry is ``ci_owned`` and never warmed; the audit does not repeat CI. ``run``
    warms it, for a repository with no CI on the head.

    The head and base run the PR's own selection (files under quick, their directories under
    deep). A stacked or overlapping PR gets ONE merged entry, the merge of its whole
    ``stack_group``, running the union of the group's selections: every lane of the group asks
    for the same (tree, command) and run_tests.py executes it once. ``warm`` marks what
    ``prepare --warm`` runs before any lane starts.

    CONFLICTS (``group_conflicts``) names the groups whose whole-group merge does not merge
    cleanly, each with the PR pairs that conflict. Such a group's entry is kept, unrunnable,
    with ``merge_conflict``, and its lanes fall back to one pairwise ``merged:A+B`` per
    partner; a pair that itself conflicts carries ``merge_conflict`` too and is not warmed.
    """
    pick = "files" if profile == "quick" else "dirs"
    conflicts = conflicts or {}

    def union(prs: list[int]) -> list[str]:
        return sorted({path for m in prs for path in selection.get(m, {}).get(pick, [])})

    out: dict[str, list[dict]] = {}
    for lane in lanes:
        for n in lane["prs"]:
            own = selection[n][pick]
            entries = [
                {
                    "ref": f"pr/{n}",
                    "argv": test_argv(own),
                    "warm": head_tests == "run",
                    **({"ci_owned": True} if head_tests == "ci" else {}),
                },
                {"ref": f"base:{n}", "argv": test_argv(own), "warm": False},
            ]
            group = lane.get("stack_group") or []
            ref = group_ref(group) if group else None
            if ref and ref not in conflicts:
                entries.append({"ref": ref, "argv": test_argv(union(group)), "warm": True})
            elif ref:
                pairs = [sorted(pair) for pair in conflicts[ref]]
                entries.append(
                    {
                        "ref": ref,
                        "argv": test_argv(union(group)),
                        "warm": False,
                        "merge_conflict": {"conflicting_pairs": pairs},
                    }
                )
                for m in lane["merged_with"]:
                    pair = sorted((n, m))
                    entry = {
                        "ref": group_ref(pair),
                        "argv": test_argv(union(pair)),
                        "warm": pair not in pairs,
                    }
                    if pair in pairs:
                        entry["merge_conflict"] = {"conflicting_pairs": [pair]}
                    if entry["ref"] != ref:
                        entries.append(entry)
            out[str(n)] = entries
    return out


def group_conflicts(run: Path, clone: Path, lanes: list[dict]) -> dict[str, list[list[int]]]:
    """Group ref -> the PR pairs that conflict, for every stack group that does not merge cleanly.

    Read with ``git merge-tree`` in the run's scratch clone (RUN/work/mt), never in CLONE. A
    group whose fold conflicts while no single pair does is listed with no pairs.
    """
    tests = _run_tests()
    groups = {tuple(lane["stack_group"]) for lane in lanes if lane.get("stack_group")}
    if not groups:
        return {}
    mt = tests.scratch_clone(run, clone)

    def merges(prs: list[int]) -> bool:
        try:
            tests.resolve(run, mt, group_ref(prs))
        except SystemExit as exc:
            if "does not merge cleanly" in str(exc):
                return False
            raise
        return True

    out: dict[str, list[list[int]]] = {}
    for group in sorted(groups):
        if merges(list(group)):
            continue
        edges = {
            tuple(sorted((n, m)))
            for lane in lanes
            if tuple(lane.get("stack_group") or ()) == group
            for n in lane["prs"]
            for m in lane["merged_with"]
        }
        out[group_ref(list(group))] = [
            list(pair) for pair in sorted(edges) if not merges(list(pair))
        ]
    return out


def mark_ci_built(run: Path, clone: Path, trees: dict[str, list[dict]]) -> None:
    """Mark every merged entry whose tree IS a frozen head's tree ``ci_owned`` and unwarmed.

    A linear stack's merged tree is its top PR's head, which CI already built and tested:
    running it again would repeat CI. Only a merged tree no single head equals is the audit's
    to test. Read in the run's scratch clone, never in CLONE.
    """
    refs = sorted(
        {
            e["ref"]
            for entries in trees.values()
            for e in entries
            if e["ref"].startswith("merged:") and "merge_conflict" not in e
        }
    )
    if not refs:
        return
    tests = _run_tests()
    mt = tests.scratch_clone(run, clone)
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    head_tree = {
        tests.resolve(run, mt, f"pr/{p['pr']}")["tree_sha"]: p["pr"]
        for p in frozen["prs"] + frozen.get("external_prs", [])
    }
    same = {ref: head_tree.get(tests.resolve(run, mt, ref)["tree_sha"]) for ref in refs}
    for entries in trees.values():
        for e in entries:
            if same.get(e["ref"]) is not None:
                e["ci_owned"] = True
                e["same_tree_as_pr"] = same[e["ref"]]
                e["warm"] = False


def warm(run: Path, clone: Path, trees: dict[str, list[dict]]) -> None:
    """Run every warm (tree, command) pair once, at most run_tests.slots() at a time."""
    from concurrent.futures import ThreadPoolExecutor

    tests = _run_tests()
    jobs = {
        (e["ref"], tuple(e["argv"]))
        for entries in trees.values()
        for e in entries
        if e["warm"] and e["argv"]
    }
    for ref in sorted(
        {e["ref"] for entries in trees.values() for e in entries if "merge_conflict" in e}
    ):
        print(f"   warm {ref}: not run (does not merge cleanly; see trees[].merge_conflict)")

    def one(job: tuple[str, tuple[str, ...]]) -> str:
        ref, argv = job
        try:
            path, record = tests.run_once(run, clone, ref, list(argv))
        except SystemExit as exc:  # a tree that cannot be built, say
            return f"   warm {ref}: not run ({exc})"
        return f"   warm {ref}: {record['result']} in {record['duration_s']}s ({path.relative_to(run)})"

    if not jobs:
        return
    with ThreadPoolExecutor(max_workers=min(len(jobs), tests.slots())) as pool:
        for line in pool.map(one, sorted(jobs)):
            print(line)


def _run_tests():  # noqa: ANN202 - the module object
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("run_tests")


def next_steps(run: Path, authority_id: str) -> str:
    """The order prepare prints: lanes (each checks itself), judgment, close."""
    return (
        f"\nNext: run one semantic lane per planned lane, in parallel (references/semantic-lane.md) writing {run}/lanes/<lane>.json; "
        f"each rules every law seed {run}/law-seeds.json lists for its PRs (law_rulings), attaches a reproduction to every merge-blocking finding and hands back with "
        f"run_audit.py finalize --run-dir {run} --check --lane <lane>, which also reproduces that lane's blockers by script; "
        f"as each lane returns, run run_audit.py post-lane --run-dir {run} --lane <lane> (do not wait for the other lanes),\n"
        f"write {run}/judgment.json (schemas/judgment.schema.json: declare authority_id {authority_id} "
        "and at least one MUTATION_GUARD authority; "
        "cite every --law-file as an authority source),\n"
        f"then: run_audit.py close --run-dir {run}  (reproduce what is left, verify, finalize and post, in one command).\n"
        f"The audit is not finished until run_audit.py status --run-dir {run} prints DONE."
    )


def plan_summary(run: Path, frozen: dict, lanes: list[dict], trees: dict[str, list[dict]]) -> str:
    """What the parent needs to launch the lanes; every detail stays in lanes.plan.json."""
    law = run / "law-seeds.json"
    seeds = json.loads(law.read_text()).get("prs", {}) if law.is_file() else {}
    facts = {p["pr"]: p for p in frozen["prs"]}
    lines = [f"\nplan: {run / 'lanes.plan.json'} ({len(lanes)} lanes; launch them together)"]
    for lane in lanes:
        for n in lane["prs"]:
            row = seeds.get(str(n)) or {}
            count = len(row.get("seeds", [])) if isinstance(row, dict) else len(row)
            p = facts[n]
            conflict = any("merge_conflict" in e for e in trees.get(str(n), []))
            lines.append(
                f"  {lane['lane']}: #{n} {p['head_sha'][:12]}, {p.get('files', '?')} files, "
                f"{count} law seeds, {len(p.get('ci_failures') or [])} failing checks, "
                f"{p.get('unresolved_threads', 0)} open threads"
                + (f", tested with {lane['stack_group']}" if lane.get("stack_group") else "")
                + (", MERGE CONFLICT in its group" if conflict else "")
            )
    return "\n".join(lines)


def prepare(args: argparse.Namespace) -> None:
    run: Path = args.run_dir
    (run / "ledgers").mkdir(parents=True, exist_ok=True)
    (run / "lanes").mkdir(exist_ok=True)
    collect = [
        PY,
        SCRIPTS / "collect_snapshot.py",
        "--repo",
        args.repo,
        "--clone",
        args.clone,
        "--out",
        run,
    ]
    for n in args.pr:
        collect += ["--pr", str(n)]
    step("collect snapshots", *collect)
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    for p in frozen["prs"]:
        snap = json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())
        p["author"] = snap["author"]
        step(
            f"change ledger #{p['pr']}",
            PY,
            SCRIPTS / "build_change_ledger.py",
            "--snapshot",
            run / "snapshots" / f"pr-{p['pr']}.json",
            "--output",
            run / "ledgers" / f"pr-{p['pr']}-ledger.json",
        )
    verify = [PY, SCRIPTS / "verify_canonical_authority.py", "--mode", "admitted"]
    if args.authority_root:
        verify += ["--authority-root", args.authority_root]
    step("bind canonical authority", *verify, out=run / "canonical-binding.json")
    binding = json.loads((run / "canonical-binding.json").read_text())
    record = binding.get("canonical_authority_binding", binding)
    status = record.get("status")
    print(f"   canonical authority: {status}")
    if status != "ADMITTED_AND_CURRENT":
        print(canonical_warning(record, args.authority_root))
    # Canonical invariants are seeded only from an admitted binding; otherwise the global
    # layer stays a typed Unknown and the builder must not try to load its composed view.
    seed = (
        ["--canonical-binding", run / "canonical-binding.json"]
        if status == "ADMITTED_AND_CURRENT"
        else []
    )
    step(
        "materialize machine rows",
        PY,
        SCRIPTS / "build_audit_bundle.py",
        "--materialize-machine-rows",
        run / "machine-rows.json",
        "--authority-id",
        args.authority_id,
        *seed,
        *ledger_args(run),
    )
    # Law seeds before derived probes: a PR the census seeded nothing for is derived
    # law_conformance NOT_APPLICABLE only when a manifest exists (law_seeds.py).
    step(
        "law seeds",
        PY,
        SCRIPTS / "law_seeds.py",
        "--clone",
        args.clone,
        "--run-dir",
        run,
        *[x for f in args.law_file for x in ("--law-file", f)],
    )
    law_path = run / "law-seeds.json"
    law = json.loads(law_path.read_text()) if law_path.is_file() else None
    derived = probe_facts().plan(
        frozen,
        {
            p["pr"]: json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())
            for p in frozen["prs"]
        },
        {
            p["pr"]: json.loads((run / "ledgers" / f"pr-{p['pr']}-ledger.json").read_text())
            for p in frozen["prs"]
        },
        law,
    )
    (run / "derived-probes.json").write_text(json.dumps(derived, indent=1))
    lanes = lane_plan(frozen)
    selection = {
        p["pr"]: select_tests(
            args.clone,
            p["head_sha"],
            _changed_paths(json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())),
        )
        for p in frozen["prs"]
    }
    trees = tree_plan(
        lanes, selection, args.profile, group_conflicts(run, args.clone, lanes), args.head_tests
    )
    if args.head_tests == "ci":
        mark_ci_built(run, args.clone, trees)
    plan = {
        "canonical_status": status,
        "derived_not_applicable_probes": derived["prs"],
        "canonical_refusal_reason": record.get("refusal_reason"),
        "lanes": lanes,
        "profile": args.profile,
        "head_tests": args.head_tests,
        "test_selection": {str(n): sel for n, sel in selection.items()},
        "trees": trees,
        "tests": "Execute every test command with scripts/run_tests.py --run-dir RUN --clone "
        "CLONE --ref <ref> -- <argv>, using the argv listed under trees for that ref, and cite "
        "the record it prints in validation_runs[].test_run. Each (tree, command) runs once per "
        "run; another lane or the verifier asking for it reads the record, and run_tests.py "
        "caps how many commands execute at once, so launch every lane together. A stack group "
        "has one merged tree (merged:<every PR of the group>); an entry with merge_conflict "
        "does not merge and cannot be tested: report the conflict and use the pairwise entries "
        "listed beside it. head_tests ci: the audit does not repeat CI. An entry marked "
        "ci_owned is a tree CI already tested (a PR head, or a merged tree equal to one): do "
        "not run its suite again; its status is the PR's check runs in the snapshot. Spend "
        "test runs only on what CI cannot see: a merged tree no head equals, the PR's new tests "
        "on its base, and the probes you write. head_tests run: under the quick profile a lane "
        "runs at least test_selection.files on its head (it may widen, never narrow).",
        "verify": "Attach a reproduction (schemas/lane-findings.schema.json) to every "
        "merge_blocking finding: a command with its expected result, or a pattern in a file at "
        "an exact ref. scripts/reproduce_findings.py runs it on the frozen heads and writes the "
        "independent verdict (lanes/verify-machine.json); no verifier lane is started. "
        "finalize --check --lane reproduces a lane's own blockers as soon as it hands back; "
        "run_audit.py close reproduces the rest, writes the receipt and finalizes. A blocking "
        "finding with no reproduction stays blocking and is named unverified (U-VERIFY-<id>).",
        "clone": str(Path(args.clone).resolve()),
    }
    (run / "lanes.plan.json").write_text(json.dumps(plan, indent=1))
    print(plan_summary(run, frozen, lanes, trees))
    if args.warm:
        print("== warm the test-run cache")
        warm(run, args.clone, trees)
    print(next_steps(run, args.authority_id))


FINDING_ID = re.compile(r"\bF-[A-Za-z0-9][A-Za-z0-9_.-]*[A-Za-z0-9]")


def finding_authors(run: Path) -> dict[str, str]:
    """finding id -> the file that authored it (a lane file or judgment.json)."""
    authors: dict[str, str] = {}
    for path in sorted((run / "lanes").glob("*.json")):
        if path.name.startswith("verify-"):
            continue
        for finding in json.loads(path.read_text()).get("findings", []):
            authors[finding["id"]] = f"lanes/{path.name}"
    judgment = run / "judgment.json"
    if judgment.exists():
        for finding in json.loads(judgment.read_text()).get("parent_findings", []):
            authors[finding["id"]] = "judgment.json"
    return authors


def attribute(text: str, authors: dict[str, str]) -> str:
    """Group refusal lines by the file that must change, so each lane repairs its own."""
    groups: dict[str, list[str]] = defaultdict(list)
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("=="):
            continue
        owners = sorted({authors[f] for f in FINDING_ID.findall(line) if f in authors})
        groups[", ".join(owners) or "run (no single author)"].append(
            line if len(line) <= 400 else line[:400] + " ..."
        )
    return "\n".join(
        f"-- {owner} ({len(lines)})\n" + "\n".join(f"   {x}" for x in lines)
        for owner, lines in sorted(groups.items())
    )


def _reproduce():  # noqa: ANN202 - the module object
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("reproduce_findings")


def check_lane(run: Path, name: str, clone: Path | None = None) -> int:
    """finalize --check --lane NAME: every rule one lane file breaks, with no other lane.

    Reads lanes/NAME.json, the frozen set, the snapshots and judgment.json when it exists
    (without it, authority checks are skipped and said so). A lane that passes has its
    merge-blocking findings reproduced by script at once (reproduce_findings.py), one verdict
    file per finding under runs/verification/machine/; nothing else is written.
    """
    aa = _assembler()
    path = run / "lanes" / f"{name}.json"
    if not path.is_file():
        print(f"CHECK FAIL: no {path}")
        return 1
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    snaps = {
        p["pr"]: json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())
        for p in frozen["prs"]
    }
    judgment_path = run / "judgment.json"
    judgment = json.loads(judgment_path.read_text()) if judgment_path.is_file() else None
    ledgers = {
        n: json.loads(p.read_text())
        for n in snaps
        if (p := run / "ledgers" / f"pr-{n}-ledger.json").is_file()
    }
    errors = aa.validate_lane(
        json.loads(path.read_text()), frozen, snaps, judgment, True, ledgers, run
    )
    if errors:
        print(f"CHECK FAIL (lane {name}): {len(errors)} refusals in lanes/{name}.json")
        for line in errors:
            print(f"   {line}")
        return 1
    skipped = "" if judgment is not None else " (no judgment.json yet: authority ids not checked)"
    print(f"CHECK PASS (lane {name}){skipped}; the parent runs finalize --check for the whole run")
    # The lane's blockers are reproduced now, by script, while the other lanes still run.
    repro = _reproduce()
    where = repro.clone_of(run, clone)
    if where is None:
        print("   reproduction: not run (no clone recorded; pass --clone, or run close)")
        return 0
    try:
        states = repro.run_all(run, where, name)
    except SystemExit as exc:
        print(f"   reproduction: not run ({exc})")
        return 0
    for fid, verdict in states.items():
        print(f"   {fid}: {verdict}")
    print(f"   reproduction (lane {name}): {repro.summary(states)}")
    return 0


DUPLICATE_HELD = 5
THREAD_RECEIPTS = "runs/threads"


def _receipt_rows(path: Path) -> list[dict]:
    """The results of one thread receipt; none when nothing was posted to it."""
    if not path.is_file():
        return []
    try:
        return list(json.loads(path.read_text()).get("results", []))
    except (ValueError, AttributeError, TypeError) as exc:
        lane = path.name.removesuffix("posted.json").rstrip(".")
        again = f"run_audit.py post-lane --lane {lane}" if lane else "run_audit.py close"
        raise SystemExit(
            f"FAIL: {THREAD_RECEIPTS}/{path.name} is not a readable receipt ({exc}), so the comments "
            f"this run wrote cannot be told from others. Move it away and run {again} again: a "
            "finding that is already on its PR is then not posted twice, but its open thread "
            "counts as someone else's and withholds READY until it is resolved"
        ) from None


def _created_comments(folder: Path, threads: Any) -> set[str]:
    """Ids of the comments this run wrote, from every receipt in FOLDER."""
    return {
        str(row["comment_id"])
        for path in sorted(folder.glob("*posted.json"))
        for row in _receipt_rows(path)
        if row["state"] in threads.CREATED and row.get("comment_id")
    }


def _distinct(run: Path, name: str, threads: Any, mark: list[str] | None = None) -> set[str]:
    """Lane NAME's findings the parent marked ``--distinct``; MARK adds to them.

    The mark is kept in the run, so a later post-lane and close honour it too.
    """
    path = run / threads.THREADS_DIR / f"{name}.distinct.json"
    marked = set(json.loads(path.read_text())) if path.is_file() else set()
    if set(mark or []) - marked:
        marked |= set(mark or [])
        path.write_text(json.dumps(sorted(marked)))
    return marked


def _posted_twins(run: Path, lane: dict, threads: Any) -> list[tuple[str, str, str, str]]:
    """This lane's findings that cite the exact line of a finding another lane has on a PR.

    Only a finding that is on its PR holds another, so of two lanes that report one defect the
    first posts. An open thread this run did not write is not that finding: another audit's ids
    restart too. One of this lane's whose id has an open thread, or that the parent marked
    distinct, is past the question. A lane with nothing on a PR is not read: its file may be half
    written.
    """
    out = run / threads.THREADS_DIR
    own = _created_comments(out, threads)

    def on_pr(receipt: str, *, written: bool = False) -> set[str]:
        rows = [r for r in _receipt_rows(out / receipt) if r["state"] in threads.ON_PR]
        return {
            str(r["finding_id"]) for r in rows if not written or str(r.get("comment_id")) in own
        }

    others = []
    for path in sorted((run / "lanes").glob("*.json")):
        if path.name.startswith("verify-") or path.stem == lane["lane"]:
            continue
        done = on_pr(f"{path.stem}.posted.json", written=True)
        if not done:
            continue
        try:
            doc = json.loads(path.read_text())
            findings = [f for f in doc["findings"] if f["id"] in done]
        except (ValueError, KeyError, TypeError):
            print(
                f"nothing posted: lanes/{path.name} cannot be read and that lane has findings on "
                "a PR, so a duplicate of one cannot be ruled out. Run this again when it is repaired"
            )
            raise SystemExit(DUPLICATE_HELD) from None
        others.append({"lane": path.stem, "findings": findings})
    name = lane["lane"]
    past = on_pr(f"{name}.posted.json") | on_pr("posted.json") | _distinct(run, name, threads)
    return [t for t in threads.shared_lines(lane, others) if t[0] not in past]


def _twin_text(twin: tuple[str, str, str, str]) -> str:
    mine, other, theirs, at = twin
    return f"possible duplicate: {mine} and {theirs} (lane {other}) both cite {at}"


def _held(run: Path, threads: Any) -> dict[str, str]:
    """Finding id -> why close leaves it unposted: whatever post-lane holds, in every lane."""
    semantic, _ = _lanes(run)
    return {
        twin[0]: f"held, {_twin_text(twin)}; drop it from lanes/{lane['lane']}.json, or run "
        f"post-lane --lane {lane['lane']} --distinct {twin[0]}"
        for lane in semantic
        for twin in _posted_twins(run, lane, threads)
    }


def _post(doc: dict, path: Path, threads: Any, held: list[dict] | None = None) -> None:
    """Post DOC, write its receipt to PATH and report it; exit 3 when a finding has no thread.

    HELD are the rows of findings the caller left out of DOC. The receipt is on disk before the
    first comment and after each one, so a post that dies leaves every comment it made and still
    reads as unfinished. It is replaced whole each time: another lane may be reading it. One
    process at a time posts to a receipt: the lane and the parent both post the lane, and the
    second must see the first one's comments and rows. The lock goes with the process.
    """
    with path.with_name(f".{path.name}.lock").open("w") as held_by:
        fcntl.flock(held_by, fcntl.LOCK_EX)
        _post_locked(doc, path, threads, held)


def _post_locked(doc: dict, path: Path, threads: Any, held: list[dict] | None) -> None:
    receipts = [p for p in sorted(path.parent.glob("*posted.json")) if p != path] + [path]
    attempts = {
        (r["finding_id"], r["pr"]): {k: r[k] for k in ("attempt", "identity") if k in r}
        for p in receipts
        for r in _receipt_rows(p)
        if "attempt" in r
    }
    rows = {
        key: {"finding_id": key[0], "pr": key[1], "p": t["p"], "state": "NOT_POSTED"}
        | {"detail": "the post stopped before this finding"}
        | attempts.get(key, {})
        for t in doc["threads"]
        for key in [(t["finding_id"], t["pr"])]
    }
    lock = threading.Lock()

    def save() -> dict:
        receipt = {"schema": threads.POSTED_SCHEMA}
        receipt |= {k: doc[k] for k in ("repository", "audit_id")}
        receipt["results"] = [*rows.values(), *(held or [])]
        receipt = threads.keep_created(receipt, _receipt_rows(path))
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(receipt, indent=1))
        tmp.replace(path)
        return receipt

    def record(row: dict) -> None:
        with lock:
            rows[(row["finding_id"], row["pr"])] = row
            save()

    save()
    posted = threads.post(doc, threads.GhRestClient(), record, attempts)
    states: dict[str, int] = defaultdict(int)
    for r in [*posted["results"], *(held or [])]:
        states[r["state"]] += 1
    receipt = save()
    print("findings posted: " + ", ".join(f"{k} {v}" for k, v in sorted(states.items())))
    own = _created_comments(path.parent, threads)
    for r in receipt["results"]:
        if r["state"] in {"NOT_POSTED", "ERROR"}:
            print(f"  {r['finding_id']} on #{r['pr']}: {r['state']}: {r.get('detail')}")
        elif str(r.get("comment_id")) not in own:
            print(
                f"  {r['finding_id']} on #{r['pr']}: comment {r.get('comment_id')}, which this run "
                "did not write, already carries this id and is open; nothing posted"
            )
    if not threads.complete(receipt):
        raise SystemExit(3)


def post_lane(args: argparse.Namespace) -> None:
    """Check one lane, reproduce its blockers, then post that lane's finding threads.

    The GitHub write is still only ``finding_threads.py``. Close stays the catch-up for
    parent findings and any lane that did not post; ``ALREADY_OPEN`` makes a second post
    a no-op. ``--no-post`` or ``L9_PR_AUDIT_NO_POST=1`` writes the plan and posts nothing.
    """
    run: Path = args.run_dir
    name: str = args.lane
    code = check_lane(run, name, getattr(args, "clone", None))
    if code:
        raise SystemExit(code)
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    threads = importlib.import_module("finding_threads")
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    snaps = {
        p["pr"]: json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())
        for p in frozen["prs"]
    }
    lane = json.loads((run / "lanes" / f"{name}.json").read_text())
    doc = threads.plan_lane(lane, frozen, snaps, run / threads.MACHINE_DIR)
    out = run / threads.THREADS_DIR
    out.mkdir(parents=True, exist_ok=True)
    _distinct(run, name, threads, args.distinct)
    twins = _posted_twins(run, lane, threads)
    if twins:
        for twin in twins:
            print(_twin_text(twin))
        print(
            "nothing posted for this lane. Read both: if they are one defect, drop yours from "
            f"lanes/{name}.json (and move what it adds to the other); if they are two, run "
            "post-lane again with --distinct FINDING_ID"
        )
        raise SystemExit(DUPLICATE_HELD)
    plan_path = out / f"{name}.plan.json"
    plan_path.write_text(json.dumps(doc, indent=1))
    if args.no_post or os.environ.get("L9_PR_AUDIT_NO_POST") == "1":
        print(f"findings: {len(doc['threads'])} threads planned, not posted ({plan_path})")
        return
    _post(doc, out / f"{name}.posted.json", threads)


STATUS_INCOMPLETE = 4


def _receipt_complete(path: Path, threads: Any) -> bool:
    if not path.is_file():
        return False
    try:
        return bool(threads.complete(json.loads(path.read_text())))
    except (ValueError, KeyError, TypeError):
        return False


def run_status(run: Path, *, no_post: bool = False) -> dict[str, Any]:
    """The first step this run directory still owes, read from its files; writes nothing.

    An audit is finished only when the close's thread receipt is complete: every finding of
    the assembled audit has an open thread on its PR. Until then the answer names the next
    command, so a parent agent (or a resumed session) never mistakes a half-run for an end.
    ``no_post`` (the harness mode) accepts a thread plan in place of a posted receipt.
    """
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    threads = importlib.import_module("finding_threads")
    out = run / threads.THREADS_DIR

    def posted(prefix: str) -> bool:
        """``<prefix>posted.json`` is complete, or, under no_post, ``<prefix>plan.json`` exists."""
        if _receipt_complete(out / f"{prefix}posted.json", threads):
            return True
        return no_post and (out / f"{prefix}plan.json").is_file()

    def owe(step_name: str, command: str, **extra: Any) -> dict[str, Any]:
        return {"status": "INCOMPLETE", "next": step_name, "command": command, **extra}

    plan_path = run / "lanes.plan.json"
    if not plan_path.is_file():
        return owe("prepare", "run_audit.py prepare --repo OWNER/NAME --clone PATH --run-dir RUN")
    if (run / "audit.json").is_file() and posted(""):
        return {"status": "DONE", "next": None, "command": None}
    names = [str(lane["lane"]) for lane in json.loads(plan_path.read_text()).get("lanes") or []]
    missing = [n for n in names if not (run / "lanes" / f"{n}.json").is_file()]
    if missing:
        return owe(
            "lanes",
            "run one semantic lane per missing lane (references/semantic-lane.md)",
            lanes=missing,
        )
    unposted = [n for n in names if not posted(f"{n}.")]
    if unposted:
        return owe(
            "post-lane",
            " ; ".join(f"run_audit.py post-lane --run-dir RUN --lane {n}" for n in unposted),
            lanes=unposted,
        )
    if not (run / "judgment.json").is_file():
        return owe("judgment", "write RUN/judgment.json (schemas/judgment.schema.json)")
    return owe("close", "run_audit.py close --run-dir RUN")


def status(args: argparse.Namespace) -> None:
    """Print the next step a run owes; exit 0 only when the audit is DONE."""
    no_post = args.no_post or os.environ.get("L9_PR_AUDIT_NO_POST") == "1"
    doc = run_status(args.run_dir, no_post=no_post)
    if args.json:
        print(json.dumps(doc, indent=1))
    elif doc["status"] == "DONE":
        print("status: DONE (every finding has an open thread on its PR)")
    else:
        lanes = f" [{', '.join(doc['lanes'])}]" if doc.get("lanes") else ""
        print(f"status: INCOMPLETE; next: {doc['next']}{lanes}\n  {doc['command']}")
    if doc["status"] != "DONE":
        raise SystemExit(STATUS_INCOMPLETE)


def check(run: Path) -> int:
    """finalize --check: assemble, derive and validate a copy; the run directory is untouched.

    A lane can learn every rule its file breaks before the parent finalizes, with each
    refusal attributed to the file that must change.
    """
    authors = finding_authors(run)
    with tempfile.TemporaryDirectory(prefix="l9-pr-audit-check-") as tmp:
        copy = Path(tmp) / "run"
        # work/ is run_tests.py's cache of checked-out trees: no check stage reads it, and a
        # tree's dangling symlinks (or its size) must not stop the copy.
        shutil.copytree(
            run,
            copy,
            ignore=lambda d, names: [
                n for n in names if n == "bundle" or (Path(d) == Path(run) and n == "work")
            ],
        )
        ledgers = ledger_args(copy)
        stages = [
            ("assemble", [SCRIPTS / "assemble_audit.py", "--run-dir", copy]),
            (
                "derive",
                [
                    SCRIPTS / "build_audit_bundle.py",
                    "--audit",
                    copy / "audit.json",
                    "--derive",
                    copy / "audit.json",
                    *ledgers,
                ],
            ),
            (
                "validate",
                [
                    SCRIPTS / "build_audit_bundle.py",
                    "--audit",
                    copy / "audit.json",
                    *ledgers,
                    "--validate-only",
                ],
            ),
        ]
        for label, cmd in stages:
            done = subprocess.run([PY, *map(str, cmd)], capture_output=True, text=True)
            if done.returncode != 0:
                text = (done.stdout + "\n" + done.stderr).replace(str(copy), str(run))
                print(f"CHECK FAIL at {label}:\n{attribute(text, authors)}")
                return 1
    print(f"CHECK PASS: {run} assembles, derives and validates; run finalize to build the bundle")
    return 0


VERIFY_DIR = Path("runs") / "verification"
RECEIPT_SCHEMA = "l9.pr-audit.verification-run-receipt/v2"
PLAN_SCHEMA = "l9.pr-audit.verification-assignments/v1"
PLAN_NAME = "assignments.json"
PRODUCER = "run_audit.py verify"
VERDICT_RANK = {"REPRODUCED": 2, "NOT_REPRODUCED": 1, "INCONCLUSIVE": 0}
JOB_ID = re.compile(r"actions/jobs/(\d+)")


def probe_facts():  # noqa: ANN201 - the module object
    """probe_facts, imported from the skill's scripts directory."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("probe_facts")


def _assembler():  # noqa: ANN202 - the module object
    """assemble_audit, imported so verify uses the assembler's own definitions."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("assemble_audit")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _lanes(run: Path) -> tuple[list[dict], list[tuple[Path, dict]]]:
    """(semantic lane documents, (path, verify document) pairs) from lanes/."""
    semantic, verify_docs = [], []
    for path in sorted((run / "lanes").glob("*.json")):
        doc = json.loads(path.read_text())
        if path.name.startswith("verify-"):
            verify_docs.append((path, doc))
        else:
            semantic.append(doc)
    return semantic, verify_docs


def _verify_digests(run: Path) -> dict[str, str]:
    return {p.name: _sha256(p) for p in sorted((run / "lanes").glob("verify-*.json"))}


def _test_run_digests(run: Path) -> dict[str, str]:
    """Every run_tests.py record a lane cites -> its sha256 (None-safe: a missing one is "")."""
    semantic, _ = _lanes(run)
    cited = {
        entry["test_run"]
        for doc in semantic
        for rec in doc["prs"]
        for entry in rec.get("validation_runs", [])
        if entry.get("test_run")
    }
    return {rel: _sha256(run / rel) if (run / rel).is_file() else "" for rel in sorted(cited)}


def required_verifications(run: Path) -> dict[str, list[int]]:
    """Merge-blocking finding id -> its PRs: what needs an independent verdict."""
    semantic, _ = _lanes(run)
    judgment = json.loads((run / "judgment.json").read_text())
    return _assembler().blocking_findings(semantic, judgment)


def write_verification_plan(run: Path) -> dict:
    """runs/verification/assignments.json: each blocking finding to reproduce, and by whom.

    A lane may never verify a PR it judged, so the eligible verifiers of a finding are the
    lanes whose PRs do not intersect it. Each finding goes to the eligible lane with the fewest
    findings so far (ties by name), so the parent can continue that lane, with its context, to
    reproduce it. verifier_lane null means no lane is eligible: start a fresh verifier.
    """
    semantic, _ = _lanes(run)
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    heads = {p["pr"]: p["head_sha"] for p in frozen["prs"]}
    judged = {doc["lane"]: sorted({p["pr"] for p in doc["prs"]}) for doc in semantic}
    authors = {f["id"]: doc["lane"] for doc in semantic for f in doc["findings"]}
    load: dict[str, int] = dict.fromkeys(judged, 0)
    # A finding that carries a reproduction goes to ``machine`` (reproduce_findings.py): a
    # script that judged no PR and needs no lane.
    scripted = {f["id"] for f in _reproduce().blocking_findings(run) if f.get("reproduction")}
    findings = []
    for fid, prs in required_verifications(run).items():
        eligible = sorted(
            (lane for lane, mine in judged.items() if not set(prs) & set(mine)),
            key=lambda lane: (load[lane], lane),
        )
        verifier = eligible[0] if eligible else None
        if fid in scripted:
            verifier = "machine"
        elif verifier is not None:
            load[verifier] += 1
        findings.append(
            {
                "finding_id": fid,
                "prs": prs,
                "heads": {str(n): heads[n] for n in prs},
                "author_lane": authors.get(fid, "parent"),
                "verifier_lane": verifier,
            }
        )
    doc = {
        "schema": PLAN_SCHEMA,
        "judgment_sha256": _sha256(run / "judgment.json"),
        "findings": findings,
        "ineligible": judged,
        "how": "verifier_lane machine: reproduced by scripts/reproduce_findings.py from the "
        "finding's own reproduction; run_audit.py verify (or close) does it, no lane is needed. "
        "A finding listed with another verifier carries no reproduction: it stays blocking and "
        "unverified (U-VERIFY-<id>) unless that verifier is used. Continue each named verifier_lane (it keeps its context) with its findings; "
        "start one fresh verifier for the findings whose verifier_lane is null. Reproduce each "
        "finding on the exact heads listed and record one verdict per finding in "
        "lanes/verify-<lane>.json (REPRODUCED, NOT_REPRODUCED or INCONCLUSIVE, with "
        "pr_heads equal to the finding's prs). A lane never verifies a PR it judged "
        "(ineligible). Name a hosted job as actions/jobs/<id>, or set observed_head_sha, when "
        "the evidence came from hosted CI.",
    }
    out = run / VERIFY_DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / PLAN_NAME).write_text(json.dumps(doc, indent=1))
    return doc


def _fresh_snapshots(args: argparse.Namespace, run: Path, frozen: dict, tmp: Path) -> Path:
    if args.fresh_snapshots:
        return args.fresh_snapshots
    clone = _reproduce().clone_of(run, args.clone)
    if clone is None:
        raise SystemExit(
            "FAIL: verify needs --clone PATH (to re-collect the heads) or --fresh-snapshots DIR"
        )
    cmd = [
        PY,
        SCRIPTS / "collect_snapshot.py",
        "--repo",
        frozen["repository"],
        "--clone",
        clone,
        "--out",
        tmp,
        "--allow-settled",
    ]
    for p in frozen["prs"]:
        cmd += ["--pr", str(p["pr"])]
    step("re-collect snapshots at the frozen heads", *cmd)
    return tmp / "snapshots"


def _settled(snaps: Path) -> dict[int, dict]:
    """PRs that were no longer open at re-collection (collect_snapshot.py --allow-settled)."""
    path = snaps.parent / "settled.json"
    return {row["pr"]: row for row in json.loads(path.read_text())} if path.is_file() else {}


def own_threads(run: Path) -> tuple[dict[str, str], dict[str, str]]:
    """The comments this run wrote, id -> "F-1-1 on #1", split in two: (reported, withdrawn).

    Reported: the audit still has that finding on that PR, so the thread repeats what the audit
    says. Withdrawn: a lane dropped it, moved it to another PR or gave its id to another defect
    (``same_finding``), so an open thread says something the audit does not. A thread a receipt only found open is in neither: another audit, or a
    copied marker, can carry the same finding id.
    """
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    threads = importlib.import_module("finding_threads")
    semantic, _ = _lanes(run)
    parent = json.loads((run / "judgment.json").read_text()).get("parent_findings") or []
    findings = [f for doc in semantic for f in doc["findings"]] + parent
    audited = {
        (f["id"], n): threads.identity(f.get("title"), f.get("expected"), f.get("observed"))
        for f in findings
        for n in f["prs"]
    }
    reported: dict[str, str] = {}
    withdrawn: dict[str, str] = {}
    for path in sorted((run / threads.THREADS_DIR).glob("*posted.json")):
        for row in _receipt_rows(path):
            if row["state"] in threads.CREATED and row.get("comment_id"):
                now = audited.get((row["finding_id"], row["pr"]))
                known = now is not None and threads.same_finding(row.get("identity"), now)
                (reported if known else withdrawn)[str(row["comment_id"])] = (
                    f"{row['finding_id']} on #{row['pr']}"
                )
    return reported, withdrawn


def without_own_threads(run: Path, n: int, fresh: Path, own: set[str], out: Path) -> Path:
    """The fresh snapshot of PR N without this run's own threads (OWN, their comment ids).

    The ledger seeds a row per review thread, so posting the audit's own findings would make
    every later rebuild differ and withhold READY from each PR that has a finding. A thread
    that was already in the frozen snapshot, or that anyone else opened, stays: it is new
    information the rebuild must show. So does an open one whose finding the audit has withdrawn,
    which the caller keeps out of OWN: it contradicts the audit until someone resolves it.
    """
    doc = json.loads(fresh.read_text())
    frozen = json.loads((run / "snapshots" / f"pr-{n}.json").read_text())
    known = {t["thread_id"] for t in frozen.get("review_threads") or []}
    kept = [
        t
        for t in doc.get("review_threads") or []
        if t["thread_id"] in known or not own & {str(c) for c in t.get("comment_ids") or []}
    ]
    if len(kept) == len(doc.get("review_threads") or []):
        return fresh
    doc["review_threads"] = kept
    out.write_text(json.dumps(doc))
    return out


def _job_head(repo: str, job: str) -> str | None:
    done = subprocess.run(
        ["gh", "api", "--method", "GET", f"repos/{repo}/actions/jobs/{job}", "--jq", ".head_sha"],
        capture_output=True,
        text=True,
    )
    return done.stdout.strip() if done.returncode == 0 and done.stdout.strip() else None


def verify(args: argparse.Namespace) -> None:
    run: Path = args.run_dir
    if not (run / "judgment.json").is_file():
        raise SystemExit("FAIL: write judgment.json before verify (its reconcile decides blockers)")
    if args.plan:
        doc = write_verification_plan(run)
        by_lane: dict[str, int] = defaultdict(int)
        for item in doc["findings"]:
            by_lane[item["verifier_lane"] or "(fresh verifier)"] += 1
        print(
            f"verification plan: {run / VERIFY_DIR / PLAN_NAME} "
            f"({len(doc['findings'])} merge-blocking findings to reproduce independently: "
            + ", ".join(f"{lane} {n}" for lane, n in sorted(by_lane.items()))
            + ")"
        )
        return
    # Reproduce by script every blocking finding that carries a check and has no current
    # verdict (lanes that checked themselves already have theirs), then read them as a verifier.
    repro = _reproduce()
    states = repro.run_all(run, repro.clone_of(run, args.clone))
    repro.merge(run)
    print(f"== reproduce merge-blocking findings by script: {repro.summary(states)}")
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    heads = {p["pr"]: p["head_sha"] for p in frozen["prs"]}
    prs = sorted(heads)
    required = required_verifications(run)
    census: dict[str, str] = {}
    stale: list[dict] = []
    rejected: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="l9-pr-audit-verify-") as tmp_name:
        tmp = Path(tmp_name)
        snaps = _fresh_snapshots(args, run, frozen, tmp)
        settled = _settled(snaps)
        reported, withdrawn = own_threads(run)
        for n in prs:
            if n in settled:
                # Merged or closed while the audit ran: its head can no longer move, so where it
                # ended decides. No rebuild: what it merged as is not the audit's to re-observe.
                if settled[n]["head_sha"] != heads[n]:
                    census[str(n)] = "SETTLED_MOVED"
                else:
                    census[str(n)] = "SETTLED" if settled[n].get("merged") else "SETTLED_CLOSED"
                continue
            fresh = snaps / f"pr-{n}.json"
            head = json.loads(fresh.read_text()).get("head_sha") if fresh.is_file() else None
            if head != heads[n]:
                census[str(n)] = "STALE"
                stale.append(
                    {
                        "pr": n,
                        "reason": f"re-collected head {head} is not the frozen head {heads[n]}",
                    }
                )
                continue
            unresolved = {
                str(c)
                for t in json.loads(fresh.read_text()).get("review_threads") or []
                if not t.get("is_resolved")
                for c in t.get("comment_ids") or []
            }
            contradicts = unresolved & set(withdrawn)
            for comment in sorted(contradicts):
                print(
                    f"open thread {comment} ({withdrawn[comment]}) is this run's, but its audit no "
                    "longer reports that: resolve the thread, or restore the finding"
                )
            own = (set(reported) | set(withdrawn)) - contradicts
            fresh = without_own_threads(run, n, fresh, own, tmp / f"pr-{n}-fresh.json")
            out = tmp / f"pr-{n}-ledger.json"
            done = subprocess.run(
                [
                    PY,
                    str(SCRIPTS / "build_change_ledger.py"),
                    "--snapshot",
                    str(fresh),
                    "--output",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            frozen_ledger = run / "ledgers" / f"pr-{n}-ledger.json"
            same = done.returncode == 0 and out.read_bytes() == frozen_ledger.read_bytes()
            # The rebuild re-reads CI failures and review threads at the head: a byte-identical
            # ledger re-observes every mechanical row it seeded.
            census[str(n)] = "REBUILT_IDENTICAL" if same else "DIFFERS"
    semantic, verify_docs = _lanes(run)
    judged = {doc["lane"]: {p["pr"] for p in doc["prs"]} for doc in semantic}
    verdicts: dict[str, dict] = {}
    for path, doc in verify_docs:
        lane = doc["verifier_lane"]
        if path.name != f"verify-{lane}.json":
            # The file names the verifier; a different name inside would point the exclusion
            # at another lane's PRs. Every verdict in it is refused.
            for i, v in enumerate(doc.get("verifications", [])):
                rejected.append(
                    {
                        "where": f"{path.name} verifications[{i}]",
                        "finding_id": v.get("finding_id"),
                        "reason": f"declares verifier_lane {lane!r}; the file must be verify-{lane}.json",
                    }
                )
            continue
        for i, v in enumerate(doc.get("verifications", [])):
            where = f"{path.name} verifications[{i}]"
            fid = v["finding_id"]
            bound = {h["pr"]: h["head_sha"] for h in v["pr_heads"]}
            if any(heads.get(n) != h for n, h in bound.items()):
                rejected.append(
                    {"where": where, "finding_id": fid, "reason": "not bound to the frozen heads"}
                )
                continue
            own = sorted(set(bound) & judged.get(lane, set()))
            if own:
                rejected.append(
                    {
                        "where": where,
                        "finding_id": fid,
                        "reason": f"lane {lane} judged PR {own}; it cannot verify it",
                    }
                )
                continue
            observed = v.get("observed_head_sha")
            job = JOB_ID.search(" ".join(v["evidence"]))
            if observed is None and job and not args.offline:
                observed = _job_head(frozen["repository"], job.group(1))
            if observed is not None and observed not in bound.values():
                stale.append(
                    {
                        "where": where,
                        "finding_id": fid,
                        "reason": f"observed {observed}, not a frozen head {sorted(bound.values())}",
                    }
                )
                continue
            # The strongest verdict wins whatever the file order: REPRODUCED over
            # NOT_REPRODUCED over INCONCLUSIVE, the order the assembler's set rule implies.
            if fid not in verdicts or (
                VERDICT_RANK[v["verdict"]] > VERDICT_RANK[verdicts[fid]["verdict"]]
            ):
                verdicts[fid] = {
                    "verdict": v["verdict"],
                    "verifier_lane": lane,
                    "head_sha": sorted(bound.values())[0],
                }
    decided = {"REPRODUCED", "NOT_REPRODUCED"}
    missing = sorted(fid for fid in required if verdicts.get(fid, {}).get("verdict") not in decided)
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "produced_by": PRODUCER,
        "judgment_sha256": _sha256(run / "judgment.json"),
        "verify_sha256": _verify_digests(run),
        "test_runs": _test_run_digests(run),
        "head_by_pr": {str(n): heads[n] for n in prs},
        "census": census,
        "settled": [settled[n] for n in sorted(settled) if n in heads],
        "own_threads": reported,
        "verdicts": {fid: verdicts[fid] for fid in sorted(verdicts) if fid in required},
        "missing_verdicts": missing,
        "stale": stale,
        "rejected": rejected,
    }
    uncovered = {
        "missing_verdicts": missing,
        "stale": stale,
        "rejected": rejected,
        "census": {n: s for n, s in census.items() if s not in ("REBUILT_IDENTICAL", "SETTLED")},
    }
    out = run / VERIFY_DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=1))
    (out / "uncovered.json").write_text(json.dumps(uncovered, indent=1))
    attested = sum(1 for state in census.values() if state in {"REBUILT_IDENTICAL", "SETTLED"})
    gone = sum(1 for state in census.values() if state.startswith("SETTLED"))
    print(
        f"receipt: head and census attested for {attested}/{len(prs)} PRs"
        + (f" ({gone} merged or closed during the audit)" if gone else "")
        + "; "
        f"{len(required) - len(missing)}/{len(required)} blocking findings verdicted; "
        f"{len(stale)} stale, {len(rejected)} rejected"
    )
    drift = {
        n: state for n, state in census.items() if state not in ("REBUILT_IDENTICAL", "SETTLED")
    }
    if missing or stale or drift:
        shown = "".join(f"; #{n} {state}" for n, state in sorted(drift.items()))
        print(
            f"gaps listed in {out / 'uncovered.json'}{shown}; finalize withholds READY from the "
            "PRs they concern"
        )


def receipt_is_current(run: Path) -> str | None:
    """Why finalize must not use the receipt (its inputs changed after verify), or None."""
    path = run / VERIFY_DIR / "receipt.json"
    if not path.is_file():
        return None
    doc = json.loads(path.read_text())
    recorded = doc.get("judgment_sha256")
    digests = doc.get("verify_sha256")
    if not isinstance(recorded, str) or not isinstance(digests, dict):
        return "the receipt carries no judgment_sha256 / verify_sha256: re-run run_audit.py verify"
    if recorded != _sha256(run / "judgment.json"):
        return "judgment.json changed after verify wrote the receipt: re-run run_audit.py verify"
    if digests != _verify_digests(run):
        return "a lanes/verify-*.json changed after verify wrote the receipt: re-run run_audit.py verify"
    _, withdrawn = own_threads(run)
    gone = sorted({withdrawn[c] for c in doc.get("own_threads", {}) if c in withdrawn})
    if gone:
        return (
            f"{', '.join(gone)} left the audit after verify left its open thread out of the "
            "receipt: re-run run_audit.py verify"
        )
    if doc.get("test_runs", {}) != _test_run_digests(run):
        return (
            "a cited runs/tests record changed (or a lane cites a new one) after verify wrote "
            "the receipt: re-run run_audit.py verify"
        )
    return None


def finalize(args: argparse.Namespace) -> None:
    run: Path = args.run_dir
    if args.lane and not args.check:
        raise SystemExit("FAIL: --lane goes with --check")
    if args.check:
        raise SystemExit(
            check_lane(run, args.lane, getattr(args, "clone", None)) if args.lane else check(run)
        )
    stale = receipt_is_current(run)
    if stale:
        raise SystemExit(f"FAIL: {stale}")
    ledgers = ledger_args(run)
    step("assemble audit.json", PY, SCRIPTS / "assemble_audit.py", "--run-dir", run)
    print(
        step(
            "derive post-judgment fields",
            PY,
            SCRIPTS / "build_audit_bundle.py",
            "--audit",
            run / "audit.json",
            "--derive",
            run / "audit.json",
            *ledgers,
        ).count("\n"),
        "derived changes",
    )
    step(
        "validate audit.json",
        PY,
        SCRIPTS / "build_audit_bundle.py",
        "--audit",
        run / "audit.json",
        *ledgers,
        "--validate-only",
    )
    out = step(
        "build bundle",
        PY,
        SCRIPTS / "build_audit_bundle.py",
        "--audit",
        run / "audit.json",
        *ledgers,
        "--output-dir",
        run / "bundle",
        "--autoremediate",
        str(args.autoremediate),
    )
    zip_path = next(line for line in out.splitlines() if line.endswith(".zip"))
    step(
        "verify bundle",
        PY,
        SCRIPTS / "build_audit_bundle.py",
        "--verify-bundle",
        zip_path,
        *ledgers,
    )
    audit = json.loads((run / "audit.json").read_text())
    verdict = audit["executive_verdict"]
    print(f"\nPASS: {zip_path}\n{verdict['summary']}\nconvergence: {verdict['convergence_status']}")
    why = {
        u["unknown_id"]: u["description"].split("not established: ", 1)[-1]
        for u in audit["residual_unknowns"]
    }
    for v in audit["per_pr_verdicts"]:
        n = v["pr_number"]
        because = why.get(f"U-SETTLED-{n}") or why.get(f"U-READY-{n}")
        print(
            f"  #{n}: {v['merge_readiness']} {v['blocking_finding_ids'] or ''}"
            + (f"({because})" if because else "")
        )
    caught_only, note = _assembler().caught_only_note(audit["findings"])
    print(f"{note} {caught_only or ''}")
    gaps = [
        u["unknown_id"]
        for u in audit["residual_unknowns"]
        if u["unknown_id"].startswith(("U-PROBE-", "U-VERIFY-", "U-OBJECTIVE-"))
    ]
    if gaps:
        print(f"method gaps: {', '.join(gaps)}")
    publish_findings(args, run, audit, zip_path)


def publish_findings(args: argparse.Namespace, run: Path, audit: dict, zip_path: str) -> None:
    """Post every finding as one P-rated review thread; deliver the ZIP only when asked.

    The audit's only GitHub write (references/finding-threads.md). ``--no-post``, or
    ``L9_PR_AUDIT_NO_POST=1`` for test harnesses, writes the plan and posts nothing. A finding
    that could not be posted, or that post-lane holds as a possible duplicate, leaves the audit
    valid and exits 3.
    """
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    threads = importlib.import_module("finding_threads")
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    snaps = {
        p["pr"]: json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())
        for p in frozen["prs"]
    }
    judgment = json.loads((run / "judgment.json").read_text())
    doc = threads.plan(audit, snaps, judgment.get("merge_order") or [])
    why = _held(run, threads)
    held = [
        {k: t[k] for k in ("finding_id", "pr", "p")}
        | {"state": "NOT_POSTED", "detail": why[t["finding_id"]]}
        for t in doc["threads"]
        if t["finding_id"] in why
    ]
    doc["threads"] = [t for t in doc["threads"] if t["finding_id"] not in why]
    out = run / threads.THREADS_DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(json.dumps(doc, indent=1))
    if args.deliver:
        args.deliver.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(zip_path, args.deliver)
        print(f"delivered: {args.deliver}")
    if args.no_post or os.environ.get("L9_PR_AUDIT_NO_POST") == "1":
        print(f"findings: {len(doc['threads'])} threads planned, not posted ({out / 'plan.json'})")
        for row in held:
            print(f"  {row['finding_id']} on #{row['pr']}: {row['detail']}")
        if held:
            raise SystemExit(3)
        return
    _post(doc, out / "posted.json", threads, held)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="phase", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--repo", required=True)
    p.add_argument("--clone", required=True, type=Path)
    p.add_argument("--run-dir", required=True, type=Path)
    p.add_argument("--pr", type=int, action="append", default=[])
    p.add_argument("--authority-root", type=Path)
    p.add_argument(
        "--law-file",
        action="append",
        default=[],
        help="repository path of a law file (AGENTS.md, an ADR, CODEOWNERS, a contract) whose "
        "normative lines seed law_conformance; repeat per file and cite each in judgment.json",
    )
    p.add_argument(
        "--profile",
        choices=("deep", "quick"),
        default="quick",
        help="quick (default): only the tests the change touches; deep: their directories",
    )
    p.add_argument(
        "--head-tests",
        choices=("ci", "run"),
        default="ci",
        help="ci (default): CI owns the tests of each PR head, the audit never re-runs them; "
        "run: the audit runs the selection on each head (a repository with no CI on the head)",
    )
    p.add_argument(
        "--warm",
        action="store_true",
        help="run now every planned tree CI did not already test (merged trees no head equals)",
    )
    p.add_argument(
        "--authority-id",
        default="AUTH-REPO-LAW",
        help="authority_id the machine claims cite; declare it in judgment.json",
    )
    pl = sub.add_parser(
        "post-lane",
        help="check one lane, reproduce its blockers, then post that lane's finding threads",
    )
    pl.add_argument("--run-dir", required=True, type=Path)
    pl.add_argument("--lane", required=True)
    pl.add_argument("--clone", type=Path, help="clone to reproduce merge-blocking findings on")
    pl.add_argument(
        "--no-post",
        action="store_true",
        help="plan this lane's finding threads without posting them",
    )
    pl.add_argument(
        "--distinct",
        action="append",
        metavar="FINDING_ID",
        help="this finding shares a cited line with another lane's posted finding and is still "
        "a separate defect; the mark is kept for close; repeat per finding",
    )
    st = sub.add_parser(
        "status",
        help="print the next step this run owes; exit 0 only when every finding is posted",
    )
    st.add_argument("--run-dir", required=True, type=Path)
    st.add_argument("--json", action="store_true", help="print the status document as JSON")
    st.add_argument(
        "--no-post", action="store_true", help="accept thread plans in place of post receipts"
    )
    v = sub.add_parser("verify")
    v.add_argument("--run-dir", required=True, type=Path)
    v.add_argument("--plan", action="store_true", help="write the verification plan and stop")
    v.add_argument("--clone", type=Path, help="clone to re-collect the frozen heads from")
    v.add_argument("--fresh-snapshots", type=Path, help="already re-collected snapshots/ directory")
    v.add_argument("--offline", action="store_true", help="do not query hosted CI job heads")
    f = sub.add_parser("finalize")
    f.add_argument("--run-dir", required=True, type=Path)
    f.add_argument("--autoremediate", type=int, choices=(0, 1), default=0)
    f.add_argument(
        "--check",
        action="store_true",
        help="assemble, derive and validate a temporary copy; write nothing; attribute refusals",
    )
    f.add_argument(
        "--lane",
        help="with --check: check only lanes/<LANE>.json, needing no other lane; write nothing",
    )
    f.add_argument(
        "--no-post",
        action="store_true",
        help="plan the finding threads (runs/threads/plan.json) without posting them",
    )
    f.add_argument(
        "--deliver",
        type=Path,
        help="copy the audit ZIP here; an operator invocation passes it, an automatic run does not",
    )
    f.add_argument("--clone", type=Path, help="with --check --lane: the clone to reproduce on")
    c = sub.add_parser(
        "close", help="verify then finalize: reproduce by script, write the receipt, post"
    )
    c.add_argument("--run-dir", required=True, type=Path)
    c.add_argument("--clone", type=Path, help="default: the clone prepare recorded in the plan")
    c.add_argument("--fresh-snapshots", type=Path, help="already re-collected snapshots/ folder")
    c.add_argument("--offline", action="store_true", help="do not query hosted CI job heads")
    c.add_argument("--autoremediate", type=int, choices=(0, 1), default=0)
    c.add_argument("--no-post", action="store_true", help="plan the finding threads, post none")
    c.add_argument("--deliver", type=Path, help="copy the audit ZIP here")
    return ap


def close(args: argparse.Namespace) -> None:
    """verify then finalize, as one command: the whole close of an audit after judgment.json."""
    args.plan, args.check, args.lane = False, False, None
    verify(args)
    finalize(args)


def main() -> int:
    args = build_parser().parse_args()
    phases = {
        "prepare": prepare,
        "post-lane": post_lane,
        "status": status,
        "verify": verify,
        "finalize": finalize,
        "close": close,
    }
    phases[args.phase](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

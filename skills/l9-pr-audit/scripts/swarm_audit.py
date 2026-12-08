#!/usr/bin/env python3
"""swarm-auditor profile of l9-pr-audit: one PR head, one process, one auditor.

The deep-audit profile (``run_audit.py``) launches semantic lanes and an independent
verifier lane. The CTO swarm auditor may not delegate any part of its audit, so this
profile reuses only the skill's deterministic, read-only machinery inside the auditor's
own session:

  census     build_change_ledger.build() over the PR snapshot (changed files/symbols,
             obligations, claim and falsification seeds)
  closure    the deterministic_closure seeds the census already carries
  probes     the five beyond-CI probes of references/semantic-lane.md, each disposed
             deterministically where the skill's own NOT_APPLICABLE rule decides it,
             executed where the inputs allow it (base discrimination, mutation probes),
             consumed from the CTO's combined proof (merged tree), and otherwise left
             NOT_DONE for the auditor's own judgment

Its output is labelled ``topology: single-auditor``. It never spawns a lane, never writes
a verifier document, and ``verify`` rejects a bundle that claims independent-verifier
evidence. It runs no git and no GitHub command and writes only inside ``--out``.

Usage:
  swarm_audit.py run --snapshot PR.json --out DIR [--frozen-set frozen-pr-set.json]
      [--combined-proof receipt.json] [--base-tree DIR] [--head-tree DIR]
      [--test-command CMD [--allow-shell]] [--timeout S] [--max-mutations N]
  swarm_audit.py verify --bundle DIR

Exit codes: 0 ok, 1 verify found errors, 2 usage or input error.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import build_change_ledger as bcl  # noqa: E402

SCHEMA = "l9.pr-audit.swarm-audit/v1"
DOC_NAME = "swarm-audit.json"
PROFILE = "swarm-auditor"
TOPOLOGY = "single-auditor"
PROBES = (
    "adversarial_input",
    "base_discrimination",
    "merged_tree",
    "ci_causality",
    "ingress_reachability",
)
#: Classes that carry no runtime path (semantic-lane.md: docs, CI config, tests only).
NON_RUNTIME = {"DOCUMENTATION", "TEST", "WORKFLOW"}
GONE = {"removed", "deleted"}
#: What a single-auditor bundle may never carry: the deep profile's lane topology and its
#: independent verification (Conflict A). Paths are relative to the bundle root.
FORBIDDEN_PATHS = ("lanes", "judgment.json", "audit.json", "runs/verification")
FORBIDDEN_KEYS = {"verifier_lane", "verifications"}
INDEPENDENT_PROVENANCE = "independent-verifier"
COPY_IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", "*.pyc", ".venv", "venv", "node_modules", ".pytest_cache", ".l9"
)
CTO_INTEGRATE = SKILL.parents[1] / "ops" / "autonomy" / "cto_integrate.py"


class InputError(ValueError):
    """Bad input; exit 2."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def dump(doc: Any) -> str:
    return json.dumps(doc, indent=2, sort_keys=True) + "\n"


def load_json(path: Path, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"cannot read {label} {path}: {exc}") from exc


# --------------------------------------------------------------------------- probes


def _probe(status: str, reason: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"status": status, "reason": reason, "outcome": None}
    out.update(extra)
    return out


def _classes(ledger: dict[str, Any]) -> set[str]:
    return {a["classification"] for a in ledger["artifact_inventory"]}


def _seeds(ledger: dict[str, Any], *kinds: str) -> list[str]:
    return sorted(s["closure_id"] for s in ledger["closure_seeds"] if s["closure_kind"] in kinds)


def _runtime_free(ledger: dict[str, Any]) -> bool:
    classes = _classes(ledger)
    return bool(classes) and classes <= NON_RUNTIME


def probe_adversarial_input(ledger: dict[str, Any]) -> dict[str, Any]:
    if _runtime_free(ledger):
        return _probe("NOT_APPLICABLE", "every changed file is documentation, test or workflow")
    return _probe(
        "NOT_DONE",
        "new external-input paths need the auditor's own hostile-input run on a disposable copy",
        owner="auditor",
        seeds=_seeds(ledger, "PUBLIC_CONTRACT", "FAILURE_EDGE", "CONFIG_PRECEDENCE"),
    )


def probe_ingress_reachability(ledger: dict[str, Any]) -> dict[str, Any]:
    if _runtime_free(ledger):
        return _probe("NOT_APPLICABLE", "every changed file is documentation, test or workflow")
    return _probe(
        "NOT_DONE",
        "trace each changed behavior from its real ingress; file existence is not reachability",
        owner="auditor",
        seeds=_seeds(ledger, "ORPHAN_ARTIFACT", "PRODUCER_CONSUMER", "BYPASS_PATH"),
    )


def probe_ci_causality(snapshot: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    seeds = _seeds(ledger, "CI_CAUSALITY")
    if not seeds and not snapshot.get("ci_failures"):
        return _probe("NOT_APPLICABLE", "no check is failing on the head")
    return _probe(
        "NOT_DONE",
        "classify every failing check from its job log and a base re-run",
        owner="auditor",
        seeds=seeds,
    )


def merged_tree_edges(pr: int, frozen: dict[str, Any] | None) -> dict[int, str] | None:
    """PR -> frozen head of every PR this one stacks on, is stacked under, or overlaps."""
    if frozen is None:
        return None
    rows = {int(p["pr"]): p for p in frozen.get("prs") or []}
    if pr not in rows:
        raise InputError(f"frozen PR set does not contain PR #{pr}")
    me = rows[pr]
    related = {me.get("stacked_on"), *(me.get("overlaps_with") or [])}
    related |= {n for n, p in rows.items() if p.get("stacked_on") == pr}
    related |= {n for n, p in rows.items() if pr in (p.get("overlaps_with") or [])}
    related.discard(None)
    related.discard(pr)
    return {int(n): rows[int(n)]["head_sha"] for n in sorted(related) if int(n) in rows}


def _cto_validate_receipt() -> Any:
    if not CTO_INTEGRATE.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_l9_cto_integrate", CTO_INTEGRATE)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.validate_receipt


def receipt_problems(
    snapshot: dict[str, Any], receipt: dict[str, Any], want: dict[str, str]
) -> list[str]:
    """Why a CTO combined-proof receipt does not bind ``want`` (PR -> head); empty when it does."""
    validate = _cto_validate_receipt()
    if validate is None:
        return ["ops/autonomy/cto_integrate.py is not available to validate the combined proof"]
    errors = validate(receipt)
    if errors:
        return ["combined proof fails its schema: " + "; ".join(errors)]
    problems: list[str] = []
    if receipt["repo"].lower() != snapshot["repository"].lower():
        problems.append(f"receipt repo {receipt['repo']} != {snapshot['repository']}")
    if receipt.get("purpose") == "diagnosis":
        problems.append("a diagnosis receipt is not merged-tree evidence")
    have = {k: v.lower() for k, v in receipt["heads"].items()}
    for n, head in sorted(want.items(), key=lambda kv: int(kv[0])):
        if n not in have:
            problems.append(f"PR {n} is not in the combined proof")
        elif have[n] != head:
            problems.append(f"PR {n}: combined proof head {have[n]} != frozen head {head}")
    return problems


def probe_merged_tree(
    snapshot: dict[str, Any], frozen: dict[str, Any] | None, receipt: dict[str, Any] | None
) -> dict[str, Any]:
    """Consumed from the CTO combined proof (Conflict C); never rebuilt here."""
    pr = int(snapshot["pr_number"])
    edges = merged_tree_edges(pr, frozen)
    if edges is None:
        return _probe(
            "UNKNOWN", "no frozen PR set was supplied; stack and overlap edges are unknown"
        )
    if not edges:
        return _probe("NOT_APPLICABLE", "the frozen PR set records no stack or overlap edge")
    want = {str(pr): snapshot["head_sha"].lower(), **{str(n): h.lower() for n, h in edges.items()}}
    if receipt is None:
        return _probe(
            "UNKNOWN",
            "CTO combined-proof evidence is absent; the swarm auditor does not rebuild the "
            "merged tree (the CTO owns integration)",
            required_heads=want,
        )
    problems = receipt_problems(snapshot, receipt, want)
    if problems:
        return _probe("UNKNOWN", "; ".join(problems), required_heads=want)
    return {
        **_probe(
            "DONE",
            f"CTO combined proof {receipt['candidate']} covers every related head",
            required_heads=want,
        ),
        "outcome": "PASS" if receipt["verdict"] == "pass" else "FAIL",
        "evidence": {
            "source": "cto-combined-proof",
            "candidate": receipt["candidate"],
            "tree_sha": receipt["tree_sha"],
            "verdict": receipt["verdict"],
            "purpose": receipt.get("purpose"),
        },
    }


def _run_argv(command: str, cwd: Path, timeout: int, allow_shell: bool) -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location(
        "_l9_mutation_probe", SCRIPTS / "execute_mutation_probe.py"
    )
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module.run(command, cwd, timeout, allow_shell=allow_shell)


def probe_base_discrimination(
    snapshot: dict[str, Any],
    ledger: dict[str, Any],
    base_tree: Path | None,
    test_command: str | None,
    scratch: Path,
    timeout: int,
    allow_shell: bool,
) -> dict[str, Any]:
    if _runtime_free(ledger):
        return _probe("NOT_APPLICABLE", "the PR changes no production behavior")
    tests = [
        f
        for f in snapshot["files"]
        if bcl.is_test(f["path"]) and str(f.get("status") or "").lower() not in GONE
    ]
    if not tests:
        return _probe(
            "NOT_DONE",
            "the PR adds or changes no test, so nothing can discriminate it from its base",
            owner="auditor",
        )
    if base_tree is None or not test_command:
        return _probe(
            "NOT_DONE",
            "--base-tree and --test-command were not supplied; run the head tests on the base",
            owner="auditor",
        )
    for f in snapshot["files"]:
        if isinstance(f.get("base_content"), str):
            on_disk = base_tree / f["path"]
            if not on_disk.is_file() or on_disk.read_bytes() != f["base_content"].encode():
                return _probe(
                    "UNKNOWN", f"--base-tree does not match the snapshot base at {f['path']}"
                )
    work = scratch / "base-discrimination"
    shutil.copytree(base_tree, work, symlinks=False, ignore=COPY_IGNORE)
    for f in tests:
        if not isinstance(f.get("head_content"), str):
            return _probe("UNKNOWN", f"snapshot carries no head content for test {f['path']}")
        target = (work / f["path"]).resolve()
        if not target.is_relative_to(work.resolve()):
            return _probe("UNKNOWN", f"test path escapes the disposable copy: {f['path']}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f["head_content"], encoding="utf-8")
    result = _run_argv(test_command, work, timeout, allow_shell)
    evidence = {
        "command_sha256": sha256_bytes(test_command.encode()),
        "tests_overlaid": sorted(f["path"] for f in tests),
        "exit_code": result["exit_code"],
        "timed_out": result["timed_out"],
        "execution_error": result["execution_error"],
        "stdout_sha256": result["stdout_hash"],
        "stderr_sha256": result["stderr_hash"],
    }
    if result["timed_out"] or result["execution_error"]:
        return _probe("UNKNOWN", "the base run did not complete", evidence=evidence)
    fails = result["exit_code"] != 0
    return {
        **_probe(
            "DONE",
            "head tests fail on the base revision"
            if fails
            else "head tests pass on the base revision: they do not discriminate the change",
            evidence=evidence,
        ),
        "outcome": "FAILS_ON_BASE" if fails else "PASSES_ON_BASE",
    }


def run_mutations(
    ledger: dict[str, Any],
    head_tree: Path | None,
    test_command: str | None,
    out: Path,
    scratch: Path,
    timeout: int,
    allow_shell: bool,
    limit: int,
) -> tuple[list[dict[str, Any]], int]:
    candidates = [
        s["payload"] for s in ledger["closure_seeds"] if s["closure_kind"] == "MUTATION_EXECUTION"
    ]
    if head_tree is None or not test_command:
        return [], len(candidates)
    rows: list[dict[str, Any]] = []
    tmp = scratch / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "TMPDIR": str(tmp), "TMP": str(tmp), "TEMP": str(tmp)}
    for cand in candidates[:limit]:
        cand_path = scratch / "candidates" / f"{cand['mutation_id']}.json"
        cand_path.parent.mkdir(parents=True, exist_ok=True)
        cand_path.write_text(dump(cand), encoding="utf-8")
        rel = Path("probes") / "mutations" / f"{cand['mutation_id']}.json"
        argv = [
            sys.executable,
            str(SCRIPTS / "execute_mutation_probe.py"),
            "--repo-root",
            str(head_tree),
            "--candidate",
            str(cand_path),
            "--test-command",
            test_command,
            "--timeout",
            str(timeout),
            "--output",
            str(out / rel),
        ]
        if allow_shell:
            argv.append("--allow-shell")
        proc = subprocess.run(argv, capture_output=True, text=True, env=env, check=False)
        if not (out / rel).is_file():
            rows.append(
                {
                    "mutation_id": cand["mutation_id"],
                    "result": "NOT_EXECUTED",
                    "reason": (proc.stderr or proc.stdout).strip()[-300:] or "no result written",
                }
            )
            continue
        doc = json.loads((out / rel).read_text(encoding="utf-8"))
        rows.append(
            {
                "mutation_id": cand["mutation_id"],
                "result": doc["result"],
                "result_path": rel.as_posix(),
                "result_sha256": sha256_file(out / rel),
            }
        )
    return rows, max(0, len(candidates) - len(rows))


# --------------------------------------------------------------------------- composition

#: Composition obligations for a repository with admitted subjects (CTO directive M-A5-2).
#: Witness: Quantum-L9/.github#331 rehearsed green CI, an individual delta PASS and
#: schema-valid output, yet broke the approved v3.48 subject because #324 edited approved
#: bytes in place. An individual-PR PASS does not discharge any of these.
COMPOSITION_OBLIGATIONS = {
    "admitted_subjects_verifiable": "(a) every previously admitted subject still verifies",
    "owner_authority": "(b) every new record carries its owner authority",
    "predecessor_identity": "(c) predecessor identities keep their meaning",
    "classification_preserved": "(d) the candidate/admitted classification is preserved",
    "native_consumer_resolution": "(e) the native compiler/consumer resolves the change; "
    "registration passing is not enough",
    "integrated_subject_review": "(f) the exact integrated subject is reviewed, from the CTO "
    "combined proof",
}
#: Existing verifier mechanisms only (no new engine), keyed by (repository, path). The role
#: says what a PASS from it can show: ``registration`` proves the record is registered and
#: well-formed; ``native_consumer`` proves the native compiler or a consumer resolved it.
MECHANISMS: dict[tuple[str, str], str] = {
    ("quantum-l9/.github", "scripts/validate-semantics.py"): "registration",
    ("quantum-l9/.github", "ops/admit-profiles.py"): "registration",
    ("quantum-l9/.github", "ops/registry-completeness.js"): "registration",
    ("quantum-l9/.github", "scripts/verify-pack.sh"): "registration",
    ("quantum-l9/cursor-governance", "tools/authority/produce_projection_bundle.py"): (
        "native_consumer"
    ),
    ("quantum-l9/cursor-governance", "tools/authority/verify_coding_projection.py"): (
        "native_consumer"
    ),
    ("quantum-l9/cursor-governance", "skills/l9-pr-audit/scripts/verify_canonical_authority.py"): (
        "native_consumer"
    ),
    (
        "quantum-l9/cursor-governance",
        "skills/l9-coding-agent/scripts/verify_canonical_binding.py",
    ): "native_consumer",
}
#: Repositories and paths whose PRs touch admitted subjects.
ADMITTED_SUBJECT_REPOSITORIES = {"quantum-l9/.github"}
ADMITTED_SUBJECT_ROOTS = ("semantics/", "docs/semantic-foundation/", "generated/governance/")
EVIDENCE_SCHEMA = "l9.pr-audit.composition-evidence/v1"


def composition_required(snapshot: dict[str, Any], declared: bool) -> str | None:
    """Why composition obligations apply to this PR, or None when they do not."""
    if declared:
        return "--admitted-subjects declares that this repository has admitted subjects"
    if snapshot["repository"].lower() in ADMITTED_SUBJECT_REPOSITORIES:
        return f"{snapshot['repository']} holds admitted subjects"
    touched = sorted(
        f["path"] for f in snapshot["files"] if str(f["path"]).startswith(ADMITTED_SUBJECT_ROOTS)
    )
    if touched:
        return "the PR changes admitted-subject paths: " + ", ".join(touched[:5])
    return None


def _evidence_verdict(
    doc: Any, head: str, evidence_schema: dict[str, Any]
) -> tuple[str, str, str | None]:
    """(PASS|FAIL|UNKNOWN, why, mechanism role) for one evidence document."""
    problems = [e.message for e in Draft202012Validator(evidence_schema).iter_errors(doc)]
    if problems:
        return "UNKNOWN", "evidence fails its schema: " + "; ".join(problems[:3]), None
    mech = doc["mechanism"]
    role = MECHANISMS.get((mech["repository"].lower(), mech["path"]))
    if role is None:
        return (
            "UNKNOWN",
            f"{mech['repository']}:{mech['path']} is not an existing verifier mechanism",
            None,
        )
    if doc["subject_revision"].lower() != head.lower():
        return "UNKNOWN", f"evidence is bound to {doc['subject_revision']}, not the head", role
    output = doc.get("scanner_output")
    if not isinstance(output, str) or not output.strip() or not doc["checks"]:
        return "UNKNOWN", "absent scanner output is not treated as fixed", role
    failed = [c["id"] for c in doc["checks"] if c["status"] != "PASS"]
    failed += [
        ln.split()[1]
        for ln in output.splitlines()
        if ln.startswith("FAIL ") and len(ln.split()) > 1
    ]
    if doc["exit_code"] != 0 or failed:
        detail = ", ".join(sorted(set(failed))) or f"exit {doc['exit_code']}"
        return "FAIL", f"{mech['path']} reports {detail}", role
    return "PASS", f"{mech['path']} passes {len(doc['checks'])} check(s) on the head", role


def evaluate_composition(
    snapshot: dict[str, Any],
    declared: bool,
    evidence: list[dict[str, Any]],
    receipt: dict[str, Any] | None,
) -> dict[str, Any]:
    """Every composition obligation: PASS only on existing-mechanism evidence, never by absence."""
    why = composition_required(snapshot, declared)
    if why is None:
        return {
            "required": False,
            "basis": "no admitted subject is in scope",
            "obligations": {
                k: {"status": "NOT_APPLICABLE", "reason": "no admitted subject is in scope"}
                for k in COMPOSITION_OBLIGATIONS
            },
            "open": [],
        }
    schema = json.loads((SKILL / "schemas" / "composition-evidence.schema.json").read_text())
    head = snapshot["head_sha"]
    obligations: dict[str, dict[str, Any]] = {}
    for name, statement in COMPOSITION_OBLIGATIONS.items():
        if name == "integrated_subject_review":
            obligations[name] = _integrated_subject(snapshot, receipt, statement)
            continue
        verdicts = [
            (*_evidence_verdict(doc, head, schema), i)
            for i, doc in enumerate(evidence)
            if isinstance(doc, dict) and doc.get("obligation") == name
        ]
        rows = [{"evidence": i, "status": s, "reason": r} for s, r, _, i in verdicts]
        fails = [r for s, r, _, _ in verdicts if s == "FAIL"]
        passes = [(r, role) for s, r, role, _ in verdicts if s == "PASS"]
        if fails:
            status, reason = "FAIL", "; ".join(fails)
        elif name == "native_consumer_resolution":
            native = [r for r, role in passes if role == "native_consumer"]
            if native:
                status, reason = "PASS", "; ".join(native)
            elif passes:
                status, reason = (
                    "UNKNOWN",
                    "registration passes but no native compiler/consumer evidence was supplied",
                )
            else:
                status, reason = "UNKNOWN", "no native compiler/consumer evidence"
        elif passes:
            status, reason = "PASS", "; ".join(r for r, _ in passes)
        elif verdicts:
            status, reason = "UNKNOWN", "; ".join(r for _, r, _, _ in verdicts)
        else:
            status, reason = "UNKNOWN", "no output from an existing verifier mechanism"
        obligations[name] = {
            "status": status,
            "reason": reason,
            "statement": statement,
            "evidence": rows,
        }
    return {
        "required": True,
        "basis": why,
        "obligations": obligations,
        "open": sorted(k for k, v in obligations.items() if v["status"] != "PASS"),
    }


def _integrated_subject(
    snapshot: dict[str, Any], receipt: dict[str, Any] | None, statement: str
) -> dict[str, Any]:
    """(f): consumed from the CTO combined proof (Conflict C), never rebuilt here."""
    base = {"statement": statement, "evidence": []}
    if receipt is None:
        return {**base, "status": "UNKNOWN", "reason": "CTO combined-proof evidence is absent"}
    want = {str(snapshot["pr_number"]): snapshot["head_sha"].lower()}
    problems = receipt_problems(snapshot, receipt, want)
    if problems:
        return {**base, "status": "UNKNOWN", "reason": "; ".join(problems)}
    verdict = "PASS" if receipt["verdict"] == "pass" else "FAIL"
    return {
        **base,
        "status": verdict,
        "reason": f"CTO combined proof {receipt['candidate']} (tree {receipt['tree_sha']}) "
        f"verdict {receipt['verdict']}",
    }


# --------------------------------------------------------------------------- document


def deterministic_probes(
    snapshot: dict[str, Any],
    ledger: dict[str, Any],
    frozen: dict[str, Any] | None,
    receipt: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    """Every probe a bundle can re-derive from its own inputs (all but base_discrimination)."""
    return {
        "adversarial_input": probe_adversarial_input(ledger),
        "merged_tree": probe_merged_tree(snapshot, frozen, receipt),
        "ci_causality": probe_ci_causality(snapshot, ledger),
        "ingress_reachability": probe_ingress_reachability(ledger),
    }


def census_summary(ledger: dict[str, Any], ledger_bytes: bytes, rel: str) -> dict[str, Any]:
    kinds: dict[str, int] = {}
    for seed in ledger["closure_seeds"]:
        kinds[seed["closure_kind"]] = kinds.get(seed["closure_kind"], 0) + 1
    return {
        "ledger": rel,
        "ledger_sha256": sha256_bytes(ledger_bytes),
        "ledger_schema_version": ledger["schema_version"],
        "changed_files": len(ledger["artifact_inventory"]),
        "changed_symbols": len(ledger["changed_symbols"]),
        "obligations": len(ledger["obligations"]),
        "claim_seeds": len(ledger["claim_seeds"]),
        "falsification_seeds": len(ledger["falsification_seeds"]),
        "closure_seeds_by_kind": dict(sorted(kinds.items())),
    }


def _copy_input(src: Path | None, out: Path, rel: str) -> dict[str, Any] | None:
    if src is None:
        return None
    dst = out / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return {"path": rel, "sha256": sha256_file(dst)}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out: Path = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise InputError(f"--out {out} is not empty")
    snapshot = load_json(args.snapshot, "snapshot")
    errors = bcl.validate_snapshot(snapshot)
    if errors:
        raise InputError("snapshot: " + "; ".join(errors))
    frozen = load_json(args.frozen_set, "frozen PR set") if args.frozen_set else None
    receipt = load_json(args.combined_proof, "combined proof") if args.combined_proof else None
    composition_docs = [
        load_json(path, "composition evidence") for path in args.composition_evidence
    ]
    for label, tree in (("--base-tree", args.base_tree), ("--head-tree", args.head_tree)):
        if tree is not None and not tree.is_dir():
            raise InputError(f"{label} {tree} is not a directory")
        if tree is not None and (out == tree.resolve() or tree.resolve() in out.parents):
            raise InputError(f"--out may not sit inside {label}")
    if args.max_mutations < 0:
        raise InputError("--max-mutations must be >= 0")

    out.mkdir(parents=True, exist_ok=True)
    scratch = out / "scratch"
    try:
        inputs = {
            "snapshot": _copy_input(args.snapshot, out, "inputs/snapshot.json"),
            "frozen_set": _copy_input(args.frozen_set, out, "inputs/frozen-pr-set.json"),
            "combined_proof": _copy_input(args.combined_proof, out, "evidence/combined-proof.json"),
            "composition_evidence": [
                _copy_input(path, out, f"evidence/composition-{i}.json")
                for i, path in enumerate(args.composition_evidence)
            ],
        }
        ledger = bcl.build(snapshot)
        ledger_bytes = dump(ledger).encode()
        ledger_rel = f"ledgers/pr-{snapshot['pr_number']}-ledger.json"
        (out / ledger_rel).parent.mkdir(parents=True, exist_ok=True)
        (out / ledger_rel).write_bytes(ledger_bytes)

        probes = deterministic_probes(snapshot, ledger, frozen, receipt)
        probes["base_discrimination"] = probe_base_discrimination(
            snapshot,
            ledger,
            args.base_tree,
            args.test_command,
            scratch,
            args.timeout,
            args.allow_shell,
        )
        mutations, unexecuted = run_mutations(
            ledger,
            args.head_tree,
            args.test_command,
            out,
            scratch,
            args.timeout,
            args.allow_shell,
            args.max_mutations,
        )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    doc = {
        "schema": SCHEMA,
        "profile": PROFILE,
        "topology": TOPOLOGY,
        "semantic_lanes": 0,
        "independent_verification": "NOT_PERFORMED",
        "grants_permission": False,
        "repository": snapshot["repository"],
        "pr_number": int(snapshot["pr_number"]),
        "base_sha": snapshot["base_sha"],
        "head_sha": snapshot["head_sha"],
        "inputs": inputs,
        "census": census_summary(ledger, ledger_bytes, ledger_rel),
        "probes": {name: probes[name] for name in PROBES},
        "mutation_probes": mutations,
        "mutation_candidates_unexecuted": unexecuted,
        "auditor_judgment_required": sorted(
            name for name, p in probes.items() if p["status"] in ("NOT_DONE", "UNKNOWN")
        ),
        "admitted_subjects_declared": bool(args.admitted_subjects),
        "composition": evaluate_composition(
            snapshot, bool(args.admitted_subjects), composition_docs, receipt
        ),
    }
    (out / DOC_NAME).write_text(dump(doc), encoding="utf-8")
    return doc


# --------------------------------------------------------------------------- verify


def _scan_independent_claims(node: Any, where: str, errors: list[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key in FORBIDDEN_KEYS:
                errors.append(f"{where}: key {key!r} is verifier-lane evidence")
            if key == "provenance" and str(value).strip().lower() == INDEPENDENT_PROVENANCE:
                errors.append(f"{where}: provenance {INDEPENDENT_PROVENANCE!r} is claimed")
            _scan_independent_claims(value, where, errors)
    elif isinstance(node, list):
        for item in node:
            _scan_independent_claims(item, where, errors)


def verify(bundle: Path) -> list[str]:
    """Errors in a swarm-auditor bundle; empty means it holds."""
    errors: list[str] = []
    doc_path = bundle / DOC_NAME
    if not doc_path.is_file():
        return [f"{DOC_NAME} is missing"]
    doc = load_json(doc_path, DOC_NAME)
    schema = load_json(SKILL / "schemas" / "swarm-audit.schema.json", "swarm-audit schema")
    for err in Draft202012Validator(schema).iter_errors(doc):
        path = "/".join(map(str, err.absolute_path)) or "<root>"
        errors.append(f"schema {path}: {err.message}")
    for rel in FORBIDDEN_PATHS:
        if (bundle / rel).exists():
            errors.append(
                f"{rel} is present: a single-auditor bundle carries no semantic lane, "
                "verifier lane, judgment or assembled deep audit"
            )
    for path in sorted(bundle.rglob("*.json")):
        rel = path.relative_to(bundle).as_posix()
        if rel.startswith("inputs/"):
            continue  # third-party input data, hashed and re-derived below
        try:
            _scan_independent_claims(json.loads(path.read_text(encoding="utf-8")), rel, errors)
        except json.JSONDecodeError:
            errors.append(f"{rel} is not JSON")
    if errors or not isinstance(doc, dict):
        return errors

    for key, value in doc["inputs"].items():
        for entry in value if isinstance(value, list) else [value]:
            if entry is not None and (
                not (bundle / entry["path"]).is_file()
                or sha256_file(bundle / entry["path"]) != entry["sha256"]
            ):
                errors.append(f"input {key} is missing or does not match its hash")
    if errors:
        return errors

    snapshot = load_json(bundle / doc["inputs"]["snapshot"]["path"], "snapshot")
    frozen = (
        load_json(bundle / doc["inputs"]["frozen_set"]["path"], "frozen set")
        if doc["inputs"]["frozen_set"]
        else None
    )
    receipt = (
        load_json(bundle / doc["inputs"]["combined_proof"]["path"], "combined proof")
        if doc["inputs"]["combined_proof"]
        else None
    )
    for key in ("repository", "pr_number", "base_sha", "head_sha"):
        if doc[key] != snapshot[key]:
            errors.append(f"{key} {doc[key]!r} is not the snapshot's {snapshot[key]!r}")
    ledger = bcl.build(snapshot)
    ledger_bytes = dump(ledger).encode()
    ledger_path = bundle / doc["census"]["ledger"]
    if not ledger_path.is_file() or ledger_path.read_bytes() != ledger_bytes:
        errors.append("the bundled change ledger is not the census of the bundled snapshot")
    if census_summary(ledger, ledger_bytes, doc["census"]["ledger"]) != doc["census"]:
        errors.append("census summary does not re-derive from the bundled snapshot")
    for name, probe in deterministic_probes(snapshot, ledger, frozen, receipt).items():
        if doc["probes"][name] != probe:
            errors.append(f"probe {name} does not re-derive from the bundled inputs")
    for row in doc["mutation_probes"]:
        if "result_path" not in row:
            continue
        path = bundle / row["result_path"]
        if not path.is_file() or sha256_file(path) != row["result_sha256"]:
            errors.append(f"mutation result {row['mutation_id']} is missing or altered")
            continue
        result = load_json(path, "mutation result")
        mschema = load_json(SKILL / "schemas" / "mutation-probe-result.schema.json", "schema")
        if list(Draft202012Validator(mschema).iter_errors(result)):
            errors.append(f"mutation result {row['mutation_id']} fails its schema")
        elif result["result"] != row["result"]:
            errors.append(f"mutation result {row['mutation_id']} is recorded as {row['result']}")
    composition_docs = [
        load_json(bundle / entry["path"], "composition evidence")
        for entry in doc["inputs"]["composition_evidence"]
    ]
    if doc["composition"] != evaluate_composition(
        snapshot, doc["admitted_subjects_declared"], composition_docs, receipt
    ):
        errors.append("composition obligations do not re-derive from the bundled evidence")
    expected = sorted(n for n, p in doc["probes"].items() if p["status"] in ("NOT_DONE", "UNKNOWN"))
    if doc["auditor_judgment_required"] != expected:
        errors.append("auditor_judgment_required does not list every NOT_DONE/UNKNOWN probe")
    return errors


# --------------------------------------------------------------------------- cli


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="census + closure + probes for one PR head")
    r.add_argument("--snapshot", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--frozen-set", type=Path)
    r.add_argument("--combined-proof", type=Path, help="CTO cto_integrate.py receipt")
    r.add_argument("--base-tree", type=Path, help="read-only checkout of the base revision")
    r.add_argument("--head-tree", type=Path, help="read-only checkout of the head revision")
    r.add_argument("--test-command", help="authorized project test command (argv, no shell)")
    r.add_argument("--allow-shell", action="store_true")
    r.add_argument("--timeout", type=int, default=300)
    r.add_argument("--max-mutations", type=int, default=20)
    r.add_argument(
        "--admitted-subjects",
        action="store_true",
        help="declare that this repository has admitted subjects (composition obligations apply)",
    )
    r.add_argument(
        "--composition-evidence",
        type=Path,
        action="append",
        default=[],
        help="output of an existing verifier mechanism (schemas/composition-evidence.schema.json)",
    )
    v = sub.add_parser("verify", help="validate a swarm-auditor bundle")
    v.add_argument("--bundle", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "run":
            doc = run(args)
            errors = verify(args.out.resolve())
            if errors:
                print("FAIL: " + "; ".join(errors), file=sys.stderr)
                return 1
            print(
                json.dumps(
                    {
                        "bundle": str(args.out),
                        "topology": doc["topology"],
                        "probes": {k: v["status"] for k, v in doc["probes"].items()},
                        "auditor_judgment_required": doc["auditor_judgment_required"],
                        "composition_open": doc["composition"]["open"],
                    },
                    indent=1,
                )
            )
            return 0
        errors = verify(args.bundle)
    except InputError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    if errors:
        print("FAIL: " + "; ".join(errors), file=sys.stderr)
        return 1
    print(f"PASS: {args.bundle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""One entry point for an l9-pr-audit run: prepare, verify and finalize around the lanes.

  prepare   collect snapshots -> build change ledgers -> bind canonical authority
            -> materialize machine rows -> write lanes.plan.json
  (lanes)   run one semantic lane per planned group (references/semantic-lane.md);
            each writes lanes/<lane>.json; the parent drafts judgment.json
  verify --plan
            write runs/verification/worklist.json: every claim, obligation and probe id
            the receipt must cover, grouped by PR and file
  (verifier) one independent verifier lane reproduces every merge-blocking finding and
            re-observes the worklist rows, into lanes/verify-<lane>.json (with commands[])
  verify    re-collect the heads, rebuild the census, merge the verifier's commands and
            write runs/verification/receipt.json listing only ids a command covered
  finalize  validate lanes + judgment -> assemble audit.json -> derive -> validate
            -> build the bundle -> verify the bundle

Every artifact lives in --run-dir; nothing is written to the audited repository except
PR head refs fetched into the given clone.

Usage:
  run_audit.py prepare  --repo OWNER/NAME --clone PATH --run-dir DIR [--pr N ...] [--authority-root PATH]
  run_audit.py verify   --run-dir DIR (--clone PATH | --fresh-snapshots DIR) [--plan]
  run_audit.py finalize --run-dir DIR [--autoremediate 0|1] [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PY = sys.executable


def step(label: str, *cmd: str | Path, out: Path | None = None) -> str:
    print(f"== {label}", flush=True)
    result = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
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
    """Group PRs into lanes: a stack or a set of overlapping PRs is one lane (its merged tree must
    be tested together); dependency-bot PRs share one lane; the rest run alone."""
    parent = {p["pr"]: p["pr"] for p in frozen["prs"]}

    def root(n: int) -> int:
        while parent[n] != n:
            n = parent[n]
        return n

    for p in frozen["prs"]:
        for other in [p.get("stacked_on"), *(p.get("overlaps_with") or [])]:
            if other in parent and root(other) != root(p["pr"]):
                parent[root(p["pr"])] = root(other)
    components: dict[int, list[dict]] = defaultdict(list)
    for p in frozen["prs"]:
        components[root(p["pr"])].append(p)
    groups: dict[str, list[int]] = defaultdict(list)
    for top, members in components.items():
        # A stacked or overlapping component stays one lane even when it contains bot PRs;
        # only stand-alone bot PRs are pooled into the shared dependency lane.
        alone_bot = len(members) == 1 and members[0].get("author", "").endswith("[bot]")
        groups["deps" if alone_bot else f"pr-{min(m['pr'] for m in members)}"] += [
            m["pr"] for m in members
        ]
    return [{"lane": k, "prs": sorted(v)} for k, v in sorted(groups.items())]


def next_steps(run: Path, authority_id: str) -> str:
    """The order prepare prints: lanes, judgment, verify --plan, verifier lane, verify, finalize."""
    return (
        f"\nNext: run one semantic lane per group (references/semantic-lane.md) writing {run}/lanes/<lane>.json,\n"
        f"write {run}/judgment.json (schemas/judgment.schema.json: declare authority_id {authority_id} "
        "and at least one MUTATION_GUARD authority),\n"
        f"then: run_audit.py verify --run-dir {run} --plan  (the verifier worklist),\n"
        f"then the independent verifier lane writing {run}/lanes/verify-<verifier>.json "
        "(findings reproduced, worklist rows re-observed as commands[]),\n"
        f"then: run_audit.py verify --run-dir {run} --clone <clone>  (writes the receipt),\n"
        f"then: run_audit.py finalize --run-dir {run}"
    )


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
    plan = {
        "canonical_status": status,
        "canonical_refusal_reason": record.get("refusal_reason"),
        "lanes": lane_plan(frozen),
        "verify": "After the lanes and a judgment draft: run_audit.py verify --plan writes "
        "runs/verification/worklist.json. One verifier lane that authored none of the findings "
        "reproduces every merge_blocking finding on the exact head, re-observes the worklist rows "
        "as commands[] with covers, and writes lanes/verify-<verifier>.json "
        "(schemas/finding-verification.schema.json). Then run_audit.py verify writes the receipt.",
    }
    (run / "lanes.plan.json").write_text(json.dumps(plan, indent=1))
    print(json.dumps(plan, indent=1))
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


def check(run: Path) -> int:
    """finalize --check: assemble, derive and validate a copy; the run directory is untouched.

    A lane can learn every rule its file breaks before the parent finalizes, with each
    refusal attributed to the file that must change.
    """
    authors = finding_authors(run)
    with tempfile.TemporaryDirectory(prefix="l9-pr-audit-check-") as tmp:
        copy = Path(tmp) / "run"
        shutil.copytree(run, copy, ignore=shutil.ignore_patterns("bundle"))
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
RECEIPT_SCHEMA = "l9.pr-audit.verification-run-receipt/v1"
PRODUCER = "run_audit.py verify"
JOB_ID = re.compile(r"actions/jobs/(\d+)")


def _assembler():  # noqa: ANN202 - the module object
    """assemble_audit, imported so verify uses the assembler's own id projection."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module("assemble_audit")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe_id(pr: int, name: str) -> str:
    return f"PROBE:{pr}:{name}"


def required_ids(run: Path) -> dict:
    """Every id the receipt must cover, from the same projection the assembler checks."""
    aa = _assembler()
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    prs = sorted(p["pr"] for p in frozen["prs"])
    machine = json.loads((run / "machine-rows.json").read_text())
    judgment = json.loads((run / "judgment.json").read_text())
    return {
        "claims": {str(c["claim_id"]) for c in machine["claim_validation_matrix"]},
        "obligations": aa._projected_obligation_ids(machine, prs, judgment),
        "probes": {probe_id(n, k) for n in prs for k in aa.PROBES},
        "machine": machine,
        "prs": prs,
    }


def symbol_rows_by_file(machine: dict) -> dict[tuple[int, str], set[str]]:
    """(pr, path) -> the CHANGED_SYMBOL obligation and claim ids decomposed from that file.

    A changed-symbol claim mirrors its symbol's scope disposition, and a symbol's scope
    disposition is its file's (build_audit_bundle.mirrored_symbol_claim_status): the file is
    the unit of judgment. Re-observing the file's CHANGED_SURFACE row therefore re-observes
    its symbol rows, provided the census rebuild re-produced the same decomposition.
    """
    by_symbol: dict[str, tuple[int, str]] = {}
    rows: dict[tuple[int, str], set[str]] = defaultdict(set)
    for sym in machine["changed_symbol_ledger"]:
        key = (sym["pr_number"], sym["path"])
        by_symbol[sym["symbol_id"]] = key
        rows[key].update(str(c) for c in sym.get("claim_ids") or [])
    for ob in machine["audit_obligation_ledger"]:
        if ob["kind"] == "CHANGED_SYMBOL" and ob["subject"] in by_symbol:
            rows[by_symbol[ob["subject"]]].add(str(ob["obligation_id"]))
    return rows


def write_worklist(run: Path) -> dict:
    """runs/verification/worklist.json: what the verifier lane must re-observe, per PR."""
    req = required_ids(run)
    machine = req["machine"]
    files = symbol_rows_by_file(machine)
    expanded = set().union(*files.values()) if files else set()
    mechanical = {
        str(o["obligation_id"])
        for o in machine["audit_obligation_ledger"]
        if o["kind"] in {"CI_FAILURE", "REVIEW_THREAD"}
    }
    per_pr: dict[str, dict] = {
        str(n): {"files": {}, "judgment_ids": [], "probes": []} for n in req["prs"]
    }
    for ob in machine["audit_obligation_ledger"]:
        oid, n = str(ob["obligation_id"]), str(ob["pr_number"])
        if oid in expanded or oid in mechanical:
            continue
        if ob["kind"] == "CHANGED_SURFACE":
            per_pr[n]["files"][ob["subject"]] = {
                "surface_obligation": oid,
                "also_covers": sorted(files.get((ob["pr_number"], ob["subject"]), set())),
            }
        else:
            per_pr[n]["judgment_ids"].append(oid)
    machine_obligations = {str(o["obligation_id"]) for o in machine["audit_obligation_ledger"]}
    for oid in sorted(req["obligations"] - machine_obligations):  # OB-O-, OB-TD-, OB-CA-
        n = next((str(p) for p in req["prs"] if oid.endswith(f"-{p}")), None)
        per_pr[n or str(req["prs"][0])]["judgment_ids"].append(oid)
    for claim in machine["claim_validation_matrix"]:
        cid = str(claim["claim_id"])
        if cid not in expanded:
            for n in claim.get("pr_numbers") or req["prs"]:
                per_pr[str(n)]["judgment_ids"].append(cid)
    for pid in sorted(req["probes"]):
        per_pr[pid.split(":")[1]]["probes"].append(pid)
    doc = {
        "schema": "l9.pr-audit.verification-worklist/v1",
        "judgment_sha256": _sha256(run / "judgment.json"),
        "mechanical_ids": sorted(mechanical),
        "prs": per_pr,
        "how": "Re-observe each row on the exact head. Record one lanes/verify-<lane>.json "
        "commands[] entry per re-observation: command, head_sha, observed_head_sha when it read "
        "hosted CI, exit_code, measured_result, covers (ids from this worklist). Covering a "
        "file's surface_obligation also covers its also_covers ids. Never list an id you did "
        "not re-observe.",
    }
    out = run / VERIFY_DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / "worklist.json").write_text(json.dumps(doc, indent=1))
    return doc


def _fresh_snapshots(args: argparse.Namespace, run: Path, frozen: dict, tmp: Path) -> Path:
    if args.fresh_snapshots:
        return args.fresh_snapshots
    if not args.clone:
        raise SystemExit(
            "FAIL: verify needs --clone PATH (to re-collect the heads) or --fresh-snapshots DIR"
        )
    cmd = [
        PY,
        SCRIPTS / "collect_snapshot.py",
        "--repo",
        frozen["repository"],
        "--clone",
        args.clone,
        "--out",
        tmp,
    ]
    for p in frozen["prs"]:
        cmd += ["--pr", str(p["pr"])]
    step("re-collect snapshots at the frozen heads", *cmd)
    return tmp / "snapshots"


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
        raise SystemExit(
            "FAIL: write judgment.json before verify (its boundaries add obligation ids)"
        )
    if args.plan:
        doc = write_worklist(run)
        total = sum(
            len(v["files"]) + len(v["judgment_ids"]) + len(v["probes"]) for v in doc["prs"].values()
        )
        print(
            f"worklist: {run / VERIFY_DIR / 'worklist.json'} ({total} rows for the verifier lane)"
        )
        return
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    heads = {p["pr"]: p["head_sha"] for p in frozen["prs"]}
    req = required_ids(run)
    machine = req["machine"]
    files = symbol_rows_by_file(machine)
    commands: list[dict] = []
    stale: list[dict] = []
    rejected: list[dict] = []
    rebuilt: set[int] = set()
    with tempfile.TemporaryDirectory(prefix="l9-pr-audit-verify-") as tmp_name:
        tmp = Path(tmp_name)
        snaps = _fresh_snapshots(args, run, frozen, tmp)
        for n in req["prs"]:
            fresh = snaps / f"pr-{n}.json"
            head = json.loads(fresh.read_text()).get("head_sha") if fresh.is_file() else None
            if head != heads[n]:
                stale.append(
                    {
                        "pr": n,
                        "reason": f"re-collected head {head} is not the frozen head {heads[n]}",
                    }
                )
                continue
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
            if same:
                rebuilt.add(n)
            covers = sorted(
                str(o["obligation_id"])
                for o in machine["audit_obligation_ledger"]
                if same and o["pr_number"] == n and o["kind"] in {"CI_FAILURE", "REVIEW_THREAD"}
            )
            commands.append(
                {
                    "command": f"re-collect PR #{n} and rebuild its census ledger (build_change_ledger.py)",
                    "head_sha": heads[n],
                    "exit_code": 0 if same else 1,
                    "measured_result": (
                        f"ledger byte-identical to the frozen census (sha256 {_sha256(frozen_ledger)[:16]}); "
                        "CI failures and review threads re-read at the head"
                        if same
                        else "rebuilt ledger differs from the frozen census: the head's evidence moved"
                    ),
                    "provenance": "verify-phase",
                    "covers": covers,
                }
            )
    semantic = {}
    for path in sorted((run / "lanes").glob("*.json")):
        if not path.name.startswith("verify-"):
            doc = json.loads(path.read_text())
            semantic[doc["lane"]] = {p["pr"] for p in doc["prs"]}
    head_set = set(heads.values())
    pr_of_head = {h: n for n, h in heads.items()}
    observed_findings: set[str] = set()
    for path in sorted((run / "lanes").glob("verify-*.json")):
        doc = json.loads(path.read_text())
        lane = doc["verifier_lane"]
        observed_findings.update(v["finding_id"] for v in doc.get("verifications", []))
        for i, cmd in enumerate(doc.get("commands", [])):
            where = f"{path.name} commands[{i}]"
            n = pr_of_head.get(cmd["head_sha"])
            if cmd["head_sha"] not in head_set:
                rejected.append({"command": where, "reason": "not bound to a frozen head"})
                continue
            if n in semantic.get(lane, set()):
                rejected.append(
                    {"command": where, "reason": f"lane {lane} judged PR #{n}; it cannot verify it"}
                )
                continue
            observed = cmd.get("observed_head_sha")
            job = JOB_ID.search(cmd["command"])
            if observed is None and job and not args.offline:
                observed = _job_head(frozen["repository"], job.group(1))
            if observed is not None and observed != cmd["head_sha"]:
                stale.append(
                    {
                        "command": where,
                        "reason": f"observed {observed}, not the frozen head {cmd['head_sha']}",
                    }
                )
                continue
            covers = set(cmd["covers"])
            for (fn, fpath), extra in files.items():
                surface = next(
                    (
                        str(o["obligation_id"])
                        for o in machine["audit_obligation_ledger"]
                        if o["kind"] == "CHANGED_SURFACE"
                        and o["pr_number"] == fn
                        and o["subject"] == fpath
                    ),
                    None,
                )
                if surface in covers and fn in rebuilt:
                    covers |= extra
            commands.append(
                {
                    "command": cmd["command"],
                    "head_sha": cmd["head_sha"],
                    "exit_code": cmd["exit_code"],
                    "measured_result": cmd["measured_result"],
                    "provenance": f"verifier:{lane}",
                    "covers": sorted(covers),
                }
            )
    covered = set().union(*(set(c["covers"]) for c in commands)) if commands else set()
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "produced_by": PRODUCER,
        "judgment_sha256": _sha256(run / "judgment.json"),
        "head_by_pr": {str(n): heads[n] for n in req["prs"]},
        "commands": commands,
        "claim_ids": sorted(req["claims"] & covered),
        "obligation_ids": sorted(req["obligations"] & covered),
        "probe_ids": {
            str(n): sorted(k for k in _assembler().PROBES if probe_id(n, k) in covered)
            for n in req["prs"]
        },
        "observed_finding_ids": sorted(observed_findings),
    }
    uncovered = {
        "claim_ids": sorted(req["claims"] - covered),
        "obligation_ids": sorted(req["obligations"] - covered),
        "probe_ids": sorted(req["probes"] - covered),
        "stale": stale,
        "rejected": rejected,
    }
    out = run / VERIFY_DIR
    out.mkdir(parents=True, exist_ok=True)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=1))
    (out / "uncovered.json").write_text(json.dumps(uncovered, indent=1))
    gaps = (
        len(uncovered["claim_ids"]) + len(uncovered["obligation_ids"]) + len(uncovered["probe_ids"])
    )
    print(
        f"receipt: {len(commands)} commands; covered {len(receipt['claim_ids'])}/{len(req['claims'])} claims, "
        f"{len(receipt['obligation_ids'])}/{len(req['obligations'])} obligations, "
        f"{len(req['probes']) - len(uncovered['probe_ids'])}/{len(req['probes'])} probes; "
        f"{len(stale)} stale, {len(rejected)} rejected"
    )
    if gaps:
        print(
            f"uncovered: {gaps} ids, listed in {out / 'uncovered.json'}; finalize will record U-RECEIPT"
        )


def receipt_is_current(run: Path) -> str | None:
    """Why finalize must not use the receipt (it predates the judgment), or None."""
    path = run / VERIFY_DIR / "receipt.json"
    if not path.is_file():
        return None
    recorded = json.loads(path.read_text()).get("judgment_sha256")
    if recorded is not None and recorded != _sha256(run / "judgment.json"):
        return "judgment.json changed after verify wrote the receipt: re-run run_audit.py verify"
    return None


def finalize(args: argparse.Namespace) -> None:
    run: Path = args.run_dir
    if args.check:
        raise SystemExit(check(run))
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
    for v in audit["per_pr_verdicts"]:
        print(f"  #{v['pr_number']}: {v['merge_readiness']} {v['blocking_finding_ids'] or ''}")
    caught_only = [
        f["finding_id"]
        for f in audit["findings"]
        if f["detection"]["ci"] != "CAUGHT" and f["detection"]["bot_review"] != "CAUGHT"
    ]
    print(
        f"caught only by audit: {len(caught_only)} of {len(audit['findings'])} {caught_only or ''}"
    )
    gaps = [
        u["unknown_id"]
        for u in audit["residual_unknowns"]
        if u["unknown_id"].startswith(("U-PROBE-", "U-VERIFY-", "U-OBJECTIVE-"))
    ]
    if gaps:
        print(f"method gaps: {', '.join(gaps)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="phase", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--repo", required=True)
    p.add_argument("--clone", required=True, type=Path)
    p.add_argument("--run-dir", required=True, type=Path)
    p.add_argument("--pr", type=int, action="append", default=[])
    p.add_argument("--authority-root", type=Path)
    p.add_argument(
        "--authority-id",
        default="AUTH-REPO-LAW",
        help="authority_id the machine claims cite; declare it in judgment.json",
    )
    v = sub.add_parser("verify")
    v.add_argument("--run-dir", required=True, type=Path)
    v.add_argument("--plan", action="store_true", help="write the verifier worklist and stop")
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
    args = ap.parse_args()
    {"prepare": prepare, "verify": verify, "finalize": finalize}[args.phase](args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

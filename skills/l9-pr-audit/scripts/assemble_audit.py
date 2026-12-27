#!/usr/bin/env python3
"""Project bound census rows + semantic lane judgment into the canonical audit.json.

Inputs (all inside one run directory):
  frozen-pr-set.json, snapshots/pr-<n>.json   scripts/collect_snapshot.py
  ledgers/pr-<n>-ledger.json                  scripts/build_change_ledger.py
  canonical-binding.json                      scripts/verify_canonical_authority.py
  machine-rows.json                           build_audit_bundle.py --materialize-machine-rows
  lanes/*.json                                schemas/lane-findings.schema.json (one per lane)
  judgment.json                               schemas/judgment.schema.json (parent auditor)

This script decides nothing. Every verdict comes from a lane or from judgment.json; the
only computed outcomes are mechanical consequences the validator would demand anyway
(readiness preconditions observed on the head, unadjudicated machine rows recorded as
residual Unknowns). Repository-specific knowledge belongs in judgment.json, never here.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import build_audit_bundle as bab
import finding_threads
import law_seeds
import probe_facts
from jsonschema import Draft202012Validator

SKILL = Path(__file__).resolve().parent.parent
DOMAINS = sorted(bab.AUDIT_DOMAINS)
ANTI_BYPASS = sorted(bab.ANTI_BYPASS_KINDS)
# Evidence that records an execution: it must carry the revision it ran on and its result.
# MEASUREMENT (a timing or size sample) is the one the PERFORMANCE validator requires.
EXECUTION_TYPES = {"TEST", "CI", "RUNTIME", "MEASUREMENT"}
CONTROL_KINDS = {"SECURITY", "POLICY_ENFORCEMENT", "VALIDATION", "SOURCE_OF_TRUTH"}
CHANGE_DISCIPLINE_CLASSES = {"SCOPE", "PROPORTIONALITY", "SUPERSESSION"}
PROBES = (
    "adversarial_input",
    "base_discrimination",
    "merged_tree",
    "ci_causality",
    "ingress_reachability",
    "law_conformance",
)
OBJECTIVE_SOURCE_KIND = {
    "ISSUE": "ISSUE",
    "ORIGINAL_PROMPT": "ORIGINAL_PR_PROMPT",
    "USER": "LATEST_USER_INSTRUCTION",
    "PR_BODY": "PR_BODY",
}
REQUIREMENT_GAP_CLASSES = {"COMPLETENESS", "SCOPE"}
CLASS_DOMAIN = {
    "COMPLETENESS": "INTENT_SCOPE",
    "SCOPE": "INTENT_SCOPE",
    "PROPORTIONALITY": "LEVERAGE_SIMPLICITY",
    "CORRECTNESS": "RELIABILITY_OBSERVABILITY",
    "RELIABILITY": "RELIABILITY_OBSERVABILITY",
    "PERFORMANCE": "RELIABILITY_OBSERVABILITY",
    "ARCHITECTURE": "OWNERSHIP_AUTHORITY",
    "REVIEW": "OWNERSHIP_AUTHORITY",
    "CONTRACT": "COMMUNICATION_CONTRACTS",
    "PRESERVATION": "COMMUNICATION_CONTRACTS",
    "SOURCE_OF_TRUTH": "STRUCTURE_SOURCE_OF_TRUTH",
    "INVARIANT": "STRUCTURE_SOURCE_OF_TRUTH",
    "SECURITY": "SECURITY",
    "CI": "TESTING_VALIDATION",
    "TEST_QUALITY": "TESTING_VALIDATION",
    "CROSS_PR": "CROSS_PR",
    "SUPERSESSION": "CHANGE_DISCIPLINE",
}


class InputError(ValueError):
    pass


def load(path: Path) -> Any:
    return json.loads(path.read_text())


VERIFY_PRODUCER = "run_audit.py verify"
RECEIPT_SCHEMA = "l9.pr-audit.verification-run-receipt/v2"
RECEIPT_REL = Path("runs") / "verification" / "receipt.json"
CENSUS_IDENTICAL = "REBUILT_IDENTICAL"
# A PR that left the open set while its audit ran (run_audit.py verify): SETTLED merged at the
# audited head, SETTLED_CLOSED closed there without merging, SETTLED_MOVED either at another head.
CENSUS_SETTLED = "SETTLED"
CENSUS_SETTLED_CLOSED = "SETTLED_CLOSED"
CENSUS_SETTLED_MOVED = "SETTLED_MOVED"
CENSUS_ATTESTED = frozenset({CENSUS_IDENTICAL, CENSUS_SETTLED})
# The head this PR was audited at is gone for a PR stacked on it: it moved, or will never merge.
CENSUS_HEAD_GONE = frozenset({"STALE", CENSUS_SETTLED_CLOSED, CENSUS_SETTLED_MOVED})


def blocking_findings(
    lanes: list[dict[str, Any]], judgment: dict[str, Any]
) -> dict[str, list[int]]:
    """Every finding that blocks a merge after judgment.reconcile, with its PRs.

    These, and only these, need an independent verdict on their exact heads. The
    verification run and the assembler both read this one definition.
    """
    raw = {f["id"]: f for lane in lanes for f in lane["findings"]}
    for pf in judgment.get("parent_findings") or []:
        raw[pf["id"]] = pf
    reconcile = judgment.get("reconcile") or {}
    out: dict[str, list[int]] = {}
    for fid, f in sorted(raw.items()):
        override = reconcile.get(fid)
        if override["merge_blocking"] if override else f["merge_blocking"]:
            out[fid] = sorted(int(n) for n in f["prs"])
    return out


def load_verification_receipt(run: Path, frozen_heads: dict[str, str]) -> tuple[dict | None, str]:
    """The verification-run receipt at its exact path, or why it cannot attest.

    Only ``runs/verification/receipt.json`` is read, and only as ``run_audit.py verify``
    writes it: bound to the frozen heads, with a census result per PR and the verdict
    gaps it found. A receipt in another run folder is not this verification.
    """
    path = run / RECEIPT_REL
    if not path.is_file():
        return None, f"no {RECEIPT_REL.as_posix()} in the run directory"
    try:
        doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"{RECEIPT_REL.as_posix()} is not JSON: {exc}"
    if not isinstance(doc, dict) or doc.get("schema") != RECEIPT_SCHEMA:
        found = doc.get("schema") if isinstance(doc, dict) else None
        return None, (
            f"{RECEIPT_REL.as_posix()} schema is {found!r}, not {RECEIPT_SCHEMA}: "
            "re-run run_audit.py verify"
        )
    if doc.get("produced_by") != VERIFY_PRODUCER:
        return None, f"receipt was not produced by {VERIFY_PRODUCER}"
    head_by_pr = doc.get("head_by_pr")
    if (
        not isinstance(head_by_pr, dict)
        or {str(k): str(v) for k, v in head_by_pr.items()} != frozen_heads
    ):
        shown = sorted(head_by_pr.items()) if isinstance(head_by_pr, dict) else head_by_pr
        return None, (
            f"receipt head_by_pr {shown} does not bind the frozen heads "
            f"{sorted(frozen_heads.items())}"
        )
    census = doc.get("census")
    if not isinstance(census, dict) or set(map(str, census)) != set(frozen_heads):
        return None, "receipt census does not name every frozen PR"
    for field in ("missing_verdicts", "stale", "rejected"):
        if not isinstance(doc.get(field), list):
            return None, f"receipt {field} is not a list"
    if not isinstance(doc.get("verdicts"), dict):
        return None, "receipt verdicts is not a map"
    if not isinstance(doc.get("judgment_sha256"), str) or not isinstance(
        doc.get("verify_sha256"), dict
    ):
        return None, (
            "receipt carries no judgment_sha256 / verify_sha256 digests, so nothing binds it "
            "to the judgment and verdicts it attests: re-run run_audit.py verify"
        )
    # The digests are compared here as well as in run_audit.py finalize, so a direct assembler
    # run cannot attest a judgment or verdicts the receipt was not written for. They are plain
    # sha256: integrity against later edits, not authentication of who wrote them.
    if doc["judgment_sha256"] != hashlib.sha256((run / "judgment.json").read_bytes()).hexdigest():
        return (
            None,
            "judgment.json changed after verify wrote the receipt: re-run run_audit.py verify",
        )
    current = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((run / "lanes").glob("verify-*.json"))
    }
    if doc["verify_sha256"] != current:
        return None, (
            "a lanes/verify-*.json changed after verify wrote the receipt: re-run run_audit.py verify"
        )
    return doc, "present and head-bound"


def receipt_gaps(
    receipt: dict | None,
    receipt_state: str,
    prs: list[int],
    blockers: dict[str, list[int]] | None = None,
    computed_missing: list[str] | None = None,
    stacked_on: dict[int, int] | None = None,
    tested_with: dict[int, list[int]] | None = None,
) -> dict[int, list[str]]:
    """PR -> what keeps the receipt from attesting it; an empty list means it is attested.

    A gap withholds only the PRs it concerns: a drifted census its own PR, a moved head its own
    PR and every open PR stacked above it, a merge at another head also the open PRs tested with
    it, a missing or stale verdict the PRs of that finding. No usable receipt, or a gap that names
    neither, concerns every PR.

    ``stacked_on`` (child -> parent, from the frozen set) carries the stack: a child's merged-tree
    test ran on the parent's audited head, so it says nothing once that head is gone.
    ``tested_with`` (PR -> its overlap partners, unaudited stack neighbours included) are the other
    edges of that test, and the lanes test everything they and the stack connect as one tree. The
    rest of that group is not in the PR's own content, so only a member that merged at another
    head counts: its base now holds content nobody tested with the PR. A PR that is no longer open is
    past both questions: how it ended decides.

    ``computed_missing`` is the assembler's own count of merge-blocking findings with no
    decided verdict in the verify files it loaded. The receipt's self-report is never trusted
    alone: a blocker the receipt omits is still a gap.
    """
    gaps: dict[int, list[str]] = {n: [] for n in prs}
    if receipt is None:
        return {n: [receipt_state] for n in prs}

    def concern(fid: object) -> list[int]:
        return [n for n in (blockers or {}).get(str(fid), prs) if n in gaps] or list(prs)

    left: dict[int, str] = {}  # PR -> how its audited head went away
    landed: set[int] = set()  # of those, the ones that merged
    for key, state in receipt["census"].items():
        if state == CENSUS_SETTLED_MOVED:
            row = next((r for r in receipt.get("settled") or [] if r.get("pr") == int(key)), {})
            text = (
                f"#{key} {'merged' if row.get('merged') else 'closed'} during the audit at "
                f"{str(row.get('head_sha'))[:12]}, not at the audited head"
            )
        elif state == CENSUS_SETTLED_CLOSED:
            text = f"#{key} was closed without merging during the audit"
        elif state not in CENSUS_ATTESTED:
            text = f"census not rebuilt identically: #{key} {state}"
        else:
            continue
        gaps[int(key)].append(text)
        if state in CENSUS_HEAD_GONE:
            left[int(key)] = f"#{key}'s head moved" if state == "STALE" else text
        if state == CENSUS_SETTLED_MOVED and row.get("merged"):
            landed.add(int(key))
    edges: dict[int, set[int]] = defaultdict(set)
    for n, others in [
        *(tested_with or {}).items(),
        *((c, [p]) for c, p in (stacked_on or {}).items()),
    ]:
        for other in others:
            edges[n].add(other)
            edges[other].add(n)

    def above(n: int) -> set[int]:
        found: set[int] = set()
        todo = [n]
        while todo:
            at = todo.pop()
            todo += [c for c, p in (stacked_on or {}).items() if p == at and c not in found]
            found |= {c for c, p in (stacked_on or {}).items() if p == at}
        return found

    for n in prs:
        if str(receipt["census"].get(str(n))).startswith(CENSUS_SETTLED):
            continue
        seen = {n}
        parent = (stacked_on or {}).get(n)
        while parent is not None and parent not in seen:
            if parent in left:
                gaps[n].append(
                    f"#{n} is stacked on #{parent} and was tested on its audited head; {left[parent]}"
                )
            seen.add(parent)
            parent = (stacked_on or {}).get(parent)
        group, todo = {n}, [n]
        while todo:
            found = edges[todo.pop()] - group
            group |= found
            todo += found
        for other in sorted((group & landed) - seen):
            how = (
                f"#{other} is stacked on #{n}, which"
                if other in above(n)
                else f"#{n} overlaps #{other} and"
                if other in edges[n]
                else f"#{n} was tested in one tree with #{other} and"
            )
            gaps[n].append(f"{how} was tested with its audited head; {left[other]}")
    missing = set(receipt["missing_verdicts"])
    for fid in sorted(missing):
        for n in concern(fid):
            gaps[n].append(f"merge-blocking finding without an independent verdict: {fid}")
    for fid in sorted(set(computed_missing or []) - missing):
        for n in concern(fid):
            gaps[n].append(
                f"receipt omits merge-blocking finding {fid}, which has no decided verdict in "
                "lanes/verify-*.json"
            )
    for item in receipt["stale"]:
        named = item.get("pr")
        text = (
            f"stale: {named or item.get('finding_id') or item.get('where')} ({item.get('reason')})"
        )
        for n in [named] if named in gaps else concern(item.get("finding_id")):
            gaps[n].append(text)
    return gaps


def safe_next_action(
    judgment: dict[str, Any],
    *,
    ready: list[int],
    settled: set[int],
    prs: list[int],
    blockers: list[str],
) -> dict[str, str]:
    """The one next action. It never merges a PR of SETTLED: those already merged or closed.

    The parent may have written its own in judgment.json before such a PR left the open set. Any
    text that names one, whatever it says to do with it, is out of date and is derived here
    instead. A number inside a longer token (a finding id, a version) names no PR.
    """
    written = judgment.get("minimum_safe_next_action")
    named = re.findall(r"(?<![\w.-])(\d+)(?![\w-]|\.\d)", written["action"] if written else "")
    if written and not settled & set(map(int, named)):
        return written
    # A single-PR audit has no merge order (judgment.schema.json); its one PR is the candidate.
    order = judgment["merge_order"] or (prs if len(prs) == 1 else [])
    mergeable = [n for n in order if n in ready and n not in settled]
    if mergeable:
        return {
            "action": f"Merge #{mergeable[0]}.",
            "rationale": "First ready PR in the proven merge order.",
            "expected_evidence": "Merge commit on the default branch.",
        }
    if not blockers and settled >= set(prs):
        return {
            "action": "None: every audited PR is already merged or closed.",
            "rationale": "No finding blocks and nothing is left to merge.",
            "expected_evidence": "None.",
        }
    return {
        "action": f"Remediate {next(iter(blockers), 'the residual Unknowns')}.",
        "rationale": "Highest-priority blocker in this audit.",
        "expected_evidence": "Closing validation passes on the new head.",
    }


def _projected_obligation_ids(
    machine: dict[str, Any], prs: list[int], judgment: dict[str, Any]
) -> set[str]:
    """Obligation ids assemble will emit, known before PASS and READY are stamped."""
    ids = {
        str(row["obligation_id"])
        for row in machine.get("audit_obligation_ledger", [])
        if isinstance(row, dict) and row.get("obligation_id")
    }
    for n in prs:
        ids.add(f"OB-O-{n}")
        ids.add(f"OB-TD-{n}")
        for boundary in judgment.get("boundaries") or []:
            if not isinstance(boundary, dict) or boundary.get("kind") not in CONTROL_KINDS:
                continue
            if boundary.get("control") is None or not boundary.get("boundary_id"):
                continue
            ids.add(f"OB-CA-{boundary['boundary_id']}-{n}")
    return ids


def schema_check(doc: Any, schema_name: str, label: str) -> None:
    schema = load(SKILL / "schemas" / schema_name)
    problems = [
        f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}"
        for e in Draft202012Validator(schema).iter_errors(doc)
    ]
    if problems:
        raise InputError(f"{label} violates {schema_name}:\n  " + "\n  ".join(problems[:20]))


def execution_fields(e: dict[str, Any], head: str) -> dict[str, str]:
    """Execution evidence (TEST, CI, RUNTIME, MEASUREMENT) from a lane carries the head it was
    audited for, the revision it ran on and its result; any other type carries none of them."""
    if e["evidence_type"] not in EXECUTION_TYPES:
        return {}
    rev = e.get("revision") or "UNKNOWN"
    result = e.get("result") or "UNKNOWN"
    if rev == "UNKNOWN":  # an outcome needs the exact revision it was observed on
        result = "UNKNOWN"
    return {"source_head_sha": head, "tested_revision_sha": rev, "validation_result": result}


def evidence(
    eid: str,
    etype: str,
    repo: str,
    revision: str,
    path: str,
    locator: str,
    fact: str,
    props: list[str],
    state: str = "CONFIRMED",
    **extra: Any,
) -> dict[str, Any]:
    item = {
        "evidence_id": eid,
        "evidence_type": etype,
        "epistemic_state": state,
        "repository": repo,
        "revision": revision,
        "path_or_check": path or locator[:200],
        "locator": locator[:500],
        "fact_proven": fact[:2000],
        "properties_discriminated": sorted(set(props)),
        "redaction_state": "NOT_APPLICABLE",
        "findings_using_this_evidence": [],
    }
    item.update(extra)
    return item


def pick(records: list[dict[str, Any]], prop: str, path: str | None = None) -> list[str]:
    """Evidence ids among a finding's records that declare ``prop``.

    A lane states which property each record discriminates; projection follows that
    declaration instead of the record's position. With ``path``, only records about that exact
    path count: a record about another path, or about no path, never certifies this one.
    An empty result means the lane never proved ``prop`` (for ``path``: never proved it about
    that path), and the caller refuses it.
    """
    proving = [r for r in records if prop in r["proves"]]
    if path is not None:
        proving = [r for r in proving if r["path"] == path]
    return [r["eid"] for r in proving]


TEST_RUN_SCHEMA = "l9.pr-audit.test-run/v1"


def load_test_run(run: Path, rel: str) -> tuple[dict | None, str | None]:
    """The run_tests.py record a validation run cites, or why it cannot back the claim."""
    path = run / rel
    if not path.is_file():
        return None, f"{rel} does not exist (run the command with scripts/run_tests.py)"
    try:
        record = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"{rel} is not JSON: {exc}"
    schema = load(SKILL / "schemas" / "test-run.schema.json")
    problems = sorted(e.message for e in Draft202012Validator(schema).iter_errors(record))
    if problems:
        return None, f"{rel} violates test-run.schema.json: {problems[0]}"
    return record, None


def test_run_errors(run: Path, where: str, entry: dict[str, Any]) -> list[str]:
    """A cited record must be the very run the lane claims: same commit, command and result."""
    record, why = load_test_run(run, entry["test_run"])
    if record is None:
        return [f"{where}: {why}"]
    errors = []
    # A merged tree is a tree with no commit of its own: it is cited by its tree sha.
    if entry["tested_revision"] not in [*record["commits"], record["tree_sha"]]:
        errors.append(
            f"{where}: tested_revision {entry['tested_revision'][:12]} is not a commit of "
            f"{entry['test_run']} (it ran {record['ref']}, tree {record['tree_sha'][:12]})"
            + (
                ""
                if record["commits"]
                else f"; a merged tree has no commit: cite its tree_sha {record['tree_sha']}"
            )
        )
    if entry["command"] != record["command"]:
        errors.append(
            f"{where}: command {entry['command']!r} is not the recorded {record['command']!r}"
        )
    if entry["result"] != record["result"]:
        errors.append(
            f"{where}: claims {entry['result']}, {entry['test_run']} recorded {record['result']}"
        )
    return errors


def quick_selection(run: Path | None) -> dict[str, list[str]] | None:
    """PR -> the test paths a lane must run on its head, else None.

    Set only when lanes.plan.json chose the quick profile AND the audit runs head tests
    itself (``head_tests: run``; a plan written before that field existed means run).
    """
    if run is None or not (run / "lanes.plan.json").is_file():
        return None
    plan = json.loads((run / "lanes.plan.json").read_text())
    # head_tests ci: CI owns the head's tests (the required checks are its validation
    # evidence), so there is no selection for a lane to run and no gap to report.
    if plan.get("profile") != "quick" or plan.get("head_tests", "run") == "ci":
        return None
    return {str(k): v["files"] for k, v in (plan.get("test_selection") or {}).items()}


def covers(tokens: set[str], path: str) -> bool:
    """A command covers a test path when it names it, or a directory above it."""
    return any(path == t or path.startswith(t.rstrip("/") + "/") for t in tokens)


def validate_lane(
    lane: dict[str, Any],
    frozen: dict[str, Any],
    snaps: dict[int, dict[str, Any]],
    judgment: dict[str, Any] | None,
    standalone: bool,
    ledgers: dict[int, dict[str, Any]] | None = None,
    run: Path | None = None,
) -> list[str]:
    """Every rule one lane file breaks, collected rather than raised on the first.

    It reads only this lane, the frozen set, the snapshots and (when present) judgment.json,
    so a lane can check itself before any other lane exists. ``standalone`` adds the rules a
    whole run checks across lanes: every changed file of the lane's PRs dispositioned, and a
    NOT_MET or PARTIAL requirement naming one of the lane's own gap findings.
    """
    name = lane.get("lane", "?")
    schema = load(SKILL / "schemas" / "lane-findings.schema.json")
    problems = sorted(
        (".".join(map(str, e.absolute_path)) or "<root>") + f": {e.message}"
        for e in Draft202012Validator(schema).iter_errors(lane)
    )
    if problems:
        return [f"lanes/{name}.json violates lane-findings.schema.json: {p}" for p in problems[:20]]
    errors: list[str] = []
    ext_heads = {e["pr"]: e["head_sha"] for e in frozen.get("external_prs", [])}
    findings = lane["findings"]
    law = law_seeds.load(run)
    for rec in lane["prs"]:
        n = rec["pr"]
        if n not in snaps:
            errors.append(f"lane {name} judged PR #{n}, which is not in the frozen set")
            continue
        if rec["head_sha"] != snaps[n]["head_sha"]:
            errors.append(
                f"lane {name} judged PR #{n} at {rec['head_sha'][:12]}, frozen head is "
                f"{snaps[n]['head_sha'][:12]}: re-run the lane"
            )
        if run is not None:
            for i, entry in enumerate(rec["validation_runs"]):
                if entry.get("test_run"):
                    errors.extend(
                        test_run_errors(run, f"lane {name} PR #{n} validation_runs[{i}]", entry)
                    )
        selection = quick_selection(run)
        if selection is not None:
            ran: set[str] = set()
            for entry in rec["validation_runs"]:
                if entry.get("test_run") and entry["tested_revision"] == rec["head_sha"]:
                    record, _ = load_test_run(run, entry["test_run"])  # type: ignore[arg-type]
                    if record:
                        ran |= set(record["argv"])
            missed = [f for f in selection.get(str(n), []) if not covers(ran, f)]
            if missed:
                errors.append(
                    f"lane {name} PR #{n}: the quick profile selected {len(missed)} test path(s) "
                    f"no recorded run on the head covers ({', '.join(missed[:5])}): run them "
                    "with run_tests.py; a lane may widen the selection, never narrow it"
                )
        # A probe the facts rule out may be omitted; a NOT_APPLICABLE the facts refute is not.
        errors.extend(
            probe_facts.contradictions(
                n, rec.get("probes") or {}, frozen, snaps[n], (ledgers or {}).get(n), law
            )
        )
        # Every law seed the census drew for this PR is ruled, with a locator; a VIOLATED
        # one names a finding of this PR (semantic-lane.md § law_conformance).
        errors.extend(
            law_seeds.ruling_errors(n, rec, law, {f["id"] for f in findings if n in f["prs"]})
        )
        if snaps[n]["intent"].get("linked_issues") and rec["objective_source"] == "PR_BODY":
            errors.append(
                f"PR #{n} links issues {[i['number'] for i in snaps[n]['intent']['linked_issues']]}: "
                "judge completeness against them (objective_source ISSUE), not the PR body"
            )
        names_path = {p for f in findings if n in f["prs"] for p in f["implementation_surfaces"]}
        for s in rec["scope_fidelity"]:
            if s["disposition"] == "SCOPE_EXTENSION" and s["path"] not in names_path:
                errors.append(
                    f"PR #{n} {s['path']} is SCOPE_EXTENSION without a finding naming it in "
                    "implementation_surfaces"
                )
        if standalone:
            covered = {s["path"] for s in rec["scope_fidelity"]}
            missing = [f["path"] for f in snaps[n]["files"] if f["path"] not in covered]
            if missing:
                errors.append(
                    f"lane {name} must disposition every changed file of #{n} in scope_fidelity; "
                    "missing: " + ", ".join(missing[:20])
                )
            gap_ids = {
                f["id"]
                for f in findings
                if n in f["prs"] and f["finding_class"] in REQUIREMENT_GAP_CLASSES
            }
            for r in rec["requirements"]:
                if (
                    r["status"] in {"NOT_MET", "PARTIAL"}
                    and not set(r.get("finding_ids", [])) & gap_ids
                ):
                    errors.append(
                        f"PR #{n} requirement {r['id']} is {r['status']} but names no "
                        "COMPLETENESS/SCOPE finding for this PR"
                    )
    authorities = {a["authority_id"] for a in (judgment or {}).get("authorities", [])}
    for f in findings:
        fid = f["id"]
        stray = sorted(set(f["prs"]) - set(snaps))
        if stray:
            errors.append(
                f"{fid}: PRs {stray} are not in the frozen set"
                + (
                    "; name an open PR outside the audit set in external_prs"
                    if set(stray) <= set(ext_heads)
                    else ""
                )
            )
        outside = f.get("external_prs") or []
        if sorted(set(outside) & set(snaps)):
            errors.append(
                f"{fid}: external_prs {sorted(set(outside) & set(snaps))} are audited PRs; list them in prs"
            )
        if sorted(set(outside) - set(ext_heads)):
            errors.append(
                f"{fid}: external PRs {sorted(set(outside) - set(ext_heads))} are not bound in "
                "frozen-pr-set.json external_prs (re-run prepare so the collector freezes their heads)"
            )
        if judgment is not None and f["authority"] not in authorities:
            errors.append(f"{fid}: authority {f['authority']} is not declared in judgment.json")
        errors += public_text_errors(f, snaps, run)
        proving = {
            e.get("path")
            for e in f["evidence"]
            if "implementation_surface" in (e.get("proves") or ["behavior_mismatch"])
        }
        unproven = [p for p in f["implementation_surfaces"] if p not in proving]
        if unproven:
            errors.append(
                f"{fid}: implementation surfaces {unproven} have no evidence record about that "
                "path proving implementation_surface; a record about another path does not "
                "certify it"
            )
    for i, r in enumerate(lane["cross_pr"], 1):
        if r.get("external_pr"):
            stray = sorted(set(r["prs"]) - set(snaps))
            if stray:
                errors.append(
                    f"lane {name} cross_pr item {i} names PRs {stray} outside the frozen set; "
                    "the PR that is not audited goes in external_pr"
                )
    seen: set[str] = set()
    for disp in lane.get("domain_dispositions", []):
        d, st = disp["domain"], disp["status"]
        if d in seen:
            errors.append(f"lane {name} dispositions domain {d} more than once")
        seen.add(d)
        lane_fail = any(
            CLASS_DOMAIN.get(f["finding_class"], "CHANGE_DISCIPLINE") == d
            or (d == "CHANGE_DISCIPLINE" and f["finding_class"] in CHANGE_DISCIPLINE_CLASSES)
            for f in findings
        )
        if st == "FAIL" and not lane_fail:
            errors.append(
                f"lane {name} dispositions {d} FAIL but records no finding in that domain; "
                "a FAIL domain needs the finding that fails it"
            )
        if st == "PASS" and not any(e["status"] == "CONFIRMED" for e in disp["evidence"]):
            errors.append(
                f"lane {name} dispositions {d} PASS without CONFIRMED evidence; "
                "record the evidence or disposition the domain UNKNOWN"
            )
    return errors


def public_text_errors(
    f: dict[str, Any], snaps: dict[int, dict[str, Any]], run: Path | None
) -> list[str]:
    """Paths of the auditing machine in text that becomes a public review thread."""
    roots = finding_threads.machine_roots(*([run.resolve()] if run is not None else []))
    audited = "\n".join(
        str(part.get(k) or "")
        for n in f["prs"]
        for part in (snaps.get(n) or {}).get("files", [])
        for k in ("base_content", "head_content", "patch")
    )
    texts = {k: f[k] for k in ("title", "expected", "observed", "closure_condition")}
    texts["closing_validation.procedure"] = f["closing_validation"]["procedure"]
    for i, e in enumerate(f["evidence"]):
        texts[f"evidence[{i}].locator"], texts[f"evidence[{i}].fact"] = e["locator"], e["fact"]
    return [
        f"{f['id']}: {where} names {leaked}, which exists only on this machine and would be "
        "published in the PR thread; name the repository file, the command or the test record"
        for where, text in texts.items()
        if (leaked := finding_threads.local_paths(text, roots, audited))
    ]


def bot_detection(f: dict[str, Any], snaps: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """The finding's detection, where "the bot missed it" needs a bot review that ran.

    A skipped or rate-limited bot read nothing, so its silence is NOT_APPLICABLE. A snapshot
    collected before ``bot_review_ran`` existed leaves the lane's word.
    """
    detection = dict(f["detection"])
    ran = [snaps[n].get("bot_review_ran") for n in f["prs"] if n in snaps]
    if detection["bot_review"] == "MISSED" and ran and all(r is False for r in ran):
        detection["bot_review"] = "NOT_APPLICABLE"
        detection["evidence"] += " (No bot review ran on this PR.)"
    return detection


def caught_only_note(findings: list[dict[str, Any]]) -> tuple[list[str], str]:
    """Findings neither CI nor a bot caught, and what each signal's silence is worth."""
    ids = [
        f["finding_id"]
        for f in findings
        if f["detection"]["ci"] != "CAUGHT" and f["detection"]["bot_review"] != "CAUGHT"
    ]
    read = sum(
        1 for f in findings if f["finding_id"] in ids and f["detection"]["bot_review"] == "MISSED"
    )
    return ids, (
        f"{len(ids)} of {len(findings)} were caught only by this audit (CI did not catch them; a bot "
        f"review ran and missed {read}, none ran for the other {len(ids) - read})"
    )


def assemble(run: Path) -> dict[str, Any]:
    # A swarm-auditor bundle (scripts/swarm_audit.py) is one auditor's evidence; assembling it
    # into a deep audit would present single-auditor work as lane-and-verifier work.
    if (run / "swarm-audit.json").exists():
        raise InputError(
            "run directory holds a swarm-auditor bundle (topology single-auditor); "
            "it is not a deep-audit run and cannot be assembled into audit.json"
        )
    frozen = load(run / "frozen-pr-set.json")
    repo, main_sha = frozen["repository"], frozen["default_branch_sha"]
    snaps = {p["pr"]: load(run / "snapshots" / f"pr-{p['pr']}.json") for p in frozen["prs"]}
    ledgers = {n: load(run / "ledgers" / f"pr-{n}-ledger.json") for n in snaps}
    prs = sorted(snaps)
    # Open PRs outside the audit set, frozen with their heads by the collector. A record
    # may name one (stack parent, stacked child, overlap partner) only through external_prs.
    ext_heads = {e["pr"]: e["head_sha"] for e in frozen.get("external_prs", [])}

    def bind_external(where: str, inside: list[int], outside: list[int]) -> list[dict[str, Any]]:
        stray = sorted(set(inside) - set(snaps))
        if stray:
            raise InputError(
                f"{where}: PRs {stray} are not in the frozen set"
                + (
                    "; name an open PR outside the audit set in external_prs"
                    if set(stray) <= set(ext_heads)
                    else ""
                )
            )
        audited = sorted(set(outside) & set(snaps))
        if audited:
            raise InputError(f"{where}: external_prs {audited} are audited PRs; list them in prs")
        unbound = sorted(set(outside) - set(ext_heads))
        if unbound:
            raise InputError(
                f"{where}: external PRs {unbound} are not bound in frozen-pr-set.json external_prs "
                "(re-run prepare so the collector freezes their heads)"
            )
        return [{"pr_number": n, "head_sha": ext_heads[n]} for n in sorted(set(outside))]

    machine = load(run / "machine-rows.json")
    binding = load(run / "canonical-binding.json")
    binding = binding.get("canonical_authority_binding", binding)
    judgment = load(run / "judgment.json")
    schema_check(judgment, "judgment.schema.json", "judgment.json")
    lanes, verifications = [], []
    for path in sorted((run / "lanes").glob("*.json")):
        doc = load(path)
        if path.name.startswith("verify-"):
            schema_check(doc, "finding-verification.schema.json", f"lanes/{path.name}")
            # The verifier is named by its file: lanes/verify-<verifier_lane>.json. A file that
            # names another lane inside would let the exclusion check the wrong lane's PRs.
            if path.name != f"verify-{doc['verifier_lane']}.json":
                raise InputError(
                    f"lanes/{path.name} declares verifier_lane {doc['verifier_lane']!r}; "
                    f"a verify file is named verify-<verifier_lane>.json"
                )
            verifications.append(doc)
        else:
            schema_check(doc, "lane-findings.schema.json", f"lanes/{path.name}")
            lanes.append(doc)
    if not lanes:
        raise InputError("no lane outputs in lanes/; run the semantic lanes first")
    # Every per-lane rule, reported together so a lane fixes them in one pass.
    lane_errors = [
        e
        for lane in lanes
        for e in validate_lane(lane, frozen, snaps, judgment, False, ledgers, run)
    ]
    if lane_errors:
        raise InputError("\n".join(lane_errors))
    # A probe the lane omitted is NOT_APPLICABLE when the census rules it out, else NOT_DONE.
    law = law_seeds.load(run)
    if law is not None:
        cited = {a["source"].split("#", 1)[0] for a in judgment["authorities"]}
        uncited = [f for f in law["law_files"] if f not in cited]
        if uncited:
            raise InputError(
                f"judgment.json authorities cite no source for law files {uncited} the census "
                "seeded from (prepare --law-file): declare each as an authority"
            )
    derived = {n: probe_facts.derived_probes(n, frozen, snaps[n], ledgers[n], law) for n in prs}
    for lane in lanes:
        for rec in lane["prs"]:
            rec["probes"] = probe_facts.complete(rec.get("probes") or {}, derived[rec["pr"]])
    # judgment.schema.json merge_order: a single-PR audit has no merge order, and the validator
    # requires an empty cross_pr_evidence_pack.merge_order for it.
    if len(prs) == 1 and judgment["merge_order"]:
        raise InputError(
            f"judgment.json merge_order must be empty for a single-PR audit (got {judgment['merge_order']}); "
            "a PR outside the frozen set is named through external_prs, never merge_order"
        )

    covered = {p["pr"] for lane in lanes for p in lane["prs"]}
    if covered != set(prs):
        raise InputError(
            f"lanes must cover the frozen PR set exactly: missing={sorted(set(prs) - covered)}, extra={sorted(covered - set(prs))}"
        )
    for lane in lanes:
        for p in lane["prs"]:
            if p["head_sha"] != snaps[p["pr"]]["head_sha"]:
                raise InputError(
                    f"lane {lane['lane']} judged PR #{p['pr']} at {p['head_sha'][:12]}, frozen head is {snaps[p['pr']]['head_sha'][:12]}: re-run the lane"
                )

    frozen_heads = {str(p): snaps[p]["head_sha"] for p in sorted(snaps)}
    receipt, receipt_state = load_verification_receipt(run, frozen_heads)
    projected_obligations = _projected_obligation_ids(machine, prs, judgment)
    # A PR is attested when the receipt is bound, its census was rebuilt byte-identically at an
    # unmoved head (or it merged at that head), and each of its merge-blocking findings has an
    # independent verdict on its exact head. PASS, SURVIVED, and READY below all read
    # ``attested``; they do not re-derive it later.
    decided_in_docs = {
        v["finding_id"]
        for doc in verifications
        for v in doc["verifications"]
        if v["verdict"] in ("REPRODUCED", "NOT_REPRODUCED")
    }
    computed_missing = sorted(set(blocking_findings(lanes, judgment)) - decided_in_docs)
    stacked_on = {p["pr"]: p["stacked_on"] for p in frozen["prs"] if p.get("stacked_on")}
    gaps_by_pr = receipt_gaps(
        receipt,
        receipt_state,
        prs,
        blocking_findings(lanes, judgment),
        computed_missing,
        stacked_on,
        {
            p["pr"]: [
                *(p.get("overlaps_with") or []),
                *(p.get("stacked_under_external") or []),
                *([p["stacked_on_external"]] if p.get("stacked_on_external") else []),
            ]
            for p in frozen["prs"]
        },
    )
    attested = {n: not gaps_by_pr[n] for n in prs}
    census = {n: receipt["census"].get(str(n)) if receipt else None for n in prs}
    settled = {n for n in prs if str(census[n]).startswith(CENSUS_SETTLED)}
    # Closed, or merged at another head, while the audit ran: nothing is left to re-audit, so its
    # gap is reported (U-SETTLED-<n>) and withholds its own READY without blocking convergence.
    settled_out = [n for n in prs if n in settled and census[n] != CENSUS_SETTLED]

    # Lane PR records: several lanes may judge one PR; lists merge, the most severe readiness wins.
    lane_pr: dict[int, dict[str, Any]] = {}
    for lane in lanes:
        for rec in lane["prs"]:
            cur = lane_pr.setdefault(rec["pr"], {})
            for k, v in rec.items():
                if isinstance(v, list):
                    cur[k] = cur.get(k, []) + [x for x in v if x not in cur.get(k, [])]
                elif k == "readiness" and cur.get(k) in {"NOT_READY", "UNKNOWN"}:
                    continue
                elif k not in cur or k in {"readiness", "merge_conflict_with_main"}:
                    cur[k] = v

    # Beyond-CI probes: the method that finds what CI and bot review miss. Applicability is
    # machine-checked from the census (probe_facts, in validate_lane); the rest are judged.
    probe_gaps: dict[int, list[str]] = {}
    for n in prs:
        probes = lane_pr[n]["probes"]
        probe_gaps[n] = [k for k in PROBES if probes[k]["status"] == "NOT_DONE"]
        if snaps[n]["intent"].get("linked_issues") and lane_pr[n]["objective_source"] == "PR_BODY":
            raise InputError(
                f"PR #{n} links issues {[i['number'] for i in snaps[n]['intent']['linked_issues']]}: "
                "judge completeness against them (objective_source ISSUE), not the PR body"
            )

    authorities = {a["authority_id"]: a for a in judgment["authorities"]}
    guard = judgment.get("mutation_guard") or next(
        (a for a, x in authorities.items() if x["kind"] == "MUTATION_GUARD"), None
    )
    if guard is None:
        raise InputError("judgment.json needs one MUTATION_GUARD authority")
    components = judgment["components"]

    def component_for(path: str) -> str:
        best = max(
            (
                (len(pref), c["component_id"])
                for c in components
                for pref in c["path_prefixes"]
                if path.startswith(pref)
            ),
            default=None,
        )
        return best[1] if best else components[0]["component_id"]

    ev: dict[str, dict[str, Any]] = {e["evidence_id"]: e for e in machine["shared_evidence_index"]}

    def add(item: dict[str, Any]) -> str:
        ev[item["evidence_id"]] = item
        return item["evidence_id"]

    for aid, a in authorities.items():
        add(
            evidence(
                f"E-{aid}",
                "CONTRACT",
                repo,
                main_sha,
                a["source"].split("#")[0],
                f"{a['source']}@{main_sha}",
                f"{a['source']} governs: {a['scope']}.",
                ["authority_resolution", "merge_blocking_basis"]
                + (["mutation_guard_resolution"] if aid == guard else [])
                + (["validation_procedure"] if aid == judgment["validation_authority"] else []),
            )
        )
    # ---- per-PR bindings and evidence (merge gates are bound per PR base branch)
    bindings, anti_bypass, val_ids_by_pr, ready_pre = [], [], {}, {}
    for n in prs:
        s, lp, head = snaps[n], lane_pr[n], snaps[n]["head_sha"]
        rules = s.get("merge_rules") or {
            "source": "UNAVAILABLE",
        }
        rules_known = rules.get("source") not in {None, "UNAVAILABLE"}
        required = list(rules.get("required_status_checks") or [])
        classic = rules.get("classic_protection") or {}
        classic_status = str(classic.get("status") or "UNKNOWN")
        add(
            evidence(
                f"E-MERGE-RULES-{n}",
                "CONFIGURATION",
                repo,
                s["base_ref_sha"],
                rules.get("source", "UNAVAILABLE"),
                rules.get("source", "UNAVAILABLE"),
                f"Merge gates for base '{s['base_ref']}': required checks {required}, required workflows "
                f"{rules.get('required_workflows')}, approvals {rules.get('required_approving_review_count')}, "
                f"thread resolution {rules.get('required_review_thread_resolution')}; "
                f"classic protection {classic_status}.",
                ["required_check_identity"],
            )
        )
        add(
            evidence(
                f"E-DIFF-{n}",
                "DIFF",
                repo,
                head,
                f"PR #{n} diff",
                f"{s['base_sha'][:12]}...{head[:12]}",
                f"Semantic lane inspected every changed file of #{n} at {head[:12]}: {lp['objective']}",
                ["anti_bypass_coverage", "scope_fidelity"]
                + [f"anti_bypass:{k}" for k in ANTI_BYPASS]
                + [f"audit_domain:{d}" for d in DOMAINS],
            )
        )
        runs = {r["name"]: r for r in s["check_runs"]}
        check_ids = []
        for name in required:
            r = runs.get(name)
            if r is None:
                continue
            check_ids.append(
                add(
                    evidence(
                        f"E-REQ-{n}-{len(check_ids) + 1}",
                        "CI",
                        repo,
                        head,
                        name,
                        f"check_run {r['id']}",
                        f"Required check '{name}' concluded {r['conclusion']} on {head[:12]}.",
                        ["required_check_identity", "mandatory_validation"],
                        source_head_sha=head,
                        tested_revision_sha=head,
                        validation_result="PASS" if r["conclusion"] == "success" else "FAIL",
                    )
                )
            )
        threads = s["review_threads"]
        dispositions = {t["thread_id"]: t["semantic_disposition"] for t in lp["review_threads"]}
        unresolved = [t for t in threads if not t["is_resolved"]]
        classified = sum(
            1 for t in unresolved if dispositions.get(t["thread_id"], "UNKNOWN") != "UNKNOWN"
        )
        add(
            evidence(
                f"E-REVIEW-{n}",
                "REVIEW_THREAD",
                repo,
                head,
                f"pulls/{n}/review_threads",
                f"ccr/review_threads + comment bodies (PR #{n})",
                f"{len(threads)} threads, {len(unresolved)} unresolved in UI; dispositions: "
                + "; ".join(f"{k}={v}" for k, v in dispositions.items()),
                ["review_thread_coverage"],
            )
        )
        vids = []
        for i, run_ in enumerate(lp["validation_runs"], 1):
            if run_["tested_revision"] == "UPSTREAM":
                vids.append(
                    add(
                        evidence(
                            f"E-VAL-{n}-{i}",
                            "DEPENDENCY_GRAPH",
                            repo,
                            head,
                            "upstream verification",
                            run_["command"],
                            f"{run_['result']}: {run_['properties_discriminated']}",
                            ["closure_property"],
                        )
                    )
                )
                continue
            on_head = run_["tested_revision"] == head
            rel = run_.get("test_run")
            pinned = (
                rel is not None
                and receipt is not None
                and (receipt.get("test_runs") or {}).get(rel)
                == hashlib.sha256((run / rel).read_bytes()).hexdigest()
            )
            if pinned:
                # Executed evidence: run_tests.py ran this command on this tree and the
                # receipt pins the record's bytes, so the result is the record's, not the
                # lane's word. Mandatory validation still needs the complete receipt.
                record, _ = load_test_run(run, rel)
                assert record is not None  # validate_lane refused an unreadable record
                counts = ", ".join(
                    f"{record[k]} {k}" for k in ("passed", "failed", "errors") if record[k]
                )
                props = ["closure_property"] + (
                    ["mandatory_validation"]
                    if on_head and record["result"] == "PASS" and attested[n]
                    else []
                )
                vids.append(
                    add(
                        evidence(
                            f"E-VAL-{n}-{i}",
                            "TEST",
                            repo,
                            head,
                            "validation run",
                            run_["command"],
                            f"executed ({rel}): {record['result']} on "
                            f"{run_['tested_revision'][:12]} (tree {record['tree_sha'][:12]})"
                            + (f"; {counts}" if counts else "")
                            + f": {run_['properties_discriminated']}",
                            props,
                            source_head_sha=head,
                            tested_revision_sha=run_["tested_revision"],
                            validation_result=record["result"],
                        )
                    )
                )
                continue
            # A lane's validation run is lane-reported: the v2 receipt does not re-run it. A
            # complete receipt attests the frozen heads, a byte-identical census and an
            # independent verdict on every blocker; only then does a lane PASS on the head
            # count as mandatory validation, and its record still says lane-reported.
            proven_pass = on_head and run_["result"] == "PASS" and attested[n]
            props = ["closure_property"] + (["mandatory_validation"] if proven_pass else [])
            vids.append(
                add(
                    evidence(
                        f"E-VAL-{n}-{i}",
                        "TEST",
                        repo,
                        head,
                        "validation run",
                        run_["command"],
                        f"lane-reported: {run_['result']} on {run_['tested_revision'][:12]}: "
                        f"{run_['properties_discriminated']}",
                        props,
                        source_head_sha=head,
                        tested_revision_sha=run_["tested_revision"],
                        validation_result=(
                            "PASS"
                            if proven_pass
                            else "NOT_EXECUTED"
                            if run_["result"] == "PASS"
                            else run_["result"]
                        ),
                    )
                )
            )
        val_ids_by_pr[n] = vids
        # An empty resolved requirement set is satisfied vacuously; unreadable rules never are.
        required_green = (
            rules_known
            and len(check_ids) == len(required)
            and all(ev[c]["validation_result"] == "PASS" for c in check_ids)
        )
        wf_runs = s.get("workflow_runs", [])
        workflows_green = rules_known and all(
            any(w["path"] == path and w["conclusion"] == "success" for w in wf_runs)
            for path in rules.get("required_workflows") or []
        )
        approvals = sum(a["on_head"] for a in s.get("approvals", []))
        add(
            evidence(
                f"E-PROBES-{n}",
                "TEST",
                repo,
                head,
                f"PR #{n} beyond-CI probes",
                f"lane probes for #{n}",
                (
                    "lane-reported: "
                    + "; ".join(
                        f"{k}={lp['probes'][k]['status']}: {lp['probes'][k]['evidence']}"
                        for k in PROBES
                    )
                )[:2000],
                ["closure_property"],
                source_head_sha=head,
                tested_revision_sha=head,
                validation_result=("PASS" if not probe_gaps[n] and attested[n] else "NOT_EXECUTED"),
            )
        )
        ready_pre[n] = {
            "beyond-CI probes complete ("
            + ", ".join(probe_gaps[n] or ["all done"])
            + ")": not probe_gaps[n],
            "complete verification receipt (heads, census, blocker verdicts)"
            + "".join(f"; {gap}" for gap in gaps_by_pr[n]): attested[n],
            "classic branch protection resolved (or proven absent)": classic_status != "UNKNOWN",
            "merge rules readable for the base branch": rules_known,
            "required checks green on head": required_green,
            "required workflows green on head": workflows_green,
            "no merge conflict with base": lp["merge_conflict_with_main"] is False,
            # Whatever the ruleset demands (references/audit-protocol.md, readiness): the bundle
            # validator refuses READY beside an open thread, so it must be withheld here.
            f"no unresolved review thread at the freeze ({len(unresolved)} open)": not unresolved,
            "approvals meet merge rules (distinct reviewers on head)": approvals
            >= int(rules.get("required_approving_review_count") or 0),
            "passing validation on head": any(
                "mandatory_validation" in ev[v]["properties_discriminated"]
                for v in vids
                if ev[v]["evidence_type"] == "TEST"
            ),
            "not draft": not s["draft"],
        }
        bindings.append(
            {
                "pr_number": n,
                "url": f"https://github.com/{repo}/pull/{n}",
                "state": "open",
                "draft": s["draft"],
                "base_branch": s["base_ref"],
                "base_sha": s["base_sha"],
                "head_branch": s["head_ref"],
                "head_sha": head,
                "mergeability": {False: "MERGEABLE", True: "CONFLICTING"}.get(
                    lp["merge_conflict_with_main"], "UNKNOWN"
                ),
                "changed_files": [
                    {
                        "path": f["path"],
                        "status": f["status"],
                        "additions": f["additions"],
                        "deletions": f["deletions"],
                    }
                    for f in s["files"]
                ],
                "required_check_resolution": {
                    "status": ("RESOLVED" if required else "NONE") if rules_known else "UNKNOWN",
                    "checks": required,
                    "evidence_ids": [f"E-MERGE-RULES-{n}"] + check_ids,
                },
                "review_thread_coverage": {
                    "unresolved_discovered": len(unresolved),
                    "classified": classified,
                    "unresolved_remaining": len(unresolved),
                    "status": "COMPLETE" if classified == len(unresolved) else "INCOMPLETE",
                    "evidence_ids": [f"E-REVIEW-{n}"],
                },
            }
        )
        anti_bypass.append(
            {
                "pr_number": n,
                "checks": [
                    {"kind": k, "status": "PASS", "evidence_ids": [f"E-DIFF-{n}"]}
                    for k in ANTI_BYPASS
                ],
            }
        )

    # ---- findings
    raw = {f["id"]: f for lane in lanes for f in lane["findings"]}
    author = {f["id"]: lane["lane"] for lane in lanes for f in lane["findings"]}
    lane_schema = load(SKILL / "schemas" / "lane-findings.schema.json")
    finding_schema = {**lane_schema["$defs"]["finding"], "$defs": lane_schema["$defs"]}
    leaks: list[str] = []
    for pf in judgment.get("parent_findings", []):
        Draft202012Validator(finding_schema).validate(pf)
        leaks += public_text_errors(pf, snaps, run)
        raw[pf["id"]] = pf
        author[pf["id"]] = "parent"
    if leaks:
        raise InputError("judgment.json parent_findings:\n" + "\n".join(leaks))
    # Bind every finding's PRs before anything indexes the frozen heads by them.
    external_by_fid = {
        fid: bind_external(fid, f["prs"], f.get("external_prs") or []) for fid, f in raw.items()
    }
    verdicts_by_fid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    judged_by = {lane["lane"]: {p["pr"] for p in lane["prs"]} for lane in lanes}
    for doc in verifications:
        for v in doc["verifications"]:
            if v["finding_id"] not in raw:
                raise InputError(
                    f"verification of unknown finding {v['finding_id']} in verify-{doc['verifier_lane']}"
                )
            if author[v["finding_id"]] == doc["verifier_lane"]:
                raise InputError(
                    f"{v['finding_id']} was verified by its own author lane {doc['verifier_lane']}; use an independent verifier"
                )
            # A semantic lane may cross-verify another lane's finding, never one on a PR it judged.
            own = sorted(
                judged_by.get(doc["verifier_lane"], set()) & set(raw[v["finding_id"]]["prs"])
            )
            if own:
                raise InputError(
                    f"{v['finding_id']} was verified by lane {doc['verifier_lane']}, which judged PR "
                    f"{own}; a lane never verifies a PR it judged"
                )
            bound = {h["pr"]: h["head_sha"] for h in v["pr_heads"]}
            expected = {p: snaps[p]["head_sha"] for p in raw[v["finding_id"]]["prs"]}
            if bound != expected:
                raise InputError(
                    f"verification of {v['finding_id']} in verify-{doc['verifier_lane']} is bound to {bound}, "
                    f"but the frozen heads are {expected}: re-run the verifier. pr_heads must name "
                    f"exactly the finding's prs {raw[v['finding_id']]['prs']}; cite a stack base in "
                    "evidence, not in pr_heads"
                )
            verdicts_by_fid[v["finding_id"]].append({**v, "verifier_lane": doc["verifier_lane"]})
    unverified_blockers: list[tuple[str, list[int]]] = []
    findings, surfaces, dep_graph, regression, extra_paths = [], [], [], [], defaultdict(set)
    for fid, f in sorted(raw.items()):
        if f["authority"] not in authorities:
            raise InputError(f"{fid}: authority {f['authority']} is not declared in judgment.json")
        f_external = external_by_fid[fid]
        head = snaps[f["prs"][0]]["head_sha"]
        eids = []
        # The lane's own records only: an independent verifier proves the defect occurs on the
        # head, never its origin or where the fix lands, so its records are not projected here.
        records: list[dict[str, Any]] = []
        for i, e in enumerate(f["evidence"], 1):
            extra = execution_fields(e, head)
            eids.append(
                add(
                    evidence(
                        f"E-{fid}-{i}",
                        e["evidence_type"],
                        repo,
                        e.get("revision") or head,
                        e.get("path") or e["locator"][:200],
                        e["locator"],
                        e["fact"],
                        e.get("proves") or ["behavior_mismatch"],
                        state=e["status"],
                        **extra,
                    )
                )
            )
            records.append(
                {
                    "eid": eids[-1],
                    "proves": set(e.get("proves") or ["behavior_mismatch"]),
                    "path": e.get("path"),
                    "execution": e["evidence_type"] in EXECUTION_TYPES,
                }
            )
        override = judgment["reconcile"].get(fid)
        blocking = override["merge_blocking"] if override else f["merge_blocking"]
        verification_note = None
        if blocking:
            # A finding blocks a merge only after an independent lane reproduced it.
            seen = verdicts_by_fid.get(fid, [])
            for i, v in enumerate(seen, 1):
                eids.append(
                    add(
                        evidence(
                            f"E-VERIFY-{fid}-{i}",
                            "TEST",
                            repo,
                            head,
                            f"independent verification by {v['verifier_lane']}",
                            "; ".join(v["evidence"])[:500],
                            f"{v['verdict']}: {v['rationale']}",
                            ["behavior_mismatch", "finding_origin"],
                            source_head_sha=head,
                            tested_revision_sha=head,
                            validation_result="FAIL" if v["verdict"] == "REPRODUCED" else "UNKNOWN",
                        )
                    )
                )

            verdict_set = {v["verdict"] for v in seen}
            if "NOT_REPRODUCED" in verdict_set and "REPRODUCED" not in verdict_set:
                blocking = False
                verification_note = "Independent verification could not reproduce it: " + "; ".join(
                    f"{v['verifier_lane']}: {v['rationale']}" for v in seen
                )
            elif "REPRODUCED" not in verdict_set:
                unverified_blockers.append((fid, f["prs"]))
        aid = f["authority"]
        impl = f["implementation_surfaces"]
        basis_ids = (
            list(
                dict.fromkeys(
                    pick(records, "merge_blocking_basis")
                    + pick(records, "pre_existing_blocking_relevance")
                )
            )
            or eids[:1]
        )
        for p in impl:
            extra_paths[p].update(f["prs"])
        owner_class = f.get("remediation_owner_class") or (
            "HUMAN" if f["finding_class"] == "REVIEW" else "CODEBASE"
        )
        findings.append(
            {
                "finding_id": fid,
                "finding_class": f["finding_class"],
                "severity": f["severity"],
                "confidence": f["confidence"],
                "affected_prs": f["prs"],
                **({"external_prs": f_external} if f_external else {}),
                "repository_revision": main_sha,
                "pr_head_bindings": [
                    {"pr_number": p, "head_sha": snaps[p]["head_sha"]} for p in f["prs"]
                ],
                "governing_authority": {
                    "authority_id": aid,
                    "rule": f.get("authority_rule") or authorities[aid]["scope"],
                    "source": {"path": authorities[aid]["source"]},
                    "enforcement_refs": [],
                },
                "ownership": {
                    "semantic_owner": component_for(impl[0])
                    if impl
                    else components[0]["component_id"],
                    "execution_owner": "remediation-executor",
                    "mutation_guard": guard,
                    "remediation_owner_class": owner_class,
                },
                "evidence_ids": eids,
                "observed_behavior": f["observed"],
                "expected_behavior": f["expected"],
                "proof_of_mismatch": "; ".join(e["fact"] for e in f["evidence"])[:2000],
                "impact": f["title"],
                "root_cause": f["observed"][:1500],
                "root_cause_state": f["root_cause_state"],
                "behavioral_closure_condition": f["closure_condition"],
                "closing_validation": [
                    {
                        "property": "closure_property",
                        "command_or_check": f["closing_validation"]["procedure"],
                        "required_result": "PASS",
                        "execution_kind": f["closing_validation"]["kind"],
                        "authority_id": judgment["validation_authority"],
                        "evidence_ids": [f"E-{judgment['validation_authority']}"],
                    }
                ],
                "origin": f["origin"],
                "origin_evidence_ids": pick(records, "finding_origin") or eids[:1],
                "merge_blocking_basis": {
                    "status": "BLOCKING" if blocking else "NON_BLOCKING",
                    "authority_id": aid if blocking else None,
                    "rationale": verification_note
                    or (override or {}).get("rationale")
                    or f.get("merge_blocking_basis")
                    or (
                        "Blocking per lane judgment."
                        if blocking
                        else "Does not violate a merge-gating rule on the audited head."
                    ),
                    "evidence_ids": [f"E-{aid}", *basis_ids] if blocking else eids[:1],
                },
                "merge_blocking": blocking,
                "detection": bot_detection(f, snaps),
            }
        )
        # Surface proof is per path: each implementation surface is certified only by a record
        # about that exact path that declares implementation_surface (semantic-lane.md).
        surface_ids = {p: pick(records, "implementation_surface", path=p) for p in impl}
        unproven = [p for p in impl if not surface_ids[p]]
        if unproven:
            raise InputError(
                f"{fid}: implementation surfaces {unproven} have no evidence record about that "
                "path proving implementation_surface; a record about another path does not "
                "certify it"
            )
        auth_path = authorities[aid]["source"].split("#")[0].strip()
        surfaces.append(
            {
                "finding_id": fid,
                "authoritative_surfaces": [auth_path] if bab.safe_repo_path(auth_path) else [],
                "implementation_surfaces": impl,
                "coupled_surfaces": [],
                "excluded_false_leads": [],
                "surface_evidence": [
                    {
                        "path": p,
                        "role": "IMPLEMENTATION",
                        "evidence_ids": surface_ids[p],
                        "reason": "Lane evidence locates the defect on this surface.",
                    }
                    for p in impl
                ],
            }
        )
        dep_graph.append(
            {
                "finding_id": fid,
                "depends_on_findings": [],
                "shared_root_cause": None,
                "affected_prs": f["prs"],
                "remediation_order_class": "INDEPENDENT",
            }
        )
        regression.append(
            {
                "finding_id": fid,
                "existing_regression_test": None,
                "missing_negative_boundary": None,
                "reproduction_command": None,
                "pre_remediation_result": "UNKNOWN",
                "expected_post_remediation_result": f["closure_condition"][:500],
                "evidence_ids": [r["eid"] for r in records if r["execution"]][:1] or eids[:1],
            }
        )
    fmap = {f["finding_id"]: f for f in findings}
    by_path: dict[tuple[int, str], list[str]] = defaultdict(list)
    for f, sv in zip(findings, surfaces):
        for p in sv["implementation_surfaces"]:
            for n in f["affected_prs"]:
                by_path[(n, p)].append(f["finding_id"])

    # ---- unknowns
    unknowns: list[dict[str, Any]] = []

    def unknown(
        uid: str,
        desc: str,
        affected: list[int],
        concl: str,
        readiness: bool,
        needed: str,
        owner: str = "UNKNOWN",
        convergence: bool = True,
        external: list[dict[str, Any]] | None = None,
    ) -> str:
        unknowns.append(
            {
                "unknown_id": uid,
                "description": desc,
                "affected_prs": affected,
                **({"external_prs": external} if external else {}),
                "affected_conclusion": concl,
                "blocks_readiness": readiness,
                "blocks_convergence": convergence,
                "evidence_needed": needed,
                "owner_class": owner,
            }
        )
        return uid

    if binding.get("status") != "ADMITTED_AND_CURRENT":
        unknown(
            "U-CANON",
            f"Canonical global law is {binding.get('status')} "
            f"({(binding.get('authority_status') or {}).get('reason', 'no reason recorded')}); no global invariant is cited.",
            prs,
            "global invariant coverage",
            False,
            "Bind an ADMITTED_AND_CURRENT canonical bundle and re-run the audit.",
            "HUMAN",
        )
    unread_rules = [
        n for n in prs if (snaps[n].get("merge_rules") or {}).get("source") in {None, "UNAVAILABLE"}
    ]
    if unread_rules:
        unknown(
            "U-MERGE-RULES",
            "Ruleset merge gates could not be read for these PRs' base branches.",
            unread_rules,
            "required-check identity",
            True,
            "GET repos/<repo>/rules/branches/<base> with read access.",
            "HUMAN",
        )
    for n in prs:
        for k in probe_gaps[n]:
            unknown(
                f"U-PROBE-{n}-{k}",
                f"PR #{n}: the {k} probe was not done: {lane_pr[n]['probes'][k]['evidence']}",
                [n],
                "correctness beyond CI and bot review",
                False,
                f"Run the {k} probe on the exact head (references/semantic-lane.md) and record its evidence.",
                "VALIDATION_ONLY",
            )
        if lane_pr[n]["objective_source"] == "PR_BODY":
            unknown(
                f"U-OBJECTIVE-{n}",
                f"PR #{n}: completeness was judged against the PR's own description; no linked issue or recorded requester ask exists.",
                [n],
                "objective completeness",
                False,
                "Link the originating issue or record the requester's ask, then re-judge the requirements.",
                "HUMAN",
            )
    if quick_selection(run) is not None:
        unknown(
            "U-PROFILE-QUICK",
            "Quick profile: each PR's tests were the selected tests only (changed tests, tests "
            "importing a changed module, a changed skill's test directory), not the suites "
            "around them; coverage beyond that selection is not claimed.",
            prs,
            "validation coverage",
            False,
            "Re-run prepare with --profile deep for full-breadth test evidence.",
            "VALIDATION_ONLY",
        )
    for fid, affected in unverified_blockers:
        unknown(
            f"U-VERIFY-{fid}",
            f"Merge-blocking finding {fid} has not been reproduced by an independent verifier lane.",
            affected,
            "merge-blocking finding precision",
            False,
            "Run a verifier lane (not the author) and record REPRODUCED or NOT_REPRODUCED in lanes/verify-<lane>.json.",
            "VALIDATION_ONLY",
        )
    for lane in lanes:
        for i, u in enumerate(lane["unknowns"], 1):
            affected = u.get("prs") or [p["pr"] for p in lane["prs"]]
            unknown(
                f"U-{lane['lane']}-{i}",
                u["what"],
                affected,
                u["blocks"],
                bool(u.get("blocks_readiness")),
                u["evidence_needed"],
                external=bind_external(
                    f"unknown {i} of lane {lane['lane']}", affected, u.get("external_prs") or []
                ),
            )
    for i, u in enumerate(judgment.get("unknowns", []), 1):
        affected = u.get("prs", prs)
        unknown(
            f"U-J-{i}",
            u["what"],
            affected,
            u["blocks"],
            u["blocks_readiness"],  # required by judgment.schema.json
            u["evidence_needed"],
            external=bind_external(f"judgment unknown {i}", affected, u.get("external_prs") or []),
        )
    # Lane cross_pr items naming external_pr: a dependency on a PR in any repository that is
    # neither audited nor bound by the collector (owner/repo#n plus head). It is reported as a
    # dependency and a residual Unknown on the audited PR(s): never a second audited subject,
    # never a cross_pr_evidence_pack relationship. Whether it blocks readiness is the lane's
    # stated judgment; it does not block convergence, because the audit of the frozen set is
    # complete while the external PR's state stays an Unknown.
    ext_blocked: dict[int, list[str]] = defaultdict(list)
    for lane in lanes:
        for i, r in enumerate(lane["cross_pr"], 1):
            ext = r.get("external_pr")
            if not ext:
                continue
            stray = sorted(set(r["prs"]) - set(snaps))
            if stray:
                raise InputError(
                    f"lane {lane['lane']} cross_pr item {i} names PRs {stray} outside the frozen set; "
                    "the PR that is not audited goes in external_pr"
                )
            ref = f"{ext['repository']}#{ext['number']}@{ext['head_sha'][:12]}"
            uid = unknown(
                f"U-XPR-EXT-{lane['lane']}-{i}",
                f"Dependency ({r['relationship']}) of PR(s) {sorted(r['prs'])} on external PR {ref}, "
                f"outside the audited set: {r['evidence']} Consequence: {r['consequence']}",
                sorted(r["prs"]),
                f"state of external dependency {ext['repository']}#{ext['number']}",
                r["blocks_readiness"],
                f"Observe {ext['repository']}#{ext['number']} at head {ext['head_sha']} and record "
                "its merge state, or audit it in its own run.",
                "HUMAN",
                convergence=False,
            )
            if r["blocks_readiness"]:
                for n in r["prs"]:
                    ext_blocked[n].append(f"external dependency {ref} unresolved ({uid})")

    # ---- verdicts
    verdicts, ready_prs = [], []
    for n in prs:
        lp = lane_pr[n]
        mine = [f for f in findings if n in f["affected_prs"]]
        blockers = sorted(f["finding_id"] for f in mine if f["merge_blocking"])
        unmet = [k for k, ok in ready_pre[n].items() if not ok] + ext_blocked[n]
        vids = val_ids_by_pr[n]
        mandatory = [v for v in vids if "mandatory_validation" in ev[v]["properties_discriminated"]]
        mandatory += [
            e["evidence_id"]
            for e in ev.values()
            if e["evidence_id"].startswith(f"E-REQ-{n}-") and e.get("validation_result") == "PASS"
        ]
        if blockers:
            readiness = "NOT_READY"
        elif lp["readiness"] == "READY" and not unmet:
            readiness = "READY_WITH_NON_BLOCKING_NOTES" if mine else "READY"
            ready_prs.append(n)
        else:
            why = (
                "; ".join(unmet)
                if unmet
                else f"lane verdict {lp['readiness']}: {lp['readiness_basis']}"
            )
            unknown(
                f"U-READY-{n}",
                f"PR #{n} has no merge-blocking finding but readiness is not established: {why}",
                [n],
                "merge readiness",
                True,
                "Satisfy the listed preconditions on the exact head and re-run.",
                "HUMAN" if unmet else "VALIDATION_ONLY",
                convergence=False,
            )
            readiness = "UNKNOWN"
        verdicts.append(
            {
                "pr_number": n,
                "completeness": "FAIL"
                if any(f["finding_class"] in {"COMPLETENESS", "SCOPE"} for f in mine)
                else "PASS",
                "correctness": "FAIL"
                if any(
                    f["finding_class"] in {"CORRECTNESS", "RELIABILITY", "SECURITY"}
                    and f["origin"] != "PRE_EXISTING"
                    for f in mine
                )
                else "PASS",
                "architecture_alignment": "FAIL"
                if any(
                    f["finding_class"] in {"ARCHITECTURE", "SOURCE_OF_TRUTH", "CONTRACT"}
                    and f["origin"] != "PRE_EXISTING"
                    for f in mine
                )
                else "PASS",
                "validation_sufficiency": "PASS" if mandatory else "UNKNOWN",
                "mandatory_validation_evidence_ids": sorted(set(mandatory)),
                "merge_readiness": readiness,
                "blocking_finding_ids": blockers,
                "blocking_unknown_ids": [],
            }
        )

    # ---- failed checks (only those a lane tied to a finding)
    failed_checks = []
    for n in prs:
        lane_ci = {c["check"]: c for c in lane_pr[n]["ci"]}
        for i, c in enumerate(snaps[n]["ci_failures"], 1):
            fid = (lane_ci.get(c["name"]) or {}).get("finding_id")
            if not fid or fid not in fmap:
                continue
            head = snaps[n]["head_sha"]
            eid = add(
                evidence(
                    f"E-CHK-{n}-{i}",
                    "CI",
                    repo,
                    head,
                    c["name"],
                    f"check_run {c['check_run_id']}",
                    f"Check '{c['name']}' concluded {c['conclusion']} on {head[:12]}.",
                    ["ci_state"],
                    source_head_sha=head,
                    tested_revision_sha=head,
                    validation_result="FAIL",
                )
            )
            failed_checks.append(
                {
                    "pr_number": n,
                    "source_head_sha": head,
                    "tested_revision_sha": head,
                    "check": c["name"],
                    "workflow_job": None,
                    "failing_step": None,
                    "failure_class": {
                        "ENVIRONMENT": "ENVIRONMENT",
                        "PRE_EXISTING": "CI_PIPELINE",
                    }.get(lane_ci[c["name"]]["causality"], "CODEBASE"),
                    "local_reproducibility": "NOT_ATTEMPTED",
                    "local_reproduction_command": None,
                    "evidence_ids": [eid],
                    "affected_finding_ids": [fid],
                }
            )

    # ---- cross-PR: deterministic stack edges + lane relationships
    rels = []
    for p in frozen["prs"]:
        if p.get("stacked_on"):
            eid = add(
                evidence(
                    f"E-STACK-{p['pr']}",
                    "CROSS_PR_INTERACTION",
                    repo,
                    snaps[p["pr"]]["head_sha"],
                    "frozen-pr-set.json",
                    f"#{p['pr']} base {p['base_ref']}",
                    f"PR #{p['pr']} is based on PR #{p['stacked_on']}'s head branch.",
                    ["cross_pr_relationship"],
                )
            )
            rels.append(
                {
                    "relationship_id": f"XPR-STACK-{p['pr']}",
                    "prs": sorted([p["pr"], p["stacked_on"]]),
                    "relationship_type": "STACKED_BASE",
                    "consequence": f"#{p['stacked_on']} merges before #{p['pr']} (or #{p['pr']} is retargeted).",
                    "evidence_ids": [eid],
                }
            )
        edges = ([(p["stacked_on_external"], p["pr"])] if p.get("stacked_on_external") else []) + [
            (p["pr"], child) for child in p.get("stacked_under_external") or []
        ]
        for parent, child in edges:
            outside = parent if parent != p["pr"] else child
            eid = add(
                evidence(
                    f"E-STACK-{child}-ON-{parent}",
                    "CROSS_PR_INTERACTION",
                    repo,
                    snaps[p["pr"]]["head_sha"],
                    "frozen-pr-set.json",
                    f"#{child} based on #{parent}'s head branch",
                    f"PR #{child} is based on PR #{parent}'s head branch; #{outside} is outside the audit set.",
                    ["cross_pr_relationship"],
                )
            )
            rels.append(
                {
                    "relationship_id": f"XPR-STACK-{child}-ON-{parent}",
                    "prs": [p["pr"]],
                    "external_prs": [{"pr_number": outside, "head_sha": ext_heads[outside]}],
                    "relationship_type": "STACKED_BASE",
                    "consequence": f"#{parent} merges before #{child} (or #{child} is retargeted).",
                    "evidence_ids": [eid],
                }
            )
    for lane in lanes:
        for i, r in enumerate(lane["cross_pr"], 1):
            if r.get("external_pr"):  # a residual Unknown (U-XPR-EXT-*), never a relationship
                continue
            eid = add(
                evidence(
                    f"E-XPR-{lane['lane']}-{i}",
                    "CROSS_PR_INTERACTION",
                    repo,
                    main_sha,
                    f"cross-PR {r['prs']}",
                    f"lane {lane['lane']}",
                    r["evidence"],
                    ["cross_pr_relationship"],
                )
            )
            r_external = bind_external(
                f"cross_pr {i} of lane {lane['lane']}", r["prs"], r.get("external_prs") or []
            )
            rels.append(
                {
                    "relationship_id": f"XPR-{lane['lane']}-{i}",
                    "prs": sorted(r["prs"]),
                    **({"external_prs": r_external} if r_external else {}),
                    "relationship_type": r["relationship"],
                    "consequence": r["consequence"],
                    "evidence_ids": [eid],
                }
            )

    # ---- machine rows: adjudicate only what lane judgment states
    scope = {
        (n, s["path"]): s["disposition"] for n, lp in lane_pr.items() for s in lp["scope_fidelity"]
    }
    obligations = []
    for ob in machine["audit_obligation_ledger"]:
        ob = copy.deepcopy(ob)
        n = ob["pr_number"]
        if ob["kind"] == "CHANGED_SURFACE":
            fids = by_path.get((n, ob["subject"]), [])
            disp = scope.get((n, ob["subject"]))
            if fids:
                ob.update(status="FINDING", finding_ids=fids, evidence_ids=[f"E-DIFF-{n}"])
            elif disp and disp not in {"UNKNOWN", "SCOPE_EXTENSION"}:
                ob.update(status="PASS", evidence_ids=[f"E-DIFF-{n}"])
        elif ob["kind"] == "CI_FAILURE":
            linked = [
                c for c in failed_checks if c["pr_number"] == n and c["check"] == ob["subject"]
            ]
            if linked:
                ob.update(
                    status="FINDING",
                    finding_ids=linked[0]["affected_finding_ids"],
                    evidence_ids=linked[0]["evidence_ids"],
                )
        elif ob["kind"] == "REVIEW_THREAD":
            disp = {
                t["thread_id"]: t["semantic_disposition"] for t in lane_pr[n]["review_threads"]
            }.get(ob["subject"])
            if disp in {"ADDRESSED", "OBSOLETE"}:
                ob.update(status="PASS", evidence_ids=[f"E-REVIEW-{n}"])
        obligations.append(ob)

    undispositioned = [
        f"#{n} {f['path']}" for n in prs for f in snaps[n]["files"] if (n, f["path"]) not in scope
    ]
    if undispositioned:
        raise InputError(
            "lanes must disposition every changed file in scope_fidelity; missing: "
            + ", ".join(undispositioned[:20])
        )
    changed_surfaces = []
    for n in prs:
        for f in snaps[n]["files"]:
            disp = scope.get((n, f["path"]), "UNKNOWN")
            fids = by_path.get((n, f["path"]), [])
            if disp == "SCOPE_EXTENSION" and not fids:
                raise InputError(
                    f"PR #{n} {f['path']} is SCOPE_EXTENSION without a finding naming it in implementation_surfaces"
                )
            changed_surfaces.append(
                {
                    "pr_number": n,
                    "path": f["path"],
                    "disposition": disp,
                    "objective_ids": [f"O-{n}"],
                    "evidence_ids": [f"E-DIFF-{n}"],
                    "finding_ids": fids,
                }
            )

    objective_rows, td_rows, control_rows = [], [], []
    for n in prs:
        # Completeness is the requester's requirements, each MET or backed by a finding.
        scope_f = []
        for r in lane_pr[n]["requirements"]:
            if r["status"] in {"NOT_MET", "PARTIAL"}:
                named = [
                    fid
                    for fid in r.get("finding_ids", [])
                    if fid in fmap
                    and n in fmap[fid]["affected_prs"]
                    and fmap[fid]["finding_class"] in REQUIREMENT_GAP_CLASSES
                ]
                if not named:
                    raise InputError(
                        f"PR #{n} requirement {r['id']} is {r['status']} but names no COMPLETENESS/SCOPE finding for this PR"
                    )
                scope_f += [x for x in named if x not in scope_f]
        statuses = {r["status"] for r in lane_pr[n]["requirements"]}
        status = (
            "NOT_IMPLEMENTED"
            if statuses & {"NOT_MET", "PARTIAL"}
            else "UNPROVEN"
            if "UNKNOWN" in statuses
            else "SATISFIED"
        )
        objective_rows.append(
            {
                "objective_id": f"O-{n}",
                "status": status,
                "implementation_evidence_ids": [f"E-DIFF-{n}"],
                "validation_evidence_ids": val_ids_by_pr[n],
                "finding_ids": scope_f,
            }
        )
        obligations.append(
            {
                "obligation_id": f"OB-O-{n}",
                "pr_number": n,
                "kind": "OBJECTIVE",
                "subject": f"O-{n}",
                "status": {"SATISFIED": "PASS", "NOT_IMPLEMENTED": "FINDING"}.get(
                    status, "UNKNOWN"
                ),
                "evidence_ids": [f"E-DIFF-{n}"],
                "finding_ids": scope_f if status == "NOT_IMPLEMENTED" else [],
            }
        )
        source_files = [
            a["path"]
            for a in ledgers[n].get("artifact_inventory", [])
            if a.get("classification") == "SOURCE"
        ]
        test_files = [
            a["path"]
            for a in ledgers[n].get("artifact_inventory", [])
            if a.get("classification") == "TEST"
        ]
        discriminating = lane_pr[n]["probes"]["base_discrimination"]["status"] == "DONE"
        td_status = (
            "DISCRIMINATING"
            if discriminating
            else "NOT_APPLICABLE"
            if not source_files
            else "UNKNOWN"
        )
        td_rows.append(
            {
                "test_obligation_id": f"TD-{n}",
                "pr_number": n,
                "production_surface": ", ".join(source_files)[:500]
                or "no production source changed",
                "test_surface": ", ".join(test_files)[:500] or None,
                "status": td_status,
                "objective_ids": [f"O-{n}"],
                "evidence_ids": [f"E-PROBES-{n}"] + val_ids_by_pr[n],
                "finding_ids": [],
            }
        )
        obligations.append(
            {
                "obligation_id": f"OB-TD-{n}",
                "pr_number": n,
                "kind": "TEST_DISCRIMINATION",
                "subject": f"TD-{n}",
                "status": "PASS"
                if td_status in {"DISCRIMINATING", "NOT_APPLICABLE"}
                else "UNKNOWN",
                "evidence_ids": [f"E-DIFF-{n}"],
                "finding_ids": [],
            }
        )
        for b in judgment["boundaries"]:
            if b["kind"] not in CONTROL_KINDS:
                continue
            ctl = b.get("control")
            if ctl is None:
                raise InputError(
                    f"boundary {b['boundary_id']} ({b['kind']}) needs a control judgment"
                )
            st = ctl["per_pr"].get(str(n), "UNKNOWN")
            cf = (
                [
                    f["finding_id"]
                    for f in findings
                    if n in f["affected_prs"]
                    and f["governing_authority"]["authority_id"] in b["authority_ids"]
                ]
                if st == "UNDERBUILT"
                else []
            )
            cid = f"CA-{b['boundary_id']}-{n}"
            control_rows.append(
                {
                    "control_id": cid,
                    "pr_number": n,
                    "control_type": ctl["control_type"],
                    "requirement": ctl["requirement"],
                    "status": st,
                    "boundary_ids": [b["boundary_id"]],
                    "evidence_ids": [f"E-DIFF-{n}"],
                    "finding_ids": cf,
                }
            )
            obligations.append(
                {
                    "obligation_id": f"OB-{cid}",
                    "pr_number": n,
                    "kind": "CONTROL_ADEQUACY",
                    "subject": cid,
                    "status": {
                        "UNDERBUILT": "FINDING",
                        "ADEQUATE": "PASS",
                        "NOT_APPLICABLE": "NOT_APPLICABLE",
                    }.get(st, "UNKNOWN"),
                    "evidence_ids": [f"E-DIFF-{n}"],
                    "finding_ids": cf,
                }
            )

    open_kinds: dict[int, set[str]] = defaultdict(set)
    for ob in obligations:
        if ob["status"] == "UNKNOWN":
            open_kinds[ob["pr_number"]].add(ob["kind"])
    for n, kinds in sorted(open_kinds.items()):
        unknown(
            f"U-OBL-{n}",
            f"Unadjudicated obligations remain for #{n}: {sorted(kinds)}.",
            [n],
            "audit convergence",
            False,
            "Adjudicate each remaining machine row in place with claim-specific evidence.",
            "VALIDATION_ONLY",
        )

    # The ids stamped above are the same set PASS and READY already required.
    # A drift here is an assembler bug, not a soft gap.
    built_obligations = {str(o["obligation_id"]) for o in obligations}
    if built_obligations != projected_obligations:
        raise InputError(
            "obligation id projection drifted from the emitted ledger: "
            f"missing={sorted(built_obligations - projected_obligations)} "
            f"extra={sorted(projected_obligations - built_obligations)}"
        )
    unattested = [n for n in prs if not attested[n] and n not in settled_out]
    if unattested:
        unknown(
            "U-RECEIPT",
            "The verification-run receipt is missing or does not attest these PRs: "
            + "; ".join(dict.fromkeys(gap for n in unattested for gap in gaps_by_pr[n]))
            + ".",
            unattested,
            "independent verification of merge-blocking findings",
            True,
            "Run run_audit.py close (or verify): it reproduces scripted findings, re-collects the "
            "heads and rewrites the receipt; runs/verification/uncovered.json names what is left. "
            "A PR whose head moved needs its lane again on the new head, and so does a PR stacked "
            "on it or overlapping one that merged at another head.",
            "VALIDATION_ONLY",
        )
    for n in settled_out:
        unknown(
            f"U-SETTLED-{n}",
            f"PR #{n} left the audited set: " + "; ".join(gaps_by_pr[n]) + ".",
            [n],
            "merge readiness of the head that was audited",
            True,
            "None for this run: "
            + (
                "the PR did not merge."
                if census[n] == CENSUS_SETTLED_CLOSED
                else "compare the merged content with the audited head if it matters."
            ),
            "HUMAN",
            convergence=False,
        )

    # ---- domains, inventory
    by_domain: dict[str, set[str]] = {d: set() for d in DOMAINS}
    for f in findings:
        by_domain[CLASS_DOMAIN.get(f["finding_class"], "CHANGE_DISCIPLINE")].add(f["finding_id"])
        if f["finding_class"] in CHANGE_DISCIPLINE_CLASSES:
            by_domain["CHANGE_DISCIPLINE"].add(f["finding_id"])
    # Lane domain dispositions (lane-findings.schema.json domain_dispositions) adjudicate the
    # domains no finding touches. A finding in a domain always makes it FAIL. A domain is PASS or
    # NOT_APPLICABLE only when every frozen PR is covered by a PASS/NOT_APPLICABLE disposition;
    # any UNKNOWN disposition, or a PR no disposition covers, leaves it UNKNOWN. UNKNOWN is never
    # promoted. CHANGE_DISCIPLINE is always assessed: every changed file carries a lane scope
    # disposition (enforced above), so a PR without a CHANGE_DISCIPLINE disposition counts PASS.
    disp_status: dict[tuple[str, int], list[str]] = defaultdict(list)
    disp_eids: dict[str, list[str]] = defaultdict(list)
    disp_basis: dict[str, list[str]] = defaultdict(list)
    disp_basis_by_pr: dict[tuple[str, int], list[str]] = defaultdict(list)
    for lane in lanes:
        lane_prs = [p["pr"] for p in lane["prs"]]
        lane_head = snaps[lane_prs[0]]["head_sha"]
        seen_domains: set[str] = set()
        for disp in lane.get("domain_dispositions", []):
            d, st = disp["domain"], disp["status"]
            if d in seen_domains:
                raise InputError(f"lane {lane['lane']} dispositions domain {d} more than once")
            seen_domains.add(d)
            lane_fail = any(
                CLASS_DOMAIN.get(f["finding_class"], "CHANGE_DISCIPLINE") == d
                or (d == "CHANGE_DISCIPLINE" and f["finding_class"] in CHANGE_DISCIPLINE_CLASSES)
                for f in lane["findings"]
            )
            if st == "FAIL" and not lane_fail:
                raise InputError(
                    f"lane {lane['lane']} dispositions {d} FAIL but records no finding in that domain; "
                    "a FAIL domain needs the finding that fails it"
                )
            if st == "PASS" and not any(e["status"] == "CONFIRMED" for e in disp["evidence"]):
                raise InputError(
                    f"lane {lane['lane']} dispositions {d} PASS without CONFIRMED evidence; "
                    "record the evidence or disposition the domain UNKNOWN"
                )
            for i, e in enumerate(disp["evidence"], 1):
                disp_eids[d].append(
                    add(
                        evidence(
                            f"E-DOM-{lane['lane']}-{d}-{i}",
                            e["evidence_type"],
                            repo,
                            e.get("revision") or lane_head,
                            e.get("path") or e["locator"][:200],
                            e["locator"],
                            f"{st}: {disp['basis']} — {e['fact']}",
                            [f"audit_domain:{d}"],
                            state=e["status"],
                            **execution_fields(e, lane_head),
                        )
                    )
                )
            disp_basis[d].append(f"{lane['lane']}: {st}: {disp['basis']}")
            for n in lane_prs:
                disp_status[(d, n)].append(st)
                disp_basis_by_pr[(d, n)].append(f"{lane['lane']}: {st}: {disp['basis']}")

    # A lane reads every changed file of its PRs (E-DIFF), so a domain it found nothing in and
    # did not separately disposition defaults to PASS on that reading, with its own evidence
    # record. An explicit UNKNOWN is never overridden: it stays UNKNOWN and blocks convergence.
    defaulted: dict[str, list[int]] = defaultdict(list)

    def domain_status(d: str) -> str:
        if by_domain[d]:
            return "FAIL"
        per_pr = []
        for n in prs:
            sts = set(disp_status.get((d, n), []))
            if not sts:
                sts = {"PASS"}
                if d != "CHANGE_DISCIPLINE":
                    defaulted[d].append(n)
            per_pr.append(sts)
        merged = set().union(*per_pr)
        if "UNKNOWN" in merged or "FAIL" in merged:  # FAIL without a retained finding stays open
            return "UNKNOWN"
        return "PASS" if "PASS" in merged else "NOT_APPLICABLE"

    domain_status_by = {d: domain_status(d) for d in DOMAINS}
    for d in DOMAINS:
        if domain_status_by[d] == "PASS":
            for n in defaulted[d]:
                disp_eids[d].append(
                    add(
                        evidence(
                            f"E-DOMDEFAULT-{d}-{n}",
                            "DIFF",
                            repo,
                            snaps[n]["head_sha"],
                            f"PR #{n} diff",
                            f"E-DIFF-{n}",
                            f"The lane read every changed file of #{n} at {snaps[n]['head_sha'][:12]} "
                            f"and recorded no finding in {d}; {d} was not separately dispositioned.",
                            [f"audit_domain:{d}"],
                        )
                    )
                )
                disp_basis[d].append(
                    f"#{n}: no finding in this domain; not separately dispositioned"
                )
        elif domain_status_by[d] == "UNKNOWN":
            undecided = sorted(
                n for n in prs if {"UNKNOWN", "FAIL"} & set(disp_status.get((d, n), []))
            )
            unknown(
                f"U-DOMAIN-{d}",
                f"Audit domain {d} is UNKNOWN: a lane dispositioned it UNKNOWN (or FAIL with no "
                f"retained finding) for {['#' + str(n) for n in undecided]}.",
                undecided or prs,
                f"audit domain {d}",
                False,
                f"Adjudicate {d} with CONFIRMED evidence, or record the finding that fails it.",
                "VALIDATION_ONLY",
            )
    domain_rows = [
        {
            "domain": d,
            "status": domain_status_by[d],
            "evidence_ids": list(
                dict.fromkeys(
                    sorted(
                        {f"E-DIFF-{p}" for fid in by_domain[d] for p in fmap[fid]["affected_prs"]}
                    )
                    + disp_eids[d]
                )
            )
            or [f"E-DIFF-{prs[0]}"],
            "finding_ids": sorted(by_domain[d]),
            "closing_validation": None,
        }
        for d in DOMAINS
    ]
    inventory = []
    changed = {(n, f["path"]) for n in prs for f in snaps[n]["files"]}
    classes = {
        (n, a["path"]): a.get("classification", "SOURCE")
        for n in prs
        for a in ledgers[n].get("artifact_inventory", [])
    }
    for n in prs:
        for i, f in enumerate(snaps[n]["files"], 1):
            inventory.append(
                {
                    "artifact_id": f"ART-{n}-{i}",
                    "path": f["path"],
                    "revision": snaps[n]["head_sha"],
                    "pr_numbers": [n],
                    "classification": classes.get((n, f["path"]), "SOURCE"),
                    "roles": ["CHANGED"],
                    "responsibility": component_for(f["path"]),
                    "evidence_ids": [f"E-DIFF-{n}"],
                }
            )
    seen = {a["path"] for a in inventory}
    for aid, a in authorities.items():
        path = a["source"].split("#")[0].strip()
        if bab.safe_repo_path(path) and path not in seen:
            seen.add(path)
            inventory.append(
                {
                    "artifact_id": f"ART-{aid}",
                    "path": path,
                    "revision": main_sha,
                    "pr_numbers": prs,
                    "classification": "DOCUMENTATION",
                    "roles": ["AUTHORITY"],
                    "responsibility": a["scope"],
                    "evidence_ids": [f"E-{aid}"],
                }
            )
    for i, (path, ps) in enumerate(sorted(extra_paths.items()), 1):
        if path not in seen and not any((p, path) in changed for p in ps):
            seen.add(path)
            inventory.append(
                {
                    "artifact_id": f"ART-COUPLED-{i}",
                    "path": path,
                    "revision": main_sha,
                    "pr_numbers": sorted(ps),
                    "classification": "SOURCE",
                    "roles": ["COUPLED"],
                    "responsibility": component_for(path),
                    "evidence_ids": [f"E-DIFF-{sorted(ps)[0]}"],
                }
            )

    # ---- verdict roll-up
    convergence_blocked = any(u["blocks_convergence"] for u in unknowns)
    any_block = any(f["merge_blocking"] for f in findings)
    # Combined READY is the validator's conjunction, not a count of ready PRs: every PR ready,
    # COMPLETE coverage (no convergence-blocking Unknown), no readiness-blocking Unknown and
    # RESOLVED authority. Short of that the combined state is UNKNOWN, never READY.
    authority_resolved = binding.get("status") == "ADMITTED_AND_CURRENT" and not judgment.get(
        "authority_conflicts"
    )
    combined = (
        "READY"
        if len(ready_prs) == len(prs)
        and not convergence_blocked
        and authority_resolved
        and not any(u["blocks_readiness"] for u in unknowns)
        else "NOT_READY"
        if any_block
        else "UNKNOWN"
    )
    ready_note = f"Ready: {sorted(ready_prs) or 'none'}." if ready_prs else "No PR is ready."
    _, caught_note = caught_only_note(findings)
    next_action = safe_next_action(
        judgment,
        ready=ready_prs,
        settled=settled,
        prs=prs,
        blockers=[f["finding_id"] for f in findings if f["merge_blocking"]],
    )
    audit: dict[str, Any] = {
        "schema_version": bab.SCHEMA_VERSION,
        "audit_id": judgment["audit_id"],
        "generated_at": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repository_binding": {
            "repository": repo,
            "default_branch": frozen["default_branch"],
            "audited_default_branch_sha": main_sha,
        },
        "audit_coverage": {
            "status": "PARTIAL" if convergence_blocked else "COMPLETE",
            "inspection_scope": [f"PR #{n} full diff at {snaps[n]['head_sha'][:12]}" for n in prs]
            + ["coupled surfaces named in lane evidence"],
            "excluded_or_inaccessible": [
                {
                    "surface": u["description"][:200],
                    "reason": u["evidence_needed"][:300],
                    "impact": "BLOCKS_CONVERGENCE",
                }
                for u in unknowns
                if u["unknown_id"] in {"U-CANON"}
            ],
            "domain_assessments": domain_rows,
            "artifact_inventory": inventory,
        },
        "canonical_authority_binding": binding,
        "authority_resolution": {
            "status": "PARTIAL"
            if binding.get("status") != "ADMITTED_AND_CURRENT"
            or judgment.get("authority_conflicts")
            else "RESOLVED",
            "sources": [
                {
                    **{k: a[k] for k in ("authority_id", "kind", "source", "scope", "precedence")},
                    "evidence_ids": [f"E-{aid}"],
                }
                for aid, a in authorities.items()
            ],
            "conflicts": judgment.get("authority_conflicts", []),
        },
        "architecture_policy_adapters": {
            "status": "NOT_APPLICABLE",
            "adapters": [],
            "conflicts": [],
        },
        "boundary_map": {
            "status": "PARTIAL" if convergence_blocked else "COMPLETE",
            "components": [
                {
                    "component_id": c["component_id"],
                    "responsibilities": c["responsibilities"],
                    "authority_ids": c["authority_ids"],
                    "evidence_ids": [f"E-{c['authority_ids'][0]}"]
                    if c["authority_ids"]
                    else [f"E-MERGE-RULES-{prs[0]}"],
                }
                for c in components
            ],
            "boundaries": [
                {
                    k: b[k]
                    for k in (
                        "boundary_id",
                        "kind",
                        "owner_component_id",
                        "subject",
                        "participants",
                        "authority_ids",
                    )
                }
                | {
                    "evidence_ids": [f"E-{b['authority_ids'][0]}"]
                    if b["authority_ids"]
                    else [f"E-MERGE-RULES-{prs[0]}"]
                }
                for b in judgment["boundaries"]
            ],
        },
        "pr_bindings": bindings,
        "executive_verdict": {
            "audit_status": "PARTIALLY_SUCCEEDED" if convergence_blocked else "SUCCEEDED",
            "readiness_status": "READY"
            if combined == "READY"
            else "NOT_READY"
            if any_block
            else "UNKNOWN",
            "convergence_status": "NOT_CONVERGED" if convergence_blocked else "CONVERGED",
            "summary": f"{len(prs)} PRs audited at frozen heads; {sum(f['merge_blocking'] for f in findings)} merge-blocking "
            f"of {len(findings)} findings; {caught_note}. {ready_note}",
            "minimum_safe_next_action": next_action,
        },
        "per_pr_verdicts": verdicts,
        "findings": findings,
        "shared_evidence_index": list(ev.values()),
        "remediation_surface_index": surfaces,
        "finding_dependency_graph": dep_graph,
        "failed_check_evidence": failed_checks,
        "regression_proof": regression,
        "preservation_obligations": [],
        "anti_bypass_checks": anti_bypass,
        "cross_pr_evidence_pack": {
            "status": "NOT_APPLICABLE" if len(prs) == 1 else "PARTIAL",
            "relationships": rels,
            "merge_order": [n for n in judgment["merge_order"] if n in snaps],
            **(
                {
                    "external_prs": [
                        {"pr_number": n, "head_sha": h} for n, h in sorted(ext_heads.items())
                    ]
                }
                if ext_heads
                else {}
            ),
        },
        "residual_unknowns": unknowns,
        "combined_merge_readiness": combined,
        "intent_contract": {
            "status": "PARTIAL",
            "sources": [
                {
                    "source_id": f"I-{n}",
                    "kind": OBJECTIVE_SOURCE_KIND[lane_pr[n]["objective_source"]],
                    "locator": (
                        "issues "
                        + ", ".join(f"#{i['number']}" for i in snaps[n]["intent"]["linked_issues"])
                        if lane_pr[n]["objective_source"] == "ISSUE"
                        else f"PR #{n} {lane_pr[n]['objective_source'].lower()}"
                    ),
                    "scope": snaps[n]["title"][:300],
                    "evidence_ids": [f"E-DIFF-{n}"],
                }
                for n in prs
            ],
            "objectives": [
                {
                    "objective_id": f"O-{n}",
                    "description": lane_pr[n]["objective"][:1000],
                    "source_ids": [f"I-{n}"],
                    "status": "ACTIVE",
                    "explicit_scope": [],
                    "explicit_non_goals": [],
                    "acceptance_criteria": [
                        f"{r['id']}: {r['text']}" for r in lane_pr[n]["requirements"]
                    ],
                }
                for n in prs
            ],
            "original_pr_prompt": {
                "availability": "NOT_AVAILABLE",
                "source_id": None,
                "evidence_ids": [],
                "used_for": [],
            },
        },
        "change_discipline": {
            "objective_closure": objective_rows,
            "scope_fidelity": {"changed_surfaces": changed_surfaces},
            "complexity_delta": [
                {
                    "pr_number": n,
                    "files_added": 0,
                    "files_deleted": 0,
                    "files_modified": 0,
                    "architectural_objects_added": "UNKNOWN",
                    "dependencies_added": "UNKNOWN",
                    "config_surfaces_added": "UNKNOWN",
                    "execution_paths_added": "UNKNOWN",
                    "evidence_ids": [f"E-DIFF-{n}"],
                }
                for n in prs
            ],
            "architectural_economy": machine["change_discipline"]["architectural_economy"],
            "supersession_closure": [],
            "failure_path_coverage": machine["change_discipline"]["failure_path_coverage"],
            "test_discrimination": td_rows,
            "control_adequacy": control_rows,
        },
        "audit_obligation_ledger": obligations,
        "deterministic_census_binding": machine["deterministic_census_binding"],
        "changed_symbol_ledger": machine["changed_symbol_ledger"],
        "claim_validation_matrix": machine["claim_validation_matrix"],
        "falsification_ledger": machine["falsification_ledger"],
        "deterministic_closure_ledger": machine["deterministic_closure_ledger"],
        "post_judgment_closure": {
            "root_cause_dominance": [],
            "severity_consistency": [],
            "validation_run_coverage": [],
        },
    }

    # Readiness claims of READY PRs: every probe was attacked by the lane's readiness checks
    # and the observed head preconditions above; record that survival on the probes. Survival
    # is attested only when the verification-run receipt attests the PR (census rebuilt
    # identically, every blocker independently verdicted); the receipt names no claim ids.
    fals = {f["falsification_id"]: f for f in audit["falsification_ledger"]}
    for n in ready_prs:
        cids = [
            c
            for c in audit["claim_validation_matrix"]
            if c["claim_kind"] == "READINESS" and c["pr_numbers"] == [n]
        ]
        if not cids:
            continue
        if not attested[n]:
            continue
        add(
            evidence(
                f"E-READY-{n}",
                "CI",
                repo,
                snaps[n]["head_sha"],
                "readiness preconditions",
                f"lane readiness + merge rules for #{n}",
                f"Lane verdict READY ({lane_pr[n]['readiness_basis'][:600]}); observed on head: "
                + ", ".join(ready_pre[n]),
                [f"falsification:{c['claim_id']}" for c in cids],
                source_head_sha=snaps[n]["head_sha"],
                tested_revision_sha=snaps[n]["head_sha"],
                validation_result="PASS",
            )
        )
        for c in cids:
            for fid in c["falsification_ids"]:
                fals[fid].update(
                    result="SURVIVED",
                    evidence_ids=[f"E-READY-{n}"],
                    judgment_required=True,
                    judgment_rationale="Readiness attacked by lane review and observed head preconditions; survived.",
                )
    # A PASSing CHANGE_DISCIPLINE domain mirrors SUPPORTED claims: their probes were attacked by
    # the per-file scope dispositions every lane must give, and survived. Attested only when the
    # verification-run receipt attests the PR; the receipt names no claim ids.
    if not by_domain["CHANGE_DISCIPLINE"]:
        for n in (n for n in prs if attested[n]):
            cids = [
                c
                for c in audit["claim_validation_matrix"]
                if c["claim_kind"] == "AUDIT_DOMAIN"
                and c["subject"] == "CHANGE_DISCIPLINE"
                and c["pr_numbers"] == [n]
            ]
            if not cids:
                continue
            add(
                evidence(
                    f"E-CD-{n}",
                    "DIFF",
                    repo,
                    snaps[n]["head_sha"],
                    f"PR #{n} scope fidelity",
                    f"lane scope_fidelity for #{n}",
                    f"Every changed file of #{n} has a lane scope disposition; none is an unexplained "
                    "scope extension and no change-discipline finding was retained.",
                    [f"falsification:{c['claim_id']}" for c in cids],
                )
            )
            for c in cids:
                for fid in c["falsification_ids"]:
                    fals[fid].update(
                        result="SURVIVED",
                        evidence_ids=[f"E-CD-{n}"],
                        judgment_required=True,
                        judgment_rationale="Per-file scope dispositions found no change-discipline defect.",
                    )
    # A domain adjudicated NOT_APPLICABLE mirrors NOT_APPLICABLE claims, whose probes are
    # NOT_APPLICABLE too: there is nothing in the domain to attack.
    for d in DOMAINS:
        if domain_status_by[d] != "NOT_APPLICABLE":
            continue
        for n in prs:
            cids = [
                c
                for c in audit["claim_validation_matrix"]
                if c["claim_kind"] == "AUDIT_DOMAIN"
                and c["subject"] == d
                and c["pr_numbers"] == [n]
            ]
            if not cids:
                continue
            add(
                evidence(
                    f"E-DOMNA-{d}-{n}",
                    "DIFF",
                    repo,
                    snaps[n]["head_sha"],
                    f"PR #{n} {d} disposition",
                    f"lane domain_dispositions {d} for #{n}",
                    f"Lane dispositions adjudicated {d} NOT_APPLICABLE on {snaps[n]['head_sha'][:12]}: "
                    + "; ".join(disp_basis_by_pr[(d, n)])[:1500],
                    [f"falsification:{c['claim_id']}" for c in cids],
                )
            )
            for c in cids:
                for fid in c["falsification_ids"]:
                    fals[fid].update(
                        result="NOT_APPLICABLE",
                        evidence_ids=[f"E-DOMNA-{d}-{n}"],
                        judgment_required=True,
                        judgment_rationale=f"Lane disposition: {d} does not apply to this PR.",
                    )
    if any(attested.values()):
        for d in DOMAINS:
            if d == "CHANGE_DISCIPLINE" or domain_status_by[d] != "PASS":
                continue
            for n in (n for n in prs if attested[n]):
                cids = [
                    c
                    for c in audit["claim_validation_matrix"]
                    if c["claim_kind"] == "AUDIT_DOMAIN"
                    and c["subject"] == d
                    and c["pr_numbers"] == [n]
                ]
                if not cids:
                    continue
                if n in defaulted[d]:
                    # No disposition covers this PR: the default PASS rests on the lane's
                    # reading of the diff alone, and the record says so. It never borrows the
                    # basis of another PR's disposition or claims an attack that did not run.
                    default_ev = ev[f"E-DOMDEFAULT-{d}-{n}"]
                    default_ev["properties_discriminated"] = list(
                        dict.fromkeys(
                            default_ev["properties_discriminated"]
                            + [f"falsification:{c['claim_id']}" for c in cids]
                        )
                    )
                    for c in cids:
                        for fid in c["falsification_ids"]:
                            fals[fid].update(
                                result="SURVIVED",
                                evidence_ids=[f"E-DOMDEFAULT-{d}-{n}"],
                                judgment_required=True,
                                judgment_rationale=(
                                    f"Defaulted PASS: the lane read every changed file of #{n} and "
                                    f"retained no finding in {d}; no separate disposition attacked "
                                    "this domain."
                                ),
                            )
                    continue
                add(
                    evidence(
                        f"E-DOMPASS-{d}-{n}",
                        "DIFF",
                        repo,
                        snaps[n]["head_sha"],
                        f"PR #{n} {d} disposition",
                        f"lane domain_dispositions {d} for #{n}",
                        f"Lane dispositions adjudicated {d} PASS on {snaps[n]['head_sha'][:12]} and no "
                        "finding in the domain was retained: "
                        + "; ".join(disp_basis_by_pr[(d, n)])[:1500],
                        [f"falsification:{c['claim_id']}" for c in cids],
                    )
                )
                for c in cids:
                    for fid in c["falsification_ids"]:
                        fals[fid].update(
                            result="SURVIVED",
                            evidence_ids=[f"E-DOMPASS-{d}-{n}"],
                            judgment_required=True,
                            judgment_rationale=f"Lane disposition of {d} attacked the domain and found no defect.",
                        )
    audit["shared_evidence_index"] = list(ev.values())

    obl = [o["obligation_id"] for o in obligations]
    claims = [c["claim_id"] for c in audit["claim_validation_matrix"]]
    probes = [f["falsification_id"] for f in audit["falsification_ledger"]]
    closures = [c["closure_id"] for c in audit["deterministic_closure_ledger"]]
    fids = [f["finding_id"] for f in findings]
    audit["audit_passes"] = [
        {
            "pass_number": 1,
            "pass_type": "DISCOVERY",
            "objective": "Census + parallel semantic lanes over the frozen PR set.",
            "evidence_ids": [f"E-DIFF-{n}" for n in prs],
            "observed_finding_ids": fids,
            "observed_obligation_ids": obl,
            "observed_claim_ids": claims,
            "observed_falsification_ids": probes,
            "observed_closure_ids": closures,
            "new_information_count": len(fids),
            "measurable_result": f"{len(fids)} findings across {len(prs)} PRs.",
            "next_pass_objective": "Reconcile cross-lane facts and re-verify every finding's blocking status.",
        },
        {
            "pass_number": 2,
            "pass_type": "VERIFICATION",
            "objective": "Re-verify findings, obligations and probes against the frozen heads.",
            "evidence_ids": [f"E-MERGE-RULES-{n}" for n in prs] + [f"E-DIFF-{n}" for n in prs],
            "observed_finding_ids": fids,
            "observed_obligation_ids": obl,
            "observed_claim_ids": claims,
            "observed_falsification_ids": probes,
            "observed_closure_ids": closures,
            "new_information_count": len(judgment["reconcile"])
            + len(judgment.get("parent_findings", [])),
            "measurable_result": (
                f"{len(judgment['reconcile'])} lane verdicts reconciled; "
                f"{len(judgment.get('parent_findings', []))} cross-lane findings added; "
                f"verification executed: head and census attested for {sum(attested.values())} of "
                f"{len(prs)} PRs, {len(receipt['verdicts'])} blocking findings independently "
                "verdicted."
                + (f" Closed, or merged at another head: {settled_out}." if settled_out else "")
                if receipt is not None and not unattested
                else f"verification not executed for {unattested}: {receipt_state}."
            ),
            "next_pass_objective": None
            if not convergence_blocked
            else "Close residual Unknowns, then re-verify.",
        },
    ]
    return audit


def main() -> int:
    ap = argparse.ArgumentParser(description="Assemble canonical audit.json from a run directory.")
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    try:
        audit = assemble(args.run_dir)
    except InputError as exc:
        print(f"FAIL: {exc}")
        return 2
    out = args.out or args.run_dir / "audit.json"
    out.write_text(json.dumps(audit, indent=1))
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

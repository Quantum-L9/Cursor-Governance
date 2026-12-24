#!/usr/bin/env python3
"""Apply verification, cluster, choose Converge actions and write the run receipt.

Default mode writes the action plan and does not mutate GitHub.
--apply may close only when next_action is close and evidence plus
confirmation were supplied. --apply does not patch.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from cluster_rank import cluster_issues  # noqa: E402
from converge_action import HANDOFF, converge_complete, next_action  # noqa: E402
from dispositions import (  # noqa: E402
    build_receipt,
    close_gaps,
    finding_rows,
    handoff_items,
)
from ownership import (  # noqa: E402
    apply_verification,
    candidate_findings,
    derive_holds,
    mark_standing,
    pipeline_paths,
    refuse_stale_pack,
)
from ownership import split_finding_units as split_units  # noqa: E402
from pack_io import (  # noqa: E402
    append_friction,
    load_valid,
    output_path,
    read_friction,
    read_json,
    require_valid,
    write_json,
)
from secret_redact import redact_secrets  # noqa: E402
from session_ref import plan_session_ref  # noqa: E402


def memory_breadcrumb(
    owning_repo: str,
    *,
    authorized: bool = False,
    session_namespace: str = "cursor-governance",
) -> dict:
    """Return the pickup body and the namespace the write should use."""
    namespace = owning_repo if authorized and owning_repo else session_namespace
    return {
        "pickup": f"Issue unblock for {owning_repo or session_namespace}",
        "owning_repo": owning_repo,
        "namespace": namespace,
        "namespace_used": "pending",
        "write_command": "l9-memory write",
        "write_mcp": "memory.write_agent",
        "receipt_required": True,
        "closeout": "unwritten",
    }


#: Native Memory write-receipt contract (ops/memory/receipts.py): a write is
#: committed only when its status is accepted AND it names a record.
ACCEPTED_WRITE_STATUSES = frozenset({"admitted", "duplicate"})
REFUSED_WRITE_STATUSES = frozenset(
    {"rejected", "quarantined", "failed", "not_committed", "invalid_receipt"}
)


def apply_memory_receipt(breadcrumb: dict, receipt: dict | None, error: str = "") -> dict:
    """Mark closeout written only from an accepted native receipt naming a committed record.

    A rejected, quarantined or failed receipt is ``failed``. A receipt without an
    accepted status, a receipt id, a record id or a namespace is ``unwritten``.
    ``error`` is the answer of the run's one attempt when memory gave no receipt.
    """
    if error:
        breadcrumb["closeout"] = "unknown"
        breadcrumb["memory_error"] = error
        return breadcrumb
    if not isinstance(receipt, dict) or not receipt:
        breadcrumb["namespace_used"] = "pending"
        breadcrumb["closeout"] = "unwritten"
        breadcrumb["missing_receipt"] = True
        return breadcrumb
    status = str(receipt.get("status") or "").strip().lower()
    if (
        receipt.get("ok") is False
        or receipt.get("failed") is True
        or status in REFUSED_WRITE_STATUSES
    ):
        breadcrumb["closeout"] = "failed"
        breadcrumb["memory_write_failed"] = True
        breadcrumb["memory_status"] = status or "failed"
        breadcrumb["namespace_used"] = str(receipt.get("namespace") or "pending")
        return breadcrumb
    namespace = str(receipt.get("namespace") or receipt.get("namespace_used") or "").strip()
    receipt_id = str(receipt.get("receipt_id") or "").strip()
    record_id = str(receipt.get("record_id") or "").strip()
    if status not in ACCEPTED_WRITE_STATUSES or not (namespace and receipt_id and record_id):
        breadcrumb["namespace_used"] = "pending"
        breadcrumb["closeout"] = "unwritten"
        breadcrumb["missing_receipt"] = True
        breadcrumb["memory_status"] = status or "missing"
        return breadcrumb
    breadcrumb["namespace_used"] = namespace
    breadcrumb["closeout"] = "written"
    breadcrumb["missing_receipt"] = False
    breadcrumb["memory_status"] = status
    breadcrumb["receipt_id"] = receipt_id
    breadcrumb["record_id"] = record_id
    return breadcrumb


def should_comment(action: str, *, closed: bool = False) -> bool:
    """Leave-standing issues are reported and are not commented unless closed."""
    if action == "leave_standing" and not closed:
        return False
    return True


def _verification_for(issue: dict, verification: dict) -> dict | None:
    issue_id = str(issue.get("id") or "")
    if issue_id in verification and isinstance(verification[issue_id], dict):
        return verification[issue_id]
    number = str(issue.get("number") or "")
    if number and number in verification and isinstance(verification[number], dict):
        return verification[number]
    existing = issue.get("verification")
    return existing if isinstance(existing, dict) else None


def _action_record(issue: dict) -> dict:
    verification = issue.get("verification") if isinstance(issue.get("verification"), dict) else {}
    return {
        "standing": issue.get("standing"),
        "ownership": issue.get("ownership"),
        "verdict": verification.get("verdict") or issue.get("verdict") or "",
        "qualifying_evidence": verification.get(
            "qualifying_evidence", issue.get("qualifying_evidence")
        ),
        "current_code_confirmed": verification.get(
            "current_code_confirmed", issue.get("current_code_confirmed")
        ),
        "architecture": issue.get("architecture"),
        "architecture_hold": issue.get("architecture_hold"),
        "architecture_reason": issue.get("architecture_reason"),
        "contract_holds": issue.get("contract_holds"),
        "verification_bound": issue.get("verification_bound"),
        "bot_managed": issue.get("bot_managed"),
        "pipeline_paths": pipeline_paths(verification),
    }


def _cluster_action(actions: list[str]) -> str:
    for name in (
        "patch",
        HANDOFF,
        "ask_human",
        "leave_contract",
        "close",
        "await_publisher",
        "classify",
        "leave_ci",
        "leave_standing",
        "leave_open",
        "report",
    ):
        if name in actions:
            return name
    return actions[0] if actions else "report"


def split_finding_units(issue: dict) -> list[dict]:
    """Split independent defects after bound verification and before next_action."""
    verification = issue.get("verification") if isinstance(issue.get("verification"), dict) else {}
    if verification.get("verification_bound") is not True:
        return []
    units = split_units(issue)
    if not units:
        return []
    built: list[dict] = []
    for unit in units:
        text = " ".join(
            str(unit.get(key) or "") for key in ("unit_id", "text", "defect", "evidence")
        )
        holds = derive_holds(issue, verification, text=text)
        record = {
            **_action_record(issue),
            "architecture_hold": holds["architecture_hold"],
            "architecture_reason": holds["architecture_reason"],
            "contract_holds": holds["contract_holds"],
        }
        built.append(
            {
                **unit,
                "verdict": verification.get("verdict") or issue.get("verdict") or "",
                "ownership": issue.get("ownership"),
                "architecture_reason": holds["architecture_reason"],
                "architecture_hold": holds["architecture_hold"],
                "contract_holds": holds["contract_holds"],
                "next_action": next_action(record),
                "automatable": not (
                    holds["architecture_hold"] or holds["contract_holds"] or issue.get("standing")
                ),
            }
        )
    return built


def run_converge(
    issues: list[dict],
    verification: dict,
    *,
    actions: dict | None = None,
    intent: str = "converge",
    dry_run: bool = False,
    todo_state: dict | None = None,
    memory_authorized: bool = False,
    bound_repo: str = "",
    memory_receipt: dict | None = None,
    memory_error: str = "",
) -> dict:
    """Classify, cluster, and choose next actions without mutating GitHub."""
    rows = [dict(row) for row in issues if isinstance(row, dict)]
    candidates: list[dict] = []
    counted: list[dict] = []
    for row in rows:
        mark_standing(row)
        record = _verification_for(row, verification)
        if isinstance(record, dict) and record:
            apply_verification(row, record)
        units = split_finding_units(row)
        if units:
            row["finding_units"] = units
            row.pop("architecture_hold", None)
            row.pop("architecture_reason", None)
            row.pop("contract_holds", None)
            if all(unit.get("architecture_hold") or unit.get("contract_holds") for unit in units):
                if any(unit.get("architecture_hold") for unit in units):
                    row["architecture_hold"] = True
                    row["architecture_reason"] = next(
                        (
                            str(unit.get("architecture_reason") or "")
                            for unit in units
                            if unit.get("architecture_reason")
                        ),
                        "architecture hold",
                    )
                held_contracts = [
                    hold for unit in units for hold in (unit.get("contract_holds") or [])
                ]
                if held_contracts:
                    row["contract_holds"] = held_contracts
        findings = row.get("candidate_findings") or candidate_findings(row)
        if findings:
            row["candidate_findings"] = findings
            candidates.append({"id": row.get("id"), "candidate_findings": findings})
            counted += finding_rows(row, verification, _action_record)
    clusters = cluster_issues(rows)
    by_id = {str(row.get("id") or ""): row for row in rows}
    planned: list[dict] = []
    for cluster in clusters:
        member_actions: list[str] = []
        members: list[dict] = []
        verdicts: list[str] = []
        for issue_id in cluster.get("issues") or []:
            issue = by_id.get(str(issue_id)) or {}
            units = (
                issue.get("finding_units") if isinstance(issue.get("finding_units"), list) else []
            )
            if units:
                action = _cluster_action([str(unit.get("next_action") or "") for unit in units])
            else:
                action = next_action(_action_record(issue))
            member_actions.append(action)
            verification_row = (
                issue.get("verification") if isinstance(issue.get("verification"), dict) else {}
            )
            verdicts.append(str(verification_row.get("verdict") or issue.get("verdict") or ""))
            owning = str(
                issue.get("owning_repo")
                or verification_row.get("owning_repo")
                or issue.get("repo")
                or ""
            )
            item = {
                "id": issue_id,
                "next_action": action,
                "owning_repo": owning,
                "ownership": issue.get("ownership"),
                "verdict": verdicts[-1],
            }
            if action == "patch":
                item["owning_repo"] = owning
            if bound_repo and owning and bound_repo.lower() != str(issue.get("repo") or "").lower():
                item["linked_close"] = action == "close"
            if units:
                item["finding_units"] = units
                item["parent_open"] = True
            if issue.get("architecture_reason"):
                item["architecture_reason"] = issue.get("architecture_reason")
            if issue.get("contract_holds"):
                item["contract_holds"] = issue.get("contract_holds")
            item["comment"] = should_comment(action)
            members.append(item)
        if any(
            isinstance(member.get("finding_units"), list)
            and member.get("finding_units")
            and all(
                unit.get("architecture_hold") or unit.get("contract_holds")
                for unit in member["finding_units"]
            )
            for member in members
        ) or any(
            (by_id.get(str(member.get("id") or "")) or {}).get("architecture_hold")
            or (by_id.get(str(member.get("id") or "")) or {}).get("contract_holds")
            for member in members
        ):
            if not any(
                unit.get("next_action") == "patch"
                for member in members
                for unit in (member.get("finding_units") or [])
            ):
                cluster["automatable"] = False
        if any(
            unit.get("next_action") in {"patch", "close"} and unit.get("automatable") is not False
            for member in members
            for unit in (member.get("finding_units") or [])
        ):
            cluster["automatable"] = True
        cluster["next_action"] = _cluster_action(member_actions)
        if "exists" in verdicts:
            cluster["verdict"] = "exists"
        elif "already-fixed" in verdicts:
            cluster["verdict"] = "already-fixed"
        cluster["members"] = members
        planned.append(cluster)

    session_refs: list[dict] = []
    touched = {
        str(member.get("owning_repo") or "")
        for cluster in planned
        for member in cluster.get("members") or []
        if member.get("next_action") in {"close", "patch"} and member.get("owning_repo")
    }
    state = todo_state or {}
    for repo in sorted(touched):
        info = state.get(repo) if isinstance(state.get(repo), dict) else {}
        exists = bool(info.get("exists")) if info else False
        checkout = str(info.get("checkout") or "") or None
        if repo in state:
            session_refs.append(plan_session_ref(repo, exists, checkout))

    owners = sorted(
        {
            str(member.get("owning_repo") or "")
            for cluster in planned
            for member in cluster.get("members") or []
            if member.get("owning_repo")
        }
    )
    breadcrumbs = [
        apply_memory_receipt(
            memory_breadcrumb(owner, authorized=memory_authorized),
            memory_receipt,
            memory_error,
        )
        for owner in owners
        if owner
    ]
    comment_plan = [
        {
            "id": member.get("id"),
            "comment": bool(member.get("comment")),
            "next_action": member.get("next_action"),
        }
        for cluster in planned
        for member in cluster.get("members") or []
    ]
    completeness = converge_complete(
        planned,
        actions or {},
        intent=intent,
        dry_run=dry_run,
    )
    member_of = {
        str(member["id"]): {**by_id[str(member["id"])], "next_action": member["next_action"]}
        for cluster in planned
        for member in cluster["members"]
    }
    completeness = close_gaps(completeness, list(member_of.values()), counted, actions or {})
    return {
        "clusters": planned,
        "issues": rows,
        "candidate_findings": candidates,
        "findings": counted,
        "pr_handoff_items": handoff_items([*member_of.values(), *counted]),
        "session_refs": session_refs,
        "memory": breadcrumbs,
        "comment_plan": comment_plan,
        "completeness": completeness,
        "mutated": False,
    }


INVENTORY_FIELDS = ("complete", "partial", "errors", "issue_count", "unreadable_links")


def _load_issues(path: Path) -> tuple[list[dict], dict]:
    """The issue rows, and the inventory fields the handoff gate reads from the plan."""
    payload = read_json(path, "issues")
    rows = payload.get("issues") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise SystemExit("BLOCKED: issues payload must be a list or {issues: [...]}")
    inventory = payload if isinstance(payload, dict) else {}
    return [row for row in rows if isinstance(row, dict)], {
        key: inventory[key] for key in INVENTORY_FIELDS if key in inventory
    }


def verification_template(plan: dict) -> dict:
    """One valid, empty record per issue and counted finding that still needs one."""
    rows = [
        member["id"]
        for cluster in plan["clusters"]
        for member in cluster["members"]
        if member["next_action"] in {"report", "classify"}
    ]
    rows += [row["id"] for row in plan["findings"] if row["next_action"] in {"report", "classify"}]
    return {
        str(issue_id): {
            "issue": str(issue_id),
            "verdict": "unverified",
            "tip_sha": "",
            "tip_root": "",
            "inspected_paths": [],
            "observed": {},
            "owning_repo": str(issue_id).split("#", 1)[0],
            "repair_requires_workflow_edit": False,
            "qualifying_evidence": False,
            "current_code_confirmed": False,
        }
        for issue_id in rows
    }


def actions_template(plan: dict) -> dict:
    """One valid, empty entry per cluster or finding that owes a landing or a close."""
    owed = [c["id"] for c in plan["clusters"] if c["next_action"] in {"patch", "close"}]
    owed += [row["id"] for row in plan["findings"] if row["next_action"] == "patch"]
    empty = {"commit": "", "landed_pr": "", "closed_issues": []}
    return {str(key): dict(empty) for key in owed}


def accept_post_merge(plan: dict, actions: dict, result: dict) -> dict:
    """Record the issues post_merge.py closed after it read the merged pull request."""
    cluster_of = {
        member["id"]: cluster["id"] for cluster in plan["clusters"] for member in cluster["members"]
    }
    merged = {key: dict(value) for key, value in actions.items()}
    for row in result["issues"]:
        if row["state"] in {"CLOSED", "CLOSED_AT_MERGE"} and row["issue"] in cluster_of:
            done = merged.setdefault(cluster_of[row["issue"]], {})
            done["landed_pr"] = result["merged_pr"]
            done.setdefault("settled", []).append(row["issue"])
    return merged


def accept_handoffs(plan: dict, actions: dict, receipt: dict) -> dict:
    """Record the items l9-pr-remediation accepted, at the revision this plan names."""
    cluster_of = {
        member["id"]: cluster["id"] for cluster in plan["clusters"] for member in cluster["members"]
    }
    wanted = {item["id"]: item["tip_sha"] for item in plan["pr_handoff_items"]}
    merged = {key: dict(value) for key, value in actions.items()}
    for item in receipt["items"]:
        if item["state"] != "ACCEPTED" or wanted.get(item["id"]) != item["revision"]:
            continue
        done = merged.setdefault(cluster_of.get(item["id"], item["id"]), {})
        done.setdefault("handed_off", []).append(item["id"])
    return merged


PROOF_VERDICTS = frozenset({"duplicate", "superseded", "not-reproducible", "does-not-exist"})


def _apply_closes(plan: dict, evidence: dict, *, intent: str = "converge") -> list[dict]:
    """Close only planned close actions that supplied evidence and confirmation.

    Each member's own verdict and its proof travel to the closure executor, and
    each closed member is recorded by id: one closure never closes the cluster.
    """
    if intent != "converge":
        raise SystemExit("BLOCKED: --apply mutates GitHub; diagnose never closes")
    results: list[dict] = []
    script = _HERE / "close_resolved_issue.py"
    for cluster in plan.get("clusters") or []:
        for member in cluster.get("members") or []:
            if member.get("next_action") != "close":
                continue
            issue_id = str(member.get("id") or "")
            supplied = evidence.get(issue_id) if isinstance(evidence.get(issue_id), dict) else None
            if not supplied or not supplied.get("confirmation"):
                results.append({"id": issue_id, "closed": False, "reason": "missing evidence"})
                continue
            command = [
                sys.executable,
                str(script),
                "--issue",
                issue_id,
                "--cluster-id",
                str(cluster.get("id") or "cluster"),
                "--ownership",
                str(member.get("ownership") or "CODEBASE"),
                "--owning-repo",
                str(member.get("owning_repo") or ""),
                "--change",
                str(supplied.get("change") or "already-fixed"),
                "--resume",
                str(supplied.get("resume") or "none"),
                "--current-code-confirmation",
                json.dumps(supplied.get("confirmation")),
            ]
            if supplied.get("merged_pr"):
                command.extend(["--merged-pr", str(supplied["merged_pr"])])
            if supplied.get("commit"):
                command.extend(["--commit", str(supplied["commit"])])
            if supplied.get("issue_text"):
                command.extend(["--issue-text", str(supplied["issue_text"])])
            if supplied.get("bound_repo"):
                command.extend(["--bound-repo", str(supplied["bound_repo"])])
            verdict = str(member.get("verdict") or "")
            if verdict in PROOF_VERDICTS:
                proof = str(supplied.get("proof") or "").strip()
                if not proof:
                    results.append({"id": issue_id, "closed": False, "reason": "missing proof"})
                    continue
                command.extend(["--reason", verdict, "--proof", proof])
                if supplied.get("disproof_verified") is True:
                    command.append("--disproof-verified")
                if supplied.get("missing_condition"):
                    command.extend(["--missing-condition", str(supplied["missing_condition"])])
            elif verdict:
                command.extend(["--reason", verdict])
            command.extend(["--intent", intent])
            completed = subprocess.run(command, check=False, capture_output=True, text=True)
            closed = completed.returncode == 0
            results.append(
                {
                    "id": issue_id,
                    "closed": closed,
                    "returncode": completed.returncode,
                }
            )
            if closed:
                cluster_id = str(cluster.get("id") or "")
                plan.setdefault("recorded", {})
                closed_ids = (
                    plan["recorded"].setdefault(cluster_id, {}).setdefault("closed_issues", [])
                )
                if issue_id not in closed_ids:
                    closed_ids.append(issue_id)
    plan["mutated"] = any(row.get("closed") for row in results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issues", help="issues.json from issue_ingest.py")
    parser.add_argument("--verification", help="records matching schemas/verification.schema.json")
    parser.add_argument("--output", default="", help="default: converge-actions.json by --issues")
    parser.add_argument("--actions", default="", help="matches schemas/actions.schema.json")
    parser.add_argument(
        "--template",
        choices=["verification", "actions"],
        help="write a valid, empty input file for this run and stop",
    )
    parser.add_argument(
        "--handoff-receipt", default="", help="answer of l9-pr-remediation accept_issue_handoff.py"
    )
    parser.add_argument("--post-merge", default="", help="result of post_merge.py --apply")
    parser.add_argument(
        "--friction",
        default="",
        metavar="STEP|WHAT|DID|EVIDENCE",
        help="record one friction line now; alone, record it and stop",
    )
    parser.add_argument("--todo-state", default="")
    parser.add_argument("--evidence", default="")
    parser.add_argument("--intent", choices=["converge", "diagnose"], default="converge")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--memory-authorized", action="store_true")
    parser.add_argument("--memory-receipt", default="")
    parser.add_argument(
        "--memory-error", default="", help="answer of the run's one failed memory attempt"
    )
    parser.add_argument("--bound-repo", default="")
    args = parser.parse_args()
    refuse_stale_pack(_HERE.parent / "SKILL.md")

    if args.friction:
        noted = append_friction(args.friction)
        if not args.issues:
            print(json.dumps({"ok": True, "friction": noted}))
            return 0
    if not args.issues or not (args.verification or args.template):
        parser.error("--issues and --verification are required")
    issues_path = Path(args.issues)
    rows, inventory = _load_issues(issues_path)
    verification = load_valid(Path(args.verification), "verification") if args.verification else {}
    recorded = load_valid(Path(args.actions), "actions") if args.actions else {}
    memory_error = " ".join(redact_secrets(args.memory_error).split())[:300]
    if args.template:
        plan = run_converge(rows, verification, dry_run=True)
        make = verification_template if args.template == "verification" else actions_template
        filled = require_valid(make(plan), args.template, "template")
        name = f"{args.template}.json"
        dest = write_json(output_path(args.output, name, beside=issues_path.parent), filled)
        print(json.dumps({"ok": True, "records": len(filled), "output": str(dest)}))
        return 0
    todo_state = {}
    if args.todo_state:
        loaded_todo = json.loads(Path(args.todo_state).read_text(encoding="utf-8"))
        todo_state = loaded_todo if isinstance(loaded_todo, dict) else {}
    receipt = None
    if args.memory_receipt:
        loaded_receipt = json.loads(Path(args.memory_receipt).read_text(encoding="utf-8"))
        receipt = loaded_receipt if isinstance(loaded_receipt, dict) else None
    preview = bool(args.dry_run) or args.intent == "diagnose"
    if args.handoff_receipt:
        answer = load_valid(Path(args.handoff_receipt), "pr-handoff-receipt")
        recorded = accept_handoffs(run_converge(rows, verification, dry_run=True), recorded, answer)
    if args.post_merge:
        settled = load_valid(Path(args.post_merge), "post-merge")
        recorded = accept_post_merge(
            run_converge(rows, verification, dry_run=True), recorded, settled
        )
    plan = run_converge(
        rows,
        verification,
        actions=recorded,
        intent=args.intent,
        dry_run=preview,
        todo_state=todo_state,
        memory_authorized=args.memory_authorized,
        bound_repo=args.bound_repo,
        memory_receipt=receipt,
        memory_error=memory_error,
    )
    plan = {**inventory, **plan}
    if args.apply and (args.dry_run or args.intent == "diagnose"):
        raise SystemExit(
            "BLOCKED: --apply mutates GitHub and cannot run with --dry-run or diagnose"
        )
    if args.apply:
        evidence = {}
        if args.evidence:
            loaded_evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
            evidence = loaded_evidence if isinstance(loaded_evidence, dict) else {}
        plan["close_results"] = _apply_closes(plan, evidence, intent=args.intent)
        for cluster_id, done in (plan.get("recorded") or {}).items():
            recorded[cluster_id] = {**(recorded.get(cluster_id) or {}), **done}
        by_id = {str(row.get("id")): row for row in plan["issues"]}
        plan["completeness"] = close_gaps(
            converge_complete(plan["clusters"], recorded, intent=args.intent, dry_run=False),
            [
                {**by_id[member["id"]], "next_action": member["next_action"]}
                for cluster in plan["clusters"]
                for member in cluster["members"]
            ],
            plan["findings"],
            recorded,
        )
    dest = output_path(args.output, "converge-actions.json", beside=issues_path.parent)
    write_json(dest, plan)
    memory = f"UNKNOWN {memory_error}" if memory_error else "not attempted"
    if receipt and plan["memory"]:
        memory = str(plan["memory"][0]["closeout"])
    run_receipt = build_receipt(plan, recorded, memory=memory, friction=read_friction())
    require_valid(run_receipt, "run-receipt", "run receipt")
    receipt_path = write_json(dest.with_name(f"{dest.stem}.receipt.json"), run_receipt)
    print(
        json.dumps(
            {
                "ok": True,
                "cluster_count": len(plan["clusters"]),
                "mutated": plan["mutated"],
                "completeness": plan["completeness"].get("status"),
                "output": str(dest),
                "receipt": str(receipt_path),
                "dispositions": dict(
                    Counter(
                        row["disposition"]
                        for row in [*run_receipt["dispositions"], *run_receipt["findings"]]
                    )
                ),
                "blocked": run_receipt["blocked"],
                "memory": memory,
                "friction": run_receipt["friction"],
            }
        )
    )
    completeness = plan["completeness"]
    if (
        completeness.get("complete") is False
        and not plan["completeness"].get("status") == "REPORT_ALLOWED"
    ):
        return int(completeness.get("exit_code") or 2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

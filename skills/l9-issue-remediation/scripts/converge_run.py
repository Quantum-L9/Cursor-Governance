#!/usr/bin/env python3
"""Apply verification, cluster, and choose Converge actions.

Default mode writes the action plan and does not mutate GitHub.
--apply may close only when next_action is close and evidence plus
confirmation were supplied. --apply does not patch.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from cluster_rank import _validated_output, cluster_issues  # noqa: E402
from converge_action import converge_complete, next_action  # noqa: E402
from ownership import apply_verification, candidate_findings  # noqa: E402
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
        "namespace_used": namespace,
    }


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
    }


def _cluster_action(actions: list[str]) -> str:
    for name in ("close", "patch", "classify", "ask_human", "leave_ci", "leave_standing"):
        if name in actions:
            return name
    return actions[0] if actions else "report"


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
) -> dict:
    """Classify, cluster, and choose next actions without mutating GitHub."""
    rows = [dict(row) for row in issues if isinstance(row, dict)]
    candidates: list[dict] = []
    for row in rows:
        record = _verification_for(row, verification)
        if isinstance(record, dict) and record:
            apply_verification(row, record)
        findings = row.get("candidate_findings") or candidate_findings(row)
        if findings:
            row["candidate_findings"] = findings
            candidates.append({"id": row.get("id"), "candidate_findings": findings})
    clusters = cluster_issues(rows)
    by_id = {str(row.get("id") or ""): row for row in rows}
    planned: list[dict] = []
    for cluster in clusters:
        member_actions: list[str] = []
        members: list[dict] = []
        verdicts: list[str] = []
        for issue_id in cluster.get("issues") or []:
            issue = by_id.get(str(issue_id)) or {}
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
            members.append(item)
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
        memory_breadcrumb(owner, authorized=memory_authorized) for owner in owners if owner
    ]
    completeness = converge_complete(
        planned,
        actions or {},
        intent=intent,
        dry_run=dry_run,
    )
    return {
        "clusters": planned,
        "issues": rows,
        "candidate_findings": candidates,
        "session_refs": session_refs,
        "memory": breadcrumbs,
        "completeness": completeness,
        "mutated": False,
    }


def _load_issues(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("issues") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise SystemExit("BLOCKED: issues payload must be a list or {issues: [...]}")
    return [row for row in rows if isinstance(row, dict)]


def _apply_closes(plan: dict, evidence: dict) -> list[dict]:
    """Close only planned close actions that supplied evidence and confirmation."""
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
                plan["recorded"].setdefault(cluster_id, {})["closed"] = True
    plan["mutated"] = any(row.get("closed") for row in results)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issues", required=True)
    parser.add_argument("--verification", required=True)
    parser.add_argument("--output", default="converge-actions.json")
    parser.add_argument("--actions", default="")
    parser.add_argument("--todo-state", default="")
    parser.add_argument("--evidence", default="")
    parser.add_argument("--intent", choices=["converge", "diagnose"], default="converge")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    parser.add_argument("--memory-authorized", action="store_true")
    parser.add_argument("--bound-repo", default="")
    args = parser.parse_args()

    issues_path = Path(args.issues)
    verification_path = Path(args.verification)
    if not issues_path.is_file():
        raise SystemExit(f"BLOCKED: issues file missing: {issues_path}")
    if not verification_path.is_file():
        raise SystemExit(f"BLOCKED: verification file missing: {verification_path}")
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    if not isinstance(verification, dict):
        raise SystemExit("BLOCKED: verification map must be an object keyed by issue id")
    recorded = {}
    if args.actions:
        loaded = json.loads(Path(args.actions).read_text(encoding="utf-8"))
        recorded = loaded if isinstance(loaded, dict) else {}
    todo_state = {}
    if args.todo_state:
        loaded_todo = json.loads(Path(args.todo_state).read_text(encoding="utf-8"))
        todo_state = loaded_todo if isinstance(loaded_todo, dict) else {}
    plan = run_converge(
        _load_issues(issues_path),
        verification,
        actions=recorded,
        intent=args.intent,
        dry_run=args.dry_run or (not args.apply and not args.require_complete),
        todo_state=todo_state,
        memory_authorized=args.memory_authorized,
        bound_repo=args.bound_repo,
    )
    if args.apply:
        evidence = {}
        if args.evidence:
            loaded_evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
            evidence = loaded_evidence if isinstance(loaded_evidence, dict) else {}
        plan["close_results"] = _apply_closes(plan, evidence)
        plan["completeness"] = converge_complete(
            plan["clusters"],
            {**(recorded or {}), **(plan.get("recorded") or {})},
            intent=args.intent,
            dry_run=False,
        )
    dest = _validated_output(args.output)
    dest.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "cluster_count": len(plan["clusters"]),
                "mutated": plan["mutated"],
                "completeness": plan["completeness"].get("status"),
                "output": str(dest),
            }
        )
    )
    completeness = plan["completeness"]
    if (args.apply or args.require_complete) and completeness.get("complete") is False:
        return int(completeness.get("exit_code") or 2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

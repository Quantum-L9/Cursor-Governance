from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .common import load_json
from .contracts import (
    ContractError,
    draft_source_contract,
    register_source_contract,
    render_contract,
)
from .controller import (
    ControllerError,
    add_approval,
    admit_resume,
    bind_dispatch,
    bootstrap,
    claim_task,
    complete_campaign,
    complete_task,
    evaluate_gate,
    export_handoff,
    fail_task,
    fresh_workspace,
    mediated_write_attributions,
    next_tasks,
    open_runtime,
    prepare_worktree,
    reconcile_legacy,
    reconcile_repositories,
    record_attempt,
    recover,
    recover_execution,
    release_lease,
    relock_definitions,
    run_generator,
    set_decision,
    set_halt,
    set_unknown,
    start_task,
    status,
    validate_runtime,
    verify_attempt,
    write_from_git,
)
from .dispatch import dispatch_rendered_contract
from .exec_env import resolve_exec_env


def print_json(value) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


class _Once(argparse.Action):
    """An option that may be given once: a repeat is refused, never last-one-wins.

    A worker is granted `pec write-from-git <task> --workspace <ws>` as a prefix
    (P1-B). Were a later `--workspace` to override the granted one, an appended
    flag would move the write and its receipt to a workspace the grant never named.
    """

    def __call__(self, parser, namespace, values, option_string=None) -> None:  # noqa: ANN001
        if getattr(namespace, f"_once_{self.dest}", False):
            parser.error(f"argument {option_string}: given more than once")
        setattr(namespace, f"_once_{self.dest}", True)
        setattr(namespace, self.dest, values)


class _StrictParser(argparse.ArgumentParser):
    """A subcommand parser that takes no option abbreviation and no second `--workspace`."""

    def __init__(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def add_argument(self, *names, **kwargs):  # noqa: ANN002, ANN003, ANN201
        if "--workspace" in names and "action" not in kwargs:
            kwargs["action"] = _Once
        return super().add_argument(*names, **kwargs)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="pec", description="Program Execution Controller", allow_abbrev=False
    )
    sub = p.add_subparsers(dest="command", required=True, parser_class=_StrictParser)

    cmd = sub.add_parser("bootstrap")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--blueprint", required=True, type=Path)
    cmd.add_argument(
        "--admission-draft",
        action="store_true",
        help="test-only inspect path; live campaigns use make campaign INTENT=",
    )

    cmd = sub.add_parser("validate")
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser(
        "admit-resume",
        help="read-only: may this live runtime resume against the Blueprint on disk?",
    )
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser(
        "relock",
        help="adopt edited task definitions without discarding completed history",
    )
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument(
        "--task",
        action="append",
        dest="tasks",
        metavar="TASK_ID",
        help="relock these definitions instead of inferring; repeatable. Use when "
        "the caller compared the authored campaign source, which is more precise "
        "than the compiled blueprint once admission has annotated it.",
    )

    cmd = sub.add_parser(
        "fresh-workspace",
        help="Controller recovery, then clear task worktrees, registrations and pec/* branches",
    )
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--repository", required=True, type=Path)
    cmd.add_argument("--task-id", action="append", default=[])
    cmd.add_argument("--actor", default="operator")
    cmd.add_argument("--reason", default="fresh-workspace")
    cmd.add_argument(
        "--provider-terminated",
        action="store_true",
        help="the caller confirmed every affected provider window has terminated",
    )

    cmd = sub.add_parser(
        "recover-execution",
        help="fence live attempts, preserve evidence, release leases (no filesystem sweep)",
    )
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--reason", required=True)
    cmd.add_argument("--task-id", action="append", default=[])
    cmd.add_argument("--repository", type=Path, default=None)
    cmd.add_argument("--provider-terminated", action="store_true")
    cmd.add_argument(
        "--keep-worktrees",
        action="store_true",
        help="preserve the worktree in place after fencing (evidence is still captured)",
    )

    cmd = sub.add_parser(
        "resolve-env", help="report the interpreter validation commands will resolve"
    )
    cmd.add_argument("--cwd", type=Path)

    cmd = sub.add_parser("reconcile")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--repository", action="append", default=[], help="repository_id=/path")

    cmd = sub.add_parser(
        "reconcile-legacy",
        help="classify a runtime created under older law: lock, EXECUTING tasks, terminal state",
    )
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", default="operator")

    for name in ["status", "next"]:
        cmd = sub.add_parser(name)
        cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser("preflight")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--task-id")
    cmd.add_argument("--surface", default="cursor")
    cmd.add_argument("--receipt-workspace", type=Path)

    cmd = sub.add_parser("draft-contract")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--output", required=True, type=Path)

    cmd = sub.add_parser("register-contract")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--file", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--replace", action="store_true")

    cmd = sub.add_parser("claim")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--holder", required=True)
    cmd.add_argument("--ttl-hours", type=int, default=8)
    cmd.add_argument("--ttl-minutes", type=int, default=None)

    cmd = sub.add_parser("prepare")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser("render-contract")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser("start")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--provider-ref", default=None)

    cmd = sub.add_parser(
        "bind-dispatch", help="record the provider execution id on the live attempt"
    )
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--provider-execution-id", required=True)
    cmd.add_argument("--provider-ref", default=None)

    cmd = sub.add_parser(
        "write-from-git",
        help="write one git object byte-exactly into the task write scope, with a receipt",
    )
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument(
        "--source", required=True, action=_Once, help="git:<repository_id>@<rev>:<path>"
    )
    cmd.add_argument(
        "--dest", required=True, action=_Once, help="repo-relative destination in the write scope"
    )
    cmd.add_argument(
        "--source-checkout",
        action=_Once,
        type=Path,
        default=None,
        help="local clone of a declared git_sources repository (not needed for the task's own)",
    )

    cmd = sub.add_parser(
        "run-generator",
        help="run a declared generator and attribute its in-scope outputs",
    )
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument(
        "--generator", required=True, type=int, action=_Once, help="index into generators"
    )

    cmd = sub.add_parser(
        "attributions",
        help="the live attempt's mediated-write receipts, re-verified against the tree",
    )
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser("record-attempt")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--receipt", required=True, type=Path)

    cmd = sub.add_parser("verify")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument(
        "--source-checkout",
        action="append",
        default=[],
        metavar="REPOSITORY_ID=PATH",
        help=(
            "local clone of a declared git_sources repository, for a git_blob_equals "
            "check whose source is not the task's own repository (repeatable)"
        ),
    )

    cmd = sub.add_parser("complete")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--evidence-id", action="append", default=[])

    cmd = sub.add_parser("fail")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--reason", required=True)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("release-lease")
    cmd.add_argument("task_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--reason", required=True)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("recover")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("add-approval")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--file", required=True, type=Path)

    cmd = sub.add_parser("set-decision")
    cmd.add_argument("decision_id")
    cmd.add_argument("status", choices=["pending", "accepted", "rejected", "superseded"])
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--evidence-id", action="append", default=[])
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("set-unknown")
    cmd.add_argument("unknown_id")
    cmd.add_argument("status", choices=["open", "resolved", "accepted_risk", "superseded"])
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--evidence-id", action="append", default=[])
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser(
        "evaluate-gate",
        help="derive a gate verdict from evidence; the Controller decides PASS/FAIL/UNKNOWN",
    )
    cmd.add_argument("gate_id")
    cmd.add_argument(
        "expected_result",
        nargs="?",
        default=None,
        choices=["PASS", "FAIL", "BLOCKED", "UNKNOWN", "NOT_APPLICABLE_WITH_REASON"],
        help="non-authoritative: the result the caller expects; a mismatch with the "
        "derived result fails AFTER the derivation is recorded",
    )
    cmd.add_argument("--expected", dest="expected_flag", default=None)
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--evidence-id", action="append", default=[])
    cmd.add_argument("--method", default=None, help="recorded as caller_method only")
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--waiver-id")

    cmd = sub.add_parser("halt")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--reason", required=True)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("resume")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--reason", required=True)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("export-handoff")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--output", required=True, type=Path)
    cmd.add_argument("--repository-root", type=Path)

    cmd = sub.add_parser("close")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument(
        "--verdict",
        required=True,
        choices=["CONVERGED", "CONVERGED_WITH_NON_BLOCKING_RISKS", "NOT_CONVERGED"],
    )
    cmd.add_argument(
        "--evidence",
        action="append",
        default=[],
        help="key=value closeout evidence (repeatable)",
    )

    cmd = sub.add_parser("plan-revision")
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser("replan-propose")
    cmd.add_argument("revision_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--program-id", required=True)
    cmd.add_argument("--trigger-evidence-id", action="append", default=[])
    cmd.add_argument("--affected-future-task-id", action="append", default=[])
    cmd.add_argument("--delta-file", required=True, type=Path)
    cmd.add_argument("--expected-validation-effect", required=True)
    cmd.add_argument("--proposer-actor", required=True)

    cmd = sub.add_parser("replan-verify")
    cmd.add_argument("revision_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--verifier-actor", required=True)

    cmd = sub.add_parser("replan-activate")
    cmd.add_argument("revision_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("replan-reject")
    cmd.add_argument("revision_id")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--reason", required=True)
    cmd.add_argument("--actor", required=True)

    cmd = sub.add_parser("replan-list")
    cmd.add_argument("--workspace", required=True, type=Path)

    cmd = sub.add_parser("project-replan")
    cmd.add_argument("--workspace", required=True, type=Path)
    cmd.add_argument("--repository-root", required=True, type=Path)
    cmd.add_argument("--actor", required=True)
    cmd.add_argument("--replan-revision-id")
    return p


#: Commands that only the campaign entrance runs. `halt` is not one of them: the
#: stop of a campaign works from any shell.
_TUNNEL_COMMANDS = frozenset(
    {
        "bootstrap",
        "relock",
        "fresh-workspace",
        "recover-execution",
        "reconcile",
        "reconcile-legacy",
        "draft-contract",
        "register-contract",
        "claim",
        "prepare",
        "render-contract",
        "start",
        "bind-dispatch",
        "record-attempt",
        "verify",
        "complete",
        "fail",
        "release-lease",
        "recover",
        "add-approval",
        "set-decision",
        "set-unknown",
        "evaluate-gate",
        "resume",
        "export-handoff",
        "close",
        "replan-propose",
        "replan-verify",
        "replan-activate",
        "replan-reject",
        "project-replan",
    }
)


def peek_command(argv: list[str] | None) -> str:
    tokens = sys.argv[1:] if argv is None else list(argv)
    for token in tokens:
        if not token.startswith("-"):
            return token
    return ""


def require_campaign_tunnel(command: str) -> None:
    if command not in _TUNNEL_COMMANDS:
        return
    if os.environ.get("L9_CAMPAIGN_TUNNEL") == "1":
        return
    if os.environ.get("L9_ALLOW_PEC_DIRECT") == "1":
        return
    raise ControllerError(
        f"pec {command} is not a live campaign front door; "
        'use make -C "$HOME/.cursor-governance" campaign INTENT=<brief.md>'
    )


def main(argv: list[str] | None = None, *, template_root: Path) -> int:
    try:
        require_campaign_tunnel(peek_command(argv))
        args = parser().parse_args(argv)
        if args.command == "bootstrap":
            if args.admission_draft and os.environ.get("L9_ALLOW_ADMISSION_DRAFT") != "1":
                raise ControllerError(
                    "--admission-draft is not a live campaign path; "
                    'use make -C "$HOME/.cursor-governance" campaign INTENT=<brief.md>'
                )
            value = bootstrap(
                args.workspace,
                args.blueprint,
                template_root,
                admission_draft=args.admission_draft,
            )
        elif args.command == "validate":
            value = validate_runtime(args.workspace)
            if value["status"] != "PASS":
                print_json(value)
                return 1
        elif args.command == "admit-resume":
            value = admit_resume(args.workspace)
            if not value["may_execute"]:
                print_json(value)
                return 1
        elif args.command == "relock":
            value = relock_definitions(args.workspace, actor=args.actor, task_ids=args.tasks)
        elif args.command == "fresh-workspace":
            value = fresh_workspace(
                args.workspace,
                args.repository,
                args.actor,
                reason=args.reason,
                task_ids=args.task_id or None,
                provider_terminated=args.provider_terminated,
            )
        elif args.command == "recover-execution":
            value = recover_execution(
                args.workspace,
                args.actor,
                reason=args.reason,
                task_ids=args.task_id or None,
                repository=args.repository,
                provider_terminated=args.provider_terminated,
                clean_worktrees=not args.keep_worktrees,
            )
        elif args.command == "resolve-env":
            value = resolve_exec_env(args.cwd).describe()
        elif args.command == "reconcile":
            value = reconcile_repositories(args.workspace, args.repository)
        elif args.command == "reconcile-legacy":
            value = reconcile_legacy(args.workspace, args.actor)
            if value["status"] != "RECONCILED":
                print_json(value)
                return 1
        elif args.command == "status":
            value = status(args.workspace)
        elif args.command == "next":
            value = next_tasks(args.workspace)
        elif args.command == "preflight":
            from .preflight import preflight

            value = preflight(
                args.workspace,
                task_id=args.task_id,
                surface=args.surface,
                receipt_workspace=args.receipt_workspace,
            )
        elif args.command == "draft-contract":
            db, _ = open_runtime(args.workspace)
            try:
                value = {
                    "path": str(
                        draft_source_contract(
                            db,
                            args.task_id,
                            args.output,
                            workspace=args.workspace.resolve(),
                        )
                    )
                }
            finally:
                db.close()
        elif args.command == "register-contract":
            db, ledger = open_runtime(args.workspace)
            try:
                value = register_source_contract(
                    db,
                    ledger,
                    args.workspace.resolve(),
                    args.task_id,
                    args.file,
                    args.actor,
                    args.replace,
                )
            finally:
                db.close()
        elif args.command == "claim":
            value = claim_task(
                args.workspace,
                args.task_id,
                args.holder,
                args.ttl_hours,
                ttl_minutes=args.ttl_minutes,
            )
        elif args.command == "prepare":
            value = prepare_worktree(args.workspace, args.task_id)
        elif args.command == "render-contract":
            db, ledger = open_runtime(args.workspace)
            try:
                value = render_contract(db, ledger, args.workspace.resolve(), args.task_id)
                rendered = load_json(Path(value["contract"]))
                value["dispatch"] = dispatch_rendered_contract(rendered)
            finally:
                db.close()
        elif args.command == "start":
            value = start_task(
                args.workspace, args.task_id, args.actor, provider_ref=args.provider_ref
            )
        elif args.command == "bind-dispatch":
            value = bind_dispatch(
                args.workspace,
                args.task_id,
                provider_execution_id=args.provider_execution_id,
                provider_ref=args.provider_ref,
            )
        elif args.command == "write-from-git":
            value = write_from_git(
                args.workspace,
                args.task_id,
                source=args.source,
                dest=args.dest,
                source_checkout=args.source_checkout,
            )
        elif args.command == "run-generator":
            value = run_generator(args.workspace, args.task_id, index=args.generator)
        elif args.command == "attributions":
            value = mediated_write_attributions(args.workspace, args.task_id)
        elif args.command == "record-attempt":
            value = record_attempt(args.workspace, args.task_id, args.receipt)
        elif args.command == "verify":
            checkouts: dict[str, Path] = {}
            for entry in args.source_checkout:
                repository_id, sep, raw_path = str(entry).partition("=")
                if not sep or not repository_id or not raw_path:
                    raise ControllerError(
                        f"--source-checkout {entry!r} is not REPOSITORY_ID=PATH",
                        error_code="SOURCE_CHECKOUT_INVALID",
                    )
                checkouts[repository_id] = Path(raw_path)
            value = verify_attempt(args.workspace, args.task_id, source_checkouts=checkouts)
        elif args.command == "complete":
            value = complete_task(args.workspace, args.task_id, args.actor, args.evidence_id)
        elif args.command == "fail":
            value = fail_task(args.workspace, args.task_id, args.reason, args.actor)
        elif args.command == "release-lease":
            value = release_lease(args.workspace, args.task_id, args.reason, args.actor)
        elif args.command == "recover":
            value = recover(args.workspace, args.actor)
        elif args.command == "add-approval":
            value = add_approval(args.workspace, args.file)
        elif args.command == "set-decision":
            value = set_decision(
                args.workspace, args.decision_id, args.status, args.evidence_id, args.actor
            )
        elif args.command == "set-unknown":
            value = set_unknown(
                args.workspace, args.unknown_id, args.status, args.evidence_id, args.actor
            )
        elif args.command == "evaluate-gate":
            value = evaluate_gate(
                args.workspace,
                args.gate_id,
                args.expected_flag or args.expected_result,
                args.evidence_id,
                args.method,
                args.actor,
                args.waiver_id,
            )
        elif args.command == "halt":
            value = set_halt(args.workspace, True, args.reason, args.actor)
        elif args.command == "resume":
            value = set_halt(args.workspace, False, args.reason, args.actor)
        elif args.command == "export-handoff":
            value = export_handoff(
                args.workspace, args.actor, args.output, repository_root=args.repository_root
            )
        elif args.command == "close":
            evidence = {}
            for item in args.evidence:
                if "=" not in item:
                    raise ControllerError(f"evidence must be key=value, got {item}")
                key, value_text = item.split("=", 1)
                evidence[key] = value_text
            value = complete_campaign(args.workspace, args.actor, args.verdict, evidence=evidence)
        elif args.command == "plan-revision":
            from .replan import current_plan_revision

            value = current_plan_revision(args.workspace)
        elif args.command == "replan-propose":
            from .replan import propose

            delta = json.loads(args.delta_file.read_text(encoding="utf-8"))
            value = propose(
                args.workspace,
                revision_id=args.revision_id,
                program_id=args.program_id,
                trigger_evidence_ids=args.trigger_evidence_id,
                affected_future_task_ids=args.affected_future_task_id,
                delta=delta,
                expected_validation_effect=args.expected_validation_effect,
                proposer_actor=args.proposer_actor,
            )
        elif args.command == "replan-verify":
            from .replan import verify

            value = verify(args.workspace, args.revision_id, verifier_actor=args.verifier_actor)
        elif args.command == "replan-activate":
            from .replan import activate

            value = activate(args.workspace, args.revision_id, actor=args.actor)
        elif args.command == "replan-reject":
            from .replan import reject

            value = reject(args.workspace, args.revision_id, actor=args.actor, reason=args.reason)
        elif args.command == "replan-list":
            from .replan import list_revisions

            value = {"revisions": list_revisions(args.workspace)}
        elif args.command == "project-replan":
            from .replan import project

            value = project(
                args.workspace,
                repository_root=args.repository_root,
                actor=args.actor,
                replan_revision_id=args.replan_revision_id,
            )
        else:
            raise ControllerError(f"unsupported command: {args.command}")
        print_json(value)
        return 0
    except (ControllerError, ContractError, ValueError, RuntimeError) as exc:
        # Flattening every failure to one string lost what kind of failure it
        # was: a caller could not tell a contract defect from a state refusal
        # from a bad argument without parsing prose.
        payload: dict[str, Any] = {
            "status": "ERROR",
            "error": str(exc),
            "error_type": type(exc).__name__,
        }
        code = getattr(exc, "error_code", None) or getattr(exc, "code", None)
        if isinstance(code, str) and code:
            payload["error_code"] = code
        print_json(payload)
        return 2

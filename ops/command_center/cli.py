"""``python -m ops.command_center {refresh,verify,status,export,permissions,serve}``."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from ops.command_center import collect, export_brief, github_source, server
from ops.command_center import snapshot as store
from ops.command_center.window import ALL_KINDS, iso


def _repos(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ops.command_center")
    sub = parser.add_subparsers(dest="command", required=True)

    refresh = sub.add_parser("refresh", help="collect (GET only), validate and atomically publish")
    refresh.add_argument("--window", choices=ALL_KINDS, default="today")
    refresh.add_argument("--repos", help="operator-selected owner/name list (not the fleet)")
    refresh.add_argument(
        "--scope", help="named operator scope under ops/command_center/scopes (e.g. priority)"
    )
    refresh.add_argument("--job-budget", type=int, default=400, help="requests for attempts/jobs")
    refresh.add_argument("--request-budget", type=int, default=4000)
    refresh.add_argument("--pr-readiness", help="owner/name list to read pr_board verdicts for")

    for name in ("verify", "status"):
        command = sub.add_parser(name)
        command.add_argument("--window", choices=ALL_KINDS, default="today")

    export = sub.add_parser("export", help="the served snapshot for the brief, same digest")
    export.add_argument("--window", choices=ALL_KINDS, default="today")
    export.add_argument("--format", choices=("json", "md"), default="md")

    perms = sub.add_parser(
        "permissions", help="probe the collector's GitHub permissions (GET only)"
    )
    perms.add_argument("--repos", help="owner/name list; default: fleet registry")

    serve = sub.add_parser("serve", help="serve the dashboard (127.0.0.1 unless --host)")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--host", help="bind address; non-loopback requires --auth-token-file")
    serve.add_argument("--auth-token-file", help="file holding the bearer token (never logged)")
    serve.add_argument(
        "--public-host",
        action="append",
        help="Host header the TLS ingress forwards; repeatable",
    )

    args = parser.parse_args(argv)

    if args.command == "refresh":
        try:
            snap = collect.refresh(
                args.window,
                repos=_repos(args.repos),
                scope=args.scope,
                job_budget=args.job_budget,
                request_budget=args.request_budget,
                pr_readiness=_repos(args.pr_readiness),
            )
        except collect.RefreshBusy as exc:
            print(f"refresh skipped: {exc}", file=sys.stderr)
            return 3
        except Exception as exc:  # noqa: BLE001 - reported, last valid snapshot kept
            print(
                f"refresh FAILED ({type(exc).__name__}: {exc}); last valid snapshot kept",
                file=sys.stderr,
            )
            return 1
        print(json.dumps({"published": snap["digest"], "generated_at": snap["generated_at"]}))
        return 0

    if args.command in ("verify", "status"):
        current = store.load_current(args.window)
        if current is None:
            print(f"no valid snapshot for window {args.window}", file=sys.stderr)
            return 1
        fresh = store.freshness(current)
        print(
            json.dumps(
                {
                    "digest": current["digest"],
                    "generated_at": current["generated_at"],
                    "verified": True,
                    "freshness": fresh,
                    "history": len(store.history(args.window)),
                },
                indent=2,
            )
        )
        return 0

    if args.command == "export":
        loaded = export_brief.load(args.window)
        if loaded is None:
            print(f"no valid snapshot for window {args.window}", file=sys.stderr)
            return 1
        snap, fresh = loaded
        if args.format == "json":
            print(json.dumps(export_brief.export_json(snap, fresh), indent=2, sort_keys=True))
        else:
            print(export_brief.export_markdown(snap, fresh))
        return 0

    if args.command == "permissions":
        from ops.command_center import fleet as fleet_mod  # noqa: PLC0415

        observed = iso(datetime.now(UTC))
        scope = fleet_mod.load_fleet(observed, explicit=_repos(args.repos))
        client = github_source.Client(budget=50)
        report = collect.permissions(client, scope["in_scope"], observed)
        report["scope"] = {k: scope.get(k) for k in ("state", "kind", "source_locator")}
        print(json.dumps(report, indent=2))
        return 0

    if args.command == "serve":
        try:
            return server.serve(
                args.port,
                host=args.host,
                token_file=args.auth_token_file,
                public_hosts=tuple(args.public_host) if args.public_host else None,
            )
        except (OSError, ValueError) as exc:
            print(f"command-center serve: {exc}", file=sys.stderr)
            return 2
    return 2

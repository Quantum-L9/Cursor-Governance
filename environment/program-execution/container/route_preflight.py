#!/usr/bin/env python3
"""In-container inference route preflight (lane L3-P2A).

Refuses before any campaign stage when the worker's inference route would not
be the one the operator configured:

* no route variable, or no route for the provider: the worker would inherit
  the default (Anthropic) backend. That is a substitution, not a route, so it
  is BLOCKED (INFERENCE_ROUTE_ABSENT);
* a route that declares no credential: BLOCKED (INFERENCE_ROUTE_NO_CREDENTIAL);
* a declared credential that does not bind through the host's Infisical
  machine identity: BLOCKED (INFERENCE_ROUTE_CREDENTIAL_UNBOUND).

It reuses peer_execution/inference_route.py, the route's one reader. The bound
value never leaves ``credential_bound`` (it returns a bool); only the route's
non-secret metadata is printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EXIT_BLOCKED = 3


def _blocked(code: str, detail: str) -> int:
    print(f"PEC route BLOCKED: {code}: {detail}", file=sys.stderr)
    return EXIT_BLOCKED


def check(provider: str, route_module, *, bind=None) -> int:
    try:
        route = route_module.load_route(provider)
    except route_module.InferenceRouteError as exc:
        return _blocked("INFERENCE_ROUTE_INVALID", str(exc))
    if route is None:
        return _blocked(
            "INFERENCE_ROUTE_ABSENT",
            f"{route_module.ROUTE_VARIABLE} names no route for {provider}; the worker "
            "would fall back to the default backend",
        )
    if route.credential_name is None:
        return _blocked("INFERENCE_ROUTE_NO_CREDENTIAL", f"route for {provider} binds no key")
    if not route_module.credential_bound(route, bind=bind):
        return _blocked(
            "INFERENCE_ROUTE_CREDENTIAL_UNBOUND",
            f"{route.credential_name} does not bind for this machine identity",
        )
    print(json.dumps({"pec_route": "PASS", **route.metadata()}, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--governance", type=Path, required=True)
    parser.add_argument("--provider", required=True)
    args = parser.parse_args(argv)
    pe_root = args.governance / "environment" / "program-execution"
    # Append, never prepend: `scripts` is defined by both Program Execution and the
    # repository root, and a prepend would hand PE's the name for the process
    # (test_pe_scripts_package_binding.SysPathHygieneTests).
    if str(pe_root) not in sys.path:
        sys.path.append(str(pe_root))
    from peer_execution import inference_route  # noqa: PLC0415

    return check(args.provider, inference_route)


if __name__ == "__main__":
    raise SystemExit(main())

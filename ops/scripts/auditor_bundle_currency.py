#!/usr/bin/env python3
"""AUDITOR-WORKS-PROOF (a): judge the auditor's projection bundles against admitted authority.

Reports CURRENT, STALE or UNKNOWN for each of

* ``l9.projection/auditor-execution@2`` (``generated/governance/auditor_execution/``), and
* the six domains of ``l9.domain-consumer-binding/pr-audit@2``, judged as one set,

with the evidence that decided it. Currency is judged at the latest ADMITTED Semantic
Foundation release's admission commit, resolved from the authority checkout's own release
records, never at ``.github`` main's tip (EVPROV-CURRENCY-ADMITTED). The check is read-only:
it never regenerates or edits a bundle. A STALE bundle is regenerated through the
trusted-replay path only.

``UNKNOWN`` is not CURRENT: a missing or unreadable authority checkout, an unresolvable
admitted head, or a verifier that could not run never reports success.

Usage: ``auditor_bundle_currency.py [--authority-root PATH] [--json]``. Exit 0 only when
every bundle is CURRENT.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

CURRENT = "CURRENT"
STALE = "STALE"
UNKNOWN = "UNKNOWN"

AUDITOR_BINDING = "governance/authority-bindings/auditor-execution.yaml"
PR_AUDIT_VERIFIER = "skills/l9-pr-audit/scripts/verify_canonical_authority.py"
DEFAULT_AUTHORITY = Path.home() / ".l9" / "authority" / ".github"


def classify_outcome(status: str, reason: str) -> str:
    """Map a shared-verifier outcome to a currency verdict.

    ``STALE`` and ``REJECTED`` (the bundle disagrees with the admitted law) are STALE;
    ``BLOCKED`` (the verifier could not decide) is UNKNOWN, never CURRENT.
    """
    if status in {"STALE", "REJECTED"}:
        return STALE
    return UNKNOWN


def judge_auditor_execution(
    core: Any, root: Path, spec: Any, bundle: Path, main_tip: str, admitted_commit: str
) -> dict[str, Any]:
    """Verify the auditor-execution bundle at *admitted_commit*, proven against *main_tip*."""
    try:
        verified = core.verify_profile_bundle(
            root, bundle, main_tip, spec, currency_revision=admitted_commit
        )
    except core.Outcome as outcome:
        return {
            "verdict": classify_outcome(outcome.status, outcome.reason),
            "status": outcome.status,
            "reason": outcome.reason,
            "detail": {k: str(v) for k, v in outcome.detail.items()},
        }
    return {
        "verdict": CURRENT,
        "status": "ADMITTED_AND_CURRENT",
        "components": sorted(verified["entries"]),
    }


def judge_pr_audit(
    root: Path, run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run
) -> dict[str, Any]:
    """Run the PR audit's own admitted-mode verifier over its domains and read its verdict."""
    done = run(
        [
            sys.executable,
            str(REPO / PR_AUDIT_VERIFIER),
            "--authority-root",
            str(root),
            "--mode",
            "admitted",
        ],
        capture_output=True,
        text=True,
        cwd=REPO,
        check=False,
    )
    try:
        report = json.loads(done.stdout)
    except ValueError:
        return {"verdict": UNKNOWN, "reason": "VERIFIER_OUTPUT_UNREADABLE", "exit": done.returncode}
    status = report.get("authority_status") or report.get("status")
    evidence = {
        "status": status,
        "bundle_status": report.get("bundle_status"),
        "exit": done.returncode,
    }
    if done.returncode == 0 and status == "ADMITTED_AND_CURRENT":
        return {"verdict": CURRENT, **evidence}
    verdict = STALE if status in {"STALE", "REJECTED"} else UNKNOWN
    return {"verdict": verdict, "reason": report.get("reason"), **evidence}


def report(root: Path) -> dict[str, Any]:
    """Judge both bundles against the admitted head of the authority checkout at *root*."""
    import auditor_mode  # noqa: PLC0415 - sys.path is set above

    out: dict[str, Any] = {"authority_root": str(root), "bundles": {}}
    core = auditor_mode._verifier_core()  # noqa: SLF001 - the one shared verifier loader
    try:
        tip = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "refs/remotes/origin/main"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        coordinates = core.authority_root(root, tip or None)
        main_tip = coordinates["revision"]
        admitted = core.resolve_admitted_head(root, main_tip)
    except core.Outcome as outcome:
        out["admitted_head"] = {"verdict": UNKNOWN, "reason": outcome.reason}
        out["verdict"] = UNKNOWN
        return out
    if admitted is None:
        out["admitted_head"] = {"verdict": UNKNOWN, "reason": "NO_RELEASE_RECORDS"}
        out["verdict"] = UNKNOWN
        return out
    out["authority_main"] = main_tip
    out["admitted_head"] = admitted

    doc = yaml.safe_load((REPO / AUDITOR_BINDING).read_text(encoding="utf-8"))
    upstream = doc["upstream"]
    spec = core.ProfileSpec(
        ref=upstream["profile_ref"],
        profile_class=upstream["profile_class"],
        consumer=upstream["profile_consumer"],
    )
    bundle = REPO / doc["bundle"]["path"]
    out["bundles"]["l9.projection/auditor-execution@2"] = judge_auditor_execution(
        core, root, spec, bundle, main_tip, admitted["commit"]
    )
    out["bundles"]["l9.domain-consumer-binding/pr-audit@2"] = judge_pr_audit(root)
    verdicts = {item["verdict"] for item in out["bundles"].values()}
    out["verdict"] = CURRENT if verdicts == {CURRENT} else (STALE if STALE in verdicts else UNKNOWN)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--authority-root", type=Path, default=DEFAULT_AUTHORITY)
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)
    result = report(args.authority_root)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"{result['verdict']}: auditor bundles at admitted {result.get('admitted_head')}")
        for ref, item in result["bundles"].items():
            print(f"  {item['verdict']}: {ref}")
    return 0 if result["verdict"] == CURRENT else 1


if __name__ == "__main__":
    raise SystemExit(main())

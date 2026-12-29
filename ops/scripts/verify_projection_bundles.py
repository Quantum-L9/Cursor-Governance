#!/usr/bin/env python3
"""Run every L9 Projection Bundle Verify leg in one job, one after another.

Called by ``.github/workflows/l9-projection-bundle-verify.yml`` (job ``verify``).
Until 2026-12-29 that job was a matrix: one runner per bundle, each paying for its
own checkout, Python and pip before a few seconds of verification. The legs are
unchanged; they now share one runner.

What stays exactly as the matrix had it:

* the leg list (:data:`BUNDLES`) and which steps a bundle runs (:func:`plan`);
* each step's name, environment and shell text, verbatim, run by the shell GitHub
  uses for ``shell: bash`` (``bash --noprofile --norc -eo pipefail``);
* a leg stops at its first failing step, and a bundle absent from the tree has
  nothing to verify;
* ``fail-fast: false``: every leg runs whatever the others did, and the job fails
  at the end when any leg failed.

What a shared runner needs that the matrix gave for free:

* a clean authority checkout per leg. The workflow clones ``Quantum-L9/.github``
  once, with every branch and tag, into ``org-source``. Each leg gets its own copy
  as ``org-authority``, detached at the revision its ``bundle.lock.json`` names, and
  its own copy as ``org-main``. No leg sees a checkout another leg touched, and no
  credential reaches this script: the copies are local.
* a clean workspace per leg. The report files a leg writes are removed after it.

Per-leg visibility: one log group per leg, a heading per leg and a results table
(leg, result, seconds) in the step summary, and one error annotation per failed
leg naming the step it failed at.

Exit codes: 0 every leg verified (or had nothing to verify), 1 a leg failed,
2 usage or a missing input directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

#: The legs, in the order the matrix listed them. This is the one list.
BUNDLES: tuple[str, ...] = (
    "architecture_intelligence",
    "coding_agent_execution",
    "pr_audit",
    "operating_plane_v2",
    "domain_architecture",
    "domain_architecture_v2",
    "domain_governance",
    "domain_governance_v2",
    "domain_evidence_provenance",
    "domain_evidence_provenance_v2",
    "domain_contracts_conformance",
    "domain_contracts_conformance_v3",
    "domain_capabilities_dependencies",
    "domain_capabilities_dependencies_v2",
    "domain_strategic_value",
    "domain_signals",
    "domain_identity_attribution",
    "technical_coordination",
    "autonomy",
    "strategic_planning_context",
    "strategic_metacognition",
    "strategic_planner_value",
)

#: Bundles verified by the binding-parameterized adapter besides every ``domain_*``.
BINDING_ADAPTER_BUNDLES = frozenset(
    {
        "technical_coordination",
        "autonomy",
        "strategic_planning_context",
        "strategic_metacognition",
        "strategic_planner_value",
    }
)

#: What a leg leaves in the workspace; removed after it so the next leg starts clean.
LEG_OUTPUTS = (
    "admission.json",
    "operating_plane_v2_candidate.json",
    "operating_plane_v2_admitted.json",
)

SHELL = ("bash", "--noprofile", "--norc", "-eo", "pipefail", "-c")
SHA = re.compile(r"^[0-9a-f]{40}$")
NO_BYTECODE = {"PYTHONDONTWRITEBYTECODE": "1"}

# The two report lines are longer than this file's line limit, so they are assembled
# here; the shell text each step runs is the matrix step's, byte for byte
# (tests/ops/scripts/test_verify_projection_bundles.py pins every digest).
TEE = ' | tee -a "$GITHUB_STEP_SUMMARY"\n'
ADMISSION_REPORT = (
    'python -c \'import json,sys; r=json.load(open("admission.json")); '
    'print("status:", r["status"], "authority:", r.get("authority_status"), '
    '"reason:", r["reason"])\'' + TEE
)
OPERATING_PLANE_REPORT = (
    'python -c \'import json; r=json.load(open("operating_plane_v2_{mode}.json")); '
    'print("status:", r["status"], "reason:", r["reason"])\'' + TEE
)


@dataclass(frozen=True)
class Step:
    """One step of a leg: the matrix step's name, environment and shell text."""

    name: str
    script: str
    env: tuple[str, ...] = ()
    no_bytecode: bool = True
    #: Copy ``org-source`` to ``org-main`` first (the matrix's independent checkout).
    needs_main: bool = False


ARCHITECTURE_CANDIDATE = Step(
    "Verify the architecture-intelligence bundle at the revision it names (candidate mode)",
    """\
set +e
python skills/l9-global-architect/scripts/verify_architecture_intelligence.py \\
  --mode candidate \\
  --authority-root ../org-authority \\
  --expect-revision "$REVISION"
code=$?
# 5 = BUNDLE_VERIFIED: coherent and current at its revision. Anything else fails.
[[ $code -eq 5 ]] || exit 1
""",
    env=("REVISION",),
)

# Architect-mode domain bundles (governance/architect-mode/MODE.yaml) are verified by the
# same binding-parameterized adapter, one binding per domain.
BINDING_CANDIDATE = Step(
    "Verify the architect-mode domain bundle at the revision it names (candidate mode)",
    """\
name="${BUNDLE#domain_}"; name="${name//_/-}"
binding="governance/projection-bindings/$name.yaml"
set +e
python skills/l9-global-architect/scripts/verify_architecture_intelligence.py \\
  --binding "$binding" \\
  --mode candidate \\
  --authority-root ../org-authority \\
  --expect-revision "$REVISION"
code=$?
# 5 = BUNDLE_VERIFIED: coherent and current at its revision. Anything else fails.
[[ $code -eq 5 ]] || exit 1
""",
    env=("REVISION", "BUNDLE"),
)

# The committed pr_audit bundle is the predecessor of the audit's domains. Nothing loads it, so
# only its integrity is checked, until it is retired. The admitted step below judges what the
# audit does load: the six domains and the admitted consumer binding, as one set.
PR_AUDIT_CANDIDATE = Step(
    "Verify the pr-audit bundle at the revision it names (candidate mode)",
    """\
set +e
python skills/l9-pr-audit/scripts/verify_canonical_authority.py \\
  --binding governance/projection-bindings/pr-audit.yaml \\
  --mode candidate \\
  --authority-root ../org-authority \\
  --expect-revision "$REVISION"
code=$?
# 5 = BUNDLE_VERIFIED: coherent and current at its revision. Anything else fails.
[[ $code -eq 5 ]] || exit 1
""",
    env=("REVISION",),
)

CODING_VERIFY = Step(
    "Verify the coding-agent-execution bundle at the revision it names",
    """\
# The coding verifier binds law bytes to the pin from commit objects, requires the
# checkout's HEAD to be the pin (the checkout above is exactly that revision), and
# refuses a pin no fetched origin ref contains, so the canonical main is fetched first.
# fetch-depth: 0 already fetched every ref seconds ago; a second fetch has no
# credential (persist-credentials: false) against the private repository.
git -C ../org-authority rev-parse --verify -q refs/remotes/origin/main >/dev/null
python skills/l9-coding-agent/scripts/verify_canonical_binding.py \\
  --authority-root ../org-authority \\
  --bundle generated/governance/coding_agent_execution \\
  --expect-revision "$REVISION"
""",
    env=("REVISION",),
)

OPERATING_PLANE_CANDIDATE = Step(
    "Verify operating-plane v2 against the exact bundle revision (candidate only)",
    """\
# fetch-depth: 0 already fetched every ref seconds ago; a second fetch has no
# credential (persist-credentials: false) against the private repository.
git -C ../org-authority rev-parse --verify -q refs/remotes/origin/main >/dev/null
set +e
python ops/scripts/operating_plane_v2_projection.py \\
  --authority-root ../org-authority --mode candidate > operating_plane_v2_candidate.json
code=$?
set -e
"""
    + OPERATING_PLANE_REPORT.format(mode="candidate")
    + """\
[[ $code -eq 5 ]] || exit 1
""",
    env=("REVISION",),
    no_bytecode=False,
)

# Admission is resolved independently of bundle.lock.json by the shared resolver: the
# verifier reads the tip of Quantum-L9/.github main from its own checkout and judges the
# binding's owner decision for each exact candidate digest. The owner admitted
# architecture intelligence on 2026-10-21, so the only passing outcome is
# ADMITTED_AND_CURRENT (exit 0); a fall back to BUNDLE_VERIFIED (exit 5), REJECTED,
# BLOCKED or STALE fails the leg, and the reason is reported, not hidden.
ARCHITECTURE_ADMITTED = Step(
    "Resolve admission against authority main (admitted mode)",
    """\
git -C ../org-main update-ref refs/remotes/origin/main HEAD
set +e
python skills/l9-global-architect/scripts/verify_architecture_intelligence.py \\
  --authority-root ../org-main > admission.json
code=$?
set -e
"""
    + ADMISSION_REPORT
    + """\
[[ $code -eq 0 ]] || exit 1
""",
    needs_main=True,
)

BINDING_ADMITTED = Step(
    "Resolve architect-mode domain admission against authority main (admitted mode)",
    """\
name="${BUNDLE#domain_}"; name="${name//_/-}"
binding="governance/projection-bindings/$name.yaml"
git -C ../org-main update-ref refs/remotes/origin/main HEAD
set +e
python skills/l9-global-architect/scripts/verify_architecture_intelligence.py \\
  --binding "$binding" \\
  --authority-root ../org-main > admission.json
code=$?
set -e
"""
    + ADMISSION_REPORT
    + """\
[[ $code -eq 0 ]] || exit 1
""",
    env=("BUNDLE",),
    needs_main=True,
)

PR_AUDIT_ADMITTED = Step(
    "Resolve pr-audit admission against authority main (admitted mode)",
    """\
git -C ../org-main update-ref refs/remotes/origin/main HEAD
set +e
python skills/l9-pr-audit/scripts/verify_canonical_authority.py \\
  --authority-root ../org-main > admission.json
code=$?
set -e
"""
    + ADMISSION_REPORT
    + """\
[[ $code -eq 0 ]] || exit 1
""",
    needs_main=True,
)

CODING_STATUS = Step(
    "Report the coding projection status against authority main",
    """\
# fetch-depth: 0 already fetched every ref seconds ago; a second fetch has no
# credential (persist-credentials: false) against the private repository.
git -C ../org-authority rev-parse --verify -q refs/remotes/origin/main >/dev/null
main="$(git -C ../org-authority rev-parse refs/remotes/origin/main)"
python ops/scripts/coding_projection_status.py \\
  --authority-root ../org-authority --expect-main "$main" \\
  --format line --fail-on BLOCKED,REJECTED | tee -a "$GITHUB_STEP_SUMMARY"
""",
)

OPERATING_PLANE_ADMITTED = Step(
    "Verify operating-plane v2 admission and currency independently",
    """\
git -C ../org-main update-ref refs/remotes/origin/main HEAD
set +e
python ops/scripts/operating_plane_v2_projection.py \\
  --authority-root ../org-main --mode admitted > operating_plane_v2_admitted.json
code=$?
set -e
"""
    + OPERATING_PLANE_REPORT.format(mode="admitted")
    + """\
[[ $code -eq 0 ]] || exit 1
""",
    needs_main=True,
)


def uses_binding_adapter(bundle: str) -> bool:
    return bundle.startswith("domain_") or bundle in BINDING_ADAPTER_BUNDLES


def plan(bundle: str) -> tuple[Step, ...]:
    """The steps the matrix ran for *bundle*, in its order."""
    if bundle == "architecture_intelligence":
        return (ARCHITECTURE_CANDIDATE, ARCHITECTURE_ADMITTED)
    if bundle == "pr_audit":
        return (PR_AUDIT_CANDIDATE, PR_AUDIT_ADMITTED)
    if bundle == "coding_agent_execution":
        return (CODING_VERIFY, CODING_STATUS)
    if bundle == "operating_plane_v2":
        return (OPERATING_PLANE_CANDIDATE, OPERATING_PLANE_ADMITTED)
    if uses_binding_adapter(bundle):
        return (BINDING_CANDIDATE, BINDING_ADMITTED)
    raise ValueError(f"no verification is defined for bundle {bundle!r}")


class LegFailed(Exception):
    """A leg stopped; the message names the step."""


@dataclass
class Result:
    bundle: str
    outcome: str  # "verified", "absent" or "FAILED"
    seconds: float
    detail: str = ""
    steps: list[str] = field(default_factory=list)


def read_lock(governance: Path, bundle: str) -> str | None:
    """The authority revision *bundle*'s lock names, or None when it has no lock."""
    lock = governance / "generated" / "governance" / bundle / "bundle.lock.json"
    if not lock.is_file():
        return None
    try:
        document = json.loads(lock.read_text(encoding="utf-8"))
        revision = document["authority"]["revision"]
        compiler = document["producer"]["revision"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise LegFailed(f"Resolve bundle authority revision ({lock.name}: {exc!r})") from exc
    for value in (revision, compiler):
        if not isinstance(value, str) or not SHA.match(value):
            raise LegFailed(
                "Resolve bundle authority revision "
                "(bundle.lock.json revisions must be full 40-hex SHAs)"
            )
    return str(revision)


def fresh_copy(source: Path, destination: Path, revision: str | None, step: str) -> None:
    """Replace *destination* with a copy of *source*, detached at *revision* if given."""
    try:
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(source, destination, symlinks=True)
        if revision is not None:
            subprocess.run(
                ["git", "-C", str(destination), "checkout", "--quiet", "--detach", revision],
                check=True,
            )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise LegFailed(f"{step} ({exc})") from exc


def run_leg(bundle: str, governance: Path, source: Path, summary: Path) -> Result:
    started = time.monotonic()
    workspace = governance.parent
    authority, main = workspace / "org-authority", workspace / "org-main"
    ran: list[str] = []

    def done(outcome: str, detail: str = "") -> Result:
        return Result(bundle, outcome, time.monotonic() - started, detail, ran)

    try:
        steps = plan(bundle)
        revision = read_lock(governance, bundle)
        if revision is None:
            print(f"no {bundle} bundle in this tree; nothing to verify", flush=True)
            return done("absent", "no bundle.lock.json in this tree")
        print(f"authority revision {revision}", flush=True)
        fresh_copy(
            source,
            authority,
            revision,
            "Checkout canonical Semantic Foundation at the bundle revision",
        )
        for step in steps:
            if step.needs_main:
                fresh_copy(
                    source, main, None, "Checkout Quantum-L9/.github main independently of the lock"
                )
            print(f"--- {step.name}", flush=True)
            env = dict(os.environ)
            env["GITHUB_STEP_SUMMARY"] = str(summary)
            values = {"REVISION": revision, "BUNDLE": bundle}
            env.update({name: values[name] for name in step.env})
            if step.no_bytecode:
                env.update(NO_BYTECODE)
            ran.append(step.name)
            code = subprocess.run([*SHELL, step.script], cwd=governance, env=env).returncode
            if code != 0:
                raise LegFailed(f"{step.name} (exit {code})")
        return done("verified")
    except (LegFailed, ValueError) as exc:
        return done("FAILED", str(exc))
    finally:
        for path in (authority, main):
            shutil.rmtree(path, ignore_errors=True)
        for name in LEG_OUTPUTS:
            (governance / name).unlink(missing_ok=True)


def table(results: list[Result]) -> str:
    lines = [
        "",
        "## L9 Projection Bundle Verify",
        "",
        "| Leg | Result | Seconds | Detail |",
        "|---|---|---|---|",
    ]
    for result in results:
        detail = result.detail.replace("|", "\\|")
        lines.append(f"| `{result.bundle}` | {result.outcome} | {result.seconds:.1f} | {detail} |")
    failed = [r.bundle for r in results if r.outcome == "FAILED"]
    names = ": " + ", ".join(failed) if failed else ""
    lines += ["", f"{len(results)} legs, {len(failed)} failed{names}.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--governance", type=Path, default=Path.cwd())
    parser.add_argument(
        "--authority-source",
        type=Path,
        default=None,
        help="full clone of Quantum-L9/.github at main (default: ../org-source)",
    )
    parser.add_argument("--bundle", action="append", choices=BUNDLES, help="run only these legs")
    args = parser.parse_args(argv)
    governance = args.governance.resolve()
    source = (args.authority_source or governance.parent / "org-source").resolve()
    for path in (governance / "generated" / "governance", source / ".git"):
        if not path.is_dir():
            print(f"::error title=Bundle Verify::{path} is not a directory")
            return 2

    given = os.environ.get("GITHUB_STEP_SUMMARY")
    summary = Path(given) if given else Path(tempfile.mkstemp(suffix="-summary.md")[1])
    results: list[Result] = []
    for bundle in args.bundle or BUNDLES:
        with summary.open("a", encoding="utf-8") as handle:
            handle.write(f"\n### `{bundle}`\n\n")
        print(f"::group::{bundle}", flush=True)
        result = run_leg(bundle, governance, source, summary)
        print(f"{bundle}: {result.outcome} in {result.seconds:.1f}s {result.detail}", flush=True)
        print("::endgroup::", flush=True)
        results.append(result)

    report = table(results)
    with summary.open("a", encoding="utf-8") as handle:
        handle.write(report)
    print(report, flush=True)
    failed = [r for r in results if r.outcome == "FAILED"]
    for result in failed:
        print(
            f"::error title=Bundle Verify: {result.bundle}::leg {result.bundle} failed at "
            f"step: {result.detail}",
            flush=True,
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

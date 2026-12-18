"""Which beyond-CI probes are NOT_APPLICABLE from collected facts alone.

A lane need not write a probe that the census already shows cannot apply: a docs-only PR has
no ingress to trace, a PR with no failing check has no CI causality to classify, a PR with
no stack or overlap edge has no merged tree to build. ``derived_probes`` returns those
probes with the fact that rules each out; the assembler records them NOT_APPLICABLE when the
lane omits them, and records any other omitted probe NOT_DONE.

Only facts the collector and the census record are used: the changed files' classifications
(``build_change_ledger.classify_artifact``), the head's failing checks, and the frozen set's
stack and overlap edges. A probe the facts do not rule out stays the lane's to run.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

PROBES = (
    "adversarial_input",
    "base_discrimination",
    "merged_tree",
    "ci_causality",
    "ingress_reachability",
    "law_conformance",
)

# Changed-file classes under which a probe cannot apply (semantic-lane.md § The five probes).
# A workflow reads event payloads, so it can add an external-input path; a dependency manifest
# changes production behavior, so its tests still need base discrimination.
NOT_APPLICABLE_CLASSES = {
    "adversarial_input": frozenset({"DOCUMENTATION", "TEST", "DEPENDENCY_MANIFEST"}),
    "base_discrimination": frozenset({"DOCUMENTATION", "TEST", "WORKFLOW"}),
    "ingress_reachability": frozenset({"DOCUMENTATION", "TEST", "WORKFLOW", "DEPENDENCY_MANIFEST"}),
}


# law_conformance has no class that rules it out: workflow and docs PRs change policy, so they
# need it most. It is derived NOT_APPLICABLE only when the run has a law manifest
# (law-seeds.json, from prepare --law-file) and the census seeded nothing for the PR; with no
# manifest it stays the lane's, and an omitted one is NOT_DONE.

# A class-based NOT_APPLICABLE the facts do not derive is the lane's judgment; its evidence
# must at least be a sentence, not a bare "n/a" (dogfood finding F-2206-8).
MIN_NA_REASON_WORDS = 3


def related_prs(pr: int, frozen: dict[str, Any]) -> list[int]:
    """Every PR, audited or external, that ``pr`` stacks on, is stacked under, or overlaps."""
    rows = {p["pr"]: p for p in frozen["prs"]}
    me = rows[pr]
    related = {me.get("stacked_on"), me.get("stacked_on_external")}
    related |= set(me.get("overlaps_with") or [])
    related |= set(me.get("stacked_under_external") or [])
    related |= {n for n, p in rows.items() if p.get("stacked_on") == pr}
    related.discard(None)
    related.discard(pr)
    return sorted(related)


def derived_probes(
    pr: int,
    frozen: dict[str, Any],
    snapshot: dict[str, Any],
    ledger: dict[str, Any],
    law: dict[str, Any] | None = None,
) -> dict[str, str]:
    """probe -> why it is NOT_APPLICABLE, for the probes the facts rule out."""
    out: dict[str, str] = {}
    if not related_prs(pr, frozen):
        out["merged_tree"] = "the frozen set records no stack or overlap edge for this PR"
    ci_seeds = [s for s in ledger.get("closure_seeds", []) if s["closure_kind"] == "CI_CAUSALITY"]
    if not snapshot.get("ci_failures") and not ci_seeds:
        out["ci_causality"] = "no check is failing on the head"
    classes = {a["classification"] for a in ledger.get("artifact_inventory", [])}
    if classes:
        for probe, allowed in NOT_APPLICABLE_CLASSES.items():
            if classes <= allowed:
                out[probe] = "every changed file is " + " or ".join(
                    sorted(c.lower().replace("_", " ") for c in classes)
                )
    if law is not None and not (law["prs"].get(str(pr)) or {}).get("seeds"):
        out["law_conformance"] = (
            f"no normative line in the {len(law['law_files'])} law files names this diff"
        )
    return {k: out[k] for k in PROBES if k in out}


def contradictions(
    pr: int,
    probes: dict[str, Any],
    frozen: dict[str, Any],
    snapshot: dict[str, Any],
    ledger: dict[str, Any] | None = None,
    law: dict[str, Any] | None = None,
) -> list[str]:
    """A lane's NOT_APPLICABLE that the facts refute.

    The same facts ``derived_probes`` reads decide it: a stack or overlap edge refutes
    merged_tree, and a failing check or a CI-causality seed refutes ci_causality: those facts
    prove the probe applies. Changed-file classes never refute a lane: they can show that a
    probe cannot apply (a docs-only PR) but not that it does, since a source file can be dead
    code and a script can read no input. A class-based NOT_APPLICABLE stays the lane's
    judgment, carried with its stated evidence; that evidence must be a reason, so one the facts
    do not derive is refused when it is shorter than three words ("n/a", "not applicable").
    """
    errors = []

    def lane_na(probe: str) -> bool:
        return (probes.get(probe) or {}).get("status") == "NOT_APPLICABLE"

    related = related_prs(pr, frozen)
    if related and lane_na("merged_tree"):
        errors.append(
            f"PR #{pr} merged_tree probe cannot be NOT_APPLICABLE: it is stacked on or overlaps {related}"
        )
    failing = snapshot.get("ci_failures") or []
    seeds = [
        s for s in (ledger or {}).get("closure_seeds", []) if s["closure_kind"] == "CI_CAUSALITY"
    ]
    if (failing or seeds) and lane_na("ci_causality"):
        errors.append(
            f"PR #{pr} ci_causality probe cannot be NOT_APPLICABLE: {len(failing)} checks fail "
            f"on the head and {len(seeds)} CI-causality rows were seeded"
        )
    seeded = (law["prs"].get(str(pr)) or {}).get("seeds") if law is not None else None
    if seeded and lane_na("law_conformance"):
        errors.append(
            f"PR #{pr} law_conformance probe cannot be NOT_APPLICABLE: the census seeded "
            f"{len(seeded)} law lines for it; rule each in law_rulings"
        )
    derived = derived_probes(pr, frozen, snapshot, ledger, law) if ledger is not None else {}
    for probe in NOT_APPLICABLE_CLASSES:
        if lane_na(probe) and probe not in derived:
            reason = str((probes.get(probe) or {}).get("evidence") or "")
            if len(reason.split()) < MIN_NA_REASON_WORDS:
                errors.append(
                    f"PR #{pr} {probe} probe is NOT_APPLICABLE on a PR whose changed-file "
                    f"classes do not rule it out, with no reason ({reason!r}): name why it "
                    "cannot apply"
                )
    return errors


def complete(probes: dict[str, Any], derived: dict[str, str]) -> dict[str, Any]:
    """The lane's probes with each omitted one filled: derived NOT_APPLICABLE, else NOT_DONE."""
    out = {}
    for k in PROBES:
        if k in probes:
            out[k] = probes[k]
        elif k in derived:
            out[k] = {"status": "NOT_APPLICABLE", "evidence": f"derived: {derived[k]}"}
        else:
            out[k] = {
                "status": "NOT_DONE",
                "evidence": "the lane did not record it and the census does not rule it out",
            }
    return out


def plan(
    frozen: dict[str, Any],
    snaps: dict[int, Any],
    ledgers: dict[int, Any],
    law: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """derived-probes.json: per PR, the probes a lane may omit and why."""
    by_pr: dict[str, dict[str, str]] = defaultdict(dict)
    for p in frozen["prs"]:
        n = p["pr"]
        by_pr[str(n)] = derived_probes(n, frozen, snaps[n], ledgers[n], law)
    return {"schema": "l9.pr-audit.derived-probes/v1", "prs": dict(by_pr)}

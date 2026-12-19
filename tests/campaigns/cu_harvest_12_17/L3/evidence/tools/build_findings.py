# ruff: noqa: E501
# Long lines here are evidence and reason strings copied into ledger rows verbatim; same
# rationale as the per-file E501 ignores in pyproject.toml for skill evidence scripts.
"""CU-HARVEST-12-17 L3: join the committed evidence into findings.jsonl.

  build_findings.py <L3 dir> <EIE clone> <CEG clone> <l9-ci-core clone>

Reads only files under <L3 dir>/evidence plus the clones' staged / dormant
lists and cited files, and writes <L3 dir>/findings.jsonl. Each clone must be a
git checkout, and every file a row cites from one must exist in it: a missing
clone or cited file exits non-zero instead of silently dropping the evidence. Every row carries exactly one
category (or UNKNOWN with a reason) and exactly one disposition.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CAMPAIGN = "CU-HARVEST-12-17"
LANE = "L3"

# CU4 routing: peer-owned area -> CTO NOTICE to that peer; unowned repo -> one issue
# per upstream cause; no access -> Founder BLOCKERS; strategic -> Founder.
# Ownership below is L3's reading of the brief's peer list (CTO to confirm).
CI_CONSTELLATION = "CI Constellation integration (owned by this campaign's CTO per CU5)"
META_TOPOLOGY = "Meta-Topology Loop (peer campaign)"
CTO_12_16 = "CTO 12-16 cg-drain-12-16 (peer campaign)"
OWNER = {
    "l9-ci-core": CI_CONSTELLATION,
    "l9-ci-sdk": CI_CONSTELLATION,
    "l9-ci-debt-resolver": CI_CONSTELLATION,
    "l9-ci-debt-intelligence": CI_CONSTELLATION,
    "l9-ci-debt-lsp": CI_CONSTELLATION,
    "l9-assurance": CI_CONSTELLATION,
    "l9-harness": CI_CONSTELLATION,
    "l9-conformance": CI_CONSTELLATION,
    "l9-pr-repair": CI_CONSTELLATION,
    "l9-meta-injector": META_TOPOLOGY,
    "l9-constellation-topology": META_TOPOLOGY,
    "cursor-governance": CTO_12_16,
}

# Campaign exclusions: capabilities wholly inside an excluded topic are PARKED, never analysed as work.
EXCLUDED = {
    ("Quantum-L9/l9-ci-debt-intelligence", "defense-pack"): "defense-pack publication",
    ("Quantum-L9/l9-ci-debt-lsp", "effectiveness"): "LSP effectiveness feedback",
    ("Quantum-L9/l9-pr-repair", "router-shim"): "Resolver<->PR Repair live delegation",
    ("Quantum-L9/l9-meta-injector", "publish-packets"): "packet feed and release qualification",
    (
        "Quantum-L9/l9-constellation-topology",
        "accept-fed-packets",
    ): "packet feed and release qualification",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# CTO DIRECTIVE CU-D2 (Founder ruling DR18): pin updating is fully automatic and Meta-Topology
# Loop is the single owner of every pin-automation gap. Binding drift is observe-only; no pin
# bump or binding edit is proposed and no pin is described as needing manual work.
# Notice CU-N-L3 (CTO ANSWER CU-A19): the capabilities it carried and the category each
# had when it was sent.
NOTICED_CU_N_L3 = {
    "cli:l9-constellation-topology:l9-topology": "operational_underutilized",
    "npm-bin:l9-meta-injector:l9-meta-injector": "connected_unexecuted",
    "action:l9-meta-injector:action.yml": "exposed_unconsumed",
    "cli:l9-constellation-topology:l9-gate": "exposed_unconsumed",
    "release:l9-meta-injector": "exposed_unconsumed",
    "workflow_call:l9-constellation-topology:.github/workflows/compile.yml": "exposed_unconsumed",
}
PIN_ROUTE = {
    "to": "cg-drain-12-16 (relay to Meta-Topology Loop)",
    "via": "cto_notice",
    "ref": "proposed",
}
PIN_MECHANISM = "automatic pin updating (DR18); pin-automation gaps are owned by Meta-Topology Loop (CU-D2); observed only"


def route(repo: str, cause: str) -> dict:
    name = repo.split("/")[-1]
    owner = OWNER.get(name.lower())
    if owner == META_TOPOLOGY:
        # CU4 / CTO REMEDIATE CU-R4: a peer-owned area is a direct CTO NOTICE to that peer;
        # the CTO sent it; CU-N-L3 is its send-record id (CTO ANSWER CU-A19).
        return {
            "to": "Meta-Topology Loop",
            "via": "cto_notice",
            "ref": "CU-N-L3",
            "cause": cause,
        }
    if owner:
        return {"to": owner, "via": "CTO NOTICE", "ref": "proposed", "cause": cause}
    return {"to": repo, "via": "issue (one per upstream cause)", "ref": "proposed", "cause": cause}


def main() -> int:
    if len(sys.argv) != 5:
        raise SystemExit(
            "usage: build_findings.py <L3 dir> <EIE clone> <CEG clone> <l9-ci-core clone>"
        )
    l3, eie, ceg, core = (Path(p) for p in sys.argv[1:5])
    bind_clones(
        {"Enrichment.Inference.Engine": eie, "Cognitive.Engine.Graphs": ceg, "l9-ci-core": core}
    )
    ev = l3 / "evidence"
    inv = json.loads((ev / "inventory.json").read_text())
    cons = json.loads((ev / "consumption.json").read_text())
    ev_sha = {p.name: sha(p) for p in [ev / "inventory.json", ev / "consumption.json"]}
    rows: list[dict] = []
    seq = [0]

    def add(row: dict) -> None:
        seq[0] += 1
        row = {"id": f"{CAMPAIGN}-{LANE}-{seq[0]:03d}", "campaign": CAMPAIGN, "lane": LANE, **row}
        assert sum(k in row["disposition"] for k in ("ROUTED", "MEASURED", "PARKED")) == 1, row
        rows.append(row)

    # ---- releases / tags ------------------------------------------------------
    releases: dict[str, dict] = {}
    for p in sorted((ev / "releases").glob("*.json")):
        rel = json.loads(p.read_text())
        releases[p.stem.lower()] = {
            "source": f"evidence/releases/{p.name}",
            "count": len(rel),
            "latest": rel[0]["tag"] if rel else None,
            "latest_assets": rel[0]["assets"] if rel else None,
        }
    for p in sorted((ev / "tags").glob("*.txt")):
        tags = [t for t in p.read_text().split() if t]
        releases.setdefault(
            p.stem.lower(),
            {
                "source": f"evidence/tags/{p.name}",
                "count": len(tags),
                "latest": tags[-1] if tags else None,
                "latest_assets": "UNKNOWN (access: read-only by Founder decision CU7; tags read over git)",
            },
        )

    # ---- bindings: which consumers declare a binding on which producer ---------
    bound: dict[str, list[dict]] = defaultdict(list)
    drift_rows = []
    for p in sorted((ev / "bindings").glob("*.json")):
        try:
            plan = json.loads(p.read_text())
        except ValueError:
            continue  # "none declared" plain-text answer
        for b in plan:
            item = {
                "consumer": f"Quantum-L9/{p.stem}",
                "id": b["id"],
                "class": b["class"],
                "state": b["state"],
                "current": b.get("current"),
                "target": b.get("target"),
                "detail": b.get("detail"),
                "evidence": f"evidence/bindings/{p.name}",
            }
            bound[b["producer"].lower()].append(item)
            drift_rows.append((b["producer"], item))

    # ---- consumption index ----------------------------------------------------
    recs = cons["records"]

    def consumers_of(producer: str, path_pred) -> list[dict]:
        out = []
        for r in recs:
            if r["consumed"]["repository"].lower() != producer.lower():
                continue
            if r["consumer"]["repository"].lower() == producer.lower():
                continue  # self-use is not consumption
            if not path_pred(r):
                continue
            out.append(r)
        return out

    def classify(cap: dict, found: list[dict], extra_eligible: list[dict] | None = None) -> dict:
        by: dict[str, set] = defaultdict(set)
        for r in found:
            by[r["consumer"]["repository"]].add(r["class"])
        state = {}
        for consumer, classes in by.items():
            state[consumer] = (
                "EXECUTED"
                if "EXECUTED" in classes
                else "UNKNOWN"
                if "UNKNOWN" in classes
                else "DISPATCHED"
                if "DISPATCHED" in classes
                else "CHECKOUT_ONLY"
                if "CHECKOUT_ONLY" in classes
                else "DECLARED_ONLY"
            )
        extra_causes = {}
        for e in extra_eligible or []:
            state.setdefault(e["consumer"], e.get("state", "NOT_ADOPTED"))
            if e.get("cause"):
                extra_causes[e["consumer"]] = e["cause"]
        executed = sorted(c for c, s in state.items() if s == "EXECUTED")
        determinate_gap = sorted(
            c for c, s in state.items() if s in {"DECLARED_ONLY", "CHECKOUT_ONLY", "NOT_ADOPTED"}
        )
        unknown = sorted(c for c, s in state.items() if s in {"UNKNOWN", "DISPATCHED"})

        def cause(consumer: str) -> str:
            # Name the real reason a consumer's execution is UNKNOWN, from the census basis.
            text = " ".join(
                b
                for r in found
                if r["consumer"]["repository"] == consumer
                and r["class"] in {"UNKNOWN", "DISPATCHED"}
                for b in r.get("basis", [])
            )
            if consumer in extra_causes and not text:
                return f"{consumer} ({extra_causes[consumer]})"
            if "job-scope join unresolved" in text:
                return f"{consumer} (job-scope join unresolved: its run exists but no API job matched the job)"
            if "run evidence unavailable" in text or "REST GET refused" in text:
                return f"{consumer} (access: read-only by Founder decision CU7)"
            if "indirect:" in text:
                return f"{consumer} (indirect: the CLI path is an argument to another program; execution not establishable)"
            if "step-scope join unresolved" in text:
                return f"{consumer} (step-scope join unresolved: the job ran but no API step matched the step)"
            if "conclusion=null" in text:
                return f"{consumer} (step outcome not final at T0)"
            if "DISPATCHED" == state.get(consumer):
                return f"{consumer} (dispatched; downstream run UNKNOWN)"
            return f"{consumer} (classifier UNKNOWN: conflicting or unattested revision, see consumption.json)"

        unknown_causes = ", ".join(cause(c) for c in unknown)
        out = {
            "consumers": state,
            "executed_by": executed,
            "k": len(executed),
            "eligible": sorted(state),
            "unobservable": unknown,
        }
        if not state:
            out.update(
                category="exposed_unconsumed",
                reason="no consumer among the 19 scanned repositories' workflow sources or binding plans names it",
            )
        elif executed and determinate_gap:
            out.update(
                category="operational_underutilized",
                reason=f"EXECUTED by {len(executed)} consumer(s); {len(determinate_gap)} eligible consumer(s) declare or are bound to it without executing it: {', '.join(determinate_gap)}",
            )
        elif executed and not determinate_gap and not unknown:
            out.update(
                category="UNKNOWN",
                reason="no utilization gap: EXECUTED by every eligible consumer observed; fits none of the four gap categories, recorded UNKNOWN per CTO DIRECTIVE CU-D4 item 2",
            )
        elif executed:
            out.update(
                category="UNKNOWN",
                reason=f"EXECUTED by {len(executed)}; remaining eligible consumers' execution is UNKNOWN: {unknown_causes}",
            )
        elif determinate_gap and not unknown:
            out.update(
                category="connected_unexecuted",
                reason=f"declared by {', '.join(determinate_gap)}; no window run executed it (DECLARED_ONLY or CHECKOUT_ONLY)",
            )
        else:
            out.update(
                category="UNKNOWN",
                reason=f"declared by {', '.join(sorted(state))}; execution UNKNOWN for {unknown_causes}",
            )
        return out

    def topo() -> dict:
        return {
            "status": "UNKNOWN",
            "reason": "no compiled l9.topology bundle exists on any main branch, release or unexpired main artifact (evidence/topology.json); compiling one is a lane non-goal",
        }

    def self_used(producer: str, path_pred) -> bool:
        return any(
            r["consumed"]["repository"].lower() == producer.lower()
            and r["consumer"]["repository"].lower() == producer.lower()
            and path_pred(r)
            for r in recs
        )

    executed_consumers: dict[str, set] = defaultdict(set)

    def disposition(
        repo: str, cat: str, cap_id: str, cls: dict, excluded: str | None, internal: bool = False
    ) -> dict:
        if excluded:
            return {"PARKED": {"reason": f"campaign exclusion: {excluded}"}}
        if cat == "exposed_unconsumed":
            if internal:
                return {
                    "MEASURED": {
                        "basis": "exposed_unconsumed: used only by its producer's own workflows; no external consumer observed"
                    }
                }
            return {
                "ROUTED": route(
                    repo,
                    f"{repo}: exposed capabilities with no observed external consumer (all L3 rows with this cause)",
                )
            }
        if cat in {"operational_underutilized", "connected_unexecuted"}:
            targets = [
                c
                for c, s in cls["consumers"].items()
                if s in {"DECLARED_ONLY", "CHECKOUT_ONLY", "NOT_ADOPTED"}
            ]
            # The capability's own area decides the route: a peer-owned producer is a CTO
            # NOTICE to that peer (CU4); only an unowned producer routes to its one consumer.
            owned = OWNER.get(repo.split("/")[-1].lower())
            to = repo if owned or len(targets) != 1 else targets[0]
            return {"ROUTED": route(to, f"{cap_id}: {cls['reason']}")}
        return {
            "MEASURED": {"basis": cls["reason"] if cat == "UNKNOWN" else f"{cat}: {cls['reason']}"}
        }

    # ---- capabilities from the inventory --------------------------------------
    ceg_extra = [
        {
            "consumer": "Quantum-L9/Cognitive.Engine.Graphs",
            "evidence": "Cognitive.Engine.Graphs .claude/rules/system-state.md:54,57 and docs/CI_CONSTELLATION_BOUNDARY.md:84-127 (not adopted; adoption = explicit human decision, layer above audit.yml)",
        }
    ]
    # Core runs the SDK's CLI through its own provision-sdk / invoke-sdk actions as
    # "${L9_CI}", which no command-word scan sees; its declared need is the CLI-path
    # contract in .l9/sdk-compatibility.yaml. Core's runs are unreadable (CU7), so it is an
    # eligible consumer whose execution is UNKNOWN, never a missing one.
    sdk_extra = [
        {
            "consumer": "Quantum-L9/l9-ci-core",
            "state": "UNKNOWN",
            "cause": "access: read-only by Founder decision CU7; declared via .l9/sdk-compatibility.yaml required_cli_paths",
            "evidence": f"l9-ci-core@{CORE_HEAD} .l9/sdk-compatibility.yaml",
        }
    ]
    for rec in inv:
        repo = rec["repo"]
        rel = releases.get(repo.split("/")[1].lower())
        base = {"repo": repo, "producer_head": rec["head"], "release": rel}
        caps = []
        for s in rec["python_scripts"]:
            if "script" not in s:
                continue
            caps.append(
                (
                    "cli",
                    s["script"],
                    {
                        "target": s["target"],
                        "subcommands": s["subcommands"],
                        "package": s["package"],
                        "version": s["version"],
                        "source": f"{s['file']} [project.scripts]",
                    },
                    lambda r, n=s["script"]: r["consumed"].get("path") == f"cli:{n}",
                )
            )
        for n in rec["npm"]:
            for b in n["bin"] or {}:
                caps.append(
                    (
                        "npm-bin",
                        b,
                        {
                            "package": n["package"],
                            "version": n["version"],
                            "source": f"{n['file']} bin",
                        },
                        lambda r, n=b: r["consumed"].get("path") == f"cli:{n}",
                    )
                )
            if n["exports"]:
                caps.append(
                    (
                        "npm-exports",
                        n["package"],
                        {
                            "exports": n["exports"],
                            "version": n["version"],
                            "source": f"{n['file']} exports",
                        },
                        lambda r: False,
                    )
                )
        for w in rec["workflow_call"]:
            caps.append(
                (
                    "workflow_call",
                    w["file"],
                    {"name": w["name"], "inputs": w["inputs"], "source": w["file"]},
                    lambda r, f=w["file"]: r["consumed"].get("path") == f"/{f}",
                )
            )
        for a in rec["actions"]:
            d = str(Path(a["file"]).parent)
            caps.append(
                (
                    "action",
                    a["file"],
                    {"name": a["name"], "using": a["using"], "source": a["file"]},
                    lambda r, d=d: (
                        (r["consumed"].get("path") or "") == ("" if d == "." else f"/{d}")
                        and r["method"] == "l3-uses-join"
                    ),
                )
            )
        for kind, name, meta, pred in caps:
            cap_id = f"{kind}:{repo.split('/')[1]}:{name}"
            found = consumers_of(repo, pred)
            extra = (
                ceg_extra
                if repo in {"Quantum-L9/l9-harness", "Quantum-L9/l9-assurance"} and kind == "cli"
                else sdk_extra
                if repo == "Quantum-L9/l9-ci-sdk" and kind == "cli" and name == "l9-ci"
                else None
            )
            if kind == "npm-exports":
                found = []
            if repo == "Quantum-L9/l9-ci-core" and name == ".github/workflows/org-ci.yml":
                # Runs on every repository through the organization ruleset (required workflow),
                # never through a consumer `uses:`. Its execution evidence is the Core analyze
                # receipt each pull-request run uploads (evidence/calibration/*.receipts.jsonl).
                for rp in sorted((ev / "calibration").glob("*.receipts.jsonl")):
                    lines = [json.loads(x) for x in rp.read_text().splitlines() if x]
                    inwin = [
                        x
                        for x in lines
                        if "2026-12-03" <= x["created_at"] <= "2026-12-17T00:45:26Z"
                    ]
                    found.append(
                        {
                            "method": "l3-receipt-join",
                            "consumer": {
                                "repository": f"Quantum-L9/{rp.name.split('.receipts')[0]}"
                            },
                            "consumed": {"repository": repo, "path": f"/{name}"},
                            "class": "EXECUTED" if inwin else "DECLARED_ONLY",
                            "basis": [
                                f"{len(inwin)} l9-core-analyze-receipt artifacts created in the window ({rp.name})"
                            ],
                        }
                    )
                meta["mechanism_note"] = (
                    "organization ruleset required workflow; receipts observed only for the 5 attached consumers, the rest UNKNOWN"
                )
            cls = classify(meta, found, extra)
            if kind == "npm-exports":
                cls.update(
                    category="UNKNOWN",
                    reason="library exports: consumption is an import or a package dependency, which the workflow-run census does not observe",
                )
            excluded = next((v for (r, k), v in EXCLUDED.items() if r == repo and k in name), None)
            internal = self_used(repo, pred)
            executed_consumers[repo.lower()].update(cls["executed_by"])
            source_bound = True  # every capability row is judged from the Meta-source-bound census (consumption.json)
            add(
                {
                    **base,
                    "capability": cap_id,
                    "kind": kind,
                    "detail": meta,
                    "category": cls["category"],
                    "unknown_reason": cls["reason"] if cls["category"] == "UNKNOWN" else None,
                    "reason": cls["reason"],
                    "consumers": cls["consumers"],
                    "executed_by": cls["executed_by"],
                    "k": cls["k"],
                    "eligible": cls["eligible"],
                    "adoption_mechanism": {
                        "cli": f"invoke `{name}` from a workflow step after installing {meta.get('package') or repo} {rel['latest'] if rel else ''}".strip(),
                        "npm-bin": f"invoke `{name}` (npm package {meta.get('package')})",
                        "npm-exports": f"depend on npm package {meta.get('package', name)}",
                        "workflow_call": f"jobs.<id>.uses: {repo}/{name}@<qualified sha> (workflow_call)",
                        "action": f"steps[].uses: {repo}/{str(Path(name).parent).lstrip('./') or ''}@<qualified sha>".replace(
                            "/@", "@"
                        ),
                    }[kind],
                    "owner": OWNER.get(repo.split("/")[1].lower(), repo),
                    "topology_impact": topo(),
                    "source_bound": source_bound,
                    "shadow": False,
                    "evidence": [f"evidence/inventory.json#{repo}", "evidence/consumption.json"]
                    + ([e["evidence"] for e in extra] if extra else []),
                    "evidence_sha256": ev_sha,
                    "self_used": internal,
                    "disposition": disposition(
                        repo, cls["category"], cap_id, cls, excluded, internal
                    ),
                }
            )

    # ---- release channels (bindings) -------------------------------------------
    for name, rel in sorted(releases.items()):
        repo = next(
            (r["repo"] for r in inv if r["repo"].split("/")[1].lower() == name),
            f"Quantum-L9/{name}",
        )
        b = bound.get(repo.lower(), [])
        states = sorted({x["state"] for x in b})
        ex = sorted(executed_consumers.get(repo.lower(), set()))
        if not rel["count"]:
            cat, reason = (
                "implemented_unreachable",
                "no release or tag: nothing a consumer can bind to",
            )
        elif not b and not ex:
            # Source checkouts of the producer at a pinned revision are named, not counted:
            # they consume source, not a release.
            checkouts = sorted(
                {
                    f"{r['consumer']['repository']} ({r['class']})"
                    for r in recs
                    if r["method"] == "meta-classifier"
                    and r["consumed"]["repository"].lower() == repo.lower()
                    and r["consumer"]["repository"].lower() != repo.lower()
                }
            )
            cat, reason = (
                "exposed_unconsumed",
                f"{rel['count']} release(s)/tag(s), latest {rel['latest']}; no consumer's binding plan names this producer and no capability of it is EXECUTED by another repository"
                + (
                    f"; its source is checked out at a pinned revision by {', '.join(checkouts)}, which is not release consumption"
                    if checkouts
                    else ""
                ),
            )
        elif not b:
            cat, reason = (
                "UNKNOWN",
                f"no declared binding, but EXECUTED by {', '.join(ex)} through a pinned invocation; release consumption beyond that is unobservable",
            )
        elif set(states) <= {"blocked"}:
            cat, reason = (
                "UNKNOWN",
                f"bound by {', '.join(sorted({x['consumer'] for x in b}))} but every plan is blocked (producer release unreadable; access: read-only by Founder decision CU7, or readiness unverifiable)",
            )
        else:
            cat, reason = (
                "UNKNOWN",
                f"bound by {len({x['consumer'] for x in b})} consumer(s) ({', '.join(states)}); a binding is a declaration, its execution is in the capability rows",
            )
        add(
            {
                "repo": repo,
                "capability": f"release:{name}",
                "kind": "release",
                "detail": rel,
                "category": cat,
                "unknown_reason": reason if cat == "UNKNOWN" else None,
                "reason": reason,
                "consumers": {x["consumer"]: x["state"] for x in b},
                "executed_by": [],
                "k": 0,
                "eligible": sorted({x["consumer"] for x in b}),
                "adoption_mechanism": PIN_MECHANISM,
                "owner": OWNER.get(name, repo),
                "topology_impact": topo(),
                "source_bound": True,  # the "no EXECUTED consumer" test reads the Meta-source-bound census
                "shadow": False,
                "evidence": [rel["source"], "evidence/consumption.json"]
                + sorted({x["evidence"] for x in b}),
                "evidence_sha256": {},
                "disposition": {
                    "ROUTED": route(
                        repo,
                        f"{repo}: exposed capabilities with no observed external consumer (all L3 rows with this cause)",
                    )
                }
                if cat == "exposed_unconsumed"
                else {"MEASURED": {"basis": reason}},
            }
        )

    # ---- binding drift ---------------------------------------------------------
    for producer, item in drift_rows:
        if item["state"] not in {"drifted", "blocked"}:
            continue
        if item["state"] == "drifted":
            add(
                {
                    "repo": item["consumer"],
                    "capability": f"binding:{item['consumer'].split('/')[1]}:{item['id']}",
                    "kind": "binding-drift",
                    "detail": item,
                    "category": "UNKNOWN",
                    "reason": f"behind a qualified producer: {item['detail']}",
                    "consumers": {item["consumer"]: "DRIFTED"},
                    "executed_by": [],
                    "k": 0,
                    "eligible": [item["consumer"]],
                    "adoption_mechanism": PIN_MECHANISM,
                    "owner": OWNER.get(item["consumer"].split("/")[1].lower(), item["consumer"]),
                    "topology_impact": topo(),
                    "source_bound": False,
                    "shadow": False,
                    "unknown_reason": "binding drift observed (pin behind the qualified producer); no EXECUTED consumer is observable for this repository, so it is not operational_underutilized (spec TASK 6 needs k>=1); access: read-only by Founder decision CU7",
                    "evidence": [item["evidence"]],
                    "evidence_sha256": {},
                    "disposition": {
                        "ROUTED": dict(
                            PIN_ROUTE,
                            cause=f"pin automation: binding {item['id']} observed drifted",
                        )
                    },
                }
            )
        elif not re.search(r"HTTP 403|loopback", item["detail"] or ""):
            add(
                {
                    "repo": item["consumer"],
                    "capability": f"binding:{item['consumer'].split('/')[1]}:{item['id']}",
                    "kind": "binding-blocked",
                    "detail": item,
                    "category": "connected_unexecuted",
                    "reason": f"declared binding cannot converge: {item['detail']}",
                    "consumers": {item["consumer"]: "BLOCKED"},
                    "executed_by": [],
                    "k": 0,
                    "eligible": [item["consumer"]],
                    "adoption_mechanism": PIN_MECHANISM,
                    "owner": OWNER.get(item["consumer"].split("/")[1].lower(), item["consumer"]),
                    "topology_impact": topo(),
                    "source_bound": False,
                    "shadow": False,
                    "unknown_reason": None,
                    "evidence": [item["evidence"]],
                    "evidence_sha256": {},
                    "disposition": {
                        "ROUTED": dict(
                            PIN_ROUTE,
                            cause=f"pin automation: binding {item['id']} observed blocked",
                        )
                    },
                }
            )
        else:
            add(
                {
                    "repo": item["consumer"],
                    "capability": f"binding:{item['consumer'].split('/')[1]}:{item['id']}",
                    "kind": "binding-blocked",
                    "detail": item,
                    "category": "UNKNOWN",
                    "unknown_reason": (
                        "access: read-only by Founder decision CU7; "
                        if "HTTP 403" in (item["detail"] or "")
                        else ""
                    )
                    + f"binding plan blocked: {item['detail']}",
                    "reason": item["detail"],
                    "consumers": {item["consumer"]: "BLOCKED"},
                    "executed_by": [],
                    "k": 0,
                    "eligible": [item["consumer"]],
                    "adoption_mechanism": "n/a",
                    "owner": OWNER.get(item["consumer"].split("/")[1].lower(), item["consumer"]),
                    "topology_impact": topo(),
                    "source_bound": False,
                    "shadow": False,
                    "evidence": [item["evidence"]],
                    "evidence_sha256": {},
                    "disposition": {
                        "MEASURED": {"basis": "plan blocked in this session; recorded, not guessed"}
                    },
                }
            )

    # ---- staged / dormant lists -----------------------------------------------
    test = eie / "tests" / "compliance" / "test_module_reachability.py"
    tree = ast.parse(test.read_text())
    staged = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "STAGED_ARTIFACTS"
    )
    for mod, why in sorted(staged.items()):
        add(
            {
                "repo": "Quantum-L9/Enrichment.Inference.Engine",
                "capability": f"staged:{mod}",
                "kind": "staged-module",
                "detail": {
                    "reason": why,
                    "source": "tests/compliance/test_module_reachability.py STAGED_ARTIFACTS",
                },
                "category": "implemented_unreachable",
                "unknown_reason": None,
                "reason": "declared STAGED: exists, deliberately not wired",
                "consumers": {},
                "executed_by": [],
                "k": 0,
                "eligible": [],
                "adoption_mechanism": "wire per the staged entry's own tracking reference",
                "owner": "Quantum-L9/Enrichment.Inference.Engine",
                "topology_impact": topo(),
                "source_bound": False,
                "shadow": False,
                "evidence": [
                    f"Enrichment.Inference.Engine@{EIE_HEAD} tests/compliance/test_module_reachability.py"
                ],
                "evidence_sha256": {"test_module_reachability.py": sha(test)},
                "disposition": {
                    "MEASURED": {
                        "basis": "owner already tracks it with a reason and reference; no new route"
                    }
                },
            }
        )
    md = ceg / ".claude" / "rules" / "system-state.md"
    lines = md.read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("## Dormant Subsystems"))
    for i in range(start + 3, len(lines)):
        if not lines[i].startswith("|"):
            break
        cells = [c.strip() for c in lines[i].strip("|").split("|")]
        system = cells[0].strip("`* ")
        parked = "PARKED" in cells[1]
        add(
            {
                "repo": "Quantum-L9/Cognitive.Engine.Graphs",
                "capability": f"dormant:{system}",
                "kind": "dormant-subsystem",
                "detail": {
                    "blocker": cells[1][:400],
                    "activation": cells[2][:400],
                    "source": f".claude/rules/system-state.md:{i + 1}",
                },
                "category": "implemented_unreachable",
                "unknown_reason": None,
                "reason": "listed dormant (off by default, parked, unwired, or not adopted)",
                "consumers": {},
                "executed_by": [],
                "k": 0,
                "eligible": [],
                "adoption_mechanism": cells[2][:400],
                "owner": "Quantum-L9/Cognitive.Engine.Graphs",
                "topology_impact": topo(),
                "source_bound": False,
                "shadow": False,
                "evidence": [
                    f"Cognitive.Engine.Graphs@{CEG_HEAD} .claude/rules/system-state.md:{i + 1}"
                ],
                "evidence_sha256": {"system-state.md": sha(md)},
                "disposition": {"PARKED": {"reason": "operator park CEG-KGE-PARK 2026-11-14"}}
                if parked
                else {
                    "ROUTED": {
                        "to": "Founder",
                        "via": "strategic (CU4)",
                        "ref": "proposed",
                        "cause": f"{system}: activation is an explicit human/operator decision",
                    }
                }
                if "human decision" in cells[2].lower() or "operator" in cells[2].lower()
                else {"MEASURED": {"basis": "owner-documented dormant state"}},
            }
        )

    # The SHADOW calibration result is not a capability row (CTO REMEDIATE CU-R4, no fifth
    # category): its figures live in evidence/calibration/summary.json and REPORT.md only.

    comp = ev / "calibration" / "receipt_completeness.json"
    if comp.is_file():
        c = json.loads(comp.read_text())["by_repo"]
        determinate = sorted(r for r, v in c.items() if v["pass"])
        gap = sorted(r for r, v in c.items() if v["no_declared_test_roots"])
        add(
            {
                "repo": "Quantum-L9/l9-ci-core",
                "capability": "evidence:l9-ci-core:per-pr-test-completeness",
                "kind": "evidence-completeness",
                "detail": c,
                "category": "operational_underutilized",
                "reason": f"SHADOW (advisory, l9-assurance 2.2.0 via l9-harness 2.0.4): Core per-PR receipts reach result=pass for {', '.join(determinate)} only; {sum(v['no_declared_test_roots'] for v in c.values())} of {sum(v['receipts'] for v in c.values())} receipts say 'no declared test roots in Core's .l9/pr-classes.json', which leaves Assurance L9.CI.TESTS indeterminate (CONTROL_EVIDENCE_ERROR)",
                "consumers": {r: ("EXECUTED" if v["pass"] else "INCOMPLETE") for r, v in c.items()},
                "executed_by": determinate,
                "k": len(determinate),
                "eligible": sorted(c),
                "adoption_mechanism": "declare test_roots for the repository in l9-ci-core .l9/pr-classes.json (existing Core mechanism)",
                "owner": CI_CONSTELLATION,
                "topology_impact": topo(),
                "source_bound": False,
                "shadow": True,
                "unknown_reason": None,
                "evidence": [
                    "evidence/calibration/receipt_completeness.json",
                    "l9-ci-core@0005e7d2f361622bc84fbe29370d6ebf63751c89 .l9/pr-classes.json",
                ],
                "evidence_sha256": {"receipt_completeness.json": sha(comp)},
                "disposition": {
                    "MEASURED": {
                        "basis": f"already adopted upstream: Core main 0005e7d2 (2026-12-17T00:17Z) declares test_roots for all five ({', '.join(gap)} were the gap); the window's receipts ran at earlier Core revisions; re-measure on new receipts"
                    }
                },
            }
        )

    # Rank operational_underutilized first (lane brief, TASK 6), then by remaining gap class.
    rank = {
        "operational_underutilized": 0,
        "connected_unexecuted": 1,
        "exposed_unconsumed": 2,
        "implemented_unreachable": 3,
        "UNKNOWN": 4,
    }
    rows.sort(
        key=lambda r: (
            rank[r["category"]],
            -len(r.get("eligible") or []) + r.get("k", 0),
            r["capability"],
        )
    )
    for i, r in enumerate(rows, 1):
        r["id"] = f"{CAMPAIGN}-{LANE}-{i:03d}"
        r["rank"] = i
        # A Meta-Topology route cites the notice that carried it only while the row still
        # says what that notice said; a changed or new row waits for a correction notice.
        routed = r["disposition"].get("ROUTED")
        if routed and routed.get("to") == "Meta-Topology Loop":
            noticed = NOTICED_CU_N_L3.get(r["capability"])
            routed["ref"] = "CU-N-L3" if noticed == r["category"] else "pending:CU-N-L3-r8"
    # Full detail (consumers, eligible set, adoption mechanism, route cause) lives in
    # details.jsonl; findings.jsonl carries the l9.cu-harvest.finding/v1 projection of each
    # row (lane L1's schema: additionalProperties false) and cites details.jsonl by sha256.
    (l3 / "evidence" / "details.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    )
    (l3 / "findings.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in project(rows, l3))
    )
    counts = defaultdict(int)
    for r in rows:
        counts[(r["category"], next(iter(r["disposition"])))] += 1
    for k, v in sorted(counts.items()):
        print(k, v)
    print(len(rows), "rows")
    return 0


EIE_HEAD = "bf904a5a840f2cf6eb3963a9ad7e84796b35b1ff"
CEG_HEAD = "5355a589d0c7b493dff4e7d88b9dd6dafd3b698f"
CORE_HEAD = "0005e7d2f361622bc84fbe29370d6ebf63751c89"
REPO_PREFIX = "tests/campaigns/cu_harvest_12_17/L3"
# External files cited by URL at a pinned commit; sha256 is taken from the local clone at that
# commit. Clone locations are arguments (bind_clones), never machine paths in this file.
EXTERNAL = {
    "Enrichment.Inference.Engine": EIE_HEAD,
    "Cognitive.Engine.Graphs": CEG_HEAD,
    "l9-ci-core": CORE_HEAD,
}
CLONES: dict[str, Path] = {}


def bind_clones(clones: dict[str, Path]) -> None:
    """Bind each external repository to its local clone; refuse one that is not a git checkout."""
    missing = sorted(set(EXTERNAL) - set(clones))
    if missing:
        raise SystemExit(f"no clone given for: {', '.join(missing)}")
    for repo, clone in clones.items():
        if repo not in EXTERNAL:
            raise SystemExit(f"unknown external repository: {repo}")
        if not (clone / ".git").exists():
            raise SystemExit(f"{repo} clone is not a git checkout: {clone}")
    CLONES.clear()
    CLONES.update(clones)


CLASS = {
    "operational_underutilized": "operational_underutilized",
    "connected_unexecuted": "connected_unexecuted",
    "exposed_unconsumed": "exposed_unconsumed",
    "implemented_unreachable": "implemented_unreachable",
    "UNKNOWN": "unknown",
}


def _evidence(item: str, l3: Path) -> list[dict]:
    m = re.match(
        r"^(Enrichment\.Inference\.Engine|Cognitive\.Engine\.Graphs|l9-ci-core)@[0-9a-f]+ (.+)$",
        item,
    )
    if m:
        repo, rest = m.group(1), m.group(2)
        head = EXTERNAL[repo]
        clone = CLONES.get(repo)
        if clone is None:
            raise SystemExit(f"{repo} clone not bound; cannot resolve: {item}")
        out = []
        for path in re.findall(r"([\w./-]+\.(?:md|py|json|yaml|yml))(?::[\d,-]+)?", rest):
            local = clone / path
            if not local.is_file():
                raise SystemExit(f"cited file absent from {repo} clone {clone}: {path}")
            out.append(
                {
                    "kind": "file-at-commit",
                    "path_or_url": f"https://github.com/Quantum-L9/{repo}/blob/{head}/{path}",
                    "sha256": sha(local),
                }
            )
        return out
    if item.startswith("Cognitive.Engine.Graphs .claude"):
        return _evidence(
            f"Cognitive.Engine.Graphs@{CEG_HEAD} .claude/rules/system-state.md docs/CI_CONSTELLATION_BOUNDARY.md",
            l3,
        )
    local = l3 / item.split("#")[0]
    if local.is_file():
        return [
            {
                "kind": "file",
                "path_or_url": f"{REPO_PREFIX}/{item.split('#')[0]}",
                "sha256": sha(local),
            }
        ]
    raise SystemExit(f"unresolvable evidence reference: {item}")


def project(rows: list[dict], l3: Path) -> list[dict]:
    """Each detail row as an l9.cu-harvest.finding/v1 row."""
    details = {
        "kind": "row-detail",
        "path_or_url": f"{REPO_PREFIX}/evidence/details.jsonl",
        "sha256": sha(l3 / "evidence" / "details.jsonl"),
    }
    first_by_cause: dict[str, str] = {}
    out = []
    for r in rows:
        kind, disp = next(iter(r["disposition"].items()))
        if kind == "ROUTED":
            d = {"type": "ROUTED", "to": disp["to"], "via": disp["via"], "ref": disp["ref"]}
        elif kind == "PARKED":
            d = {"type": "PARKED", "reason": disp["reason"]}
        else:
            d = {"type": "MEASURED", "value": disp["basis"], "unit": "observation"}
        ev = []
        for item in r["evidence"]:
            for e in _evidence(item, l3):
                if e not in ev:
                    ev.append(e)
        ev.append(details)
        unknowns = []
        if r.get("unknown_reason"):
            unknowns.append(r["unknown_reason"])
        unknowns.append(f"topology impact UNKNOWN: {r['topology_impact']['reason']}")
        row = {
            "schema": "l9.cu-harvest.finding/v1",
            "id": r["id"],
            "lane": LANE,
            "subject": {
                "repo": r["repo"],
                "kind": "capability",
                "ref": r["capability"],
                "sha": r.get("producer_head") or "UNKNOWN",
            },
            "class": "shadow_calibration" if r["kind"] == "calibration" else CLASS[r["category"]],
            "evidence": ev,
            "source_bound": bool(r["source_bound"]),
            "owner": r["owner"],
            "disposition": d,
            "unknowns": unknowns,
        }
        if r["kind"] == "calibration":
            a = r["detail"]["agreement_detail"]["tests_control_all_windows"]
            row["metric"] = {
                "name": "SHADOW l9-assurance L9.CI.TESTS agreement with 72h merge outcome",
                "value": a["rate"],
                "unit": "ratio",
                "basis": f"SHADOW advisory; {r['reason']}",
            }
        elif (
            r["kind"] in {"cli", "workflow_call", "action", "npm-bin"}
            and r["category"] != "UNKNOWN"
        ):
            row["metric"] = {
                "name": "executed_by_consumers",
                "value": r["k"],
                "unit": "repositories",
                "basis": f"eligible {len(r['eligible'])}: {r['reason']}",
            }
        elif r["kind"] in {"binding-drift", "evidence-completeness", "cli"}:
            row["metric"] = {
                "name": "executed_by_consumers",
                "value": r["k"],
                "unit": "repositories",
                "basis": r["reason"],
            }
        # Acceptance 3: every Assurance-derived figure is labelled shadow.
        if r.get("shadow") and "metric" in row and not row["metric"]["name"].startswith("SHADOW"):
            row["metric"]["name"] = f"SHADOW {row['metric']['name']}"
        # One upstream cause per route AND notice: a row awaiting a different notice is not a
        # repeat of a row already carried by a sent one.
        cause = (disp.get("cause"), d["to"], d["via"], d["ref"]) if kind == "ROUTED" else None
        if cause and cause[0]:
            if cause in first_by_cause:
                row["repeat_of"] = first_by_cause[cause]
            else:
                first_by_cause[cause] = r["id"]
        out.append(row)
    return out


if __name__ == "__main__":
    raise SystemExit(main())

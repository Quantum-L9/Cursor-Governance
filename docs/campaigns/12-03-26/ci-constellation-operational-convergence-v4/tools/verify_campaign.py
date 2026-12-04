#!/usr/bin/env python3
"""Structural verifier for the CI Constellation Operational Convergence V4 campaign.

Usage:
    python3 tools/verify_campaign.py            # verify the campaign in this folder
    python3 tools/verify_campaign.py --self-test  # run negative controls; each must be rejected

PASS here is structural only: predecessor integrity, graph shape, order completeness,
traceability and noncollision. It does not prove any product acceptance case; every case
must remain NOT_RUN until real evidence exists.
"""

from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
ORDER_FIELDS = (
    "id",
    "phase",
    "wave",
    "readiness",
    "repo",
    "base",
    "work_units",
    "tests",
    "findings",
    "write_scope",
    "read_only",
    "prohibited",
    "behavior",
    "witnesses",
    "validation",
    "acceptance",
    "stop",
)
READINESS = {"READY_LOCAL", "READY_STACKED", "WAITS_ORDER", "OWNER_DECISION", "PROOF_REQUEST"}
EXECUTABLE = {"READY_LOCAL", "READY_STACKED"}
SHA = re.compile(r"\b[0-9a-f]{40}\b")
EXTERNAL_DEP = ("PR #", "Sibling", "PROOF:", "SDK-EVAL-API")


def write_paths(entry: str) -> list[str]:
    """Normalize one write_scope entry to its repository path (notes and :line stripped)."""
    head = entry.split(" (", 1)[0].strip()
    if head.startswith("none"):
        return []
    return [re.sub(r":\d+(-\d+)?$", "", head)]


def overlaps(a: str, b: str) -> bool:
    return a == b or (a.endswith("/") and b.startswith(a)) or (b.endswith("/") and a.startswith(b))


def load() -> tuple[dict, dict, dict]:
    doc = json.loads((ROOT / "campaign.json").read_text())
    pred = ROOT / "predecessor-v3"
    v3c = json.loads((pred / "planning/campaign.json").read_text())
    v3a = yaml.safe_load((pred / "verification/acceptance-matrix.yaml").read_text())
    return doc, v3c, v3a


def check_predecessor(doc: dict) -> list[str]:
    errs = []
    pred = ROOT / "predecessor-v3"
    manifest = (pred / "PREDECESSOR_DIGESTS.txt").read_text().splitlines()
    zip_line = manifest[0]
    if doc["supersedes"]["zip_sha256"] not in zip_line:
        errs.append("supersedes.zip_sha256 does not match PREDECESSOR_DIGESTS.txt")
    for line in manifest[1:]:
        if "(not copied" in line or line.startswith("# normalized"):
            continue
        digest, rel = line.split("  ", 1)
        path = pred / rel
        if not path.is_file():
            errs.append(f"predecessor file missing: {rel}")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            errs.append(f"predecessor file altered: {rel}")
    actual = hashlib.sha256((pred / "planning/campaign.json").read_bytes()).hexdigest()
    if actual != doc["supersedes"]["campaign_json_sha256"]:
        errs.append("supersedes.campaign_json_sha256 mismatch")
    return errs


def check(doc: dict, v3c: dict, v3a: dict) -> list[str]:
    errs: list[str] = []
    node_ids = [n["id"] for n in doc["nodes"]]
    if len(set(node_ids)) != len(node_ids):
        errs.append("duplicate node ids")
    v3_nodes = {n["id"] for n in v3c["nodes"]}
    if set(node_ids) != v3_nodes:
        errs.append(
            f"phase set differs from V3 without supersession: {sorted(set(node_ids) ^ v3_nodes)}"
        )
    for e in doc["edges"]:
        if e["source"] not in node_ids or e["target"] not in node_ids:
            errs.append(f"edge references unknown node: {e}")
    v3_edges = {(e["source"], e["target"], e["relation"]) for e in v3c["edges"]}
    v4_edges = {(e["source"], e["target"], e["relation"]) for e in doc["edges"]}
    if not v3_edges <= v4_edges:
        errs.append(f"V3 edges dropped: {sorted(v3_edges - v4_edges)}")
    # acyclic over requires
    graph: dict[str, list[str]] = {n: [] for n in node_ids}
    for s, t, r in v4_edges:
        if r == "requires":
            graph[s].append(t)
    state: dict[str, int] = {}

    def visit(n: str) -> bool:
        state[n] = 1
        for m in graph[n]:
            if state.get(m) == 1 or (state.get(m) is None and not visit(m)):
                return False
        state[n] = 2
        return True

    if not all(state.get(n) == 2 or visit(n) for n in node_ids):
        errs.append("requires-graph has a cycle")

    cases = {c["id"]: c for c in doc["acceptance"]}
    v3_case_ids = {c["id"] for c in v3a["cases"]}
    missing = v3_case_ids - set(cases)
    if missing:
        errs.append(f"V3 acceptance cases dropped: {sorted(missing)}")
    if len(v3_case_ids) != 104:
        errs.append("predecessor acceptance matrix is not the 104-case original")
    v3_gate = {c["id"]: c.get("gate_class") for c in v3a["cases"]}
    for c in doc["acceptance"]:
        if c["id"] in v3_gate and c.get("gate_class") != v3_gate[c["id"]]:
            errs.append(f"acceptance {c['id']} gate_class changed from V3 without supersession")
        if not c.get("owner"):
            errs.append(f"acceptance {c['id']} has no owner")
        if c["status"] != "NOT_RUN":
            errs.append(f"acceptance {c['id']} status {c['status']} (no product evidence exists)")
        if c["phase"] not in node_ids:
            errs.append(f"acceptance {c['id']} phase unknown")

    v3_wu = {w for c in v3a["cases"] for w in c["work_units"]}
    if len(v3_wu) != 67:
        errs.append("predecessor work-unit set is not the 67-unit original")
    order_ids = [o["id"] for o in doc["orders"]]
    if len(set(order_ids)) != len(order_ids):
        errs.append("duplicate order ids")
    for o in doc["orders"]:
        for f in ORDER_FIELDS:
            if f not in o or o[f] in (None, "", []):
                if not (f == "read_only" and o.get(f) == []):
                    errs.append(f"order {o.get('id')} missing {f}")
        if o.get("readiness") not in READINESS:
            errs.append(f"order {o['id']} readiness invalid")
        if o.get("phase") not in node_ids:
            errs.append(f"order {o['id']} phase unknown")
        for w in o.get("work_units", []):
            if w not in v3_wu:
                errs.append(f"order {o['id']} cites unknown work unit {w}")
        for t in o.get("tests", []):
            if t not in cases:
                errs.append(f"order {o['id']} cites unknown test {t}")
        for k in ("known_bad", "known_good"):
            if k not in o.get("witnesses", {}):
                errs.append(f"order {o['id']} missing witness {k}")
        for f in o.get("findings", []):
            if f not in doc["findings"]:
                errs.append(f"order {o['id']} cites undispositioned finding {f}")
        for dep in o.get("depends_on_orders", []):
            head = dep.split()[0]
            if head not in order_ids and not dep.startswith(EXTERNAL_DEP):
                errs.append(f"order {o['id']} depends on unknown order {dep}")
        if o.get("readiness") in EXECUTABLE:
            shas = SHA.findall(o.get("base", ""))
            pinned = doc["source_heads"].get(o["repo"])
            if not shas:
                errs.append(f"order {o['id']} executable without a 40-hex base SHA")
            elif (
                not o.get("existing_pr")
                and not o.get("receipt_only")
                and o["readiness"] == "READY_LOCAL"
                and shas[0] != pinned
            ):
                errs.append(f"order {o['id']} base {shas[0][:8]} is not the pinned source head")
        for entry in o.get("write_scope", []):
            if " + " in entry.split(" (", 1)[0] or " and " in entry.split(" (", 1)[0]:
                errs.append(f"order {o['id']} write_scope entry names several paths: {entry!r}")
        if o.get("readiness") == "WAITS_ORDER" and not o.get("depends_on_orders"):
            errs.append(f"order {o['id']} WAITS_ORDER without a dependency")
    # every new acceptance case is owned by some order
    owned = {t for o in doc["orders"] for t in o["tests"]}
    for c in doc["acceptance"]:
        if c.get("v4") == "NEW" and c["id"] not in owned:
            errs.append(f"new acceptance case {c['id']} has no owning order")

    required = (
        [f"F{i:02d}" for i in range(1, 27)]
        + [f"U{i:02d}" for i in range(1, 17)]
        + [f"AR{i:02d}" for i in range(1, 13)]
        + [f"DX{i:02d}" for i in range(1, 8)]
        + [f"NF{i:02d}" for i in range(1, 17)]
    )
    for fid in required:
        d = doc["findings"].get(fid)
        if not d or not d.get("disposition"):
            errs.append(f"finding {fid} has no disposition")

    # noncollision: executable orders in one repository must not share a write path
    claims: list[tuple[str, str, str]] = []
    for o in doc["orders"]:
        if o["readiness"] not in EXECUTABLE:
            continue
        for entry in o["write_scope"]:
            for path in write_paths(entry):
                for repo, other, owner in claims:
                    if repo == o["repo"] and owner != o["id"] and overlaps(path, other):
                        errs.append(
                            f"write collision ({repo}, {path} ~ {other}) "
                            f"between {owner} and {o['id']}"
                        )
                claims.append((o["repo"], path, o["id"]))
    return errs


def self_test(doc: dict, v3c: dict, v3a: dict) -> int:
    controls = []

    baseline = check(doc, v3c, v3a)
    if baseline:
        print("SELF-TEST FAIL: baseline is not clean:", baseline[0])
        return 1

    def mutate(name, fn, expect):
        d = copy.deepcopy(doc)
        fn(d)
        controls.append((name, [e for e in check(d, v3c, v3a) if expect in e]))

    mutate("drop a V3 acceptance case", lambda d: d["acceptance"].pop(0), "cases dropped")
    mutate(
        "claim PASS without evidence",
        lambda d: d["acceptance"][5].__setitem__("status", "PASS"),
        "status PASS",
    )
    mutate(
        "introduce a requires cycle",
        lambda d: d["edges"].append({"source": "P0", "target": "Z", "relation": "requires"}),
        "cycle",
    )
    mutate("drop a V3 edge", lambda d: d["edges"].pop(0), "edges dropped")
    mutate("remove a finding disposition", lambda d: d["findings"].pop("F21"), "F21")
    mutate(
        "order without known-bad witness",
        lambda d: d["orders"][0]["witnesses"].pop("known_bad"),
        "witness known_bad",
    )
    mutate("invent a work unit", lambda d: d["orders"][0]["work_units"].append("XX-99"), "XX-99")
    mutate(
        "collide two ready orders",
        lambda d: d["orders"].append(dict(copy.deepcopy(d["orders"][0]), id="DUP-WRITER")),
        "write collision",
    )
    mutate("order cites unknown test", lambda d: d["orders"][1]["tests"].append("ZZ99"), "ZZ99")
    mutate("remove a new-finding disposition", lambda d: d["findings"].pop("NF11"), "NF11")
    mutate(
        "flip a V3 gate class",
        lambda d: next(c for c in d["acceptance"] if c["id"] == "S02").update(gate_class="X"),
        "gate_class",
    )
    mutate(
        "hidden prefix collision",
        lambda d: next(o for o in d["orders"] if o["id"] == "RES-VALIDATE")["write_scope"].append(
            "tests/"
        ),
        "write collision",
    )
    mutate(
        "multi-path write entry",
        lambda d: d["orders"][0]["write_scope"].append("Makefile + Repo.mk"),
        "several paths",
    )
    mutate(
        "nonexistent base SHA", lambda d: d["orders"][0].update(base="0" * 40), "pinned source head"
    )
    mutate(
        "WAITS_ORDER without dependency",
        lambda d: d["orders"][0].update(readiness="WAITS_ORDER", depends_on_orders=[]),
        "without a dependency",
    )
    tampered = copy.deepcopy(doc)
    tampered["supersedes"]["campaign_json_sha256"] = "0" * 64
    controls.append(("tamper the predecessor digest", check_predecessor(tampered)))
    failed = 0
    for name, errs in controls:
        ok = bool(errs)
        failed += not ok
        print(
            ("REJECTED " if ok else "ACCEPTED (control failed) ")
            + name
            + (f": {errs[0]}" if errs else "")
        )
    print("SELF-TEST " + ("PASS" if not failed else f"FAIL ({failed} controls not rejected)"))
    return 1 if failed else 0


def main() -> int:
    doc, v3c, v3a = load()
    if "--self-test" in sys.argv:
        return self_test(doc, v3c, v3a)
    errs = check_predecessor(doc) + check(doc, v3c, v3a)
    for e in errs:
        print("FAIL", e)
    if errs:
        return 1
    counts = {k: len(doc[k]) for k in ("nodes", "edges", "orders", "findings", "acceptance")}
    print(
        f"PASS (structural only): {counts['nodes']} phases, {counts['edges']} edges, "
        f"{counts['orders']} orders, {counts['findings']} dispositions, "
        f"{counts['acceptance']} acceptance cases (all NOT_RUN)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

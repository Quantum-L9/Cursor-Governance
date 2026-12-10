#!/usr/bin/env python3
"""Structural verifier for the CI Constellation Operational Convergence V4 campaign.

Usage:
    python3 tools/verify_campaign.py            # verify the campaign in this folder
    python3 tools/verify_campaign.py --self-test  # run negative controls; each must be rejected

PASS here is structural only: predecessor integrity, graph shape, order completeness,
traceability and noncollision. It does not prove any product acceptance case. A case stays
NOT_RUN until real evidence exists; from amendment A2 a case may carry another status from
STATUSES only when it names receipts bound to a revision (a 40-hex SHA, `<repo>#<n>`, a run
id or a GitHub URL), and PASS_INDEPENDENT also names the independent repeat (D23). A merge
alone is never PASS.
"""

from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import re
import sys
from collections import Counter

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
# Amendment A2: acceptance statuses, and the revision binding every non-NOT_RUN status needs.
STATUSES = {"NOT_RUN", "IMPLEMENTED_NOT_RUN", "PASS_INDEPENDENT", "FAIL", "BLOCKED"}
REVISION = re.compile(
    r"\b[0-9a-f]{40}\b|\b[A-Za-z0-9._-]+#\d+\b|\brun \d{8,}\b|https://github\.com/\S+"
)
# Amendment A2: recorded lane state. A MERGED lane holds no live write claim.
LANE_STATES = {"MERGED", "IN_PROGRESS", "BLOCKED", "NOT_STARTED", "RECEIPT_RECORDED"}
CLOSED_STATES = {"MERGED"}
PR_REF = re.compile(r"^[A-Za-z0-9._-]+#\d+$")


def lane_state(o: dict) -> str | None:
    return (o.get("lane_state") or {}).get("state")


def check_status(c: dict) -> list[str]:
    """A2: a status other than NOT_RUN is admitted only with revision-bound receipts."""
    cid, status = c["id"], c.get("status")
    if status not in STATUSES:
        return [f"acceptance {cid} status {status} is not one of {sorted(STATUSES)}"]
    if status == "NOT_RUN":
        return []
    errs = []
    receipts = c.get("receipts")
    if not isinstance(receipts, list) or not receipts:
        errs.append(f"acceptance {cid} status {status} without a receipt")
    else:
        for r in receipts:
            if not isinstance(r, str) or not REVISION.search(r):
                errs.append(f"acceptance {cid} receipt names no revision: {r!r}")
    if status == "PASS_INDEPENDENT" and not str(c.get("independent", "")).strip():
        errs.append(f"acceptance {cid} PASS_INDEPENDENT names no independent repeat (D23)")
    if status == "BLOCKED" and not str(c.get("blocked_owner", "")).strip():
        errs.append(f"acceptance {cid} BLOCKED names no blocked_owner")
    return errs


def check_lane_state(o: dict) -> list[str]:
    st = o.get("lane_state")
    if st is None:
        return []
    oid, state = o["id"], st.get("state")
    if state not in LANE_STATES:
        return [f"order {oid} lane state {state!r} is not one of {sorted(LANE_STATES)}"]
    errs = []
    prs = st.get("prs") or []
    if state == "MERGED" and not prs:
        errs.append(f"order {oid} is MERGED without a merged PR")
    for p in prs:
        if not PR_REF.match(str(p.get("pr", ""))):
            errs.append(f"order {oid} lane PR {p.get('pr')!r} is not <repo>#<n>")
        for k in ("merged_sha", "pr_head"):
            if not SHA.fullmatch(str(p.get(k, ""))):
                errs.append(f"order {oid} lane PR {p.get('pr')} {k} is not a 40-hex SHA")
        if p.get("audit_head") is not None and not SHA.fullmatch(str(p["audit_head"])):
            errs.append(f"order {oid} lane PR {p.get('pr')} audit_head is not a 40-hex SHA")
    if state in ("BLOCKED", "IN_PROGRESS") and not (st.get("blocker") and st.get("blocker_owner")):
        errs.append(f"order {oid} is {state} without a blocker and blocker_owner")
    return errs


ORDER_TOKEN = re.compile(r"\b[A-Z]{1,}(?:-[A-Z0-9]+)+\b")
MULTI = (" + ", " and ", ",")


def write_paths(entry: str) -> list[str]:
    """Normalize one write_scope entry to its repository path (notes and :line stripped)."""
    head = entry.split(" (", 1)[0].strip()
    if head.startswith("none"):
        return []
    head = re.sub(r":\d+(-\d+)?$", "", head)
    while head.startswith("./"):
        head = head[2:]
    return [head]


def overlaps(a: str, b: str) -> bool:
    a, b = a.rstrip("/"), b.rstrip("/")
    return a == b or b.startswith(a + "/") or a.startswith(b + "/")


def check_integrity(doc: dict, v3c: dict) -> list[str]:
    """Cross-field rules added after the second independent review (mutations M01-M19)."""
    errs: list[str] = []
    order_ids = {o["id"] for o in doc["orders"]}
    node_ids = {n["id"] for n in doc["nodes"]}
    heads = doc["source_heads"]
    pr_heads = doc.get("pr_heads", {})

    ids = [c["id"] for c in doc["acceptance"]]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        errs.append(f"duplicate acceptance id {dup}")
    owner_of = {c["id"]: c.get("owner", []) for c in doc["acceptance"]}
    for cid, owners in owner_of.items():
        for w in owners:
            if w in order_ids:
                tests = next(o["tests"] for o in doc["orders"] if o["id"] == w)
                if cid not in tests:
                    errs.append(f"acceptance {cid} owner {w} does not test it")
            elif not (w.startswith("phase ") and w.split()[1] in node_ids):
                errs.append(f"acceptance {cid} owner {w!r} is not an order or phase")
    for o in doc["orders"]:
        for t in o["tests"]:
            if t in owner_of and o["id"] not in owner_of[t]:
                errs.append(f"order {o['id']} tests {t} but is not among its owners")

    v3n = {n["id"]: n for n in v3c["nodes"]}
    for n in doc["nodes"]:
        for k, val in v3n.get(n["id"], {}).items():
            if n.get(k) != val:
                errs.append(f"node {n['id']} V3 field {k} changed or dropped")

    for fid, d in doc["findings"].items():
        for tok in ORDER_TOKEN.findall(d.get("disposition", "")):
            if tok not in order_ids and tok.split("-")[0] in {x.split("-")[0] for x in order_ids}:
                errs.append(f"finding {fid} disposition names unknown order {tok}")

    for o in doc["orders"]:
        oid, ready = o["id"], o["readiness"]
        deps = o.get("depends_on_orders") or []
        for dep in deps:
            if dep.startswith("PR #"):
                n = dep[4:].split()[0]
                if f"{o['repo']}#{n}" not in pr_heads:
                    errs.append(f"order {oid} depends on unrecorded {dep.split(' (')[0]}")
        if ready == "READY_LOCAL" and deps:
            errs.append(f"order {oid} is READY_LOCAL but depends on {deps}")
        if ready == "READY_STACKED" and any(not d.startswith("PR #") for d in deps):
            errs.append(f"order {oid} is READY_STACKED on something other than an open PR")
        if ready not in EXECUTABLE:
            continue
        if o["repo"] not in heads:
            errs.append(f"order {oid} repo {o['repo']!r} is not a pinned source repository")
        base = SHA.findall(o.get("base", ""))
        if o.get("existing_pr"):
            key = f"{o['repo']}#{o['existing_pr']}"
            if not o.get("head_ref"):
                errs.append(f"order {oid} finishes {key} but names no head_ref")
            if key not in pr_heads or not base or base[0] != pr_heads[key]:
                errs.append(f"order {oid} base is not the recorded head of {key}")
        if ready == "READY_STACKED":
            parents = [d for d in deps if d.startswith("PR #")]
            keys = [f"{o['repo']}#{d[4:].split()[0]}" for d in parents]
            if not keys or not base or base[0] != pr_heads.get(keys[0]):
                errs.append(f"order {oid} stacked base is not the recorded parent PR head")
        if not o.get("stop") or any(x.strip().lower() in ("", "none", "n/a") for x in o["stop"]):
            errs.append(f"order {oid} has no real stop condition")
        reads = {r for e in o.get("read_only", []) for r in write_paths(e)}
        for entry in o["write_scope"]:
            for path in write_paths(entry):
                if path.startswith("/") or ".." in path.split("/"):
                    errs.append(f"order {oid} write path escapes the repository: {path}")
                if o.get("receipt_only"):
                    errs.append(f"order {oid} is receipt-only but writes {path}")
                if any(overlaps(path, r) for r in reads):
                    errs.append(f"order {oid} lists {path} as both written and read-only")
    return errs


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
        errs.extend(check_status(c))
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
            if any(m in entry.split(" (", 1)[0] for m in MULTI):
                errs.append(f"order {o['id']} write_scope entry names several paths: {entry!r}")
        if o.get("readiness") == "WAITS_ORDER" and not o.get("depends_on_orders"):
            errs.append(f"order {o['id']} WAITS_ORDER without a dependency")
        errs.extend(check_lane_state(o))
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

    # noncollision: live executable orders in one repository must not share a write path
    # (A2: a MERGED lane has finished writing and holds no claim)
    claims: list[tuple[str, str, str]] = []
    for o in doc["orders"]:
        if o["readiness"] not in EXECUTABLE or lane_state(o) in CLOSED_STATES:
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
    return errs + check_integrity(doc, v3c) + check_frontier(doc)


FRONTIER_FIELDS = (
    "rank",
    "orders",
    "objective",
    "unlocks",
    "first_consumer",
    "blocker",
    "blocker_owner",
)


def check_frontier(doc: dict) -> list[str]:
    """Amendment A1: the execution frontier names real orders and covers every open order."""
    errs: list[str] = []
    order_ids = {o["id"] for o in doc["orders"]}
    frontier = doc.get("frontier")
    if not frontier:
        return ["frontier missing (amendment A1)"]
    seen: set[str] = set()
    last = 0
    for entry in frontier:
        for k in FRONTIER_FIELDS:
            if entry.get(k) in (None, "", []):
                errs.append(f"frontier entry {entry.get('orders')} missing {k}")
        rank = entry.get("rank")
        if not isinstance(rank, int) or rank < 1 or rank < last:
            errs.append(f"frontier rank {rank!r} not a non-decreasing positive integer")
        else:
            last = rank
        for oid in entry.get("orders", []):
            if oid not in order_ids:
                errs.append(f"frontier names unknown order {oid}")
            if oid in seen:
                errs.append(f"frontier lists order {oid} twice")
            seen.add(oid)
    for oid in sorted(order_ids - seen):
        errs.append(f"order {oid} absent from the frontier")
    return errs


def _o(d: dict, oid: str) -> dict:
    return next(o for o in d["orders"] if o["id"] == oid)


def self_test(doc: dict, v3c: dict, v3a: dict) -> int:
    controls = []

    baseline = check(doc, v3c, v3a)
    if baseline:
        print("SELF-TEST FAIL: baseline is not clean:", baseline[0])
        return 1

    def mutate(name, fn, expect, reopen=("INT-DEEP", "RES-VALIDATE", "RES-FEEDBACK")):
        # A2: the collision controls predate lane_state and use lanes that have since merged;
        # reopening them keeps each control exercising the same live-claim mechanism.
        d = copy.deepcopy(doc)
        for oid in reopen:
            _o(d, oid).pop("lane_state", None)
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
    mutate(
        "receipt-only order with unknown repo",
        lambda d: _o(d, "T-PROBE").update(repo="no-such-repo"),
        "not a pinned source repository",
    )
    mutate(
        "existing-PR base moved",
        lambda d: _o(d, "SDK-154").update(base="PR #154 head " + "a" * 40),
        "recorded head",
    )
    mutate(
        "stacked base moved",
        lambda d: _o(d, "CORE-SHADOW").update(base="stacked on " + "b" * 40),
        "recorded parent PR head",
    )
    mutate(
        "acceptance owner unknown",
        lambda d: d["acceptance"][3].update(owner=["NOPE-X"]),
        "not an order or phase",
    )
    mutate(
        "duplicate acceptance id",
        lambda d: d["acceptance"].append(copy.deepcopy(d["acceptance"][0])),
        "duplicate acceptance id",
    )
    mutate(
        "READY_LOCAL with a dependency",
        lambda d: _o(d, "INT-DEEP").update(depends_on_orders=["RES-FEEDBACK merged"]),
        "READY_LOCAL but depends",
    )
    mutate(
        "write path escapes repository",
        lambda d: _o(d, "INT-DEEP")["write_scope"].append("../l9-ci-core/tools/x.py"),
        "escapes the repository",
    )
    mutate(
        "directory claim without slash",
        lambda d: _o(d, "RES-VALIDATE")["write_scope"].append("tests/feedback"),
        "write collision",
    )
    mutate(
        "dot-slash hides exact collision",
        lambda d: _o(d, "RES-VALIDATE")["write_scope"].append(
            "./.github/workflows/resolver-feedback.yml"
        ),
        "write collision",
    )
    mutate(
        "comma multi-path entry",
        lambda d: _o(d, "INT-DEEP")["write_scope"].append("a.py, b.py"),
        "several paths",
    )
    mutate(
        "receipt-only order writes",
        lambda d: _o(d, "T-PROBE")["write_scope"].append("tests/x.py"),
        "receipt-only but writes",
    )
    mutate(
        "V3 node field dropped",
        lambda d: d["nodes"][2].pop("exit_gate"),
        "V3 field exit_gate",
    )
    mutate(
        "fake PR dependency",
        lambda d: _o(d, "INT-DEEP").update(readiness="WAITS_ORDER", depends_on_orders=["PR #9999"]),
        "unrecorded PR #9999",
    )
    mutate(
        "path both written and read-only",
        lambda d: _o(d, "INT-DEEP")["read_only"].append(
            "tests/architecture/test_publication_boundary.py"
        ),
        "both written and read-only",
    )
    mutate(
        "disposition names unknown order",
        lambda d: d["findings"]["F05"].update(disposition="INT-NOPE"),
        "unknown order INT-NOPE",
    )
    mutate(
        "stop condition none",
        lambda d: _o(d, "INT-DEEP").update(stop=["none"]),
        "no real stop",
    )
    mutate(
        "existing PR without head_ref",
        lambda d: _o(d, "CORE-419").pop("head_ref"),
        "names no head_ref",
    )
    mutate(
        "order tests a case it does not own",
        lambda d: _o(d, "INT-DEEP")["tests"].append("V01"),
        "not among its owners",
    )
    mutate(
        "frontier names an unknown order",
        lambda d: d["frontier"][0]["orders"].append("NO-SUCH-ORDER"),
        "unknown order NO-SUCH-ORDER",
    )
    mutate(
        "order missing from the frontier",
        lambda d: d["frontier"].pop(0),
        "absent from the frontier",
    )

    def case(d: dict, cid: str) -> dict:
        return next(c for c in d["acceptance"] if c["id"] == cid)

    mutate(
        "PASS_INDEPENDENT without a receipt",
        lambda d: case(d, "S07").pop("receipts"),
        "without a receipt",
    )
    mutate(
        "PASS_INDEPENDENT on a bare merge, no independent repeat",
        lambda d: case(d, "S07").pop("independent"),
        "no independent repeat",
    )
    mutate(
        "receipt with no revision",
        lambda d: case(d, "S03").update(receipts=["merged, looks good"]),
        "names no revision",
    )
    mutate(
        "BLOCKED without an owner",
        lambda d: case(d, "S02").pop("blocked_owner"),
        "no blocked_owner",
    )
    mutate(
        "short merged SHA",
        lambda d: _o(d, "INT-DEEP")["lane_state"]["prs"][0].update(merged_sha="c4350c3d"),
        "merged_sha is not a 40-hex SHA",
        reopen=(),
    )
    mutate(
        "unknown lane state",
        lambda d: _o(d, "SDK-154")["lane_state"].update(state="DONE"),
        "lane state 'DONE'",
    )
    mutate(
        "MERGED lane without a PR",
        lambda d: _o(d, "SDK-154")["lane_state"].update(prs=[]),
        "MERGED without a merged PR",
    )
    mutate(
        "BLOCKED lane without an owner",
        lambda d: _o(d, "CORE-ATTEST")["lane_state"].pop("blocker_owner"),
        "without a blocker and blocker_owner",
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
    statuses = Counter(c["status"] for c in doc["acceptance"])
    print(
        f"PASS (structural only): {counts['nodes']} phases, {counts['edges']} edges, "
        f"{counts['orders']} orders, {counts['findings']} dispositions, "
        f"{counts['acceptance']} acceptance cases ("
        + ", ".join(f"{s} {statuses[s]}" for s in sorted(statuses))
        + ")"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

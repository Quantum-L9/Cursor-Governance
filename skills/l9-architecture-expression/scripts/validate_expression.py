#!/usr/bin/env python3
"""Offline LOCAL architecture-expression audit; never asserts L9 semantic authority.

Usage:
  validate_expression.py validate PACK [--reference-donor FULL_DONOR.jsonl] [--omission-review REVIEW.json] [--json]
  validate_expression.py compare PACK_A PACK_B [--reference-donor FULL_DONOR.jsonl] [--omission-review REVIEW.json] [--json]

Requires PyYAML; validates capture-local/v1 only, NOT a canonical L9 schema.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

SCHEMA = "l9.arch-expression.capture-local/v1"
DISPOSITIONS = {"converged", "proposed", "superseded", "rejected", "inference", "unknown"}
BASES = {
    "user_decision",
    "user_acceptance",
    "canonical_binding",
    "assistant_proposal",
    "inference",
    "unresolved",
}
SHA = re.compile(r"^[0-9a-f]{64}$")
REV = re.compile(r"^[0-9a-f]{40}$")


class NoDuplicateSafeLoader(yaml.SafeLoader):
    pass


def no_duplicate_mapping(loader, node):
    pairs = loader.construct_pairs(node)
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate YAML key: {k}")
        d[k] = v
    return d


NoDuplicateSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, no_duplicate_mapping
)


def load_yaml(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=NoDuplicateSafeLoader)


def load_json(path):
    """JSON, read as strictly as the YAML: a repeated key does not read one way only."""
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_json_pairs)


STRUCTURED = {".yaml": load_yaml, ".yml": load_yaml, ".json": load_json}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_member(root, rel):
    if not isinstance(rel, str) or not rel or "\\" in rel:
        raise ValueError(f"invalid relative path: {rel!r}")
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or "." in p.parts:
        raise ValueError(f"unsafe path: {rel!r}")
    path = root / p
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"unsafe resolved path: {rel!r}")
    if not path.is_file():
        raise FileNotFoundError(f"missing pack file: {rel}")
    return path


def pointer_get(data, pointer):
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise ValueError(f"invalid JSON Pointer: {pointer!r}")
    cur = data
    for seg in pointer.split("/")[1:]:
        seg = seg.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict):
            cur = cur[seg]
        elif isinstance(cur, list):
            if not seg.isdigit():
                raise KeyError(seg)
            cur = cur[int(seg)]
        else:
            raise KeyError(seg)
    return cur


def literal(document, pointer):
    """Whether the value here is one a rule compares with or a test sends, so empty text or null says something.

    A rule states its constant under ``const`` or as a member of ``enum``. In a fixture document the
    admitted schema leaves ``request``, ``precondition`` and ``operand`` open: they hold test data.
    Everywhere else an empty value is a missing one.
    """
    keys = [part for part in pointer.split("/")[1:] if not part.isdigit()]
    if keys[-1:] in (["const"], ["enum"]):
        return True
    fixture = isinstance(document, dict) and str(document.get("schema")).startswith(
        "l9.fixture-ir/"
    )
    return (
        fixture
        and keys[:1] == ["fixture_cases"]
        and not {"request", "precondition", "operand"}.isdisjoint(keys)
    )


def leaf_pointers(value, prefix=""):
    if isinstance(value, dict):
        for key, item in value.items():
            token = str(key).replace("~", "~0").replace("/", "~1")
            yield from leaf_pointers(item, prefix + "/" + token)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from leaf_pointers(item, prefix + "/" + str(index))
    else:
        yield prefix or "/"


def external_evidence_path(root, supplied):
    """External references must be supplied by the operator, never read from pack metadata."""
    if not supplied:
        return None
    path = Path(supplied).resolve(strict=True)
    if not path.is_file() or path.is_relative_to(Path(root).resolve()):
        raise ValueError(
            "review/reference evidence must be an existing file outside the candidate pack"
        )
    return path


def parse_donor(blob):
    messages = {}
    # JSON Lines ends a line at a newline only. A message may hold U+2028 or U+0085 unescaped,
    # and str.splitlines() would cut it there.
    lines = blob.decode("utf-8").split("\n")
    for i, raw in enumerate(lines[:-1] if lines[-1] == "" else lines, 1):
        if not raw.strip():
            raise ValueError(f"empty original donor line {i}; preserve exact ordered messages")
        row = json.loads(raw, object_pairs_hook=unique_json_pairs)
        if not isinstance(row, dict):
            raise ValueError(f"donor line {i} must be an object")
        mid = row.get("id")
        if not isinstance(mid, str) or not mid or mid in messages:
            raise ValueError(f"invalid or duplicate donor id at line {i}: {mid!r}")
        if row.get("role") not in {"user", "assistant", "tool", "system"}:
            raise ValueError(f"invalid donor role for {mid}")
        if not isinstance(row.get("content"), str):
            raise ValueError(f"invalid donor content for {mid}")
        messages[mid] = row
    if not messages:
        raise ValueError("empty original donor")
    return messages


def unique_json_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def normalize_statement(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def blind_points(findings, coverage, claims):
    """Each point of a blind review, reconciled with the claims that carry it or unresolved.

    A point is one key of one message: what the reviewer saw, and what only the pack says.
    """
    points = []
    for item in findings:
        mid = item["message_id"]
        entry = coverage.get(mid, {})
        keys = item.get("semantic_keys")
        seen = Counter(k for k in keys if isinstance(k, str)) if isinstance(keys, list) else {}
        held = {}
        for cid in entry.get("claim_ids") or []:
            if cid in claims:
                held.setdefault(str(claims[cid].get("semantic_key")), []).append(cid)
        for key in sorted({*seen, *held}):
            said, carried = seen.get(key, 0), held.get(key, [])
            reason = None
            if not carried:
                reason = "the reviewer saw it, and no claim of this message carries it"
            elif not said:
                reason = "a claim says it, and the reviewer did not see it"
            elif said != len(carried):
                reason = f"the reviewer saw it {said} times, and {len(carried)} claims carry it"
            point = {"message_id": mid, "semantic_key": key, "claims": carried}
            point["state"] = "unresolved" if reason else "reconciled"
            points.append({**point, **({"reason": reason} if reason else {})})
        if item.get("assessment") != entry.get("assessment"):
            points.append(
                {
                    "message_id": mid,
                    "claims": [],
                    "state": "unresolved",
                    "reason": f"the reviewer calls the message {item.get('assessment')}, and the "
                    f"pack {entry.get('assessment')}",
                }
            )
    return points


def audit(root, reference_donor=None, omission_review=None):
    root = Path(root)
    errors, warnings = [], []

    def fail(code, message):
        errors.append({"code": code, "message": message})

    def warn(code, message):
        warnings.append({"code": code, "message": message})

    try:
        cap = load_yaml(safe_member(root, "capture.yaml"))
        if not isinstance(cap, dict):
            raise ValueError("capture.yaml must be a mapping")
    except Exception as exc:
        return {
            "status": "INVALID",
            "errors": [{"code": "CAPTURE_READ", "message": str(exc)}],
            "warnings": [],
        }
    if cap.get("schema") != SCHEMA:
        fail("SCHEMA", "capture schema must equal local capture/v1 identifier")
    donor = cap.get("source") or {}
    if not isinstance(donor, dict):
        donor = {}
        fail("SOURCE_SHAPE", "source must be object")
    source_sha = donor.get("sha256")
    donor_messages = {}
    reference_verified = False
    review_reconciled = False
    review_points = []
    reference_blob = None
    if donor.get("completeness") not in {"full_declared", "partial", "unavailable"}:
        fail("SOURCE_COMPLETENESS", "source completeness must be explicit")
    if donor.get("accessibility") not in {"bundled", "external_exact", "unavailable"}:
        fail("SOURCE_ACCESS", "source accessibility must be explicit")
    if donor.get("accessibility") == "bundled":
        try:
            blob = safe_member(root, donor.get("path")).read_bytes()
            if (
                not isinstance(source_sha, str)
                or not SHA.fullmatch(source_sha)
                or digest(blob) != source_sha
            ):
                fail("SOURCE_DIGEST", "source SHA-256 mismatch or absent")
            donor_messages = parse_donor(blob)
        except Exception as exc:
            fail("SOURCE_READ", str(exc))
    elif donor.get("accessibility") == "unavailable":
        warn("DONOR_UNVERIFIED", "original donor inaccessible; quote integrity cannot be checked")
    else:
        warn("DONOR_EXTERNAL", "externally referenced donor requires operator-supplied source")
    if reference_donor:
        try:
            ref_path = external_evidence_path(root, reference_donor)
            reference_blob = ref_path.read_bytes()
            reference_messages = parse_donor(reference_blob)
            if not isinstance(source_sha, str) or digest(reference_blob) != source_sha:
                fail(
                    "SOURCE_REFERENCE_MISMATCH",
                    "operator-supplied reference and declared donor digest differ",
                )
            elif donor_messages and list(reference_messages) != list(donor_messages):
                fail(
                    "SOURCE_REFERENCE_MISMATCH",
                    "source message order/identities differ from independent donor reference",
                )
            elif donor.get("accessibility") == "bundled" and reference_blob != blob:
                fail(
                    "SOURCE_REFERENCE_MISMATCH",
                    "bundled donor bytes differ from independently supplied donor",
                )
            elif donor.get("accessibility") == "unavailable":
                fail(
                    "SOURCE_ACCESS_CONFLICT",
                    "unavailable donor cannot be certified by a supplied reference",
                )
            elif (
                not isinstance(donor.get("independent_access_ref"), str)
                or not donor["independent_access_ref"].strip()
            ):
                fail(
                    "SOURCE_REFERENCE_PROVENANCE", "provide an external donor provenance identifier"
                )
            else:
                reference_verified = True
                if not donor_messages:
                    donor_messages = reference_messages
        except Exception as exc:
            fail("SOURCE_REFERENCE_READ", str(exc))
    else:
        warn(
            "SOURCE_BOUNDARY_UNVERIFIED",
            "no independently supplied original donor; self-declared full_declared does not certify completeness",
        )
    if donor.get("completeness") != "full_declared":
        warn("DONOR_INCOMPLETE", "donor not declared complete; full coverage is not eligible")
    if donor.get("completeness") == "full_declared" and not reference_verified:
        warn(
            "FULL_SOURCE_UNPROVEN",
            "full_declared is a self-assertion, not independently bounded original donor evidence",
        )

    can = cap.get("canonical") or {}
    if not isinstance(can, dict):
        fail("CANONICAL_SHAPE", "canonical must be mapping")
        can = {}
    if can.get("resolution") not in {"resolved", "partial", "unresolved"}:
        fail("CANONICAL_STATUS", "canonical resolution must be explicit")
    if can.get("repository") != "Quantum-L9/.github":
        warn(
            "CANONICAL_OWNER",
            "global authority root differs from Quantum-L9/.github; verify applicability",
        )
    if not isinstance(can.get("revision"), str) or not REV.fullmatch(can.get("revision")):
        if can.get("resolution") == "resolved":
            fail(
                "CANONICAL_REVISION",
                "canonical called resolved without immutable 40-character commit",
            )
        else:
            warn(
                "CANONICAL_REVISION",
                "no immutable 40-character Git commit bound; canonical claim unverified",
            )
    if can.get("resolution") != "resolved":
        warn(
            "AUTHORITY_UNRESOLVED",
            "canonical resolution incomplete; cannot claim semantically qualified",
        )
    if can.get("resolution") == "resolved" and not can.get("sources"):
        fail("AUTHORITY_SOURCES", "authority called resolved without listed source refs/digests")

    inventory = cap.get("message_coverage")
    if not isinstance(inventory, list):
        fail("MESSAGE_COVERAGE", "message_coverage must be a list")
        inventory = []
    covered_ids = []
    by_message_coverage = {}
    for e in inventory:
        if not isinstance(e, dict) or not isinstance(e.get("message_id"), str):
            fail("MESSAGE_COVERAGE_SHAPE", "coverage entry requires message_id")
            continue
        mid = e["message_id"]
        covered_ids.append(mid)
        by_message_coverage[mid] = e
        if e.get("assessment") not in {"material", "immaterial", "unavailable"}:
            fail("MESSAGE_COVERAGE_VALUE", f"invalid assessment for {mid}")
        if not isinstance(e.get("note"), str) or not e["note"].strip():
            fail("MESSAGE_COVERAGE_REASON", f"missing note for {mid}")
        links = e.get("claim_ids", [])
        if (
            not isinstance(links, list)
            or not all(isinstance(cid, str) and cid for cid in links)
            or len(set(links)) != len(links)
        ):
            fail("MESSAGE_CLAIM_LINK_SHAPE", f"claim_ids must be a unique list for {mid}")
        elif e.get("assessment") == "material" and not links:
            fail("MATERIAL_MESSAGE_UNACCOUNTED", f"material message {mid} lacks traced claim IDs")
        elif e.get("assessment") != "material" and links:
            fail(
                "MESSAGE_LINK_CLASSIFICATION",
                f"non-material message {mid} must not assert material claim links",
            )
        if donor_messages and e.get("assessment") == "unavailable":
            fail(
                "MESSAGE_UNAVAILABLE_CONFLICT",
                f"donor available, so {mid} cannot be marked unavailable",
            )
    if len(set(covered_ids)) != len(covered_ids):
        fail("MESSAGE_COVERAGE_DUPLICATE", "duplicate message accounting")
    if donor_messages and covered_ids != list(donor_messages):
        fail(
            "MESSAGE_COVERAGE_MISMATCH",
            "donor message coverage must include each original message exactly once in order",
        )

    artifacts = cap.get("artifacts")
    if not isinstance(artifacts, list):
        fail("ARTIFACTS_SHAPE", "artifacts must be list")
        artifacts = []
    output_data = {}
    artifact_paths = set()
    for a in artifacts:
        if not isinstance(a, dict):
            fail("ARTIFACT_ENTRY", "artifact is not object")
            continue
        ap = a.get("path")
        if not isinstance(ap, str):
            fail("ARTIFACT_PATH", "artifact path missing")
            continue
        if ap in artifact_paths:
            fail("ARTIFACT_DUPLICATE", f"duplicated output artifact {ap}")
            continue
        artifact_paths.add(ap)
        if a.get("authority_class") not in {"candidate", "derived", "evidence"}:
            fail("ARTIFACT_AUTHORITY", f"invalid artifact authority class: {ap}")
        try:
            path = safe_member(root, ap)
            sha = a.get("sha256")
            if (
                not isinstance(sha, str)
                or not SHA.fullmatch(sha)
                or digest(path.read_bytes()) != sha
            ):
                fail("ARTIFACT_DIGEST", f"artifact digest mismatch or absent: {ap}")
            read = STRUCTURED.get(path.suffix)
            output_data[ap] = read(path) if read else path.read_text(encoding="utf-8")
        except Exception as exc:
            fail("ARTIFACT_READ", f"{ap}: {exc}")

    claims = cap.get("claims")
    if not isinstance(claims, list):
        fail("CLAIMS_SHAPE", "claims must be list")
        claims = []
    claim_ids = set()
    material_ids = set()
    active_keys = set()
    expression_paths = set()
    traced_pointers = {}
    by_id = {}
    for c in claims:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str):
            fail("CLAIM_SHAPE", "claim must be object with id")
            continue
        cid = c["id"]
        if cid in claim_ids:
            fail("CLAIM_DUPLICATE", f"duplicate claim {cid}")
        claim_ids.add(cid)
        by_id[cid] = c
        if not c.get("semantic_key") or not c.get("statement"):
            fail("CLAIM_MEANING", f"{cid} missing semantic_key or statement")
        if not isinstance(c.get("material"), bool):
            fail("CLAIM_MATERIAL", f"{cid} material must be boolean")
        if c.get("material") is True:
            material_ids.add(cid)
        disp = c.get("disposition")
        if disp not in DISPOSITIONS:
            fail("CLAIM_DISPOSITION", f"{cid} invalid disposition {disp}")
        basis = c.get("decision_basis")
        if basis not in BASES:
            fail("CLAIM_BASIS", f"{cid} invalid decision_basis {basis}")
        if disp == "converged" and basis not in {
            "user_decision",
            "user_acceptance",
            "canonical_binding",
        }:
            fail("ACCEPTANCE_LEAK", f"{cid} converged without acceptable decision basis")
        if disp == "converged":
            key = c.get("semantic_key")
            if key in active_keys:
                fail("ACTIVE_DUPLICATE", f"multiple converged claims for semantic key {key}")
            active_keys.add(key)
        evidence = c.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            fail("CLAIM_EVIDENCE", f"{cid} must have original evidence")
            evidence = []
        user_witness = False
        for e in evidence:
            if not isinstance(e, dict):
                fail("EVIDENCE_SHAPE", f"{cid} bad evidence item")
                continue
            mid = e.get("message_id")
            quote = e.get("quote")
            if not isinstance(quote, str) or not quote:
                fail("EVIDENCE_QUOTE", f"{cid} missing exact quote")
                continue
            row = donor_messages.get(mid)
            if donor_messages:
                if row is None:
                    fail("EVIDENCE_REF", f"{cid} unknown donor message {mid}")
                elif quote not in row["content"]:
                    fail("EVIDENCE_MISMATCH", f"{cid} quote not found in {mid}")
                elif row["role"] == "user":
                    user_witness = True
        if (
            disp == "converged"
            and basis in {"user_decision", "user_acceptance"}
            and donor_messages
            and not user_witness
        ):
            fail("ACCEPTANCE_WITNESS", f"{cid} no original user message supports acceptance")
        if (
            disp == "converged"
            and basis == "canonical_binding"
            and (can.get("resolution") != "resolved" or not can.get("sources"))
        ):
            fail("CANONICAL_WITNESS", f"{cid} canonical basis unbound")
        expr = c.get("expression") or []
        if not isinstance(expr, list):
            fail("EXPRESSION_SHAPE", f"{cid} expression must be list")
            expr = []
        if disp in {"superseded", "rejected"} and expr:
            fail("STALE_PROMOTION", f"{cid} {disp} claim has active semantic expression")
        if disp == "converged" and c.get("material") and not expr:
            fail("MISSING_EXPRESSION", f"{cid} material converged claim has no artifact expression")
        if disp == "unknown" and expr:
            fail("UNKNOWN_COERCION", f"{cid} unknown claim has active assertion expression")
        for x in expr:
            if not isinstance(x, dict):
                fail("EXPRESSION_ENTRY", f"{cid} malformed expression")
                continue
            p = x.get("path")
            if p not in artifact_paths:
                fail("EXPRESSION_ARTIFACT", f"{cid} target {p!r} not declared")
                continue
            expression_paths.add(p)
            if p not in output_data:
                continue
            try:
                val = pointer_get(output_data[p], x.get("pointer"))
                if val in (None, "") and not literal(output_data[p], x.get("pointer")):
                    fail("EXPRESSION_EMPTY", f"{cid} target pointer empty")
                if isinstance(val, (dict, list)):
                    fail(
                        "EXPRESSION_NONLEAF", f"{cid} expression pointer must target a leaf scalar"
                    )
                traced_pointers.setdefault(p, set()).add(x.get("pointer"))
            except Exception as exc:
                fail(
                    "EXPRESSION_POINTER",
                    f"{cid} invalid target pointer {p}:{x.get('pointer')} ({exc})",
                )
        if disp == "superseded" and not c.get("superseded_by"):
            fail("SUPERSESSION_LINK", f"{cid} superseded without successor")
    # Every architecturally material donor message must link to a real material
    # claim whose exact source quotation comes from that same original message.
    # Conversely, no material claim can exist only in an unreviewed/immaterial window.
    linked_claims = set()
    for mid, entry in by_message_coverage.items():
        if entry.get("assessment") != "material":
            continue
        for cid in entry.get("claim_ids", []):
            claim = by_id.get(cid)
            if not claim or claim.get("material") is not True:
                fail(
                    "MATERIAL_MESSAGE_CLAIM_REF", f"{mid} links missing or non-material claim {cid}"
                )
                continue
            if not any(
                isinstance(e, dict)
                and e.get("message_id") == mid
                and isinstance(e.get("quote"), str)
                and e.get("quote")
                for e in claim.get("evidence") or []
            ):
                fail(
                    "MATERIAL_MESSAGE_EVIDENCE",
                    f"claim {cid} has no exact quote anchored to linked message {mid}",
                )
            linked_claims.add(cid)
    for cid in material_ids - linked_claims:
        fail(
            "MATERIAL_CLAIM_UNACCOUNTED",
            f"material claim {cid} has no material source-message linkage",
        )

    for cid, c in by_id.items():
        nxt = c.get("superseded_by")
        if nxt:
            if nxt not in by_id:
                fail("SUPERSESSION_REF", f"{cid} refers to nonexistent successor {nxt}")
            elif nxt == cid:
                fail("SUPERSESSION_SELF", f"{cid} self-superseded")
    for cid, c in by_id.items():
        seen = set()
        cur = cid
        while by_id.get(cur, {}).get("superseded_by"):
            if cur in seen:
                fail("SUPERSESSION_CYCLE", f"cycle in supersession chain starting {cid}")
                break
            seen.add(cur)
            cur = by_id[cur]["superseded_by"]
    # Product-kind selection is conditional, never derived from a filename alone.
    # This test only establishes an explicit traced decision, not canonical
    # fitness of Node/Dependency participation; a domain reviewer still judges it.
    for ap, data in output_data.items():
        if isinstance(data, dict) and data.get("schema") == "l9.product-topology/v1":
            prod = data.get("product") or {}
            kind = prod.get("kind") if isinstance(prod, dict) else None
            if kind in {"node", "dependency"}:
                selected = any(
                    c.get("disposition") == "converged"
                    and c.get("semantic_key") == "product.kind.selection"
                    and c.get("decision_basis")
                    in {"user_decision", "user_acceptance", "canonical_binding"}
                    and any(
                        x.get("path") == ap and x.get("pointer") == "/product/kind"
                        for x in c.get("expression") or []
                        if isinstance(x, dict)
                    )
                    for c in claims
                    if isinstance(c, dict)
                )
                if not selected:
                    fail(
                        "PRODUCT_KIND_UNJUSTIFIED",
                        f"{ap} classifies {kind} without a traced converged kind decision",
                    )
    for ap in artifact_paths - expression_paths:
        fail("ORPHAN_ARTIFACT", f"artifact {ap} has no traced claim")
    known = {"capture.yaml", "README.md", *map(str, artifact_paths)}
    if donor.get("accessibility") == "bundled":  # only then is the path read as the donor
        known.add(str(donor.get("path")))
    present = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    unlisted = [p for p in present if p not in known and not p.startswith("sources/")]
    if unlisted:
        # Name the files that can hold a contract first, and say how many are not named.
        unlisted.sort(key=lambda p: not p.lower().endswith((".yaml", ".yml", ".json")))
        more = f" and {len(unlisted) - 20} more" if len(unlisted) > 20 else ""
        warn(
            "UNLISTED_FILE",
            f"{len(unlisted)} file(s) in the pack but not in artifacts, so unchecked: "
            f"{unlisted[:20]}{more}",
        )
    # Reverse direction: every YAML semantic scalar must be traced or openly
    # excluded with an explicit reason. Top-level /schema is only a syntax marker.
    for a in artifacts:
        if not isinstance(a, dict) or a.get("path") not in output_data:
            continue
        ap = a["path"]
        data = output_data[ap]
        if not isinstance(data, (dict, list)):
            warn("UNSTRUCTURED_ARTIFACT", f"{ap} requires independent prose/contents audit")
            continue
        ignored = {"/schema"}
        for item in a.get("non_semantic_pointers") or []:
            if not isinstance(item, dict) or not item.get("pointer") or not item.get("reason"):
                fail("IGNORE_REASON", f"{ap} non-semantic exclusion must have pointer and reason")
                continue
            ignored.add(item["pointer"])
            try:
                pointer_get(data, item["pointer"])
            except Exception:
                fail(
                    "IGNORE_POINTER",
                    f"{ap} non-semantic exclusion points to missing data: {item['pointer']}",
                )
        for ptr in leaf_pointers(data):
            if ptr not in traced_pointers.get(ap, set()) and ptr not in ignored:
                fail(
                    "UNTRACED_OUTPUT",
                    f"{ap}:{ptr} is neither traced to a claim nor explicitly non-semantic",
                )

    coverage = cap.get("coverage") or {}
    if not isinstance(coverage, dict):
        fail("COVERAGE_SHAPE", "coverage must be mapping")
        coverage = {}
    declared = coverage.get("material_claim_ids")
    if (
        not isinstance(declared, list)
        or set(declared) != material_ids
        or len(declared) != len(material_ids)
    ):
        fail(
            "MATERIAL_COVERAGE", f"declared material ids must equal actual: {sorted(material_ids)}"
        )
    if coverage.get("reviewed_full_source") is not True:
        warn("SOURCE_REVIEW", "full donor coverage review not declared")
    if coverage.get("external_omission_review") != "completed":
        warn("INDEPENDENT_OMISSION_REVIEW", "no completed independent omission review")
    if omission_review:
        try:
            if not reference_verified or not reference_blob:
                fail(
                    "OMISSION_REVIEW_SOURCE",
                    "blind review requires independently matched donor reference",
                )
            else:
                review_path = external_evidence_path(root, omission_review)
                review = json.loads(
                    review_path.read_text(encoding="utf-8"), object_pairs_hook=unique_json_pairs
                )
                if review.get("schema") != "l9.arch-expression.omission-review-local/v1":
                    fail("OMISSION_REVIEW_SCHEMA", "blind reviewer report has unsupported schema")
                if review.get("source_sha256") != digest(reference_blob):
                    fail("OMISSION_REVIEW_DIGEST", "blind reviewer used a different donor digest")
                if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
                    fail("OMISSION_REVIEW_AUTHOR", "reviewer provenance/identity missing")
                findings = review.get("message_findings")
                if not isinstance(findings, list) or [
                    r.get("message_id") for r in findings if isinstance(r, dict)
                ] != list(donor_messages):
                    fail(
                        "OMISSION_REVIEW_INVENTORY",
                        "blind reviewer must account for each donor message in order",
                    )
                else:
                    review_points = blind_points(findings, by_message_coverage, by_id)
                    for item in findings:
                        mid = item["message_id"]
                        entry = by_message_coverage.get(mid, {})
                        assessment = item.get("assessment")
                        if assessment not in {"material", "immaterial"}:
                            fail("OMISSION_REVIEW_ASSESSMENT", f"invalid review assessment: {mid}")
                        if entry.get("assessment") != assessment:
                            fail(
                                "OMISSION_REVIEW_DISAGREEMENT",
                                f"reviewer and capture disagree on materiality of {mid}",
                            )
                        keys = item.get("semantic_keys")
                        if not isinstance(keys, list) or not all(
                            isinstance(k, str) and k for k in keys
                        ):
                            fail(
                                "OMISSION_REVIEW_KEYS", f"invalid semantic key inventory for {mid}"
                            )
                            continue
                        if assessment == "material" and not keys:
                            fail(
                                "OMISSION_REVIEW_KEYS",
                                f"reviewer material message {mid} has no semantic keys",
                            )
                        if assessment == "immaterial" and keys:
                            fail(
                                "OMISSION_REVIEW_KEYS",
                                f"reviewer immaterial message {mid} has material semantic keys",
                            )
                        quote = item.get("evidence_quote")
                        if assessment == "material" and (
                            not isinstance(quote, str)
                            or not quote
                            or quote not in donor_messages[mid]["content"]
                        ):
                            fail(
                                "OMISSION_REVIEW_QUOTE",
                                f"blind source quotation missing/not exact: {mid}",
                            )
                        pack_keys = [
                            by_id[cid].get("semantic_key")
                            for cid in entry.get("claim_ids", [])
                            if cid in by_id
                        ]
                        if Counter(keys) != Counter(pack_keys):
                            fail(
                                "OMISSION_REVIEW_GAP",
                                f"{mid}: reviewer keys {sorted(keys)} != expression {sorted(str(k) for k in pack_keys)}",
                            )
                    review_reconciled = True
        except Exception as exc:
            fail("OMISSION_REVIEW_READ", str(exc))
    if coverage.get("external_omission_review") == "completed" and not review_reconciled:
        warn("OMISSION_REVIEW_UNVERIFIED", "completion declaration is not independently verified")
    independent = cap.get("independent_reconstruction") or {}
    if independent.get("status") not in {"not_run", "compared", "externally_proven"}:
        fail("INDEPENDENT_STATE", "independent reconstruction state invalid")
    if independent.get("status") != "externally_proven":
        warn("INDEPENDENT_RECONSTRUCTION", "independent reconstruction NOT proven")
    else:
        if not independent.get("comparison_ref"):
            fail("INDEPENDENT_PROOF", "externally_proven state missing comparison evidence ref")
        warn(
            "INDEPENDENT_PROOF_UNVERIFIED",
            "external proof and actual reviewer independence cannot be authenticated by this validator",
        )
    unknowns = cap.get("unknowns")
    if not isinstance(unknowns, list):
        fail("UNKNOWN_SHAPE", "unknowns must be list")
        unknowns = []
    for u in unknowns:
        if (
            not isinstance(u, dict)
            or not all(u.get(k) for k in ("id", "question", "owner", "resolution_needed"))
            or not isinstance(u.get("blocking"), bool)
        ):
            fail(
                "UNKNOWN_DETAIL",
                "unknown item must bind id, question, owner, blocking, resolution_needed",
            )
    if any(c.get("disposition") == "unknown" for c in claims) and not unknowns:
        fail("UNKNOWN_MISSING", "unknown claims require explicit unknowns inventory")
    result = {
        "status": "INVALID"
        if errors
        else (
            "MECHANICALLY_CHECKED"
            if (
                reference_verified
                and donor.get("completeness") == "full_declared"
                and can.get("resolution") == "resolved"
            )
            else "PROVISIONAL_CHECKED"
        ),
        "subject": (cap.get("subject") or {}).get("ref"),
        "source_sha256": source_sha,
        "canonical_revision": can.get("revision"),
        "claim_count": len(claim_ids),
        "material_claim_count": len(material_ids),
        "artifact_count": len(artifact_paths),
        "errors": errors,
        "warnings": warnings,
        "source_reference_matched": reference_verified,
        "independent_omission_inventory_reconciled": bool(review_reconciled and not errors),
        "blind_review_points": review_points,
        "assurance_boundary": "Source-reference, structural, quote, digest, message-claim and pointer checks only; operator reference authenticity, donor exhaustiveness, semantic correctness, reviewer independence and L9 admission are NOT mechanically proven",
    }
    return result


def compare(a, b, reference_donor=None, omission_review=None):
    aa = audit(a, reference_donor=reference_donor, omission_review=omission_review)
    bb = audit(b, reference_donor=reference_donor, omission_review=omission_review)
    errors = []
    if reference_donor:
        try:
            external_evidence_path(a, reference_donor)
            external_evidence_path(b, reference_donor)
        except Exception:
            errors.append("reference donor must be outside BOTH candidate packs")
    if omission_review:
        try:
            external_evidence_path(a, omission_review)
            external_evidence_path(b, omission_review)
        except Exception:
            errors.append("blind review must be outside BOTH candidate packs")
    if aa["status"] != "MECHANICALLY_CHECKED" or bb["status"] != "MECHANICALLY_CHECKED":
        errors.append(
            "both packs must bind and pass the same external full donor reference before comparison"
        )
    ac, bc = load_yaml(Path(a) / "capture.yaml"), load_yaml(Path(b) / "capture.yaml")
    if aa.get("source_sha256") != bb.get("source_sha256"):
        errors.append("different original donor source digest")
    if aa.get("canonical_revision") != bb.get("canonical_revision"):
        errors.append("different canonical authority revision")

    def mapped(doc, base):
        result = {}
        for x in doc.get("claims", []):
            if not isinstance(x, dict) or not x.get("material"):
                continue
            key = (x.get("semantic_key"), x.get("disposition"))
            meaning = []
            for e in x.get("expression") or []:
                try:
                    f = safe_member(Path(base), e["path"])
                    d = (
                        load_yaml(f)
                        if f.suffix in {".yaml", ".yml"}
                        else f.read_text(encoding="utf-8")
                    )
                    meaning.append(
                        json.dumps(pointer_get(d, e["pointer"]), sort_keys=True, ensure_ascii=False)
                    )
                except Exception:
                    meaning.append("UNRESOLVED_EXPRESSION")
            signature = (
                x.get("semantic_owner"),
                x.get("decision_basis"),
                normalize_statement(x.get("statement")),
                tuple(sorted(meaning)),
            )
            result.setdefault(key, []).append(signature)
        return {k: sorted(v) for k, v in result.items()}

    left, right = mapped(ac, a), mapped(bc, b)
    missing_a = sorted(set(right) - set(left))
    missing_b = sorted(set(left) - set(right))
    mismatches = sorted(k for k in set(left) & set(right) if left[k] != right[k])
    if missing_a or missing_b or mismatches:
        errors.append(
            "material architecture claim/statement/expression inventories diverge; independent semantic reconciliation required"
        )
    if omission_review and not (
        aa.get("independent_omission_inventory_reconciled")
        and bb.get("independent_omission_inventory_reconciled")
    ):
        errors.append("one or both packs disagree with independent donor omission inventory")
    return {
        "status": "DIVERGED" if errors else "STRUCTURAL_MATCH_REQUIRES_INDEPENDENT_SEMANTIC_AUDIT",
        "errors": errors,
        "missing_in_a": missing_a,
        "missing_in_b": missing_b,
        "different_classification_or_meaning": mismatches,
        "pack_a": aa["status"],
        "pack_b": bb["status"],
        "pack_a_omission_reconciled": aa.get("independent_omission_inventory_reconciled"),
        "pack_b_omission_reconciled": bb.get("independent_omission_inventory_reconciled"),
        "proof_limit": "Matching statements cannot establish semantic equivalence, source authenticity, exhaustive original context, or actual independence; two matching omissions require a separate full-donor omission review",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate")
    v.add_argument("pack")
    v.add_argument(
        "--reference-donor", help="operator-supplied original donor outside candidate pack"
    )
    v.add_argument(
        "--omission-review", help="optional blind reviewer inventory outside candidate pack"
    )
    v.add_argument("--json", action="store_true")
    c = sub.add_parser("compare")
    c.add_argument("pack_a")
    c.add_argument("pack_b")
    c.add_argument("--reference-donor", help="same operator-supplied original donor for both packs")
    c.add_argument("--omission-review", help="optional blind reviewer inventory outside both packs")
    c.add_argument("--json", action="store_true")
    args = p.parse_args()
    try:
        result = (
            audit(
                args.pack,
                reference_donor=args.reference_donor,
                omission_review=args.omission_review,
            )
            if args.command == "validate"
            else compare(
                args.pack_a,
                args.pack_b,
                reference_donor=args.reference_donor,
                omission_review=args.omission_review,
            )
        )
    except Exception as exc:
        result = {
            "status": "INVALID",
            "errors": [{"code": "UNEXPECTED_INPUT", "message": str(exc)}],
        }
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    good = (args.command == "validate" and result["status"] == "MECHANICALLY_CHECKED") or (
        args.command == "compare"
        and result["status"] == "STRUCTURAL_MATCH_REQUIRES_INDEPENDENT_SEMANTIC_AUDIT"
    )
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main())

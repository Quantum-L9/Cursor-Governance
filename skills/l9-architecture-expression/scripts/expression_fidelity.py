#!/usr/bin/env python3
"""Checks that need the capture record, which no compiler reads.

The Semantic Compiler judges a specification. It cannot tell whether a value was decided
or made up, whether an unknown was dropped, or whether a requirement never reached a file
it reads. Those questions are answered here, from ``capture.yaml`` and pinned authority
bytes. Nothing in this module restates a native schema, gate or calculus rule.
"""

from __future__ import annotations

import hashlib
import io
import re
import subprocess
import tarfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from validate_expression import leaf_pointers, load_yaml, pointer_get, safe_member

ROOT_SCHEMAS = {
    "l9.product-topology/v1": "product-topology.yaml",
    "l9.repository-semantics/v1": "repository-spec.yaml",
    "l9.workflow-spec/v1": "workflow-spec.yaml",
}
TOPOLOGY, REPOSITORY, WORKFLOW = ROOT_SCHEMAS.values()
# Choosing one of these is an architectural decision even when every option is canonical.
CHOICES = ("/product/kind", "/product/archetype_ref", "/build/target_binding_refs/")
CONTRACT_KEYS = re.compile(r"/(contracts|[a-z_]*contract_refs?)(/|$)")
VERSIONED_REF = re.compile(r"^(l9\.[a-z0-9.-]+)/[A-Za-z0-9._-]+@[0-9A-Za-z.]+$")
LAW_REF = re.compile(r"^L9-[A-Z0-9-]*[A-Z]-\d{3}$")
# The C parser reads the same YAML several times faster and reports the same positions.
FAST_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
STAND_IN = re.compile(
    r"^(tbd|todo|fixme|placeholder|xxx|to be (determined|decided|defined))\b", re.I
)
DESCRIPTIVE = {
    "schema",
    "id",
    "coordinate",
    "ref",
    "revision",
    "version",
    "name",
    "title",
    "owner",
    "semantic_owner",
    "status",
    "purpose",
    "description",
    "summary",
    "statement",
    "notes",
}


@dataclass
class Finding:
    """One defect or gap, with the party that can fix it and the step to go back to."""

    code: str
    stages: tuple[str, ...]
    owner: str
    detail: str
    artifact: str | None = None
    pointer: str | None = None
    step: int = 5
    repair: str = ""
    basis: str = "capture"

    def record(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "stages": list(self.stages),
            "owner": self.owner,
            "basis": self.basis,
            "artifact": self.artifact,
            "pointer": self.pointer,
            "detail": self.detail,
            "return_to_step": self.step,
            "repair": self.repair,
        }


@dataclass
class Authority:
    """The Foundation ledgers at one exact commit, read from the git object store."""

    root: Path
    revision: str
    blobs: dict[str, str] = field(default_factory=dict)
    documents: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, bytes] = field(default_factory=dict)
    ids: set[str] = field(default_factory=set)

    @classmethod
    def read(cls, root: Path, revision: str) -> Authority | None:
        def git(*args: str) -> bytes | None:
            done = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
            return done.stdout if done.returncode == 0 else None

        listing = git("ls-tree", revision, "semantics/")
        archive = git("archive", "--format=tar", revision, "semantics")
        if listing is None or archive is None:
            return None
        found = cls(root, revision)
        for line in listing.decode().splitlines():
            meta, path = line.split("\t", 1)
            found.blobs[path] = meta.split()[2]
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            for member in tar:
                if member.isfile() and member.name.endswith(".yaml"):
                    raw = tar.extractfile(member).read()  # type: ignore[union-attr]
                    found.raw[member.name] = raw
                    found.documents[member.name] = yaml.load(raw, Loader=FAST_LOADER)
        for document in found.documents.values():
            found.ids.update(identities(document))
        return found

    def cited(self, citation: str) -> Any:
        """The value a ``semantics/<ledger>.yaml#/<pointer>`` citation names."""
        path, _, pointer = citation.partition("#")
        return pointer_get(self.documents[path], pointer)


def identities(node: Any) -> Iterator[str]:
    """Every id a document declares, wherever its ledger keeps them."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("id", "artifact_id", "coordinate") and isinstance(value, str):
                yield value
            if isinstance(key, str) and "/" in key:
                yield key
            yield from identities(value)
    elif isinstance(node, list):
        for item in node:
            yield from identities(item)


@dataclass
class Pack:
    """A candidate pack as the compiler would see it, joined to its capture record."""

    root: Path
    capture: dict[str, Any]
    source: str
    roots: dict[str, Any]
    visible: dict[str, Any]

    def rel(self, name: str) -> str:
        return f"{self.source}/{name}" if self.source else name

    @property
    def claims(self) -> list[dict[str, Any]]:
        return [c for c in self.capture.get("claims") or [] if isinstance(c, dict)]

    @property
    def artifacts(self) -> dict[str, dict[str, Any]]:
        found = self.capture.get("artifacts") or []
        return {a["path"]: a for a in found if isinstance(a, dict) and a.get("path")}

    @property
    def realization(self) -> dict[str, Any]:
        block = self.capture.get("realization")
        return block if isinstance(block, dict) else {}


class PackError(ValueError):
    """The pack cannot be read as one candidate source root."""


def open_pack(root: Path) -> Pack:
    capture = load_yaml(safe_member(root, "capture.yaml"))
    if not isinstance(capture, dict):
        raise PackError("capture.yaml must be a mapping")
    found: dict[str, dict[str, Any]] = {}
    for artifact in capture.get("artifacts") or []:
        path = artifact.get("path") if isinstance(artifact, dict) else None
        if not isinstance(path, str) or not path.endswith((".yaml", ".yml")):
            continue
        try:
            document = load_yaml(safe_member(root, path))
        except (OSError, ValueError, yaml.YAMLError):
            continue  # the capture validator already reports an unreadable artifact
        name = ROOT_SCHEMAS.get(document.get("schema")) if isinstance(document, dict) else None
        if name or Path(path).name in ROOT_SCHEMAS.values():
            # A root file with a wrong schema id is still that root; the compiler refuses it.
            found.setdefault(str(Path(path).parent), {})[name or Path(path).name] = document
            if name and Path(path).name != name:
                raise PackError(f"{path} declares {document['schema']}; name it {name}")
    if len(found) > 1:
        raise PackError(f"one source root per pack; native roots found in {sorted(found)}")
    where = next(iter(found), ".")
    source = "" if where == "." else where
    pack = Pack(root, capture, source, next(iter(found.values()), {}), {})
    pack.visible = {pack.rel(name): document for name, document in pack.roots.items()}
    for path in authoritative_paths(pack.roots.get(REPOSITORY)):
        try:
            pack.visible.setdefault(pack.rel(path), load_yaml(safe_member(root, pack.rel(path))))
        except (OSError, ValueError, yaml.YAMLError):
            continue  # the compiler names a missing or unreadable authoritative source
    return pack


def authoritative_paths(repository: Any) -> list[str]:
    surfaces = (repository or {}).get("source_surfaces") if isinstance(repository, dict) else None
    declared = (surfaces or {}).get("authoritative") if isinstance(surfaces, dict) else None
    paths: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("path"), str):
                paths.append(node["path"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(declared)
    return list(dict.fromkeys(paths))


SEMANTIC, NATIVE = "semantic_expression", "compiler_input_compatibility"


def check_decisions(
    pack: Pack, authority: Authority | None, baseline: Path | None
) -> tuple[list[Finding], list[dict[str, str]]]:
    """Every value the compiler reads was decided, or is excluded for a reason that holds."""
    findings: list[Finding] = []
    review: list[dict[str, str]] = []
    evidence = Evidence.gather(pack, authority, baseline)
    support: dict[tuple[str, str], set[str]] = {}
    for claim in pack.claims:
        for target in claim.get("expression") or []:
            if isinstance(target, dict):
                key = (str(target.get("path")), str(target.get("pointer")))
                support.setdefault(key, set()).add(str(claim.get("disposition")))
    for path, document in pack.visible.items():
        artifact = pack.artifacts.get(path)
        if artifact is None:
            findings.append(
                Finding(
                    "UNCAPTURED_COMPILER_INPUT",
                    (SEMANTIC,),
                    "expression",
                    "the compiler reads this file but the capture record does not list it",
                    path,
                    step=6,
                    repair="add it to artifacts and trace its values to claims",
                )
            )
            continue
        excluded = {
            str(item.get("pointer")): str(item.get("reason") or "")
            for item in artifact.get("non_semantic_pointers") or []
            if isinstance(item, dict)
        }
        for pointer in leaf_pointers(document):
            dispositions = support.get((path, pointer), set())
            if pointer == "/schema" or "converged" in dispositions:
                continue
            value = pointer_get(document, pointer)
            if dispositions:
                findings.append(
                    Finding(
                        "UNAUTHORIZED_DECISION",
                        (SEMANTIC,),
                        "expression",
                        f"{value!r} rests only on {sorted(dispositions)} claims",
                        path,
                        pointer,
                        step=3,
                        repair="get it accepted, or remove it and record the open question",
                    )
                )
                continue
            if pointer not in excluded:
                continue  # UNTRACED_OUTPUT is the capture validator's finding
            problem = evidence.problem(path, pointer, value, excluded[pointer])
            if problem:
                findings.append(
                    Finding(
                        "FABRICATED_OR_UNPROVEN_VALUE",
                        (SEMANTIC,),
                        "expression",
                        f"{value!r} is excluded from tracing, but {problem}",
                        path,
                        pointer,
                        step=5,
                        repair="trace it to an accepted claim, or give an exclusion that holds",
                    )
                )
            elif not excluded[pointer].startswith(("derived:", "unknown:")):
                review.append({"artifact": path, "pointer": pointer, "reason": excluded[pointer]})
    return findings, review


@dataclass
class Evidence:
    """The real bytes an exclusion from tracing is checked against."""

    authority: Authority | None
    baseline: dict[str, Any] | None
    digests: set[str]

    @classmethod
    def gather(cls, pack: Pack, authority: Authority | None, baseline: Path | None) -> Evidence:
        files = (p for p in pack.root.rglob("*") if p.is_file())
        before = None
        if baseline is not None:
            before = {
                pack.rel(p.relative_to(baseline).as_posix()): load_yaml(p)
                for p in baseline.rglob("*.yaml")
                if pack.rel(p.relative_to(baseline).as_posix()) in pack.visible
            }
        return cls(authority, before, {hashlib.sha256(p.read_bytes()).hexdigest() for p in files})

    def problem(self, path: str, pointer: str, value: Any, reason: str) -> str | None:
        """Why an exclusion does not hold, or None."""
        if pointer.startswith(CHOICES):
            return "choosing a kind, archetype or target binding is a decision and needs a claim"
        kind, _, detail = reason.partition(":")
        detail = detail.strip()
        if kind == "canonical":
            if self.authority is None:
                return "no authority was supplied to check the citation"
            try:
                cited = self.authority.cited(detail)
            except (KeyError, IndexError, ValueError, TypeError):
                return f"{detail!r} names nothing at {self.authority.revision[:12]}"
            holds = value in cited if isinstance(cited, list) else value == cited
            return None if holds else f"{detail} says {cited!r}"
        if kind == "derived":
            known = str(value).removeprefix("sha256:") in self.digests
            return None if known else "it is no pack file's digest"
        if kind == "unknown":
            declared = pointer.startswith("/unknowns/") or str(value).casefold() == "unknown"
            return None if declared else "it states a value, not an unknown"
        if kind == "baseline":
            if self.baseline is None:
                return "no baseline was supplied to compare with"
            try:
                before = pointer_get(self.baseline[path], pointer)
            except (KeyError, IndexError, ValueError):
                return "the baseline has no such value"
            return None if before == value else f"the baseline says {before!r}"
        if kind == "coordinate":
            named = isinstance(value, int | str) and not isinstance(value, bool)
            valid = named and not re.search(r"\s", str(value))
            return None if valid else "it is not a name or version"
        return (
            "its reason has no checkable class (canonical, derived, unknown, baseline, coordinate)"
        )


def check_requirements(pack: Pack) -> list[Finding]:
    """No accepted requirement stays in a file the compiler never opens."""
    exempt = {
        str(item.get("claim_id"))
        for item in pack.realization.get("non_executable_claims") or []
        if isinstance(item, dict) and str(item.get("reason") or "").strip()
    }
    return [
        Finding(
            "REQUIREMENT_NOT_COMPILER_VISIBLE",
            (SEMANTIC,),
            "expression",
            f"accepted claim {claim.get('id')} ({claim.get('semantic_key')}) reaches no file the "
            "compiler reads",
            "capture.yaml",
            step=5,
            repair="express it in a root or an authoritative source, or list it with a reason "
            "under realization.non_executable_claims",
        )
        for claim in pack.claims
        if claim.get("material") is True
        and claim.get("disposition") == "converged"
        and claim.get("id") not in exempt
        and not any(
            isinstance(t, dict) and t.get("path") in pack.visible
            for t in claim.get("expression") or []
        )
    ]


def check_unknowns(pack: Pack) -> list[Finding]:
    """Open questions survive into the roots, and the roots add none of their own."""
    findings: list[Finding] = []
    both = (SEMANTIC, NATIVE)
    captured = {
        str(u.get("id")): u for u in pack.capture.get("unknowns") or [] if isinstance(u, dict)
    }
    declared: dict[str, str] = {}
    for name, document in pack.roots.items():
        block = document.get("unknowns") if isinstance(document, dict) else None
        block = block if isinstance(block, dict) else {}
        listed = [*(block.get("material") or []), *(block.get("non_material") or [])]
        for index, entry in enumerate(block.get("material") or []):
            ident = str(entry.get("id")) if isinstance(entry, dict) else str(entry)
            declared[ident] = pack.rel(name)
            pointer = f"/unknowns/material/{index}"
            findings.append(
                Finding(
                    "MATERIAL_UNKNOWN",
                    both,
                    "architecture",
                    f"open question {ident}",
                    pack.rel(name),
                    pointer,
                    step=3,
                    repair="only an accepted decision closes it; do not fill in a value",
                )
            )
            if ident not in captured:
                findings.append(
                    Finding(
                        "UNKNOWN_NOT_CAPTURED",
                        (SEMANTIC,),
                        "expression",
                        f"{ident} is not in the capture record's unknowns",
                        pack.rel(name),
                        pointer,
                        step=6,
                        repair="record its question, owner and resolution",
                    )
                )
        for pointer in leaf_pointers(document):
            value = pointer_get(document, pointer)
            if not isinstance(value, str) or pointer.startswith("/unknowns/"):
                continue
            if STAND_IN.match(value.strip()):
                findings.append(
                    Finding(
                        "PLACEHOLDER_VALUE",
                        both,
                        "expression",
                        f"{value!r} stands in for a value",
                        pack.rel(name),
                        pointer,
                        step=3,
                        repair="state the open question instead",
                    )
                )
            elif value.strip().casefold() == "unknown" and not listed:
                findings.append(
                    Finding(
                        "UNKNOWN_ERASED",
                        both,
                        "expression",
                        "the value is Unknown but the root lists no unknowns",
                        pack.rel(name),
                        pointer,
                        step=3,
                        repair="restore the open question in unknowns",
                    )
                )
    findings.extend(
        Finding(
            "UNKNOWN_ERASED",
            both,
            "expression",
            f"blocking unknown {ident} is in the capture record but in no root",
            "capture.yaml",
            step=5,
            repair="carry it into unknowns.material of the root it affects",
        )
        for ident, unknown in captured.items()
        if unknown.get("blocking") is True and ident not in declared and pack.roots
    )
    return findings


def check_references(
    pack: Pack, authority: Authority
) -> tuple[list[Finding], list[dict[str, str]]]:
    """References the compiler accepts unread: each must name something that exists.

    A namespace with registered ids is a closed set, so a miss is a wrong reference. A
    namespace nothing registers (global capabilities today) cannot be looked up by anyone,
    so a miss there is reported for its owner and does not fail the pack.
    """
    findings: list[Finding] = []
    unregistered: list[dict[str, str]] = []
    local = {i for document in pack.visible.values() for i in identities(document)}
    namespaces = {i.rsplit("/", 1)[0] for i in authority.ids if "/" in i}
    for path, document in pack.visible.items():
        for pointer in leaf_pointers(document):
            value = pointer_get(document, pointer)
            if not isinstance(value, str) or pointer == "/schema":
                continue
            match = VERSIONED_REF.match(value)
            contract = bool(CONTRACT_KEYS.search(pointer)) and not re.search(r"\s", value)
            if not (match or contract or LAW_REF.match(value)) or value in local | authority.ids:
                continue
            closed = contract or not match or match.group(1) in namespaces
            if not closed:
                unregistered.append({"artifact": path, "pointer": pointer, "ref": value})
                continue
            findings.append(
                Finding(
                    "UNRESOLVED_REFERENCE",
                    (NATIVE,),
                    "expression",
                    f"{value} is declared neither in this pack nor in "
                    f"Quantum-L9/.github@{authority.revision[:12]}",
                    path,
                    pointer,
                    step=4,
                    basis="authority",
                    repair="use the registered id, or declare the contract in an authoritative "
                    "source of this product",
                )
            )
    return findings, unregistered


def check_behavior(pack: Pack) -> list[Finding]:
    """Contracts say something typed, and every public operation has an acceptance case."""
    findings: list[Finding] = []
    topology, repository = pack.roots.get(TOPOLOGY) or {}, pack.roots.get(REPOSITORY) or {}
    operations = [str(entry.get("id")) for entry in public_operations(topology)]
    exercised = {
        str(pointer_get(document, pointer))
        for path, document in pack.visible.items()
        if isinstance(document, dict) and ("fixture_cases" in document or "witnesses" in document)
        for pointer in leaf_pointers(document)
        if pointer.endswith("/operation")
    }
    findings.extend(
        Finding(
            "OPERATION_WITHOUT_ACCEPTANCE_CASE",
            (NATIVE,),
            "expression",
            f"no fixture case exercises {operation}",
            pack.rel(TOPOLOGY),
            "/interfaces",
            step=5,
            repair="add positive and adversarial cases from accepted decisions",
        )
        for operation in operations
        if operation not in exercised
    )
    for path, document in pack.visible.items():
        name = path.removeprefix(f"{pack.source}/") if pack.source else path
        role = surface_role(repository, name)
        if (
            "contract" not in role
            or name in ROOT_SCHEMAS.values()
            or not isinstance(document, dict)
        ):
            continue
        if not set(document) - DESCRIPTIVE:
            findings.append(
                Finding(
                    "PROSE_ONLY_CONTRACT",
                    (NATIVE,),
                    "expression",
                    "the contract declares only its identity and a description",
                    path,
                    step=5,
                    repair="state its typed inputs, outputs, conditions and failures",
                )
            )
    product = (topology.get("product") or {}).get("id")
    binding = repository.get("product_binding")
    workflow = (pack.roots.get(WORKFLOW) or {}).get("workflow")
    for name, pointer, holder in (
        (REPOSITORY, "/product_binding/product_ref", binding),
        (WORKFLOW, "/workflow/product_ref", workflow),
    ):
        named = holder.get("product_ref") if isinstance(holder, dict) else None
        if product and named and named != product:
            findings.append(
                Finding(
                    "IDENTITY_MISMATCH",
                    (NATIVE,),
                    "expression",
                    f"names product {named}; the topology is {product}",
                    pack.rel(name),
                    pointer,
                    step=5,
                    repair="name the product the topology identifies",
                )
            )
    return findings


def public_operations(topology: dict[str, Any]) -> list[dict[str, Any]]:
    """What a consumer can call: Gate actions of a node, programmatic surfaces of a dependency."""
    interfaces = topology.get("interfaces")
    interfaces = interfaces if isinstance(interfaces, dict) else {}
    groups = (interfaces.get("actions"), interfaces.get("public_programmatic_surfaces"))
    return [entry for group in groups for entry in group or [] if isinstance(entry, dict)]


def surface_role(repository: dict[str, Any], path: str) -> str:
    surfaces = (repository.get("source_surfaces") or {}).get("authoritative") or {}
    groups = surfaces.values() if isinstance(surfaces, dict) else [surfaces]
    for entry in (e for group in groups if isinstance(group, list) for e in group):
        if isinstance(entry, dict) and entry.get("path") == path:
            return str(entry.get("semantic_role") or "")
    return ""


def atoms(node: Any, prefix: str = "") -> dict[tuple[str, str], str]:
    """Leaf meaning keyed without list positions, so moving an item is not losing it."""
    found: dict[tuple[str, str], str] = {}

    def walk(value: Any, stable: str, pointer: str) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                walk(item, f"{stable}/{key}", f"{pointer}/{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                ident = next(
                    (
                        str(item[k])
                        for k in ("id", "path", "port_ref", "adapter_ref", "ref")
                        if isinstance(item, dict) and k in item
                    ),
                    "*",
                )
                walk(item, f"{stable}/[{ident}]", f"{pointer}/{index}")
        else:
            found[(stable, repr(value))] = pointer

    walk(node, prefix, prefix)
    return found


def check_baseline(pack: Pack, baseline: Path) -> list[Finding]:
    """An existing product keeps every meaning no accepted claim removed or changed."""
    findings: list[Finding] = []
    accepted = {
        str(c.get("id"))
        for c in pack.claims
        if c.get("disposition") == "converged" and c.get("material")
    }
    accounted = [
        (str(item.get("artifact")), str(item.get("pointer")))
        for item in pack.realization.get("baseline_changes") or []
        if isinstance(item, dict) and str(item.get("claim_id")) in accepted
    ]
    current = {n: load_yaml(baseline / n) for n in pack.roots if (baseline / n).is_file()}
    # A new revision replaces the old label wherever it is cited; that is not lost meaning.
    labels = {repr((d.get("provenance") or {}).get("current_revision")) for d in current.values()}
    for name, before in current.items():
        after = pack.roots[name]
        kept = atoms(after)
        for (stable, value), pointer in atoms(before).items():
            derived = value in labels or value.strip("'").startswith("sha256:")
            if (stable, value) in kept or derived:
                continue
            if any(
                artifact == name and (pointer == p or pointer.startswith(f"{p}/"))
                for artifact, p in accounted
            ):
                continue
            findings.append(
                Finding(
                    "BASELINE_MEANING_LOST",
                    (SEMANTIC,),
                    "expression",
                    f"the existing product states {value} at {pointer}; the candidate does not",
                    pack.rel(name),
                    pointer,
                    step=3,
                    basis="baseline",
                    repair="restore it, or list it under realization.baseline_changes with the "
                    "accepted claim that changes it",
                )
            )
        old, new = ((d.get("provenance") or {}).get("current_revision") for d in (before, after))
        if before != after and old == new:
            findings.append(
                Finding(
                    "REVISION_NOT_ADVANCED",
                    (NATIVE,),
                    "expression",
                    f"the content changed but the revision is still {old}",
                    pack.rel(name),
                    "/provenance/current_revision",
                    step=6,
                    repair="name a new revision",
                )
            )
        identity = [(d.get("product") or {}).get("id") for d in (before, after)]
        if name == TOPOLOGY and identity[0] != identity[1]:
            findings.append(
                Finding(
                    "IDENTITY_MISMATCH",
                    (SEMANTIC,),
                    "expression",
                    f"the baseline is {identity[0]}, the candidate is {identity[1]}",
                    pack.rel(name),
                    "/product/id",
                    step=5,
                    repair="keep the product identity",
                )
            )
    return findings


def rebind(root: Path) -> dict[str, Any]:
    """Recompute digests the pack derives from its own files. Changes no other byte.

    A digest is derived, so recomputing it decides nothing. Whether the changed file still
    says what its claims say is a different question; those claims are returned for review.
    """
    pack = open_pack(root)
    coordinates: dict[str, str] = {}
    for document in pack.visible.values():
        for entry in mappings(document):
            if isinstance(entry.get("coordinate"), str) and isinstance(entry.get("path"), str):
                coordinates[entry["coordinate"]] = entry["path"]
    changed: dict[str, list[str]] = {}

    def bind(path: str) -> bool:
        target = safe_member(root, path)
        text = target.read_text(encoding="utf-8")
        edits = digest_edits(root, pack, path, text, coordinates)
        for start, end, value, pointer in sorted(edits, reverse=True):
            text = text[:start] + value + text[end:]
            changed.setdefault(path, []).append(pointer)
        if edits:
            target.write_text(text, encoding="utf-8")
        return bool(edits)

    # A digest can name a file that itself holds digests, so repeat until nothing moves.
    for _ in range(len(pack.visible) + 1):
        if not any([bind(path) for path in pack.visible]):
            break
    else:
        raise PackError("digest bindings form a cycle; no order satisfies them")
    bind("capture.yaml")
    touched = set(changed) - {"capture.yaml"}
    return {
        "rebound": {path: sorted(set(pointers)) for path, pointers in changed.items()},
        "review_claims": sorted(
            str(c.get("id"))
            for c in pack.claims
            if any(
                isinstance(t, dict) and (t.get("path") in touched or stale(pack, t))
                for t in c.get("expression") or []
            )
        ),
    }


def stale(pack: Pack, target: dict[str, Any]) -> bool:
    """The capture record's digest for this artifact did not match its bytes before rebinding."""
    artifact = pack.artifacts.get(str(target.get("path"))) or {}
    try:
        raw = safe_member(pack.root, str(target.get("path"))).read_bytes()
    except (OSError, ValueError):
        return True
    return artifact.get("sha256") != hashlib.sha256(raw).hexdigest()


def mappings(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from mappings(value)
    elif isinstance(node, list):
        for item in node:
            yield from mappings(item)


def digest_edits(
    root: Path, pack: Pack, path: str, text: str, coordinates: dict[str, str]
) -> list[tuple[int, int, str, str]]:
    """Spans of ``path`` whose digest differs from the file it names."""
    edits: list[tuple[int, int, str, str]] = []
    capture = path == "capture.yaml"

    def walk(node: yaml.Node, pointer: str) -> None:
        if isinstance(node, yaml.SequenceNode):
            for index, item in enumerate(node.value):
                walk(item, f"{pointer}/{index}")
        if not isinstance(node, yaml.MappingNode):
            return
        fields = {key.value: value for key, value in node.value}
        for key, value in fields.items():
            walk(value, f"{pointer}/{key}")
        slot = fields.get("sha256" if capture else "digest")
        if not isinstance(slot, yaml.ScalarNode):
            return
        named = next(
            (
                fields[k].value
                for k in ("path", "source_path", "ref", "artifact")
                if isinstance(fields.get(k), yaml.ScalarNode)
            ),
            None,
        )
        if capture:
            relative = (
                named if named in pack.artifacts and pointer.startswith("/artifacts/") else None
            )
        else:
            local = coordinates.get(str(named), named)
            relative = pack.rel(str(local)) if local else None
        try:
            raw = safe_member(root, relative).read_bytes()
        except (OSError, ValueError, TypeError):
            return  # not a file of this pack: an external digest is evidence, never recomputed
        value = ("" if capture else "sha256:") + hashlib.sha256(raw).hexdigest()
        if slot.value != value:
            edits.append((slot.start_mark.index, slot.end_mark.index, value, pointer))

    composed = yaml.compose(text, Loader=FAST_LOADER)
    if composed is not None:
        walk(composed, "")
    return edits

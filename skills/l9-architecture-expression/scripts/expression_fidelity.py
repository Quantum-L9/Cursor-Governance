#!/usr/bin/env python3
"""Checks that need the capture record, which no compiler reads.

The Semantic Compiler judges a specification. It cannot tell whether a value was decided
or made up, whether an unknown was dropped, or whether a requirement never reached a file
it reads. Those questions are answered here, from ``capture.yaml`` and pinned authority
bytes. Nothing in this module restates a native schema, gate or calculus rule.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import os
import posixpath
import re
import subprocess
import tarfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from declared_symbols import Symbols, entries, mappings, table
from law_chain import Laws
from validate_expression import load_json, load_yaml, pointer_get, safe_member

ROOT_SCHEMAS = {
    "l9.product-topology/v1": "product-topology.yaml",
    "l9.repository-semantics/v1": "repository-spec.yaml",
    "l9.workflow-spec/v1": "workflow-spec.yaml",
}
TOPOLOGY, REPOSITORY, WORKFLOW = ROOT_SCHEMAS.values()
CATALOG = "contracts/compiler-core.yaml"  # read by the compiler whenever it exists
SEMANTIC, NATIVE = "semantic_expression", "compiler_input_compatibility"
# Names a consumer will type or cite. Coining one binds other people, so it is shown first.
PUBLIC_NAMES = ("/product/", "/interfaces/", "/capabilities/", "/contracts/", "/packaging/")
# Choosing one of these is an architectural decision even when every option is canonical.
CHOICES = ("/product/kind", "/product/archetype_ref", "/build/target_binding_refs/")
CONTRACT_KEY = re.compile(r"(^|_)contracts?(_refs?)?$")
SCOPED_REF = re.compile(r"^(l9\.[a-z0-9.-]+)/[A-Za-z0-9._/-]+(@[0-9A-Za-z.]+)?$")
LAW_REF = re.compile(r"^[A-Z][A-Z0-9]*(-[A-Z0-9]+)*-\d{3}$")
NAMING_KEY = re.compile(
    r"(^|_)(id|name|version|revision|path|ref|package|coordinate|role|input|output)s?$"
)
STAND_IN = re.compile(
    r"^(tbd|todo|fixme|placeholder|xxx|to be (determined|decided|defined))\b", re.I
)
NUMBER = re.compile(r"\d+(?:\.\d+)*")
QUANTITY = re.compile(r"^[<>=~!^ ]*-?\d+(\.\d+)*$")  # a bare number, version or version bound
DECLARING_KEYS = ("id", "$id", "artifact_id", "coordinate", "port_ref", "adapter_ref")
DESCRIPTIVE = {
    "$id",
    "$schema",
    "coordinate",
    "description",
    "id",
    "name",
    "notes",
    "owner",
    "purpose",
    "ref",
    "revision",
    "schema",
    "semantic_owner",
    "statement",
    "status",
    "summary",
    "title",
    "version",
}
# The C parser reads the same YAML several times faster and reports the same positions.
FAST_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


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
    rule: dict[str, Any] | None = None

    def record(self) -> dict[str, Any]:
        quoted = {"rule": self.rule} if self.rule else {}
        return {
            **quoted,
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


class PackError(ValueError):
    """The pack cannot be read as one candidate source root."""


def git(root: Path, *args: str) -> bytes | None:
    """Git about ``root`` only: inherited GIT_* variables could answer for another repository."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, env=env)
    return done.stdout if done.returncode == 0 else None


@dataclass
class Authority:
    """The Foundation ledgers at one exact commit, read from the git object store."""

    revision: str
    blobs: dict[str, str] = field(default_factory=dict)
    documents: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, bytes] = field(default_factory=dict)
    ids: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)

    @classmethod
    def read(cls, root: Path, revision: str) -> Authority | None:
        listing = git(root, "ls-tree", "-r", revision, "semantics/")
        archive = git(root, "archive", "--format=tar", revision, "semantics")
        if not listing or archive is None:
            return None
        found = cls(revision)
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
            for entry in mappings(document):
                found.names.update(k for k in entry if isinstance(k, str))
                found.ids.update(
                    entry[k] for k in ("id", "artifact_id") if isinstance(entry.get(k), str)
                )
            found.names.update(v for _, v in leaves(document) if isinstance(v, str))
        return found

    def cited(self, citation: str) -> Any:
        """The value a ``semantics/<ledger>.yaml#/<pointer>`` citation names."""
        path, _, pointer = citation.partition("#")
        return pointer_get(self.documents[path], pointer)

    def supports(self, citation: str, value: Any) -> str | None:
        """Why the citation does not establish ``value``, or None when it does."""
        try:
            cited = self.cited(citation)
        except (KeyError, IndexError, ValueError, TypeError):
            return f"{citation!r} names nothing at {self.revision[:12]}"
        holds = value in cited if isinstance(cited, list) else value == cited
        return None if holds else f"{citation} says {cited!r}"


def leaves(node: Any, pointer: str = "") -> Iterator[tuple[str, Any]]:
    """Every scalar and every empty container, with its JSON pointer."""
    if isinstance(node, dict) and node:
        for key, value in node.items():
            token = str(key).replace("~", "~0").replace("/", "~1")
            yield from leaves(value, f"{pointer}/{token}")
    elif isinstance(node, list) and node:
        for index, value in enumerate(node):
            yield from leaves(value, f"{pointer}/{index}")
    else:
        yield pointer or "/", node


def sequences(node: Any, pointer: str = "") -> Iterator[tuple[str, list[str]]]:
    """Every list of two or more different words, whose order may be a decision."""
    if isinstance(node, dict):
        for key, value in node.items():
            token = str(key).replace("~", "~0").replace("/", "~1")
            yield from sequences(value, f"{pointer}/{token}")
    elif isinstance(node, list):
        if len(node) > 1 and all(isinstance(item, str) for item in node):
            yield pointer, node
        for index, value in enumerate(node):
            yield from sequences(value, f"{pointer}/{index}")


def reordered(items: list[str], text: str) -> bool:
    """Whether the text names every item, in another order."""
    words = [item.strip().casefold() for item in items]
    places = [text.find(word) for word in words]
    return all(words) and -1 not in places and places != sorted(places)


def accepted_claims(pack: Pack) -> set[str]:
    return {
        str(c.get("id"))
        for c in pack.claims
        if c.get("disposition") == "converged" and c.get("material") is True
    }


class Source:
    """One source root, read exactly as the compiler would find it.

    Anything the compiler could read differently from this skill is a problem, not a skip:
    duplicate keys, links, unnormalized paths and formats whose values cannot be traced.

    A JSON file is ``opaque`` until the capture record lists it, because only then are its values
    traced. What it declares counts either way: the compiler reads its identifiers like YAML ones.
    """

    def __init__(self, base: Path) -> None:
        self.base = base
        self.roots: dict[str, Any] = {}
        self.visible: dict[str, Any] = {}
        self.json: dict[str, Any] = {}
        self.opaque: set[str] = set()
        self.problems: list[tuple[str, str]] = []
        for path in sorted(base.rglob("*")):
            if path.is_symlink():
                self.problems.append((path.relative_to(base).as_posix(), "it is a symbolic link"))
        for name in (*ROOT_SCHEMAS.values(), CATALOG):
            if (base / name).is_file():
                self.read(name)
        self.roots = {n: self.visible.get(n) for n in ROOT_SCHEMAS.values() if (base / n).is_file()}
        for declared in self.declared():
            self.locate(declared)

    def declared(self) -> list[str]:
        surfaces = table(self.roots.get(REPOSITORY), "source_surfaces").get("authoritative")
        return list(
            dict.fromkeys(e["path"] for e in mappings(surfaces) if isinstance(e.get("path"), str))
        )

    def locate(self, path: str) -> None:
        plain = path.rstrip("/")
        if (
            not plain
            or plain.startswith("/")
            or "\\" in plain
            or posixpath.normpath(plain) != plain
        ):
            self.problems.append((path, "the path is not a plain relative path"))
        elif plain.startswith("..") or not (self.base / plain).exists():
            if plain.startswith(".."):
                self.problems.append((path, "the path leaves the source root"))
        elif (self.base / plain).is_dir():
            for member in sorted(p for p in (self.base / plain).rglob("*") if p.is_file()):
                self.read(member.relative_to(self.base).as_posix())
        else:
            self.read(plain)

    def read(self, path: str) -> None:
        if path in self.visible or path in self.opaque:
            return
        if not path.endswith((".yaml", ".yml")):
            self.opaque.add(path)
            if path.endswith(".json"):
                # One that does not read one way only declares nothing, and stays opaque.
                with contextlib.suppress(OSError, ValueError, RecursionError):
                    self.json[path] = load_json(self.base / path)
            return
        try:
            self.visible[path] = load_yaml(self.base / path)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            self.problems.append((path, f"it does not read one way only: {exc}"))


@dataclass
class Pack:
    """A candidate pack as the compiler would see it, joined to its capture record."""

    root: Path
    capture: dict[str, Any]
    source: str
    contents: Source | None

    def rel(self, name: str) -> str:
        return f"{self.source}/{name}" if self.source else name

    @property
    def roots(self) -> dict[str, Any]:
        return self.contents.roots if self.contents else {}

    @property
    def declared(self) -> dict[str, Any]:
        """Every document the compiler reads and this check can parse, traced or not."""
        contents = self.contents
        documents = {**contents.visible, **contents.json} if contents else {}
        return {self.rel(name): document for name, document in documents.items()}

    @property
    def visible(self) -> dict[str, Any]:
        """The documents whose values are traced: all YAML, and the JSON the capture lists."""
        yaml_only = {self.rel(name) for name in self.contents.visible} if self.contents else set()
        traced = yaml_only | set(self.artifacts)
        return {path: document for path, document in self.declared.items() if path in traced}

    @property
    def topology(self) -> dict[str, Any]:
        return table(self.roots.get(TOPOLOGY))

    @property
    def repository(self) -> dict[str, Any]:
        return table(self.roots.get(REPOSITORY))

    @property
    def claims(self) -> list[dict[str, Any]]:
        return entries(self.capture.get("claims"))

    @property
    def artifacts(self) -> dict[str, dict[str, Any]]:
        return {str(a.get("path")): a for a in entries(self.capture.get("artifacts"))}

    def laws(self) -> Laws:
        """The laws of the product, their witnesses and the operations those run."""
        operations = {str(o.get("id")) for o in public_operations(self.topology)}
        return Laws(self.visible, self.root / self.source, self.repository, operations)

    @property
    def realization(self) -> dict[str, Any]:
        return table(self.capture, "realization")


def open_pack(root: Path) -> Pack:
    capture = load_yaml(safe_member(root, "capture.yaml"))
    if not isinstance(capture, dict):
        raise PackError("capture.yaml must be a mapping")
    homes = {
        p.parent.relative_to(root).as_posix()
        for name in ROOT_SCHEMAS.values()
        for p in root.rglob(name)
        if p.relative_to(root).parts[0] != "sources"  # donor material, never compiler input
    }
    for artifact in entries(capture.get("artifacts")):
        path = str(artifact.get("path"))
        if not path.endswith((".yaml", ".yml")):
            continue
        try:
            document = load_yaml(safe_member(root, path))
        except (OSError, ValueError, yaml.YAMLError):
            continue  # the capture validator reports it, and so does Source when it is input
        name = ROOT_SCHEMAS.get(str(table(document).get("schema")))
        if name and Path(path).name != name:
            raise PackError(f"{path} declares a native root schema; name it {name}")
    if len(homes) > 1:
        raise PackError(f"one source root per pack; native roots found in {sorted(homes)}")
    if not homes:
        return Pack(root, capture, "", None)
    source = homes.pop()
    source = "" if source == "." else source
    return Pack(root, capture, source, Source(root / source))


def check_files(pack: Pack, baseline: Source | None, review: Review) -> list[Finding]:
    """No file in the pack goes unmentioned: a forgotten contract is a lost one."""
    findings: list[Finding] = []

    def fail(code: str, detail: str, path: str, repair: str) -> None:
        findings.append(
            Finding(code, (SEMANTIC,), "expression", detail, path, step=6, repair=repair)
        )

    if not pack.claims:
        fail(
            "NOTHING_CAPTURED",
            "the capture record holds no claim, so nothing was checked",
            "capture.yaml",
            "capture the donor's decisions before qualifying",
        )
    for path in pack.artifacts:
        if path.startswith("sources/") and Path(path).name in ROOT_SCHEMAS.values():
            fail(
                "NATIVE_ROOT_UNDER_SOURCES",
                "sources/ holds donor material, which no compiler reads",
                path,
                "move the source root out of sources/",
            )
    contents = pack.contents
    seen = {"capture.yaml", "README.md"}
    donor = table(pack.capture, "source")
    if donor.get("accessibility") == "bundled":  # only then is the path read as the donor
        seen.add(str(donor.get("path")))
    seen |= {*pack.artifacts, *pack.visible, *map(pack.rel, contents.opaque if contents else ())}
    for file in sorted(p for p in pack.root.rglob("*") if p.is_file() and not p.is_symlink()):
        path = file.relative_to(pack.root).as_posix()
        if path in seen:
            continue
        before = baseline.base / path.removeprefix(pack.rel("")) if baseline else None
        if before and before.is_file() and before.read_bytes() == file.read_bytes():
            continue
        kind = file.suffix.lower()
        if kind in (".yaml", ".yml", ".json") and not path.startswith("sources/"):
            first = f"rename it to end in {kind}, " if kind != file.suffix else ""
            if kind == ".json":  # one nobody declares is no compiler input
                first += "declare it in source_surfaces or rewrite it as YAML and declare that, "
            fail(
                "UNLISTED_FILE",
                "the capture record does not list this file, so nobody checked it",
                path,
                f"{first}add it to artifacts and trace it, or remove it",
            )
        else:
            review.add("files_the_capture_does_not_list", path)
    return findings


def check_inputs(pack: Pack, baseline: Source | None, review: Review) -> list[Finding]:
    """Everything the compiler reads is captured, and reads the same way here as there."""
    cut = {k for e in mappings(pack.capture) for k in e if isinstance(k, str) and " " in k}
    findings = [
        Finding(
            "CAPTURE_TEXT_CUT",
            (SEMANTIC,),
            "expression",
            f"unquoted text was split at a comma or colon; {key!r} became a key",
            "capture.yaml",
            step=6,
            repair="quote the whole sentence",
        )
        for key in sorted(cut)
    ]
    findings += check_files(pack, baseline, review)
    contents = pack.contents
    base = contents.base if contents else None
    findings += [
        Finding(
            "LINK_IN_PACK",
            (SEMANTIC,),
            "expression",
            "a symbolic link can change what the pack says without changing the pack",
            path.relative_to(pack.root).as_posix(),
            step=6,
            repair="replace it with the file itself",
        )
        for path in sorted(pack.root.rglob("*"))
        # Links among the compiler's inputs are reported as such below.
        if path.is_symlink() and not (base and path.is_relative_to(base))
    ]
    if contents is None:
        return findings
    findings += [
        Finding(
            "UNREADABLE_COMPILER_INPUT",
            (SEMANTIC, NATIVE),
            "expression",
            f"the compiler and this check may read it differently: {reason}",
            pack.rel(path),
            step=6,
            repair="use one plain YAML file at a plain relative path",
        )
        for path, reason in contents.problems
    ]
    traced = {path for path in contents.json if pack.rel(path) in pack.artifacts}
    for path in sorted(contents.opaque - traced):
        before = baseline.base / path if baseline else None
        if before and before.is_file():
            if before.read_bytes() == (contents.base / path).read_bytes():
                continue
        findings.append(
            Finding(
                "UNTRACEABLE_COMPILER_INPUT",
                (SEMANTIC,),
                "expression",
                "the compiler reads this file, but its values cannot be traced to claims",
                pack.rel(path),
                step=6,
                repair="add it to artifacts and trace its values to claims"
                if path in contents.json
                else "express it as YAML or JSON that reads one way only; of any other format only "
                "an unchanged file of the baseline may stay",
            )
        )
    findings.extend(
        Finding(
            "UNCAPTURED_COMPILER_INPUT",
            (SEMANTIC,),
            "expression",
            "the compiler reads this file but the capture record does not list it",
            path,
            step=6,
            repair="add it to artifacts and trace its values to claims",
        )
        for path in pack.visible
        if path not in pack.artifacts
    )
    return findings


class Review:
    """What passed every check here and still deserves a person's eye."""

    def __init__(self) -> None:
        self.items: dict[str, list[Any]] = {
            "public_names_the_author_coined": [],
            "exclusions": [],
            "files_the_capture_does_not_list": [],
            "order_differs_from_the_evidence": [],
            "blocks_the_compiler_never_reads": [],
            "claims_kept_from_the_compiler": [],
            "intent_nothing_executes": [],
            "capabilities_and_their_operations": [],
            "empty_declarations": [],
            "values_absent_from_their_evidence": [],
            "values_to_compare_with_their_claims": [],
            "blind_review_points_unresolved": [],
            "open_questions": [],
            "references_no_ledger_registers": [],
            "operations_with_one_case": [],
            "operations_no_witness_shows": [],
            "witnesses_without_the_product": [],
            "weaker_rules_no_call_notices": [],
            "meaning_a_consumed_package_already_offers": [],
            "relations_the_foundation_leaves_open": [],
            "other_names": [],
        }

    def add(self, topic: str, item: Any) -> None:
        self.items[topic].append(item)


def check_decisions(
    pack: Pack, authority: Authority | None, baseline: Source | None, review: Review
) -> list[Finding]:
    """Every value the compiler reads was decided, or is excluded for a reason that holds."""
    findings: list[Finding] = []
    evidence = Evidence(pack, authority, baseline)
    support: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for claim in pack.claims:
        for target in entries(claim.get("expression")):
            key = (str(target.get("path")), str(target.get("pointer")))
            support.setdefault(key, []).append(claim)

    def fail(code: str, detail: str, path: str, pointer: str, step: int, repair: str) -> None:
        findings.append(
            Finding(code, (SEMANTIC,), "expression", detail, path, pointer, step, repair)
        )

    for path, document in pack.visible.items():
        artifact = pack.artifacts.get(path)
        if artifact is None:
            continue
        excluded = {
            str(item.get("pointer")): str(item.get("reason") or "")
            for item in entries(artifact.get("non_semantic_pointers"))
        }
        for pointer, items in sequences(document):
            texts = evidence.said(support.get((path, f"{pointer}/0"), []))
            if any(reordered(items, text) for text in texts):
                item = {"artifact": path, "pointer": pointer, "value": items}
                review.add("order_differs_from_the_evidence", item)
        for pointer, value in leaves(document):
            if pointer == "/schema":
                continue
            if isinstance(value, dict | list):
                review.add("empty_declarations", {"artifact": path, "pointer": pointer})
                continue
            claims = support.get((path, pointer), [])
            converged = [c for c in claims if c.get("disposition") == "converged"]
            decided = [c for c in converged if c.get("decision_basis") != "canonical_binding"]
            if decided:
                said = evidence.said(decided)
                shown = {
                    "artifact": path,
                    "pointer": pointer,
                    "value": value,
                    "claims": [c.get("id") for c in decided],
                }
                stated = {number for text in said for number in NUMBER.findall(text)}
                quantity = QUANTITY.match(str(value)) and not isinstance(value, bool)
                if quantity and stated and not stated.issuperset(NUMBER.findall(str(value))):
                    fail(
                        "NUMBER_CONTRADICTS_EVIDENCE",
                        f"{value!r} is traced to words that state {sorted(stated)}",
                        path,
                        pointer,
                        5,
                        "use the decided number, or state in the claim how this one follows",
                    )
                elif not any(str(value).casefold() in text for text in said):
                    quotes = [text[:160] for text in said[1:3]]
                    review.add("values_absent_from_their_evidence", {**shown, "evidence": quotes})
            elif converged:
                problem = evidence.canonical(converged, value)
                if problem:
                    fail(
                        "CANONICAL_VALUE_UNPROVEN",
                        f"{value!r} is claimed as canonical, but {problem}",
                        path,
                        pointer,
                        4,
                        "cite the ledger value under authority_refs, or get a user decision",
                    )
            elif claims:
                states = sorted({str(c.get("disposition")) for c in claims})
                fail(
                    "UNAUTHORIZED_DECISION",
                    f"{value!r} rests only on {states} claims",
                    path,
                    pointer,
                    3,
                    "get it accepted, or remove it and record the open question",
                )
            elif pointer in excluded:  # otherwise UNTRACED_OUTPUT, from the capture validator
                problem = evidence.problem(path, pointer, value, excluded[pointer])
                if problem:
                    fail(
                        "FABRICATED_OR_UNPROVEN_VALUE",
                        f"{value!r} is excluded from tracing, but {problem}",
                        path,
                        pointer,
                        5,
                        "trace it to an accepted claim, or give an exclusion that holds",
                    )
                elif not excluded[pointer].startswith(("derived:", "unknown:")):
                    item = {"artifact": path, "pointer": pointer, "value": value}
                    if not excluded[pointer].startswith("coordinate:"):
                        review.add("exclusions", {**item, "reason": excluded[pointer]})
                    elif pointer.startswith(PUBLIC_NAMES) and value not in evidence.told:
                        review.add("public_names_the_author_coined", item)
                    else:
                        review.add("other_names", item)
    return findings


class Evidence:
    """The real bytes that a value's justification is checked against."""

    def __init__(self, pack: Pack, authority: Authority | None, baseline: Source | None) -> None:
        self.pack, self.authority = pack, authority
        self.baseline = {**baseline.visible, **baseline.json} if baseline else None
        self.told = " ".join(
            str(e.get("quote")) for c in pack.claims for e in entries(c.get("evidence"))
        )
        files = (p for p in pack.root.rglob("*") if p.is_file())
        self.names = declared_names(pack)
        self.open = open_pointers(pack)
        self.digests = {hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

    def said(self, claims: list[dict[str, Any]]) -> list[str]:
        """Each claim's statement, then the donor's own words behind it."""
        texts = []
        for claim in claims:
            quotes = (entry.get("quote") for entry in entries(claim.get("evidence")))
            texts += [str(text).casefold() for text in (claim.get("statement"), *quotes)]
        return texts

    def canonical(self, claims: list[dict[str, Any]], value: Any) -> str | None:
        cited = [str(ref) for c in claims for ref in c.get("authority_refs") or []]
        if self.authority is None:
            return "no authority was supplied to check it"
        if not cited:
            return "its claim cites no ledger value"
        problems = [self.authority.supports(ref, value) for ref in cited]
        return None if None in problems else problems[0]

    def problem(self, path: str, pointer: str, value: Any, reason: str) -> str | None:
        """Why an exclusion does not hold, or None."""
        if pointer.startswith(CHOICES):
            return "choosing a kind, archetype or target binding is a decision and needs a claim"
        kind, _, detail = reason.partition(":")
        if kind == "canonical":
            if self.authority is None:
                return "no authority was supplied to check the citation"
            return self.authority.supports(detail.strip(), value)
        if kind == "derived":
            known = str(value).removeprefix("sha256:") in self.digests
            return None if known else "it is no pack file's digest"
        if kind == "unknown":
            listed = pointer.startswith(("/unknowns/", "/unresolved/"))
            left_open = str(value).casefold() == "unknown" and pointer in self.open
            return None if listed or left_open else "no unknowns.material entry names this pointer"
        if kind == "baseline":
            if self.baseline is None:
                return "no baseline was supplied to compare with"
            relative = path.removeprefix(f"{self.pack.source}/") if self.pack.source else path
            before = dict(leaves(self.baseline.get(relative)))
            if pointer not in before:
                return "the baseline has no such value"
            return None if before[pointer] == value else f"the baseline says {before[pointer]!r}"
        if kind == "coordinate":
            key = next(p for p in reversed(pointer.split("/")) if not p.isdigit())
            named = isinstance(value, str) and not re.search(r"\s", value)
            named = named or (key == "version" and isinstance(value, int | float))
            valid = named and (NAMING_KEY.search(key) or value in self.names)
            valid = valid or (key, value) == ("status", "candidate")  # all that a pack can be
            return None if valid else "it is not a name, reference, path or version"
        return (
            "its reason has no checkable class (canonical, derived, unknown, baseline, coordinate)"
        )


def check_requirements(pack: Pack, review: Review) -> list[Finding]:
    """No accepted requirement stays in a file the compiler never opens."""
    exempt = {
        str(item.get("claim_id")): str(item.get("reason")).strip()
        for item in entries(pack.realization.get("non_executable_claims"))
        if str(item.get("reason") or "").strip()
    }
    findings = []
    for claim in pack.claims:
        if claim.get("material") is not True or claim.get("disposition") != "converged":
            continue
        if any(t.get("path") in pack.visible for t in entries(claim.get("expression"))):
            continue
        ident = str(claim.get("id"))
        if ident in exempt:
            item = {"claim": ident, "statement": claim.get("statement"), "reason": exempt[ident]}
            review.add("claims_kept_from_the_compiler", item)
            continue
        findings.append(
            Finding(
                "REQUIREMENT_NOT_COMPILER_VISIBLE",
                (SEMANTIC,),
                "expression",
                f"accepted claim {ident} ({claim.get('semantic_key')}) reaches no file the "
                "compiler reads",
                "capture.yaml",
                step=5,
                repair="express it in a root or an authoritative source, or list it with a "
                "reason under realization.non_executable_claims",
            )
        )
    return findings


def check_unknowns(pack: Pack, authority: Authority | None, review: Review) -> list[Finding]:
    """Open questions survive into the roots, and the roots add none of their own."""
    findings: list[Finding] = []
    symbols = Symbols(pack.declared.values(), authority.documents.values() if authority else ())
    captured = {str(u.get("id")): u for u in entries(pack.capture.get("unknowns"))}
    material: set[str] = set()
    named: list[str] = []

    def fail(code: str, owner: str, detail: str, path: str, pointer: str, repair: str) -> None:
        findings.append(
            Finding(code, (SEMANTIC, NATIVE), owner, detail, path, pointer or None, 3, repair)
        )

    def open_question(detail: str, path: str, pointer: str) -> None:
        fail(
            "MATERIAL_UNKNOWN",
            "architecture",
            detail,
            path,
            pointer,
            "ask for the decision; do not fill in a value. When an accepted claim already postpones "
            "it, link the two under realization.deferred_unknowns",
        )

    for name, document in pack.roots.items():
        block = table(document).get("unknowns")
        path = pack.rel(name)
        if not isinstance(block, dict) or set(block) - {"material", "non_material"}:
            if block is not None:
                fail(
                    "UNKNOWNS_MALFORMED",
                    "expression",
                    "unknowns must hold only the lists material and non_material",
                    path,
                    "/unknowns",
                    "move every open question into one of the two lists",
                )
            continue
        for group in ("material", "non_material"):
            for index, entry in enumerate(block.get(group) or []):
                ident = str(entry.get("id")) if isinstance(entry, dict) else str(entry)
                pointer = f"/unknowns/{group}/{index}"
                named.extend(str(value) for _, value in leaves(entry))
                if group == "material":
                    material.add(ident)
                    open_question(f"open question {ident}", path, pointer)
                if ident not in captured:
                    fail(
                        "UNKNOWN_NOT_CAPTURED",
                        "expression",
                        f"{ident} is not in the capture record's unknowns",
                        path,
                        pointer,
                        "record its question, owner and resolution",
                    )
    accepted = accepted_claims(pack)
    postponed = {
        str(item.get("claim_id")): str(item.get("deferred_by"))
        for item in entries(pack.realization.get("deferred_unknowns"))
        if str(item.get("deferred_by")) in accepted
    }
    for claim in pack.claims:
        ident = str(claim.get("id"))
        if claim.get("material") is not True or claim.get("disposition") != "unknown":
            continue
        if ident in postponed:
            item = {"claim": ident, "deferred_by": postponed[ident]}
            review.add("open_questions", item)
        elif pack.roots and ident not in material:
            open_question(f"claim {ident} is material and unknown", "capture.yaml", "")
    for ident, unknown in captured.items():
        if unknown.get("blocking") is True and ident not in material and pack.roots:
            fail(
                "UNKNOWN_ERASED",
                "expression",
                f"blocking unknown {ident} is in the capture record but in no root",
                "capture.yaml",
                "",
                "carry it into unknowns.material of the root it affects",
            )
        elif unknown.get("blocking") is not True:
            review.add("open_questions", {"id": ident, "question": unknown.get("question")})
    for path, document in pack.visible.items():
        for index, case in enumerate(entries(table(document).get("fixture_cases"))):
            if case.get("disposition") == "unresolved":
                open_question(
                    f"acceptance case {case.get('id')} is unresolved",
                    path,
                    f"/fixture_cases/{index}",
                )
        if table(document).get("unresolved"):
            open_question(unresolved(table(document)), path, "/unresolved")
        for pointer, value in leaves(document):
            if not isinstance(value, str) or pointer.startswith(("/unknowns/", "/unresolved/")):
                continue
            if STAND_IN.match(value.strip()):
                fail(
                    "PLACEHOLDER_VALUE",
                    "expression",
                    f"{value!r} stands in for a value",
                    path,
                    pointer,
                    "state the open question instead",
                )
            elif value.strip().casefold() == "unknown" and not any(pointer in n for n in named):
                if symbols.declares(document, pointer, value):
                    continue
                fail(
                    "UNKNOWN_ERASED",
                    "expression",
                    "the value is Unknown, and no entry in unknowns names this pointer",
                    path,
                    pointer,
                    "restore the open question in unknowns and name the pointer it leaves open; "
                    "a symbol of this name needs the enumeration or state that declares it",
                )
    return findings


CONTRACT_NOUNS = {
    "l9.behavior-contract/v1": "behavior contract",
    "l9.structural-requirements-ir/v1": "structural contract",
}


def unresolved(document: dict[str, Any]) -> str:
    """What a document leaves open, named as what it is and with each entry's own name."""
    noun = CONTRACT_NOUNS.get(str(document.get("schema")), "acceptance document")
    named = [e.get("id") or e.get("obligation") for e in entries(document["unresolved"])]
    listed = ", ".join(str(name) for name in named if name)
    return f"the {noun} lists unresolved items" + (f": {listed}" if listed else "")


def declared_names(pack: Pack) -> set[str]:
    """Every identity the pack itself declares."""
    names = {
        str(entry[key])
        for document in pack.declared.values()
        for entry in mappings(document)
        for key in DECLARING_KEYS
        if isinstance(entry.get(key), str)
    }
    provided = entries(table(pack.topology, "capabilities").get("provides"))
    names |= {str(entry.get("capability_ref")) for entry in provided}
    contents = pack.contents
    return names | ({*contents.visible, *contents.json} if contents else set())


def open_pointers(pack: Pack) -> set[str]:
    """Pointers that entries of ``unknowns.material`` say an undecided question leaves open."""
    blocks = [table(document, "unknowns").get("material") for document in pack.roots.values()]
    named = " ".join(str(value) for block in blocks for _, value in leaves(block))
    return {word.rstrip(".,;:)") for word in named.split() if word.startswith("/")}


def product_file_refs(topology: Any, authority: Authority) -> Iterator[tuple[str, dict[str, Any]]]:
    """Each ``{ref, digest}`` the authority resolves to one file of the product, with its pointer."""
    schema = table(authority.documents.get("semantics/product_topology.schema.yaml"))
    for place in table(schema, "product_file_resolution").get("applies_to") or []:
        keys = str(place).split(".")[1::2]  # properties.<block>.fields.<name>
        value = table(topology, *keys[:-1]).get(keys[-1]) if keys else None
        pointer = "/" + "/".join(keys)
        if isinstance(value, dict):
            yield pointer, value
        for index, entry in enumerate(value if isinstance(value, list) else []):
            if isinstance(entry, dict):
                yield f"{pointer}/{index}", entry


def check_product_files(
    pack: Pack, authority: Authority
) -> tuple[list[Finding], set[tuple[str, str]]]:
    """A digest names bytes, not an identity: compare it with the one file its ref resolves to.

    Returns the findings and every pointer judged here, so that none is looked up as an id too.
    """
    findings: list[Finding] = []
    judged: set[tuple[str, str]] = set()
    topology = pack.rel(TOPOLOGY)
    surfaces = table(pack.repository, "source_surfaces").get("authoritative")
    sources = [e for e in mappings(surfaces) if isinstance(e.get("path"), str)]
    for pointer, entry in product_file_refs(pack.topology, authority):
        ref, stated = entry.get("ref"), entry.get("digest")
        if not isinstance(ref, str) or not isinstance(stated, str):
            continue  # the compiler refuses the shape
        judged |= {(topology, f"{pointer}/ref"), (topology, f"{pointer}/digest")}
        paths = [e["path"] for e in sources if e.get("coordinate") == ref]
        try:
            file = pack.rel(paths[0]) if len(paths) == 1 else ""
            actual = (
                "sha256:" + hashlib.sha256(safe_member(pack.root, file).read_bytes()).hexdigest()
            )
        except (OSError, ValueError):
            problem = f"{len(paths)} authoritative sources declare {ref!r}"
            if len(paths) == 1:
                problem = f"{ref!r} is declared at {paths[0]}, which is no file of this pack"
            code, at = "UNRESOLVED_REFERENCE", "ref"
            repair = "declare it as the coordinate of exactly one authoritative source file"
        else:
            if stated == actual:
                continue
            code, at = "REFERENCE_DIGEST_MISMATCH", "digest"
            problem = f"{stated} is not the digest of {file}, which {ref!r} names"
            repair = "read what changed in the file, then run rebind"
        findings.append(
            Finding(
                code,
                (NATIVE,),
                "expression",
                problem,
                topology,
                f"{pointer}/{at}",
                4,
                repair,
                "authority",
            )
        )
    return findings, judged


def check_references(
    pack: Pack,
    authority: Authority,
    review: Review,
    consumed: dict[str, set[str]] | None = None,
    awaited: set[str] = frozenset(),  # type: ignore[assignment]
) -> list[Finding]:
    """References the compiler accepts unread: each must name something that exists.

    A namespace with registered ids is a closed set, so a miss is a wrong reference. A
    namespace nothing registers (global capabilities today) cannot be looked up by anyone,
    so a miss there is reported for its owner and does not fail the pack.

    ``consumed`` holds the names each compiled package attests, by product. ``awaited`` are the names
    of another product whose package is missing or refused: that finding is about the package.
    """
    findings, judged = check_product_files(pack, authority)
    consumed = consumed or {}
    known = declared_names(pack) | authority.ids | authority.names | awaited
    known |= {name for names in consumed.values() for name in names}
    looked = f", nor by the consumed packages of {', '.join(sorted(consumed))}" if consumed else ""
    namespaces = {i.rsplit("/", 1)[0] for i in authority.ids if "/" in i}
    for path, document in pack.visible.items():
        topology = path == pack.rel(TOPOLOGY)
        for pointer, value in leaves(document):
            if not isinstance(value, str) or pointer == "/schema" or value in known:
                continue
            if (path, pointer) in judged:
                continue
            key = next((p for p in reversed(pointer.split("/")) if not p.isdigit()), "")
            contract = bool(CONTRACT_KEY.search(key)) or (
                topology and pointer.startswith("/contracts/")
            )
            scoped = SCOPED_REF.match(value)
            if not (contract or scoped or LAW_REF.match(value)):
                continue
            unregistered = scoped and not contract and scoped.group(1) not in namespaces
            # A workflow alone has no RepositorySpec, so nowhere to declare a contract it cites.
            foreign = not scoped and not pack.repository
            if unregistered or foreign:
                item = {"artifact": path, "pointer": pointer, "ref": value}
                review.add("references_no_ledger_registers", item)
                continue
            findings.append(
                Finding(
                    "UNRESOLVED_REFERENCE",
                    (NATIVE,),
                    "expression",
                    f"{value!r} is declared neither in this pack nor in "
                    f"Quantum-L9/.github@{authority.revision[:12]}{looked}",
                    path,
                    pointer,
                    4,
                    "use the registered id, or declare it in an authoritative source of this "
                    "product",
                    "authority",
                )
            )
    return findings


def public_operations(topology: dict[str, Any]) -> list[dict[str, Any]]:
    """What a consumer can call: Gate actions of a node, programmatic surfaces of a dependency."""
    interfaces = table(topology, "interfaces")
    groups = (interfaces.get("actions"), interfaces.get("public_programmatic_surfaces"))
    return [entry for group in groups for entry in entries(group)]


def check_behavior(pack: Pack, review: Review) -> list[Finding]:
    """Contracts say something typed, and acceptance reaches every operation and rule."""
    findings: list[Finding] = []

    def fail(code: str, detail: str, path: str, pointer: str | None, repair: str) -> None:
        findings.append(Finding(code, (NATIVE,), "expression", detail, path, pointer, 5, repair))

    cases = [
        case
        for document in pack.visible.values()
        for group in ("fixture_cases", "witnesses")
        for case in entries(table(document).get(group))
    ]  # an unresolved case already blocks as an open question
    exercised = [
        {str(value) for pointer, value in leaves(case) if pointer.endswith("/operation")}
        for case in cases
    ]
    laws = pack.laws()
    exercised += [set(w["operations"]) for w in laws.witnesses.values() if "uses_product" in w]
    # Code that names no operation may still run any of them, unless it certainly runs none.
    unseen = [
        w
        for w in laws.witnesses.values()
        if "uses_product" in w and not w["operations"] and w["witness"] not in laws.empty
    ]
    for item in laws.without_the_product():
        review.add("witnesses_without_the_product", item)
    for code, path, detail in laws.problems():
        repair = "let the witness run a declared operation, or take the law's claim to it back"
        fail(code, detail, path, None, repair)
    for operation in public_operations(pack.topology):
        ident = str(operation.get("id"))
        count = sum(ident in names for names in exercised)
        if count == 0 and unseen:
            names = [w["witness"] for w in unseen]
            review.add("operations_no_witness_shows", {"operation": ident, "witnesses": names})
        elif count == 0:
            fail(
                "OPERATION_WITHOUT_ACCEPTANCE_CASE",
                f"no fixture case exercises {ident}",
                pack.rel(TOPOLOGY),
                "/interfaces",
                "add positive and adversarial cases from accepted decisions",
            )
        elif count == 1:
            review.add("operations_with_one_case", ident)
    cited = {
        str(ref)
        for case in cases
        for ref in [*(case.get("source_law_refs") or []), *(case.get("cites") or [])]
    }
    for path, document in pack.visible.items():
        for law in entries(table(document).get("invariants")):
            if law.get("verification_class") == "fixture_replay" and law.get("id") not in cited:
                fail(
                    "RULE_WITHOUT_ACCEPTANCE_CASE",
                    f"{law.get('id')} is to be proven by fixtures, and no case cites it",
                    path,
                    "/invariants",
                    "add the case that would fail if the rule were broken",
                )
    surfaces = table(pack.repository, "source_surfaces").get("authoritative")
    for entry in mappings(surfaces):
        path = pack.rel(str(entry.get("path")))
        document = table(pack.declared.get(path))
        coordinate = entry.get("coordinate")
        if not coordinate or not document:
            continue
        stated = document.get("id") or document.get("$id") or document.get("coordinate")
        if stated and stated != coordinate:
            fail(
                "IDENTITY_MISMATCH",
                f"the RepositorySpec calls it {coordinate}; the file calls itself {stated}",
                path,
                "/id",
                "give both the same coordinate",
            )
        if "contract" in str(entry.get("semantic_role")) and not typed(document):
            fail(
                "PROSE_ONLY_CONTRACT",
                "the contract declares nothing typed beyond its identity and a description",
                path,
                None,
                "state its typed inputs, outputs, conditions and failures",
            )
    product = table(pack.topology, "product").get("id")
    for name, *keys in (
        (REPOSITORY, "product_binding", "product_ref"),
        (WORKFLOW, "workflow", "product_ref"),
        (TOPOLOGY, "identity", "dimensions", "product", "identity_ref"),
    ):
        stated = table(pack.roots.get(name), *keys[:-1]).get(keys[-1])
        if product and stated and stated not in (product, "Unknown"):
            fail(
                "IDENTITY_MISMATCH",
                f"names product {stated}; the topology is {product}",
                pack.rel(name),
                "/" + "/".join(keys),
                "name the product the topology identifies",
            )
    return findings


def typed(document: dict[str, Any]) -> bool:
    """Whether a contract holds a structured value that is not a sentence."""
    return any(
        value not in ({}, [], None) and not (isinstance(value, str) and re.search(r"\s", value))
        for key, content in document.items()
        if key not in DESCRIPTIVE and isinstance(content, dict | list)
        for _, value in leaves(content)
    )


def atoms(node: Any) -> dict[tuple[str, str], str]:
    """Leaf meaning keyed without list positions, so moving an item is not losing it."""
    found: dict[tuple[str, str], str] = {}

    def walk(value: Any, stable: str, pointer: str) -> None:
        if isinstance(value, dict) and value:
            for key, item in value.items():
                walk(item, f"{stable}/{key}", f"{pointer}/{key}")
        elif isinstance(value, list) and value:
            for index, item in enumerate(value):
                keys = ("id", "path", "port_ref", "adapter_ref", "capability_ref", "ref")
                ident = next((str(item[k]) for k in keys if k in table(item)), "*")
                walk(item, f"{stable}/[{ident}]", f"{pointer}/{index}")
        else:
            found[(stable, repr(value))] = pointer

    walk(node, "", "")
    return found


def check_baseline(pack: Pack, baseline: Source) -> list[Finding]:
    """An existing product keeps every meaning no accepted claim removed or changed."""
    if not baseline.roots or baseline.problems:
        reason = baseline.problems or "it holds no native root"
        return [
            Finding(
                "BASELINE_UNUSABLE",
                (SEMANTIC,),
                "operator",
                f"the baseline cannot be compared: {reason}",
                step=3,
                repair="pass the existing product's current source root",
            )
        ]
    findings: list[Finding] = []

    def fail(code: str, detail: str, name: str, pointer: str, step: int, repair: str) -> None:
        findings.append(
            Finding(
                code,
                (SEMANTIC,),
                "expression",
                detail,
                pack.rel(name),
                pointer,
                step,
                repair,
                "baseline",
            )
        )

    accepted = accepted_claims(pack)
    accounted = {
        (str(item.get("artifact")), str(item.get("pointer")))
        for item in entries(pack.realization.get("baseline_changes"))
        if str(item.get("claim_id")) in accepted and str(item.get("pointer")).strip("/")
    }
    candidate = {**pack.contents.visible, **pack.contents.json} if pack.contents else {}
    # JSON the candidate rewrote in another format is reported below as one lost file.
    kept_json = {n: d for n, d in baseline.json.items() if n in candidate}
    revisions = {
        n: table(d, "provenance").get("current_revision") for n, d in baseline.roots.items()
    }
    # A new revision replaces the old label wherever it is cited; that is not lost meaning.
    labels = {repr(label) for label in revisions.values() if label}
    for name, before in {**baseline.visible, **kept_json}.items():
        kept = atoms(candidate.get(name))
        for (stable, value), pointer in atoms(before).items():
            if (stable, value) in kept or value in labels or value.startswith("'sha256:"):
                continue
            covered = (
                artifact == name and (pointer == p or pointer.startswith(f"{p}/"))
                for artifact, p in accounted
            )
            if not any(covered):
                fail(
                    "BASELINE_MEANING_LOST",
                    f"the existing product states {value} at {pointer}; the candidate does not",
                    name,
                    pointer,
                    3,
                    "restore it, or list it under realization.baseline_changes with the accepted "
                    "claim that changes it",
                )
    for name in baseline.opaque - set(pack.contents.opaque if pack.contents else ()):
        fail(
            "BASELINE_MEANING_LOST",
            "the existing product reads this file; the candidate does not",
            name,
            "/",
            3,
            "keep the file, or express its content as YAML and account for each change",
        )
    for name, before in baseline.roots.items():
        after = pack.roots.get(name)
        if before != after and revisions[name] == table(after, "provenance").get(
            "current_revision"
        ):
            fail(
                "REVISION_NOT_ADVANCED",
                f"the content changed but the revision is still {revisions[name]}",
                name,
                "/provenance/current_revision",
                6,
                "name a new revision",
            )
    old = table(baseline.roots.get(TOPOLOGY), "product").get("id")
    new = table(pack.topology, "product").get("id")
    if old != new:
        fail(
            "IDENTITY_MISMATCH",
            f"the baseline is {old}, the candidate is {new}",
            TOPOLOGY,
            "/product/id",
            5,
            "keep the product identity",
        )
    return findings


def rebind(root: Path) -> dict[str, Any]:
    """Recompute digests the pack derives from its own files. Changes no other byte.

    A digest is derived, so recomputing it decides nothing. Whether a file someone edited still
    says what its claims say is a different question; those claims are returned for review.
    """
    pack = open_pack(root)
    problems = pack.contents.problems if pack.contents else []
    if problems:
        raise PackError(f"correct these inputs before rebinding: {problems}")
    coordinates = {
        entry["coordinate"]: entry["path"]
        for document in pack.visible.values()
        for entry in mappings(document)
        if isinstance(entry.get("coordinate"), str) and isinstance(entry.get("path"), str)
    }
    stale = {path for path, artifact in pack.artifacts.items() if not current(root, path, artifact)}
    changed: dict[str, list[str]] = {}

    def bind(path: str) -> bool:
        target = safe_member(root, path)
        raw = target.read_bytes()
        text = raw.decode("utf-8")
        edits = digest_edits(root, pack, path, text, coordinates)
        for start, end, old, new, pointer in sorted(edits, reverse=True):
            # Replace the digits only, so an anchor, tag or quote on the value survives.
            text = text[:start] + text[start:end].replace(old, new, 1) + text[end:]
            changed.setdefault(path, []).append(pointer)
        if edits:
            yaml.load(text, Loader=FAST_LOADER)
            target.write_bytes(text.encode("utf-8"))
        return bool(edits)

    # A digest can name a file that itself holds digests, so repeat until nothing moves.
    for _ in range(len(pack.visible) + 1):
        if not any([bind(path) for path in pack.visible]):
            break
    else:
        raise PackError("digest bindings form a cycle; no order satisfies them")
    bind("capture.yaml")
    return {
        "rebound": {path: sorted(set(pointers)) for path, pointers in changed.items()},
        "review_claims": sorted(
            str(claim.get("id"))
            for claim in pack.claims
            if any(t.get("path") in stale for t in entries(claim.get("expression")))
        ),
    }


def current(root: Path, path: str, artifact: dict[str, Any]) -> bool:
    try:
        raw = safe_member(root, path).read_bytes()
    except (OSError, ValueError):
        return False
    return artifact.get("sha256") == hashlib.sha256(raw).hexdigest()


def digest_edits(
    root: Path, pack: Pack, path: str, text: str, coordinates: dict[str, str]
) -> list[tuple[int, int, str, str, str]]:
    """Spans of ``path`` whose digest differs from the file it names."""
    edits: list[tuple[int, int, str, str, str]] = []
    capture = path == "capture.yaml"
    # The parser does not count a byte-order mark, so positions start after it.
    shift = 1 if text.startswith("\ufeff") else 0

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
        keys = ("path", "source_path", "ref", "artifact")
        named = next(
            (fields[k].value for k in keys if isinstance(fields.get(k), yaml.ScalarNode)), None
        )
        if not isinstance(slot, yaml.ScalarNode) or not named:
            return
        if capture:
            relative = named if pointer.startswith("/artifacts/") else ""
        else:
            relative = pack.rel(coordinates.get(named, named))
        try:
            raw = safe_member(root, relative).read_bytes()
        except (OSError, ValueError):
            return  # not a file of this pack: an external digest is evidence, never recomputed
        value = ("" if capture else "sha256:") + hashlib.sha256(raw).hexdigest()
        if slot.value and slot.value != value:
            start, end = slot.start_mark.index + shift, slot.end_mark.index + shift
            edits.append((start, end, slot.value, value, pointer))

    composed = yaml.compose(text[shift:], Loader=FAST_LOADER)
    if composed is not None:
        walk(composed, "")
    return edits

#!/usr/bin/env python3
"""Verify a canonical L9 invariant projection before Coding Agent mutation.

Consumer-side verifier only. It never emits, synthesizes, or repairs a
projection, and it never runs a producer: it checks an externally supplied,
producer-emitted `l9.projection-artifact/v1` and its `l9.compiler-receipt/v1`
against an exact `Quantum-L9/.github` checkout and prints one binding record
for `runtime/RUN_STATE.yaml` `authority.sources`.

Law, schemas, and the profile are read from the commit objects of the pinned
authority revision, each object hash recomputed, so neither the working tree,
the index, nor replace refs can substitute bytes. The pin is required and must
come from an independent record; the verifier binds bytes to the pin but
cannot authenticate the pin itself. Nothing upstream is copied here. Constants
below are identity coordinates, not doctrine.

Exit codes: 0 BOUND/CURRENT, 1 REJECTED, 2 usage, 3 BLOCKED (Unknown), 4 STALE,
5 BUNDLE_VERIFIED (a domain binding bundle verified, never admitted or activated).

Usage:
  verify_canonical_binding.py --authority-root DIR --artifact FILE --receipt FILE
      --expect-revision SHA [--require-invariant ID ...]
  verify_canonical_binding.py --authority-root DIR --prior-binding FILE
      --artifact FILE --receipt FILE --expect-revision SHA
  verify_canonical_binding.py --authority-root DIR --binding-bundle DIR
      --expect-revision SHA [--binding-ref REF]
"""

from __future__ import annotations

import argparse
import atexit
import builtins
import contextlib
import hashlib
import importlib.abc
import importlib.util
import json
import os
import re
import shutil
import site
import subprocess
import sys
import sysconfig
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any, NamedTuple

try:
    import yaml
except Exception as exc:  # wrong interpreter is Unknown, never a REJECTED-looking rc 1
    print(
        json.dumps(
            {"status": "BLOCKED", "reason": "VERIFIER_INTERPRETER_UNRESOLVED", "error": repr(exc)}
        )
    )
    raise SystemExit(3) from exc

OWNER_REPOSITORY = "Quantum-L9/.github"
PROFILE_REF = "l9.projection/coding-agent-execution@1"
PROFILE_CLASS = "runtime"
PROFILE_CONSUMER = "Cursor-Governance"
SOURCE_CLASS = "invariants"
SOURCE_REF = "l9.source/invariants@1"
# The profile selects invariants by exact id, one l9.selector/v1 equality filter
# per invariant. The consumer re-selects only that form; any other selector
# shape is Unknown here, never approximated.
ID_SELECTOR = re.compile(r'^\$\.invariants\[\?\(@\.id=="([^"\\]+)"\)\]$')
PAYLOAD_SECTION = "invariants"
PROFILES_PATH = "semantics/projection_profiles.yaml"
SOURCES_PATH = "semantics/canonical_sources.yaml"
ARTIFACT_SCHEMA_PATH = "semantics/projection_artifact.schema.yaml"
RECEIPT_SCHEMA_PATH = "semantics/compiler_receipt.schema.yaml"
VOCABULARY_PATH = "semantics/vocabulary.yaml"
PRODUCER_ROLE = "projection"

GIT_TIMEOUT_S = 30
# Replace refs would let a local ref swap object content; hashes are rechecked too.
GIT_ENV = {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"}
EXIT = {"BOUND": 0, "CURRENT": 0, "REJECTED": 1, "BLOCKED": 3, "STALE": 4, "BUNDLE_VERIFIED": 5}
# A consumer-committed bundle (Quantum-L9/.github ADR-021): every source class of the profile,
# its receipt, and a lock naming the authority, producer and every file digest.
BUNDLE_LOCK = "bundle.lock.json"
LOCK_SCHEMA = "l9.projection-bundle/v1"
PAYLOAD_SCHEMA_CRITERION = "payload_schema"
# Envelope identities checked when no authority checkout is at hand (structural candidate
# inspection). With a pinned tree the upstream schemas' own `const` fields are checked instead.
ARTIFACT_SCHEMA_ID = "l9.projection-artifact/v1"
RECEIPT_SCHEMA_ID = "l9.compiler-receipt/v1"
RECEIPT_TYPE = "l9.receipt/compilation@1"
_SHA1 = re.compile(r"[0-9a-f]{40}")
AUTHORITY_MAIN_REF = "refs/remotes/origin/main"


class ProfileSpec(NamedTuple):
    """The coordinates one consumer binds; every bundle check is shared, these only select.

    ``payload_schema`` is the consumer's pin for a profile that declares no ``output.schema``;
    a profile that declares one must agree with it. ``reselect`` names the one source class
    re-selected record for record from the pinned ledger (Coding Agent's ``invariants``)."""

    ref: str
    profile_class: str
    consumer: str
    lock_schemas: tuple[str, ...] = (LOCK_SCHEMA,)
    payload_schema: str | None = None
    reselect: str | None = None


CODING_AGENT = ProfileSpec(PROFILE_REF, PROFILE_CLASS, PROFILE_CONSUMER, reselect=SOURCE_CLASS)

# Domain consumer bindings (Quantum-L9/.github ADR-033). The binding entry, its domains and its
# unresolved coordinates are read from the pinned catalog; these are identity coordinates only.
BINDING_CATALOG_PATH = "semantics/domain_consumer_bindings.yaml"
BINDING_LOCK = "binding.lock.json"
BINDING_LOCK_SCHEMA = "l9.domain-binding-bundle/v1"
CODING_AGENT_DOMAIN_BINDING = "l9.domain-consumer-binding/coding-agent@1"
DOMAIN_CLASS = "domain"
# v1 domain profiles are named l9.projection/<domain>@N with consumer semantic_domain.<domain>
# (hyphens as underscores). A profile departing from that is BLOCKED, never accepted silently.
_DOMAIN_REF = re.compile(r"l9\.projection/([a-z0-9]+(?:-[a-z0-9]+)*)@[0-9]+")
CROSS_DOMAIN_COMPOSITION = "cross_domain_composition"
# Exact host and repository; a suffix match would accept any path ending in it.
_ORIGIN = re.compile(
    r"(?:https://(?:[^@/\s]+@)?github\.com/|ssh://git@github\.com/|git@github\.com:)"
    r"quantum-l9/\.github(?:\.git)?/?",
    re.IGNORECASE,
)


class Outcome(Exception):
    def __init__(self, status: str, reason: str, **detail: Any) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.detail = detail


# Digest conventions. `.github` defines `semantic_digest` without fixing an
# algorithm, so the consumer accepts only digests it can recompute:
# - source digests: sha256 of raw file bytes, as `.github` ledgers record them
#   (e.g. `receipt_catalog.yaml` derivation.source_artifacts[].sha256);
# - content digests: sha256 of canonical JSON, as the candidate producer
#   `l9-semantic-compiler-engine` computes them (`engine/canonical.py`).
# A producer using another canonicalization fails closed here, never open.
def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _normalize(value[k]) for k in sorted(value, key=str)}
    if isinstance(value, (list, tuple)):
        return [_normalize(v) for v in value]
    return value


def content_digest(value: Any) -> str:
    raw = json.dumps(_normalize(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def bytes_digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _load(path: Path, what: str, missing_status: str = "BLOCKED") -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Outcome(missing_status, f"{what}_UNREADABLE", path=str(path), error=str(exc)) from exc
    try:
        return json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
    except Exception as exc:
        raise Outcome("REJECTED", f"{what}_MALFORMED", path=str(path), error=str(exc)) from exc


_GIT_RESULTS: dict[tuple[str, tuple[str, ...]], tuple[int, bytes, str]] = {}


def _git_raw(
    root: Path, *args: str, stdin: bytes | None = None, cached: bool = True
) -> tuple[int, bytes, str]:
    """Run git; reuse the result within this process only when *cached*.

    Cache only reads whose answer is fixed by object ids (a commit, a blob, ancestry between
    two SHAs). A read that names a ref, or reads the checkout's state, can change within a
    long-lived process and must pass ``cached=False``.
    """
    cache_key = (str(root), args)
    if cached and stdin is None and cache_key in _GIT_RESULTS:
        return _GIT_RESULTS[cache_key]
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            input=stdin,
            capture_output=True,
            timeout=GIT_TIMEOUT_S,
            env=GIT_ENV,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Outcome(
            "BLOCKED", "AUTHORITY_ROOT_PROVENANCE_UNKNOWN", git=list(args), error=repr(exc)
        ) from exc
    outcome = result.returncode, result.stdout, result.stderr.decode("utf-8", "replace").strip()
    if cached and stdin is None:
        _GIT_RESULTS[cache_key] = outcome
    return outcome


def _git(root: Path, *args: str, cached: bool = True) -> str:
    returncode, stdout, stderr = _git_raw(root, *args, cached=cached)
    if returncode != 0:
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_PROVENANCE_UNKNOWN", git=list(args), error=stderr)
    return stdout.decode("utf-8", "replace").strip()


def authority_root(root: Path, expect_revision: str | None) -> dict[str, Any]:
    if not root.is_dir():
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_ABSENT", path=str(root))
    # The checkout's own HEAD, origin, and refs are local state anyone can set,
    # so an unpinned run would bind whatever revision the checkout claims.
    if not expect_revision:
        raise Outcome(
            "BLOCKED",
            "AUTHORITY_REVISION_PIN_ABSENT",
            detail="pass --expect-revision from an independent record of the published revision",
        )
    if not _SHA1.fullmatch(expect_revision):
        raise Outcome(
            "BLOCKED", "AUTHORITY_REVISION_PIN_MALFORMED", expected="40-hex lowercase commit id"
        )
    # These reads are independent. Run them together, then apply the same checks
    # in the original order so the first failing obligation still decides.
    with ThreadPoolExecutor(max_workers=5) as pool:
        origin_f = pool.submit(_git, root, "remote", "get-url", "origin", cached=False)
        format_f = pool.submit(_git, root, "rev-parse", "--show-object-format")
        head_f = pool.submit(_git, root, "rev-parse", "HEAD", cached=False)
        # The checkout's origin, HEAD, cleanliness and tracking refs are mutable state, so
        # they are read live, never from this process's git-result cache.
        # ``git status`` refreshes stale index stat information before comparing, so a
        # tracked file rewritten with identical bytes is clean; diff-index and diff-files
        # do not refresh and would report it as changed.
        status_f = pool.submit(_git, root, "status", "--porcelain", "--", "semantics", cached=False)
        tracking_f = pool.submit(
            _git, root, "for-each-ref", "--format=%(refname)", "refs/remotes/origin", cached=False
        )
        origin = origin_f.result()
        object_format = format_f.result()
        revision = head_f.result()
        semantics_status = status_f.result()
        tracking = tracking_f.result()
    if not _ORIGIN.fullmatch(origin):
        raise Outcome(
            "BLOCKED",
            "AUTHORITY_ROOT_NOT_CANONICAL_OWNER",
            origin=origin,
            expected=OWNER_REPOSITORY,
        )
    if object_format != "sha1":
        raise Outcome("BLOCKED", "AUTHORITY_OBJECT_FORMAT_UNSUPPORTED", object_format=object_format)
    if not _SHA1.fullmatch(revision):
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_PROVENANCE_UNKNOWN", revision=revision)
    if semantics_status:
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_SEMANTICS_UNCOMMITTED", revision=revision)
    if revision != expect_revision:
        raise Outcome(
            "STALE", "AUTHORITY_REVISION_MISMATCH", observed=revision, expected=expect_revision
        )
    # A commit no fetched origin ref contains exists only locally. Tracking refs
    # are local state too: this excludes local-only commits, it does not prove
    # publication.
    tracking_refs = [
        ref for ref in tracking.splitlines() if ref and ref != "refs/remotes/origin/HEAD"
    ]
    tracking_refs.sort(key=lambda ref: ref != "refs/remotes/origin/main")
    if not any(
        _git_raw(root, "merge-base", "--is-ancestor", revision, ref, cached=False)[0] == 0
        for ref in tracking_refs
    ):
        raise Outcome(
            "BLOCKED",
            "AUTHORITY_REVISION_NOT_ON_ORIGIN_TRACKING_REF",
            revision=revision,
            detail="fetch the canonical owner; a local-only commit is not authority",
        )
    return {
        "repository": OWNER_REPOSITORY,
        "revision": revision,
        "revision_basis": "caller_pinned_not_authenticated",
        "content_basis": "pinned_commit_objects_hash_verified",
    }


# Hash-verified objects already read in this process. The key includes the
# checkout path so two roots cannot share bytes before each has verified them.
# A later read returns the bytes only after this process recomputed their id.
_VERIFIED_OBJECTS: dict[tuple[str, str, str], bytes] = {}
_OBJECT_FORMAT: dict[str, str] = {}


def _sha1_object_id(kind: str, raw: bytes) -> str:
    """Git object id for *raw*, the same digest ``hash-object --no-filters`` computes."""
    return hashlib.sha1(
        kind.encode("ascii") + b" " + str(len(raw)).encode("ascii") + b"\0" + raw,
        usedforsecurity=False,
    ).hexdigest()


def _object_id_matches(root: Path, oid: str, kind: str, raw: bytes) -> bool:
    fmt = _OBJECT_FORMAT.get(str(root))
    if fmt is None:
        try:
            fmt = _git(root, "rev-parse", "--show-object-format")
        except Outcome:
            fmt = "sha1"
        _OBJECT_FORMAT[str(root)] = fmt
    if fmt == "sha1":
        return _sha1_object_id(kind, raw) == oid
    rehash, recomputed, _ = _git_raw(
        root, "hash-object", "--no-filters", "-t", kind, "--stdin", stdin=raw
    )
    return rehash == 0 and recomputed.decode("ascii", "replace").strip() == oid


class PinnedTree:
    """Read law bytes from the pinned commit, recomputing every object hash.

    The working tree, the index (`--skip-worktree`, `--assume-unchanged`),
    replace refs, and rewritten loose objects cannot substitute content: bytes
    are returned only when the commit, every tree on the path, and the blob each
    hash to the id that links them to the pinned revision.
    """

    def __init__(self, root: Path, revision: str) -> None:
        self.root = root
        self.revision = revision

    def _object(self, oid: str, kind: str) -> bytes:
        cached = _VERIFIED_OBJECTS.get((str(self.root), oid, kind))
        if cached is not None:
            return cached
        # Always read the live object. A previously verified copy must not hide a
        # rewritten loose object that no longer hashes to the pinned id.
        evidence = _admission_evidence()
        live = evidence.read_live_object(self.root, oid, kind) if evidence is not None else None
        if live is None:
            returncode, raw, stderr = _git_raw(self.root, "cat-file", kind, oid)
        else:
            returncode, raw, stderr = live
        if returncode != 0:
            raise Outcome(
                "BLOCKED", "AUTHORITY_OBJECT_UNREADABLE", oid=oid, kind=kind, error=stderr
            )
        # Recompute the id from the bytes read, in git's own object format.
        if not _object_id_matches(self.root, oid, kind, raw):
            raise Outcome("REJECTED", "AUTHORITY_OBJECT_NOT_BOUND_TO_PIN", oid=oid, kind=kind)
        _VERIFIED_OBJECTS[(str(self.root), oid, kind)] = raw
        return raw

    @staticmethod
    def _entry(tree: bytes, name: bytes) -> tuple[bytes, str] | None:
        i = 0
        while i < len(tree):
            space = tree.index(b" ", i)
            nul = tree.index(b"\0", space)
            if tree[space + 1 : nul] == name:
                return tree[i:space], tree[nul + 1 : nul + 21].hex()
            i = nul + 21
        return None

    def entry_oid(self, rel: str) -> str | None:
        """Object id of *rel* at this revision, taken from hash-verified tree entries."""
        parts = PurePosixPath(rel).parts
        if (
            not parts
            or PurePosixPath(rel).is_absolute()
            or any(p in ("", ".", "..") for p in parts)
        ):
            return None
        try:
            commit = self._object(self.revision, "commit")
            first = commit.split(b"\n", 1)[0]
            tree_oid = first[5:].decode("ascii", "replace")
            if not first.startswith(b"tree ") or not _SHA1.fullmatch(tree_oid):
                return None
            oid, mode = tree_oid, b"40000"
            for part in parts:
                if mode != b"40000":
                    return None
                entry = self._entry(self._object(oid, "tree"), part.encode("utf-8"))
                if entry is None:
                    return None
                mode, oid = entry
        except Outcome:
            return None
        return oid

    def read(self, rel: str, what: str, missing_status: str = "BLOCKED") -> bytes:
        parts = PurePosixPath(rel).parts
        if (
            not parts
            or PurePosixPath(rel).is_absolute()
            or any(p in ("", ".", "..") for p in parts)
        ):
            raise Outcome("BLOCKED", "AUTHORITY_PATH_UNRESOLVED", path=rel)
        commit = self._object(self.revision, "commit")
        first = commit.split(b"\n", 1)[0]
        tree_oid = first[5:].decode("ascii", "replace")
        if not first.startswith(b"tree ") or not _SHA1.fullmatch(tree_oid):
            raise Outcome("REJECTED", "AUTHORITY_COMMIT_MALFORMED", revision=self.revision)
        missing = Outcome(missing_status, f"{what}_UNREADABLE", path=rel, revision=self.revision)
        oid, mode = tree_oid, b"40000"
        for part in parts:
            if mode != b"40000":
                raise missing
            entry = self._entry(self._object(oid, "tree"), part.encode("utf-8"))
            if entry is None:
                raise missing
            mode, oid = entry
        if mode not in (b"100644", b"100755"):
            raise missing
        return self._object(oid, "blob")

    def names(self, rel: str, what: str, missing_status: str = "BLOCKED") -> list[str]:
        """The entry names of directory *rel* at the pinned revision, every tree hash-verified."""
        commit = self._object(self.revision, "commit")
        first = commit.split(b"\n", 1)[0]
        tree_oid = first[5:].decode("ascii", "replace")
        if not first.startswith(b"tree ") or not _SHA1.fullmatch(tree_oid):
            raise Outcome("REJECTED", "AUTHORITY_COMMIT_MALFORMED", revision=self.revision)
        missing = Outcome(missing_status, f"{what}_UNREADABLE", path=rel, revision=self.revision)
        oid = tree_oid
        for part in PurePosixPath(rel).parts:
            entry = self._entry(self._object(oid, "tree"), part.encode("utf-8"))
            if entry is None or entry[0] != b"40000":
                raise missing
            oid = entry[1]
        tree = self._object(oid, "tree")
        found: list[str] = []
        i = 0
        while i < len(tree):
            space = tree.index(b" ", i)
            nul = tree.index(b"\0", space)
            found.append(tree[space + 1 : nul].decode("utf-8", "replace"))
            i = nul + 21
        return found

    def load(self, rel: str, what: str) -> Any:
        raw = self.read(rel, what)
        try:
            return yaml.safe_load(raw)
        except Exception as exc:
            raise Outcome("REJECTED", f"{what}_MALFORMED", path=rel, error=str(exc)) from exc


def resolve_profile(tree: PinnedTree, spec: ProfileSpec) -> dict[str, Any]:
    """Resolve *spec*'s profile, its current digest, and the catalog and registry maps every
    declared source class needs, at the pinned revision."""
    registry = tree.load(SOURCES_PATH, "SOURCE_REGISTRY")
    catalog = tree.load(PROFILES_PATH, "PROFILE_CATALOG")
    profiles = [
        p
        for p in (catalog or {}).get("projection_profiles", [])
        if isinstance(p, dict) and p.get("id") == spec.ref
    ]
    if len(profiles) != 1:
        raise Outcome("BLOCKED", "PROFILE_UNRESOLVED", profile_ref=spec.ref, matches=len(profiles))
    profile = profiles[0]
    if profile.get("class") != spec.profile_class or profile.get("consumer") != spec.consumer:
        raise Outcome(
            "BLOCKED",
            "PROFILE_CONSUMER_MISMATCH",
            profile_ref=spec.ref,
            expected={"class": spec.profile_class, "consumer": spec.consumer},
            observed={"class": profile.get("class"), "consumer": profile.get("consumer")},
        )
    return {
        "profile": {"ref": spec.ref, "digest": content_digest(profile)},
        "profile_record": profile,
        "source_classes": catalog.get("source_classes") or {},
        "registry": {
            str(s.get("id")): str(s.get("path"))
            for s in (registry or {}).get("sources", [])
            if isinstance(s, dict)
            and s.get("id")
            and s.get("path")
            and s.get("canonical") is True
            and s.get("projection_allowed") is True
        },
    }


def resolve_law(tree: PinnedTree) -> dict[str, Any]:
    """Resolve source, profile, and current digests at the pinned revision."""
    registry = tree.load(SOURCES_PATH, "SOURCE_REGISTRY")
    entries = [
        s
        for s in (registry or {}).get("sources", [])
        if isinstance(s, dict) and s.get("id") == SOURCE_REF
    ]
    if len(entries) != 1:
        raise Outcome(
            "BLOCKED", "CANONICAL_SOURCE_UNRESOLVED", source_ref=SOURCE_REF, matches=len(entries)
        )
    source = entries[0]
    if source.get("canonical") is not True or source.get("projection_allowed") is not True:
        raise Outcome("BLOCKED", "CANONICAL_SOURCE_NOT_PROJECTABLE", source_ref=SOURCE_REF)

    resolved = resolve_profile(tree, CODING_AGENT)
    profile = resolved["profile_record"]
    selectors = ((profile.get("sources") or {}).get(SOURCE_CLASS) or {}).get("selectors") or []
    if not isinstance(selectors, list) or not selectors:
        raise Outcome("BLOCKED", "PROFILE_SELECTOR_COVERAGE_INCOMPLETE", source_class=SOURCE_CLASS)
    selected_ids: list[str] = []
    for selector in selectors:
        match = ID_SELECTOR.fullmatch(str(selector))
        if match is None:
            # Only the exact-id form is re-selected here; anything else is Unknown.
            raise Outcome(
                "BLOCKED",
                "PROFILE_SELECTOR_FORM_UNRESOLVED",
                source_class=SOURCE_CLASS,
                selector=selector,
                supported='$.invariants[?(@.id=="<id>")]',
            )
        selected_ids.append(match.group(1))
    if len(set(selected_ids)) != len(selected_ids):
        raise Outcome("BLOCKED", "PROFILE_SELECTOR_DUPLICATE_IDENTITY", ids=selected_ids)
    class_artifact = (resolved["source_classes"].get(SOURCE_CLASS) or {}).get("canonical_artifact")
    if Path(str(source.get("path"))).name != class_artifact:
        raise Outcome(
            "BLOCKED",
            "SOURCE_CLASS_REGISTRY_CONFLICT",
            registry_path=source.get("path"),
            class_artifact=class_artifact,
        )

    raw = tree.read(str(source["path"]), "CANONICAL_SOURCE")
    document = yaml.safe_load(raw)
    records = [
        e for e in (document or {}).get("invariants", []) if isinstance(e, dict) and "id" in e
    ]
    # Record-preserving selection: each selected invariant is the whole source
    # record, in source order, and must resolve exactly once in the source.
    selected_entries: dict[str, Any] = {}
    for record in records:
        rid = str(record.get("id"))
        if rid in selected_ids:
            if rid in selected_entries:
                raise Outcome("REJECTED", "CANONICAL_INVARIANT_DECLARED_TWICE", invariant_id=rid)
            selected_entries[rid] = record
    unresolved = sorted(set(selected_ids) - set(selected_entries))
    if unresolved:
        raise Outcome("BLOCKED", "CANONICAL_INVARIANT_UNRESOLVED", invariant_ids=unresolved)
    # The whole profile record and the catalog maps a bundle verification needs to resolve
    # every declared source class, not only the one re-selected here.
    return {
        **resolved,
        "source": {"ref": SOURCE_REF, "path": str(source["path"]), "digest": bytes_digest(raw)},
        "selected_entries": selected_entries,
    }


def _mapping(doc: dict[str, Any], key: str, what: str) -> dict[str, Any]:
    value = doc.get(key)
    if not isinstance(value, dict):
        raise Outcome("REJECTED", f"{what}_{key.upper()}_NOT_A_MAPPING", observed=repr(value))
    return value


def projection_producers(tree: PinnedTree) -> list[str]:
    """Components `.github` assigns the projection role (`organizational_target`)."""
    vocabulary = tree.load(VOCABULARY_PATH, "VOCABULARY")
    targets = (vocabulary or {}).get("organizational_target")
    if not isinstance(targets, dict):
        raise Outcome("BLOCKED", "PRODUCER_ROLE_REGISTRY_UNRESOLVED", path=VOCABULARY_PATH)
    return sorted(
        str(name)
        for name, entry in targets.items()
        if isinstance(entry, dict) and PRODUCER_ROLE in (entry.get("role") or [])
    )


def _required(tree: PinnedTree, schema_path: str) -> tuple[list[str], dict[str, Any]]:
    schema = tree.load(schema_path, "UPSTREAM_SCHEMA")
    required = (schema or {}).get("required")
    if not isinstance(required, list) or not required:
        raise Outcome("BLOCKED", "UPSTREAM_SCHEMA_INCOMPLETE", path=schema_path)
    return [str(r) for r in required], (schema.get("properties") or {})


def _check_shape(doc: Any, tree: PinnedTree, schema_path: str, what: str) -> None:
    if not isinstance(doc, dict):
        raise Outcome("REJECTED", f"{what}_NOT_A_MAPPING")
    required, properties = _required(tree, schema_path)
    missing = sorted(set(required) - set(doc))
    if missing:
        raise Outcome(
            "REJECTED", f"{what}_MISSING_REQUIRED_FIELDS", missing=missing, schema=schema_path
        )
    for key, rule in properties.items():
        if isinstance(rule, dict) and "const" in rule and doc.get(key) != rule["const"]:
            raise Outcome(
                "REJECTED",
                f"{what}_CONST_MISMATCH",
                field=key,
                observed=doc.get(key),
                expected=rule["const"],
            )


def verify_projection(args: argparse.Namespace) -> dict[str, Any]:
    if (
        not args.artifact
        or not args.receipt
        or not Path(args.artifact).is_file()
        or not Path(args.receipt).is_file()
    ):
        raise Outcome(
            "BLOCKED",
            "BLOCKED_UPSTREAM_PROJECTION_PRODUCER",
            detail="no externally supplied producer-emitted projection and receipt; this run"
            " never produces one, and local law is no substitute",
            artifact=args.artifact,
            receipt=args.receipt,
        )
    artifact_path, receipt_path = Path(args.artifact), Path(args.receipt)
    root = Path(args.authority_root)
    coordinates = authority_root(root, args.expect_revision)
    tree = PinnedTree(root, coordinates["revision"])
    law = resolve_law(tree)

    artifact = _load(artifact_path, "ARTIFACT", missing_status="BLOCKED")
    _check_shape(artifact, tree, ARTIFACT_SCHEMA_PATH, "ARTIFACT")
    if artifact["projection_profile_ref"] != PROFILE_REF:
        raise Outcome(
            "REJECTED",
            "PROFILE_IDENTITY_MISMATCH",
            observed=artifact["projection_profile_ref"],
            expected=PROFILE_REF,
        )
    if artifact["source_ref"] != SOURCE_REF:
        raise Outcome(
            "REJECTED",
            "SOURCE_IDENTITY_MISMATCH",
            observed=artifact["source_ref"],
            expected=SOURCE_REF,
        )
    if artifact["source_digest"] != law["source"]["digest"]:
        raise Outcome(
            "STALE",
            "SOURCE_DIGEST_NOT_CURRENT",
            observed=artifact["source_digest"],
            current=law["source"]["digest"],
        )
    if artifact["projection_profile_digest"] != law["profile"]["digest"]:
        raise Outcome(
            "STALE",
            "PROFILE_DIGEST_NOT_CURRENT",
            observed=artifact["projection_profile_digest"],
            current=law["profile"]["digest"],
        )
    # The producer digests the whole envelope minus its own digest field (the
    # convention `l9-semantic-compiler` emits and the architecture-intelligence
    # consumer verifies), so a change to any binding coordinate, not only the
    # payload, refutes the digest.
    payload = artifact["payload"]
    if artifact["projection_digest"] != content_digest(
        {k: v for k, v in artifact.items() if k != "projection_digest"}
    ):
        raise Outcome(
            "REJECTED", "PROJECTION_DIGEST_MISMATCH", observed=artifact["projection_digest"]
        )

    # Fidelity: digests are unkeyed, so the only anchor against a forged but
    # self-consistent artifact is the canonical source at the bound revision.
    # Selection is record-preserving: the payload carries the one selected
    # section, holding each selected source record whole, in source order.
    if (
        not isinstance(payload, dict)
        or set(payload) != {PAYLOAD_SECTION}
        or not isinstance(payload[PAYLOAD_SECTION], list)
        or not all(isinstance(e, dict) and "id" in e for e in payload[PAYLOAD_SECTION])
    ):
        raise Outcome(
            "BLOCKED",
            "PAYLOAD_SHAPE_UNRESOLVED",
            expected="mapping with exactly one '" + PAYLOAD_SECTION + "' list of invariant"
            " records selected by exact id",
        )
    entries = payload[PAYLOAD_SECTION]
    if not all(isinstance(e["id"], str) for e in entries):
        raise Outcome("REJECTED", "PAYLOAD_IDENTITY_NOT_A_STRING")
    ids = [e["id"] for e in entries]
    if len(ids) != len(set(ids)):
        raise Outcome("REJECTED", "PAYLOAD_DUPLICATE_IDENTITY")
    expected = law["selected_entries"]
    if set(ids) != set(expected):
        raise Outcome(
            "REJECTED",
            "PAYLOAD_SELECTOR_COVERAGE_MISMATCH",
            missing=sorted(set(expected) - set(ids)),
            extra=sorted(set(ids) - set(expected)),
        )
    if ids != list(expected):
        raise Outcome("REJECTED", "PAYLOAD_NOT_IN_SOURCE_ORDER", observed=ids)
    altered = sorted(
        i for i, e in zip(ids, entries) if content_digest(e) != content_digest(expected[i])
    )
    if altered:
        raise Outcome("REJECTED", "PAYLOAD_NOT_FAITHFUL_TO_SOURCE", altered=altered)

    receipt = _load(receipt_path, "RECEIPT", missing_status="BLOCKED")
    _check_shape(receipt, tree, RECEIPT_SCHEMA_PATH, "RECEIPT")
    if receipt["operation"] != "projection" or receipt["result"] != "pass":
        raise Outcome(
            "REJECTED",
            "RECEIPT_NOT_A_PASSING_PROJECTION",
            operation=receipt["operation"],
            result=receipt["result"],
        )
    profile = _mapping(receipt, "profile", "RECEIPT")
    if (
        profile.get("ref") != PROFILE_REF
        or profile.get("digest") != artifact["projection_profile_digest"]
    ):
        raise Outcome("REJECTED", "RECEIPT_PROFILE_MISMATCH", receipt_profile=profile)
    inputs = receipt.get("inputs")
    if not isinstance(inputs, list):
        raise Outcome("REJECTED", "RECEIPT_INPUTS_NOT_A_LIST", observed=repr(inputs))
    if {"ref": SOURCE_REF, "digest": artifact["source_digest"]} not in [
        {"ref": i.get("ref"), "digest": i.get("digest")} for i in inputs if isinstance(i, dict)
    ]:
        raise Outcome("REJECTED", "RECEIPT_INPUT_NOT_BOUND", inputs=inputs)
    # The producer names its output `<profile>#<source>`; the receipt must bind
    # exactly this artifact, not another source of the same profile.
    output = _mapping(receipt, "output", "RECEIPT")
    if (
        output.get("ref") != f"{PROFILE_REF}#{SOURCE_REF}"
        or output.get("digest") != artifact["projection_digest"]
    ):
        raise Outcome("REJECTED", "RECEIPT_OUTPUT_NOT_BOUND", output=receipt.get("output"))
    if receipt["receipt_digest"] != content_digest(
        {k: v for k, v in receipt.items() if k != "receipt_digest"}
    ):
        raise Outcome("REJECTED", "RECEIPT_DIGEST_MISMATCH", observed=receipt["receipt_digest"])
    producer = _mapping(receipt, "producer_identity", "RECEIPT")
    if not producer.get("compiler") or not producer.get("version"):
        raise Outcome("REJECTED", "RECEIPT_PRODUCER_UNIDENTIFIED")
    # The artifact names its producer too; the whole identity must agree with the
    # receipt's, not only the compiler and version, so differing build or
    # revision coordinates cannot hide behind two self-consistent digests.
    generated_by = artifact.get("generated_by")
    if not isinstance(generated_by, dict) or generated_by != producer:
        raise Outcome(
            "REJECTED",
            "ARTIFACT_PRODUCER_MISMATCH",
            generated_by=generated_by,
            producer_identity=producer,
        )
    # Receipts are unkeyed: this narrows identity to the upstream-assigned
    # producer role but cannot authenticate it (an upstream signing gap).
    producers = projection_producers(tree)
    if producer["compiler"] not in producers:
        raise Outcome(
            "REJECTED",
            "RECEIPT_PRODUCER_NOT_ASSIGNED_PROJECTION_ROLE",
            observed=producer["compiler"],
            assigned=producers,
        )

    required = list(dict.fromkeys(args.require_invariant or []))
    unknown = [i for i in required if i not in expected]
    if unknown:
        raise Outcome("BLOCKED", "REQUIRED_INVARIANT_NOT_PROJECTED", invariant_ids=unknown)
    applicable = required or ids
    return {
        "status": "BOUND",
        "reason": "PROJECTION_VERIFIED",
        "authority_root": coordinates,
        "profile": law["profile"],
        "source": law["source"],
        "projection": {
            "digest": artifact["projection_digest"],
            "file_digest": bytes_digest(artifact_path.read_bytes()),
        },
        "receipt": {
            "identity": receipt["receipt_identity"],
            "digest": receipt["receipt_digest"],
            "producer": producer,
            # Receipts are unkeyed: the role is checked, the identity is not proven.
            "producer_authentication": "unauthenticated_unkeyed_receipt",
        },
        "applicable_invariants": [
            {"id": i, "digest": content_digest(expected[i])} for i in applicable
        ],
        "projected_invariant_count": len(expected),
    }


def verify_prior(args: argparse.Namespace) -> dict[str, Any]:
    """Re-verify an earlier binding under `.github` invalidation rules.

    A prior record is never trusted on its own: its artifact and receipt are
    re-verified against the current authority root, and every bound digest must
    still match.
    """
    prior = _load(Path(args.prior_binding), "PRIOR_BINDING")
    if not isinstance(prior, dict) or prior.get("status") != "BOUND":
        raise Outcome("BLOCKED", "PRIOR_BINDING_NOT_BOUND")
    bound = prior.get("applicable_invariants")
    if (
        not isinstance(bound, list)
        or not bound
        or not all(
            isinstance(i, dict)
            and isinstance(i.get("id"), str)
            and isinstance(i.get("digest"), str)
            for i in bound
        )
    ):
        raise Outcome("BLOCKED", "PRIOR_BINDING_MALFORMED", field="applicable_invariants")
    prior_root = prior.get("authority_root")
    prior_revision = prior_root.get("revision") if isinstance(prior_root, dict) else None
    if not isinstance(prior_revision, str) or not re.fullmatch(r"[0-9a-f]{40}", prior_revision):
        raise Outcome("BLOCKED", "PRIOR_BINDING_MALFORMED", field="authority_root.revision")
    if args.require_invariant:
        raise Outcome("BLOCKED", "PRIOR_BINDING_SELECTION_IS_FIXED")

    root = Path(args.authority_root)
    coordinates = authority_root(root, args.expect_revision)
    law = resolve_law(PinnedTree(root, coordinates["revision"]))
    current = law["selected_entries"]
    affected = sorted(
        i["id"]
        for i in bound
        if i["id"] not in current or content_digest(current[i["id"]]) != i["digest"]
    )
    record = {
        "authority_root": coordinates,
        "prior_revision": prior_revision,
        "revision_changed": prior_revision != coordinates["revision"],
        "affected_applicable_invariants": affected,
    }
    if prior.get("source", {}).get("digest") != law["source"]["digest"]:
        raise Outcome("STALE", "SOURCE_DIGEST_CHANGED", **record)
    if prior.get("profile", {}).get("digest") != law["profile"]["digest"]:
        raise Outcome("STALE", "PROFILE_DIGEST_CHANGED", **record)
    if affected:
        raise Outcome("STALE", "APPLICABLE_INVARIANT_DIGEST_CHANGED", **record)

    args.require_invariant = [i["id"] for i in bound]
    reverified = verify_bundle(args) if getattr(args, "bundle", None) else verify_projection(args)
    if reverified["projection"]["digest"] != prior.get("projection", {}).get("digest"):
        raise Outcome("STALE", "PROJECTION_DIGEST_CHANGED", **record)
    reason = (
        "UPSTREAM_REVISION_CHANGED_WITHOUT_DEPENDENCY_IMPACT"
        if record["revision_changed"]
        else "UNCHANGED"
    )
    return {**reverified, "status": "CURRENT", "reason": reason, **record}


def _profile_sources(law: dict[str, Any]) -> list[dict[str, str]]:
    """Every source class the pinned profile declares, in order, with its ref and path."""
    profile = law["profile_record"]
    declared = profile.get("sources")
    if not isinstance(declared, dict) or not declared:
        raise Outcome("BLOCKED", "PROFILE_SOURCES_UNRESOLVED", profile_ref=law["profile"]["ref"])
    by_file = {Path(p).name: ref for ref, p in law["registry"].items()}
    sources: list[dict[str, str]] = []
    for cls in declared:
        artifact = (law["source_classes"].get(cls) or {}).get("canonical_artifact")
        ref = by_file.get(str(artifact))
        if ref is None:
            raise Outcome("BLOCKED", "SOURCE_CLASS_UNRESOLVED", source_class=cls, artifact=artifact)
        sources.append({"source_class": str(cls), "source_ref": ref, "path": law["registry"][ref]})
    return sources


def verify_receipt(
    path: Path,
    *,
    tree: PinnedTree | None,
    operation: str,
    subject: str,
    output_digest: str,
    profile: dict[str, Any],
    inputs: list[dict[str, Any]],
    payload_schema: str,
    revision: str,
    source_class: str,
) -> dict[str, Any]:
    """One producer receipt, bound to exactly the output it claims to have produced.

    It must be a passing *operation* with no unresolved criterion, prove *payload_schema*, name
    *subject* and *output_digest*, carry *profile*, list every one of *inputs*, govern at
    *revision* of the canonical owner, and digest to itself. With a pinned *tree* its shape is
    checked against the upstream receipt schema; without one (structural inspection), against
    the receipt identity only."""
    receipt = _load(path, "RECEIPT")
    if tree is not None:
        _check_shape(receipt, tree, RECEIPT_SCHEMA_PATH, "RECEIPT")
    elif not isinstance(receipt, dict):
        raise Outcome("REJECTED", "RECEIPT_NOT_A_MAPPING", source_class=source_class)
    elif receipt.get("schema") != RECEIPT_SCHEMA_ID or receipt.get("receipt_type") != RECEIPT_TYPE:
        raise Outcome(
            "REJECTED",
            "RECEIPT_CONST_MISMATCH",
            source_class=source_class,
            observed={"schema": receipt.get("schema"), "receipt_type": receipt.get("receipt_type")},
        )
    basis = receipt.get("verification_basis") or {}
    # A schema-valid receipt for another operation (derivation, rendering) proves nothing about
    # the output being consumed.
    if (
        receipt.get("operation") != operation
        or receipt.get("result") != "pass"
        or (basis.get("unresolved_criteria") or []) != []
    ):
        raise Outcome(
            "REJECTED",
            f"RECEIPT_NOT_A_PASSING_{operation.upper()}",
            source_class=source_class,
            operation=receipt.get("operation"),
            result=receipt.get("result"),
            unresolved=basis.get("unresolved_criteria"),
        )
    criterion = (basis.get("criteria") or {}).get(PAYLOAD_SCHEMA_CRITERION) or {}
    if criterion.get("status") != "pass" or criterion.get("schema") != payload_schema:
        raise Outcome(
            "REJECTED",
            "RECEIPT_PAYLOAD_SCHEMA_MISMATCH",
            source_class=source_class,
            expected=payload_schema,
            observed=criterion,
        )
    output = _mapping(receipt, "output", "RECEIPT")
    if (
        receipt.get("exact_subject_ref") != subject
        or output.get("ref") != subject
        or output.get("digest") != output_digest
    ):
        raise Outcome("REJECTED", "RECEIPT_OUTPUT_NOT_BOUND", source_class=source_class)
    if receipt.get("profile") != profile:
        raise Outcome("REJECTED", "RECEIPT_PROFILE_MISMATCH", source_class=source_class)
    listed = [
        {"ref": i.get("ref"), "digest": i.get("digest")}
        for i in (receipt.get("inputs") or [])
        if isinstance(i, dict)
    ]
    unbound = [i for i in inputs if i not in listed]
    if unbound:
        raise Outcome(
            "REJECTED", "RECEIPT_INPUT_NOT_BOUND", source_class=source_class, missing=unbound
        )
    governing = _mapping(receipt, "governing_coordinates", "RECEIPT")
    if governing.get("repository") != OWNER_REPOSITORY or governing.get("revision") != revision:
        raise Outcome(
            "REJECTED",
            "RECEIPT_REVISION_MISMATCH",
            source_class=source_class,
            observed={
                "repository": governing.get("repository"),
                "revision": governing.get("revision"),
            },
        )
    if receipt.get("receipt_digest") != content_digest(
        {k: v for k, v in receipt.items() if k != "receipt_digest"}
    ):
        raise Outcome("REJECTED", "RECEIPT_DIGEST_MISMATCH", source_class=source_class)
    _mapping(receipt, "producer_identity", "RECEIPT")
    return receipt


# Fields every structural check reads; with a pinned tree the upstream schema's `required` list
# is checked instead.
_ARTIFACT_FIELDS = (
    "projection_profile_ref",
    "projection_profile_digest",
    "source_ref",
    "source_digest",
    "projection_digest",
    "payload",
)
_LOCK_COMPONENT_FIELDS = (
    "path",
    "receipt",
    "sha256",
    "source_ref",
    "source_digest",
    "projection_digest",
)


# --------------------------------------------------------------------------- selection currency
#
# ADR-0056: a component is current when what its pinned profile SELECTS from the source is
# unchanged, not when the whole source file is byte-identical. The selectors are read from the
# profile at the LOCK's revision; the selection is compared, canonically and per selector, at the
# lock revision and at the verifier's pin. The evaluator is Quantum-L9/.github's own
# ``select_payload`` (l9.selector/v1), loaded read-only and hash-checked from the pin: this
# repository authors no selector semantics. The whole-file digest survives only as the diagnostic
# ``file_changed``.

SELECTOR_EVALUATOR_PATH = (
    ".claude/skills/l9-projection-admission/scripts/check_admission_closure.py"
)
_SELECTOR_EVALUATOR_API = ("parse_selector", "select_payload", "SelectorError")


class SelectorEvaluator(NamedTuple):
    parse: Callable[[Any], Any]
    select: Callable[[Any, list[str]], Any]
    error: type[Exception]
    revision: str


_EVALUATORS: dict[tuple[str, str], SelectorEvaluator] = {}


class _PinnedSourceLoader(importlib.abc.SourceLoader):
    """Import a module from bytes already read and hash-checked through ``PinnedTree``."""

    def __init__(self, raw: bytes, path: str) -> None:
        self._raw = raw
        self._path = path

    def get_filename(self, fullname: str) -> str:
        return self._path

    def get_data(self, path: str | bytes) -> bytes:
        return self._raw


@contextlib.contextmanager
def _registered_while_executing(module: ModuleType) -> Iterator[None]:
    """Hold *module* in ``sys.modules`` for the length of its own execution only.

    ``dataclasses`` (and ``typing``) look a class's module up by name while the class body runs,
    so the module must be there then. The name carries the revision, never collides, and is
    removed (or the previous entry restored) as soon as execution ends.
    """
    name = module.__name__
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        yield
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


def _trusted_library_dirs() -> tuple[Path, ...]:
    """The interpreter's own library trees: stdlib and site-packages, nothing else."""
    found: list[Path] = []
    for key in ("stdlib", "platstdlib", "purelib", "platlib"):
        value = sysconfig.get_paths().get(key)
        if value:
            found.append(Path(value).resolve())
    for value in [*site.getsitepackages(), site.getusersitepackages()]:
        found.append(Path(value).resolve())
    return tuple(found)


class _PinnedScriptsFinder(importlib.abc.MetaPathFinder):
    """Find a skill's sibling modules in the SAME pinned commit as its main file.

    Rooted at the skill's ``scripts/`` directory, every byte read through ``PinnedTree`` (so
    hash-verified against the pin). A name whose top-level component is a pinned entry is owned
    here: found in the pinned tree, or not found at all. There is no working-copy fallback.
    The finder is never put on ``sys.meta_path``; ``_PinnedImporter`` consults it privately.
    """

    def __init__(self, tree: PinnedTree, scripts_dir: str, prefix: str) -> None:
        self._tree = tree
        self._dir = scripts_dir
        self._prefix = prefix
        entries = tree.names(scripts_dir, "PINNED_SCRIPTS")
        self.owned = {
            e[:-3] if e.endswith(".py") else e for e in entries if "." not in e or e.endswith(".py")
        }

    def find_spec(self, fullname: str, path: Any = None, target: Any = None) -> Any:
        if fullname.split(".")[0] not in self.owned:
            return None
        rel = f"{self._dir}/{fullname.replace('.', '/')}"
        for candidate, package in ((f"{rel}.py", False), (f"{rel}/__init__.py", True)):
            try:
                raw = self._tree.read(candidate, "PINNED_SIBLING")
            except Outcome:
                continue
            loader = _PinnedSourceLoader(raw, candidate)
            return importlib.util.spec_from_loader(
                f"{self._prefix}.{fullname}", loader, origin=candidate, is_package=package
            )
        raise ModuleNotFoundError(f"No module named {fullname!r} in the pinned tree", name=fullname)


_MATERIALIZED: dict[tuple[str, str], Path] = {}


def _materialize_pinned_dir(tree: PinnedTree, rel_dir: str) -> Path:
    """A private on-disk copy of *rel_dir* at the pinned revision, every byte via ``PinnedTree``.

    Created once per (repository, revision, directory) in a fresh ``mkdtemp`` directory (mode
    0700) and removed at interpreter exit. Only regular files and subdirectories the pinned tree
    lists are written; nothing is read from a working copy.
    """
    key = (f"{tree.revision}:{rel_dir}", str(tree.root))
    if key in _MATERIALIZED:
        return _MATERIALIZED[key]
    base = Path(tempfile.mkdtemp(prefix=f"l9-pinned-{tree.revision[:12]}-"))
    atexit.register(shutil.rmtree, base, True)

    def copy(rel: str, dest: Path) -> None:
        dest.mkdir(parents=True, exist_ok=True)
        for name in tree.names(rel, "PINNED_SCRIPTS"):
            child = f"{rel}/{name}"
            try:
                raw = tree.read(child, "PINNED_SIBLING")
            except Outcome:
                try:
                    tree.names(child, "PINNED_SCRIPTS")
                except Outcome:
                    continue  # neither a blob nor a tree (e.g. a symlink): not materialized
                copy(child, dest / name)
                continue
            (dest / name).write_bytes(raw)

    copy(rel_dir, base)
    _MATERIALIZED[key] = base
    return base


class _PinnedImporter:
    """Per-load ``__import__`` for modules executed from a pinned commit.

    Sibling imports (also the function-level ones executed later) resolve through the pinned
    finder into a cache private to this load; nothing is added to ``sys.modules`` or
    ``sys.meta_path``. Any other import is the ordinary one, accepted only when it resolves
    inside the interpreter's own libraries, so a same-named file in a working copy is never used.
    """

    def __init__(self, tree: PinnedTree, scripts_dir: str, prefix: str) -> None:
        self.finder = _PinnedScriptsFinder(tree, scripts_dir, prefix)
        self.prefix = prefix
        self.revision = tree.revision
        self.cache: dict[str, ModuleType] = {}
        self.builtins = dict(vars(builtins))
        self.builtins["__import__"] = self._import
        self._library_dirs = _trusted_library_dirs()
        self._scripts_dir = scripts_dir
        self._materialized = _materialize_pinned_dir(tree, scripts_dir)

    def adopt(self, plain_name: str, module: ModuleType, rel: str) -> None:
        module.__dict__["__builtins__"] = self.builtins
        # A module that derives a path from ``__file__`` (``admission_runtime`` runs its sibling
        # ``legacy_reader_driver.py`` as a subprocess) gets the private copy of the SAME pinned,
        # hash-verified bytes: never a working copy, never another revision.
        module.__dict__["__file__"] = str(
            self._materialized / PurePosixPath(rel).relative_to(self._scripts_dir)
        )
        self.cache[plain_name] = module

    def load(self, plain_name: str) -> ModuleType:
        if plain_name in self.cache:
            return self.cache[plain_name]
        parent: ModuleType | None = None
        if "." in plain_name:
            parent = self.load(plain_name.rsplit(".", 1)[0])
        spec = self.finder.find_spec(plain_name)
        if spec is None:
            raise ModuleNotFoundError(f"No module named {plain_name!r}", name=plain_name)
        module = importlib.util.module_from_spec(spec)
        self.adopt(plain_name, module, str(spec.origin))
        try:
            assert spec.loader is not None
            with _registered_while_executing(module):
                spec.loader.exec_module(module)  # type: ignore[attr-defined]
        except BaseException:
            self.cache.pop(plain_name, None)
            raise
        if parent is not None:
            setattr(parent, plain_name.rsplit(".", 1)[1], module)
        return module

    def _plain(self, name: str, globals_: Any, level: int) -> str:
        if not level:
            return name
        package = str((globals_ or {}).get("__package__") or "")
        plain = package[len(self.prefix) + 1 :] if package.startswith(self.prefix + ".") else ""
        base = plain.rsplit(".", level - 1)[0] if level > 1 and "." in plain else plain
        return f"{base}.{name}" if name else base

    def _check_library(self, top: str) -> None:
        module = sys.modules.get(top)
        origin = getattr(module, "__file__", None)
        if origin is None:
            return  # built-in, frozen or namespace package
        resolved = Path(origin).resolve()
        if not any(resolved == d or d in resolved.parents for d in self._library_dirs):
            raise ModuleNotFoundError(
                f"No module named {top!r} in the pinned tree; "
                f"{origin} is outside the interpreter's libraries",
                name=top,
            )

    def _import(
        self,
        name: str,
        globals: Any = None,  # noqa: A002 - the signature of builtins.__import__
        locals: Any = None,  # noqa: A002
        fromlist: Any = (),
        level: int = 0,
    ) -> Any:
        absolute = self._plain(name, globals, level)
        top = absolute.split(".")[0]
        if top in self.finder.owned:
            leaf = self.load(absolute)
            if not fromlist:
                return self.load(top)
            for item in fromlist:
                if item != "*" and not hasattr(leaf, item):
                    try:
                        self.load(f"{absolute}.{item}")
                    except ModuleNotFoundError:
                        pass  # not a submodule: the import statement reports the missing name
            return leaf
        module = builtins.__import__(name, globals, locals, fromlist, level)
        self._check_library(top)
        return module


def _load_pinned_module(root: Path, revision: str, module_name: str, what: str) -> ModuleType:
    """The authority's admission-closure module at *revision*, with its sibling modules.

    ``check_admission_closure.py`` imports ``admission_runtime``, ``admission_errors`` and the
    ``legacy`` subpackage from its own ``scripts/`` directory. All of them come from the SAME
    hash-verified commit through ``PinnedTree``; never a working tree, never another revision.
    """
    tree = PinnedTree(root, revision)
    raw = tree.read(SELECTOR_EVALUATOR_PATH, what)
    scripts_dir = str(PurePosixPath(SELECTOR_EVALUATOR_PATH).parent)
    importer = _PinnedImporter(tree, scripts_dir, module_name)
    loader = _PinnedSourceLoader(raw, SELECTOR_EVALUATOR_PATH)
    spec = importlib.util.spec_from_loader(module_name, loader, origin=SELECTOR_EVALUATOR_PATH)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    importer.adopt(PurePosixPath(SELECTOR_EVALUATOR_PATH).stem, module, SELECTOR_EVALUATOR_PATH)
    with _registered_while_executing(module):
        loader.exec_module(module)
    return module


def load_selector_evaluator(root: Path, revision: str) -> SelectorEvaluator:
    """`.github`'s selector evaluator at *revision*, read through ``PinnedTree``; else BLOCKED."""
    key = (str(root), revision)
    if key in _EVALUATORS:
        return _EVALUATORS[key]
    try:
        # The authority's own evaluator module and its sibling modules, imported from the
        # hash-verified commit objects at the pinned revision (never from a working tree).
        module = _load_pinned_module(
            root, revision, f"l9_selector_evaluator_{revision}", "SELECTOR_EVALUATOR"
        )
        api = [getattr(module, name, None) for name in _SELECTOR_EVALUATOR_API]
    except Outcome as exc:
        raise Outcome(
            "BLOCKED",
            "SELECTOR_EVALUATOR_UNAVAILABLE",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            cause=exc.reason,
        ) from exc
    except Exception as exc:  # any failure to load is Unknown, never current
        raise Outcome(
            "BLOCKED",
            "SELECTOR_EVALUATOR_UNAVAILABLE",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            module=getattr(exc, "name", None),
            error=f"{type(exc).__name__}: {exc}",
        ) from exc
    parse, select, error = api
    if not (callable(parse) and callable(select) and isinstance(error, type)):
        raise Outcome(
            "BLOCKED",
            "SELECTOR_EVALUATOR_UNAVAILABLE",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            missing=[n for n, v in zip(_SELECTOR_EVALUATOR_API, api) if v is None],
        )
    evaluator = SelectorEvaluator(parse, select, error, revision)
    mismatches = selector_parity_mismatches(evaluator)
    if mismatches:
        raise Outcome(
            "BLOCKED",
            "SELECTOR_EVALUATOR_PARITY_MISMATCH",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            mismatches=mismatches,
        )
    _EVALUATORS[key] = evaluator
    return evaluator


SELECTOR_PARITY_PATH = Path(__file__).resolve().with_name("selector_parity.json")


def selector_parity_mismatches(
    evaluator: SelectorEvaluator, parity_path: Path = SELECTOR_PARITY_PATH
) -> list[str]:
    """The committed parity cases the evaluator does not reproduce (empty when it matches).

    Six selector forms with exact expected selections, and selectors that must raise. A change
    in the authority's evaluator behaviour therefore fails closed here, never silently."""
    try:
        parity = json.loads(parity_path.read_text(encoding="utf-8"))
        document, cases, errors = parity["document"], parity["cases"], parity["errors"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"parity fixture unreadable: {exc}"]
    mismatches: list[str] = []
    for case in cases:
        try:
            got = evaluator.select(document, [case["selector"]])
        except Exception as exc:  # an exception on a valid form is a mismatch
            mismatches.append(f"{case['form']} {case['selector']}: raised {exc}")
            continue
        if content_digest(got) != content_digest(case["expected"]):
            mismatches.append(f"{case['form']} {case['selector']}: selection differs")
    for case in errors:
        try:
            evaluator.select(document, [case["selector"]])
        except evaluator.error:
            continue
        except Exception as exc:
            mismatches.append(f"{case['form']} {case['selector']}: raised {type(exc).__name__}")
            continue
        mismatches.append(f"{case['form']} {case['selector']}: did not refuse")
    return mismatches


_REGISTERED_PATHS: dict[tuple[str, str], dict[str, str]] = {}


def _registered_paths(tree: PinnedTree) -> dict[str, str]:
    cached = _REGISTERED_PATHS.get((str(tree.root), tree.revision))
    if cached is not None:
        return cached
    registry = tree.load(SOURCES_PATH, "SOURCE_REGISTRY")
    paths = {
        str(s.get("id")): str(s.get("path"))
        for s in (registry or {}).get("sources", [])
        if isinstance(s, dict) and s.get("id") and s.get("path")
    }
    _REGISTERED_PATHS[(str(tree.root), tree.revision)] = paths
    return paths


def _record_digests(value: Any) -> dict[str, str]:
    """id -> content digest of every id-bearing record anywhere in a selection."""
    found: dict[str, str] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("id"), str):
                found[node["id"]] = content_digest(node)
            for child in node.values():
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(value)
    return found


# The line ``_describe_change`` emits when a changed selection carries no id-bearing record.
_ID_LESS_CHANGE = "content changed under "


def _describe_change(selector: str, before: Any, after: Any) -> list[str]:
    was, now = _record_digests(before), _record_digests(after)
    changes = [f"{i} added under {selector}" for i in sorted(set(now) - set(was))]
    changes += [f"{i} removed under {selector}" for i in sorted(set(was) - set(now))]
    changes += [
        f"{i} changed under {selector}" for i in sorted(set(was) & set(now)) if was[i] != now[i]
    ]
    return changes or [f"{_ID_LESS_CHANGE}{selector}"]


def selection_currency(
    root: Path,
    *,
    lock_revision: str,
    pin_revision: str,
    profile_ref: str,
    source_class: str,
    source_ref: str,
    pinned_source_digest: str | None,
    pin_path: str | None = None,
) -> dict[str, Any]:
    """Is *source_class*'s selection current at *pin_revision*? The one currency check (ADR-0056).

    Returns ``{basis, file_changed, lock_revision, pin_revision, ...}`` when current; raises
    ``Outcome`` otherwise: STALE ``SOURCE_DIGEST_NOT_CURRENT`` (basis ``selection``) naming every
    changed entry id per selector, STALE ``SELECTOR_UNRESOLVED`` / ``SOURCE_UNPARSEABLE`` /
    ``SOURCE_UNREGISTERED``, REJECTED ``SELECTOR_OUTSIDE_GRAMMAR`` / ``PROFILE_SELECTORS_ABSENT``,
    STALE ``PROFILE_NOT_RESOLVABLE`` (profile absent at the lock revision), or BLOCKED
    ``SELECTOR_EVALUATOR_UNAVAILABLE``.
    """
    where = {
        "source_class": source_class,
        "source_ref": source_ref,
        "lock_revision": lock_revision,
        "pin_revision": pin_revision,
    }
    pin_tree = PinnedTree(root, pin_revision)
    if pin_path is None:
        pin_path = _registered_paths(pin_tree).get(source_ref)
        if pin_path is None:
            raise Outcome("STALE", "SOURCE_UNREGISTERED", **where)
    evidence = _admission_evidence()
    currency_extra = {
        "lock_revision": lock_revision,
        "profile_ref": profile_ref,
        "source_class": source_class,
        "source_ref": source_ref,
        "pinned_source_digest": pinned_source_digest,
        "pin_path": pin_path,
    }
    live_blob = PinnedTree(root, pin_revision).entry_oid(pin_path)
    # The source bytes are always read live and hash-verified, so an unreadable or rewritten
    # source object blocks a warm activation exactly as it blocks a cold one.
    current_raw = pin_tree.read(pin_path, "CANONICAL_SOURCE")
    current_digest = bytes_digest(current_raw)
    file_changed = pinned_source_digest is None or current_digest != pinned_source_digest
    if not file_changed:
        # Identical bytes under the same pinned profile cannot select anything different.
        return {"basis": "unchanged_source", "file_changed": False, **where}
    lock_tree = PinnedTree(root, lock_revision)
    # The baseline must be the bytes the bundle was cut from. If the lock's own revision does
    # not carry them, there is nothing trustworthy to compare a selection against: fail closed
    # exactly as the whole-file check did.
    lock_path = (
        _registered_paths(lock_tree).get(source_ref) if lock_revision != pin_revision else pin_path
    )
    baseline_raw = lock_tree.read(lock_path, "CANONICAL_SOURCE") if lock_path else None
    if baseline_raw is None or bytes_digest(baseline_raw) != pinned_source_digest:
        raise Outcome(
            "STALE",
            "SOURCE_DIGEST_NOT_CURRENT",
            basis="baseline_not_bound_to_lock",
            observed=pinned_source_digest,
            current=bytes_digest(current_raw),
            file_changed=True,
            **where,
        )
    catalog = lock_tree.load(PROFILES_PATH, "PROFILE_CATALOG")
    entries = [
        p
        for p in (catalog or {}).get("projection_profiles", [])
        if isinstance(p, dict) and p.get("id") == profile_ref
    ]
    if len(entries) != 1:
        raise Outcome(
            "STALE",
            "PROFILE_NOT_RESOLVABLE",
            profile_ref=profile_ref,
            matches=len(entries),
            **where,
        )
    selectors = ((entries[0].get("sources") or {}).get(source_class) or {}).get("selectors")
    if not isinstance(selectors, list) or not selectors:
        raise Outcome("REJECTED", "PROFILE_SELECTORS_ABSENT", profile_ref=profile_ref, **where)
    if isinstance(live_blob, str) and live_blob:
        # The current, baseline, and catalog bytes above were all read live. Only the
        # selection comparison below is reused: a derivation over the content-addressed blob,
        # the lock baseline, and the profile, every one of them bound in the record's key.
        cached_currency = evidence.lookup_currency(
            root, pin_revision, currency_extra, "blob:" + live_blob
        )
        if (
            cached_currency is not evidence._MISS
            and cached_currency["basis"] == "selection"
            and cached_currency["file_changed"] is True
        ):
            return {"basis": "selection", "file_changed": True, **where}
    evaluator = load_selector_evaluator(root, pin_revision)
    for selector in selectors:
        try:
            evaluator.parse(selector)
        except evaluator.error as exc:
            raise Outcome(
                "REJECTED", "SELECTOR_OUTSIDE_GRAMMAR", selector=selector, error=str(exc), **where
            ) from exc
    try:
        baseline = yaml.safe_load(baseline_raw)
    except yaml.YAMLError as exc:
        raise Outcome("REJECTED", "CANONICAL_SOURCE_MALFORMED", error=str(exc), **where) from exc
    try:
        current = yaml.safe_load(current_raw)
    except yaml.YAMLError as exc:
        raise Outcome("STALE", "SOURCE_UNPARSEABLE", error=str(exc), **where) from exc
    changes: list[str] = []
    for selector in selectors:
        try:
            before = evaluator.select(baseline, [selector])
        except evaluator.error as exc:
            raise Outcome(
                "REJECTED",
                "SELECTOR_UNRESOLVED_AT_LOCK",
                selector=selector,
                error=str(exc),
                **where,
            ) from exc
        try:
            after = evaluator.select(current, [selector])
        except evaluator.error as exc:
            raise Outcome(
                "STALE",
                "SELECTOR_UNRESOLVED",
                selector=selector,
                error=str(exc),
                changes=[f"{selector} selects nothing at {pin_revision[:12]} (removed or renamed)"],
                file_changed=True,
                **where,
            ) from exc
        if content_digest(before) != content_digest(after):
            changes.extend(_describe_change(selector, before, after))
    if changes:
        raise Outcome(
            "STALE",
            "SOURCE_DIGEST_NOT_CURRENT",
            basis="selection",
            changes=changes,
            file_changed=True,
            **where,
        )
    current = {"basis": "selection", "file_changed": True, **where}
    evidence.store_currency(root, pin_revision, currency_extra, current, current_digest, live_blob)
    return current


def verify_content_at(
    root: Path,
    revision: str,
    lock: dict[str, Any],
    binding: dict[str, Any],
    compositions_path: str = "semantics/composition_profiles.yaml",
) -> None:
    """Every component's selection, and the bound profile and composition entries, are current
    at *revision*; the binding's expected source classes are exactly that profile's sources.

    The one copy of the architecture-intelligence / pr-audit currency check (both delegate here).
    Law bytes are read from hash-checked commit objects (``PinnedTree``)."""
    tree = PinnedTree(root, revision)
    pins = binding["input"]["authority"]
    # No stored evidence answers this check. Source registration, source bytes, and the
    # profile catalogs are authority, so every activation re-reads them hash-verified and
    # re-derives currency from them (the seal of a stored record is not proof of authority).
    # Only the selection comparison of a changed source reuses a derivation (selection_currency).
    for component in lock["components"]:
        selection_currency(
            root,
            lock_revision=lock["authority"]["revision"],
            pin_revision=revision,
            profile_ref=pins["projection_profile_ref"],
            source_class=component.get("source_class"),
            source_ref=component["source_ref"],
            pinned_source_digest=component["source_digest"],
        )
    for catalog_path, collection, ref, pinned in (
        (
            PROFILES_PATH,
            "projection_profiles",
            pins["projection_profile_ref"],
            pins["projection_profile_digest"],
        ),
        (
            compositions_path,
            "profiles",
            pins["composition_profile_ref"],
            pins["composition_profile_digest"],
        ),
    ):
        catalog = tree.load(catalog_path, "PROFILE_CATALOG")
        entries = [
            p
            for p in (catalog or {}).get(collection, [])
            if isinstance(p, dict) and p.get("id") == ref
        ]
        if len(entries) != 1:
            raise Outcome("STALE", "PROFILE_NOT_RESOLVABLE", ref=ref, matches=len(entries))
        if collection == "projection_profiles":
            # Source-set closure: the binding's expected classes are derived facts of this exact
            # canonical profile, never a second declaration that may drift from it.
            canonical = list((entries[0].get("sources") or {}).keys())
            expected = list(pins["expected_source_classes"])
            if canonical != expected:
                raise Outcome(
                    "REJECTED",
                    "EXPECTED_SOURCE_SET_MISMATCH",
                    ref=ref,
                    revision=revision,
                    missing_from_binding=[c for c in canonical if c not in expected],
                    absent_from_profile=[c for c in expected if c not in canonical],
                    order_differs=sorted(canonical) == sorted(expected),
                )
        current = content_digest(entries[0])
        if current != pinned:
            raise Outcome(
                "STALE", "PROFILE_DIGEST_NOT_CURRENT", ref=ref, pinned=pinned, current=current
            )


_CHANGE_LINE = re.compile(r"^(?P<id>\S+) (?:added|removed|changed) under ")


def _changed_entry_ids(changes: Any) -> list[str]:
    """Entry ids named by ``_describe_change`` lines (same module, same format).

    The id-less fallback line names no entry and contributes nothing.
    """
    found = {
        m.group("id")
        for line in (changes if isinstance(changes, list) else [])
        if isinstance(line, str)
        and not line.startswith(_ID_LESS_CHANGE)
        and (m := _CHANGE_LINE.match(line))
    }
    return sorted(found)


def selection_partition(
    root: Path,
    revision: str,
    lock: dict[str, Any],
    binding: dict[str, Any],
) -> dict[str, Any]:
    """Every component of *binding*'s bundle, judged by ``selection_currency`` at *revision*.

    Unlike ``verify_content_at`` it never stops at the first stale component: it returns the
    complete partition. ``reused`` components carry the currency ``basis`` (``unchanged_source``
    or ``selection``); ``affected`` components carry the refusal status, reason and the entry ids
    the change touched (empty when the refusal names none). Observational only: the partition
    is evidence of which projections a regeneration would touch and grants nothing.
    """
    lock_revision = lock["authority"]["revision"]
    profile_ref = binding["input"]["authority"]["projection_profile_ref"]
    reused: list[dict[str, Any]] = []
    affected: list[dict[str, Any]] = []
    for component in lock["components"]:
        where = {
            "source_class": component.get("source_class"),
            "source_ref": component.get("source_ref"),
        }
        try:
            result = selection_currency(
                root,
                lock_revision=lock_revision,
                pin_revision=revision,
                profile_ref=profile_ref,
                source_class=component.get("source_class"),
                source_ref=component["source_ref"],
                pinned_source_digest=component["source_digest"],
            )
        except Outcome as outcome:
            changes = outcome.detail.get("changes")
            affected.append(
                {
                    **where,
                    "status": outcome.status,
                    "reason": outcome.reason,
                    "basis": outcome.detail.get("basis"),
                    "changed_entry_ids": _changed_entry_ids(changes),
                    "changes": list(changes) if isinstance(changes, list) else [],
                }
            )
            continue
        reused.append({**where, "basis": result["basis"]})
    return {
        "profile_ref": profile_ref,
        "lock_revision": lock_revision,
        "pin_revision": revision,
        "components": len(lock["components"]),
        "reused": reused,
        "affected": affected,
    }


def verify_component(
    bundle: Path,
    entry: dict[str, Any],
    source: dict[str, Any],
    *,
    tree: PinnedTree | None,
    profile: dict[str, Any],
    payload_schema: str,
    revision: str,
    lock_producer: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """One bundle component: bytes, envelope, provenance, currency, receipt and producer.

    *source* names the class and the source it must project. With a pinned *tree* the envelope
    shape is checked against the upstream schema and the source must be byte-identical at the
    pin (``source["path"]``); without one only the producer's own claims are cross-checked.
    Returns the component record and the artifact."""
    cls = source["source_class"]
    for key in _LOCK_COMPONENT_FIELDS:
        if not isinstance(entry.get(key), str):
            raise Outcome("REJECTED", "LOCK_COMPONENT_MALFORMED", source_class=cls, field=key)
    if entry["source_ref"] != source["source_ref"]:
        raise Outcome(
            "REJECTED",
            "SOURCE_IDENTITY_MISMATCH",
            source_class=cls,
            observed=entry["source_ref"],
            expected=source["source_ref"],
        )
    artifact_path = bundle / entry["path"]
    try:
        raw = artifact_path.read_bytes()
    except OSError as exc:
        raise Outcome("BLOCKED", "ARTIFACT_UNREADABLE", path=str(artifact_path)) from exc
    if bytes_digest(raw) != entry["sha256"]:
        raise Outcome("REJECTED", "BUNDLE_BYTES_MISMATCH", path=entry["path"])
    artifact = _load(artifact_path, "ARTIFACT")
    if tree is not None:
        _check_shape(artifact, tree, ARTIFACT_SCHEMA_PATH, "ARTIFACT")
    elif not isinstance(artifact, dict) or artifact.get("schema") != ARTIFACT_SCHEMA_ID:
        raise Outcome("REJECTED", "ARTIFACT_CONST_MISMATCH", source_class=cls, field="schema")
    elif missing := [k for k in _ARTIFACT_FIELDS if k not in artifact]:
        raise Outcome(
            "REJECTED", "ARTIFACT_MISSING_REQUIRED_FIELDS", source_class=cls, missing=missing
        )
    if {
        "ref": artifact["projection_profile_ref"],
        "digest": artifact["projection_profile_digest"],
    } != profile:
        raise Outcome("REJECTED", "COMPONENT_PROFILE_MISMATCH", source_class=cls)
    if artifact["source_ref"] != source["source_ref"]:
        raise Outcome("REJECTED", "SOURCE_IDENTITY_MISMATCH", source_class=cls)
    if artifact["source_digest"] != entry["source_digest"]:
        raise Outcome("REJECTED", "COMPONENT_PROVENANCE_MISMATCH", source_class=cls)
    # Currency is judged on the selection (ADR-0056), never on the whole source file.
    currency = (
        selection_currency(
            tree.root,
            lock_revision=revision,
            pin_revision=tree.revision,
            profile_ref=profile["ref"],
            source_class=cls,
            source_ref=source["source_ref"],
            pinned_source_digest=artifact["source_digest"],
            pin_path=source["path"],
        )
        if tree is not None
        else None
    )
    if artifact["projection_digest"] != entry["projection_digest"] or artifact[
        "projection_digest"
    ] != content_digest({k: v for k, v in artifact.items() if k != "projection_digest"}):
        raise Outcome("REJECTED", "PROJECTION_DIGEST_MISMATCH", source_class=cls)
    receipt = verify_receipt(
        bundle / entry["receipt"],
        tree=tree,
        operation="projection",
        subject=f"{profile['ref']}#{source['source_ref']}",
        output_digest=artifact["projection_digest"],
        profile=profile,
        inputs=[{"ref": source["source_ref"], "digest": artifact["source_digest"]}],
        payload_schema=payload_schema,
        revision=revision,
        source_class=cls,
    )
    producer = receipt["producer_identity"]
    if artifact.get("generated_by") != producer:
        raise Outcome("REJECTED", "ARTIFACT_PRODUCER_MISMATCH", source_class=cls)
    if producer.get("compiler") != lock_producer.get("compiler") or producer.get(
        "version"
    ) != lock_producer.get("version"):
        raise Outcome("REJECTED", "LOCK_PRODUCER_MISMATCH", source_class=cls)
    component = {
        "source_class": cls,
        "source_ref": source["source_ref"],
        "source_digest": artifact["source_digest"],
        "projection_digest": artifact["projection_digest"],
        "receipt_identity": receipt.get("receipt_identity"),
    }
    if currency is not None:
        component["file_changed"] = currency["file_changed"]
        component["currency_basis"] = currency["basis"]
    return component, artifact


def verify_profile_bundle(
    root: Path,
    bundle: Path,
    expect_revision: str | None,
    spec: ProfileSpec,
    *,
    currency_revision: str | None = None,
) -> dict[str, Any]:
    """Verify every component of *spec*'s consumer-committed bundle against an exact checkout.

    The one bundle verification every consumer uses: lock identity, the authority checkout and
    its pin, the profile and its current digest, the declared source set in order, the producer
    role, and each component's bytes, envelope, provenance, currency and receipt. The lock is
    inventory, never authority: the revision it names must lie in the caller's pinned history.

    *currency_revision* (EVPROV-CURRENCY-ADMITTED): when given, the checkout is still proven at
    *expect_revision*, but the law is read and currency judged at *currency_revision*, which must
    lie in the checkout's history: the latest admitted release's head, so candidate bytes on
    main are not law a consumer is measured against.
    """
    lock_path = bundle / BUNDLE_LOCK
    if not lock_path.is_file():
        raise Outcome(
            "BLOCKED",
            "BLOCKED_UPSTREAM_PROJECTION_PRODUCER",
            detail="no consumer-committed bundle at this path; this run never produces one",
            bundle=str(bundle),
        )
    lock = _load(lock_path, "BUNDLE_LOCK")
    if not isinstance(lock, dict) or lock.get("schema") not in spec.lock_schemas:
        raise Outcome("REJECTED", "LOCK_SCHEMA_MISMATCH", expected=list(spec.lock_schemas))
    authority = _mapping(lock, "authority", "LOCK")
    if authority.get("repository") != OWNER_REPOSITORY or not (
        isinstance(authority.get("revision"), str) and _SHA1.fullmatch(authority["revision"])
    ):
        raise Outcome("REJECTED", "LOCK_AUTHORITY_IDENTITY_MISMATCH", observed=authority)
    coordinates = authority_root(root, expect_revision)
    pin = coordinates["revision"]
    if currency_revision is not None and currency_revision != pin:
        if not _SHA1.fullmatch(currency_revision):
            raise Outcome("BLOCKED", "CURRENCY_REVISION_MALFORMED", revision=currency_revision)
        if _git_raw(root, "merge-base", "--is-ancestor", currency_revision, pin)[0] != 0:
            raise Outcome(
                "STALE",
                "CURRENCY_REVISION_NOT_IN_PIN_HISTORY",
                currency_revision=currency_revision,
                pinned=pin,
            )
        pin = currency_revision
        coordinates = {**coordinates, "currency_revision": pin}
    # The bundle's bytes are bound to the revision its lock names; currency is judged at the
    # caller's pin. The lock revision must therefore lie in the pin's history, and every
    # source and the profile must be byte-identical at the pin (checked per component below).
    if authority["revision"] != pin and (
        _git_raw(root, "merge-base", "--is-ancestor", authority["revision"], pin)[0] != 0
    ):
        raise Outcome(
            "STALE",
            "LOCK_REVISION_NOT_IN_PIN_HISTORY",
            lock_revision=authority["revision"],
            pinned=pin,
        )
    # No stored evidence answers a bundle verification. Every check below either reads
    # authority (profile resolution and digest, payload schema, declared sources, producer
    # role, each component's source currency and receipt) or is a cheap byte comparison, so
    # all of it runs live on every activation: the seal of a stored record is not proof of
    # authority. Only the selection comparison inside source currency reuses a derivation.
    tree = PinnedTree(root, pin)
    law = resolve_profile(tree, spec)
    profile_pin = _mapping(lock, "projection_profile", "LOCK")
    if profile_pin.get("ref") != spec.ref:
        raise Outcome("REJECTED", "PROFILE_IDENTITY_MISMATCH", observed=profile_pin.get("ref"))
    if profile_pin.get("digest") != law["profile"]["digest"]:
        raise Outcome(
            "STALE",
            "PROFILE_DIGEST_NOT_CURRENT",
            observed=profile_pin.get("digest"),
            current=law["profile"]["digest"],
        )
    payload_schema = (law["profile_record"].get("output") or {}).get("schema")
    if payload_schema and spec.payload_schema and payload_schema != spec.payload_schema:
        raise Outcome(
            "REJECTED",
            "PAYLOAD_SCHEMA_PIN_MISMATCH",
            profile_ref=spec.ref,
            declared=payload_schema,
            pinned=spec.payload_schema,
        )
    payload_schema = payload_schema or spec.payload_schema
    if not isinstance(payload_schema, str) or not payload_schema:
        raise Outcome("BLOCKED", "PROFILE_OUTPUT_SCHEMA_UNRESOLVED", profile_ref=spec.ref)
    declared = _profile_sources(law)
    listed = lock.get("components")
    if not isinstance(listed, list) or not all(isinstance(c, dict) for c in listed):
        raise Outcome("REJECTED", "LOCK_COMPONENTS_MALFORMED")
    if [c.get("source_class") for c in listed] != [d["source_class"] for d in declared]:
        raise Outcome(
            "REJECTED",
            "BUNDLE_COMPONENTS_MISMATCH",
            declared=[d["source_class"] for d in declared],
            observed=[c.get("source_class") for c in listed],
        )
    lock_producer = _mapping(lock, "producer", "LOCK")
    producers = projection_producers(tree)
    if lock_producer.get("compiler") not in producers:
        raise Outcome(
            "REJECTED",
            "LOCK_PRODUCER_NOT_ASSIGNED_PROJECTION_ROLE",
            observed=lock_producer.get("compiler"),
            assigned=producers,
        )
    components: list[dict[str, Any]] = []
    entries: dict[str, dict[str, Any]] = {}
    for entry, source in zip(listed, declared):
        component, _ = verify_component(
            bundle,
            entry,
            source,
            tree=tree,
            profile=law["profile"],
            payload_schema=payload_schema,
            revision=authority["revision"],
            lock_producer=lock_producer,
        )
        components.append(component)
        entries[source["source_class"]] = entry
    verified = {
        "lock": lock,
        "lock_path": lock_path,
        "coordinates": coordinates,
        "tree": tree,
        "profile": law["profile"],
        "payload_schema": payload_schema,
        "producer": lock_producer,
        "components": components,
        "entries": entries,
    }
    return verified


def verify_bundle(args: argparse.Namespace) -> dict[str, Any]:
    """Verify Coding Agent's consumer-committed bundle: every declared class and the lock.

    Every component goes through `verify_profile_bundle`, the one bundle verification the
    architecture-intelligence consumer uses too; the `invariants` component additionally gets
    the record-level re-selection `verify_projection` performs.
    """
    bundle = Path(args.bundle)
    verified = verify_profile_bundle(
        Path(args.authority_root), bundle, args.expect_revision, CODING_AGENT
    )
    invariants_entry = verified["entries"].get(SOURCE_CLASS)
    if invariants_entry is None:
        raise Outcome("REJECTED", "BUNDLE_COMPONENTS_MISMATCH", missing=SOURCE_CLASS)

    # The invariants component is re-selected record for record from the pinned ledger.
    args.artifact = str(bundle / invariants_entry["path"])
    args.receipt = str(bundle / invariants_entry["receipt"])
    record = verify_projection(args)
    return {
        **record,
        "reason": "PROJECTION_BUNDLE_VERIFIED",
        "bundle": {
            "path": str(bundle),
            "lock_digest": bytes_digest(verified["lock_path"].read_bytes()),
            "authority": {
                "repository": OWNER_REPOSITORY,
                "revision": verified["lock"]["authority"]["revision"],
            },
            "producer": verified["producer"],
            "producer_authentication": "unauthenticated_unkeyed_receipt",
        },
        "components": verified["components"],
    }


def domain_spec(profile_ref: str) -> tuple[ProfileSpec, str]:
    """The ProfileSpec a domain profile is verified under, and its bundle directory name."""
    match = _DOMAIN_REF.fullmatch(profile_ref)
    if match is None:
        raise Outcome("BLOCKED", "DOMAIN_PROFILE_REF_UNRESOLVED", profile_ref=profile_ref)
    name = match.group(1).replace("-", "_")
    return ProfileSpec(profile_ref, DOMAIN_CLASS, f"semantic_domain.{name}"), name


def _binding_rules(tree: PinnedTree, catalog: dict[str, Any], binding: dict[str, Any]) -> None:
    """BINDING-001..004 on the canonical entry. A violation is upstream's, so BLOCKED."""
    ref = binding.get("id")
    profiles = (tree.load(PROFILES_PATH, "PROFILE_CATALOG") or {}).get("projection_profiles", [])
    required = binding.get("requires")
    conditional = binding.get("conditional") or []
    if not isinstance(required, list) or not required or not isinstance(conditional, list):
        raise Outcome("BLOCKED", "BINDING_RULE_VIOLATED", rule="BINDING-001", binding_ref=ref)
    conditional_refs = [c.get("profile") for c in conditional if isinstance(c, dict)]
    for profile_ref in [*required, *conditional_refs]:
        matches = [p for p in profiles if isinstance(p, dict) and p.get("id") == profile_ref]
        if len(matches) != 1 or matches[0].get("class") != DOMAIN_CLASS:
            raise Outcome(
                "BLOCKED",
                "BINDING_RULE_VIOLATED",
                rule="BINDING-001",
                binding_ref=ref,
                profile_ref=profile_ref,
            )
    activations = set((catalog.get("activation_conditions") or {}).keys())
    if (
        len(set(required)) != len(required)
        or len(set(conditional_refs)) != len(conditional_refs)
        or len(conditional_refs) != len(conditional)
        or set(required) & set(conditional_refs)
        or any(c.get("activation") not in activations for c in conditional)
    ):
        raise Outcome("BLOCKED", "BINDING_RULE_VIOLATED", rule="BINDING-002", binding_ref=ref)
    consumer = binding.get("consumer") or {}
    kind = (catalog.get("consumer_kinds") or {}).get(consumer.get("kind"))
    if (
        not isinstance(kind, dict)
        or any(consumer.get(k) in (None, "", []) for k in kind.get("requires") or [])
        or any(k in consumer for k in kind.get("forbids") or [])
    ):
        raise Outcome("BLOCKED", "BINDING_RULE_VIOLATED", rule="BINDING-003", binding_ref=ref)
    authority = binding.get("authority") or {}
    if authority.get("binding_grants_permissions") is not False or (
        authority.get("action_authority") != "externally_resolved"
    ):
        raise Outcome("BLOCKED", "BINDING_RULE_VIOLATED", rule="BINDING-004", binding_ref=ref)


def verify_binding_bundle(
    root: Path, bundle: Path, expect_revision: str | None, binding_ref: str
) -> dict[str, Any]:
    """Verify a consumer-committed domain binding bundle against an exact checkout.

    The binding itself is re-read from the pinned catalog, never from the lock: its digest must
    be current, the lock must materialize exactly its required domains in order, record exactly
    its conditional domains (unmaterialized) and its unresolved coordinates, and claim neither a
    composed view nor activation. Every domain bundle then goes through `verify_profile_bundle`,
    the one bundle verification every consumer uses. Success is BUNDLE_VERIFIED: per-domain
    projections are evidence, not a composed binding and not authority to act.
    """
    lock_path = bundle / BINDING_LOCK
    if not lock_path.is_file():
        raise Outcome(
            "BLOCKED",
            "BLOCKED_UPSTREAM_PROJECTION_PRODUCER",
            detail="no consumer-committed binding bundle at this path; this run never produces one",
            bundle=str(bundle),
        )
    lock = _load(lock_path, "BINDING_LOCK")
    if not isinstance(lock, dict) or lock.get("schema") != BINDING_LOCK_SCHEMA:
        raise Outcome("REJECTED", "LOCK_SCHEMA_MISMATCH", expected=[BINDING_LOCK_SCHEMA])
    authority = _mapping(lock, "authority", "BINDING_LOCK")
    if authority.get("repository") != OWNER_REPOSITORY or not (
        isinstance(authority.get("revision"), str) and _SHA1.fullmatch(authority["revision"])
    ):
        raise Outcome("REJECTED", "LOCK_AUTHORITY_IDENTITY_MISMATCH", observed=authority)
    coordinates = authority_root(root, expect_revision)
    if authority["revision"] != coordinates["revision"] and (
        _git_raw(
            root, "merge-base", "--is-ancestor", authority["revision"], coordinates["revision"]
        )[0]
        != 0
    ):
        raise Outcome(
            "STALE",
            "LOCK_REVISION_NOT_IN_PIN_HISTORY",
            lock_revision=authority["revision"],
            pinned=coordinates["revision"],
        )
    tree = PinnedTree(root, coordinates["revision"])
    catalog = tree.load(BINDING_CATALOG_PATH, "BINDING_CATALOG") or {}
    entries = [
        b for b in catalog.get("bindings", []) if isinstance(b, dict) and b.get("id") == binding_ref
    ]
    if len(entries) != 1:
        raise Outcome(
            "BLOCKED", "BINDING_UNRESOLVED", binding_ref=binding_ref, matches=len(entries)
        )
    binding = entries[0]
    pin = _mapping(lock, "binding", "BINDING_LOCK")
    if pin.get("ref") != binding_ref:
        raise Outcome("REJECTED", "BINDING_IDENTITY_MISMATCH", observed=pin.get("ref"))
    if pin.get("digest") != content_digest(binding):
        raise Outcome(
            "STALE",
            "BINDING_DIGEST_NOT_CURRENT",
            observed=pin.get("digest"),
            current=content_digest(binding),
        )
    _binding_rules(tree, catalog, binding)

    required = [str(r) for r in binding["requires"]]
    conditional = [
        {"ref": str(c["profile"]), "activation": str(c["activation"])}
        for c in binding.get("conditional") or []
    ]
    unresolved = [
        {"coordinate": str(u.get("coordinate")), "blocks": str(u.get("blocks"))}
        for u in binding.get("unresolved") or []
        if isinstance(u, dict)
    ]
    listed = lock.get("domains")
    if not isinstance(listed, list) or not all(
        isinstance(d, dict) and isinstance(d.get("profile"), dict) for d in listed
    ):
        raise Outcome("REJECTED", "LOCK_DOMAINS_MALFORMED")
    observed = [d["profile"].get("ref") for d in listed]
    promoted = [r for r in observed if r in {c["ref"] for c in conditional}]
    on_disk = [c["ref"] for c in conditional if (bundle / domain_spec(c["ref"])[1]).exists()]
    if promoted or on_disk:
        raise Outcome(
            "REJECTED",
            "CONDITIONAL_DOMAIN_MATERIALIZED",
            conditional=sorted(set(promoted) | set(on_disk)),
        )
    if observed != required:
        raise Outcome("REJECTED", "BINDING_DOMAINS_MISMATCH", declared=required, observed=observed)
    if lock.get("conditional") != conditional:
        raise Outcome("REJECTED", "BINDING_CONDITIONAL_MISMATCH", declared=conditional)
    if lock.get("unresolved") != unresolved:
        raise Outcome(
            "REJECTED",
            "BINDING_UNRESOLVED_MISMATCH",
            declared=unresolved,
            observed=lock.get("unresolved"),
        )
    composition = lock.get("cross_domain_composition")
    if (
        not isinstance(composition, dict)
        or composition.get("status") != "not_produced"
        or (bundle / "composed.json").exists()
    ):
        raise Outcome(
            "REJECTED",
            "COMPOSITION_OVERCLAIMED",
            detail="no producer composes a binding's domain set; a composed view is unverifiable",
        )
    blocked_by = [u["coordinate"] for u in unresolved] + [CROSS_DOMAIN_COMPOSITION]
    if lock.get("activation") != {"status": "blocked", "blocked_by": blocked_by}:
        raise Outcome(
            "REJECTED",
            "ACTIVATION_OVERCLAIMED",
            expected={"status": "blocked", "blocked_by": blocked_by},
            observed=lock.get("activation"),
        )
    lock_producer = _mapping(lock, "producer", "BINDING_LOCK")
    domains: list[dict[str, Any]] = []
    for entry, profile_ref in zip(listed, required):
        spec, directory = domain_spec(profile_ref)
        if entry.get("path") != directory or entry.get("lock") != f"{directory}/{BUNDLE_LOCK}":
            raise Outcome(
                "REJECTED", "DOMAIN_PATH_MISMATCH", profile_ref=profile_ref, expected=directory
            )
        domain_lock = bundle / directory / BUNDLE_LOCK
        try:
            raw = domain_lock.read_bytes()
        except OSError as exc:
            raise Outcome(
                "REJECTED", "DOMAIN_BUNDLE_ABSENT", profile_ref=profile_ref, path=str(domain_lock)
            ) from exc
        if bytes_digest(raw) != entry.get("lock_sha256"):
            raise Outcome("REJECTED", "DOMAIN_LOCK_BYTES_MISMATCH", profile_ref=profile_ref)
        verified = verify_profile_bundle(root, bundle / directory, expect_revision, spec)
        if verified["lock"]["authority"] != authority:
            raise Outcome("REJECTED", "DOMAIN_REVISION_MISMATCH", profile_ref=profile_ref)
        if verified["producer"] != lock_producer:
            raise Outcome("REJECTED", "DOMAIN_PRODUCER_MISMATCH", profile_ref=profile_ref)
        if entry["profile"] != verified["profile"]:
            raise Outcome("REJECTED", "DOMAIN_PROFILE_PIN_MISMATCH", profile_ref=profile_ref)
        domains.append(
            {
                "profile": verified["profile"],
                "payload_schema": verified["payload_schema"],
                "components": verified["components"],
            }
        )
    return {
        "status": "BUNDLE_VERIFIED",
        "reason": "DOMAIN_BINDING_BUNDLE_VERIFIED",
        "authority_root": coordinates,
        "binding": {"ref": binding_ref, "digest": pin["digest"]},
        "bundle": {
            "path": str(bundle),
            "lock_digest": bytes_digest(lock_path.read_bytes()),
            "authority": {"repository": OWNER_REPOSITORY, "revision": authority["revision"]},
            "producer": lock_producer,
            "producer_authentication": "unauthenticated_unkeyed_receipt",
        },
        "domains": domains,
        "conditional": conditional,
        "cross_domain_composition": "not_produced",
        "activation": {"status": "BLOCKED", "blocked_by": blocked_by},
        "admitted": False,
    }


_INTEGRATED: dict[tuple[str, str, str], bool] = {}


def _integrated(root: Path, revision: Any, main_tip: str) -> bool:
    """Whether *revision* is an ancestor of *main_tip*, proved from the authority's history.

    A shallow checkout cannot prove the negative: its history stops at the graft boundary,
    so a revision that is on main reads as absent or unreachable. That is Unknown, not a
    contradiction, and it is raised as BLOCKED instead of being reported as not integrated.
    A positive answer from a shallow checkout is still proof, so it is never refused.
    """
    if not isinstance(revision, str) or _SHA1.fullmatch(revision) is None:
        return False
    cached = _INTEGRATED.get((str(root), revision, main_tip))
    if cached is not None:
        return cached
    result = _integrated_uncached(root, revision, main_tip)
    _INTEGRATED[(str(root), revision, main_tip)] = result
    return result


def _integrated_uncached(root: Path, revision: str, main_tip: str) -> bool:
    if not isinstance(revision, str) or _SHA1.fullmatch(revision) is None:
        return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        exists_f = pool.submit(_git_raw, root, "cat-file", "-e", f"{revision}^{{commit}}")
        ancestor_f = pool.submit(_git_raw, root, "merge-base", "--is-ancestor", revision, main_tip)
        exists = exists_f.result()
        ancestor = ancestor_f.result()
    if exists[0] == 0 and ancestor[0] == 0:
        return True
    code, out, _ = _git_raw(root, "rev-parse", "--is-shallow-repository", cached=False)
    if code != 0 or out.strip() not in (b"true", b"false"):
        raise Outcome("BLOCKED", "AUTHORITY_SHALLOWNESS_UNKNOWN", root=str(root))
    if out.strip() == b"true":
        raise Outcome(
            "BLOCKED",
            "AUTHORITY_CHECKOUT_SHALLOW",
            root=str(root),
            revision=revision,
            authority_main=main_tip,
        )
    return False


def resolve_authority_main(root: Path, override: str | None = None) -> str:
    """The tip of the authority's main, resolved from the authority checkout, never a lock."""
    if not (root / ".git").exists():
        raise Outcome("BLOCKED", "AUTHORITY_ROOT_ABSENT", root=str(root))
    if override is not None:
        if not _SHA1.fullmatch(override):
            raise Outcome("BLOCKED", "AUTHORITY_PIN_MALFORMED", revision=override)
        if _git_raw(root, "cat-file", "-e", f"{override}^{{commit}}")[0] != 0:
            raise Outcome("BLOCKED", "AUTHORITY_MAIN_UNRESOLVED", revision=override)
        return override
    code, out, _ = _git_raw(
        root,
        "rev-parse",
        "--verify",
        "--quiet",
        f"{AUTHORITY_MAIN_REF}^{{commit}}",
        cached=False,
    )
    tip = out.decode("ascii", "replace").strip()
    if code != 0 or not _SHA1.fullmatch(tip):
        raise Outcome("BLOCKED", "AUTHORITY_MAIN_UNRESOLVED", ref=AUTHORITY_MAIN_REF)
    return tip


_DECISION_FIELDS = ("candidate_ref", "candidate_digest", "decision", "authority_ref")

# Records admitted before the admission-authority rule (G29, from Quantum-L9/.github ADR-033)
# whose authority_ref does not resolve under it. Exempt only on an exact (candidate_ref,
# candidate_digest) match: a changed candidate is a new candidate and gets the full rule.
# Shrink-only: entries are removed when their record is re-admitted under the rule, never added.
_GRANDFATHERED_ADMISSIONS: tuple[dict[str, str], ...] = (
    {
        "candidate_ref": "l9.projection/coding-agent-execution@1",
        "candidate_digest": (
            "sha256:27941a4987ec3861f4e312d991d8016e0769dafa5a5ed6026947c8dfdccc6346"
        ),
        "binding": "governance/authority-bindings/coding-agent-execution.yaml",
        "reason": (
            "R1: cites Quantum-L9/.github#179 (merge 69134217), no ADR; ADR-020 does not "
            "exist at 69134217"
        ),
    },
    {
        "candidate_ref": "l9.projection/cursor-governance-operating-plane@2",
        "candidate_digest": (
            "sha256:eeb6ccea032035aaf48436abf8e76b6adeeac2f4c281dba9fbf549ab4aa387c8"
        ),
        "binding": "governance/authority-bindings/operating-plane-v2.yaml",
        "reason": (
            "R1: cites #196 and ADR-023 not as `Quantum-L9/.github ADR-NNN`; R3: ADR-023 is "
            "Candidate at 3dcdeaae"
        ),
    },
    {
        "candidate_ref": "l9.projection/architecture-intelligence@1",
        "candidate_digest": (
            "sha256:f4dfd0599742efb66de16d545a2c903a32fd3318d307c419ef51e89933fafec4"
        ),
        "binding": "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
        "reason": (
            "R1: owner's verbatim chat instruction, no ADR; R3: ADR-019 at 7252e3b4 is "
            "Accepted but 'does not admit itself'"
        ),
    },
    {
        "candidate_ref": "l9.compose/architecture-intelligence@1",
        "candidate_digest": (
            "sha256:7b40fe358e3f1496a19389742874de622040fe124cb5139b8343680108df09c1"
        ),
        "binding": "skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",
        "reason": "same as its projection profile",
    },
    {
        "candidate_ref": "l9.projection/pr-audit@1",
        "candidate_digest": (
            "sha256:f38e47275f08cfe0d14af80d470a7e90af645d9e4612860062c16cbc57812941"
        ),
        "binding": "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
        "reason": (
            "R1: owner's chat instruction naming two ADRs (021, 022); R3: both Candidate at "
            "bd3a0ccd"
        ),
    },
    {
        "candidate_ref": "l9.compose/pr-audit@1",
        "candidate_digest": (
            "sha256:b5807ebc8cc2d4ddd918a42f527738fe16aff4eda9cfb1d46998a2a50297bb90"
        ),
        "binding": "skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml",
        "reason": "same as its projection profile",
    },
    {
        "candidate_ref": "l9.projection/strategic-planning-context@2",
        "candidate_digest": (
            "sha256:2940f0e2ae41676d262365c594b901f4e1de27be5249affbae9480f48633e173"
        ),
        "binding": "governance/projection-bindings/strategic-planning-context.yaml",
        "reason": (
            "R4: the binding session follows 'bound read-only into planner mode', not 'bound "
            "for', so it is read as an admission session absent from ADR-032's status line"
        ),
    },
    {
        "candidate_ref": "l9.compose/strategic-planning-context@2",
        "candidate_digest": (
            "sha256:933c3c33724ddeacd97bd7abe1c2a5444b4635a4656cd91c0901cf6cf430cf43"
        ),
        "binding": "governance/projection-bindings/strategic-planning-context.yaml",
        "reason": "same as its projection profile",
    },
)

_ADMISSION_ADR = re.compile(r"Quantum-L9/\.github ADR-(\d{3})\b")
_ADMISSION_SESSION = re.compile(r"session_[0-9A-Za-z]+")
_ADR_DIR = "docs/adr"
_STATUS_PREFIX = "**Status:**"
#: A whole semantic version: not continued by a word character or by another ".<digit>", so a
#: sentence-ending period is allowed but v3.55.0 never matches inside v3.55.01 or v3.55.0.1.
_VERSION = r"v(\d+\.\d+\.\d+)(?!\w)(?!\.\d)"
_CANONICAL_ACCEPTED = re.compile(r"Accepted for semantic-foundation " + _VERSION)
_ADMIT_SUBJECT = re.compile(r"ADMIT-SUBJECT " + _VERSION)


def _grandfathered(record: dict[str, Any]) -> bool:
    return any(
        entry["candidate_ref"] == record["candidate_ref"]
        and entry["candidate_digest"] == record["candidate_digest"]
        for entry in _GRANDFATHERED_ADMISSIONS
    )


def _accepted_admission(body: str) -> bool:
    """Whether an ADR ``**Status:**`` body records an accepted owner admission (R3).

    Two forms are accepted, at equal strictness (each names an accepted status AND an explicit
    owner admission in the same line):

    * legacy (ADR-033 era, unchanged): starts ``Accepted`` and contains ``admitted``;
    * canonical (Quantum-L9/.github ADR-046 onward): starts ``Accepted for semantic-foundation
      v<X>``, contains ``confirmed admission``, and names the admitted subject as
      ``ADMIT-SUBJECT v<X> ...``; every ``ADMIT-SUBJECT`` in the body must carry that same
      ``<X>``, so a subject of another release cannot stand in for this one.

    Anything else (Candidate, Proposed, Superseded, a missing subject) is not accepted.
    """
    if not body.startswith("Accepted"):
        return False
    if "admitted" in body:
        return True
    accepted = _CANONICAL_ACCEPTED.match(body)
    if accepted is None or "confirmed admission" not in body:
        return False
    subjects = _ADMIT_SUBJECT.findall(body)
    return bool(subjects) and all(version == accepted.group(1) for version in subjects)


_ADMIT_SUBJECT_LINE = re.compile(
    r"ADMIT-SUBJECT " + _VERSION + r" ([0-9a-f]{40}) (sha256:[0-9a-f]{64}) verify=PASS"
)
_RELEASE_OF_STATUS = re.compile(r"for semantic-foundation " + _VERSION)


def _semantics_tree(root: Path, commit: str) -> str | None:
    code, raw, _ = _git_raw(root, "rev-parse", "--verify", "--quiet", f"{commit}:semantics")
    oid = raw.decode("ascii", "replace").strip() if code == 0 else ""
    return oid if _SHA1.fullmatch(oid) else None


def _approved_tree(root: Path, commit: str, packet: dict[str, Any], tree_oid: str) -> str | None:
    """The ``semantics/`` tree the admission at *commit* approved, to compare with *tree_oid*.

    The owner names the approved subject's tree. That is the admission commit's own tree,
    except for a candidate-first release, whose admission commit also carries a later
    candidate's bytes (``.github`` v3.61.0): there it is the tree of the packet's
    ``candidate_ref.commit``, which must be in the admission commit's history. The authority's
    runtime bound the packet to that subject before it classified the release ADMITTED. Any
    other tree is returned as the admission commit's, so the caller's mismatch names it.
    """
    merged = _semantics_tree(root, commit)
    if merged == tree_oid:
        return merged
    ref = packet.get("candidate_ref")
    subject = ref.get("commit") if isinstance(ref, dict) else None
    if (
        isinstance(subject, str)
        and _SHA1.fullmatch(subject)
        and _git_raw(root, "merge-base", "--is-ancestor", subject, commit)[0] == 0
        and _semantics_tree(root, subject) == tree_oid
    ):
        return tree_oid
    return merged


def _packet_admission(
    root: Path, main_tip: str, at: str, authority_ref: str, status_body: str
) -> tuple[str, dict[str, Any]] | None:
    """Admission of a release above ``.github``'s packet cutover, on the authority's own verdict.

    Above the cutover ``.github`` admits a release from its AdmissionDecisionPacket and the
    owner's ``ADMIT-SUBJECT`` record; the ADR's status line is documentation and is never
    flipped ("successor acceptance reads no prose", ``admission_runtime``). Such a decision is
    accepted only when ALL hold: *authority_ref* carries exactly one ``ADMIT-SUBJECT v<X>
    <tree> sha256:<digest> verify=PASS``; the ADR it names is the record for that same v<X>;
    the authority's own resolver, at the independently resolved *main_tip*, classifies v<X>
    ADMITTED; the release's packet on *main_tip* carries that same digest; and the record's
    ``admitted_revision`` (*at*) descends from v<X>'s admission commit. Returns
    ``ADMISSION_NOT_A_PACKET_RELEASE`` when the record does not claim a packet admission, so the
    caller keeps its prose refusal; any other reason is a refusal; ``None`` admits.
    """
    subjects = _ADMIT_SUBJECT_LINE.findall(authority_ref)
    if not subjects:
        return "ADMISSION_NOT_A_PACKET_RELEASE", {}
    if len(subjects) != 1:
        return "ADMISSION_PACKET_SUBJECT_AMBIGUOUS", {"subjects": len(subjects)}
    version, tree_oid, digest = subjects[0]
    release = f"v{version}"
    named = _RELEASE_OF_STATUS.search(status_body)
    if named is None or named.group(1) != version:
        return "ADMISSION_PACKET_ADR_MISMATCH", {"release": release}
    resolver = _admission_resolver(root, main_tip)
    successor = getattr(resolver, "successor", None)
    if successor is None or not successor(release):
        return "ADMISSION_NOT_A_PACKET_RELEASE", {}
    try:
        tree = resolver.Tree(root, main_tip)
        status = resolver.release_status(tree, release)
        commit = resolver.admission_commit(root, main_tip, release)
    except Exception as exc:  # an unreadable verdict is Unknown, never admitted
        raise Outcome(
            "BLOCKED",
            "ADMISSION_PACKET_VERDICT_UNRESOLVED",
            release=release,
            error=f"{type(exc).__name__}: {exc}",
        ) from exc
    if status != "ADMITTED":
        return "ADMISSION_PACKET_NOT_ADMITTED", {"release": release, "release_status": status}
    if not isinstance(commit, str) or not _SHA1.fullmatch(commit):
        return "ADMISSION_PACKET_COMMIT_UNRESOLVED", {"release": release}
    records = f"{RELEASE_RECORDS}/{release}"
    packets = [
        n
        for n in PinnedTree(root, main_tip).names(records, "ADMISSION_PACKET")
        if re.fullmatch(r"admission-decision(-\d+)?\.json", n)
    ]
    if len(packets) != 1:
        return "ADMISSION_PACKET_ABSENT", {"release": release, "packets": packets}
    packet = json.loads(
        PinnedTree(root, main_tip).read(f"{records}/{packets[0]}", "ADMISSION_PACKET")
    )
    if not isinstance(packet, dict) or packet.get("candidate_digest") != digest:
        return "ADMISSION_PACKET_DIGEST_MISMATCH", {"release": release, "claimed": digest}
    if packet.get("decision") != "admit":
        return "ADMISSION_PACKET_NOT_ADMIT", {"release": release}
    if _git_raw(root, "merge-base", "--is-ancestor", commit, at)[0] != 0:
        return "ADMISSION_PACKET_REVISION_BEFORE_ADMISSION", {
            "release": release,
            "admission_commit": commit,
            "admitted_revision": at,
        }
    approved = _approved_tree(root, commit, packet, tree_oid)
    if approved != tree_oid:
        return "ADMISSION_PACKET_TREE_MISMATCH", {
            "release": release,
            "approved_tree": tree_oid,
            "admission_tree": approved,
        }
    return None


def _packet_admission_reused(
    root: Path, main_tip: str, at: str, authority_ref: str, status_body: str
) -> tuple[str, dict[str, Any]] | None:
    """Recheck a previously accepted packet admission against live packet bytes.

    The historical release classification is reused only when its sealed record
    still matches this authority revision. Packet digest, decision, ancestry, and
    the admitted semantics tree are checked again from live objects.
    """
    subjects = _ADMIT_SUBJECT_LINE.findall(authority_ref)
    if len(subjects) != 1:
        return _packet_admission(root, main_tip, at, authority_ref, status_body)
    version, tree_oid, digest = subjects[0]
    release = f"v{version}"
    named = _RELEASE_OF_STATUS.search(status_body)
    if named is None or named.group(1) != version:
        return "ADMISSION_PACKET_ADR_MISMATCH", {"release": release}
    evidence = _admission_evidence()
    status = evidence.lookup_release_status(root, main_tip, release, main_tip)
    commit = evidence.lookup_admission_commit(root, main_tip, release, main_tip)
    if status is None or commit is None:
        return _packet_admission(root, main_tip, at, authority_ref, status_body)
    if not _reprove_release(root, main_tip, release, commit, newest=False):
        evidence.STATS["refused"] += 1
        return _packet_admission(root, main_tip, at, authority_ref, status_body)
    if status != "ADMITTED":
        return "ADMISSION_PACKET_NOT_ADMITTED", {"release": release, "release_status": status}
    records = f"{RELEASE_RECORDS}/{release}"
    packets = [
        n
        for n in PinnedTree(root, main_tip).names(records, "ADMISSION_PACKET")
        if re.fullmatch(r"admission-decision(-\d+)?\.json", n)
    ]
    if len(packets) != 1:
        return "ADMISSION_PACKET_ABSENT", {"release": release, "packets": packets}
    packet = json.loads(
        PinnedTree(root, main_tip).read(f"{records}/{packets[0]}", "ADMISSION_PACKET")
    )
    if not isinstance(packet, dict) or packet.get("candidate_digest") != digest:
        return "ADMISSION_PACKET_DIGEST_MISMATCH", {"release": release, "claimed": digest}
    if packet.get("decision") != "admit":
        return "ADMISSION_PACKET_NOT_ADMIT", {"release": release}
    if _git_raw(root, "merge-base", "--is-ancestor", commit, at)[0] != 0:
        return "ADMISSION_PACKET_REVISION_BEFORE_ADMISSION", {
            "release": release,
            "admission_commit": commit,
            "admitted_revision": at,
        }
    approved = _approved_tree(root, commit, packet, tree_oid)
    if approved != tree_oid:
        return "ADMISSION_PACKET_TREE_MISMATCH", {
            "release": release,
            "approved_tree": tree_oid,
            "admission_tree": approved,
        }
    return None


def _packet_status_body(tree: PinnedTree, adr_path: str) -> str:
    text = tree.read(adr_path, "ADMISSION_AUTHORITY_RECORD").decode("utf-8", "replace")
    status = next(
        (line.strip() for line in text.splitlines() if line.strip().startswith(_STATUS_PREFIX)),
        "",
    )
    return status[len(_STATUS_PREFIX) :].strip()


def _admission_authority(
    root: Path, at: str, authority_ref: str, main_tip: str | None = None
) -> tuple[str, dict[str, Any]] | None:
    """The refusal reason when *authority_ref* does not resolve to an accepted ADR at *at* that
    records the admission (R1-R4), else None."""
    adrs = sorted(set(_ADMISSION_ADR.findall(authority_ref)))
    if len(adrs) != 1:
        return "ADMISSION_AUTHORITY_UNRESOLVED", {"adrs": adrs}
    number = adrs[0]
    tree = PinnedTree(root, at)
    try:
        listing = tree.names(_ADR_DIR, "ADMISSION_AUTHORITY_RECORD")
    except Outcome as outcome:
        if outcome.reason != "ADMISSION_AUTHORITY_RECORD_UNREADABLE":
            raise
        listing = []
    files = [n for n in listing if n.startswith(f"ADR-{number}-") and n.endswith(".md")]
    if len(files) != 1:
        return "ADMISSION_AUTHORITY_RECORD_ABSENT", {"adr": f"ADR-{number}", "matches": files}
    adr_path = f"{_ADR_DIR}/{files[0]}"
    evidence = _admission_evidence()
    basis = main_tip if isinstance(main_tip, str) and main_tip else at
    adr_oid = tree.entry_oid(adr_path)
    authority_extra = {
        "at": at,
        "authority_ref": authority_ref,
        "adr_path": adr_path,
        "adr_oid": adr_oid,
        "main_tip": basis,
    }
    # The ADR is authority: its bytes are re-read, hash-verified, on every activation, and a
    # prose acceptance is re-derived from them (cheap). Stored evidence can only spare the
    # historical release reconstruction behind a packet verdict, and that path re-reads the
    # packet, its decision, its ancestry, and the admitted semantics tree live.
    cached_authority = evidence.lookup_authority(root, basis, authority_extra)
    if cached_authority is not None and cached_authority.get("packet") is True:
        packet_refusal = _packet_admission_reused(
            root,
            basis,
            at,
            authority_ref,
            _packet_status_body(tree, adr_path),
        )
        if packet_refusal is None:
            return None
    text = tree.read(adr_path, "ADMISSION_AUTHORITY_RECORD").decode("utf-8", "replace")
    status = next(
        (line.strip() for line in text.splitlines() if line.strip().startswith(_STATUS_PREFIX)),
        "",
    )
    body = status[len(_STATUS_PREFIX) :].strip()
    if not _accepted_admission(body):
        if main_tip is not None:
            packet_refusal = _packet_admission(root, main_tip, at, authority_ref, body)
            if packet_refusal is None:
                evidence.store_authority(root, basis, authority_extra, packet=True)
                return None  # admitted by the authority's own packet verdict (no prose)
            if packet_refusal[0] != "ADMISSION_NOT_A_PACKET_RELEASE":
                reason, detail = packet_refusal
                return reason, {"adr": adr_path, "adr_status": status, **detail}
        return "ADMISSION_AUTHORITY_NOT_ACCEPTED", {"adr": adr_path, "adr_status": status}
    cited = authority_ref.split("bound for", 1)[0]
    absent = [s for s in _ADMISSION_SESSION.findall(cited) if s not in status]
    if absent:
        return "ADMISSION_AUTHORITY_MISMATCH", {"adr": adr_path, "sessions_absent": absent}
    return None


#: Where Quantum-L9/.github keeps its Semantic Foundation release records (one directory per
#: version, a README status line each). Read through the authority's own resolver, never here.
RELEASE_RECORDS = "docs/semantic-foundation"
_ADMISSION_RESOLVER_API = ("release_versions", "release_status", "admission_commit", "Tree")
_ADMISSION_RESOLVERS: dict[tuple[str, str], ModuleType] = {}


def _admission_evidence() -> ModuleType:
    """The revision-bound admission evidence store beside this verifier."""
    scripts = str(Path(__file__).resolve().parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import admission_evidence

    return admission_evidence


def _admission_resolver(root: Path, revision: str) -> ModuleType:
    """`.github`'s admission resolver (``check_admission_closure``) at *revision*; else BLOCKED.

    The same authority module the selector evaluator comes from, imported the same way: read
    through ``PinnedTree`` from the hash-verified commit objects, never from a working tree.
    """
    key = (str(root), revision)
    if key in _ADMISSION_RESOLVERS:
        return _ADMISSION_RESOLVERS[key]
    try:
        module = _load_pinned_module(
            root, revision, f"l9_admission_resolver_{revision}", "ADMISSION_RESOLVER"
        )
    except Outcome as exc:
        raise Outcome(
            "BLOCKED",
            "ADMISSION_RESOLVER_UNAVAILABLE",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            cause=exc.reason,
        ) from exc
    except Exception as exc:  # any failure to load is Unknown, never admitted
        raise Outcome(
            "BLOCKED",
            "ADMISSION_RESOLVER_UNAVAILABLE",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            module=getattr(exc, "name", None),
            error=f"{type(exc).__name__}: {exc}",
        ) from exc
    missing = [n for n in _ADMISSION_RESOLVER_API if getattr(module, n, None) is None]
    if missing:
        raise Outcome(
            "BLOCKED",
            "ADMISSION_RESOLVER_UNAVAILABLE",
            revision=revision,
            path=SELECTOR_EVALUATOR_PATH,
            missing=missing,
        )
    full = (module.release_status, module.admission_commit)
    _admission_evidence().bind_resolver(module, root, revision)
    _corroborate_reuse(module, root, revision, *full)
    _ADMISSION_RESOLVERS[key] = module
    return module


def _corroborate_reuse(
    module: ModuleType,
    root: Path,
    revision: str,
    full_status: Callable[..., Any],
    full_commit: Callable[..., Any],
) -> None:
    """Honor a stored release classification only where the authority's own packet admits.

    The bound resolver may answer ``release_status`` / ``admission_commit`` from a sealed
    record, and a seal proves only which account wrote it (L9-EVIDENCE-001). Admission needs
    an explicit decision record (L9-ADMISSION-001), so a stored answer stands only for a
    release that keeps exactly one ``admit`` packet, as ``ADMITTED`` with the commit main's
    first-parent history recorded adding that packet. Every other release (a legacy one
    below the cutover, a candidate without a packet) is classified by the authority's own
    resolver in full, every time.
    """
    evidence = _admission_evidence()
    bound_status, bound_commit = module.release_status, module.admission_commit

    def full(evaluate: Callable[..., Any], *args: Any) -> Any:
        evidence.STATS["historical_evaluations"] += 1
        evidence.STATS["subject_reconstructions"] += 1
        return evaluate(*args)

    def release_status(tree: Any, version: str) -> Any:
        at = evidence._tree_revision(tree, revision)
        if _packet_admission_commit(root, at, version) is not None:
            status = bound_status(tree, version)
            if status == "ADMITTED":
                return status
        return full(full_status, tree, version)

    def admission_commit(repo: Any, main: Any, version: str) -> Any:
        at = main if isinstance(main, str) and _SHA1.fullmatch(main) else revision
        added = _packet_admission_commit(root, at, version)
        if added is not None and bound_commit(repo, main, version) == added:
            return added
        return full(full_commit, repo, main, version)

    module.release_status = release_status
    module.admission_commit = admission_commit


_DECISION_PACKET = re.compile(r"admission-decision(-\d+)?\.json")


def _release_packet_decisions(tree: PinnedTree, version: str) -> list[str]:
    """The ``decision`` of every admission-decision packet the authority keeps for *version*.

    Read live and hash-verified. An unparseable packet reads as ``"unreadable"``, which
    corroborates nothing.
    """
    folder = f"{RELEASE_RECORDS}/{version}"
    decisions: list[str] = []
    for name in tree.names(folder, "RELEASE_RECORD"):
        if not _DECISION_PACKET.fullmatch(name):
            continue
        try:
            packet = json.loads(tree.read(f"{folder}/{name}", "RELEASE_RECORD"))
        except (ValueError, UnicodeError):
            decisions.append("unreadable")
            continue
        decision = packet.get("decision") if isinstance(packet, dict) else None
        decisions.append(decision if isinstance(decision, str) else "unreadable")
    return decisions


def _packet_admission_commit(root: Path, at: str, release: str) -> str | None:
    """The commit that admitted *release* by its own packet, read live at *at*; else None.

    *release* must keep exactly one decision packet and it must say ``admit``; the commit is
    the one main's first-parent history recorded adding that packet, and must be unique.
    None (unreadable, packetless, not ``admit``, ambiguous) means no stored classification of
    *release* is corroborated.
    """
    tree = PinnedTree(root, at)
    folder = f"{RELEASE_RECORDS}/{release}"
    try:
        if _release_packet_decisions(tree, release) != ["admit"]:
            return None
        (packet,) = [
            n for n in tree.names(folder, "RELEASE_RECORD") if _DECISION_PACKET.fullmatch(n)
        ]
    except Outcome:
        return None
    code, added, _ = _git_raw(
        root,
        "log",
        "--first-parent",
        "--diff-filter=A",
        "--format=%H",
        at,
        "--",
        f":(literal){folder}/{packet}",
    )
    commits = added.decode("ascii", "replace").split() if code == 0 else []
    return commits[0] if len(commits) == 1 and _SHA1.fullmatch(commits[0]) else None


def _reprove_release(root: Path, main_tip: str, release: str, commit: str, *, newest: bool) -> bool:
    """Whether the live authority still corroborates a reused release classification.

    Stored evidence spares the historical reconstruction of *release*; it is never read as
    authority, because its seal proves only which account wrote it. So the authority objects
    the classification rests on are read again, live and hash-verified at *main_tip*: the
    release record and the admission commit. An unreadable or rewritten object raises the same
    ``Outcome`` a cold verification raises. The authority's own decision packets must then
    agree: *release* must keep exactly one decision packet and it must say ``admit``, and when
    *newest* is claimed no newer release may carry an ``admit`` packet (a stored record must
    not pin consumers to an older admission). Admission needs an explicit decision record
    (L9-ADMISSION-001), so a release without a packet (a legacy release below the cutover, or
    a candidate folder whose packet has not landed) is never reused: it is re-evaluated in
    full. The stored *commit* must be the one main's first-parent history recorded adding that
    packet, so a sealed record cannot move the admission commit either. False sends the
    caller back to the full evaluation; it never refuses on its own.
    """
    tree = PinnedTree(root, main_tip)
    tree.read(f"{RELEASE_RECORDS}/{release}/README.md", "RELEASE_RECORD")
    tree._object(commit, "commit")
    if _git_raw(root, "merge-base", "--is-ancestor", commit, main_tip)[0] != 0:
        return False
    if _packet_admission_commit(root, main_tip, release) != commit:
        return False
    if not newest:
        return True
    versions = tree.names(RELEASE_RECORDS, "RELEASE_RECORDS")
    resolver = _admission_resolver(root, main_tip)
    unbound = getattr(resolver, "_l9_unbound_release_versions", None)
    if not callable(unbound):
        return False
    ordered = unbound(resolver.Tree(root, main_tip))
    if not isinstance(ordered, list) or release not in ordered:
        return False
    for newer in ordered[ordered.index(release) + 1 :]:
        if newer in versions and "admit" in _release_packet_decisions(tree, newer):
            return False
    return True


# Set to "1" to refuse activation while a newer release's admission evidence is pending
# delivery: the pre-2026-12-20 behaviour, where any unresolved release blocks.
STRICT_ACTIVATION_ENV = "L9_ADMISSION_STRICT_ACTIVATION"


def _authority_admitted_head(resolver: ModuleType, root: Path, main_tip: str) -> dict[str, Any]:
    """The admitted head as the authority's own ``admitted_head`` resolves it.

    ``.github`` keeps three states apart (its admission-lifecycle reference): an admission is
    effective once its decision packet is on main, evidence-ready once its runtime verifies it
    ADMITTED, and activated when a consumer binds to it. Between the first two, a verifier
    with no GitHub reader cannot verify the newest release. The authority then names the
    newest evidence-ready release and lists the releases waiting above it in
    ``activation_pending``. This consumer stays bound to that release and reports the pending
    ones: it never treats a pending release as admitted and never hides it. Any other
    unresolved release is raised by the authority and blocks here, as before, and
    ``L9_ADMISSION_STRICT_ACTIVATION=1`` makes a pending release block too.

    A head with something pending is not stored: it is a state of the evidence available to
    this verifier, not of *main_tip*.
    """
    strict = os.environ.get(STRICT_ACTIVATION_ENV) == "1"
    try:
        head = resolver.admitted_head(root, main_tip, strict=strict)
    except Outcome:
        raise
    except Exception as exc:  # an unclassifiable status or unreadable record is Unknown
        raise Outcome(
            "BLOCKED", "ADMITTED_HEAD_UNRESOLVED", error=f"{type(exc).__name__}: {exc}"
        ) from exc
    release = head.get("release") if isinstance(head, dict) else None
    commit = head.get("commit") if isinstance(head, dict) else None
    pending = head.get("activation_pending") if isinstance(head, dict) else None
    if (
        not isinstance(release, str)
        or not isinstance(commit, str)
        or not _SHA1.fullmatch(commit)
        or not isinstance(pending, list)
        or not all(isinstance(v, str) for v in pending)
    ):
        raise Outcome("BLOCKED", "ADMITTED_HEAD_UNRESOLVED", head=repr(head))
    found: dict[str, Any] = {"release": release, "commit": commit}
    evidence = _admission_evidence()
    if pending:
        found["activation_pending"] = list(pending)
    else:
        evidence.store_admitted_head(root, main_tip, found)
    evidence.write_stats()
    return found


def _approved_subject_commit(root: Path, main_tip: str, release: str) -> str | None:
    """The commit whose ``semantics/`` the owner approved for *release*, from its packet.

    Read live and hash-verified from the one ``admit`` packet main keeps for *release*.
    None for a release without such a packet (a legacy release) or an unreadable one.
    """
    tree = PinnedTree(root, main_tip)
    folder = f"{RELEASE_RECORDS}/{release}"
    try:
        names = [n for n in tree.names(folder, "RELEASE_RECORD") if _DECISION_PACKET.fullmatch(n)]
        if len(names) != 1:
            return None
        packet = json.loads(tree.read(f"{folder}/{names[0]}", "RELEASE_RECORD"))
    except (Outcome, ValueError, UnicodeError):
        return None
    if not isinstance(packet, dict) or packet.get("decision") != "admit":
        return None
    ref = packet.get("candidate_ref")
    commit = ref.get("commit") if isinstance(ref, dict) else None
    return commit if isinstance(commit, str) and _SHA1.fullmatch(commit) else None


def currency_basis(root: Path, main_tip: str, admitted: dict[str, Any]) -> str:
    """The revision content currency is judged at for the admitted release.

    Normally the admission commit: it carries exactly the approved ``semantics/``. A
    candidate-first release is different (``.github`` v3.61.0): its semantics merged to main as
    a candidate, a later candidate merged on top, and only then was it admitted, so its
    admission commit also carries the later release's unadmitted bytes. Currency judged there
    would read law nobody admitted. The basis is then the approved subject commit the
    release's packet names, when it is an ancestor of the admission commit and its
    ``semantics/`` differs from the admission commit's. Anything unreadable keeps the admission
    commit, the stricter basis.
    """
    commit = admitted["commit"]
    subject = _approved_subject_commit(root, main_tip, admitted["release"])
    if subject is None or subject == commit:
        return commit
    approved, merged = _semantics_tree(root, subject), _semantics_tree(root, commit)
    if approved is None or merged is None or approved == merged:
        return commit
    if _git_raw(root, "merge-base", "--is-ancestor", subject, commit)[0] != 0:
        return commit
    return subject


def resolve_admitted_head(root: Path, main_tip: str) -> dict[str, Any] | None:
    """The latest ADMITTED Semantic Foundation release on *main_tip* and its admission commit.

    Consumers bind only to admitted authority, so content currency is judged at the commit
    that admitted the newest admitted release, not at main's tip: main may carry unadmitted
    candidate bytes (EVPROV-CURRENCY-ADMITTED). Resolved by the authority's own resolver
    (``release_versions`` / ``release_status`` / ``admission_commit``), newest release first;
    candidates are passed over, and any release whose status cannot be classified blocks
    rather than falling back to an older one. ``None`` when the authority keeps no release
    records at all (then main's tip is the only currency basis, as before).
    """
    found = _reusable_admitted_head(root, main_tip)
    if found is not None:
        return found
    if not _head_will_be_stored(root, main_tip):
        return _resolve_admitted_head_in_full(root, main_tip)
    with _admission_evidence().one_head_resolution(root, main_tip):
        found = _reusable_admitted_head(root, main_tip)
        return found if found is not None else _resolve_admitted_head_in_full(root, main_tip)


def _reusable_admitted_head(root: Path, main_tip: str) -> dict[str, Any] | None:
    """The stored admitted head of *main_tip* when the live authority re-proves it, else None."""
    evidence = _admission_evidence()
    cached = evidence.lookup_admitted_head(root, main_tip)
    if cached is not evidence._MISS and cached is not None:
        # The reused classification spares only the historical reconstruction. The authority
        # objects it rests on are re-read, hash-verified, so an unreadable or rewritten record
        # blocks a warm activation exactly as it blocks a cold one; an uncorroborated record
        # is not reused.
        if _reprove_release(root, main_tip, cached["release"], cached["commit"], newest=True):
            evidence.write_stats()
            return cached
        evidence.STATS["reused"] -= 1
        evidence.STATS["refused"] += 1
    return None


def _head_will_be_stored(root: Path, main_tip: str) -> bool:
    """Whether resolving *main_tip* is expected to leave a head another process can reuse.

    It is when the newest release with an ``admit`` packet also has its captured admission
    evidence on *main_tip*. While that evidence is pending delivery the head is not stored
    (``_authority_admitted_head``), and a release without a packet is never reused, so waiting
    for another process would only add its time to ours. This decides whether to wait, nothing
    else: a wrong answer costs time and never changes a verdict.
    """
    tree = PinnedTree(root, main_tip)
    try:
        releases = sorted(
            (tuple(map(int, name[1:].split("."))), name)
            for name in tree.names(RELEASE_RECORDS, "RELEASE_RECORDS")
            if re.fullmatch(r"v\d+\.\d+\.\d+", name)
        )
        for _version, name in reversed(releases):
            if "admit" in _release_packet_decisions(tree, name):
                folder = f"{RELEASE_RECORDS}/admission-evidence"
                return f"{name}.json" in tree.names(folder, "ADMISSION_EVIDENCE")
    except Outcome:
        return False
    return False


def _resolve_admitted_head_in_full(root: Path, main_tip: str) -> dict[str, Any] | None:
    """The admitted head from the authority's own resolver; stored when it may be reused."""
    evidence = _admission_evidence()
    try:
        PinnedTree(root, main_tip).names(RELEASE_RECORDS, "RELEASE_RECORDS")
    except Outcome as outcome:
        if outcome.reason == "RELEASE_RECORDS_UNREADABLE":
            evidence.store_admitted_head(root, main_tip, None)
            evidence.write_stats()
            return None
        raise
    resolver = _admission_resolver(root, main_tip)
    if callable(getattr(resolver, "admitted_head", None)):
        return _authority_admitted_head(resolver, root, main_tip)
    try:
        tree = resolver.Tree(root, main_tip)
        for version in reversed(resolver.release_versions(tree)):
            if resolver.release_status(tree, version) != "ADMITTED":
                continue
            commit = resolver.admission_commit(root, main_tip, version)
            if not isinstance(commit, str) or not _SHA1.fullmatch(commit):
                raise Outcome(
                    "BLOCKED", "ADMITTED_HEAD_UNRESOLVED", release=version, commit=repr(commit)
                )
            found = {"release": version, "commit": commit}
            evidence.store_admitted_head(root, main_tip, found)
            evidence.write_stats()
            return found
    except Outcome:
        raise
    except Exception as exc:  # an unclassifiable status or unreadable record is Unknown
        raise Outcome(
            "BLOCKED", "ADMITTED_HEAD_UNRESOLVED", error=f"{type(exc).__name__}: {exc}"
        ) from exc
    raise Outcome("BLOCKED", "ADMITTED_HEAD_UNRESOLVED", reason_detail="no admitted release")


def resolve_admission(
    root: Path,
    *,
    revision: str,
    main_tip: str,
    subjects: list[dict[str, str]],
    decisions: Any,
    currency: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Whether the authority *revision* a bundle names is admitted law, decided without its lock.

    One policy for every consumer (Quantum-L9/.github semantics/authority_model.yaml
    admission_rules and human_authority). The revision must be integrated into the
    independently resolved *main_tip*, and its governing inputs current there (*currency*
    raises an ``Outcome`` when they are not). Each of *subjects* (``ref``, ``digest``, and the
    ``catalog`` and ``collection`` that define it) needs an explicit decision record carrying
    the AdmissionDecisionPacket semantics of semantics/packet_catalog.yaml (``candidate_ref``,
    ``candidate_digest``, ``decision``, ``authority_ref``) and the ``admitted_revision`` it was
    decided at: decision ``admit``, digest exactly the subject's (a changed candidate needs a
    new decision), the admitted revision integrated as well, and the subject resolving to that
    digest there. Integration alone is never admission. The consumer holds the record; it never
    authors the decision."""
    state: dict[str, Any] = {"revision": revision, "authority_main": main_tip}

    def refused(status: str, reason: str, **detail: Any) -> dict[str, Any]:
        return {**state, "status": status, "reason": reason, **detail}

    if not _integrated(root, revision, main_tip):
        return refused("NOT_ADMITTED", "AUTHORITY_REVISION_NOT_INTEGRATED")
    if currency is not None:
        currency(revision)
        # Currency is judged against the latest ADMITTED release, not main's tip: main may
        # carry candidate bytes no consumer binds to (EVPROV-CURRENCY-ADMITTED). An authority
        # with no release records keeps the main-tip basis.
        admitted = resolve_admitted_head(root, main_tip)
        basis = currency_basis(root, main_tip, admitted) if admitted is not None else main_tip
        if basis != revision:
            try:
                currency(basis)
            except Outcome as outcome:
                if admitted is None:
                    raise Outcome(
                        "STALE",
                        "NOT_CURRENT_AT_AUTHORITY_MAIN",
                        authority_main=main_tip,
                        cause=outcome.reason,
                        **outcome.detail,
                    ) from None
                raise Outcome(
                    "STALE",
                    "NOT_CURRENT_AT_ADMITTED_HEAD",
                    authority_main=main_tip,
                    admitted_release=admitted["release"],
                    admitted_head=basis,
                    cause=outcome.reason,
                    **outcome.detail,
                ) from None
        if admitted is not None:
            state.update(admitted_release=admitted["release"], admitted_head=basis)
            if basis != admitted["commit"]:
                state.update(admission_commit=admitted["commit"])
            if admitted.get("activation_pending"):
                state.update(activation_pending=list(admitted["activation_pending"]))
    state.update(integrated=True, current_at_authority_main=currency is not None)

    if decisions is None:
        decisions = []
    if not isinstance(decisions, list):
        raise Outcome("REJECTED", "ADMISSION_DECISIONS_MALFORMED", observed=repr(decisions))
    records: dict[str, dict[str, Any]] = {}
    for record in decisions:
        if not isinstance(record, dict) or not all(
            isinstance(record.get(f), str) and record[f] for f in _DECISION_FIELDS
        ):
            raise Outcome("REJECTED", "ADMISSION_DECISION_MALFORMED", record=record)
        if record["candidate_ref"] in records:
            raise Outcome(
                "REJECTED", "ADMISSION_DECISION_DUPLICATE", candidate_ref=record["candidate_ref"]
            )
        records[record["candidate_ref"]] = record
    undecided = [s["ref"] for s in subjects if s["ref"] not in records]
    if undecided:
        return refused(
            "ADMISSION_UNRESOLVED", "ADMISSION_DECISION_RECORD_ABSENT", undecided=undecided
        )
    admitted: list[dict[str, Any]] = []
    for subject in subjects:
        record = records[subject["ref"]]
        ref = subject["ref"]
        if record["decision"] != "admit":
            return refused(
                "NOT_ADMITTED",
                "ADMISSION_DECISION_NOT_ADMIT",
                subject=ref,
                decision=record["decision"],
            )
        if record["candidate_digest"] != subject["digest"]:
            return refused(
                "NOT_ADMITTED",
                "ADMISSION_DECISION_SUBJECT_MISMATCH",
                subject=ref,
                decided=record["candidate_digest"],
                bound=subject["digest"],
            )
        at = record.get("admitted_revision")
        if not _integrated(root, at, main_tip):
            return refused("NOT_ADMITTED", "ADMITTED_REVISION_NOT_INTEGRATED", subject=ref, at=at)
        # The subject is authority: it is read from the admitted revision on every activation,
        # never answered by stored evidence.
        catalog = PinnedTree(root, str(at)).load(subject["catalog"], "ADMISSION_CATALOG")
        entries = [
            e
            for e in (catalog or {}).get(subject["collection"], [])
            if isinstance(e, dict) and e.get("id") == ref
        ]
        if len(entries) != 1 or content_digest(entries[0]) != record["candidate_digest"]:
            return refused(
                "NOT_ADMITTED",
                "ADMISSION_SUBJECT_NOT_AT_ADMITTED_REVISION",
                subject=ref,
                at=at,
            )
        if not _grandfathered(record):
            unresolved = _admission_authority(root, str(at), record["authority_ref"], main_tip)
            if unresolved is not None:
                reason, detail = unresolved
                return refused("NOT_ADMITTED", reason, subject=ref, at=at, **detail)
        admitted.append(
            {
                "candidate_ref": ref,
                "candidate_digest": record["candidate_digest"],
                "admitted_revision": at,
                "authority_ref": record["authority_ref"],
            }
        )
    return {**state, "status": "ADMITTED_AND_CURRENT", "reason": "ADMITTED", "decisions": admitted}


def main(argv: list[str] | None = None) -> int:
    _GIT_RESULTS.clear()
    _VERIFIED_OBJECTS.clear()
    _OBJECT_FORMAT.clear()
    _INTEGRATED.clear()
    evidence = _admission_evidence()
    if evidence is not None:
        evidence.begin_verification()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--authority-root", required=True, help="exact Quantum-L9/.github checkout")
    parser.add_argument(
        "--artifact", help="producer-emitted l9.projection-artifact/v1 (yaml or json)"
    )
    parser.add_argument("--receipt", help="producer-emitted l9.compiler-receipt/v1 (yaml or json)")
    parser.add_argument(
        "--bundle",
        help="consumer-committed projection bundle directory (bundle.lock.json, every class)",
    )
    parser.add_argument("--expect-revision", help="pinned 40-hex authority revision for this run")
    parser.add_argument(
        "--require-invariant", action="append", help="applicable invariant id (repeatable)"
    )
    parser.add_argument("--prior-binding", help="earlier BOUND record to re-check for currentness")
    parser.add_argument(
        "--binding-bundle",
        help="consumer-committed domain binding bundle directory (binding.lock.json)",
    )
    parser.add_argument(
        "--binding-ref",
        default=CODING_AGENT_DOMAIN_BINDING,
        help="canonical domain consumer binding the bundle must materialize",
    )
    args = parser.parse_args(argv)
    try:
        if args.binding_bundle:
            record = verify_binding_bundle(
                Path(args.authority_root),
                Path(args.binding_bundle),
                args.expect_revision,
                args.binding_ref,
            )
        elif args.prior_binding:
            record = verify_prior(args)
        elif args.bundle:
            record = verify_bundle(args)
        else:
            record = verify_projection(args)
    except Outcome as outcome:
        record = {"status": outcome.status, "reason": outcome.reason, **outcome.detail}
    except Exception as exc:  # any unanticipated shape is Unknown, never a pass
        record = {"status": "BLOCKED", "reason": "VERIFIER_INPUT_UNRESOLVED", "error": repr(exc)}
    record = {"verifier": "l9-coding-agent/scripts/verify_canonical_binding.py", **record}
    print(json.dumps(record, indent=2, sort_keys=True))
    return EXIT[record["status"]]


if __name__ == "__main__":
    raise SystemExit(main())

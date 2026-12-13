"""Revision-bound reuse of previously verified Foundation admission outcomes.

Projection activation repeatedly asked Foundation to reconstruct historical
admission subjects. This store keeps a completed classification only when it is
bound to the immutable authority revision, the admitted head when one exists,
the resolver identity, and the verifier identity. A later activation rechecks
those identities against live git objects and reuses the recorded outcome only
when every binding still matches.

The store is not a verdict cache. Transient failures are never written.
A missing, stale, tampered, unsealed, or insufficient record is ignored and
the historical evaluation runs again. ``L9_PROJECTION_DEEP_VERIFY=1`` skips
reuse and performs that full evaluation.
"""

from __future__ import annotations

import atexit
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import threading
from pathlib import Path
from typing import Any

SCHEMA = "l9.projection-admission-evidence/v1"
_SHA1 = frozenset("0123456789abcdef")

# Process-local counters. Warm activation must show zero subject reconstructions.
STATS = {
    "historical_evaluations": 0,
    "subject_reconstructions": 0,
    "reused": 0,
    "refused": 0,
    "stored": 0,
}

_MISS = object()
_IDENTITY_CACHE: dict[tuple[str, ...], str | None] = {}
_GIT_TEXT: dict[tuple[str, tuple[str, ...]], str | None] = {}
_LIVE_OBJECTS: dict[tuple[str, str, str], bytes] = {}
_BATCH: dict[str, subprocess.Popen[bytes]] = {}
_BATCH_LOCK = threading.Lock()
_FLUSHED = {key: 0 for key in STATS}


def _close_batch() -> None:
    for proc in _BATCH.values():
        try:
            if proc.stdin:
                proc.stdin.close()
            proc.kill()
        except OSError:
            pass
    _BATCH.clear()


def begin_verification() -> None:
    """Drop process-local reads so the next verification observes live repository state."""
    _IDENTITY_CACHE.clear()
    _GIT_TEXT.clear()
    _LIVE_OBJECTS.clear()
    _close_batch()


def read_live_object(root: Path, oid: str, kind: str) -> tuple[int, bytes, str] | None:
    """Read one live git object through a reused batch reader.

    Returns the same shape as ``git cat-file <kind> <oid>``: status, bytes, and
    error text. ``None`` means the batch reader could not answer, and the caller
    must read the live object itself. The bytes are not trusted until the caller
    recomputes the object id.
    """
    if not isinstance(oid, str) or len(oid) not in {40, 64}:
        return None
    key = str(root)
    with _BATCH_LOCK:
        proc = _BATCH.get(key)
        if proc is None or proc.poll() is not None or proc.stdin is None or proc.stdout is None:
            try:
                proc = subprocess.Popen(
                    ["git", "-C", str(root), "cat-file", "--batch"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
                )
            except OSError:
                return None
            _BATCH[key] = proc
        try:
            assert proc.stdin is not None and proc.stdout is not None
            proc.stdin.write(oid.encode("ascii") + b"\n")
            proc.stdin.flush()
            header = proc.stdout.readline()
            if not header:
                _close_batch()
                return None
            parts = header.decode("ascii", "replace").strip().split()
            if len(parts) == 2 and parts[1] == "missing":
                return 128, b"", "missing"
            if len(parts) != 3:
                _close_batch()
                return None
            _reported, obj_type, size_text = parts
            size = int(size_text)
            raw = proc.stdout.read(size)
            proc.stdout.read(1)
            if len(raw) != size:
                _close_batch()
                return None
            if obj_type != kind:
                return 128, b"", f"object {oid} is {obj_type}, not {kind}"
            return 0, raw, ""
        except (OSError, ValueError, AssertionError):
            _close_batch()
            return None


atexit.register(_close_batch)


def evidence_dir() -> Path:
    override = os.environ.get("L9_PROJECTION_EVIDENCE_DIR")
    if override:
        return Path(override)
    return Path.home() / ".l9" / "projection-admission-evidence"


def deep_verify() -> bool:
    return os.environ.get("L9_PROJECTION_DEEP_VERIFY", "").strip() in {"1", "true", "yes"}


def reset_stats() -> None:
    for key in STATS:
        STATS[key] = 0
        _FLUSHED[key] = 0


def snapshot_stats() -> dict[str, int]:
    return dict(STATS)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def verifier_identity() -> str:
    cached = _IDENTITY_CACHE.get(("verifier",))
    if isinstance(cached, str):
        return cached
    here = Path(__file__).resolve().parent
    parts = []
    for name in ("admission_evidence.py", "verify_canonical_binding.py"):
        path = here / name
        parts.append(name + ":" + _digest_bytes(path.read_bytes()))
    digest = _digest_bytes("\n".join(parts).encode())
    _IDENTITY_CACHE[("verifier",)] = digest
    return digest


def _git(root: Path, *args: str) -> str | None:
    cache_key = (str(root), args)
    if cache_key in _GIT_TEXT:
        return _GIT_TEXT[cache_key]
    try:
        done = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
            env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = None if done.returncode != 0 else (done.stdout.strip() or None)
    _GIT_TEXT[cache_key] = value
    return value


def authority_identity(root: Path, revision: str | None = None) -> str | None:
    """Stable identity for one authority history, including disposable pinned clones.

    Activation checks out the pin beside the operator clone, so the git directory
    changes on every verification. The origin URL and the revision tree do not.
    """
    cache_key = ("authority", str(root), revision or "")
    if cache_key in _IDENTITY_CACHE:
        return _IDENTITY_CACHE[cache_key]
    identity = _authority_identity(root, revision)
    _IDENTITY_CACHE[cache_key] = identity
    return identity


def _origin_url(root: Path) -> str | None:
    cache_key = ("origin", str(root))
    if cache_key in _IDENTITY_CACHE:
        cached = _IDENTITY_CACHE[cache_key]
        return cached if isinstance(cached, str) or cached is None else None
    origin = _git(root, "remote", "get-url", "origin")
    _IDENTITY_CACHE[cache_key] = origin
    return origin


def _object_id(kind: str, raw: bytes) -> str:
    return hashlib.sha1(
        kind.encode("ascii") + b" " + str(len(raw)).encode("ascii") + b"\0" + raw,
        usedforsecurity=False,
    ).hexdigest()


def _read_verified(root: Path, oid: str, kind: str) -> bytes | None:
    # Identity walks must observe the live object, including a rewritten loose object.
    # Reuse is limited to bytes this process already read and hash-verified.
    cached = _LIVE_OBJECTS.get((str(root), oid, kind))
    if cached is not None:
        return cached
    live = read_live_object(root, oid, kind)
    if live is not None:
        returncode, raw, _stderr = live
        if returncode != 0 or _object_id(kind, raw) != oid:
            return None
        _LIVE_OBJECTS[(str(root), oid, kind)] = raw
        return raw
    try:
        done = subprocess.run(
            ["git", "-C", str(root), "cat-file", kind, oid],
            capture_output=True,
            check=False,
            timeout=30,
            env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0 or _object_id(kind, done.stdout) != oid:
        return None
    _LIVE_OBJECTS[(str(root), oid, kind)] = done.stdout
    return done.stdout


def _tree_oid(tree: bytes, name: str) -> str | None:
    target = name.encode("utf-8")
    index = 0
    while index < len(tree):
        space = tree.index(b" ", index)
        nul = tree.index(b"\0", space)
        if tree[space + 1 : nul] == target:
            return tree[nul + 1 : nul + 21].hex()
        index = nul + 21
    return None


def _path_oid(root: Path, revision: str, rel: str) -> str | None | object:
    """Object id of *rel*, None when absent, or False when local resolution cannot prove it."""
    commit = _read_verified(root, revision, "commit")
    if commit is None:
        return False
    first = commit.split(b"\n", 1)[0]
    if not first.startswith(b"tree "):
        return False
    oid = first[5:].decode("ascii", "replace")
    if len(oid) != 40:
        return False
    if not rel:
        return oid
    for part in rel.split("/"):
        tree = _read_verified(root, oid, "tree")
        if tree is None:
            return False
        found = _tree_oid(tree, part)
        if found is None:
            return None
        oid = found
    return oid


def _revision_parts(root: Path, revision: str) -> tuple[str | None, str | None, str | None]:
    """Tree, resolver identity, and release-record tree for one immutable revision."""
    cache_key = ("parts", str(root), revision)
    cached = _IDENTITY_CACHE.get(cache_key)
    if isinstance(cached, str):
        tree, resolver, records = cached.split("\n")
        return tree or None, resolver or None, records or None
    closure = ".claude/skills/l9-projection-admission/scripts/check_admission_closure.py"
    runtime = ".claude/skills/l9-projection-admission/scripts/admission_runtime.py"
    local_tree = _path_oid(root, revision, "")
    local_closure = _path_oid(root, revision, closure)
    local_runtime = _path_oid(root, revision, runtime)
    local_records = _path_oid(root, revision, "docs/semantic-foundation")
    tree = resolver = records = None
    closure_oid: str | None = None
    runtime_oid: str | None = None
    if (
        isinstance(local_tree, str)
        and (isinstance(local_closure, str) or local_closure is None)
        and (isinstance(local_runtime, str) or local_runtime is None)
        and (isinstance(local_records, str) or local_records is None)
    ):
        tree = local_tree
        closure_oid = local_closure if isinstance(local_closure, str) else None
        runtime_oid = local_runtime if isinstance(local_runtime, str) else None
        records = local_records if isinstance(local_records, str) else None
    else:
        raw = _git(
            root,
            "rev-parse",
            f"{revision}^{{tree}}",
            f"{revision}:{closure}",
            f"{revision}:docs/semantic-foundation",
        )
        if raw is not None:
            lines = raw.splitlines()
            if len(lines) == 3 and all(len(item) == 40 for item in lines):
                tree, closure_oid, records = lines
        if tree is None:
            tree = _git(root, "rev-parse", f"{revision}^{{tree}}")
        if closure_oid is None:
            closure_oid = _git(root, "rev-parse", f"{revision}:{closure}")
        # Older admitted revisions may omit the runtime script. Absence is part of
        # the resolver identity, and a missing path must not discard the other ids.
        runtime_oid = _git(root, "rev-parse", "--verify", "--quiet", f"{revision}:{runtime}")
        if records is None:
            records = _git(root, "rev-parse", f"{revision}:docs/semantic-foundation")
    if closure_oid is None:
        resolver = None
    else:
        resolver = _digest_bytes(f"{closure_oid}\n{runtime_oid or 'absent'}".encode())
    _IDENTITY_CACHE[cache_key] = "\n".join((tree or "", resolver or "", records or ""))
    _IDENTITY_CACHE[("records", str(root), revision)] = records
    _IDENTITY_CACHE[("resolver", str(root), revision)] = resolver
    return tree, resolver, records


def _authority_identity(root: Path, revision: str | None = None) -> str | None:
    origin = _origin_url(root)
    if revision:
        tree, _resolver, _records = _revision_parts(root, revision)
    else:
        tree = None
    if origin:
        normalized = origin.rstrip("/").removesuffix(".git")
        return _digest_bytes(f"origin:{normalized}\ntree:{tree or ''}".encode())
    common = _git(root, "rev-parse", "--git-common-dir")
    if common is None:
        return None
    common_path = Path(common)
    if not common_path.is_absolute():
        common_path = (root / common_path).resolve()
    return _digest_bytes(f"common:{common_path}\ntree:{tree or ''}".encode())


def resolver_identity(root: Path, revision: str) -> str | None:
    cache_key = ("resolver", str(root), revision)
    if cache_key in _IDENTITY_CACHE:
        return _IDENTITY_CACHE[cache_key]
    identity = _resolver_identity(root, revision)
    _IDENTITY_CACHE[cache_key] = identity
    return identity


def _resolver_identity(root: Path, revision: str) -> str | None:
    _tree, resolver, _records = _revision_parts(root, revision)
    return resolver


def release_records_tree(root: Path, revision: str) -> str | None:
    cache_key = ("records", str(root), revision)
    if cache_key in _IDENTITY_CACHE:
        return _IDENTITY_CACHE[cache_key]
    _tree, _resolver, identity = _revision_parts(root, revision)
    _IDENTITY_CACHE[cache_key] = identity
    return identity


def live_key(root: Path, revision: str, kind: str, extra: dict[str, Any]) -> dict[str, Any] | None:
    authority = authority_identity(root, revision)
    resolver = resolver_identity(root, revision)
    records = release_records_tree(root, revision)
    if authority is None or resolver is None or records is None:
        return None
    if (
        not isinstance(revision, str)
        or len(revision) != 40
        or any(c not in _SHA1 for c in revision)
    ):
        return None
    return {
        "schema": SCHEMA,
        "kind": kind,
        "authority": authority,
        "authority_revision": revision,
        "resolver_identity": resolver,
        "release_records_tree": records,
        "verifier_identity": verifier_identity(),
        **extra,
    }


def _seal_key() -> bytes | None:
    directory = evidence_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "seal.key"
        if not path.is_file():
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            try:
                fd = os.open(path, flags, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(secrets.token_bytes(32))
        raw = path.read_bytes()
    except OSError:
        return None
    if len(raw) < 32:
        return None
    return raw


def _record_path(key: dict[str, Any]) -> Path:
    return evidence_dir() / (_digest_bytes(_canonical(key)) + ".json")


def _mac(secret: bytes, key: dict[str, Any], result: Any) -> str:
    return hmac.new(secret, _canonical({"key": key, "result": result}), hashlib.sha256).hexdigest()


def lookup(key: dict[str, Any] | None) -> Any:
    """Return the stored result, or ``_MISS`` when reuse is not justified."""
    if key is None or deep_verify():
        return _MISS
    secret = _seal_key()
    if secret is None:
        return _MISS
    path = _record_path(key)
    try:
        if not path.is_file() or path.is_symlink():
            return _MISS
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        STATS["refused"] += 1
        return _MISS
    if not isinstance(record, dict) or record.get("schema") != SCHEMA:
        STATS["refused"] += 1
        return _MISS
    stored_key = record.get("key")
    result = record.get("result")
    seal = record.get("seal")
    if stored_key != key or not isinstance(seal, str):
        STATS["refused"] += 1
        return _MISS
    if not hmac.compare_digest(seal, _mac(secret, key, result)):
        STATS["refused"] += 1
        return _MISS
    if record.get("producer") != key["verifier_identity"]:
        STATS["refused"] += 1
        return _MISS
    STATS["reused"] += 1
    return result


def store(key: dict[str, Any] | None, result: Any) -> None:
    if key is None:
        return
    secret = _seal_key()
    if secret is None:
        return
    record = {
        "schema": SCHEMA,
        "key": key,
        "result": result,
        "producer": key["verifier_identity"],
        "seal": _mac(secret, key, result),
    }
    path = _record_path(key)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(path)
        STATS["stored"] += 1
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def _ancestor(root: Path, commit: str, revision: str) -> bool:
    try:
        done = subprocess.run(
            ["git", "-C", str(root), "merge-base", "--is-ancestor", commit, revision],
            capture_output=True,
            check=False,
            timeout=30,
            env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def lookup_admitted_head(root: Path, revision: str) -> Any:
    key = live_key(root, revision, "admitted_head", {})
    found = lookup(key)
    if found is _MISS:
        return _MISS
    if not isinstance(found, dict):
        STATS["refused"] += 1
        return _MISS
    if found.get("absent") is True:
        return None
    release, commit = found.get("release"), found.get("commit")
    if not isinstance(release, str) or not release or not _ancestor(root, str(commit), revision):
        STATS["refused"] += 1
        return _MISS
    return {"release": release, "commit": commit}


def store_admitted_head(root: Path, revision: str, result: dict[str, str] | None) -> None:
    key = live_key(root, revision, "admitted_head", {})
    if result is None:
        store(key, {"absent": True})
        return
    if not isinstance(result, dict):
        return
    release, commit = result.get("release"), result.get("commit")
    if not isinstance(release, str) or not isinstance(commit, str):
        return
    store(key, {"release": release, "commit": commit})


def _tree_revision(tree: Any, fallback: str) -> str:
    for name in ("revision", "ref"):
        value = getattr(tree, name, None)
        if isinstance(value, str) and value:
            return value
    return fallback


def bind_resolver(module: Any, root: Path, revision: str) -> Any:
    """Reuse completed release classifications for this immutable authority revision."""
    if getattr(module, "_l9_admission_evidence_bound", False):
        return module

    original_status = module.release_status
    original_commit = module.admission_commit
    original_versions = module.release_versions

    def release_status(tree: Any, version: str) -> Any:
        extra = {
            "version": version,
            "tree_revision": _tree_revision(tree, revision),
        }
        key = live_key(root, revision, "release_status", extra)
        found = lookup(key)
        if found is not _MISS and isinstance(found, str):
            return found
        STATS["historical_evaluations"] += 1
        STATS["subject_reconstructions"] += 1
        result = original_status(tree, version)
        if isinstance(result, str) and result:
            store(key, result)
        return result

    def admission_commit(repo: Any, main: str, version: str) -> Any:
        extra = {"version": version, "main": main if isinstance(main, str) else revision}
        key = live_key(root, revision, "admission_commit", extra)
        found = lookup(key)
        if found is not _MISS and isinstance(found, str):
            if _ancestor(root, found, revision):
                return found
            STATS["refused"] += 1
        STATS["historical_evaluations"] += 1
        STATS["subject_reconstructions"] += 1
        result = original_commit(repo, main, version)
        if isinstance(result, str) and len(result) == 40:
            store(key, result)
        return result

    def release_versions(tree: Any) -> Any:
        extra = {"tree_revision": _tree_revision(tree, revision)}
        key = live_key(root, revision, "release_versions", extra)
        found = lookup(key)
        if (
            found is not _MISS
            and isinstance(found, list)
            and all(isinstance(v, str) for v in found)
        ):
            return list(found)
        result = original_versions(tree)
        if isinstance(result, list) and all(isinstance(v, str) for v in result):
            store(key, list(result))
        return result

    module.release_status = release_status
    module.admission_commit = admission_commit
    module.release_versions = release_versions
    module._l9_admission_evidence_bound = True
    return module


def load_object_bytes(oid: str) -> bytes | None:
    """Previously read object bytes. The caller must recompute the object id before use."""
    if not isinstance(oid, str) or len(oid) != 40 or any(c not in _SHA1 for c in oid):
        return None
    path = evidence_dir() / "objects" / oid
    try:
        if not path.is_file() or path.is_symlink():
            return None
        return path.read_bytes()
    except OSError:
        return None


def save_object_bytes(oid: str, raw: bytes) -> None:
    if not isinstance(oid, str) or len(oid) != 40 or any(c not in _SHA1 for c in oid):
        return
    directory = evidence_dir() / "objects"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / oid
        if path.is_file() and not path.is_symlink():
            return
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(raw)
        tmp.replace(path)
    except OSError:
        return


def blob_oid(root: Path, revision: str, path: str) -> str | None:
    """Live blob identity for one path at an immutable revision."""
    return _git(root, "rev-parse", f"{revision}:{path}")


def blob_oids(root: Path, revision: str, paths: list[str]) -> list[str] | None:
    """Live blob identities for several paths, resolved in one git call."""
    if not paths:
        return []
    raw = _git(root, "rev-parse", *[f"{revision}:{path}" for path in paths])
    if raw is None:
        return None
    found = raw.splitlines()
    if len(found) != len(paths) or any(len(item) != 40 for item in found):
        return None
    return found


def lookup_release_status(
    root: Path, revision: str, version: str, tree_revision: str
) -> str | None:
    key = live_key(
        root,
        revision,
        "release_status",
        {"version": version, "tree_revision": tree_revision},
    )
    found = lookup(key)
    if found is _MISS or not isinstance(found, str) or not found:
        return None
    return found


def lookup_admission_commit(root: Path, revision: str, version: str, main: str) -> str | None:
    key = live_key(root, revision, "admission_commit", {"version": version, "main": main})
    found = lookup(key)
    if found is _MISS or not isinstance(found, str) or len(found) != 40:
        return None
    if not _ancestor(root, found, revision):
        STATS["refused"] += 1
        return None
    return found


def lookup_authority(root: Path, revision: str, extra: dict[str, Any]) -> dict[str, Any] | None:
    """Reuse a prior accepted admission authority only for the same live ADR blob."""
    if not isinstance(extra.get("adr_oid"), str) or not extra["adr_oid"]:
        return None
    key = live_key(root, revision, "admission_authority", extra)
    found = lookup(key)
    if found is _MISS:
        return None
    if not isinstance(found, dict) or found.get("status") != "accepted":
        STATS["refused"] += 1
        return None
    if found.get("packet") not in {True, False}:
        STATS["refused"] += 1
        return None
    return found


def store_authority(root: Path, revision: str, extra: dict[str, Any], *, packet: bool) -> None:
    if not isinstance(extra.get("adr_oid"), str) or not extra["adr_oid"]:
        return
    key = live_key(root, revision, "admission_authority", extra)
    store(key, {"status": "accepted", "packet": packet})


def lookup_subject(root: Path, revision: str, extra: dict[str, Any]) -> bool:
    """Reuse a prior subject resolution only for the same live catalog blob."""
    if not isinstance(extra.get("catalog_oid"), str) or not extra["catalog_oid"]:
        return False
    key = live_key(root, revision, "admission_subject", extra)
    found = lookup(key)
    if found is _MISS:
        return False
    if found != {"status": "resolved"}:
        STATS["refused"] += 1
        return False
    return True


def store_subject(root: Path, revision: str, extra: dict[str, Any]) -> None:
    if not isinstance(extra.get("catalog_oid"), str) or not extra["catalog_oid"]:
        return
    key = live_key(root, revision, "admission_subject", extra)
    store(key, {"status": "resolved"})


def lookup_paths(root: Path, revision: str, registry_oid: str) -> dict[str, str] | None:
    key = live_key(root, revision, "registered_paths", {"registry_oid": registry_oid})
    found = lookup(key)
    if found is _MISS:
        return None
    if not isinstance(found, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in found.items()
    ):
        STATS["refused"] += 1
        return None
    return found


def store_paths(root: Path, revision: str, registry_oid: str, paths: dict[str, str]) -> None:
    key = live_key(root, revision, "registered_paths", {"registry_oid": registry_oid})
    store(key, dict(paths))


def lookup_currency(
    root: Path, pin_revision: str, extra: dict[str, Any], current_digest: str
) -> Any:
    """Reuse a prior current selection only when the live source identity still matches."""
    key = live_key(root, pin_revision, "selection_currency", extra)
    found = lookup(key)
    if found is _MISS:
        return _MISS
    if not isinstance(found, dict):
        STATS["refused"] += 1
        return _MISS
    if current_digest.startswith("blob:"):
        if found.get("blob_oid") != current_digest[5:]:
            STATS["refused"] += 1
            return _MISS
    elif found.get("current_digest") != current_digest:
        STATS["refused"] += 1
        return _MISS
    if found.get("basis") not in {"unchanged_source", "selection"}:
        STATS["refused"] += 1
        return _MISS
    if not isinstance(found.get("file_changed"), bool):
        STATS["refused"] += 1
        return _MISS
    return found


def store_currency(
    root: Path,
    pin_revision: str,
    extra: dict[str, Any],
    result: dict[str, Any],
    current_digest: str,
    blob: str | None = None,
) -> None:
    if result.get("basis") not in {"unchanged_source", "selection"}:
        return
    key = live_key(root, pin_revision, "selection_currency", extra)
    store(
        key,
        {
            "basis": result["basis"],
            "file_changed": bool(result.get("file_changed")),
            "current_digest": current_digest,
            "blob_oid": blob,
        },
    )


def lookup_content(root: Path, revision: str, extra: dict[str, Any]) -> bool:
    """Reuse a prior current content check bound to the live blob identities."""
    key = live_key(root, revision, "content_currency", extra)
    found = lookup(key)
    if found is _MISS:
        return False
    if found != {"status": "current"}:
        STATS["refused"] += 1
        return False
    return True


def store_content(root: Path, revision: str, extra: dict[str, Any]) -> None:
    key = live_key(root, revision, "content_currency", extra)
    store(key, {"status": "current"})


def lookup_bundle(root: Path, revision: str, extra: dict[str, Any], digest: str) -> Any:
    """Reuse a prior bundle verification only when live bundle bytes still match."""
    key = live_key(root, revision, "bundle_verification", extra)
    found = lookup(key)
    if found is _MISS:
        return _MISS
    if not isinstance(found, dict) or found.get("bundle_digest") != digest:
        STATS["refused"] += 1
        return _MISS
    payload = found.get("result")
    if not isinstance(payload, dict):
        STATS["refused"] += 1
        return _MISS
    return payload


def store_bundle(
    root: Path,
    revision: str,
    extra: dict[str, Any],
    digest: str,
    result: dict[str, Any],
) -> None:
    key = live_key(root, revision, "bundle_verification", extra)
    store(key, {"bundle_digest": digest, "result": result})


def bundle_digest(bundle: Path) -> str | None:
    if not bundle.is_dir():
        return None
    entries: list[str] = []
    try:
        files = sorted(path for path in bundle.rglob("*") if path.is_file())
        for path in files:
            rel = path.relative_to(bundle).as_posix()
            entries.append(rel + ":" + _digest_bytes(path.read_bytes()))
    except OSError:
        return None
    if not entries:
        return None
    return _digest_bytes("\n".join(entries).encode())


def binding_qualification_matches(
    *,
    profile: str,
    binding_digest: str,
    bundle: Path,
    recorded_bundle_digest: str,
) -> bool:
    """True only when the live binding and bundle bytes still match the qualified identity."""
    if not profile or not binding_digest or not recorded_bundle_digest:
        return False
    current = bundle_digest(bundle)
    return current is not None and hmac.compare_digest(current, recorded_bundle_digest)


def write_stats() -> None:
    if os.environ.get("L9_ADMISSION_EVIDENCE_STATS", "").strip() not in {"1", "true", "yes"}:
        return
    directory = evidence_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "stats.json"
        previous = {}
        if path.is_file():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    previous = loaded
            except (OSError, json.JSONDecodeError):
                previous = {}
        delta = {key: int(STATS[key]) - int(_FLUSHED[key]) for key in STATS}
        merged = {key: int(previous.get(key, 0)) + delta[key] for key in STATS}
        path.write_text(json.dumps(merged, sort_keys=True) + "\n", encoding="utf-8")
        for key in STATS:
            _FLUSHED[key] = STATS[key]
    except OSError:
        return
    print(
        "admission-evidence " + " ".join(f"{key}={STATS[key]}" for key in sorted(STATS)),
        file=__import__("sys").stderr,
    )


atexit.register(write_stats)

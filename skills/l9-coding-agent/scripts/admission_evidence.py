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

The HMAC seal is not proof of authority. Its key lives beside the records, so
it only shows that this account's verifier wrote a record (the store and key
must be owner-only, or nothing is reused). A record may save the cost of a
derivation; authority is never read from it. On every warm activation the
verifier re-reads, hash-verified, each authority object a reused decision
rests on, and re-derives the authority-bearing facts from those live bytes.
"""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import hmac
import json
import os
import secrets
import select
import stat
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # a host without POSIX locks resolves on its own, as before
    fcntl = None  # type: ignore[assignment]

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
_PENDING: dict[str, bytearray] = {}
_BATCH_LOCK = threading.Lock()
#: Upper bound on one batch-reader answer, equal to the one-shot cat-file timeout.
BATCH_READ_DEADLINE_S = 30.0
_FLUSHED = {key: 0 for key in STATS}
#: How long one verifier waits for another that is already resolving the same head.
HEAD_WAIT_S = 120.0
_HEAD_POLL_S = 0.05


def _close_batch() -> None:
    for proc in _BATCH.values():
        try:
            if proc.stdin:
                proc.stdin.close()
            proc.kill()
            proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if proc.stdout:
            try:
                proc.stdout.close()
            except OSError:
                pass
    _BATCH.clear()
    _PENDING.clear()


def begin_verification() -> None:
    """Drop process-local reads so the next verification observes live repository state."""
    _IDENTITY_CACHE.clear()
    _GIT_TEXT.clear()
    _LIVE_OBJECTS.clear()
    _close_batch()


class _ReadDeadline(Exception):
    """The batch reader did not answer one object request before its deadline."""


def _batch_fill(key: str, fd: int, deadline: float) -> bool:
    """Append the next available bytes to the pending buffer; False on end of stream."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise _ReadDeadline
    ready, _, _ = select.select([fd], [], [], remaining)
    if not ready:
        raise _ReadDeadline
    chunk = os.read(fd, 65536)
    if not chunk:
        return False
    _PENDING.setdefault(key, bytearray()).extend(chunk)
    return True


def _batch_line(key: str, fd: int, deadline: float) -> bytes | None:
    while True:
        pending = _PENDING.setdefault(key, bytearray())
        newline = pending.find(b"\n")
        if newline >= 0:
            line = bytes(pending[: newline + 1])
            del pending[: newline + 1]
            return line
        if not _batch_fill(key, fd, deadline):
            return None


def _batch_exact(key: str, fd: int, size: int, deadline: float) -> bytes | None:
    while len(_PENDING.setdefault(key, bytearray())) < size:
        if not _batch_fill(key, fd, deadline):
            return None
    pending = _PENDING[key]
    raw = bytes(pending[:size])
    del pending[:size]
    return raw


def read_live_object(root: Path, oid: str, kind: str) -> tuple[int, bytes, str] | None:
    """Read one live git object through a reused batch reader.

    Returns the same shape as ``git cat-file <kind> <oid>``: status, bytes, and
    error text. ``None`` means the batch reader could not answer, and the caller
    must read the live object itself. The bytes are not trusted until the caller
    recomputes the object id.

    Every read is bounded by ``BATCH_READ_DEADLINE_S``, the same bound the
    one-shot ``git cat-file`` fallback has. A reader that stalls is killed and
    the request answers as a failed read (status 124), never as an object: a
    stalled authority read is unknown, and unknown blocks.
    """
    if not isinstance(oid, str) or len(oid) not in {40, 64}:
        return None
    key = str(root)
    with _BATCH_LOCK:
        proc = _BATCH.get(key)
        if proc is None or proc.poll() is not None or proc.stdin is None or proc.stdout is None:
            stale = _BATCH.pop(key, None)
            _PENDING.pop(key, None)
            if stale is not None:
                try:
                    stale.kill()
                    stale.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            try:
                proc = subprocess.Popen(
                    ["git", "-C", str(root), "cat-file", "--batch"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    bufsize=0,
                    env={**os.environ, "GIT_NO_REPLACE_OBJECTS": "1"},
                )
            except OSError:
                return None
            _BATCH[key] = proc
        deadline = time.monotonic() + BATCH_READ_DEADLINE_S
        try:
            assert proc.stdin is not None and proc.stdout is not None
            fd = proc.stdout.fileno()
            proc.stdin.write(oid.encode("ascii") + b"\n")
            proc.stdin.flush()
            header = _batch_line(key, fd, deadline)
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
            body = _batch_exact(key, fd, size + 1, deadline)
            if body is None or body[-1:] != b"\n":
                _close_batch()
                return None
            raw = body[:-1]
            if obj_type != kind:
                return 128, b"", f"object {oid} is {obj_type}, not {kind}"
            return 0, raw, ""
        except _ReadDeadline:
            _close_batch()
            return 124, b"", f"cat-file --batch read deadline {BATCH_READ_DEADLINE_S}s exceeded"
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


def _owner_only(path: Path, *, readable_by_others_ok: bool = True) -> bool:
    """True when *path* is a real entry this user owns that no other user can write.

    The seal key and records live beside each other, so anyone who can write the
    store can also read the key and seal a record. Ownership is therefore the
    precondition for the seal to mean anything at all, and even then it means
    only "this account's verifier wrote these bytes" (see ``lookup``).
    """
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return False
    if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
        return False
    if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return False
    if not readable_by_others_ok and info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        return False
    return True


def _seal_key() -> bytes | None:
    directory = evidence_dir()
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not _owner_only(directory):
            return None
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
        if not _owner_only(path, readable_by_others_ok=False):
            return None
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
    """Return the stored result, or ``_MISS`` when reuse is not justified.

    The seal is an integrity check, not proof of authority (L9-EVIDENCE-001):
    it shows only that this account's verifier wrote the record for exactly
    this key. A returned result may stand in for recomputing a derivation over
    the content-addressed inputs the key binds; it never stands in for reading
    authority. Every caller re-reads, hash-verified, the authority objects the
    reused decision rests on and re-derives the authority-bearing facts (an
    ADR's acceptance, a packet's decision, a profile's digest, a producer's
    role) from those live bytes before it honors the result.
    """
    if key is None or deep_verify():
        return _MISS
    secret = _seal_key()
    if secret is None:
        return _MISS
    path = _record_path(key)
    try:
        if not path.is_file() or path.is_symlink():
            return _MISS
        if not _owner_only(path):
            STATS["refused"] += 1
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
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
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


@contextlib.contextmanager
def one_head_resolution(root: Path, revision: str) -> Iterator[None]:
    """Let one process resolve the admitted head of *revision* while the others wait for it.

    A mode starts one verifier per projection. On a new authority revision none of them finds
    a stored head, so each would walk the whole release history at the same time. The first to
    take the lock enters at once; the others enter when it is done, and then look the head up.

    The lock decides only when a process looks, never what it may trust: the caller reads the
    record through ``lookup_admitted_head`` and re-proves it live, and resolves the head itself
    when there is none. A process that waited holds nothing, so if the first one failed the
    rest do not queue behind each other. No lock (an untrusted store, a host without one, an
    I/O error) and a wait past ``HEAD_WAIT_S`` both mean: go ahead alone. The kernel drops the
    lock when its holder exits, however it exits.
    """
    held = _hold_head_lock(root, revision)
    try:
        yield
    finally:
        if held is not None:
            os.close(held)


def _hold_head_lock(root: Path, revision: str) -> int | None:
    """The lock's descriptor when this process is first; None after waiting, or with no lock."""
    key = live_key(root, revision, "admitted_head", {})
    if fcntl is None or key is None or deep_verify() or _seal_key() is None:
        return None
    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        fd = os.open(_record_path(key).with_suffix(".lock"), flags, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        pass
    except OSError:
        os.close(fd)
        return None
    deadline = time.monotonic() + HEAD_WAIT_S
    try:
        while time.monotonic() < deadline:
            try:
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(_HEAD_POLL_S)
    except OSError:
        pass
    finally:
        os.close(fd)
    return None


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
    # Live corroboration of a reused classification reads the release list itself.
    module._l9_unbound_release_versions = original_versions
    module._l9_admission_evidence_bound = True
    return module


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
    # Only a packet verdict is reusable: a prose acceptance is re-derived from the live ADR.
    if not isinstance(found, dict) or found != {"status": "accepted", "packet": True}:
        STATS["refused"] += 1
        return None
    return found


def store_authority(root: Path, revision: str, extra: dict[str, Any], *, packet: bool) -> None:
    if not packet or not isinstance(extra.get("adr_oid"), str) or not extra["adr_oid"]:
        return
    key = live_key(root, revision, "admission_authority", extra)
    store(key, {"status": "accepted", "packet": True})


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

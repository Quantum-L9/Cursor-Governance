#!/usr/bin/env python3
"""Run-scoped reuse of projection verifier verdicts on an exact-input key (lane W4-DOG-REUSE).

A caller that evaluates projection modes more than once in one process builds one
``VerdictMemo`` for that run and passes ``memo.wrap(mode, verify)`` as the ``verify`` argument
``ops/autonomy/projection_mode.ProjectionMode.evaluate`` already takes. ``projection_mode.py``
itself is unchanged, so every CLI call and /lcto behave exactly as before.

Bounds (CTO directives D8/D9): no cache service, no global or shared state, nothing written
and nothing persisted beyond the one process that holds the memo. The key includes the mode.
Design and measurement: docs/evidence/dogfood-w4/REUSE-PROPOSAL.md and REUSE-RESULT.md.

Cross-run persistence (``PersistentVerdictStore``, operator decision 2026-12-14, taking the
operator option CG-D28 logged: "it should run once then load the projections"). Every mode
activation re-ran all of its verifiers, about 7 minutes for /lcto's nine. The store keeps an
``ADMITTED_AND_CURRENT`` verdict on disk under the same exact-input key ``reuse_key`` builds
(binding, every bundle file, all verifier code, the authority's ``origin/main``), so the next
activation with byte-identical inputs loads it instead of re-verifying, and any change to an
input verifies again. The run-scoped ``VerdictMemo`` above is unchanged.
"""

from __future__ import annotations

import copy
import hashlib
import hmac
import inspect
import json
import os
import secrets
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

_AUTONOMY = str(Path(__file__).resolve().parents[2] / "ops" / "autonomy")
if _AUTONOMY not in sys.path:
    sys.path.insert(0, _AUTONOMY)
import projection_mode as pm  # noqa: E402

Verify = Callable[[Path, Path | None], dict[str, Any]]

# Code ``projection_mode.run_verifier`` executes for every binding, whatever it declares:
# the mode itself, the pinned-checkout helper it imports, and the shared core verifier with
# its data (selector_parity.json) that every domain and coding verifier loads.
RUNNER_CODE_DIRS = ("tools/authority", "skills/l9-coding-agent/scripts")


def _code_files(directory: Path) -> list[Path]:
    return sorted(
        p
        for p in directory.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    )


def verifier_code(verifiers: list[Path]) -> dict[str, str] | None:
    """Digest of the code a verification executes, or None when it cannot be established.

    Whole directories, not a hand-kept import list that could drift: the directory of every
    declared verifier (its siblings and fixtures), the runner's own directories, and
    ``projection_mode.py``. A missing directory or file declines reuse.
    """
    dirs = {v.parent for v in verifiers} | {pm.REPO / d for d in RUNNER_CODE_DIRS}
    if not all(v.is_file() for v in verifiers) or not all(d.is_dir() for d in dirs):
        return None
    files = {Path(pm.__file__).resolve()}
    for directory in dirs:
        files.update(_code_files(directory))
    return {_repo_rel(p): pm._digest(p) for p in sorted(files)}


REUSE_KEY_SCHEMA = "l9.projection-verdict-reuse-key/v1"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _repo_rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(pm.REPO.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _authority_main(root: Path | None) -> str | None:
    if root is None:
        return None
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "-q", "refs/remotes/origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() or None


def _callable_name(verify: Verify) -> str:
    name = getattr(verify, "__qualname__", None) or type(verify).__qualname__
    return f"{getattr(verify, '__module__', None) or type(verify).__module__}.{name}"


def _callable_source(verify: Verify) -> dict[str, str] | None:
    """Digest of the file that defines the *verify* callable itself, or None when unknown.

    The declared verifier directories do not cover an in-process verifier a mode supplies
    (``auditor_mode.verify``), so its own source is part of the key: editing it verifies again.
    """
    target = verify if inspect.isfunction(verify) or inspect.ismethod(verify) else type(verify)
    try:
        source = inspect.getsourcefile(target)
    except TypeError:
        return None
    if source is None or not Path(source).is_file():
        return None
    return {_repo_rel(Path(source)): pm._digest(Path(source))}


def reuse_key(
    binding: Path, authority_root: Path | None, mode: str, verify: Verify
) -> dict[str, Any] | None:
    """The exact-input key a verdict may be reused under, or None when no input is provable.

    It names the mode, the verifier callable, the binding file, every file in the binding's
    bundle directory (component content, never a composition digest standing in for it), the
    code the verification executes (``verifier_code``, including the file that defines the
    verifier callable itself), and the authority checkout's ``origin/main``. Any
    unreadable input yields None, and None is never reused.
    """
    revision = _authority_main(authority_root)
    if revision is None:
        return None
    try:
        doc = yaml.safe_load(binding.read_text(encoding="utf-8"))
        if doc.get("schema") == pm.CODING_BINDING_SCHEMA:
            bundle_rel = doc["bundle"]["path"]
            code = [(doc.get("verification") or {}).get("status_reader")]
        else:
            pins = doc["input"]
            bundle_rel = pins["bundle"]["path"]
            code = [pins.get("verifier"), pins.get("shared_verifier")]
        files = sorted(p for p in (pm.REPO / bundle_rel).rglob("*") if p.is_file())
        verifiers = [pm.resolve_verifier(binding, str(c)) for c in code if c]
        code_digests = verifier_code(verifiers)
        callable_source = _callable_source(verify)
        if not files or not verifiers or code_digests is None or callable_source is None:
            return None
        return {
            "schema": REUSE_KEY_SCHEMA,
            "mode": mode,
            "verify": _callable_name(verify),
            "authority_revision": revision,
            "binding": {_repo_rel(binding): pm._digest(binding)},
            "bundle": {_repo_rel(p): pm._digest(p) for p in files},
            "verifier_code": {**code_digests, **callable_source},
        }
    except (OSError, KeyError, TypeError, AttributeError, yaml.YAMLError):
        return None


class VerdictMemo:
    """Verifier verdicts reused within one evaluation run, on an exact-input key only.

    One object per run, held by the caller; nothing is written, persisted or shared between
    processes. Only ``ADMITTED_AND_CURRENT`` is stored, and only when the key is the same
    before and after the verifier ran. Each entry is sealed with HMAC-SHA256 under a secret
    drawn for this run; an entry whose key, seal or shape does not verify is refused and
    verified again. A reused verdict is one the verifier produced for identical inputs in this
    run, so reuse can never change a decision (L9-AUTH-002).
    """

    def __init__(self) -> None:
        self._secret = secrets.token_bytes(32)
        self._entries: dict[str, Any] = {}
        # The verifier callables this run wrapped, held so each keeps one stable identity.
        self._verifiers: list[Verify] = []
        self.events: list[dict[str, str]] = []

    def _key(
        self, binding: Path, authority_root: Path | None, mode: str, verify: Verify
    ) -> dict[str, Any] | None:
        key = reuse_key(binding, authority_root, mode, verify)
        if key is not None:
            index = next((i for i, v in enumerate(self._verifiers) if v is verify), None)
            if index is None:
                self._verifiers.append(verify)
                index = len(self._verifiers) - 1
            key["verify_instance"] = index
        return key

    def _seal(self, digest: str, verdict: dict[str, Any]) -> str:
        message = _canonical({"key_digest": digest, "verdict": verdict})
        return hmac.new(self._secret, message, hashlib.sha256).hexdigest()

    def _valid(self, digest: str, key: dict[str, Any], entry: Any) -> bool:
        return (
            isinstance(entry, dict)
            and entry.get("key") == key
            and isinstance(entry.get("verdict"), dict)
            and hmac.compare_digest(str(entry.get("seal")), self._seal(digest, entry["verdict"]))
        )

    def wrap(self, mode: str, verify: Verify) -> Verify:
        """*verify* for *mode*, answered from this run's memo when the exact key matches."""

        def memoized(binding: Path, authority_root: Path | None) -> dict[str, Any]:
            return self._lookup(mode, verify, binding, authority_root)

        return memoized

    def _record(self, mode: str, binding: Path, outcome: str) -> None:
        self.events.append({"mode": mode, "binding": _repo_rel(binding), "outcome": outcome})

    def _lookup(
        self, mode: str, verify: Verify, binding: Path, authority_root: Path | None
    ) -> dict[str, Any]:
        key = self._key(binding, authority_root, mode, verify)
        if key is None:
            self._record(mode, binding, "unkeyed")
            return verify(binding, authority_root)
        digest = "sha256:" + hashlib.sha256(_canonical(key)).hexdigest()
        if digest in self._entries:
            entry = self._entries[digest]
            if self._valid(digest, key, entry):
                self._record(mode, binding, "reused")
                return copy.deepcopy(entry["verdict"])
            del self._entries[digest]
            self._record(mode, binding, "refused_tampered")
        verdict = verify(binding, authority_root)
        if (
            verdict.get("status") == pm.ADMITTED
            and self._key(binding, authority_root, mode, verify) == key
        ):
            stored = copy.deepcopy(verdict)
            self._entries[digest] = {
                "key": key,
                "verdict": stored,
                "seal": self._seal(digest, stored),
            }
            self._record(mode, binding, "cold")
        else:
            self._record(mode, binding, "cold_not_stored")
        return verdict

    def tally(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for event in self.events:
            counts[event["outcome"]] = counts.get(event["outcome"], 0) + 1
        return dict(sorted(counts.items()))


#: The persistent key's mode field. A verifier is called as ``verify(binding, authority_root)``
#: and takes no mode, so its verdict cannot depend on one; every mode shares the entry, and the
#: verifier callable stays in the key, so a mode with its own verifier (auditor) never does.
PERSISTENT_SCOPE = "any-mode"
STORE_ENV = "L9_PROJECTION_VERDICT_STORE"
STORE_ENTRY_SCHEMA = "l9.projection-verdict-store-entry/v1"
_DISABLED = frozenset({"0", "off", "false", "no"})


def default_store_dir() -> Path | None:
    """``$L9_PROJECTION_VERDICT_STORE``, else ``~/.l9/projection-verdicts``; None when off."""
    raw = os.environ.get(STORE_ENV, "").strip()
    if raw.lower() in _DISABLED:
        return None
    return Path(raw).expanduser() if raw else Path.home() / ".l9" / "projection-verdicts"


class PersistentVerdictStore:
    """Verifier verdicts reused across runs on the exact-input key only.

    One JSON file per key digest under *directory*. Only ``ADMITTED_AND_CURRENT`` is
    stored, and only when the key is the same before and after the verifier ran, so a
    blocked or stale projection is verified on every activation. Each entry is sealed with
    HMAC-SHA256 under a machine-local secret (``.seal-key``, mode 0600). An entry whose
    schema, key or seal does not verify is removed and verified again. A store that cannot
    be read or written never blocks: the verifier runs as if the store were absent.
    """

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.events: list[dict[str, str]] = []

    def _secret(self) -> bytes | None:
        path = self.directory / ".seal-key"
        try:
            self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not path.exists():
                # Written whole to a private temp file, then linked into place: concurrent
                # verifiers never read a half-written key, and the first link wins.
                tmp = self.directory / f".seal-key.{secrets.token_hex(8)}.tmp"
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w", encoding="ascii") as handle:
                    handle.write(secrets.token_hex(32))
                try:
                    os.link(tmp, path)
                except FileExistsError:
                    pass
                finally:
                    tmp.unlink(missing_ok=True)
            secret = path.read_text(encoding="ascii").strip()
        except OSError:
            return None
        return secret.encode("ascii") if len(secret) == 64 else None

    @staticmethod
    def _seal(secret: bytes, digest: str, verdict: dict[str, Any]) -> str:
        message = _canonical({"key_digest": digest, "verdict": verdict})
        return hmac.new(secret, message, hashlib.sha256).hexdigest()

    def _record(self, binding: Path, outcome: str) -> None:
        self.events.append({"binding": _repo_rel(binding), "outcome": outcome})

    def wrap(self, verify: Verify) -> Verify:
        """*verify*, answered from the store when the exact key matches."""

        def stored(binding: Path, authority_root: Path | None) -> dict[str, Any]:
            return self._lookup(verify, binding, authority_root)

        return stored

    def _read(self, path: Path, secret: bytes, digest: str, key: dict[str, Any]) -> Any:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            entry = None
        if (
            isinstance(entry, dict)
            and entry.get("schema") == STORE_ENTRY_SCHEMA
            and entry.get("key") == key
            and isinstance(entry.get("verdict"), dict)
            and entry["verdict"].get("status") == pm.ADMITTED
            and hmac.compare_digest(
                str(entry.get("seal")), self._seal(secret, digest, entry["verdict"])
            )
        ):
            return entry["verdict"]
        path.unlink(missing_ok=True)
        return False

    def _lookup(self, verify: Verify, binding: Path, authority_root: Path | None) -> dict[str, Any]:
        key = reuse_key(binding, authority_root, PERSISTENT_SCOPE, verify)
        secret = self._secret() if key is not None else None
        if key is None or secret is None:
            self._record(binding, "unkeyed")
            return verify(binding, authority_root)
        digest = "sha256:" + hashlib.sha256(_canonical(key)).hexdigest()
        path = self.directory / f"{digest.removeprefix('sha256:')}.json"
        try:
            found = self._read(path, secret, digest, key)
        except OSError:
            found = None
        if isinstance(found, dict):
            self._record(binding, "reused")
            return copy.deepcopy(found)
        if found is False:
            self._record(binding, "refused_tampered")
        verdict = verify(binding, authority_root)
        if (
            verdict.get("status") == pm.ADMITTED
            and reuse_key(binding, authority_root, PERSISTENT_SCOPE, verify) == key
        ):
            entry = {
                "schema": STORE_ENTRY_SCHEMA,
                "key": key,
                "verdict": verdict,
                "seal": self._seal(secret, digest, verdict),
            }
            tmp = path.with_name(f"{path.name}.{secrets.token_hex(4)}.tmp")
            try:
                tmp.write_text(_canonical(entry).decode("utf-8") + "\n", encoding="utf-8")
                tmp.replace(path)
            except OSError:
                tmp.unlink(missing_ok=True)
                self._record(binding, "cold_not_stored")
                return verdict
            self._record(binding, "cold")
        else:
            self._record(binding, "cold_not_stored")
        return verdict

    def tally(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for event in self.events:
            counts[event["outcome"]] = counts.get(event["outcome"], 0) + 1
        return dict(sorted(counts.items()))

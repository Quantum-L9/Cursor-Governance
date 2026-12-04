#!/usr/bin/env python3
"""Run-scoped reuse of projection verifier verdicts on an exact-input key (lane W4-DOG-REUSE).

A caller that evaluates projection modes more than once in one process builds one
``VerdictMemo`` for that run and passes ``memo.wrap(mode, verify)`` as the ``verify`` argument
``ops/autonomy/projection_mode.ProjectionMode.evaluate`` already takes. ``projection_mode.py``
itself is unchanged, so every CLI call and /lcto behave exactly as before.

Bounds (CTO directives D8/D9): no cache service, no global or shared state, nothing written
and nothing persisted beyond the one process that holds the memo. The key includes the mode.
Design and measurement: docs/evidence/dogfood-w4/REUSE-PROPOSAL.md and REUSE-RESULT.md.
"""

from __future__ import annotations

import copy
import hashlib
import hmac
import json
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


def reuse_key(
    binding: Path, authority_root: Path | None, mode: str, verify: Verify
) -> dict[str, Any] | None:
    """The exact-input key a verdict may be reused under, or None when no input is provable.

    It names the mode, the verifier callable, the binding file, every file in the binding's
    bundle directory (component content, never a composition digest standing in for it), the
    code the verification executes (``verifier_code``), and the authority checkout's
    ``origin/main``. Any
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
        if not files or not verifiers or code_digests is None:
            return None
        return {
            "schema": REUSE_KEY_SCHEMA,
            "mode": mode,
            "verify": _callable_name(verify),
            "authority_revision": revision,
            "binding": {_repo_rel(binding): pm._digest(binding)},
            "bundle": {_repo_rel(p): pm._digest(p) for p in files},
            "verifier_code": code_digests,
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

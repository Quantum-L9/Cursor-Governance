"""Whether a bundle that is behind the newest admitted release is still admitted law.

An admission in Quantum-L9/.github changes the authority this repository's committed bundles
were cut from. Until they are regenerated and merged their verifiers report them STALE, and
that verdict stays exactly as it is: it gates publication, merge and drift. What it does not
say is that the bundle stopped being admitted. The release it was cut from keeps its own
admission, unedited (releases are immutable), and the newer one takes its place only when a
consumer activates it (`.github` admission-lifecycle, "Activated").

``judge_at_prior_release`` answers that second question for a session that wants to read the
bundle, with no verdict of its own. It rebuilds the authority as main stood just before the
newest admission landed, from the same commit objects, and asks the binding's own verifier
again. A bundle the verifier admits there is admitted at that earlier release. If several
releases landed since the bundle was cut, it steps back one admission at a time.

It refuses, and the STALE verdict stands, when:

* ``L9_ADMISSION_STRICT_ACTIVATION=1`` asks for the newest release only;
* the newest release no longer defines the projection (it was removed, not revised);
* main edited or removed the earlier release's admission record since (a withdrawal counts);
* the bundle was cut from a revision newer than the release being tried;
* the verifier says anything but admitted or stale there (forged, malformed, undecided);
* any of this cannot be read. Unknown is never admitted.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

from tools.authority.verify_coding_projection import (
    PROFILES_PATH,
    REPO_ROOT,
    Unobserved,
    blob_at,
    is_ancestor,
    load_verifier,
    pinned_checkout,
    resolve,
)

MAIN_REF = "refs/remotes/origin/main"
STRICT_ENV = "L9_ADMISSION_STRICT_ACTIVATION"
RECORDS = "docs/semantic-foundation"
DECISIONS = "docs/adr"
#: A mode checks its projections on parallel threads, and the authority's resolver is imported
#: from commit objects through process-wide import state. One thread reads it at a time.
_RESOLVER_LOCK = threading.Lock()


@dataclass(frozen=True)
class PriorRelease:
    """The earlier admitted release a bundle verified at, and what it is behind."""

    release: str
    authority_main: str
    behind: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "admitted_release": self.release,
            "authority_main_before_newer_release": self.authority_main,
            "newer_releases": list(self.behind),
            "repair": "python3 tools/authority/reconcile_projection_bundles.py --plan",
        }


@contextmanager
def _authority_as_of(root: Path, tip: str) -> Iterator[Path]:
    """A disposable checkout whose HEAD and ``origin/main`` are both *tip*."""
    with pinned_checkout(root, tip) as holder:
        checkout = Path(holder) / "authority"
        moved = subprocess.run(
            ["git", "-C", str(checkout), "fetch", "-q", str(checkout), f"+{tip}:{MAIN_REF}"],
            capture_output=True,
            check=False,
            timeout=60,
        )
        if moved.returncode != 0 or resolve(checkout, MAIN_REF) != tip:
            raise Unobserved(f"could not place {MAIN_REF} at {tip[:12]} in a snapshot")
        yield checkout


def _defines(root: Path, commit: str, profile_ref: str) -> bool:
    """Whether the projection catalog at *commit* still defines *profile_ref* exactly once."""
    raw = blob_at(root, commit, PROFILES_PATH)
    catalog = yaml.safe_load(raw) if raw is not None else None
    entries = catalog.get("projection_profiles") if isinstance(catalog, dict) else None
    if not isinstance(entries, list):
        return False
    return sum(1 for p in entries if isinstance(p, dict) and p.get("id") == profile_ref) == 1


@cache
def _verifier() -> ModuleType:
    return load_verifier(REPO_ROOT)


def _admitted_head(root: Path, tip: str) -> dict[str, Any] | None:
    """The newest admitted release at *tip*, as the shared verifier resolves it."""
    with _RESOLVER_LOCK:
        return _verifier().resolve_admitted_head(root, tip)


def _object_id(root: Path, commit: str, path: str) -> str | None:
    out = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{commit}:{path}"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    return out.stdout.strip() if out.returncode == 0 else None


def _decision_paths(root: Path, commit: str, release: str) -> list[str]:
    """The decision records at *commit* whose file name is about exactly *release*."""
    out = subprocess.run(
        ["git", "-C", str(root), "ls-tree", "--name-only", f"{commit}:{DECISIONS}"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    named = re.compile(rf"(?<![0-9.]){re.escape(release.removeprefix('v'))}(?![0-9]|\.[0-9])")
    return [f"{DECISIONS}/{n}" for n in out.stdout.splitlines() if named.search(n)]


def _record_unedited(root: Path, tip: str, main: str, release: str) -> bool:
    """Whether everything that admitted *release* reads the same on *main* as it did at *tip*.

    The resolver has just proved the admission at *tip*, in full. Release records are never
    edited once cut, so a withdrawal, correction or removal shows up as different bytes: in the
    record folder (its status line and decision packet), its evidence file, or its decision
    record. Comparing git object ids is exact and does not replay release history.
    """
    folder = f"{RECORDS}/{release}"
    evidence = f"{RECORDS}/admission-evidence/{release}.json"
    at_tip = _object_id(root, tip, folder)
    if at_tip is None or at_tip != _object_id(root, main, folder):
        return False
    paths = _decision_paths(root, tip, release)
    if _object_id(root, tip, evidence) is not None:
        paths.append(evidence)
    return all(_object_id(root, tip, p) == _object_id(root, main, p) for p in paths)


def judge_at_prior_release(
    root: Path | None,
    *,
    profile_ref: str,
    bundle_revision: str,
    judge: Callable[[Path], tuple[str, Any]],
) -> tuple[PriorRelease, Any] | None:
    """The newest earlier release *judge* admits the bundle at, with its verdict; else None.

    *judge* runs the binding's own verifier against the checkout it is given and returns
    ``("admitted" | "stale" | "refused", verdict)``. ``Unobserved`` when the authority could
    not be read: the caller keeps its STALE verdict and reports why.
    """
    if root is None or os.environ.get(STRICT_ENV) == "1":
        return None
    try:
        return _walk(root, profile_ref, bundle_revision, judge)
    except Exception as exc:  # noqa: BLE001 - Unknown is never admitted, and is never silent
        raise Unobserved(f"{type(exc).__name__}: {exc}") from exc


def _walk(
    root: Path,
    profile_ref: str,
    bundle_revision: str,
    judge: Callable[[Path], tuple[str, Any]],
) -> tuple[PriorRelease, Any] | None:
    main = resolve(root, MAIN_REF)
    newest = _admitted_head(root, main) if main is not None else None
    if main is None or newest is None or not _defines(root, newest["commit"], profile_ref):
        return None
    behind: list[str] = []
    head = newest
    while True:
        behind.append(head["release"])
        tip = resolve(root, f"{head['commit']}^1")
        # A bundle cut after this point was never current at an earlier release.
        if tip is None or not is_ancestor(root, bundle_revision, tip):
            return None
        head = _admitted_head(root, tip)
        if head is None or not _record_unedited(root, tip, main, head["release"]):
            return None
        with _authority_as_of(root, tip) as checkout:
            outcome, verdict = judge(checkout)
        if outcome == "admitted":
            return PriorRelease(head["release"], tip, tuple(behind)), verdict
        if outcome != "stale":
            return None

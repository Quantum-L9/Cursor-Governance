"""Fail-closed operator-alignment consumer boundary.

The admitted set holds the exact receipt bytes emitted for operator_doctrine.
This module does not parse that receipt, select a source, or project a view.
Coding Agent confidentiality stays BLOCKED_PRIVACY. Meta Planner is
BLOCKED_NO_CONSUMER until meta-planner mode exists, then
BLOCKED_VIEW_NOT_BOUND until a producer can prove its role view; it is never
ACTIVE here.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

MISSING_RECEIPT = "MISSING_RECEIPT"
DIGEST_MISMATCH = "DIGEST_MISMATCH"
FORGED_VIEW = "FORGED_VIEW"
ADMITTED = "ADMITTED"
BLOCKED_PRIVACY = "BLOCKED_PRIVACY"
BLOCKED_NO_CONSUMER = "BLOCKED_NO_CONSUMER"
BLOCKED_VIEW_NOT_BOUND = "BLOCKED_VIEW_NOT_BOUND"

_REPO = Path(__file__).resolve().parents[2]
# The meta-planner consumer entrypoint: its command, its control script and its contract
# directory. Presence is checked, nothing is read: this module parses no source.
_META_PLANNER_ENTRYPOINT = (
    Path("commands/meta-planner.md"),
    Path("ops/autonomy/meta_planner_mode.py"),
    Path("governance/meta-planner-mode"),
)

_RECEIPT_PATH = _REPO / "governance" / "operator-alignment" / "operator-doctrine.receipt.json"

# Exact producer bytes. The module does not parse them.
ADMITTED_PRODUCER_RECEIPTS: frozenset[bytes] = frozenset({_RECEIPT_PATH.read_bytes()})


def view_digest(view: bytes) -> str:
    """sha256 of the presented view bytes. Not a receipt schema."""
    return "sha256:" + hashlib.sha256(view).hexdigest()


def reject_unverified_view(*, receipt: Path | None, view: bytes, claimed_digest: str) -> str:
    """Accept only an admitted receipt whose view digest matches.

    A missing receipt, a claimed digest that is not the view's sha256, and any
    other receipt bytes are refused. ADMITTED names the receipt. It is not a
    loaded view.
    """
    if receipt is None or not receipt.is_file():
        return MISSING_RECEIPT
    if claimed_digest != view_digest(view):
        return DIGEST_MISMATCH
    if not _origin_admitted(receipt):
        return FORGED_VIEW
    return ADMITTED


def opt_in_operator_view(receipt: Path) -> str:
    """Cite an operator view only when the caller opts in with an admitted receipt."""
    if not receipt.is_file():
        return MISSING_RECEIPT
    if receipt.read_bytes() not in ADMITTED_PRODUCER_RECEIPTS:
        return FORGED_VIEW
    return ADMITTED


def _origin_admitted(receipt: Path) -> bool:
    if not ADMITTED_PRODUCER_RECEIPTS:
        return False
    return receipt.read_bytes() in ADMITTED_PRODUCER_RECEIPTS


def full_github_read_possible(github_root: Path) -> bool:
    """True when this actor can open a file under a .github checkout.

    Prefers strategy/ when that directory exists: that is the operator-owned
    tree a Coding Agent must not treat as cleared.
    """
    if not github_root.is_dir():
        return False
    strategy = github_root / "strategy"
    bases = (strategy, github_root) if strategy.is_dir() else (github_root,)
    for base in bases:
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.is_symlink():
                continue
            try:
                with path.open("rb") as handle:
                    handle.read(1)
            except OSError:
                continue
            return True
    return False


def coding_agent_confidentiality(github_root: Path, *, claimed: str | None = None) -> str:
    """Complete confidentiality result for the Coding Agent.

    A claimed PASS while a full .github read is possible is refused. This
    function never returns PASS. An unreadable tree is not an ACL denial, so
    it is BLOCKED_PRIVACY as well.
    """
    if claimed == "PASS" and full_github_read_possible(github_root):
        return BLOCKED_PRIVACY
    return BLOCKED_PRIVACY


def meta_planner_status(*, consumer_path: Path | None = None, repo_root: Path | None = None) -> str:
    """Complete Meta Planner result; never admitted, never ACTIVE.

    The consumer entrypoint is meta-planner mode: its command, its control
    script and its contract directory, all present in ``repo_root``. With all
    three present the consumer exists but its operator view is not bound,
    because no producer can yet prove a role view (Operator Alignment v2 is a
    candidate): BLOCKED_VIEW_NOT_BOUND. Otherwise: BLOCKED_NO_CONSUMER.

    Any other file on disk, including a view stub at ``consumer_path``, is
    not a consumer and changes nothing.
    """
    del consumer_path  # a view stub is never a consumer
    root = repo_root if repo_root is not None else _REPO
    entrypoint = all((root / part).exists() for part in _META_PLANNER_ENTRYPOINT)
    return BLOCKED_VIEW_NOT_BOUND if entrypoint else BLOCKED_NO_CONSUMER

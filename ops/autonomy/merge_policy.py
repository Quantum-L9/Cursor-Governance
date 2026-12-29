#!/usr/bin/env python3
"""Merge precondition policy: an audit verdict and live required checks before a merge (lane D10).

``ops/config/merge-policy.json`` (schema ``l9.merge-policy.v1``) names a mode per repository:

- ``off``: no precondition is evaluated; the merge path is unchanged.
- ``report``: the precondition is evaluated and every reason it would refuse is printed; the merge
  then proceeds exactly as without it.
- ``enforce``: any such reason refuses the merge (``stack_safe_merge.py`` reports MERGE_PENDING).

The precondition has two halves, both read by the tool itself:

1. ``audit_verdict.verify(repo, pr, live_head)`` must return a PASS record at the live head. A
   verdict at an earlier head is never carried forward: it is reported as such, with the advice to
   re-post the PASS at the live head.
2. The required checks at the live head, re-read here (the base branch's required contexts, then
   check runs and commit statuses at the live sha), must all pass, and their count must equal the
   verdict's ``Required CI at <sha>: <n>/<m> success`` line. The auditor's statement is a claim the
   tool checks, never the evidence.

Pure merge of the base (PR-P B2, item 2). A live head that only merges the base branch into an
audited head carries that head's PASS forward, and only when the tool proves it: the live head
has exactly two parents, the PR side holds a PASS that ``audit_verdict.verify`` accepts in full
at that parent, the other parent is already on the base branch, and no path the merge changed
on the PR side differs from the base side (``MergeFacts``). Anything unproven or unreadable is
no exemption, so the head needs its own PASS. Required checks are still read at the live head.
The exemption is evaluated only when the caller passes ``merge_facts``; ``GhMergeFacts`` reads
them over REST. A chain of such merges carries the PASS too (SAFE-MERGE-CHAIN): walking first
parents from the live head, every commit up to the audited head is a two-parent merge whose second
parent is on the base branch and which changed no path away from its base side, and the lane's own
files (the audited PR diff) are byte-identical between the audited head and the live head.

Audit tests (lane A4). A PASS may name auditor-contributed tests on an ``Audit tests:`` block, each
bound to its sha256. The verdict's claim is not the evidence: the tool re-reads every named test at
the live head and refuses unless it is present, byte-identical, collected by a required check
(the coverage guard's definition: ``REPO_TEST_FAST_PATHS`` in ``Repo.mk`` and the pytest paths
``governance-self-check`` names, outside ``norecursedirs``; or a file a literal ``node --test``
line of the ``repo-test-fast`` recipe names, CG-MP1), and neither skip/xfail-marked nor
dropped from collection by ``pytest`` options or an ancestor ``conftest.py``. That covers a builder
who keeps the bytes but disables collection, and a merged tree that lost the test. For a node test
file, the skip/todo scan covers the top-level code the PR adds or changes since its merge base
(``MergeFacts.merge_base``), so another lane's open-finding ``todo`` already on the base branch is
not the audit test; an unproven merge base or an uncertain split scans the whole file (CG-MP2).

Reads go through injectable clients so callers and tests need no network. Unknown is never a pass:
an unreadable read is a finding. An unreadable policy file evaluates in ``report`` mode, so it can
never silently switch a repository off and never blocks a merge.
"""

from __future__ import annotations

import ast
import configparser
import fnmatch
import hashlib
import json
import os
import re
import shlex
import subprocess
import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import audit_verdict
import supersede_verify

SCHEMA = "l9.merge-policy.v1"
MODES = ("off", "report", "enforce")
REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_FILE = REPO_ROOT / "ops" / "config" / "merge-policy.json"
POLICY_FILE_ENV = "L9_MERGE_POLICY_FILE"
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

#: Check-run conclusions and commit-status states that count as passing (G34's sets).
PASSING_CHECK_CONCLUSIONS = frozenset({"success", "skipped"})
PASSING_STATUS_STATES = frozenset({"success"})
PASSING = PASSING_CHECK_CONCLUSIONS | PASSING_STATUS_STATES

# Finding codes.
VERDICT_MISSING = "VERDICT_MISSING"
VERDICT_EARLIER_HEAD = "VERDICT_EARLIER_HEAD"
VERDICT_NOT_AT_LIVE_HEAD = "VERDICT_NOT_AT_LIVE_HEAD"
REQUIRED_CI_LINE = "REQUIRED_CI_LINE"
LIVE_CHECKS_NOT_GREEN = "LIVE_CHECKS_NOT_GREEN"
#: AUD-FRICTION F6: the PR's base declares no required checks (a stack base), stated
#: explicitly rather than as a formally valid "0/0". Never met: required CI is judged once
#: the PR targets the default branch.
REQUIRED_CI_NONE_DECLARED = "REQUIRED_CI_NONE_DECLARED"
LIVE_CHECKS_UNREADABLE = "LIVE_CHECKS_UNREADABLE"
VERIFY_REFUSED = "VERIFY_REFUSED"
POLICY_UNREADABLE = "POLICY_UNREADABLE"
AUDIT_TEST_MISSING = "AUDIT_TEST_MISSING"
AUDIT_TEST_CHANGED = "AUDIT_TEST_CHANGED"
AUDIT_TEST_UNCOLLECTED = "AUDIT_TEST_UNCOLLECTED"
AUDIT_TEST_DISABLED = "AUDIT_TEST_DISABLED"
AUDIT_TEST_UNREADABLE = "AUDIT_TEST_UNREADABLE"
SUPERSEDE_IDENTITY_UNVERIFIED = "SUPERSEDE_IDENTITY_UNVERIFIED"
#: Lane AUD-SUCC-VERDICT (AUD:390-406): the verified l9-pr-audit skill evidence a PASS rests on.
#: Since CIR-L10 (operator CIR-D1 A, superseding CTO REMEDIATE 1920 / AUD:402) a PASS citing no
#: bundle is accepted on the auditor's judgment; this code stays mapped for a separately governing
#: contract that mandates a bundle, should one be declared (none is today).
SKILL_EVIDENCE_MISSING = "SKILL_EVIDENCE_MISSING"
#: The cited bundle is unreadable, does not verify, or contradicts the verdict.
SKILL_EVIDENCE_UNVERIFIED = "SKILL_EVIDENCE_UNVERIFIED"
#: The bundle still holds Unknown or undispositioned obligations (AUD:403); the pending Bind alone
#: is no longer one (CIR-L10).
SKILL_EVIDENCE_UNRESOLVED = "SKILL_EVIDENCE_UNRESOLVED"
#: The bundle audits another repository, PR or head than the verdict (AUD:405).
SKILL_EVIDENCE_SUBJECT_MISMATCH = "SKILL_EVIDENCE_SUBJECT_MISMATCH"
#: A correctness criterion an earlier FAIL established is absent from the PASS (AUD:404).
CRITERION_DROPPED = "CRITERION_DROPPED"
#: The PASS names a criterion's path with other bytes than the latest FAIL that witnessed it;
#: a refreshed criterion needs a new FAIL showing it still fails (AUD:332, AUD:404).
CRITERION_CHANGED = "CRITERION_CHANGED"
#: The earlier verdicts cannot be read, so dropped criteria cannot be ruled out.
CRITERIA_UNREADABLE = "CRITERIA_UNREADABLE"
_SKILL_EVIDENCE_FINDINGS = {
    audit_verdict.AUDIT_EVIDENCE_MISSING: SKILL_EVIDENCE_MISSING,
    audit_verdict.AUDIT_EVIDENCE_UNREADABLE: SKILL_EVIDENCE_UNVERIFIED,
    audit_verdict.AUDIT_EVIDENCE_UNVERIFIED: SKILL_EVIDENCE_UNVERIFIED,
    audit_verdict.AUDIT_EVIDENCE_CONTRADICTED: SKILL_EVIDENCE_UNVERIFIED,
    audit_verdict.AUDIT_EVIDENCE_UNRESOLVED: SKILL_EVIDENCE_UNRESOLVED,
    audit_verdict.AUDIT_EVIDENCE_SUBJECT_MISMATCH: SKILL_EVIDENCE_SUBJECT_MISMATCH,
}

#: pytest's configuration files, in pytest's own precedence (the first that applies is used).
PYTEST_CONFIG_FILES = ("pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")

# The required collectors, as the coverage guard defines them
# (tests/ops/scripts/test_required_ci_collects_all_tests.py; a parity test holds them equal).
REPO_MK = "Repo.mk"
GOVERNANCE_SELF_CHECK = ".github/workflows/governance-self-check.yml"
GOVERNANCE_SELF_CHECK_PATHS = ("environment/agents/adapters/claude-code/tests",)
TEST_FILE_PATTERNS = ("test_*.py", "*_test.py")
_FAST_ASSIGN = re.compile(r"^REPO_TEST_FAST_PATHS\s*(?::=|\+=|=)\s*(.*)$")
#: The fast target whose recipe lines may name literal ``node --test`` files (Website-Bot).
REPO_TEST_FAST_TARGET = "repo-test-fast"
_ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=[^$`]*$")
_SHELL_OPERATORS = (";", "&&", "||", "|", ">", "<", "$(", "`")
#: node options that take a value (``--flag value`` or ``--flag=value``) and select no tests.
_NODE_VALUE_OPTIONS = frozenset(
    {"--import", "--require", "-r", "--loader", "--experimental-loader", "--conditions", "-C"}
)
#: node test-runner options that select no tests; accepted only as ``--flag=value``.
_NODE_TEST_VALUE_OPTIONS = frozenset(
    {"--test-timeout", "--test-concurrency", "--test-reporter", "--test-reporter-destination"}
)
_NODE_TEST_SUFFIXES = (".js", ".mjs", ".cjs", ".ts", ".mts", ".cts", ".tsx", ".jsx")
#: In-file calls and options that skip or todo a ``node:test`` test: ``test.skip(``, the runtime
#: ``t.skip()`` / ``context.todo()`` on any test-context name, a ``skip``/``todo`` option with any
#: value but literal ``false``, and the ``{ skip }`` shorthand. The colon is matched before the
#: lookahead so whitespace cannot backtrack past it (``{ skip: false }`` is enabled, CG-MP1 NM2).
_NODE_DISABLING = re.compile(
    r"\b[A-Za-z_$][\w$]*\s*\.\s*(?:skip|todo)\s*\("
    r"|\b(?:skip|todo)[\"']?\s*:(?!\s*false\b)"
    r"|[{,]\s*(?:skip|todo)\s*(?=[,}])"
)
#: In-file markers that skip, xfail or uncollect a test.
_DISABLING_MARKERS = re.compile(
    r"pytest\.mark\.(?:skip|skipif|xfail)\b|pytest\.(?:skip|xfail|importorskip)\s*\("
    r"|unittest\.(?:skip|skipIf|skipUnless|expectedFailure)\b|^\s*__test__\s*=\s*False",
    re.M,
)
#: conftest hooks that can drop collected items; their effect cannot be proven by reading.
_COLLECTION_HOOKS = ("pytest_ignore_collect", "pytest_collection_modifyitems", "pytest_deselected")

_REQUIRED_CI_REASONS = frozenset(
    {
        audit_verdict.REQUIRED_CI_MALFORMED,
        audit_verdict.REQUIRED_CI_MISSING,
        audit_verdict.REQUIRED_CI_SHA_MISMATCH,
        audit_verdict.REQUIRED_CI_NOT_GREEN,
    }
)


class PolicyUnreadable(RuntimeError):
    """The policy file cannot be read as ``l9.merge-policy.v1``."""


def policy_file() -> Path:
    override = os.environ.get(POLICY_FILE_ENV, "").strip()
    return Path(override).expanduser() if override else POLICY_FILE


def load_policy(path: Path | None = None) -> dict[str, Any]:
    """``{"default": mode, "repos": {repo lowercased: mode}}`` from the policy file.

    Raises PolicyUnreadable on any read, parse or shape error.
    """
    path = path or policy_file()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PolicyUnreadable(f"{path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise PolicyUnreadable(f"{path}: not a JSON object")
    extra = sorted(set(payload) - {"$schema", "schema", "default", "repos"})
    if extra:
        raise PolicyUnreadable(f"{path}: unknown keys {extra}")
    if payload.get("schema") != SCHEMA:
        raise PolicyUnreadable(f"{path}: schema is not {SCHEMA}")
    default = payload.get("default")
    if default not in MODES:
        raise PolicyUnreadable(f"{path}: default {default!r} is not one of {list(MODES)}")
    repos = payload.get("repos")
    if not isinstance(repos, dict):
        raise PolicyUnreadable(f"{path}: repos is not an object")
    found: dict[str, str] = {}
    for repo, mode in repos.items():
        if not isinstance(repo, str) or not _REPO.match(repo):
            raise PolicyUnreadable(f"{path}: {repo!r} is not owner/name")
        if mode not in MODES:
            raise PolicyUnreadable(f"{path}: {repo} mode {mode!r} is not one of {list(MODES)}")
        key = repo.lower()
        if key in found:
            raise PolicyUnreadable(f"{path}: {repo} is listed twice")
        found[key] = mode
    return {"default": default, "repos": found}


def mode_for(repo: str, path: Path | None = None) -> tuple[str, str | None]:
    """(mode, note) for ``repo``. An unreadable policy is ``report`` with the reason as the note."""
    try:
        policy = load_policy(path)
    except PolicyUnreadable as exc:
        return "report", f"merge policy unreadable ({exc}); evaluating in report mode"
    return policy["repos"].get(repo.lower(), policy["default"]), None


class MergeFacts(Protocol):
    """The git facts the pure-merge exemption needs. Any exception counts as unproven."""

    def parents(self, repo: str, sha: str) -> Sequence[str]:
        """The commit's parent shas, in order."""
        ...

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        """True when ``sha`` is contained in the PR's base branch."""
        ...

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        """Every path that differs between two commits (complete, or raise)."""
        ...


#: GitHub's compare endpoint lists at most this many files; a full list is not provably complete.
COMPARE_FILE_LIMIT = 300


#: What a remote read through ``MergeFacts`` / ``VerdictClient`` raises when it cannot answer:
#: ``gh`` exiting non-zero or a refused shape (RuntimeError, as ``GhMergeFacts._get`` and
#: ``audit_verdict``'s client raise), a missing ``gh`` or filesystem fault (OSError), a timeout
#: (subprocess.SubprocessError), a body that is not JSON (ValueError), and a JSON body of the
#: wrong shape (KeyError, TypeError, AttributeError). The SAFE-MERGE-CHAIN reads catch exactly
#: these as "unresolved / unproven" (CIR-L7). Anything else is a defect, not an unreadable
#: fact: it propagates out of ``evaluate`` and the merge does not happen, which is also closed.
_REMOTE_READ_FAULTS: tuple[type[BaseException], ...] = (
    RuntimeError,
    OSError,
    subprocess.SubprocessError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
)


@dataclass(frozen=True)
class GhMergeFacts:
    """``MergeFacts`` over GitHub REST (``gh api``)."""

    def _get(self, path: str) -> Any:
        done = subprocess.run(
            ["gh", "api", path], capture_output=True, text=True, check=False, timeout=60
        )
        if done.returncode != 0:
            raise RuntimeError(f"gh api {path}: {done.stderr.strip()[:300]}")
        return json.loads(done.stdout)

    def parents(self, repo: str, sha: str) -> list[str]:
        commit = self._get(f"repos/{repo}/commits/{sha}")
        return [str(p["sha"]) for p in commit.get("parents") or []]

    def on_base(self, repo: str, pr: int, sha: str) -> bool:
        base = str(self._get(f"repos/{repo}/pulls/{pr}")["base"]["ref"])
        status = self._get(f"repos/{repo}/compare/{sha}...{base}").get("status")
        return status in ("ahead", "identical")

    def changed_paths(self, repo: str, base: str, head: str) -> set[str]:
        files = self._get(f"repos/{repo}/compare/{base}...{head}").get("files") or []
        if len(files) >= COMPARE_FILE_LIMIT:
            raise RuntimeError(f"{base}...{head} lists {len(files)} files; the list may be cut")
        return {str(f["filename"]) for f in files}

    def merge_base(self, repo: str, pr: int, head: str) -> str:
        """The merge base of ``head`` and the PR's base branch (optional ``MergeFacts`` fact)."""
        base = str(self._get(f"repos/{repo}/pulls/{pr}")["base"]["ref"])
        compare = self._get(f"repos/{repo}/compare/{base}...{head}")
        sha = (compare.get("merge_base_commit") or {}).get("sha")
        if not isinstance(sha, str) or not sha:
            raise RuntimeError(f"{base}...{head} names no merge base")
        return sha


@dataclass(frozen=True)
class _PinnedHead:
    """A verdict client whose live head is the audited parent, for ``verify`` at that parent."""

    client: Any
    head: str

    def pull_head(self, repo: str, pr: int) -> str:
        return self.head

    def issue_comments(self, repo: str, pr: int) -> Sequence[Mapping[str, Any]]:
        return self.client.issue_comments(repo, pr)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.client, name)


#: Most base merges walked back from the live head looking for the audited head (SAFE-MERGE-CHAIN).
#: A bound, not a policy: a chain longer than this needs a fresh PASS.
MAX_BASE_MERGE_CHAIN = 20
_NO_PASS_ON_EITHER_PARENT = "neither parent of"


def pure_merge_carry(
    repo: str,
    pr: int,
    head_sha: str,
    *,
    verdict_client: audit_verdict.VerdictClient,
    merge_facts: MergeFacts,
    evidence_reader: audit_verdict.EvidenceReader | None = None,
) -> tuple[audit_verdict.VerdictRecord | None, str]:
    """The audited head's PASS when ``head_sha`` only merges the base into it; else why not.

    One merge is judged exactly as before (either parent may be the audited one). When neither
    parent holds a PASS, a *chain* of base merges is tried (``base_merge_chain_carry``). Either
    way the audited PASS is accepted only through ``audit_verdict.verify`` with
    ``evidence_reader``, so it must rest on verified skill evidence.
    """
    record, why = _single_merge_carry(
        repo,
        pr,
        head_sha,
        verdict_client=verdict_client,
        merge_facts=merge_facts,
        evidence_reader=evidence_reader,
    )
    if record is not None or not why.startswith(_NO_PASS_ON_EITHER_PARENT):
        return record, why
    chained, chain_why = base_merge_chain_carry(
        repo,
        pr,
        head_sha,
        verdict_client=verdict_client,
        merge_facts=merge_facts,
        evidence_reader=evidence_reader,
    )
    if chained is not None:
        return chained, chain_why
    return None, f"{why}; {chain_why}"


def _malformed_verdict_at(
    verdict_client: audit_verdict.VerdictClient, repo: str, pr: int, head: str
) -> bool:
    """True when a verdict comment names ``repo#pr@head`` but does not parse (PR audit F01).

    Uses ``audit_verdict``'s own recogniser and parser, so "malformed" means exactly what it
    means to ``verify``. An unreadable comment list is treated as malformed: unknown is never an
    absent verdict the walk may pass over.
    """
    try:
        comments = list(verdict_client.issue_comments(repo, pr))
    except _REMOTE_READ_FAULTS:  # unreadable is unresolved, never absent
        return True
    return any(
        audit_verdict.is_verdict_comment(comment)
        and isinstance(audit_verdict.parse_comment(comment), audit_verdict.Refusal)
        and audit_verdict._names_head(comment, repo, pr, head)  # noqa: SLF001 - same plane
        for comment in comments
    )


def base_merge_chain_carry(
    repo: str,
    pr: int,
    head_sha: str,
    *,
    verdict_client: audit_verdict.VerdictClient,
    merge_facts: MergeFacts,
    evidence_reader: audit_verdict.EvidenceReader | None = None,
) -> tuple[audit_verdict.VerdictRecord | None, str]:
    """The audited head's PASS when ``head_sha`` is a chain of pure base merges on top of it.

    Walking first parents back from the live head, every commit up to the audited head must be a
    two-parent merge whose second parent is on the base branch, and no merge may change a path
    away from its base side (the single-merge test, per link). The audited head is the first
    first-parent that holds a PASS. Finally the lane's own files, the paths the audited PR diff
    changed (merge base to audited head), must be byte-identical between the audited head and the
    live head. Anything unproven or unreadable carries nothing.
    """
    links: list[tuple[str, str, str]] = []  # (merge, first parent, second parent)
    current = head_sha
    record: audit_verdict.VerdictRecord | None = None
    try:
        for _ in range(MAX_BASE_MERGE_CHAIN):
            parents = list(merge_facts.parents(repo, current))
            if len(parents) != 2:
                return None, f"chain: {current} is not a two-parent merge"
            first, second = parents
            if not merge_facts.on_base(repo, pr, second):
                return None, f"chain: second parent {second} of {current} is not on the base branch"
            links.append((current, first, second))
            found = audit_verdict.verify(
                repo,
                pr,
                first,
                _PinnedHead(verdict_client, first),
                evidence_reader=evidence_reader,
            )
            if not isinstance(found, audit_verdict.Refusal):
                record = found
                break
            if found.reason == audit_verdict.VERDICT_MISSING and _malformed_verdict_at(
                verdict_client, repo, pr, first
            ):
                # PR audit F01: verify() reports a head whose only verdict is malformed as
                # VERDICT_MISSING (its established contract); for the walk that verdict is
                # unresolved, not absent.
                found = audit_verdict.Refusal(
                    audit_verdict.VERDICT_MALFORMED_AT_HEAD,
                    f"the only verdict at {first} does not parse",
                )
            if found.reason != audit_verdict.VERDICT_MISSING:
                # A FAIL, a contradiction, a malformed or an unverifiable verdict at an
                # intermediate head is an unresolved audit: only a genuinely absent verdict lets
                # the walk continue to an older PASS.
                return None, (
                    f"chain: intermediate head {first} has an audit refusal "
                    f"({found.reason}); an older PASS is not carried past it"
                )
            current = first
        else:
            return None, f"chain: no PASS within {MAX_BASE_MERGE_CHAIN} base merges of {head_sha}"
        for merge, first, second in links:
            touched = sorted(
                merge_facts.changed_paths(repo, first, merge)
                & merge_facts.changed_paths(repo, second, merge)
            )
            if touched:
                return None, (
                    f"chain: merge {merge} changed {len(touched)} path(s) away from the base side "
                    f"({', '.join(touched[:5])}): not a pure merge of the base"
                )
        audited = links[-1][1]
        fork = _merge_base(repo, pr, audited, merge_facts)
        if fork is None:
            return None, f"chain: the merge base of audited head {audited} is unproven"
        lane = merge_facts.changed_paths(repo, fork, audited)
        if not lane:
            return None, f"chain: the audited PR diff {fork}...{audited} names no path"
        moved = sorted(lane & merge_facts.changed_paths(repo, audited, head_sha))
    except _REMOTE_READ_FAULTS as exc:  # unproven is never an exemption
        return None, f"chain of base merges into {head_sha} unproven: {exc}"
    if moved:
        return None, (
            f"chain: {len(moved)} lane file(s) differ between audited head {audited} and "
            f"{head_sha} ({', '.join(moved[:5])})"
        )
    return record, (
        f"chain of {len(links)} pure base merges into audited head {audited}; "
        f"{len(lane)} lane file(s) unchanged"
    )


def _single_merge_carry(
    repo: str,
    pr: int,
    head_sha: str,
    *,
    verdict_client: audit_verdict.VerdictClient,
    merge_facts: MergeFacts,
    evidence_reader: audit_verdict.EvidenceReader | None = None,
) -> tuple[audit_verdict.VerdictRecord | None, str]:
    """The audited parent's PASS when ``head_sha`` only merges the base into it; else why not.

    The parent's PASS is accepted only through ``audit_verdict.verify``, so it too must rest on
    verified skill evidence; a parent PASS without it carries nothing.
    """
    try:
        parents = list(merge_facts.parents(repo, head_sha))
    except Exception as exc:  # noqa: BLE001 - unproven is never an exemption
        return None, f"parents of {head_sha} unreadable: {exc}"
    if len(parents) != 2:
        return None, f"{head_sha} is not a two-parent merge"
    for audited, other in (parents, parents[::-1]):
        record = audit_verdict.verify(
            repo,
            pr,
            audited,
            _PinnedHead(verdict_client, audited),
            evidence_reader=evidence_reader,
        )
        if isinstance(record, audit_verdict.Refusal):
            continue
        try:
            if not merge_facts.on_base(repo, pr, other):
                return None, f"the other parent {other} is not on the base branch"
            merged = merge_facts.changed_paths(repo, audited, head_sha)
            base_side = merge_facts.changed_paths(repo, other, head_sha)
        except Exception as exc:  # noqa: BLE001
            return None, f"merge of {other} into {audited} unproven: {exc}"
        touched = sorted(merged & base_side)
        if touched:
            return None, (
                f"the merge changed {len(touched)} path(s) away from the base side "
                f"({', '.join(touched[:5])}): not a pure merge of the base"
            )
        return record, f"pure merge of base {other} into audited head {audited}"
    return None, f"neither parent of {head_sha} holds a PASS verdict"


class ChecksClient(Protocol):
    """The reads the live required-check half needs. Any exception counts as unreadable."""

    def required_contexts(self, repo: str, pr: int) -> Sequence[str]:
        """Required status contexts on the PR's base branch (rulesets and classic protection)."""
        ...

    def context_states(self, repo: str, sha: str) -> Mapping[str, str]:
        """Latest state per context at ``sha`` (check-run conclusion or commit-status state)."""
        ...


@dataclass(frozen=True)
class Finding:
    """One reason the precondition is not met."""

    code: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "detail": self.detail}


@dataclass(frozen=True)
class Precondition:
    """What the tool found for one PR at its live head."""

    repo: str
    pr: int
    head_sha: str
    findings: tuple[Finding, ...] = field(default=())
    verdict_comment: int | None = None
    live_passed: int | None = None
    live_total: int | None = None
    carried_from: str | None = None
    #: The evidence class of the verdict record this evaluation accepted (CIR-L10,
    #: ``audit_verdict.evidence_class``), taken from that record itself, never from a re-read of
    #: the comment. None when no verdict was accepted.
    audit_evidence: str | None = None
    #: The Bind coordinates that accepted record leaves pending; None when none was accepted.
    pending_bindings: tuple[str, ...] | None = None

    @property
    def met(self) -> bool:
        return not self.findings

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo": self.repo,
            "pr": self.pr,
            "head_sha": self.head_sha,
            "met": self.met,
            "findings": [finding.to_dict() for finding in self.findings],
            "verdict_comment": self.verdict_comment,
            "carried_from": self.carried_from,
            "audit_evidence": self.audit_evidence,
            "live_required_checks": (
                None
                if self.live_total is None
                else {"passed": self.live_passed, "total": self.live_total}
            ),
        }


class TreeClient(Protocol):
    """Reads one file at a commit. ``None`` means absent there; any exception is unreadable."""

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None: ...


@dataclass(frozen=True)
class GhRestTree(audit_verdict.GhRestFiles):
    """``TreeClient`` over GitHub REST (``gh api`` contents, raw media type).

    The same reader ``audit_verdict`` uses for skill evidence (``GhRestFiles``), so the two never
    drift apart.
    """


def fast_paths(repo_mk: str) -> list[str]:
    """The literal paths of every ``REPO_TEST_FAST_PATHS`` assignment in a ``Repo.mk`` text."""
    lines = repo_mk.splitlines()
    paths: list[str] = []
    index = 0
    while index < len(lines):
        match = _FAST_ASSIGN.match(lines[index])
        index += 1
        if not match:
            continue
        chunk = match.group(1)
        while chunk.rstrip().endswith("\\") and index < len(lines):
            chunk = chunk.rstrip()[:-1] + " " + lines[index]
            index += 1
        paths += chunk.rstrip("\\").split()
    return paths


def recipe_test_paths(repo_mk: str, target: str = REPO_TEST_FAST_TARGET) -> list[str]:
    """The literal test files the ``target`` recipe in a ``Repo.mk`` text runs with ``node --test``.

    Each recipe command is read on its own. It yields files only when it is provably a
    ``node ... --test <files>`` command: optional leading ``NAME=value`` assignments, ``node``,
    known options only, no option that deselects tests (``--test-only``, name or skip patterns,
    shards), no shell operator, and every file word literal (no ``$``, glob or directory) with a
    script extension. Any other command, or one that does not tokenize, yields nothing, so a file
    reached only through it stays uncollected (fail closed). Comment and blank lines are skipped.
    """
    lines = repo_mk.splitlines()
    rule = re.compile(rf"^{re.escape(target)}\s*:(?![:=])")
    paths: list[str] = []
    index = 0
    while index < len(lines) and not rule.match(lines[index]):
        index += 1
    index += 1
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line.strip() or line.startswith("#"):
            continue
        if not line.startswith("\t"):
            break
        command = line[1:]
        while command.rstrip().endswith("\\") and index < len(lines):
            command = command.rstrip()[:-1] + " " + lines[index].lstrip("\t")
            index += 1
        paths += _node_test_files(command.strip().lstrip("@-+").strip())
    return paths


def _node_test_files(command: str) -> list[str]:
    """The files one recipe command runs with ``node --test``; empty unless fully proven."""
    if not command or command.startswith("#") or any(op in command for op in _SHELL_OPERATORS):
        return []
    try:
        words = shlex.split(command)
    except ValueError:
        return []
    index = 0
    while index < len(words) and _ENV_ASSIGN.match(words[index]):
        index += 1
    if index >= len(words) or words[index] != "node":
        return []
    index += 1
    tested = False
    files: list[str] = []
    while index < len(words):
        word = words[index]
        index += 1
        if word.startswith("-"):
            flag, has_value, _ = word.partition("=")
            if flag == "--test" and not has_value:
                tested = True
            elif flag in _NODE_VALUE_OPTIONS:
                if not has_value:
                    if index >= len(words):
                        return []
                    index += 1
            elif not (flag in _NODE_TEST_VALUE_OPTIONS and has_value):
                # Unknown, or deselecting (--test-only, --test-name-pattern, --test-shard, ...).
                return []
            continue
        if any(char in word for char in "$*?[]{}") or not word.endswith(_NODE_TEST_SUFFIXES):
            return []
        files.append(word.removeprefix("./"))
    return files if tested else []


def self_check_paths(workflow: str | None) -> list[str]:
    """The named paths governance-self-check's workflow text runs pytest on."""
    if not workflow:
        return []
    return [
        path
        for path in GOVERNANCE_SELF_CHECK_PATHS
        if re.search(rf"pytest\b[^\n]*{re.escape(path)}", workflow)
    ]


def _under(path: str, prefix: str) -> bool:
    prefix = prefix.strip("/")
    return path == prefix or path.startswith(prefix + "/")


def _covers(path: str, target: str, base: str = "") -> bool:
    """True when ``target`` (relative to ``base``; a path or a glob) names ``path`` or a parent."""
    target = target.strip().rstrip("/")
    if not target:
        return False
    full = f"{base}/{target}" if base else target
    full = full.removeprefix("./")
    return _under(path, full) or fnmatch.fnmatch(path, full)


def _string_entries(source: str, names: tuple[str, ...]) -> list[str]:
    """String literals assigned or appended to ``names`` in a conftest's source."""
    tree = ast.parse(source)
    found: list[str] = []
    for node in ast.walk(tree):
        targets: list[ast.expr] = []
        value: ast.AST | None = None
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            targets, value = [node.target], node.value
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            owner = node.func.value
            if isinstance(owner, ast.Name) and owner.id in names:
                found += [
                    a.value
                    for a in node.args
                    if isinstance(a, ast.Constant) and isinstance(a.value, str)
                ]
            continue
        if value is None or not any(isinstance(t, ast.Name) and t.id in names for t in targets):
            continue
        found += [
            n.value
            for n in ast.walk(value)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        ]
    return found


def _conftest_disables(path: str, directory: str, source: str) -> str | None:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"{directory or '.'}/conftest.py does not parse ({exc.msg})"
    hooks = sorted(
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name in _COLLECTION_HOOKS
    )
    where = f"{directory}/conftest.py" if directory else "conftest.py"
    if hooks:
        return f"{where} defines {', '.join(hooks)}, which can drop it from collection"
    for entry in _string_entries(source, ("collect_ignore", "collect_ignore_glob")):
        if _covers(path, entry, directory):
            return f"{where} lists {entry!r} in collect_ignore"
    return None


class ConfigUnevaluated(ValueError):
    """The pytest configuration in force cannot be evaluated here; unknown is never a pass."""


def pytest_config(repo: str, sha: str, tree: TreeClient) -> tuple[str | None, dict[str, Any]]:
    """(the configuration file pytest uses at ``sha``, its pytest options).

    Follows pytest's precedence: ``pytest.ini`` and ``.pytest.ini`` always apply; then
    ``pyproject.toml`` with a ``[tool.pytest...]`` table, ``tox.ini`` with ``[pytest]``,
    ``setup.cfg`` with ``[tool:pytest]``. Only ``pyproject.toml`` is evaluated: any other file
    in force raises ``ConfigUnevaluated`` (M-A4-4 F2). Read errors propagate.
    """
    for name in PYTEST_CONFIG_FILES:
        data = tree.file_bytes(repo, sha, name)
        if data is None:
            continue
        text = data.decode("utf-8")
        if name in ("pytest.ini", ".pytest.ini"):
            raise ConfigUnevaluated(
                f"{name} is the pytest configuration in force; merge_policy evaluates only "
                "pyproject.toml"
            )
        if name == "pyproject.toml":
            table = tomllib.loads(text).get("tool", {}).get("pytest")
            if table is None:
                continue
            if not isinstance(table, dict):
                raise ConfigUnevaluated("pyproject.toml [tool.pytest] is not a table")
            options = table.get("ini_options", table)
            return name, options if isinstance(options, dict) else {}
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(text)
        except configparser.Error as exc:
            raise ConfigUnevaluated(f"{name} does not parse: {exc}") from exc
        if parser.has_section("pytest" if name == "tox.ini" else "tool:pytest"):
            raise ConfigUnevaluated(
                f"{name} is the pytest configuration in force; merge_policy evaluates only "
                "pyproject.toml"
            )
    return None, {}


def _addopts_disables(path: str, source: str | None, options: Mapping[str, Any]) -> str | None:
    """Why the pytest options in force drop ``path`` from the run, or None."""
    addopts = options.get("addopts", "")
    tokens = shlex.split(addopts) if isinstance(addopts, str) else [str(a) for a in addopts]
    flags = ("--ignore", "--ignore-glob", "--deselect")
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("-k", "-m") or (token[:2] in ("-k", "-m") and not token.startswith("--")):
            # A keyword or marker expression can deselect any test; it cannot be proven not to.
            return f"{source} addopts {token!r} can deselect it"
        flag, _, value = token.partition("=")
        if flag in flags:
            if not value and index + 1 < len(tokens):
                index += 1
                value = tokens[index]
            if _covers(path, value.split("::", 1)[0]):
                return f"{source} addopts {flag} {value!r}"
        index += 1
    return None


#: A disabling call whose receiver sits on an earlier top-level line (``test\n  .skip(``): in code
#: the PR adds or changes, the receiver may be in an unchanged chunk, so any ``.skip(`` counts.
_NODE_DISABLING_SCOPED = re.compile(rf"{_NODE_DISABLING.pattern}|\.\s*(?:skip|todo)\s*\(")
#: Tokens after which ``/`` opens a regular expression literal rather than dividing.
_REGEX_AFTER_WORDS = frozenset(
    {"return", "typeof", "case", "do", "else", "in", "of", "void", "yield", "await", "delete",
     "instanceof", "new", "throw"}
)  # fmt: skip
_CLOSERS = {")": "(", "]": "[", "}": "{"}


def js_top_level_chunks(source: str) -> list[str] | None:
    """A JS/TS source split at its top-level statement boundaries, or None when not certain.

    A boundary is a newline or ``;`` with no bracket, string, template, comment or regular
    expression open. Each chunk is stripped; empty chunks are dropped. An unterminated string,
    comment, template or regular expression, or an unbalanced bracket, returns None: the caller
    then cannot locate the code a change touched and must scan the whole file.
    """
    stack: list[str] = []
    chunks: list[str] = []
    start = 0
    index = 0
    last = ""  # the last significant code character, for the regex-or-divide decision
    word = ""  # the last identifier, for the same decision
    size = len(source)

    def boundary(at: int) -> None:
        nonlocal start
        text = source[start:at].strip()
        if text:
            chunks.append(text)
        start = at + 1

    while index < size:
        char = source[index]
        if stack and stack[-1] == "`":
            if char == "\\":
                index += 2
                continue
            if char == "`":
                stack.pop()
                last, word = "`", ""
            elif source.startswith("${", index):
                stack.append("${")
                last, word = "{", ""
                index += 2
                continue
            index += 1
            continue
        if source.startswith("//", index):
            end = source.find("\n", index)
            index = size if end < 0 else end
            continue
        if source.startswith("/*", index):
            end = source.find("*/", index + 2)
            if end < 0:
                return None
            index = end + 2
            continue
        if char in "'\"":
            index += 1
            while index < size and source[index] != char:
                if source[index] == "\n":
                    return None
                index += 2 if source[index] == "\\" else 1
            if index >= size:
                return None
            last, word = char, ""
            index += 1
            continue
        opens_regex = not last or last in "(,=:[!&|?{};+-*%<>~^" or word in _REGEX_AFTER_WORDS
        if char == "/" and opens_regex:
            index += 1
            in_class = False
            while index < size and (in_class or source[index] != "/"):
                if source[index] == "\n":
                    return None
                if source[index] == "\\":
                    index += 1
                elif source[index] == "[":
                    in_class = True
                elif source[index] == "]":
                    in_class = False
                index += 1
            if index >= size:
                return None
            last, word = "/", ""
            index += 1
            continue
        if char == "`":
            stack.append("`")
        elif char in "([{":
            stack.append(char)
        elif char in ")]}":
            if stack and stack[-1] == "${" and char == "}":
                stack.pop()
            elif not stack or stack.pop() != _CLOSERS[char]:
                return None
        elif not stack and char in "\n;":
            boundary(index)
        if char.isalnum() or char in "_$":
            word = word + char if last and (last.isalnum() or last in "_$") else char
            last = char
        elif not char.isspace():
            last, word = char, ""
        index += 1
    if stack:
        return None
    boundary(size)
    return chunks


def _merge_base(repo: str, pr: int, head_sha: str, merge_facts: Any) -> str | None:
    """The merge base from ``merge_facts.merge_base`` when it offers one; None if unproven."""
    reader = getattr(merge_facts, "merge_base", None)
    if not callable(reader):
        return None
    # nosemgrep: l9.baseline.python.broad-except -- unproven: scan whole file
    try:
        sha = reader(repo, pr, head_sha)
    except Exception:  # noqa: BLE001 - unproven: the caller scans the whole file
        return None
    return sha if isinstance(sha, str) and sha else None


def _node_disabled(
    repo: str, path: str, data: bytes, tree: TreeClient, base_sha: str | None
) -> str | None:
    """Why a node-collected audit test is disabled, or None (CG-MP1 NM1/NM2, CG-MP2).

    The verdict binds the whole file but names no test, so the audit tests are located by the
    PR's own change: the top-level chunks of the file at the head that are not in the file at the
    merge base. A disabling form there (an added or changed test, describe, loop or option) is
    refused. A chunk byte-identical to one at the merge base is code already on the base branch,
    such as another lane's open-finding ``todo`` witness, and is not the audit test. When the merge
    base, its copy of the file, or either file's top-level split is not certain, the whole file is
    scanned (fail closed). A file new at the head is scanned whole by the same rule.
    """
    text = data.decode("utf-8", "replace")
    scope = "the whole file"
    scanned = text
    pattern = _NODE_DISABLING
    if base_sha is not None:
        try:
            before = tree.file_bytes(repo, base_sha, path)
        except Exception:  # noqa: BLE001 - unreadable base: scan the whole file
            before = None
            scope = f"the whole file (unreadable at merge base {base_sha})"
        else:
            head_chunks = js_top_level_chunks(text)
            base_text = before.decode("utf-8", "replace") if before is not None else ""
            base_chunks = js_top_level_chunks(base_text)
            if head_chunks is None or base_chunks is None:
                scope = "the whole file (its top-level code could not be split with certainty)"
            else:
                unchanged: dict[str, int] = {}
                for chunk in base_chunks:
                    unchanged[chunk] = unchanged.get(chunk, 0) + 1
                changed: list[str] = []
                kept: list[str] = []
                for chunk in head_chunks:
                    if unchanged.get(chunk, 0):
                        unchanged[chunk] -= 1
                        kept.append(chunk)
                    else:
                        changed.append(chunk)
                scope = f"code the PR adds or changes since merge base {base_sha}"
                scanned = "\n".join(changed)
                pattern = _NODE_DISABLING_SCOPED
                applied = _base_disabling_reference(kept, scanned)
                if applied is _UNREADABLE_BASE_DISABLING:
                    # F2 (#1732): a disabling form in base code that is neither a test-call
                    # witness nor a readable binding: what reaches it cannot be proven, so the
                    # whole file is scanned (fail closed).
                    scope = (
                        "the whole file (a disabling form in unchanged code binds no readable name)"
                    )
                    scanned = text
                    pattern = _NODE_DISABLING
                elif applied is not None:
                    return (
                        f"{path} applies {applied!r}, a disabling option declared in code already "
                        f"on the base, in {scope}"
                    )
    marker = pattern.search(scanned)
    if marker is None:
        return None
    return f"{path} carries {marker.group(0).strip()!r} in {scope}"


#: MP2-FIX F2: a top-level chunk that continues onto the next line (``const off = () =>`` then
#: ``({ skip })``; a ternary split before ``?`` / ``:``). Joined before bindings are read.
_CONTINUES_AFTER = re.compile(
    r"(?:=>|[=?:,(\[{+\-*/%|&]|\?\?|\b(?:return|new|typeof|await|yield|in|of))\s*$"
)
_CONTINUES_BEFORE = re.compile(r"^\s*(?:[?:.)\]},|&]|\?\?|=>)")
#: A base statement that is a test-call witness (a foreign ``todo`` test, a loop of them): it
#: binds nothing another chunk can apply, so a disabling form inside it taints nothing.
_WITNESS_STATEMENT = re.compile(
    r"^\s*(?:void\s+|await\s+)?(?:(?:test|it|describe|suite|before|after|beforeEach|afterEach)"
    r"\b(?:\s*\.\s*[A-Za-z_$][\w$]*)*\s*\(|for\s*(?:await\s*)?\()"
)
_DECLARATION_HEAD = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?(?:declare\s+)?(?:const|let|var)\s+"
)
_NAMED_DECLARATION = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?(?:declare\s+)?(?:abstract\s+)?"
    r"(?:(?:async\s+)?function\s*\*?|class)\s*(?P<name>[A-Za-z_$][\w$]*)"
)
_ASSIGNMENT_TARGET = re.compile(
    r"^\s*(?P<name>[A-Za-z_$][\w$]*)\s*(?:\.[\w$]+\s*|\[[^\]]*\]\s*)*"
    r"(?:[+\-*/%|&^]|\?\?|\|\||&&)?=(?![=>])"
)
_IDENTIFIER = re.compile(r"(?<![\w$.])[A-Za-z_$][\w$]*")
#: The sentinel :func:`_base_disabling_reference` returns when base code carries a disabling
#: form it cannot attribute to a name (fail closed: the caller scans the whole file).
_UNREADABLE_BASE_DISABLING = "\x00unreadable"


def _join_continuations(chunks: Sequence[str]) -> list[str]:
    """Top-level chunks rejoined where one statement continues onto the next chunk (F2)."""
    statements: list[str] = []
    for chunk in chunks:
        if statements and (
            _CONTINUES_AFTER.search(statements[-1]) or _CONTINUES_BEFORE.match(chunk)
        ):
            statements[-1] = f"{statements[-1]}\n{chunk}"
        else:
            statements.append(chunk)
    return statements


def _split_top_level(text: str, separator: str) -> list[str]:
    """``text`` split at ``separator`` outside brackets and string literals (best effort)."""
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    start = 0
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif depth == 0 and text.startswith(separator, index):
            if separator != "=" or (
                text[index + 1 : index + 2] not in ("=", ">")
                and text[index - 1 : index] not in ("=", "!", "<", ">")
            ):
                parts.append(text[start:index])
                start = index + len(separator)
        index += 1
    parts.append(text[start:])
    return parts


def _bound_names(statement: str) -> set[str]:
    """Every name a top-level statement binds: each declarator (destructuring included, read
    generously), a function or class name, or an assignment target. Empty when none is read."""
    head = _DECLARATION_HEAD.match(statement)
    if head:
        names: set[str] = set()
        for declarator in _split_top_level(statement[head.end() :], ","):
            target = _split_top_level(declarator, "=")[0]
            names.update(_IDENTIFIER.findall(target))
        return names
    named = _NAMED_DECLARATION.match(statement)
    if named:
        return {named.group("name")}
    assigned = _ASSIGNMENT_TARGET.match(statement)
    return {assigned.group("name")} if assigned else set()


def _base_disabling_reference(base_chunks: Sequence[str], changed: str) -> str | None:
    """A name bound by unchanged base code to a disabling option that ``changed`` uses, or None.

    MP2-FIX (auditor finding F1 on #1718): ``const off = () => ({ skip: "NOT_RUN" })`` on the
    base and ``test("AUDIT-1", off(), ...)`` in the PR's changed code disables the audit test,
    though the changed chunk carries no ``skip`` token. Base chunks are rejoined into statements
    where one continues onto the next line (F2 on #1732). A statement that carries a disabling
    form taints every name it binds (each declarator, destructuring included), and a statement
    that refers to a tainted name taints the names it binds, to a fixpoint. A changed chunk that
    refers to a tainted name is refused. A test-call witness (a foreign ``todo`` test or a loop
    of them) taints nothing. Any other base statement that carries a disabling form but binds no
    readable name returns ``_UNREADABLE_BASE_DISABLING``: the caller scans the whole file.
    """
    bindings: list[tuple[set[str], str]] = []
    for statement in _join_continuations(base_chunks):
        names = _bound_names(statement)
        if names:
            bindings.append((names, statement))
        elif _NODE_DISABLING_SCOPED.search(statement) and not _WITNESS_STATEMENT.match(statement):
            return _UNREADABLE_BASE_DISABLING
    tainted: set[str] = set()
    grew = True
    while grew:
        grew = False
        for names, statement in bindings:
            if names <= tainted:
                continue
            if _NODE_DISABLING_SCOPED.search(statement) or any(
                _refers_to(statement, other) for other in tainted - names
            ):
                tainted |= names
                grew = True
    for name in sorted(tainted):
        if _refers_to(changed, name):
            return name
    return None


def _refers_to(text: str, name: str) -> bool:
    """True when ``text`` uses identifier ``name`` (not a property, not a longer name).

    A spread (``...name``, F3 on #1732) is a use: only a single ``.`` marks a property.
    """
    pattern = rf"(?:(?<=\.\.\.)|(?<![\w$.])){re.escape(name)}(?![\w$])"
    return re.search(pattern, text) is not None


def audit_test_findings(
    repo: str,
    head_sha: str,
    tests: Sequence[audit_verdict.AuditTest],
    tree: TreeClient,
    base_sha: str | None = None,
) -> list[Finding]:
    """Why the named audit tests do not hold at ``head_sha`` (empty when every one holds).

    ``base_sha`` is the PR's merge base. With it, a node test file's disabled check covers only the
    code the PR adds or changes (``_node_disabled``); without it, the whole file (fail closed).
    """
    try:
        repo_mk = tree.file_bytes(repo, head_sha, REPO_MK)
        workflow = tree.file_bytes(repo, head_sha, GOVERNANCE_SELF_CHECK)
        source, config = pytest_config(repo, head_sha, tree)
    except (ConfigUnevaluated, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return [Finding(AUDIT_TEST_UNREADABLE, f"pytest configuration at {head_sha}: {exc}")]
    except Exception as exc:  # noqa: BLE001 - unreadable is never a pass
        return [Finding(AUDIT_TEST_UNREADABLE, f"collector files at {head_sha}: {exc}")]
    norecurse = [str(item) for item in config.get("norecursedirs", [])]
    repo_mk_text = (repo_mk or b"").decode("utf-8", "replace")
    collected = fast_paths(repo_mk_text) + self_check_paths(
        workflow.decode("utf-8", "replace") if workflow else None
    )
    # Files the repo-test-fast recipe runs by name with node --test: exact files, not pytest roots.
    node_collected = frozenset(recipe_test_paths(repo_mk_text))
    findings: list[Finding] = []
    for test in tests:
        path = test.path
        try:
            data = tree.file_bytes(repo, head_sha, path)
        except Exception as exc:  # noqa: BLE001
            findings.append(Finding(AUDIT_TEST_UNREADABLE, f"{path} at {head_sha}: {exc}"))
            continue
        if data is None:
            findings.append(Finding(AUDIT_TEST_MISSING, f"{path} is not in the tree at {head_sha}"))
            continue
        digest = hashlib.sha256(data).hexdigest()
        if digest != test.sha256:
            findings.append(
                Finding(
                    AUDIT_TEST_CHANGED,
                    f"{path} is sha256 {digest} at {head_sha}; the verdict names {test.sha256}",
                )
            )
            continue
        if path in node_collected:
            why = _node_disabled(repo, path, data, tree, base_sha)
            if why is not None:
                findings.append(Finding(AUDIT_TEST_DISABLED, f"{path} at {head_sha}: {why}"))
            continue
        try:
            options = _addopts_disables(path, source, config)
        except ValueError as exc:
            findings.append(
                Finding(AUDIT_TEST_UNREADABLE, f"{source} addopts at {head_sha}: {exc}")
            )
            continue
        parts = path.split("/")
        name_ok = any(fnmatch.fnmatch(parts[-1], pattern) for pattern in TEST_FILE_PATTERNS)
        recursed = not any(
            fnmatch.fnmatch(part, pattern) for part in parts[:-1] for pattern in norecurse
        )
        if not (name_ok and recursed and any(_under(path, target) for target in collected)):
            findings.append(
                Finding(
                    AUDIT_TEST_UNCOLLECTED,
                    f"{path} is collected by no required check at {head_sha} "
                    "(REPO_TEST_FAST_PATHS or a literal node --test line of the "
                    f"{REPO_TEST_FAST_TARGET} recipe in Repo.mk, governance-self-check)",
                )
            )
            continue
        why = options
        marker = _DISABLING_MARKERS.search(data.decode("utf-8", "replace"))
        if why is None and marker:
            why = f"{path} carries {marker.group(0).strip()!r}"
        for depth in range(len(parts)):
            if why is not None:
                break
            directory = "/".join(parts[:depth])
            conftest = f"{directory}/conftest.py" if directory else "conftest.py"
            try:
                conftest_source = tree.file_bytes(repo, head_sha, conftest)
            except Exception as exc:  # noqa: BLE001
                why = f"{conftest} unreadable: {exc}"
                break
            if conftest_source is not None:
                why = _conftest_disables(
                    path, directory, conftest_source.decode("utf-8", "replace")
                )
        if why is not None:
            findings.append(Finding(AUDIT_TEST_DISABLED, f"{path} at {head_sha}: {why}"))
    return findings


def _tree_for(verdict_client: Any, tree: TreeClient | None) -> TreeClient:
    """The tree client: the one given, else ``verdict_client`` when it can read files, else REST."""
    if tree is not None:
        return tree
    if callable(getattr(verdict_client, "file_bytes", None)):
        return verdict_client  # type: ignore[no-any-return]
    return GhRestTree()


def _supersede_finding(
    repo: str,
    pr: int,
    record: audit_verdict.VerdictRecord,
    client: audit_verdict.VerdictClient,
    verifier: Callable[..., str | None] | None = None,
) -> Finding | None:
    """NOT READY when any verdict at the head supersedes a FAIL (CTO ruling CA-D17, M-A4-4/5).

    Until lane A3's verified auditor identity lands, the ``Auditor:`` line and the ``Grant:``
    decision id are self-declared, so a supersede may not clear a FAIL. Every verdict at
    ``record``'s head is examined, not only the latest one: a later plain PASS must not launder a
    FAIL that an earlier granted PASS superseded. A superseded verdict that cannot be read back,
    or comments that cannot be read, count as a FAIL superseded: unknown is never a pass.

    With ``verifier`` (SUPERSEDE-VERIFY, ``supersede_verify.SupersedeVerifier``) a supersede of
    a FAIL clears only when the verifier verifies it: the same registered auditor, the live
    head, posted after the FAIL, and a grant matching a recorded decision. Without one, or on
    any reason it returns, the supersede keeps refusing.
    """
    try:
        comments = list(client.issue_comments(repo, pr))
    except Exception as exc:  # noqa: BLE001 - unreadable is never a pass
        return Finding(
            SUPERSEDE_IDENTITY_UNVERIFIED,
            f"cannot read {repo}#{pr}'s verdicts to rule out a supersede of a FAIL: {exc}",
        )
    by_id: dict[int, audit_verdict.VerdictRecord] = {}
    for comment in comments:
        if not audit_verdict.is_verdict_comment(comment):
            continue
        parsed = audit_verdict.parse_comment(comment)
        if isinstance(parsed, audit_verdict.VerdictRecord):
            by_id[parsed.comment_id] = parsed
    by_id.setdefault(record.comment_id, record)
    at_head = [
        r
        for r in by_id.values()
        if r.repo.lower() == repo.lower() and r.pr == pr and r.head_sha == record.head_sha
    ]
    cleared = []
    for verdict in sorted(at_head, key=lambda r: (r.issued_at, r.comment_id)):
        if verdict.supersedes is None:
            continue
        target = by_id.get(verdict.supersedes)
        if target is not None and target.passed:
            continue
        grant = verdict.grant.decision if verdict.grant else "?"
        described = (
            f"comment {verdict.comment_id} supersedes "
            f"{'FAIL' if target else 'unreadable'} comment {verdict.supersedes} "
            f"under grant {grant}"
        )
        if target is None or verifier is None:
            cleared.append(described)
            continue
        try:
            why = verifier(repo, pr, record.head_sha, verdict, target)
        except Exception as exc:  # noqa: BLE001 - a verifier fault verifies nothing
            why = f"the verifier failed ({exc})"
        if why is not None:
            cleared.append(f"{described} ({why})")
    if not cleared:
        return None
    return Finding(
        SUPERSEDE_IDENTITY_UNVERIFIED,
        "; ".join(cleared)
        + ": a supersede clears a FAIL only when the same registered auditor (lane A3), the "
        "live head, a later posting and a grant matching a recorded decision are verified",
    )


def _live_checks(
    repo: str, pr: int, head_sha: str, checks: ChecksClient
) -> tuple[tuple[int, int] | None, list[Finding]]:
    try:
        contexts = list(dict.fromkeys(str(c) for c in checks.required_contexts(repo, pr)))
        states = dict(checks.context_states(repo, head_sha))
    except Exception as exc:  # noqa: BLE001 - any read failure is unreadable, never a pass
        return None, [Finding(LIVE_CHECKS_UNREADABLE, f"required checks at {head_sha}: {exc}")]
    failing = [
        f"{context}: {states.get(context, 'absent')}"
        for context in contexts
        if states.get(context) not in PASSING
    ]
    passed = len(contexts) - len(failing)
    findings: list[Finding] = []
    if not contexts:
        findings.append(
            Finding(
                REQUIRED_CI_NONE_DECLARED,
                f"required CI: none declared (stack base): {repo}#{pr}'s base declares no "
                "required checks at "
                f"{head_sha}; required CI is judged once the PR targets the default branch",
            )
        )
    elif failing:
        findings.append(
            Finding(
                LIVE_CHECKS_NOT_GREEN,
                f"{passed}/{len(contexts)} required checks pass at {head_sha}; "
                + "; ".join(failing),
            )
        )
    return (passed, len(contexts)), findings


def _earlier_heads(
    repo: str, pr: int, head_sha: str, client: audit_verdict.VerdictClient
) -> list[audit_verdict.VerdictRecord]:
    # nosemgrep: l9.baseline.python.broad-except -- VERDICT_MISSING stands
    try:
        comments: Iterable[Mapping[str, Any]] = list(client.issue_comments(repo, pr))
    except Exception:  # noqa: BLE001 - the VERDICT_MISSING finding already stands
        return []
    found = []
    for comment in comments:
        if not audit_verdict.is_verdict_comment(comment):
            continue
        parsed = audit_verdict.parse_comment(comment)
        if isinstance(parsed, audit_verdict.Refusal):
            continue
        if parsed.repo.lower() == repo.lower() and parsed.pr == pr and parsed.head_sha != head_sha:
            found.append(parsed)
    return found


def _verdict_findings(refusal: audit_verdict.Refusal, earlier: list[Any], head: str) -> Finding:
    if refusal.reason == audit_verdict.VERDICT_MISSING and earlier:
        latest = earlier[-1]
        return Finding(
            VERDICT_EARLIER_HEAD,
            f"the {latest.verdict} verdict (comment {latest.comment_id}) is at "
            f"{latest.head_sha}, not the live head {head}: re-post the PASS at the live head",
        )
    if refusal.reason == audit_verdict.VERDICT_MISSING:
        return Finding(VERDICT_MISSING, refusal.detail)
    if refusal.reason == audit_verdict.HEAD_NOT_LIVE:
        return Finding(VERDICT_NOT_AT_LIVE_HEAD, refusal.detail)
    if refusal.reason == audit_verdict.REQUIRED_CI_NONE_DECLARED:
        return Finding(REQUIRED_CI_NONE_DECLARED, refusal.detail)
    if refusal.reason in _REQUIRED_CI_REASONS:
        return Finding(REQUIRED_CI_LINE, f"{refusal.reason}: {refusal.detail}")
    if refusal.reason in _SKILL_EVIDENCE_FINDINGS:
        return Finding(
            _SKILL_EVIDENCE_FINDINGS[refusal.reason], f"{refusal.reason}: {refusal.detail}"
        )
    return Finding(VERIFY_REFUSED, f"{refusal.reason}: {refusal.detail}")


def _criteria(record: audit_verdict.VerdictRecord) -> dict[str, str]:
    """path -> sha256 of every executable failing criterion a FAIL names."""
    named = {t.path: t.sha256 for t in record.audit_tests or () if t.expect == "fail"}
    for closure in record.closures:
        named.update(dict(closure.witness_tests))
    return named


def criterion_findings(
    repo: str,
    pr: int,
    record: audit_verdict.VerdictRecord,
    client: audit_verdict.VerdictClient,
) -> list[Finding]:
    """Why ``record`` (a PASS) does not keep every criterion an earlier FAIL established.

    Every executable failing criterion a FAIL on this PR named, at any head, must appear in the
    PASS's ``Audit tests:`` block (else ``CRITERION_DROPPED``), and with the bytes the latest FAIL
    naming it witnessed (else ``CRITERION_CHANGED``): a criterion is refreshed by a new FAIL that
    shows it still fails, never silently (AUD:332, AUD:404). ``audit_test_findings`` then proves
    each named test present, unchanged, collected and enabled at the live head.
    """
    try:
        comments = list(client.issue_comments(repo, pr))
    except Exception as exc:  # noqa: BLE001 - unreadable is never a pass
        return [Finding(CRITERIA_UNREADABLE, f"cannot read {repo}#{pr}'s verdicts: {exc}")]
    witnessed: dict[str, tuple[str, int]] = {}
    fails = []
    for comment in comments:
        if not audit_verdict.is_verdict_comment(comment):
            continue
        parsed = audit_verdict.parse_comment(comment)
        if (
            isinstance(parsed, audit_verdict.VerdictRecord)
            and not parsed.passed
            and parsed.repo.lower() == repo.lower()
            and parsed.pr == pr
        ):
            fails.append(parsed)
    for fail in sorted(fails, key=lambda r: (r.issued_at, r.comment_id)):
        for path, sha in _criteria(fail).items():
            witnessed[path] = (sha, fail.comment_id)
    kept = {t.path: t.sha256 for t in record.audit_tests or ()}
    findings: list[Finding] = []
    for path, (sha, comment_id) in sorted(witnessed.items()):
        if path not in kept:
            findings.append(
                Finding(
                    CRITERION_DROPPED,
                    f"{path} (FAIL comment {comment_id}) is not in the PASS's Audit tests; a "
                    "criterion an earlier FAIL established may not be dropped",
                )
            )
        elif kept[path] != sha:
            findings.append(
                Finding(
                    CRITERION_CHANGED,
                    f"the PASS names {path} sha256 {kept[path]}; FAIL comment {comment_id} "
                    f"witnessed sha256 {sha}; post a FAIL showing the changed criterion fails",
                )
            )
    return findings


def evaluate(
    repo: str,
    pr: int,
    head_sha: str,
    *,
    verdict_client: audit_verdict.VerdictClient,
    checks_client: ChecksClient,
    merge_facts: MergeFacts | None = None,
    tree_client: TreeClient | None = None,
    supersede_verifier: Callable[..., str | None] | None = None,
) -> Precondition:
    """Evaluate both halves of the precondition for ``repo#pr`` at its live head ``head_sha``.

    With ``merge_facts``, a head with no verdict of its own that only merges the base into an
    audited head carries that PASS (``pure_merge_carry``); the live checks still decide. Audit tests
    the PASS names are re-read at the live head (``audit_test_findings``) through ``tree_client``,
    else the verdict client when it can read files, else GitHub REST. A supersede of a FAIL is
    judged by ``supersede_verifier``, else the active one (``supersede_verify.ACTIVE``, set by the
    ``cto_campaign.py`` CLI), else it refuses.

    Skill evidence (lane AUD-SUCC-VERDICT, AUD:390-406; amended by lane CIR-L10, operator CIR-D1 A,
    which supersedes the CTO REMEDIATE 1920 requirement): the bundle is evidence when provided,
    never a universal hard dependency. A PASS citing no bundle rests on the auditor's judgment
    (``audit_verdict.evidence_class``, never labelled verified). A cited bundle is re-verified by
    ``audit_verdict.verify``; one that does not verify, holds Unknown work, concludes FINDINGS or
    audits another subject is a finding. Every PASS must keep each criterion an earlier FAIL
    established (``criterion_findings``).
    """
    live, findings = _live_checks(repo, pr, head_sha, checks_client)
    result: audit_verdict.VerdictRecord | audit_verdict.Refusal = audit_verdict.verify(
        repo, pr, head_sha, verdict_client, evidence_reader=tree_client
    )
    comment: int | None = None
    carried: str | None = None
    evidence: str | None = None
    pending: tuple[str, ...] | None = None
    if (
        merge_facts is not None
        and isinstance(result, audit_verdict.Refusal)
        and result.reason == audit_verdict.VERDICT_MISSING
    ):
        record, why = pure_merge_carry(
            repo,
            pr,
            head_sha,
            verdict_client=verdict_client,
            merge_facts=merge_facts,
            evidence_reader=tree_client,
        )
        if record is not None:
            result, carried = record, why
    if isinstance(result, audit_verdict.Refusal):
        earlier = (
            _earlier_heads(repo, pr, head_sha, verdict_client)
            if result.reason == audit_verdict.VERDICT_MISSING
            else []
        )
        findings.insert(0, _verdict_findings(result, earlier, head_sha))
    else:
        comment = result.comment_id
        evidence = audit_verdict.evidence_class(result)
        pending = tuple(audit_verdict.pending_bindings(result))
        verifier = (
            supersede_verifier if supersede_verifier is not None else supersede_verify.ACTIVE.get()
        )
        superseded = _supersede_finding(repo, pr, result, verdict_client, verifier)
        if superseded is not None:
            findings.insert(0, superseded)
        findings[:0] = criterion_findings(repo, pr, result, verdict_client)
        # CIR-L10 (operator CIR-D1 A): a PASS citing no bundle is not refused here. Every record
        # reaching this point, a carried PASS included, came through audit_verdict.verify, which
        # re-verifies any bundle the verdict cites.
        if result.audit_tests:
            findings[:0] = audit_test_findings(
                repo,
                head_sha,
                result.audit_tests,
                _tree_for(verdict_client, tree_client),
                base_sha=_merge_base(repo, pr, head_sha, merge_facts),
            )
        stated = result.required_ci
        if stated is not None and live is not None and (stated.passed, stated.total) != live:
            findings.insert(
                0,
                Finding(
                    REQUIRED_CI_LINE,
                    f"the verdict states required CI {stated.passed}/{stated.total} at "
                    f"{stated.sha}; the tool reads {live[0]}/{live[1]} at {head_sha}",
                ),
            )
    return Precondition(
        repo=repo,
        pr=pr,
        head_sha=head_sha,
        findings=tuple(findings),
        verdict_comment=comment,
        live_passed=None if live is None else live[0],
        live_total=None if live is None else live[1],
        carried_from=carried,
        audit_evidence=evidence,
        pending_bindings=pending,
    )


def report_lines(precondition: Precondition, mode: str, note: str | None = None) -> list[str]:
    """Human lines for a report or enforce evaluation (printed to stderr by the caller)."""
    target = f"{precondition.repo}#{precondition.pr}@{precondition.head_sha}"
    lines = [f"MERGE-PRECONDITION ({mode}): {note}"] if note else []
    if precondition.met:
        lines.append(
            f"MERGE-PRECONDITION ({mode}): {target} met (verdict comment "
            f"{precondition.verdict_comment}, required checks "
            f"{precondition.live_passed}/{precondition.live_total})"
            + (f"; {precondition.carried_from}" if precondition.carried_from else "")
        )
        return lines
    verb = "would refuse" if mode == "report" else "refuses"
    for finding in precondition.findings:
        lines.append(
            f"MERGE-PRECONDITION ({mode}): {verb} {target}: {finding.code}: {finding.detail}"
        )
    if mode == "report":
        lines.append(f"MERGE-PRECONDITION (report): {target} merges as before (report mode)")
    return lines


__all__ = [
    "MODES",
    "POLICY_FILE",
    "POLICY_FILE_ENV",
    "SCHEMA",
    "ChecksClient",
    "Finding",
    "GhMergeFacts",
    "GhRestTree",
    "PYTEST_CONFIG_FILES",
    "pytest_config",
    "TreeClient",
    "audit_test_findings",
    "criterion_findings",
    "fast_paths",
    "recipe_test_paths",
    "self_check_paths",
    "MergeFacts",
    "PolicyUnreadable",
    "Precondition",
    "evaluate",
    "load_policy",
    "base_merge_chain_carry",
    "pure_merge_carry",
    "mode_for",
    "policy_file",
    "report_lines",
]

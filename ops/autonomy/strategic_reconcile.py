#!/usr/bin/env python3
"""Evidence-driven Plan reconciliation: verified outcomes in, nothing authoritative out (FP-1 S6).

FP-1 outcome 6 (MC-A330, MC-A359). Evidence flows upward; authority does not
(founder-promotion 07:87). The reconciliation record is the
``l9.strategic-planning-episode/v1`` of ``strategic_planning_episode_schema``, projected into
``generated/governance/strategic_planning_context``: non-authoritative, ``authority_effect:
none``, and a ``propose_revision`` outcome still needs a separate revision candidate
(``strategic_plan.py candidate``), which never self-admits.

``trigger`` turns one merged pull request, as returned by
``GET /repos/{owner}/{repo}/pulls/{number}``, into a ``trigger_sources`` item. It refuses a PR
that is not merged or lacks a full merge or head SHA. The item's ``digest`` is the sha256 of the
exact ``evidence`` record printed beside it (sorted keys, compact separators), so anyone can
reproduce it from those bytes.

``episode`` assembles a planning episode. Today it always refuses, naming every missing input,
and writes nothing:

- ``PLAN_REVISION_ABSENT``: an episode is bound to an existing Plan revision (plan_ref,
  revision, graph digest, authority, intents, objectives). The first revision is
  Founder-reserved; its slot stays empty (MC-A359 (b)).
- ``META_VIEW_SOURCE_UNDECLARED``: ``current_meta_view`` is required and no source for it is
  declared in the bound projection.
- ``EPISODE_DIGEST_RULE_UNDECLARED``: ``episode_digest`` is required and the projection does
  not declare which content it binds; this module will not invent that rule (L9-UNKNOWN-001).

Usage: strategic_reconcile.py trigger --repo OWNER/NAME --evidence PR.json
       strategic_reconcile.py episode --trigger TRIGGER.json [--revision REVISION.json]
Exit codes: 0 trigger recorded, 1 refused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

SHA = re.compile(r"^[0-9a-f]{40}$")
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class Refused(Exception):
    """A reconciliation input cannot be accepted; the message names why."""


def _canonical(record: dict[str, Any]) -> bytes:
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")


def trigger_source(pull: Any, repo: str) -> dict[str, Any]:
    """One ``trigger_sources`` item for a merged PR, plus the evidence record it digests."""
    if not REPO_NAME.match(repo or ""):
        raise Refused(f"REPO_INVALID: {repo!r}")
    if not isinstance(pull, dict):
        raise Refused("EVIDENCE_NOT_AN_OBJECT")
    if pull.get("merged") is not True:
        raise Refused("NOT_MERGED: only a merged outcome is verified evidence")
    number = pull.get("number")
    merge_sha = pull.get("merge_commit_sha")
    head_sha = (pull.get("head") or {}).get("sha") if isinstance(pull.get("head"), dict) else None
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise Refused("PR_NUMBER_INVALID")
    if not (isinstance(merge_sha, str) and SHA.match(merge_sha)):
        raise Refused("MERGE_SHA_INVALID")
    if not (isinstance(head_sha, str) and SHA.match(head_sha)):
        raise Refused("HEAD_SHA_INVALID")
    evidence = {
        "repository": repo,
        "pull_request": number,
        "merged": True,
        "merged_at": pull.get("merged_at"),
        "head_sha": head_sha,
        "merge_commit_sha": merge_sha,
        "base_ref": (pull.get("base") or {}).get("ref")
        if isinstance(pull.get("base"), dict)
        else None,
    }
    return {
        "trigger_source": {
            "ref": f"pr:{repo}#{number}@{head_sha}",
            "change_ref": f"commit:{repo}@{merge_sha}",
            "digest": "sha256:" + hashlib.sha256(_canonical(evidence)).hexdigest(),
        },
        "evidence": evidence,
        "claim": (
            "The pull request was reported merged with these SHAs by the source it was read "
            "from. This is evidence for a planning episode; it changes no Plan and grants no "
            "authority."
        ),
    }


def trigger_is_valid(candidate: Any) -> bool:
    """True only for a ``trigger`` output whose refs and digest reproduce from its evidence.

    A file is counted as an accepted trigger source only when it has the shape ``trigger``
    prints (``trigger_source.{ref,change_ref,digest}`` and ``evidence``), its evidence is a
    merged PR with full SHAs, and the digest, ref and change_ref recompute from that evidence.
    Anything else is not evidence and is not counted (L9-UNKNOWN-001).
    """
    if not isinstance(candidate, dict):
        return False
    source = candidate.get("trigger_source")
    evidence = candidate.get("evidence")
    if not isinstance(source, dict) or not isinstance(evidence, dict):
        return False
    repo = evidence.get("repository")
    number = evidence.get("pull_request")
    head_sha = evidence.get("head_sha")
    merge_sha = evidence.get("merge_commit_sha")
    if not (isinstance(repo, str) and REPO_NAME.match(repo)):
        return False
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        return False
    if evidence.get("merged") is not True:
        return False
    if not (isinstance(head_sha, str) and SHA.match(head_sha)):
        return False
    if not (isinstance(merge_sha, str) and SHA.match(merge_sha)):
        return False
    return (
        source.get("ref") == f"pr:{repo}#{number}@{head_sha}"
        and source.get("change_ref") == f"commit:{repo}@{merge_sha}"
        and source.get("digest") == "sha256:" + hashlib.sha256(_canonical(evidence)).hexdigest()
    )


def episode_refusal(revision: Any, triggers: list[Any]) -> dict[str, Any]:
    """Every reason an episode cannot be assembled from the given inputs. Never empty today.

    Only inputs that pass ``trigger_is_valid`` are counted as accepted trigger sources.
    """
    accepted = [item for item in triggers if trigger_is_valid(item)]
    reasons: list[str] = []
    if not accepted:
        reasons.append("NO_TRIGGER_SOURCES")
    if revision is None:
        reasons.append("PLAN_REVISION_ABSENT")
    reasons.append("META_VIEW_SOURCE_UNDECLARED")
    reasons.append("EPISODE_DIGEST_RULE_UNDECLARED")
    return {
        "schema": "l9.strategic-planning-episode-assembly/v1",
        "status": "REFUSED",
        "reasons": reasons,
        "authority_effect": "none",
        "trigger_sources_accepted": len(accepted),
    }


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strategic_reconcile.py")
    sub = parser.add_subparsers(dest="command", required=True)
    trig = sub.add_parser("trigger", help="one merged PR -> one trigger_sources item")
    trig.add_argument("--repo", required=True)
    trig.add_argument("--evidence", type=Path, required=True)
    epi = sub.add_parser("episode", help="assemble a planning episode (refused today)")
    epi.add_argument("--trigger", type=Path, action="append", default=[])
    epi.add_argument("--revision", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        if args.command == "trigger":
            out = trigger_source(_read(args.evidence), args.repo)
            print(json.dumps({"status": "RECORDED", **out}, indent=2, sort_keys=True))
            return 0
        revision = _read(args.revision) if args.revision is not None else None
        triggers = [_read(path) for path in args.trigger]
    except Refused as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc)}, sort_keys=True))
        return 1
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": f"UNREADABLE: {exc.__class__.__name__}"}))
        return 1
    print(json.dumps(episode_refusal(revision, triggers), indent=2, sort_keys=True))
    return 1


if __name__ == "__main__":
    sys.exit(main())

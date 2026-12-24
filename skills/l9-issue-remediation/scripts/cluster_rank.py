#!/usr/bin/env python3
"""Rank issue clusters after ownership is resolved.

Reads issue_ingest JSON. Emits a queue of clusters with stable ids.
Does not pick a single sticky cluster.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from ownership import apply_verification, classify_ownership  # noqa: E402

SEV_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
NON_CODEBASE = frozenset({"UNKNOWN", "HUMAN", "EXTERNAL", "CI_PIPELINE"})
CODEBASEISH = frozenset({"CODEBASE", "CROSS_REPO"})


def _validated_output(value: str) -> Path:
    base = Path.cwd().resolve()
    resolved = (base / value).resolve()
    if resolved != base and base not in resolved.parents:
        raise SystemExit("BLOCKED: --output must stay within the working directory")
    return resolved


def _parent(ids: dict[str, str], key: str) -> str:
    while ids[key] != key:
        ids[key] = ids[ids[key]]
        key = ids[key]
    return key


def _union(ids: dict[str, str], a: str, b: str) -> None:
    pa, pb = _parent(ids, a), _parent(ids, b)
    if pa != pb:
        ids[pb] = pa


def _member_ownership(row: dict) -> str:
    if row.get("standing") is True:
        return "UNKNOWN"
    raw = str(row.get("ownership") or "").strip().upper()
    if raw:
        return raw
    return classify_ownership(row)


def _is_closed(row: dict) -> bool:
    return str(row.get("state") or "OPEN").upper() == "CLOSED"


def _owning_repo(member: dict) -> str:
    verification = member.get("verification")
    if isinstance(verification, dict) and verification.get("owning_repo"):
        return str(verification.get("owning_repo"))
    if member.get("owning_repo"):
        return str(member.get("owning_repo"))
    return str(member.get("repo") or "")


def _inspected_paths(member: dict) -> set[str]:
    verification = member.get("verification")
    if not isinstance(verification, dict):
        return set()
    return {str(path) for path in (verification.get("inspected_paths") or []) if str(path).strip()}


def _defect_key(member: dict) -> str:
    verification = member.get("verification")
    if isinstance(verification, dict) and verification.get("defect_key"):
        return str(verification.get("defect_key")).strip()
    return str(member.get("defect_key") or "").strip()


def shares_defect(left: dict, right: dict) -> bool:
    """True when two open issues share one owning repository and one defect."""
    owner = _owning_repo(left)
    if not owner or owner != _owning_repo(right):
        return False
    left_key, right_key = _defect_key(left), _defect_key(right)
    if left_key and left_key == right_key:
        return True
    left_paths, right_paths = _inspected_paths(left), _inspected_paths(right)
    return bool(left_paths and right_paths and left_paths & right_paths)


def _owner_repo(members: list[dict], repos: set[str]) -> str:
    open_members = [member for member in members if not _is_closed(member)]
    owners = [_owning_repo(member) for member in (open_members or members)]
    unique = {owner for owner in owners if owner}
    if len(unique) == 1:
        return next(iter(unique))
    if owners and owners[0]:
        return owners[0]
    for member in open_members or members:
        repo = str(member.get("repo") or "")
        if repo:
            return repo
    return sorted(repos)[0] if repos else ""


def _has_disproof(row: dict) -> bool:
    evidence = row.get("disproof_evidence")
    if evidence is True:
        return True
    if isinstance(evidence, str) and evidence.strip():
        return True
    if isinstance(evidence, dict) and evidence:
        return True
    return False


def stable_cluster_id(issue_ids: list[str]) -> str:
    members = sorted(str(item) for item in issue_ids)
    digest = hashlib.sha256("|".join(members).encode("utf-8")).hexdigest()[:12]
    return f"cluster-{digest}"


def _held(member: dict) -> bool:
    units = member.get("finding_units")
    if isinstance(units, list) and units:
        return all(_held(unit) for unit in units if isinstance(unit, dict))
    if member.get("architecture_hold") is True or member.get("architecture_reason"):
        return True
    holds = member.get("contract_holds")
    return bool(holds)


def _cluster_ownership(members: list[dict], repos: set[str]) -> tuple[str, bool]:
    if any(member.get("standing") is True for member in members):
        return "UNKNOWN", False
    if members and all(_held(member) for member in members if not _is_closed(member)):
        ownership = (
            "CODEBASE"
            if any(str(member.get("ownership") or "") == "CODEBASE" for member in members)
            else "UNKNOWN"
        )
        return ownership, False
    open_members = [member for member in members if not _is_closed(member)]
    if not open_members:
        return "UNKNOWN", False
    members = open_members
    ownerships = [_member_ownership(m) for m in members]
    owned = set(ownerships)

    if any(item in NON_CODEBASE or item == "" for item in ownerships):
        if "CI_PIPELINE" in owned:
            return "CI_PIPELINE", False
        if "HUMAN" in owned:
            return "HUMAN", False
        if "EXTERNAL" in owned:
            return "EXTERNAL", False
        return "UNKNOWN", False

    if "FALSE_POSITIVE" in owned:
        if owned <= {"FALSE_POSITIVE"} and all(_has_disproof(m) for m in members):
            return "FALSE_POSITIVE", True
        return "FALSE_POSITIVE", False

    if len(repos) > 1 or "CROSS_REPO" in owned:
        codebase_cause = all(item in CODEBASEISH for item in ownerships)
        return "CROSS_REPO", codebase_cause

    if owned <= {"CODEBASE"}:
        return "CODEBASE", True
    return "UNKNOWN", False


def cluster_issues(issues: list[dict]) -> list[dict]:
    """Group by explicit links; rank critical/credential, then shared cause."""
    by_id: dict[str, dict] = {}
    closed_rows: dict[str, dict] = {}
    for row in issues:
        issue_id = str(row.get("id") or "")
        if not issue_id:
            continue
        verification = row.get("verification")
        # A row already split into finding units carries unit-level holds; re-deriving
        # issue-wide holds here would let one held unit hold its patchable siblings.
        if isinstance(verification, dict) and verification and not row.get("finding_units"):
            apply_verification(row, verification)
        if _is_closed(row) or row.get("open_mutation") is False:
            closed_rows[issue_id] = row
            continue
        by_id[issue_id] = row

    ids = {key: key for key in by_id}
    for issue_id, row in by_id.items():
        for linked in row.get("linked_issues") or []:
            other = str(linked)
            if other in ids and shares_defect(row, by_id[other]):
                _union(ids, issue_id, other)

    groups: dict[str, list[dict]] = {}
    for issue_id, row in by_id.items():
        groups.setdefault(_parent(ids, issue_id), []).append(row)

    clusters: list[dict] = []
    for members in groups.values():
        repos = {str(m.get("repo") or "") for m in members if m.get("repo")}
        sevs = [SEV_RANK.get(str(m.get("severity") or "low"), 9) for m in members]
        updated = [str(m.get("updated_at") or "") for m in members]
        ownership, automatable = _cluster_ownership(members, repos)
        issue_ids = [str(m["id"]) for m in members]
        member_ids = set(issue_ids)
        related: list[str] = []
        context: list[str] = []
        for member in members:
            for linked in member.get("linked_issues") or []:
                other = str(linked)
                if other in closed_rows and other not in context:
                    context.append(other)
                elif other and other not in member_ids and other not in related:
                    related.append(other)
        exposure = any(bool(m.get("credential_exposure")) for m in members)
        severity = next((k for k, v in SEV_RANK.items() if v == min(sevs)), "low")
        if exposure and severity != "critical":
            # Ranking still treats credential exposure as critical priority.
            pass
        clusters.append(
            {
                "id": stable_cluster_id(issue_ids),
                "ownership": ownership,
                "severity": severity,
                "credential_exposure": exposure,
                "root_cause": "shared-defect" if len(members) > 1 else "single",
                "owner_repo": _owner_repo(members, repos),
                "member_owners": sorted(
                    {_owning_repo(member) for member in members if _owning_repo(member)}
                ),
                "issues": sorted(issue_ids),
                "related_issues": sorted(related),
                "context_issues": sorted(context),
                "issue_count": len(members),
                "repo_count": len(repos),
                "oldest_updated": min(updated) if updated else "",
                "automatable": automatable,
                "standing": any(member.get("standing") is True for member in members),
                "held": any(_held(member) for member in members),
                "observation_owners": sorted(
                    {
                        str(owner)
                        for member in members
                        for owner in (member.get("observation_owners") or [])
                        if str(owner).strip()
                    }
                ),
            }
        )

    def _rank_class(cluster: dict) -> int:
        if cluster.get("standing"):
            return 3
        if cluster.get("held") or cluster.get("automatable"):
            return 1
        return 2

    def _critical(cluster: dict) -> bool:
        # A standing surface quotes other work, so credential wording there is not
        # its own exposure. The flag stays on the cluster; only its rank changes.
        if cluster.get("standing"):
            return False
        return cluster["severity"] == "critical" or bool(cluster.get("credential_exposure"))

    clusters.sort(
        key=lambda c: (
            0 if _critical(c) else 1,
            _rank_class(c),
            0 if int(c["issue_count"]) > 1 else 1,
            -int(c["repo_count"]),
            SEV_RANK.get(str(c["severity"]), 9),
            str(c["oldest_updated"]),
            str(c["id"]),
        )
    )
    for rank, cluster in enumerate(clusters, start=1):
        cluster["leverage_rank"] = rank
    return clusters


def refresh_changed(previous: list[dict], current_issues: list[dict]) -> list[dict]:
    """Recluster current issues and keep ids stable for unchanged membership."""
    prior_ids = {
        tuple(sorted(str(item) for item in (row.get("issues") or []))): str(row.get("id") or "")
        for row in previous
        if isinstance(row, dict)
    }
    clusters = cluster_issues(current_issues)
    for cluster in clusters:
        key = tuple(sorted(str(item) for item in (cluster.get("issues") or [])))
        prior = prior_ids.get(key)
        if prior:
            cluster["id"] = prior
    return clusters


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--issues", required=True, help="issues.json from issue_ingest.py")
    parser.add_argument(
        "--previous",
        default="",
        help="previous clusters.json; refresh keeps stable ids for unchanged membership",
    )
    parser.add_argument("--output", default="clusters.json")
    parser.add_argument(
        "--automatable-only",
        action="store_true",
        help="omit non-automatable clusters from the mutate queue",
    )
    args = parser.parse_args()
    path = Path(args.issues)
    if not path.is_file():
        raise SystemExit(f"BLOCKED: issues file missing: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    issues = payload.get("issues") if isinstance(payload, dict) else payload
    if not isinstance(issues, list):
        raise SystemExit("BLOCKED: issues payload must be a list or {issues: [...]}")
    previous: list[dict] = []
    if args.previous:
        previous_path = Path(args.previous)
        if not previous_path.is_file():
            raise SystemExit(f"BLOCKED: previous clusters file missing: {previous_path}")
        loaded = json.loads(previous_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            previous = [row for row in (loaded.get("clusters") or []) if isinstance(row, dict)]
        elif isinstance(loaded, list):
            previous = [row for row in loaded if isinstance(row, dict)]
        clusters = refresh_changed(previous, issues)
    else:
        clusters = cluster_issues(issues)
    if args.automatable_only:
        clusters = [c for c in clusters if c.get("automatable")]
        for rank, cluster in enumerate(clusters, start=1):
            cluster["leverage_rank"] = rank
    out = {
        "generated_at": datetime.now(UTC).isoformat(),
        "cluster_count": len(clusters),
        "open_issues": len(issues),
        "clusters": clusters,
    }
    dest = _validated_output(args.output)
    dest.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "cluster_count": len(clusters), "open_issues": len(issues)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

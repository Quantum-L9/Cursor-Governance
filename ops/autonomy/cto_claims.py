#!/usr/bin/env python3
"""Advisory lane-claim registry for parallel CTO campaigns on one repository.

Two CTO campaigns working one repository do not know each other's planned paths
until code exists, and a base-changing landing (a CI baseline, a gate config)
reaches the other campaign only as a red build. This module gives each campaign
a place to declare its lanes and a way to ask who else is on a path. Nothing
more:

  register  upsert one lane of this campaign's claim
  release   mark a lane, or the whole campaign, released
  check     overlaps of the given paths with every other campaign's live lanes
            and every open PR's files (open PRs via ``pr_fleet.inventory``)
  label     add ``campaign:<C>`` and ``cto:<S>`` to a PR
  notice    append a structured notice to this campaign's claim and print the
            ready-to-send ``CTO NOTICE`` texts; sending is the CTO's own act
  records   read this campaign's notices, decisions, verdicts and hold back
  adopt     a successor CTO takes this campaign's claim over from the session its
            campaign.json records as ``adopted_from`` (MODE.yaml handoff)
  reclaim   take an orphaned claim over from a session that no longer exists: needs the
            verbatim not-found evidence for it AND a master or operator adoption record
            (directive id plus digest); both are recorded in the claim's ``reclaims``
  expire    State backend: free the file reservations of dead lanes in one repository.
            ``register`` does the same first, so a dead lane never refuses a live one
  adopt-lanes  a reporting CTO moves named lanes of its master's claim into its own
            existing campaign; the master is the one its role record reports to
  gate-change  compare the base branch's required gates (status checks and required
            workflows) with this workspace's last snapshot; when they grew (a Core
            rollout or a ruleset change), record a ``gate-change`` notice on ``**``

The registry comment is the one remote, durable store a CTO can write and the
master can read, so it also carries the campaign's operator decisions (a mirror
of the decision ledger), audit verdicts and hold state (schema v2, G04b). The
exported writers are ``put_decisions``, ``add_verdict`` and ``set_hold``; the
reader is ``read_records``. ``release`` needs the child's own
``CTO-STATUS: stood-down`` line for every lane it releases, and records it. The one
other release is ``release --superseded-by C2 --reason TEXT``: a claim record superseded by
a renamed campaign ``C2`` of the same CTO session, whose live lanes cover every path of the
released lanes.

Storage: one per-repository GitHub issue labelled ``l9-cto-registry`` and
titled "L9 CTO lane registry", created on first register. Each campaign owns
exactly one comment on it, holding one fenced JSON block of schema
``l9.cto-claims/v2`` (governance/cto-mode/schemas/claims.schema.json); a v1
block still reads and is upgraded on the next write. A CTO
edits only the comment whose ``cto_session`` is its own. The one hand-over is
``adopt``: it moves a claim to the calling session only when that session's own
campaign.json records the handoff (``adopted_from``) and ``--from`` names the
claim's current owner, and it appends the move to the claim's ``transfers``
history. Transport is REST (``gh api``); GraphQL is never used (rules/62).

Advisory, never authority (rule 96 E7/E8/E10; L9-AUTH-001/002): a claim is not
a lock and grants no repository-write permission. Git, the PR gates and the
``pr_fleet`` overlap analysis stay the enforcement. Every JSON output carries
``"grants_permission": false`` and ``"advisory": true``. This tool never sends a
message and never merges.

Undeterminable state is not clean (L9-UNKNOWN-001): when the open-PR inventory
or a registry comment cannot be read, ``check`` reports ``status: unknown`` and
exits 2 rather than reporting no overlap. ``records`` likewise reports
``status: unknown`` with no lists, never empty lists, when it cannot read.

Path grammar: ``**`` crosses ``/``, ``*`` and ``?`` stay within one segment, a
trailing ``/`` means the whole directory. Glob-to-glob overlap is conservative:
it may report a pair that shares no real file, never the reverse.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as _dt
import fnmatch
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import cto_state_backend  # noqa: E402 - sibling module (CTO-STATE-BACKEND)

CLAIMS_SCHEMA = "l9.cto-claims/v2"
CLAIMS_SCHEMA_V1 = "l9.cto-claims/v1"
READABLE_SCHEMAS = frozenset({CLAIMS_SCHEMA_V1, CLAIMS_SCHEMA})
OWNERSHIP_SCHEMA = "l9.cto-ownership/v1"
RESULT_SCHEMA = "l9.cto-claims-result/v1"
REGISTRY_LABEL = "l9-cto-registry"
REGISTRY_TITLE = "L9 CTO lane registry"
STATES = ("planned", "active", "published", "merged", "released")
LIVE_STATES = frozenset({"planned", "active", "published"})
NOTICE_KINDS = ("base-change", "interface-change", "gate-change")
MARKER = "<!-- l9-cto-claims"
LABEL_MAX = 50  # GitHub label name limit
PAGE_SIZE = 100
MAX_PAGES = 20
GH_TIMEOUT_SECONDS = 60

CLAIMS_SCHEMA_PATH = _ROOT / "governance" / "cto-mode" / "schemas" / "claims.schema.json"
DECISIONS_SCHEMA_PATH = _ROOT / "governance" / "cto-mode" / "schemas" / "decisions.schema.json"
NO_HOLD: dict[str, Any] = {"held": False, "since": None, "released_by": None}
#: The line a child writes when the CTO closes the campaign (MODE.yaml child prompt).
STOOD_DOWN = re.compile(r"^\s*CTO-STATUS:\s*stood-down\b")
#: AUDIT_AGENT.md "The verdict record" (G20): the line the auditor posts.
VERDICT_LINE = re.compile(
    r"^l9-audit-verdict (?P<repo>[^/\s]+/[^/\s]+)#(?P<pr>[1-9][0-9]*)@(?P<head>[0-9a-f]{40}) "
    r"(?P<verdict>PASS|FAIL) bundle=(?P<bundle>[0-9a-f]{64}) auditor=(?P<auditor>\S+)$"
)
OWNERSHIP_PATH = _ROOT / "governance" / "cto-mode" / "ownership.yaml"
CAMPAIGN_SCHEMA_PATH = _ROOT / "governance" / "cto-mode" / "schemas" / "campaign.schema.json"
#: cto_campaign.py's local state file, relative to its workspace.
CAMPAIGN_REL = Path(".l9") / "cto-mode" / "campaign.json"
#: cto_campaign.py's local decision ledger, relative to its workspace.
DECISIONS_REL = Path(".l9") / "cto-mode" / "decisions.json"
#: How ``cto_campaign.py repo remove|add|home`` marks its entries in that ledger: the id (after the
#: campaign's decision prefix, before a number) and the key of the one option, whose text is
#: the repository.
REPO_CHANGE_ID = "repo-change-"
REPO_CHANGE_KEYS = {"remove": "repo-removed", "add": "repo-added", "home": "repo-home"}
#: The commands below that write nothing to the repository they name.
READING_COMMANDS = frozenset({"records", "check", "expire", "renew"})

_FENCE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)


class ClaimsError(RuntimeError):
    """A registry operation that must not proceed. Nothing was written."""


# ---------------------------------------------------------------------------
# session identity (CTO-CAMPAIGN-LEDGER)
# ---------------------------------------------------------------------------


def canonical_session(session: str) -> str:
    """The one identity registry ownership compares: the cross-session form ``session_<x>``.

    A cloud session is spelled three ways: ``session_<x>`` (what get_session, send_message
    and every other cross-session tool name it), ``cse_<x>`` (its own
    CLAUDE_CODE_REMOTE_SESSION_ID) and its host-local session id. ``cse_<x>`` maps to
    ``session_<x>`` by construction. A local id maps only when it is this process's own
    (``session_role.current_session_id``) and this host exposes its remote id
    (``session_role.remote_session_id``); another session's local id is never guessed and
    stays as it is (L9-UNKNOWN-001). Anything else is returned stripped and unchanged.
    """
    raw = (session or "").strip()
    if raw.startswith("session_"):
        return raw
    if raw.startswith("cse_") and len(raw) > len("cse_"):
        return "session_" + raw[len("cse_") :]
    if raw:
        import session_role  # noqa: PLC0415 - sibling module

        remote = session_role.remote_session_id()
        if remote and raw in _local_ids(session_role):
            return remote
    return raw


def _local_ids(session_role: Any) -> set[str]:
    """Every local id this process answers to (the hook payload id and its env spellings)."""
    import os  # noqa: PLC0415 - only the identity check reads the environment

    ids = {session_role.current_session_id()}
    for name in session_role.SESSION_ENVS:
        value = os.environ.get(name, "").strip()
        if value and value != "default":
            ids.add(value)
    ids.discard("")
    return ids


def same_session(left: str, right: str) -> bool:
    """True when both spellings name one session (compared in the cross-session form)."""
    a, b = canonical_session(left), canonical_session(right)
    return bool(a) and a == b


# ---------------------------------------------------------------------------
# REST transport
# ---------------------------------------------------------------------------


class Rest(Protocol):
    def get(self, path: str) -> Any: ...

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any: ...


class GhRest:
    """``gh api`` REST. Raises ClaimsError with a short detail.

    ``deadline`` (a ``time.monotonic()`` instant, optional) bounds every call: each one gets
    only the time left before it, and a call that would start after it raises. A caller with
    a budget (the swarm role gate, #1667) sets it; every other caller keeps
    GH_TIMEOUT_SECONDS per call."""

    deadline: float | None = None

    def _timeout(self) -> float:
        if self.deadline is None:
            return GH_TIMEOUT_SECONDS
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise ClaimsError("gh api: the caller's deadline has passed")
        return min(GH_TIMEOUT_SECONDS, left)

    def _run(self, args: list[str], stdin: str | None = None) -> Any:
        if not shutil.which("gh"):
            raise ClaimsError("gh not on PATH")
        try:
            proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
                ["gh", "api", *args],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=self._timeout(),
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ClaimsError(f"gh api failed: {exc}") from exc
        if proc.returncode != 0:
            lines = (proc.stderr or "gh api returned non-zero").strip().splitlines()
            raise ClaimsError(f"gh api {args[-1]}: {(lines[-1] if lines else '')[:200]}")
        try:
            return json.loads(proc.stdout or "null")
        except json.JSONDecodeError as exc:
            raise ClaimsError(f"gh api emitted non-JSON: {exc}") from exc

    def get(self, path: str) -> Any:
        return self._run(["-X", "GET", path])

    def send(self, method: str, path: str, body: dict[str, Any]) -> Any:
        return self._run(["-X", method, path, "--input", "-"], stdin=json.dumps(body))


def _pages(rest: Rest, path: str) -> list[Any]:
    out: list[Any] = []
    for page in range(1, MAX_PAGES + 1):
        sep = "&" if "?" in path else "?"
        body = rest.get(f"{path}{sep}per_page={PAGE_SIZE}&page={page}")
        if not isinstance(body, list):
            raise ClaimsError(f"{path} returned a non-list payload")
        out.extend(body)
        if len(body) < PAGE_SIZE:
            return out
    raise ClaimsError(f"{path}: more than {MAX_PAGES} pages; refusing a partial set")


# ---------------------------------------------------------------------------
# path grammar
# ---------------------------------------------------------------------------

_WILD = re.compile(r"[*?\[]")


def _normalize_glob(glob: str) -> str:
    glob = glob.strip().removeprefix("./")
    if glob.endswith("/"):
        glob += "**"
    return glob


def _glob_regex(glob: str) -> re.Pattern[str]:
    out = []
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def glob_matches(glob: str, path: str) -> bool:
    """True when the concrete ``path`` is covered by ``glob``."""
    return bool(_glob_regex(_normalize_glob(glob)).match(path))


def _static_prefix(glob: str) -> str:
    match = _WILD.search(glob)
    return glob if match is None else glob[: match.start()]


def _static_tail(glob: str) -> str:
    last = max(glob.rfind("*"), glob.rfind("?"), glob.rfind("]"))
    return glob[last + 1 :]


def globs_overlap(left: str, right: str) -> bool:
    """Whether two path globs may cover a common path. Conservative."""
    a, b = _normalize_glob(left), _normalize_glob(right)
    wild_a, wild_b = bool(_WILD.search(a)), bool(_WILD.search(b))
    if not wild_a and not wild_b:
        return a == b
    if not wild_a:
        return glob_matches(b, a)
    if not wild_b:
        return glob_matches(a, b)
    if glob_matches(a, b) or glob_matches(b, a):
        return True
    pa, pb = _static_prefix(a), _static_prefix(b)
    if not (pa.startswith(pb) or pb.startswith(pa)):
        return False
    ta, tb = _static_tail(a), _static_tail(b)
    return ta.endswith(tb) or tb.endswith(ta)


# ---------------------------------------------------------------------------
# ownership
# ---------------------------------------------------------------------------


def load_ownership(path: Path | None = None) -> dict[str, Any]:
    import yaml  # noqa: PLC0415 - governance venv dependency

    source = path or OWNERSHIP_PATH
    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ClaimsError(f"unreadable ownership file {source}: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema") != OWNERSHIP_SCHEMA:
        raise ClaimsError(f"{source}: schema must be {OWNERSHIP_SCHEMA}")
    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        raise ClaimsError(f"{source}: rules must be a non-empty list")
    for rule in rules:
        if not (
            isinstance(rule, dict)
            and isinstance(rule.get("repos"), list)
            and isinstance(rule.get("paths"), list)
            and isinstance(rule.get("owner"), str)
        ):
            raise ClaimsError(f"{source}: every rule needs repos, paths and owner")
    return data


def owner_of(ownership: dict[str, Any], repo: str, path: str) -> str | None:
    """First rule whose repo pattern and path glob both cover ``path``."""
    for rule in ownership["rules"]:
        if not any(fnmatch.fnmatchcase(repo.lower(), p.lower()) for p in rule["repos"]):
            continue
        if any(globs_overlap(glob, path) for glob in rule["paths"]):
            return str(rule["owner"])
    return None


def _ownership_rows(
    ownership: dict[str, Any], repo: str, paths: Sequence[str], role: str | None
) -> list[dict[str, Any]]:
    rows = []
    for path in sorted(set(paths)):
        owner = owner_of(ownership, repo, path)
        if owner is None:
            continue
        rows.append(
            {"path": path, "owner": owner, "mismatch": None if role is None else owner != role}
        )
    return rows


# ---------------------------------------------------------------------------
# registry storage
# ---------------------------------------------------------------------------


@dataclass
class Comment:
    id: int
    doc: dict[str, Any] | None
    error: str | None


def validate_doc(doc: dict[str, Any]) -> None:
    import jsonschema  # noqa: PLC0415 - governance venv dependency

    schema = json.loads(CLAIMS_SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(doc, schema)
    except jsonschema.ValidationError as exc:
        raise ClaimsError(f"claim violates {CLAIMS_SCHEMA}: {exc.message}") from exc


def render_body(doc: dict[str, Any]) -> str:
    return (
        f"{MARKER} campaign={doc['campaign']} -->\n"
        f"### L9 CTO claims: `{doc['campaign']}`\n\n"
        "Advisory registry entry: it is not a lock and grants no permission. "
        "Edited only by the CTO session named in it, through "
        "`ops/autonomy/cto_claims.py`.\n\n"
        f"```json\n{json.dumps(doc, indent=2, sort_keys=True)}\n```\n"
    )


def parse_body(body: str) -> tuple[dict[str, Any] | None, str | None]:
    """(doc, None) for a claim comment, (None, error) for a broken one, (None, None) otherwise."""
    if MARKER not in body:
        return None, None
    match = _FENCE.search(body)
    if match is None:
        return None, "claim comment has no fenced json block"
    try:
        doc = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        return None, f"claim comment json is malformed: {exc}"
    if not isinstance(doc, dict) or doc.get("schema") not in READABLE_SCHEMAS:
        return None, f"claim comment schema is not one of {sorted(READABLE_SCHEMAS)}"
    try:
        validate_doc(doc)
    except ClaimsError as exc:
        return None, str(exc)
    return doc, None


def find_registry(rest: Rest, repo: str) -> int | None:
    rows = _pages(rest, f"repos/{repo}/issues?labels={REGISTRY_LABEL}&state=open")
    numbers = sorted(
        int(row["number"])
        for row in rows
        if isinstance(row, dict)
        and row.get("title") == REGISTRY_TITLE
        and "pull_request" not in row
    )
    return numbers[0] if numbers else None


def ensure_registry(rest: Rest, repo: str) -> int:
    number = find_registry(rest, repo)
    if number is not None:
        return number
    body = (
        "Advisory lane registry for parallel L9 CTO campaigns. One comment per "
        "campaign, maintained by `ops/autonomy/cto_claims.py`. Claims are not "
        "locks and grant no permission; git, the PR gates and CI remain the "
        "enforcement."
    )
    created = rest.send(
        "POST",
        f"repos/{repo}/issues",
        {"title": REGISTRY_TITLE, "body": body, "labels": [REGISTRY_LABEL]},
    )
    if not isinstance(created, dict) or "number" not in created:
        raise ClaimsError("registry issue creation returned no number")
    return int(created["number"])


def load_comments(rest: Rest, repo: str, issue: int) -> list[Comment]:
    out = []
    for row in _pages(rest, f"repos/{repo}/issues/{issue}/comments"):
        if not isinstance(row, dict):
            continue
        doc, error = parse_body(str(row.get("body") or ""))
        if doc is None and error is None:
            continue
        out.append(Comment(id=int(row["id"]), doc=doc, error=error))
    return out


def _own_comment(comments: list[Comment], campaign: str) -> Comment | None:
    own = [c for c in comments if c.doc is not None and c.doc["campaign"] == campaign]
    if len(own) > 1:
        raise ClaimsError(
            f"campaign {campaign} has {len(own)} registry comments "
            f"({', '.join(str(c.id) for c in own)}); refusing to choose one"
        )
    return own[0] if own else None


def _require_owner(comment: Comment, session: str) -> dict[str, Any]:
    assert comment.doc is not None
    if not same_session(comment.doc["cto_session"], session):
        raise ClaimsError(
            f"registry comment {comment.id} for campaign {comment.doc['campaign']} belongs "
            f"to cto_session {comment.doc['cto_session']}, not {session}; "
            "a CTO edits only its own claim"
        )
    return comment.doc


def _write(rest: Rest, repo: str, issue: int, comment: Comment | None, doc: dict[str, Any]) -> int:
    doc["schema"] = CLAIMS_SCHEMA  # a v1 record is upgraded on its next write
    validate_doc(doc)
    body = {"body": render_body(doc)}
    if comment is not None:
        rest.send("PATCH", f"repos/{repo}/issues/comments/{comment.id}", body)
        return comment.id
    created = rest.send("POST", f"repos/{repo}/issues/{issue}/comments", body)
    if not isinstance(created, dict) or "id" not in created:
        raise ClaimsError("comment creation returned no id")
    return int(created["id"])


def _now() -> str:
    return _dt.datetime.now(_dt.UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _envelope(action: str, repo: str, **fields: Any) -> dict[str, Any]:
    return {
        "schema": RESULT_SCHEMA,
        "action": action,
        "repo": repo,
        "grants_permission": False,
        "advisory": True,
        **fields,
    }


def _new_doc(campaign: str, session: str, repo: str, base: str, now: str) -> dict[str, Any]:
    return {
        "schema": CLAIMS_SCHEMA,
        "campaign": campaign,
        "cto_session": canonical_session(session),
        "repo": repo,
        "base": base,
        "lanes": [],
        "notices": [],
        "updated_at": now,
    }


# ---------------------------------------------------------------------------
# operations
# ---------------------------------------------------------------------------


def register(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    lane: str,
    paths: Sequence[str],
    pr: int | None = None,
    state: str | None = None,
    base: str | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    if not paths:
        raise ClaimsError("register needs at least one path")
    issue = ensure_registry(rest, repo)
    comment = _own_comment(load_comments(rest, repo, issue), campaign)
    stamp = now()
    if comment is None:
        doc = _new_doc(campaign, session, repo, base or "main", stamp)
    else:
        doc = json.loads(json.dumps(_require_owner(comment, session)))
        if base:
            doc["base"] = base
    entry = next((row for row in doc["lanes"] if row["lane"] == lane), None)
    if entry is None:
        entry = {"lane": lane, "paths": [], "pr": None, "state": "planned"}
        doc["lanes"].append(entry)
    entry["paths"] = sorted({_normalize_glob(p) for p in paths})
    if pr is not None:
        entry["pr"] = pr
    if state is not None:
        entry["state"] = state
    elif pr is not None and entry["state"] == "planned":
        entry["state"] = "published"
    doc["updated_at"] = stamp
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope("register", repo, issue=issue, comment_id=comment_id, claim=doc)


def release(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    lane: str | None = None,
    stood_down: Mapping[str, str] | None = None,
    superseded_by: str | None = None,
    reason: str | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Release one lane, or every lane, once each child has stood down.

    With ``superseded_by`` the release is instead a supersession: see
    ``_release_superseded``. That is the only release that does not take a
    stood-down line, and it is refused unless its own conditions hold.

    ``stood_down`` maps a lane to its child's own ``CTO-STATUS: stood-down``
    line. Every lane this call releases that is not already released needs one,
    or nothing is written: a released lane whose agent may still hold unpushed
    work is the loss the line exists to prevent.
    """
    issue = find_registry(rest, repo)
    comment = None if issue is None else _own_comment(load_comments(rest, repo, issue), campaign)
    if issue is None or comment is None:
        raise ClaimsError(f"campaign {campaign} has no claim on {repo}")
    doc = json.loads(json.dumps(_require_owner(comment, session)))
    targets = [row for row in doc["lanes"] if lane is None or row["lane"] == lane]
    if lane is not None and not targets:
        raise ClaimsError(f"campaign {campaign} has no lane {lane}")
    if superseded_by is not None:
        return _release_superseded(
            rest,
            repo=repo,
            issue=issue,
            comment=comment,
            doc=doc,
            targets=targets,
            session=session,
            superseded_by=superseded_by,
            reason=reason,
            stood_down=stood_down,
            now=now,
        )
    if reason is not None:
        raise ClaimsError("--reason is recorded only with --superseded-by")
    lines = dict(stood_down or {})
    missing = [
        row["lane"]
        for row in targets
        if row["state"] != "released" and not STOOD_DOWN.match(lines.get(row["lane"], ""))
    ]
    if missing:
        raise ClaimsError(
            "release needs each child's own `CTO-STATUS: stood-down` line; missing or not a "
            f"stood-down line for lane(s): {', '.join(missing)}"
        )
    for row in targets:
        if row["state"] != "released":
            row["stood_down"] = lines[row["lane"]].strip()
        row["state"] = "released"
    doc["updated_at"] = now()
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope(
        "release",
        repo,
        issue=issue,
        comment_id=comment_id,
        released=[row["lane"] for row in targets],
        claim=doc,
    )


# ---------------------------------------------------------------------------
# State backend (CTO-CLAIMS-STATE; behind L9_CTO_STATE_BACKEND, default off)
# ---------------------------------------------------------------------------

#: Builds the State port when the switch is on. None is the live StateClient-over-Gate port
#: (``cto_state_backend.GateStatePort``); tests pass an in-process double.
STATE_PORT_FACTORY: Callable[[str], Any] | None = None
#: Seconds a lane claim lives in State before it must be renewed (l9-state maximum: 3600).
CLAIM_TTL_SECONDS = 3600


def claims_backend(env: Mapping[str, str] | None = None) -> Any:
    """Switch on: State, or ``unavailable`` (stop and report). Off: the registry comment."""
    return cto_state_backend.resolve_claims_backend(env, STATE_PORT_FACTORY)


def _state_refusal(action: str, scope: str, object_id: str, outcome: Any) -> ClaimsError:
    codes = ", ".join(outcome.reason_codes) or outcome.status
    return ClaimsError(f"STATE_{outcome.status.upper()} {action} {scope}/{object_id}: {codes}")


def _new_lane_payload(campaign: str, lane: str) -> dict[str, Any]:
    return {
        "kind": "cto.lane",
        "grants_permission": False,
        "campaign": campaign,
        "lane": lane,
        "builder": {"agent": "unassigned", "session": ""},
        "state": "planned",
        "repo": None,
        "prs": [],
        "blocker": None,
    }


def _hold_lane(
    store: Any, workspace: Path, campaign: str, lane: str
) -> tuple[str, str, dict[str, Any]]:
    """Make sure the lane aggregate exists and this workspace holds its State claim.

    Returns ``(scope, object_id, claim)``. A claim held by another holder is refused by State
    (``CLAIM_ACTIVE``) and reported, never forced.
    """
    scope = cto_state_backend.campaign_scope(campaign)
    object_id = cto_state_backend.lane_object(lane)
    if store.read(scope, object_id) is None:
        made = store.put(
            scope, object_id, "lane", _new_lane_payload(campaign, lane), label="claims-register"
        )
        if not made.committed:
            raise _state_refusal("create", scope, object_id, made)
    held = cto_state_backend.held_claim(workspace, campaign, lane)
    if held is None:
        taken = store.claim(scope, object_id, ttl_seconds=CLAIM_TTL_SECONDS)
        if not taken.committed:
            raise _state_refusal("claim", scope, object_id, taken)
        held = {
            "claim_id": taken.detail["claim_id"],
            "fencing_token": taken.detail["fencing_token"],
            "expires_at": taken.detail.get("expires_at"),
        }
        cto_state_backend.remember_claim(workspace, campaign, lane, held)
    return scope, object_id, held


def _fenced_put(
    store: Any,
    workspace: Path,
    campaign: str,
    lane: str,
    scope: str,
    object_id: str,
    payload: dict[str, Any],
    held: Mapping[str, Any],
    label: str,
    current: Mapping[str, Any],
) -> Any:
    """Write ``payload`` fenced by the claim AND by ``current``, the read it was derived from.

    Fencing on ``current`` (not a fresh read) is what makes a concurrent tick's write a
    ``REVISION_CONFLICT`` here instead of being overwritten by this older replacement.
    """
    outcome = store.put(scope, object_id, "lane", payload, label=label, claim=held, current=current)
    if outcome.committed or outcome.status == "unchanged":
        return outcome
    if "CLAIM_STALE_FENCE" in outcome.reason_codes or "CLAIM_EXPIRED" in outcome.reason_codes:
        cto_state_backend.forget_claim(workspace, campaign, lane)
    raise _state_refusal("transition", scope, object_id, outcome)


def register_state(
    store: Any,
    workspace: Path,
    *,
    repo: str,
    campaign: str,
    session: str,
    lane: str,
    paths: Sequence[str],
    pr: int | None = None,
    state: str | None = None,
    base: str | None = None,
    overlap_authorized: Mapping[str, str] | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """``register`` through State: claim the lane (fenced), reserve its paths at repository
    scope (C3), then write its claim row. A second holder racing for the lane is refused by
    the claim before it touches any reservation; a reservation refused for overlap releases a
    claim this call just took, so nothing is left half-registered."""
    if not paths:
        raise ClaimsError("register needs at least one path")
    already_held = cto_state_backend.held_claim(workspace, campaign, lane) is not None
    scope, object_id, held = _hold_lane(store, workspace, campaign, lane)
    try:
        reserve_state(
            store,
            repo=repo,
            campaign=campaign,
            lane=lane,
            session=session,
            paths=paths,
            authorized=overlap_authorized,
            now=now,
        )
    except (ClaimsError, cto_state_backend.StateUnavailable):
        if not already_held:
            with contextlib.suppress(Exception):
                store.release(scope, object_id, held)
            cto_state_backend.forget_claim(workspace, campaign, lane)
        raise
    found = store.read(scope, object_id)
    payload = json.loads(json.dumps((found or {}).get("payload") or {}))
    row = dict(payload.get("claim") or {"pr": None, "state": "planned"})
    row["paths"] = sorted({_normalize_glob(p) for p in paths})
    row["cto_session"] = canonical_session(session)
    row["repo"] = repo
    if base:
        row["base"] = base
    if pr is not None:
        row["pr"] = pr
    if state is not None:
        row["state"] = state
    elif pr is not None and row["state"] == "planned":
        row["state"] = "published"
    row["updated_at"] = now()
    payload["claim"] = row
    outcome = _fenced_put(
        store,
        workspace,
        campaign,
        lane,
        scope,
        object_id,
        payload,
        held,
        "claims-register",
        found or {},
    )
    return _envelope(
        "register",
        repo,
        campaign=campaign,
        lane=lane,
        claim=row,
        state_ref=outcome.state_ref,
        fencing_token=held["fencing_token"],
    )


def renew_state(
    store: Any, workspace: Path, *, repo: str, campaign: str, lane: str
) -> dict[str, Any]:
    """Renew this workspace's State claim on a lane; the fence is unchanged."""
    held = cto_state_backend.held_claim(workspace, campaign, lane)
    if held is None:
        raise ClaimsError(f"no State claim held on lane {lane} of {campaign}; register it first")
    scope = cto_state_backend.campaign_scope(campaign)
    object_id = cto_state_backend.lane_object(lane)
    outcome = store.renew(scope, object_id, held, ttl_seconds=CLAIM_TTL_SECONDS)
    if not outcome.committed:
        cto_state_backend.forget_claim(workspace, campaign, lane)
        raise _state_refusal("renew", scope, object_id, outcome)
    held = {**held, "expires_at": outcome.detail.get("expires_at")}
    cto_state_backend.remember_claim(workspace, campaign, lane, held)
    return _envelope(
        "renew",
        repo,
        campaign=campaign,
        lane=lane,
        fencing_token=held["fencing_token"],
        expires_at=held["expires_at"],
    )


def release_state(
    store: Any,
    workspace: Path,
    *,
    repo: str,
    campaign: str,
    lane: str | None = None,
    stood_down: Mapping[str, str] | None = None,
    superseded_by: str | None = None,
    reason: str | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """``release`` through State: record the stood-down line fenced, then release the claim.

    ``lane=None`` releases every lane this workspace holds a State claim on in ``campaign``.
    The stood-down rule is the registry's: every lane not already released needs its child's
    own ``CTO-STATUS: stood-down`` line, or nothing is written.
    """
    if superseded_by is not None or reason is not None:
        raise ClaimsError(
            "--superseded-by is a registry-comment release; it is not available on the State "
            "backend (unset L9_CTO_STATE_BACKEND to use it)"
        )
    lanes = (
        [lane] if lane is not None else sorted(cto_state_backend.held_lanes(workspace, campaign))
    )
    if not lanes:
        raise ClaimsError(f"no State claim held in campaign {campaign}")
    scope = cto_state_backend.campaign_scope(campaign)
    rows: dict[str, tuple[str, dict[str, Any], dict[str, Any], dict[str, Any]]] = {}
    for name in lanes:
        object_id = cto_state_backend.lane_object(name)
        held = cto_state_backend.held_claim(workspace, campaign, name)
        if held is None:
            raise ClaimsError(f"no State claim held on lane {name} of {campaign}")
        found = store.read(scope, object_id)
        payload = json.loads(json.dumps((found or {}).get("payload") or {}))
        if not payload.get("claim"):
            raise ClaimsError(f"campaign {campaign} has no lane {name} in State")
        rows[name] = (object_id, held, payload, found or {})
    lines = dict(stood_down or {})
    missing = [
        name
        for name, (_, _, payload, _) in rows.items()
        if payload["claim"]["state"] != "released" and not STOOD_DOWN.match(lines.get(name, ""))
    ]
    if missing:
        raise ClaimsError(
            "release needs each child's own `CTO-STATUS: stood-down` line; missing or not a "
            f"stood-down line for lane(s): {', '.join(missing)}"
        )
    released: list[str] = []
    for name, (object_id, held, payload, found) in rows.items():
        row = payload["claim"]
        if row["state"] != "released":
            row["stood_down"] = lines[name].strip()
        row["state"] = "released"
        row["updated_at"] = now()
        _fenced_put(
            store,
            workspace,
            campaign,
            name,
            scope,
            object_id,
            payload,
            held,
            "claims-release",
            found,
        )
        freed = store.release(scope, object_id, held)
        cto_state_backend.forget_claim(workspace, campaign, name)
        if not freed.committed:
            raise _state_refusal("release", scope, object_id, freed)
        unreserve_state(store, repo=repo, campaign=campaign, lane=name)
        released.append(name)
    return _envelope("release", repo, campaign=campaign, released=released)


# --- C3 (CAMPAIGN-STATE-CONVERGENCE): repository-scope reservations and lane ownership ---------

#: Attempts to admit one reservation when concurrent admissions keep moving the record.
RESERVE_ATTEMPTS = 4


#: How long a lane with no PR, no builder and no sign of its CTO keeps its reservation.
EXPIRE_AFTER = _dt.timedelta(hours=24)
#: The claim an expiry holds while it frees a lane; short, so a crash part-way frees itself.
EXPIRE_TTL_SECONDS = 300


def _instant(stamp: object) -> _dt.datetime | None:
    try:
        at = _dt.datetime.fromisoformat(str(stamp or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=_dt.UTC)


def _old(stamp: object, now: str) -> bool:
    """Whether ``stamp`` is over ``EXPIRE_AFTER`` old. A time that cannot be read is not old."""
    at, moment = _instant(stamp), _instant(now)
    return at is not None and moment is not None and moment - at > EXPIRE_AFTER


def _kept_because(
    store: Any, row: Mapping[str, Any], lane: Mapping[str, Any] | None, now: str
) -> str | None:
    """Why this reservation stays, or None when every sign says nobody is on the lane.

    An expired State claim is not such a sign by itself: claims last an hour and a live CTO
    does not renew them on a clock. So the CTO's own records are read too: its campaign
    record, which every tick rewrites, and its session record when State has one.

    ``register`` creates the lane before it reserves, so a reservation whose lane State does
    not hold is a leftover (a renamed campaign, a record written before that order). It is
    judged by the same signs, less those only a lane can give.
    """
    if not _old(row.get("reserved_at"), now):
        return "reserved in the last 24 h"
    claim: Mapping[str, Any] = {}
    if lane is not None:
        payload = lane.get("payload") or {}
        claim = payload.get("claim") or {}
        if not claim:
            return "the lane has no claim row"
        if claim.get("state") == "released":
            return None  # released already; only its reservation was left behind
        if claim.get("pr") or payload.get("prs"):
            return "it has a pull request"
        if str((payload.get("builder") or {}).get("agent") or "unassigned") != "unassigned":
            return "a builder is assigned"
        if not _old(claim.get("updated_at"), now) or not _old(lane.get("recorded_at"), now):
            return "the lane was written in the last 24 h"
    campaign = store.read(cto_state_backend.campaign_scope(str(row["campaign"])), "campaign")
    if campaign is not None and not _old(campaign.get("recorded_at"), now):
        return "its campaign was written in the last 24 h"
    owner = canonical_session(str(claim.get("cto_session") or row.get("cto_session") or ""))
    session = store.read(f"l9.session/{owner}", "session") if owner else None
    if session is not None and not _old(session.get("recorded_at"), now):
        return "its CTO session was active in the last 24 h"
    return None


def expire_lanes(
    store: Any,
    *,
    repo: str,
    dry_run: bool = False,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Free the reservations of dead lanes in ``repo``; every other lane is kept, with why.

    A lane is freed only when nothing says it is alive (``_kept_because``) and State then
    grants its claim, which State refuses while anyone holds it. The lane is judged again
    under that claim, marked released, and its reservation dropped before the claim is freed.
    No stood-down line is written: nobody stood down. A reservation with no lane has no claim
    to take: it is dropped only while the row is still the one that was judged.
    """
    moment = now()
    found = store.read(cto_state_backend.repo_scope(repo), cto_state_backend.RESERVATIONS_OBJECT)
    expired: list[dict[str, Any]] = []
    kept: list[dict[str, Any]] = []
    for row in ((found or {}).get("payload") or {}).get("reservations") or []:
        campaign, lane = str(row["campaign"]), str(row["lane"])
        named = {"campaign": campaign, "lane": lane, "paths": list(row.get("paths") or [])}
        scope = cto_state_backend.campaign_scope(campaign)
        object_id = cto_state_backend.lane_object(lane)
        found_lane = store.read(scope, object_id)
        why = _kept_because(store, row, found_lane, moment)
        if why is None and not dry_run:
            if found_lane is not None:
                why = _expire_lane(store, repo, row, scope, object_id, moment)
            elif not unreserve_state(store, repo=repo, campaign=campaign, lane=lane, judged=row):
                why = "its reservation changed"
        if why is None:
            expired.append(named)
        else:
            kept.append({**named, "why": why})
    return _envelope("expire", repo, dry_run=dry_run, expired=expired, kept=kept)


def _expire_lane(
    store: Any, repo: str, row: Mapping[str, Any], scope: str, object_id: str, now: str
) -> str | None:
    """Free one lane under its own State claim, or say why it was left."""
    taken = store.claim(scope, object_id, ttl_seconds=EXPIRE_TTL_SECONDS)
    if not taken.committed:
        return f"State did not grant its claim ({', '.join(taken.reason_codes) or taken.status})"
    held = {k: taken.detail[k] for k in ("claim_id", "fencing_token")}
    try:
        current = store.read(scope, object_id)
        why = _kept_because(store, row, current, now)
        if why is not None:
            return why
        payload = json.loads(json.dumps((current or {})["payload"]))
        if payload["claim"]["state"] != "released":
            payload["claim"].update(state="released", updated_at=now)
            put = store.put(
                scope,
                object_id,
                "lane",
                payload,
                label="claims-expire",
                claim=held,
                current=current,
            )
            if not put.committed:
                return f"the lane moved ({', '.join(put.reason_codes) or put.status})"
        unreserve_state(store, repo=repo, campaign=str(row["campaign"]), lane=str(row["lane"]))
        return None
    finally:
        # Left behind by a failure here, the claim lapses in EXPIRE_TTL_SECONDS.
        with contextlib.suppress(cto_state_backend.StateUnavailable):
            store.release(scope, object_id, held)


def _reservation_conflicts(
    current: Sequence[Mapping[str, Any]],
    *,
    campaign: str,
    paths: Sequence[str],
    authorized: Mapping[str, str],
) -> list[str]:
    found: list[str] = []
    for other in current:
        theirs = str(other.get("campaign") or "")
        if theirs == campaign or theirs in authorized:
            continue
        hits = sorted(
            {p for p in paths for q in other.get("paths") or [] if globs_overlap(p, str(q))}
        )
        if hits:
            found.append(f"{theirs}/{other.get('lane')} ({', '.join(hits)})")
    return found


def reserve_state(
    store: Any,
    *,
    repo: str,
    campaign: str,
    lane: str,
    session: str,
    paths: Sequence[str],
    authorized: Mapping[str, str] | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Reserve ``paths`` in ``repo`` for one lane, admitted at repository scope (C3).

    One State record per repository holds every campaign's live reservations. Admission reads
    it, refuses any overlap (``globs_overlap``, the same conservative test ``check`` uses) with
    another campaign that this reservation does not carry an authorisation for, and writes
    fenced on that read, so two campaigns admitting overlapping scopes concurrently cannot
    both succeed: the loser re-reads and is refused. Only admission is serialised; nothing
    here authorises execution or a GitHub write.

    Reservations of dead lanes are freed first (``expire_lanes``). That is housekeeping: when
    it fails they stay, and the overlap test below judges them as before.
    """
    allowed = {str(k): str(v) for k, v in (authorized or {}).items() if str(v).strip()}
    wanted = sorted({_normalize_glob(p) for p in paths})
    if not wanted:
        raise ClaimsError("a reservation needs at least one path")
    scope = cto_state_backend.repo_scope(repo)
    moment = now()
    for attempt in range(RESERVE_ATTEMPTS):
        found = store.read(scope, cto_state_backend.RESERVATIONS_OBJECT)
        held_rows = ((found or {}).get("payload") or {}).get("reservations") or []
        if attempt == 0 and any(_old(r.get("reserved_at"), moment) for r in held_rows):
            with contextlib.suppress(ClaimsError, cto_state_backend.StateUnavailable):
                expire_lanes(store, repo=repo, now=now)
            found = store.read(scope, cto_state_backend.RESERVATIONS_OBJECT)
        payload = json.loads(json.dumps((found or {}).get("payload") or {})) or {
            "kind": "cto.reservations",
            "grants_permission": False,
            "repo": repo,
            "reservations": [],
        }
        rows = [
            r
            for r in payload["reservations"]
            if not (r.get("campaign") == campaign and r.get("lane") == lane)
        ]
        conflicts = _reservation_conflicts(
            rows, campaign=campaign, paths=wanted, authorized=allowed
        )
        if conflicts:
            raise ClaimsError(
                f"RESERVATION_OVERLAP {repo}: lane {lane} of {campaign} overlaps "
                + "; ".join(conflicts)
                + " — needs that campaign's recorded authorisation (--overlap-authorized "
                "<campaign>=<decision or operator words>)"
            )
        row: dict[str, Any] = {
            "campaign": campaign,
            "lane": lane,
            "cto_session": canonical_session(session),
            "paths": wanted,
            "reserved_at": now(),
        }
        if allowed:
            row["overlap_authorized"] = dict(sorted(allowed.items()))
        payload["reservations"] = sorted(
            [*rows, row], key=lambda r: (str(r["campaign"]), str(r["lane"]))
        )
        outcome = store.put(
            scope,
            cto_state_backend.RESERVATIONS_OBJECT,
            "reservations",
            payload,
            label="claims-reserve",
            current=found,
            expect_absent=found is None,
        )
        if outcome.committed or outcome.status == "unchanged":
            return {"repo": repo, "reservation": row, "state_ref": outcome.state_ref}
        if outcome.status != "conflict":
            raise _state_refusal("reserve", scope, cto_state_backend.RESERVATIONS_OBJECT, outcome)
    raise ClaimsError(f"RESERVATION_CONTENDED {repo}: the record kept moving; retry")


def unreserve_state(
    store: Any,
    *,
    repo: str,
    campaign: str,
    lane: str,
    judged: Mapping[str, Any] | None = None,
) -> bool:
    """Drop one lane's reservation; True when one was removed.

    ``judged``: drop it only while it is exactly this row, so a reservation made again since
    the caller read it stays.
    """
    scope = cto_state_backend.repo_scope(repo)
    for _attempt in range(RESERVE_ATTEMPTS):
        found = store.read(scope, cto_state_backend.RESERVATIONS_OBJECT)
        if found is None:
            return False
        payload = json.loads(json.dumps(found.get("payload") or {}))
        rows = payload.get("reservations") or []
        kept = [
            r
            for r in rows
            if not (r.get("campaign") == campaign and r.get("lane") == lane)
            or (judged is not None and r != judged)
        ]
        if len(kept) == len(rows):
            return False
        payload["reservations"] = kept
        outcome = store.put(
            scope,
            cto_state_backend.RESERVATIONS_OBJECT,
            "reservations",
            payload,
            label="claims-unreserve",
            current=found,
        )
        if outcome.committed or outcome.status == "unchanged":
            return True
        if outcome.status != "conflict":
            raise _state_refusal("unreserve", scope, cto_state_backend.RESERVATIONS_OBJECT, outcome)
    raise ClaimsError(f"RESERVATION_CONTENDED {repo}: the record kept moving; retry")


def lane_ownership_verifier(
    store: Any, workspace: Path
) -> Callable[[Mapping[str, Any]], str | None]:
    """The gateway's lane check (``CapabilityGateway(lane_ownership=...)``), over State.

    A lease naming ``{"campaign", "lane"}`` executes only while this workspace still holds
    that lane's State claim: the claim is renewed, which State grants only to the current
    holder with the current fence. A claim held by another holder, a stale fence or an
    expired claim is a refusal, and so is State being unreachable.
    """

    def verify(named: Mapping[str, Any]) -> str | None:
        campaign, lane = str(named.get("campaign") or ""), str(named.get("lane") or "")
        if not campaign or not lane:
            return "lease lane_claim names no campaign and lane"
        held = cto_state_backend.held_claim(workspace, campaign, lane)
        if held is None:
            return f"this workspace holds no State claim on lane {lane} of {campaign}"
        scope = cto_state_backend.campaign_scope(campaign)
        object_id = cto_state_backend.lane_object(lane)
        try:
            outcome = store.renew(scope, object_id, held, ttl_seconds=CLAIM_TTL_SECONDS)
        except cto_state_backend.StateUnavailable as exc:
            return f"STATE_REQUIRED: lane claim not verifiable ({exc})"
        if not outcome.committed:
            cto_state_backend.forget_claim(workspace, campaign, lane)
            codes = ", ".join(outcome.reason_codes) or outcome.status
            return f"lane {lane} of {campaign}: State claim no longer held ({codes})"
        cto_state_backend.remember_claim(
            workspace, campaign, lane, {**held, "expires_at": outcome.detail.get("expires_at")}
        )
        return None

    return verify


def _covers(cover: str, path: str) -> bool:
    """Whether glob ``cover`` covers every file glob ``path`` can name. Conservative:
    it may say no for a pair that does cover, never yes for one that does not."""
    c, p = _normalize_glob(cover), _normalize_glob(path)
    if c == p:
        return True
    if not _WILD.search(p):
        return glob_matches(c, p)
    if c.endswith("/**") or c == "**":
        root = c[: -len("**")]
        return _static_prefix(p).startswith(root)
    return False


def _release_superseded(
    rest: Rest,
    *,
    repo: str,
    issue: int,
    comment: Comment,
    doc: dict[str, Any],
    targets: list[dict[str, Any]],
    session: str,
    superseded_by: str,
    reason: str | None,
    stood_down: Mapping[str, str] | None,
    now: Callable[[], str],
) -> dict[str, Any]:
    """Release lanes of a claim superseded by a renamed campaign of the same session.

    Allowed only when ``superseded_by`` is another campaign whose claim on ``repo``
    is held by this same CTO session and whose live lanes cover every path of the
    released lanes, and a reason is given. No child stood-down line is taken or
    fabricated: the work did not stop, it is claimed under the superseding record.
    """
    campaign = doc["campaign"]
    if not superseded_by.strip() or superseded_by == campaign:
        raise ClaimsError(f"--superseded-by must name another campaign than {campaign}")
    if not (reason or "").strip():
        raise ClaimsError("a supersession release needs --reason")
    if stood_down:
        raise ClaimsError("--superseded-by takes no --stood-down line; it is not a stand-down")
    successor = _own_comment(load_comments(rest, repo, issue), superseded_by)
    if successor is None or successor.doc is None:
        raise ClaimsError(f"superseding campaign {superseded_by} has no claim on {repo}")
    if not same_session(successor.doc["cto_session"], session):
        raise ClaimsError(
            f"SUPERSEDING_CAMPAIGN_NOT_THIS_SESSION: {superseded_by} is held by "
            f"{successor.doc['cto_session']}, not {session}"
        )
    covering = [
        p for row in successor.doc["lanes"] if row["state"] in LIVE_STATES for p in row["paths"]
    ]
    uncovered = {
        row["lane"]: missing
        for row in targets
        if row["state"] != "released"
        and (missing := [p for p in row["paths"] if not any(_covers(c, p) for c in covering)])
    }
    if uncovered:
        raise ClaimsError(
            f"SUPERSEDING_CAMPAIGN_DOES_NOT_COVER: {superseded_by}'s live lanes do not "
            f"cover {json.dumps(uncovered, sort_keys=True)}"
        )
    released = [row["lane"] for row in targets if row["state"] != "released"]
    for row in targets:
        row["state"] = "released"
    doc["updated_at"] = now()
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope(
        "release",
        repo,
        issue=issue,
        comment_id=comment_id,
        released=[row["lane"] for row in targets],
        superseded_by={
            "campaign": superseded_by,
            "cto_session": session,
            "reason": reason.strip() if reason else "",
            "lanes": released,
            "comment_id": successor.id,
        },
        claim=doc,
    )


def _overlapping(mine: Sequence[str], theirs: Sequence[str]) -> list[str]:
    return sorted({t for t in theirs if any(globs_overlap(m, t) for m in mine)})


def check(
    rest: Rest,
    *,
    repo: str,
    paths: Sequence[str],
    campaign: str | None = None,
    role: str | None = None,
    open_prs: Callable[[str], list[dict[str, Any]]] | None = None,
    ownership: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not paths:
        raise ClaimsError("check needs at least one path")
    mine = [_normalize_glob(p) for p in paths]
    owners = ownership if ownership is not None else load_ownership()
    unknown: list[str] = []
    issue = find_registry(rest, repo)
    comments = [] if issue is None else load_comments(rest, repo, issue)
    unknown.extend(f"registry comment {c.id}: {c.error}" for c in comments if c.error)
    docs = [c.doc for c in comments if c.doc is not None]
    own_prs = {
        int(row["pr"])
        for doc in docs
        if campaign is not None and doc["campaign"] == campaign
        for row in doc["lanes"]
        if row.get("pr") is not None
    }
    pr_owner: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {
        int(row["pr"]): (doc, row) for doc in docs for row in doc["lanes"] if row.get("pr")
    }

    overlaps: list[dict[str, Any]] = []
    for doc in docs:
        if campaign is not None and doc["campaign"] == campaign:
            continue
        for row in doc["lanes"]:
            if row["state"] not in LIVE_STATES:
                continue
            shared = _overlapping(mine, row["paths"])
            if shared:
                overlaps.append(
                    {
                        "source": "claim",
                        "campaign": doc["campaign"],
                        "cto_session": doc["cto_session"],
                        "lane": row["lane"],
                        "pr": row.get("pr"),
                        "state": row["state"],
                        "paths": shared,
                        "ownership": _ownership_rows(owners, repo, shared, role),
                    }
                )

    prs: list[dict[str, Any]] = []
    try:
        prs = (open_prs or _fleet_inventory)(repo)
    except Exception as exc:  # noqa: BLE001 - any inventory failure is unknown, not clean
        unknown.append(f"open-PR inventory unavailable: {exc}")
    generated = _generated_predicate()
    for pr in prs:
        number = int(pr["number"])
        if number in own_prs:
            continue
        shared = sorted({f for f in pr.get("files") or [] if any(glob_matches(m, f) for m in mine)})
        if not shared:
            continue
        owned: tuple[dict[str, Any], dict[str, Any]] | None = pr_owner.get(number)
        owner_doc, owner_row = owned if owned is not None else (None, None)
        overlaps.append(
            {
                "source": "open_pr",
                "campaign": owner_doc["campaign"] if owner_doc else None,
                "cto_session": owner_doc["cto_session"] if owner_doc else None,
                "lane": owner_row["lane"] if owner_row else None,
                "pr": number,
                "head": pr.get("headRefOid"),
                "paths": shared,
                "generated_only": all(generated(f) for f in shared),
                "ownership": _ownership_rows(owners, repo, shared, role),
            }
        )

    status = "unknown" if unknown else ("overlap" if overlaps else "clear")
    return _envelope(
        "check",
        repo,
        status=status,
        campaign=campaign,
        role=role,
        paths=mine,
        registry_issue=issue,
        overlaps=overlaps,
        requested_ownership=_ownership_rows(owners, repo, mine, role),
        unknown=unknown,
    )


def _fleet_inventory(repo: str) -> list[dict[str, Any]]:
    import pr_fleet  # noqa: PLC0415 - heavy import, only on the live path

    return pr_fleet.inventory(repo)


def _generated_predicate() -> Callable[[str], bool]:
    try:
        import pr_fleet  # noqa: PLC0415

        return pr_fleet.is_generated_path
    except ImportError:  # pragma: no cover - the module ships beside this one
        return lambda _path: False


def label(rest: Rest, *, repo: str, pr: int, campaign: str, session: str) -> dict[str, Any]:
    labels = [f"campaign:{campaign}", f"cto:{session}"]
    too_long = [name for name in labels if len(name) > LABEL_MAX]
    if too_long:
        raise ClaimsError(f"label exceeds GitHub's {LABEL_MAX}-character limit: {too_long}")
    rest.send("POST", f"repos/{repo}/issues/{pr}/labels", {"labels": labels})
    return _envelope("label", repo, pr=pr, labels=labels)


def _affected(
    docs: list[dict[str, Any]], campaign: str, base: str, kind: str, paths: Sequence[str]
) -> list[dict[str, Any]]:
    out = []
    for doc in docs:
        if doc["campaign"] == campaign:
            continue
        live = [row for row in doc["lanes"] if row["state"] in LIVE_STATES]
        hit = [row for row in live if _overlapping(paths, row["paths"])]
        if kind == "base-change" and doc.get("base") == base:
            hit = live
        if hit:
            out.append(
                {
                    "campaign": doc["campaign"],
                    "cto_session": doc["cto_session"],
                    "lanes": sorted(row["lane"] for row in hit),
                }
            )
    return sorted(out, key=lambda row: row["campaign"])


def render_notice(
    repo: str, campaign: str, session: str, notice: dict[str, Any], to: dict[str, Any]
) -> str:
    return "\n".join(
        [
            f"CTO NOTICE {notice['kind']} | repo {repo} | from campaign {campaign} "
            f"(cto_session {session})",
            notice["text"],
            "Paths: " + ", ".join(notice["paths"]),
            f"Your affected lanes (campaign {to['campaign']}): " + ", ".join(to["lanes"]),
            "Advisory: this notice is not a lock and grants no permission.",
        ]
    )


def notice(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    kind: str,
    paths: Sequence[str],
    text: str,
    base: str | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    if kind not in NOTICE_KINDS:
        raise ClaimsError(f"notice kind must be one of {', '.join(NOTICE_KINDS)}")
    if not paths or not text.strip():
        raise ClaimsError("notice needs paths and text")
    issue = ensure_registry(rest, repo)
    comments = load_comments(rest, repo, issue)
    comment = _own_comment(comments, campaign)
    stamp = now()
    if comment is None:
        doc = _new_doc(campaign, session, repo, base or "main", stamp)
    else:
        doc = json.loads(json.dumps(_require_owner(comment, session)))
    norm = sorted({_normalize_glob(p) for p in paths})
    docs = [c.doc for c in comments if c.doc is not None]
    affected = _affected(docs, campaign, doc["base"], kind, norm)
    record = {
        "kind": kind,
        "paths": norm,
        "text": text.strip(),
        "created_at": stamp,
        "affected": affected,
    }
    doc["notices"].append(record)
    doc["updated_at"] = stamp
    comment_id = _write(rest, repo, issue, comment, doc)
    messages = [
        {"to": row["cto_session"], "text": render_notice(repo, campaign, session, record, row)}
        for row in affected
    ]
    return _envelope(
        "notice",
        repo,
        issue=issue,
        comment_id=comment_id,
        notice=record,
        messages=messages,
        sent=False,
    )


# ---------------------------------------------------------------------------
# gate-change: required gates that grew (PR-G B8)
# ---------------------------------------------------------------------------

GATES_SCHEMA = "l9.cto-required-gates/v1"
#: The workspace-local snapshot of each repository's required gates, by ``repo@base``.
GATES_REL = Path(".l9") / "cto-mode" / "required-gates.json"
#: GitHub's 404 texts for a branch with no classic protection (stack_safe_merge reads the same).
_NO_CLASSIC = ("Branch not protected", "Branch protection has been disabled")


def required_gates(rest: Rest, repo: str, base: str) -> list[str]:
    """Every gate a pull request into ``base`` must pass, sorted.

    ``check:<context>`` for a required status check (rulesets and classic protection) and
    ``workflow:<repository_id>/<path>`` for a workflow a ruleset requires (the way a Core
    rollout requires its workflow). Raises ClaimsError when any source cannot be read.
    """
    branch = urllib.parse.quote(base, safe="")
    gates: set[str] = set()
    for rule in _pages(rest, f"repos/{repo}/rules/branches/{branch}"):
        if not isinstance(rule, dict):
            raise ClaimsError(f"a branch rule on '{base}' was not an object")
        params = rule.get("parameters") or {}
        if rule.get("type") == "required_status_checks":
            for check in params.get("required_status_checks") or []:
                context = str((check or {}).get("context") or "")
                if context:
                    gates.add(f"check:{context}")
        elif rule.get("type") == "workflows":
            for workflow in params.get("workflows") or []:
                path = str((workflow or {}).get("path") or "")
                if path:
                    gates.add(f"workflow:{(workflow or {}).get('repository_id', '')}/{path}")
    try:
        classic = rest.get(f"repos/{repo}/branches/{branch}/protection")
    except ClaimsError as exc:
        if not any(text in str(exc) for text in _NO_CLASSIC):
            raise
        classic = None
    if isinstance(classic, dict):
        checks = classic.get("required_status_checks") or {}
        named = [str(c) for c in checks.get("contexts") or []]
        named += [str((c or {}).get("context") or "") for c in checks.get("checks") or []]
        gates.update(f"check:{context}" for context in named if context)
    return sorted(gates)


def _read_gates(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema": GATES_SCHEMA, "repos": {}}
    except (OSError, ValueError) as exc:
        raise ClaimsError(f"{path}: unreadable gate snapshot ({exc})") from exc
    if not isinstance(data, dict) or data.get("schema") != GATES_SCHEMA:
        raise ClaimsError(f"{path}: not {GATES_SCHEMA}")
    if not isinstance(data.get("repos"), dict):
        raise ClaimsError(f"{path}: no repos mapping")
    return data


def gate_change(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    base: str,
    state_path: Path,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Record a ``gate-change`` notice when ``base``'s required gates grew since the snapshot.

    Witness: PR-G B8 (relayed by CTO session_01FYrDGW2Q8cMDHfRpVvLxCH): a Core rollout
    that tightens required checks reached every open lane only as a red build. The first
    run only records a baseline; a set that only shrank updates the snapshot with no
    notice; an unreadable rule or snapshot raises ClaimsError and writes nothing. The
    notice names ``**`` because a new gate applies to every lane on the base.
    """
    snapshot = _read_gates(state_path)
    current = required_gates(rest, repo, base)
    key = f"{repo}@{base}"
    previous = snapshot["repos"].get(key)
    added = sorted(set(current) - set(previous or []))
    removed = sorted(set(previous or []) - set(current))
    notice_result: dict[str, Any] | None = None
    if previous is None:
        status = "baseline"
    elif added:
        status = "tightened"
        notice_result = notice(
            rest,
            repo=repo,
            campaign=campaign,
            session=session,
            kind="gate-change",
            paths=["**"],
            text=(
                f"Required gates on {base} tightened (a Core rollout or a ruleset change): "
                f"added {', '.join(added)}. Every open lane on {base} must pass them; "
                "re-run each lane's head before treating it as ready."
            ),
            base=base,
            now=now,
        )
    elif removed:
        status = "loosened"
    else:
        status = "unchanged"
    snapshot["repos"][key] = current
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return _envelope(
        "gate-change",
        repo,
        status=status,
        base=base,
        gates=current,
        added=added,
        removed=removed,
        notice=(notice_result or {}).get("notice"),
        messages=(notice_result or {}).get("messages", []),
        sent=False,
    )


# ---------------------------------------------------------------------------
# records: decisions, verdicts, hold (G04b)
# ---------------------------------------------------------------------------


def _own_doc(
    rest: Rest, repo: str, campaign: str, session: str
) -> tuple[int, Comment, dict[str, Any]]:
    """This campaign's own record, for an edit. Its claim must already exist."""
    issue = find_registry(rest, repo)
    comment = None if issue is None else _own_comment(load_comments(rest, repo, issue), campaign)
    if issue is None or comment is None:
        raise ClaimsError(f"campaign {campaign} has no claim on {repo}; register a lane first")
    return issue, comment, json.loads(json.dumps(_require_owner(comment, session)))


def _own_or_new_doc(
    rest: Rest, repo: str, campaign: str, session: str, base: str, stamp: str
) -> tuple[int, Comment | None, dict[str, Any]]:
    """This campaign's record, or a new one owned by ``session`` with no lanes.

    Only the absent case creates: an existing record still needs its owner, so
    a non-owner is refused exactly as by ``_own_doc``.
    """
    issue = ensure_registry(rest, repo)
    comment = _own_comment(load_comments(rest, repo, issue), campaign)
    if comment is None:
        return issue, None, _new_doc(campaign, session, repo, base, stamp)
    return issue, comment, json.loads(json.dumps(_require_owner(comment, session)))


def _validate_decisions(decisions: Sequence[dict[str, Any]]) -> None:
    import jsonschema  # noqa: PLC0415 - governance venv dependency

    ledger = json.loads(DECISIONS_SCHEMA_PATH.read_text(encoding="utf-8"))
    schema = {"$ref": "#/$defs/decision", "$defs": ledger["$defs"]}
    for entry in decisions:
        try:
            jsonschema.validate(entry, schema)
        except jsonschema.ValidationError as exc:
            raise ClaimsError(f"decision is not a ledger decision: {exc.message}") from exc
    ids = [entry["id"] for entry in decisions]
    if len(ids) != len(set(ids)):
        raise ClaimsError("decision ids repeat; the mirror holds each ledger entry once")


def put_decisions(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    decisions: Sequence[dict[str, Any]],
    create: bool = False,
    base: str = "main",
    now: Callable[[], str] = _now,
    pool: Sequence[dict[str, Any]] | None = None,
    obligations: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Replace the record's decisions with the ledger's, entry for entry.

    With ``create`` a campaign that has no record on ``repo`` gets one, owned
    by ``session`` with an empty lane set, so the first decision of a campaign
    is mirrored before any lane is registered. A record owned by another
    session is still refused.

    FP-2 item 7: ``pool`` and ``obligations``, when given, replace the record's
    mirror of the campaign's pool and outstanding obligations in the same write.
    """
    entries = json.loads(json.dumps(list(decisions)))
    _validate_decisions(entries)
    stamp = now()
    if create:
        issue, comment, doc = _own_or_new_doc(rest, repo, campaign, session, base, stamp)
    else:
        issue, comment, doc = _own_doc(rest, repo, campaign, session)
    doc["decisions"] = entries
    if pool is not None:
        doc["pool"] = [
            {
                key: entry[key]
                for key in ("agent", "session", "lane", "state", "prs", "queue")
                if key in entry
            }
            for entry in json.loads(json.dumps(list(pool)))
        ]
    if obligations is not None:
        doc["obligations"] = [str(line) for line in obligations if str(line).strip()]
    doc["updated_at"] = stamp
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope(
        "decisions", repo, issue=issue, comment_id=comment_id, campaign=campaign, decisions=entries
    )


def load_campaign_record(workspace: Path) -> dict[str, Any]:
    """The workspace's campaign.json (l9.cto-campaign/v1), schema-checked."""
    import jsonschema  # noqa: PLC0415 - governance venv dependency

    path = workspace / CAMPAIGN_REL
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ClaimsError(
            f"no campaign at {path}; adopt needs the successor's campaign.json"
        ) from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise ClaimsError(f"unreadable campaign record {path}: {exc}") from exc
    schema = json.loads(CAMPAIGN_SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(document, schema)
    except jsonschema.ValidationError as exc:
        raise ClaimsError(f"{path} violates l9.cto-campaign/v1: {exc.message}") from exc
    return document


def adopt(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    from_session: str,
    campaign_record: Mapping[str, Any],
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Hand this campaign's claim on ``repo`` from ``from_session`` to ``session``.

    Allowed only when the caller's own campaign record names this campaign,
    names ``session`` as its CTO and records the handoff as
    ``adopted_from == from_session``, and the claim's current owner is
    ``from_session``. The authority is the recorded handoff, never the caller's
    say-so (L9-AUTH-001); every other refusal leaves the comment untouched.
    """
    if not from_session.strip():
        raise ClaimsError("adopt needs --from, the session the claim is handed over from")
    if same_session(from_session, session):
        raise ClaimsError(f"adopt --from {from_session} names the calling session itself")
    if campaign_record.get("campaign") != campaign:
        raise ClaimsError(
            f"campaign record is for {campaign_record.get('campaign')!r}, not {campaign}"
        )
    if not same_session(str(campaign_record.get("cto_session") or ""), session):
        raise ClaimsError(
            f"campaign record names cto_session {campaign_record.get('cto_session')!r}, "
            f"not the calling session {session}"
        )
    recorded = campaign_record.get("adopted_from")
    if recorded is None:
        raise ClaimsError(
            f"campaign {campaign} records no adoption; run `cto_campaign.py adopt --from "
            f"{from_session}` first"
        )
    if not same_session(str(recorded), from_session):
        raise ClaimsError(
            f"campaign {campaign} records adopted_from {recorded}, not {from_session}"
        )
    issue = find_registry(rest, repo)
    comment = None if issue is None else _own_comment(load_comments(rest, repo, issue), campaign)
    if issue is None or comment is None:
        raise ClaimsError(f"campaign {campaign} has no claim on {repo}; nothing to adopt")
    assert comment.doc is not None
    owner = comment.doc["cto_session"]
    if not same_session(owner, from_session):
        raise ClaimsError(
            f"registry comment {comment.id} for campaign {campaign} belongs to cto_session "
            f"{owner}, not {from_session}; adopt takes a claim only from its current owner"
        )
    doc = json.loads(json.dumps(comment.doc))
    stamp = now()
    entry = {
        "from": canonical_session(from_session),
        "to": canonical_session(session),
        "time": stamp,
    }
    doc.setdefault("transfers", []).append(entry)
    doc["cto_session"] = canonical_session(session)
    doc["updated_at"] = stamp
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope(
        "adopt",
        repo,
        issue=issue,
        comment_id=comment_id,
        campaign=campaign,
        transfer=entry,
        claim=doc,
    )


# ---------------------------------------------------------------------------
# reclaim: an orphaned claim (CTO-CAMPAIGN-LEDGER)
# ---------------------------------------------------------------------------

#: The adoption record a reclaim carries: a master's or the operator's directive, by id and digest.
RECLAIM_ADOPTION_SCHEMA = "l9.cto-reclaim-adoption/v1"
RECLAIM_ADOPTION_KINDS = ("master", "operator")
#: Where the unreachability evidence was read: the host's get_session tool, or GitHub/host REST.
RECLAIM_EVIDENCE_SOURCES = ("get_session", "rest")
#: The evidence is recorded verbatim in the claim, so it is bounded, never truncated.
RECLAIM_EVIDENCE_MAX = 2000
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_NOT_FOUND = re.compile(r"not[ _-]?found|\b404\b", re.IGNORECASE)


def _session_suffix(session: str) -> str:
    canonical = canonical_session(session)
    return canonical[len("session_") :] if canonical.startswith("session_") else canonical


def _check_unreachable(predecessor: str, evidence: str, source: str) -> dict[str, str]:
    """The verbatim not-found evidence for ``predecessor``, or a refusal naming what is missing."""
    if source not in RECLAIM_EVIDENCE_SOURCES:
        raise ClaimsError(
            f"reclaim evidence source {source!r} must be one of "
            f"{', '.join(RECLAIM_EVIDENCE_SOURCES)}"
        )
    if not evidence or not evidence.strip():
        raise ClaimsError(
            f"reclaim needs evidence that {predecessor} is unreachable: the verbatim "
            "get_session or REST not-found response"
        )
    if len(evidence) > RECLAIM_EVIDENCE_MAX:
        raise ClaimsError(
            f"reclaim evidence is too long ({len(evidence)} > {RECLAIM_EVIDENCE_MAX} chars); "
            "record the not-found response itself, verbatim, not a transcript"
        )
    if _session_suffix(predecessor) not in evidence:
        raise ClaimsError(f"reclaim evidence does not name the predecessor {predecessor}")
    if not _NOT_FOUND.search(evidence):
        raise ClaimsError(
            f"reclaim evidence is not a not-found response for {predecessor}; an idle, failed "
            "or silent session is not an unreachable one"
        )
    return {
        "source": source,
        "text": evidence,
        "sha256": hashlib.sha256(evidence.encode("utf-8")).hexdigest(),
    }


def _check_adoption(
    adoption: Mapping[str, Any] | None, *, campaign: str, predecessor: str, session: str
) -> dict[str, str]:
    """The master or operator adoption record naming this exact hand-over, or a refusal."""
    if not isinstance(adoption, Mapping) or not adoption:
        raise ClaimsError(
            "reclaim needs a master or operator adoption record (directive id plus digest)"
        )
    if adoption.get("schema") != RECLAIM_ADOPTION_SCHEMA:
        raise ClaimsError(f"adoption record schema must be {RECLAIM_ADOPTION_SCHEMA}")
    kind = adoption.get("kind")
    if kind not in RECLAIM_ADOPTION_KINDS:
        raise ClaimsError(f"adoption record kind {kind!r} is not master or operator")
    directive_id = str(adoption.get("directive_id") or "").strip()
    if not directive_id:
        raise ClaimsError("adoption record has no directive_id")
    digest = str(adoption.get("digest") or "")
    if not _DIGEST.match(digest):
        raise ClaimsError(f"adoption record digest {digest!r} is not sha256:<64 hex>")
    text = adoption.get("directive_text")
    if text is not None:
        actual = "sha256:" + hashlib.sha256(str(text).encode("utf-8")).hexdigest()
        if actual != digest:
            raise ClaimsError(f"adoption record directive_text does not match its digest {digest}")
    if adoption.get("campaign") != campaign:
        raise ClaimsError(
            f"adoption record names campaign {adoption.get('campaign')!r}, not {campaign}"
        )
    if not same_session(str(adoption.get("from") or ""), predecessor):
        raise ClaimsError(
            f"adoption record hands over from {adoption.get('from')!r}, not {predecessor}"
        )
    if not same_session(str(adoption.get("to") or ""), session):
        raise ClaimsError(f"adoption record hands over to {adoption.get('to')!r}, not {session}")
    return {"kind": str(kind), "directive_id": directive_id, "digest": digest}


def reclaim(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    from_session: str,
    evidence: str,
    evidence_source: str,
    adoption: Mapping[str, Any] | None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Take over ``campaign``'s claim on ``repo`` from a predecessor that no longer exists.

    The one way to move a claim whose owner cannot hand it over (``adopt`` needs that owner's
    campaign.json handoff). Both proofs are required, and either missing refuses with
    nothing written (L9-AUTH-001, L9-UNKNOWN-001):

    - ``evidence``: the predecessor is provably unreachable, the verbatim get_session or REST
      not-found response naming it (``evidence_source``). Recorded verbatim with its sha256.
    - ``adoption``: a master's or the operator's adoption record
      (``l9.cto-reclaim-adoption/v1``: kind, directive_id, digest, campaign, from, to) naming
      this exact hand-over. A ``directive_text`` it carries must match its digest.

    The claim's current owner must be ``from_session``. The move is an explicit ``reclaims``
    entry naming both sessions and both proofs, plus the ordinary ``transfers`` entry; lanes,
    notices, decisions and verdicts are untouched. Never a silent overwrite.
    """
    if not from_session.strip():
        raise ClaimsError("reclaim needs --from, the unreachable session the claim is held by")
    if same_session(from_session, session):
        raise ClaimsError(f"reclaim --from {from_session} names the calling session itself")
    proof = _check_unreachable(from_session, evidence, evidence_source)
    adopted = _check_adoption(
        adoption, campaign=campaign, predecessor=from_session, session=session
    )
    issue = find_registry(rest, repo)
    comment = None if issue is None else _own_comment(load_comments(rest, repo, issue), campaign)
    if issue is None or comment is None:
        raise ClaimsError(f"campaign {campaign} has no claim on {repo}; nothing to reclaim")
    assert comment.doc is not None
    owner = comment.doc["cto_session"]
    if not same_session(owner, from_session):
        raise ClaimsError(
            f"registry comment {comment.id} for campaign {campaign} belongs to cto_session "
            f"{owner}, not {from_session}; reclaim takes a claim only from its recorded owner"
        )
    doc = json.loads(json.dumps(comment.doc))
    stamp = now()
    sessions = {"from": canonical_session(from_session), "to": canonical_session(session)}
    record = {**sessions, "time": stamp, "evidence": proof, "adoption": adopted}
    doc.setdefault("reclaims", []).append(record)
    doc.setdefault("transfers", []).append({**sessions, "time": stamp})
    doc["cto_session"] = sessions["to"]
    doc["updated_at"] = stamp
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope(
        "reclaim",
        repo,
        issue=issue,
        comment_id=comment_id,
        campaign=campaign,
        reclaim=record,
        claim=doc,
    )


def adopt_lanes(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    from_campaign: str,
    lanes: Sequence[str],
    role_record: Mapping[str, Any] | None,
    campaign_record: Mapping[str, Any],
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Move named lanes of the master's claim into this reporting CTO's own campaign.

    The authority is the caller's role record (``session_role.py register-cto
    --reports-to M``): it must name ``session`` as a CTO reporting to M, and the
    claim of ``from_campaign`` must be held by M. The caller's campaign record must
    name ``campaign`` and ``session``. The lanes leave the master's claim and join
    the caller's, unchanged (paths, PR, state); both claims gain a ``transfers``
    entry ``{from: M, to: session}``. No child stood-down line is involved.
    """
    names = [lane.strip() for lane in lanes if lane.strip()]
    if not names or len(set(names)) != len(names):
        raise ClaimsError("adopt-lanes needs one or more distinct --lanes")
    if from_campaign == campaign:
        raise ClaimsError(f"adopt-lanes --from-campaign {from_campaign} is this campaign")
    role = dict(role_record or {})
    master = str(role.get("cto_session") or "").strip()
    if role.get("role") != "cto" or role.get("session_id") != session or not master:
        raise ClaimsError(
            f"ADOPT_NOT_A_REPORTING_CTO: no `session_role.py register-cto --reports-to` "
            f"record for {session}"
        )
    if same_session(master, session):
        raise ClaimsError(f"ADOPT_NOT_A_REPORTING_CTO: {session} reports to itself")
    if campaign_record.get("campaign") != campaign or not same_session(
        str(campaign_record.get("cto_session") or ""), session
    ):
        raise ClaimsError(
            f"campaign record names {campaign_record.get('campaign')!r} run by "
            f"{campaign_record.get('cto_session')!r}, not {campaign} run by {session}"
        )
    issue = find_registry(rest, repo)
    if issue is None:
        raise ClaimsError(f"{repo} has no registry; nothing to adopt")
    comments = load_comments(rest, repo, issue)
    source = _own_comment(comments, from_campaign)
    if source is None or source.doc is None:
        raise ClaimsError(f"campaign {from_campaign} has no claim on {repo}; nothing to adopt")
    holder = source.doc["cto_session"]
    if not same_session(holder, master):
        raise ClaimsError(
            f"ADOPT_NOT_REPORTING_TO_HOLDER: claim {from_campaign} is held by {holder}; "
            f"{session} reports to {master}"
        )
    source_doc = json.loads(json.dumps(source.doc))
    by_name = {row["lane"]: row for row in source_doc["lanes"]}
    absent = [name for name in names if name not in by_name]
    if absent:
        raise ClaimsError(f"campaign {from_campaign} has no lane(s) {', '.join(absent)}")
    released = [name for name in names if by_name[name]["state"] == "released"]
    if released:
        raise ClaimsError(f"lane(s) {', '.join(released)} of {from_campaign} are released")
    stamp = now()
    target = _own_comment(comments, campaign)
    if target is None:
        doc = _new_doc(campaign, session, repo, source_doc.get("base") or "main", stamp)
    else:
        doc = json.loads(json.dumps(_require_owner(target, session)))
    clash = [name for name in names if any(row["lane"] == name for row in doc["lanes"])]
    if clash:
        raise ClaimsError(f"campaign {campaign} already has lane(s) {', '.join(clash)}")
    entry = {"from": master, "to": session, "time": stamp}
    doc["lanes"].extend(json.loads(json.dumps(by_name[name])) for name in names)
    doc.setdefault("transfers", []).append(dict(entry))
    doc["updated_at"] = stamp
    source_doc["lanes"] = [row for row in source_doc["lanes"] if row["lane"] not in names]
    source_doc.setdefault("transfers", []).append(dict(entry))
    source_doc["updated_at"] = stamp
    validate_doc({**source_doc, "schema": CLAIMS_SCHEMA})
    # The lanes are written into the receiving claim first: a failure between the two
    # writes leaves them claimed twice (visible to `check`), never claimed by no one.
    target_id = _write(rest, repo, issue, target, doc)
    source_id = _write(rest, repo, issue, source, source_doc)
    return _envelope(
        "adopt-lanes",
        repo,
        issue=issue,
        comment_id=target_id,
        source_comment_id=source_id,
        campaign=campaign,
        from_campaign=from_campaign,
        lanes=names,
        transfer=entry,
        claim=doc,
    )


def parse_verdict_line(line: str) -> dict[str, Any]:
    """The fields of one ``l9-audit-verdict`` line, or ClaimsError."""
    match = VERDICT_LINE.match(line.strip())
    if match is None:
        raise ClaimsError(f"not an l9-audit-verdict line: {line.strip()[:120]!r}")
    fields: dict[str, Any] = match.groupdict()
    fields["pr"] = int(fields["pr"])
    return fields


def add_verdict(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    line: str,
    record: dict[str, Any] | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Append one audit verdict; the same line again is not a second record."""
    fields = parse_verdict_line(line)
    if fields["repo"] != repo:
        raise ClaimsError(f"verdict is for {fields['repo']}, not this registry's {repo}")
    issue, comment, doc = _own_doc(rest, repo, campaign, session)
    verdicts = doc.setdefault("verdicts", [])
    entry = {"line": line.strip(), **fields, "recorded_at": now(), "record": record}
    if not any(row["line"] == entry["line"] for row in verdicts):
        verdicts.append(entry)
        doc["updated_at"] = entry["recorded_at"]
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope(
        "verdict", repo, issue=issue, comment_id=comment_id, campaign=campaign, verdict=entry
    )


def set_hold(
    rest: Rest,
    *,
    repo: str,
    campaign: str,
    session: str,
    held: bool,
    released_by: str | None = None,
    now: Callable[[], str] = _now,
) -> dict[str, Any]:
    """Hold the campaign, or release the hold naming what released it."""
    if not held and not (released_by or "").strip():
        raise ClaimsError("releasing a hold needs released_by (the decision that released it)")
    issue, comment, doc = _own_doc(rest, repo, campaign, session)
    stamp = now()
    current = doc.get("hold") or dict(NO_HOLD)
    if held:
        hold = {
            "held": True,
            "since": current["since"] if current["held"] else stamp,
            "released_by": None,
        }
    else:
        hold = {
            "held": False,
            "since": current["since"],
            "released_by": (released_by or "").strip(),
        }
    doc["hold"] = hold
    doc["updated_at"] = stamp
    comment_id = _write(rest, repo, issue, comment, doc)
    return _envelope("hold", repo, issue=issue, comment_id=comment_id, campaign=campaign, hold=hold)


def _last_repo_change(decisions: Sequence[Any], repo: str) -> Mapping[str, Any] | None:
    """The ledger's latest ``repo remove|add|home`` entry for ``repo``, or None."""
    last = None
    for entry in decisions:
        options = entry.get("options") if isinstance(entry, dict) else None
        if (
            isinstance(options, list)
            and len(options) == 1
            and options[0].get("key") in REPO_CHANGE_KEYS.values()
            and REPO_CHANGE_ID in str(entry.get("id"))
            and str(options[0].get("text")).casefold() == repo.casefold()
        ):
            last = entry
    return last


def _local_ledger(workspace: Path, campaign: str) -> tuple[list[Any], list[Any]] | None:
    """``campaign``'s decisions and repositories as this workspace has them, or None."""
    documents: list[dict[str, Any]] = []
    for rel in (DECISIONS_REL, CAMPAIGN_REL):
        try:
            document = json.loads((workspace / rel).read_text(encoding="utf-8"))
        except FileNotFoundError:
            document = {}
        except (OSError, ValueError) as exc:
            raise ClaimsError(f"unreadable campaign ledger {workspace / rel}: {exc}") from exc
        documents.append(document if isinstance(document, dict) else {})
    ledger, record = documents
    if not ledger or (ledger.get("campaign") or record.get("campaign")) != campaign:
        return None
    repos = record.get("repos") if record.get("campaign") == campaign else None
    return list(ledger.get("decisions") or []), list(repos or [])


def _state_ledger(
    campaign: str, *, needs_state: str | None = None
) -> tuple[list[Any], list[Any]] | None:
    """The same two lists as State has them; None with State off, or no such campaign there.

    State out of reach stops a command that needs State anyway (``needs_state`` names it). For
    any other both lists are empty, and that is said: a campaign that removed nothing must go
    on as before, and this cannot tell the two apart.
    """
    if not cto_state_backend.switch_on():
        return None
    choice = claims_backend()
    found, why = None, choice.line if choice.unavailable else ""
    if not why:
        try:
            found = choice.store.read(cto_state_backend.campaign_scope(campaign), "campaign")
        except cto_state_backend.StateUnavailable as exc:
            why = str(exc)
    if why and needs_state:
        raise ClaimsError(
            f"STATE_REQUIRED {needs_state}: {why}. Stopped; the registry comment was not written."
        )
    if why:
        print(
            f"cto_claims: UNKNOWN whether campaign {campaign} removed this repository: State "
            f"could not be read ({why}). The command goes on and may write to the repository's "
            "registry issue, but opens none.",
            file=sys.stderr,
        )
        return [], []
    if found is None:
        return None
    payload = found.get("payload") or {}
    return (
        list((payload.get("decisions_record") or {}).get("decisions") or []),
        list((payload.get("campaign_record") or {}).get("repos") or []),
    )


#: The commands that open the registry issue in a repository that has none.
OPENING_COMMANDS = frozenset({"register", "notice", "gate-change"})


def no_new_issue(
    rest: Rest, known: tuple[list[Any], list[Any]] | None, *, repo: str, campaign: str
) -> str:
    """Why ``campaign`` opens no issue in ``repo``, or ``""`` when there is one or it may.

    It may write to the repositories on its list. Elsewhere, and when nobody knows the list, an
    issue that is already there is used and none is opened.
    """
    repos = known[1] if known else []
    if any(str(listed).casefold() == repo.casefold() for listed in repos):
        return ""
    if find_registry(rest, repo) is not None:
        return ""
    if repos:
        return (
            f"REPO_NOT_LISTED: no registry issue was opened in {repo}: it has none and is not on "
            f"campaign {campaign} ({', '.join(str(r) for r in repos)}). Its CTO adds it with "
            f"`cto_campaign.py repo add --repo {repo} --reason <why>`"
        )
    if known is None:
        return (
            f"CAMPAIGN_UNKNOWN: no registry issue was opened in {repo}: it has none, and no "
            f"ledger knows campaign {campaign}. Register the campaign with `cto_campaign.py init`, "
            "or run this in its folder"
        )
    return (
        f"REPO_LIST_UNKNOWN: no registry issue was opened in {repo}: it has none, and the "
        f"repositories of campaign {campaign} could not be read. Run this in the campaign's "
        "folder (the one with .l9/cto-mode/campaign.json), or with State in reach"
    )


def refuse_removed_repo(
    workspace: Path, *, repo: str, campaign: str, needs_state: str | None = None
) -> tuple[list[Any], list[Any]] | None:
    """Refuse a write to a repository its CTO took off ``campaign`` (``repo remove``).

    The campaign's decision ledger says so: this workspace's, or else State's. A repository on
    the campaign's list is written to as before, however it got there. Returns the decisions
    and repositories it judged by, or None when neither place knows the campaign.
    """
    known = _local_ledger(workspace, campaign) or _state_ledger(campaign, needs_state=needs_state)
    if known is None:
        return None
    decisions, repos = known
    last = _last_repo_change(decisions, repo)
    if last is None or last["options"][0]["key"] != REPO_CHANGE_KEYS["remove"]:
        return known
    if any(str(listed).casefold() == repo.casefold() for listed in repos):
        return known
    raise ClaimsError(
        f"REPO_REMOVED: {repo} was taken off campaign {campaign} at {last.get('asked_at')} "
        f"({last.get('retracted_reason')}; {last.get('id')}); nothing was written. Its CTO adds "
        f"it back with `cto_campaign.py repo add --repo {repo} --reason <why>`"
    )


def read_records(rest: Rest, *, repo: str, campaign: str) -> dict[str, Any]:
    """A campaign's notices, decisions, verdicts and hold, as the master reads them.

    ``status`` is ``ok`` (a record was read), ``absent`` (the registry was read
    and holds no record for the campaign) or ``unknown`` (it could not be read,
    or the campaign's record is broken or ambiguous). Only ``ok`` carries lists;
    the others carry None, so an unread registry is never mistaken for an empty
    one (L9-UNKNOWN-001).
    """
    empty = {"lanes": None, "notices": None, "decisions": None, "verdicts": None, "hold": None}

    def result(status: str, **fields: Any) -> dict[str, Any]:
        return _envelope("records", repo, status=status, campaign=campaign, **{**empty, **fields})

    try:
        issue = find_registry(rest, repo)
        rows = [] if issue is None else _pages(rest, f"repos/{repo}/issues/{issue}/comments")
    except ClaimsError as exc:
        return result("unknown", reason=f"registry unreadable: {exc}")
    tag = f"{MARKER} campaign={campaign} -->"
    mine: list[tuple[int, dict[str, Any] | None, str | None]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        body = str(row.get("body") or "")
        # A record of this campaign spells its name, as it is or with a JSON escape. Checking
        # every other campaign's record costs a second of CPU on the largest registry, and the
        # launch gate reads all its repositories at once inside 3.5 s.
        if campaign not in body and "\\u" not in body:
            continue
        doc, error = parse_body(body)
        if (doc is not None and doc["campaign"] == campaign) or (doc is None and tag in body):
            mine.append((int(row["id"]), doc, error))
    if not mine:
        return result("absent", registry_issue=issue)
    if len(mine) > 1:
        ids = ", ".join(str(cid) for cid, _, _ in mine)
        return result("unknown", registry_issue=issue, reason=f"{len(mine)} records ({ids})")
    ((cid, doc, error),) = mine
    if doc is None:
        return result("unknown", registry_issue=issue, reason=f"registry comment {cid}: {error}")
    return result(
        "ok",
        registry_issue=issue,
        comment_id=cid,
        record_schema=doc["schema"],
        cto_session=doc["cto_session"],
        lanes=doc["lanes"],
        notices=doc.get("notices") or [],
        decisions=doc.get("decisions") or [],
        verdicts=doc.get("verdicts") or [],
        hold=doc.get("hold") or dict(NO_HOLD),
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# the home repository (HOME-REPO)
#
# A campaign's decisions, pool and HOLD have one place: its record in its home repository, the
# first one on its list. Records that an earlier release wrote to the others stay there. They
# are read while the home record has nothing to say, and a HOLD among them always counts.
# ---------------------------------------------------------------------------


def home_repo(repos: Sequence[Any]) -> str:
    """The home repository: the first on the campaign's list, which State carries in order."""
    return str(repos[0])


def decision_records(
    rest: Rest, *, repos: Sequence[str], campaign: str
) -> dict[str, dict[str, Any]]:
    """The record the campaign's decisions are read from, by repository.

    That is the home record. Only while it is absent or holds no decision are the others asked
    for what an earlier release wrote there; one that cannot be read is returned too, because
    it may hold some.
    """
    home = home_repo(repos)
    record = read_records(rest, repo=home, campaign=campaign)
    if record["status"] == "unknown" or record["decisions"]:
        return {home: record}
    earlier = {
        repo: found
        for repo in repos[1:]
        if (found := read_records(rest, repo=repo, campaign=campaign))["status"] == "unknown"
        or found["decisions"]
    }
    return earlier or {home: record}


def hold_state(record: Mapping[str, Any]) -> tuple[str, str]:
    """One repository's registry record as (state, detail): absent, clear, held or unknown."""
    status = record.get("status")
    if status == "absent":
        return "absent", ""
    if status != "ok":
        return "unknown", f"{status} {record.get('reason') or ''}".strip()
    hold = record.get("hold") or {}
    return ("held", "") if hold.get("held") else ("clear", "")


def hold_verdict(
    campaign: str, repos: Sequence[str], states: Mapping[str, tuple[str, str]]
) -> tuple[str, str]:
    """("held"|"unknown"|"clear", detail) of a campaign from every listed repository's state.

    A HOLD in any of them holds the campaign, and one that cannot be read is unknown. With no
    record in any, the home record is missing and nothing says that there is no HOLD.
    """
    for repo in repos:
        state, detail = states[repo]
        if state == "held":
            return "held", f"{campaign}|{repo}"
        if state == "unknown":
            return "unknown", f"{repo}: {detail}".strip()
    if all(states[repo][0] == "absent" for repo in repos):
        return "unknown", (
            f"campaign {campaign} has no registry record in its home repository "
            f"{home_repo(repos)}; its CTO creates it with `cto_campaign.py decide push`"
        )
    return "clear", ""


def campaign_hold(rest: Rest, *, repos: Sequence[str], campaign: str) -> dict[str, Any]:
    """The campaign's HOLD as one record (``status``, ``hold``), for the ready check."""
    records = {repo: read_records(rest, repo=repo, campaign=campaign) for repo in repos}
    verdict, detail = hold_verdict(
        campaign, repos, {repo: hold_state(record) for repo, record in records.items()}
    )
    if verdict == "unknown":
        return {"status": "unknown", "reason": detail, "hold": None}
    if verdict == "held":
        return {"status": "ok", "hold": dict(records[detail.partition("|")[2]]["hold"])}
    return {"status": "ok", "hold": dict(NO_HOLD)}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0] if __doc__ else None
    )
    sub = parser.add_subparsers(dest="command", required=True)

    reg = sub.add_parser("register", help="upsert one lane of this campaign's claim")
    reg.add_argument("--repo", required=True)
    reg.add_argument("--campaign", required=True)
    reg.add_argument("--cto-session", required=True)
    reg.add_argument("--lane", required=True)
    reg.add_argument("--paths", nargs="+", required=True)
    reg.add_argument("--pr", type=int)
    reg.add_argument("--state", choices=STATES)
    reg.add_argument("--base")
    reg.add_argument(
        "--overlap-authorized",
        action="append",
        default=[],
        metavar="CAMPAIGN=AUTHORISATION",
        help="State backend (C3): the recorded authorisation (decision id or operator words) "
        "that lets this lane's reservation overlap CAMPAIGN's",
    )

    rel = sub.add_parser("release", help="mark a lane or the whole campaign released")
    rel.add_argument("--repo", required=True)
    rel.add_argument("--campaign", required=True)
    rel.add_argument("--cto-session", required=True)
    rel.add_argument("--lane")
    rel.add_argument(
        "--stood-down",
        action="append",
        default=[],
        metavar="[LANE=]LINE",
        help="the child's own `CTO-STATUS: stood-down` line; LANE= names its lane "
        "(optional with --lane). Repeat once per lane released.",
    )
    rel.add_argument(
        "--superseded-by",
        help="release a record superseded by this renamed campaign of the same CTO "
        "session, whose live lanes cover every released path (no stood-down line)",
    )
    rel.add_argument("--reason", help="why the record is superseded (with --superseded-by)")

    rnw = sub.add_parser(
        "renew",
        help="renew this workspace's State claim on a lane (needs L9_CTO_STATE_BACKEND on)",
    )
    rnw.add_argument("--repo", required=True)
    rnw.add_argument("--campaign", required=True)
    rnw.add_argument("--cto-session", required=True)
    rnw.add_argument("--lane", required=True)

    exp = sub.add_parser(
        "expire",
        help="free the file reservations of dead lanes in a repository "
        "(needs L9_CTO_STATE_BACKEND on)",
    )
    exp.add_argument("--repo", required=True)
    exp.add_argument("--dry-run", action="store_true", help="name them and change nothing")

    rec = sub.add_parser("records", help="read a campaign's notices, decisions, verdicts, hold")
    rec.add_argument("--repo", required=True)
    rec.add_argument("--campaign", required=True)

    chk = sub.add_parser("check", help="overlaps with other campaigns and open PRs")
    chk.add_argument("--repo", required=True)
    chk.add_argument("--paths", nargs="+", required=True)
    chk.add_argument("--campaign")
    chk.add_argument("--role", help="owner role of the caller, to flag ownership mismatch")

    lab = sub.add_parser("label", help="add campaign:<C> and cto:<S> labels to a PR")
    lab.add_argument("--repo", required=True)
    lab.add_argument("--pr", type=int, required=True)
    lab.add_argument("--campaign", required=True)
    lab.add_argument("--cto-session", required=True)

    note = sub.add_parser("notice", help="record a notice and print CTO NOTICE texts")
    note.add_argument("--repo", required=True)
    note.add_argument("--campaign", required=True)
    note.add_argument("--cto-session", required=True)
    note.add_argument("--kind", choices=NOTICE_KINDS, required=True)
    note.add_argument("--paths", nargs="+", required=True)
    note.add_argument("--text", required=True)
    note.add_argument("--base")

    adp = sub.add_parser(
        "adopt", help="take this campaign's claim over from the session campaign.json records"
    )
    adp.add_argument("--repo", required=True)
    adp.add_argument("--campaign", required=True)
    adp.add_argument("--cto-session", required=True, help="the calling (successor) CTO session")
    adp.add_argument("--from", required=True, dest="from_session", help="the claim's current owner")
    adp.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="workspace holding .l9/cto-mode/campaign.json (default: cwd)",
    )
    rcl = sub.add_parser(
        "reclaim",
        help="take an orphaned claim over from an unreachable session (evidence + adoption)",
    )
    rcl.add_argument("--repo", required=True)
    rcl.add_argument("--campaign", required=True)
    rcl.add_argument("--cto-session", required=True, help="the calling (claimant) CTO session")
    rcl.add_argument(
        "--from", required=True, dest="from_session", help="the unreachable session holding it"
    )
    rcl.add_argument(
        "--unreachable-evidence",
        required=True,
        type=Path,
        help="file holding the verbatim get_session or REST not-found response",
    )
    rcl.add_argument("--evidence-source", required=True, choices=RECLAIM_EVIDENCE_SOURCES)
    rcl.add_argument(
        "--adoption-record",
        type=Path,
        help=f"{RECLAIM_ADOPTION_SCHEMA} JSON file: the master or operator directive",
    )
    adl = sub.add_parser(
        "adopt-lanes",
        help="move named lanes of the master's claim into this reporting CTO's campaign",
    )
    adl.add_argument("--repo", required=True)
    adl.add_argument("--campaign", required=True, help="the calling CTO's own campaign")
    adl.add_argument("--cto-session", required=True, help="the calling (reporting) CTO session")
    adl.add_argument("--from-campaign", required=True, help="the master's campaign")
    adl.add_argument("--lanes", nargs="+", required=True)
    adl.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="workspace holding .l9/cto-mode/campaign.json (default: cwd)",
    )
    gch = sub.add_parser(
        "gate-change",
        help="record a gate-change notice when the base branch's required gates grew",
    )
    gch.add_argument("--repo", required=True)
    gch.add_argument("--campaign", required=True)
    gch.add_argument("--cto-session", required=True)
    gch.add_argument("--base", default="main")
    gch.add_argument(
        "--state",
        type=Path,
        default=None,
        help=f"gate snapshot file (default: <cwd>/{GATES_REL})",
    )
    return parser


def _role_record(session: str) -> dict[str, Any] | None:
    import session_role  # noqa: PLC0415 - sibling module

    return session_role.read_role(session)


def _read_text(path: Path, what: str) -> str:
    try:
        return path.expanduser().read_text(encoding="utf-8")
    except OSError as exc:
        raise ClaimsError(f"unreadable {what} file {path}: {exc}") from exc


def _read_adoption(path: Path) -> Any:
    try:
        return json.loads(_read_text(path, "adoption record"))
    except json.JSONDecodeError as exc:
        raise ClaimsError(f"adoption record {path} is not JSON: {exc}") from exc


def main(argv: Sequence[str] | None = None, rest: Rest | None = None) -> int:
    args = _parser().parse_args(argv)
    client = rest or GhRest()
    choice = None
    no_issue = unread = ""
    if args.command in {"register", "release", "renew", "expire"}:
        # CTO-CLAIMS-STATE: lane claims go through State when the switch is on. Off, nothing
        # below changes and no backend field is added (switch-off parity).
        choice = claims_backend()
        if not cto_state_backend.switch_on():
            choice = None
    try:
        if choice is not None and choice.unavailable:
            # Switch on, State unreachable: no claim is taken, renewed or released anywhere
            # else. The registry comment is State's derived index, never a second authority.
            raise ClaimsError(
                f"STATE_REQUIRED {args.command}: State is the only claim authority while "
                f"{cto_state_backend.SWITCH_ENV} is on; {choice.line}. Stopped; no registry "
                "comment and no local claim was written."
            )
        if args.command not in READING_COMMANDS:
            known = refuse_removed_repo(
                (getattr(args, "workspace", None) or Path.cwd()).expanduser().resolve(),
                repo=args.repo,
                campaign=args.campaign,
                needs_state=args.command if choice is not None else None,
            )
            if args.command in OPENING_COMMANDS:
                try:
                    no_issue = no_new_issue(client, known, repo=args.repo, campaign=args.campaign)
                except ClaimsError as exc:
                    if choice is None or choice.store is None:
                        raise
                    unread = str(exc)  # the claim goes to State all the same
                if no_issue and (choice is None or choice.store is None):
                    raise ClaimsError(f"{no_issue}. Nothing was written")
        if choice is not None and choice.store is not None:
            try:
                result = _state_command(args, choice.store)
            except cto_state_backend.StateUnavailable as exc:
                raise ClaimsError(
                    f"STATE_REQUIRED {args.command}: {exc}. Stopped; the registry comment was "
                    "not written."
                ) from exc
            if unread:
                result["registry_error"] = unread
            elif no_issue:
                # The claim has its place in State; only the index other campaigns read is missing.
                result["registry_note"] = no_issue
                print(f"cto_claims: {no_issue}. The claim is recorded in State.", file=sys.stderr)
            else:
                _mirror_registry(client, args, result)
        elif args.command in {"renew", "expire"}:
            raise ClaimsError(
                f"{args.command} is a State claim operation; "
                + (choice.line if choice is not None else "L9_CTO_STATE_BACKEND is off")
            )
        elif args.command == "register":
            result = register(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                lane=args.lane,
                paths=args.paths,
                pr=args.pr,
                state=args.state,
                base=args.base,
            )
        elif args.command == "release":
            result = release(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                lane=args.lane,
                stood_down=_stood_down_args(args.stood_down, args.lane),
                superseded_by=args.superseded_by,
                reason=args.reason,
            )
        elif args.command == "records":
            result = read_records(client, repo=args.repo, campaign=args.campaign)
        elif args.command == "check":
            result = check(
                client, repo=args.repo, paths=args.paths, campaign=args.campaign, role=args.role
            )
        elif args.command == "adopt":
            result = adopt(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                from_session=args.from_session,
                campaign_record=load_campaign_record(args.workspace.expanduser().resolve()),
            )
        elif args.command == "reclaim":
            result = reclaim(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                from_session=args.from_session,
                evidence=_read_text(args.unreachable_evidence, "unreachable evidence"),
                evidence_source=args.evidence_source,
                adoption=(
                    None if args.adoption_record is None else _read_adoption(args.adoption_record)
                ),
            )
        elif args.command == "adopt-lanes":
            result = adopt_lanes(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                from_campaign=args.from_campaign,
                lanes=args.lanes,
                role_record=_role_record(args.cto_session),
                campaign_record=load_campaign_record(args.workspace.expanduser().resolve()),
            )
        elif args.command == "label":
            result = label(
                client,
                repo=args.repo,
                pr=args.pr,
                campaign=args.campaign,
                session=args.cto_session,
            )
        elif args.command == "gate-change":
            result = gate_change(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                base=args.base,
                state_path=args.state or Path.cwd() / GATES_REL,
            )
        else:
            result = notice(
                client,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                kind=args.kind,
                paths=args.paths,
                text=args.text,
                base=args.base,
            )
    except ClaimsError as exc:
        failed = _envelope(args.command, args.repo, status="error", error=str(exc))
        if choice is not None:
            failed["backend"] = choice.line
        print(json.dumps(failed))
        return 2
    if choice is not None:
        result["backend"] = choice.line
    print(json.dumps(result, indent=2, sort_keys=True))
    if args.command == "check":
        return {"clear": 0, "overlap": 1}.get(result["status"], 2)
    if args.command == "records":
        return {"ok": 0, "absent": 1}.get(result["status"], 2)
    if args.command == "gate-change":
        return 1 if result["status"] == "tightened" else 0
    return 0


def _mirror_registry(rest: Rest, args: argparse.Namespace, result: dict[str, Any]) -> None:
    """Project a State claim change onto the registry comment, the cross-campaign index.

    State holds the fenced claim; ``check`` (and every other campaign's ``check``) finds
    claims only through the registry comment, because State's consumer has no listing across
    campaign scopes. So a State ``register`` or ``release`` is mirrored there once State has
    committed it. A registry failure does not undo the State write: it is reported as
    ``registry_error`` so the overlap index is never silently stale.
    """
    if args.command in {"renew", "expire"}:  # neither changes this CTO's own registry comment
        return
    try:
        if args.command == "register":
            mirrored = register(
                rest,
                repo=args.repo,
                campaign=args.campaign,
                session=args.cto_session,
                lane=args.lane,
                paths=args.paths,
                pr=args.pr,
                state=args.state,
                base=args.base,
            )
        elif find_registry(rest, args.repo) is None:
            result["registry_note"] = f"{args.repo} has no registry issue to update"
            return
        else:
            lines = _stood_down_args(args.stood_down, args.lane)
            mirrored = {"released": []}
            for name in result["released"]:
                done = release(
                    rest,
                    repo=args.repo,
                    campaign=args.campaign,
                    session=args.cto_session,
                    lane=name,
                    stood_down={name: lines[name]} if name in lines else None,
                )
                mirrored["released"] += done["released"]
                mirrored["comment_id"] = done["comment_id"]
    except ClaimsError as exc:
        result["registry_error"] = str(exc)
        return
    result["registry"] = {
        key: mirrored[key] for key in ("issue", "comment_id", "released") if key in mirrored
    }


def _state_command(args: argparse.Namespace, store: Any) -> dict[str, Any]:
    workspace = Path.cwd()
    if args.command == "register":
        return register_state(
            store,
            workspace,
            repo=args.repo,
            campaign=args.campaign,
            session=args.cto_session,
            lane=args.lane,
            paths=args.paths,
            pr=args.pr,
            state=args.state,
            base=args.base,
            overlap_authorized=_overlap_args(getattr(args, "overlap_authorized", None) or []),
        )
    if args.command == "expire":
        return expire_lanes(store, repo=args.repo, dry_run=args.dry_run, now=_now)
    if args.command == "renew":
        return renew_state(store, workspace, repo=args.repo, campaign=args.campaign, lane=args.lane)
    return release_state(
        store,
        workspace,
        repo=args.repo,
        campaign=args.campaign,
        lane=args.lane,
        stood_down=_stood_down_args(args.stood_down, args.lane),
        superseded_by=args.superseded_by,
        reason=args.reason,
    )


def _overlap_args(values: Sequence[str]) -> dict[str, str]:
    """``CAMPAIGN=AUTHORISATION`` pairs; an empty authorisation is refused."""
    out: dict[str, str] = {}
    for value in values:
        campaign, sep, why = value.partition("=")
        if not sep or not campaign.strip() or not why.strip():
            raise ClaimsError(f"--overlap-authorized needs CAMPAIGN=AUTHORISATION, got {value!r}")
        out[campaign.strip()] = why.strip()
    return out


def _stood_down_args(values: Sequence[str], lane: str | None) -> dict[str, str]:
    """``LANE=LINE`` pairs; a bare line belongs to ``--lane``."""
    out: dict[str, str] = {}
    for value in values:
        if STOOD_DOWN.match(value):
            if lane is None:
                raise ClaimsError("a bare stood-down line needs --lane; use LANE=LINE")
            out[lane] = value
            continue
        name, sep, line = value.partition("=")
        if not sep or not name.strip():
            raise ClaimsError(f"--stood-down expects [LANE=]LINE, got {value[:80]!r}")
        out[name.strip()] = line
    return out


if __name__ == "__main__":
    raise SystemExit(main())

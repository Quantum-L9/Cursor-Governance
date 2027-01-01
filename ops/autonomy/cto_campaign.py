#!/usr/bin/env python3
"""CTO campaign state, check-in tick and operator-decision ledger.

A CTO session coordinating a swarm used to keep campaign state in scratchpad
prose and re-send all of it in every check-in prompt; superseded prompts kept
firing, every check-in rediscovered PR heads and CI from scratch, operator
questions were lost to worker restarts, and operator decisions lived in a
markdown file copied into child briefs by hand. This tool moves that state into
files and reduces each check-in to one command that prints only what changed.

Files (under <workspace>/.l9/cto-mode/, gitignored local state):

  campaign.json      l9.cto-campaign/v1   governance/cto-mode/schemas/campaign.schema.json
  decisions.json     l9.cto-decisions/v1  governance/cto-mode/schemas/decisions.schema.json
  tick-snapshot.json last observed PR state, the baseline the next tick diffs against

Commands:

  init                      create campaign.json
  pool set | pool show      record / show the agent pool; registering or launching a lane
                            needs --spec, the lane's pack spec published on origin (G27)
  lane set                  update one lane's state and PRs
  tick [--json]             observe every campaign PR over REST and print the delta
  tick --checkin-text       print the fixed check-in prompt (no network)
  tick --lane-matrix PATH   also report the LANE_MATRIX lane graph: ready / blocked
                            lanes (lane_graph.py; outside the PR delta digest)
  tick --pec-queue PATH     /lcto-pec: also report IDLE_CAPACITY when running PEC
                            containers < the host cap while lanes are READY, and each
                            waiting lane's recorded reason (optional consumer, PEC-VELOCITY)
  pec-fill --queue PATH     /lcto-pec: launch the READY lanes until running equals the
                            host cap (work-conserving; container exits refill too)
  decide ask|answer|pending|brief|show
  adopt --from S --cto-session N
                            record a CTO handoff: campaign.json's cto_session moves
                            from S to N and adopted_from records S, so N can then
                            take each registry claim over with `cto_claims.py adopt`
  repo remove|add --repo R --reason TEXT
                            take a repository off this campaign, or put it (back) on; only
                            the owning CTO may, and neither writes to the repository

Everything here is advisory. It never merges, pushes or publishes, holds no
lock (rules/96 E7/E8/E10), and every JSON output carries
"grants_permission": false. Merge readiness is pr_board.py's verdict, merge is
stack_safe_merge.py --run, and git plus the PR gates remain the enforcement.
Telemetry that cannot be read stays explicit as UNKNOWN; it is never coerced
into a state.

Exit codes: 0 success, 1 state or telemetry error, 2 usage.
"""

from __future__ import annotations

import argparse
import contextlib
import contextvars
import copy
import fcntl
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import campaign_pack  # noqa: E402 - sibling module (G27)
import consumer_registry  # noqa: E402 - sibling module (optional consumers, on request)
import cto_integrate  # noqa: E402 - sibling module (combined proof receipts)
import cto_memory_snapshot  # noqa: E402 - sibling module (MEM-CTO-SNAPSHOT)
import cto_state_backend  # noqa: E402 - sibling module (CTO-STATE-BACKEND)
import lane_graph  # noqa: E402 - sibling module, pure stdlib
import ledger_history  # noqa: E402 - sibling module, pure stdlib
import operator_time  # noqa: E402 - sibling module (A2: operator-facing time)

CAMPAIGN_SCHEMA = "l9.cto-campaign/v1"
DECISIONS_SCHEMA = "l9.cto-decisions/v1"
TICK_SCHEMA = "l9.cto-campaign-tick/v1"
SNAPSHOT_SCHEMA = "l9.cto-campaign-snapshot/v1"
TRAIN_SCHEMA = "l9.cto-train/v1"

STATE_REL = Path(".l9") / "cto-mode"
SCHEMA_DIR = _ROOT / "governance" / "cto-mode" / "schemas"
SCHEMA_FILES = {
    CAMPAIGN_SCHEMA: SCHEMA_DIR / "campaign.schema.json",
    DECISIONS_SCHEMA: SCHEMA_DIR / "decisions.schema.json",
}

# Lane B's classifier. Absent until that lane merges; tick degrades explicitly.
TRIAGE_TOOL = _HERE / "ci_triage.py"
TRIAGE_TIMEOUT_S = 120

DEFAULT_CADENCE_MIN = 10

#: The extension point behind `pec-fill` and `tick --pec-queue`, and the optional consumer
#: that normally provides it. Loaded only when one of the two is used.
FILL_POINT = "container-fill"
FILL_CONSUMER = "program-execution-autonomy-consumer"
POOL_STATES = (
    "unassigned",
    "assigned",
    "working",
    "question",
    "blocked",
    "ready-to-merge",
    "idle",
    "stood-down",
    "parked-on",
    "unknown",
)
#: Pool states whose agent may take a CTO ASSIGN. ``parked-on`` means the agent's PR is
#: published and waits only on merge (B9): that does not make the agent busy.
ASSIGNABLE_STATES = frozenset({"unassigned", "idle", "parked-on"})

POOL_REMINDER = (
    "pool: session status is MCP-only -- merge list_sessions(children: true) output "
    "with `cto_campaign.py pool show` before acting"
)


class CampaignError(RuntimeError):
    """State is missing, invalid or contradictory. Exit 1, never a guess."""


# --------------------------------------------------------------------------
# files


def now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def state_dir(workspace: Path) -> Path:
    return workspace / STATE_REL


def campaign_path(workspace: Path) -> Path:
    return state_dir(workspace) / "campaign.json"


def decisions_path(workspace: Path) -> Path:
    return state_dir(workspace) / "decisions.json"


def snapshot_path(workspace: Path) -> Path:
    return state_dir(workspace) / "tick-snapshot.json"


def default_train_path(workspace: Path) -> Path:
    return state_dir(workspace) / "train.json"


def _validator(schema_id: str) -> Any:
    from jsonschema import Draft202012Validator

    path = SCHEMA_FILES[schema_id]
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CampaignError(f"schema {path} unreadable: {exc}") from exc
    return Draft202012Validator(schema)


def validate(document: Any, schema_id: str) -> None:
    """Raise CampaignError naming every violation; nothing invalid is written or used."""
    errors = sorted(_validator(schema_id).iter_errors(document), key=lambda e: list(e.path))
    if errors:
        detail = "; ".join(
            f"{'/'.join(str(p) for p in err.path) or '<root>'}: {err.message}" for err in errors
        )
        raise CampaignError(f"{schema_id} invalid: {detail}")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise CampaignError(f"{path} unreadable: {exc}") from exc


def _write_json(path: Path, document: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_campaign(workspace: Path) -> dict[str, Any]:
    path = campaign_path(workspace)
    try:
        document = _read_json(path)
    except FileNotFoundError as exc:
        raise CampaignError(f"no campaign at {path}; run `cto_campaign.py init`") from exc
    validate(document, CAMPAIGN_SCHEMA)
    return document


def save_campaign(workspace: Path, document: dict[str, Any]) -> None:
    document["updated_at"] = now_iso()
    validate(document, CAMPAIGN_SCHEMA)
    _write_json(campaign_path(workspace), document)


def load_decisions(workspace: Path) -> dict[str, Any]:
    path = decisions_path(workspace)
    try:
        document = _read_json(path)
    except FileNotFoundError:
        return {"schema": DECISIONS_SCHEMA, "grants_permission": False, "decisions": []}
    validate(document, DECISIONS_SCHEMA)
    return document


def save_decisions(workspace: Path, document: dict[str, Any]) -> None:
    """Write the ledger stamped with this workspace's campaign (F-fpintel-02).

    A ledger already stamped for another campaign is refused, never restamped: the
    stamp is what lets a TRANSFER-PACKET refuse a foreign ledger.
    """
    if campaign_path(workspace).exists():
        owner = load_campaign(workspace)["campaign"]
        stamped = document.get("campaign")
        if stamped is not None and stamped != owner:
            raise CampaignError(
                f"decisions ledger belongs to campaign {stamped!r}, not {owner!r}; "
                "a ledger moves between campaigns only by `carry-from`"
            )
        document["campaign"] = owner
    validate(document, DECISIONS_SCHEMA)
    _write_json(decisions_path(workspace), document)


# --------------------------------------------------------------------------
# campaign + pool


def adopt_campaign(workspace: Path, *, from_session: str, cto_session: str) -> dict[str, Any]:
    """Record that ``cto_session`` takes this campaign over from ``from_session``.

    ``from_session`` must be the campaign's current CTO. Re-running the same
    adoption is a no-op; adopting from anyone else is refused. Only the local
    record changes: each registry claim moves with ``cto_claims.py adopt``.
    """
    if not from_session.strip() or not cto_session.strip():
        raise CampaignError("adopt needs --from and --cto-session")
    if same_session_id(from_session, cto_session):
        raise CampaignError(f"adopt --from {from_session} names the new CTO session itself")
    document = load_campaign(workspace)
    current = document["cto_session"]
    if same_session_id(current, cto_session) and same_session_id(
        str(document.get("adopted_from") or ""), from_session
    ):
        return document
    if not same_session_id(current, from_session):
        raise CampaignError(
            f"campaign {document['campaign']} is run by {current}, not {from_session}; "
            "a CTO adopts a campaign only from its current CTO"
        )
    # Recorded in the cross-session form the registry claim carries (CTO-CAMPAIGN-LEDGER).
    document["cto_session"] = canonical_session_id(cto_session)
    document["adopted_from"] = canonical_session_id(from_session)
    save_campaign(workspace, document)
    return document


def init_campaign(
    workspace: Path,
    *,
    campaign: str,
    cto_session: str,
    repos: Sequence[str],
    train: str | None,
    cadence_min: int,
    force: bool,
    decision_prefix: str | None = None,
) -> dict[str, Any]:
    path = campaign_path(workspace)
    if path.exists() and not force:
        raise CampaignError(f"{path} exists; pass --force to replace it")
    document: dict[str, Any] = {
        "schema": CAMPAIGN_SCHEMA,
        "grants_permission": False,
        "campaign": campaign,
        "cto_session": cto_session,
        "repos": list(dict.fromkeys(repos)),
        "pool": [],
        "train": train,
        "checkin": {"cadence_min": cadence_min, "last_tick_at": None, "last_digest": None},
        "updated_at": now_iso(),
    }
    if decision_prefix:
        document["decision_prefix"] = decision_prefix
    save_campaign(workspace, document)
    # F-fpintel-01: the ledger exists from init, so an export or packet without it is a
    # gap, never a campaign that simply asked nothing.
    if not decisions_path(workspace).exists():
        save_decisions(workspace, load_decisions(workspace))
    return document


def _answered(workspace: Path, decision_id: str) -> dict[str, Any]:
    decision = _find(load_decisions(workspace), decision_id)
    if decision is None or decision.get("state") != "answered":
        raise CampaignError(
            f"decision {decision_id} is not answered; a recorded rule must cite an answered ruling"
        )
    return decision


def set_merge_bar(
    workspace: Path, *, text: str, decision_id: str, repo: str | None = None
) -> dict[str, Any]:
    """Record the campaign's merge bar, or one repository's, citing the ruling that set it.

    FP-2 item 3: the packet rendered the standard audit bar for every campaign, so a
    campaign override (MC-A220) and the stricter Cursor-Governance / .github rule could
    not both travel.
    """
    if not text.strip():
        raise CampaignError("--text states the merge bar")
    _answered(workspace, decision_id)
    document = load_campaign(workspace)
    rule = {"text": text.strip(), "decision": decision_id}
    bars = document.setdefault("merge_bar", {})
    if repo:
        bars.setdefault("repos", {})[repo] = rule
    else:
        bars["default"] = rule
    save_campaign(workspace, document)
    return document["merge_bar"]


def bind_checkin(
    workspace: Path, *, kind: str, trigger_id: str, schedule: str | None = None
) -> dict[str, Any]:
    """Record the recurring check-in that wakes this campaign (FP-2 item 9)."""
    if kind not in ("create_trigger", "send_later"):
        raise CampaignError("--kind is create_trigger or send_later")
    if not trigger_id.strip():
        raise CampaignError("--id names the scheduled task")
    document = load_campaign(workspace)
    trigger: dict[str, Any] = {"kind": kind, "id": trigger_id.strip(), "bound_at": now_iso()}
    if schedule and schedule.strip():
        trigger["schedule"] = schedule.strip()
    document["checkin"]["trigger"] = trigger
    save_campaign(workspace, document)
    return trigger


def _require_owning_cto(document: Mapping[str, Any], action: str) -> str:
    """This session's id when it runs the campaign; refused otherwise, unknown included."""
    import session_role  # noqa: PLC0415 - sibling module

    owner = str(document["cto_session"])
    ids = (session_role.remote_session_id(), session_role.current_session_id())
    callers = [caller for caller in ids if caller]
    if not any(same_session_id(caller, owner) for caller in callers):
        raise CampaignError(
            f"NOT_CAMPAIGN_OWNER: campaign {document['campaign']} is run by {owner}, and this "
            f"session is {callers[0] if callers else 'unknown'}; only its CTO may {action}. "
            "Nothing was changed"
        )
    return callers[0]


def _repo_change(
    workspace: Path, document: Mapping[str, Any], *, action: str, repo: str, by: str, reason: str
) -> dict[str, Any]:
    """The decision ledger with a ``repo remove|add|home`` record appended; not saved here.

    The ledger is the one place this is kept: State carries it, and ``cto_claims.py`` refuses
    by it. The entry is a tombstone from the start (``retracted``). An answered decision would
    go into briefs and memory as the operator's own words, and nobody could release a hold,
    answer or supersede with this one.
    """
    claims = _claims()
    ledger = load_decisions(workspace)
    prefix = str(document.get("decision_prefix") or "")
    taken = {d["id"] for d in ledger["decisions"]}
    number = 1
    while f"{prefix}{claims.REPO_CHANGE_ID}{number}" in taken:
        number += 1
    at = now_iso()
    ledger["decisions"].append(
        {
            "id": f"{prefix}{claims.REPO_CHANGE_ID}{number}",
            "asked_at": at,
            "question": f"Repository change {number}, recorded by the CTO: {action} {repo}",
            "options": [{"key": claims.REPO_CHANGE_KEYS[action], "text": repo}],
            "recommended": None,
            "state": "retracted",
            "answer": None,
            "answered_at": None,
            "supersedes": None,
            "note": f"by {by}",
            "retracted_at": at,
            "retracted_reason": reason,
        }
    )
    validate(ledger, DECISIONS_SCHEMA)
    return ledger


def _save_repo_change(workspace: Path, document: dict[str, Any], ledger: dict[str, Any]) -> None:
    """Save a repository change: its record first, then the list. Neither stands alone.

    A list that changed without its record would hide the removal from ``cto_claims.py``. So
    nothing changes when the record cannot be saved, and the record goes when the list cannot.
    """
    before = load_decisions(workspace)
    save_decisions(workspace, ledger)
    try:
        save_campaign(workspace, document)
    except BaseException:
        save_decisions(workspace, before)
        raise


def _open_tracked_prs(workspace: Path, document: dict[str, Any], repo: str) -> list[str]:
    """The campaign's PRs in ``repo`` not proven closed; an unreadable one is an error."""
    train, _ = load_train(workspace, document)
    found: list[str] = []
    for pr_repo, number in campaign_prs(document, train):
        if pr_repo.casefold() != repo.casefold():
            continue
        state = str(fetch_pull(pr_repo, number)["state"])
        if state not in ("merged", "closed"):
            found.append(f"#{number} ({state})")
    return found


def _active_claims(record: Mapping[str, Any], campaign: str, repo: str) -> set[str]:
    """This campaign's lanes that still claim ``repo``.

    Switch off, the registry comment decides. Switch on, State does: every reservation in the
    repository, and every lane the comment shows live unless State has it released (an expired
    lane stays live in the comment, which only the lane's own CTO edits).
    """
    claims = _claims()
    lanes = {
        str(lane["lane"]) for lane in record["lanes"] or [] if lane["state"] in claims.LIVE_STATES
    }
    if not cto_state_backend.switch_on():
        return lanes
    choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
    try:
        store = choice.require()
        for lane in sorted(lanes):
            held = store.read(
                cto_state_backend.campaign_scope(campaign), cto_state_backend.lane_object(lane)
            )
            claim = ((held or {}).get("payload") or {}).get("claim") or {}
            if claim.get("state") == "released":
                lanes.discard(lane)
        found = store.read(
            cto_state_backend.repo_scope(repo), cto_state_backend.RESERVATIONS_OBJECT
        )
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required("repo", exc)) from exc
    rows = ((found or {}).get("payload") or {}).get("reservations") or []
    lanes.update(str(row["lane"]) for row in rows if row.get("campaign") == campaign)
    return lanes


def remove_repo(workspace: Path, *, repo: str, reason: str) -> dict[str, Any]:
    """Take ``repo`` off this campaign; afterwards no campaign tool writes to it.

    GitHub is only read here: the repository keeps every record it has, and the result names
    its registry issue. Refused, with nothing changed, when anything about the repository's
    pull requests or claims is open or cannot be read.
    """
    if not reason.strip():
        raise CampaignError("--reason states why the repository leaves the campaign")
    document = load_campaign(workspace)
    by = _require_owning_cto(document, "remove a repository")
    campaign = str(document["campaign"])
    # GitHub ignores case, so every spelling on the list is the one repository.
    listed = [r for r in document["repos"] if r.casefold() == repo.casefold()]
    kept = [r for r in document["repos"] if r not in listed]
    if not listed:
        raise CampaignError(
            f"REPO_NOT_LISTED: {repo} is not on campaign {campaign} "
            f"({', '.join(document['repos'])}). Nothing was changed"
        )
    if not kept:
        raise CampaignError(
            f"LAST_REPO: {listed[0]} is the only repository of campaign {campaign}; "
            "a campaign has at least one. Nothing was changed"
        )
    home = _claims().home_repo(document["repos"])
    if home in listed:
        raise CampaignError(
            f"REPO_IS_HOME: {home} is the home repository of campaign {campaign}: its decisions "
            "and its HOLD are kept there. Name another one first with "
            f"`cto_campaign.py repo home --repo {kept[0]} --reason <why>`. Nothing was changed"
        )
    open_prs = _open_tracked_prs(workspace, document, repo)
    if open_prs:
        raise CampaignError(
            f"REPO_HAS_OPEN_PR: {listed[0]} still has {', '.join(open_prs)}; merge or close each "
            "first. Nothing was changed"
        )
    active: set[str] = set()
    issue = comment = None
    for spelling in listed:
        record = _claims().read_records(registry_rest(), repo=spelling, campaign=campaign)
        if record["status"] == "unknown":
            raise CampaignError(
                f"REPO_CLAIMS_UNKNOWN: the claims in {spelling} cannot be read "
                f"({record.get('reason')}). Nothing was changed"
            )
        if _claims().hold_state(record)[0] == "held":
            raise CampaignError(
                f"REPO_HAS_HOLD: a HOLD of campaign {campaign} stands in {spelling}, and would be "
                "lost with it; release it with `cto_campaign.py release --decision <id>` first. "
                "Nothing was changed"
            )
        active |= _active_claims(record, campaign, spelling)
        issue = issue or record.get("registry_issue")
        comment = comment or record.get("comment_id")
    if active:
        raise CampaignError(
            f"REPO_HAS_ACTIVE_CLAIM: lane(s) {', '.join(sorted(active))} still claim {listed[0]}; "
            "release each with `cto_claims.py release` first. Nothing was changed"
        )
    ledger = _repo_change(
        workspace, document, action="remove", repo=listed[0], by=by, reason=reason.strip()
    )
    document["repos"] = kept
    _save_repo_change(workspace, document, ledger)
    return {
        "campaign": campaign,
        "removed": listed[0],
        "reason": reason.strip(),
        "decision": ledger["decisions"][-1]["id"],
        "repos": kept,
        "registry_issue": issue,
        "registry_issue_url": f"https://github.com/{listed[0]}/issues/{issue}" if issue else None,
        "registry_comment": comment,
    }


def add_repo(workspace: Path, *, repo: str, reason: str) -> dict[str, Any]:
    """Put ``repo`` on this campaign: the one step that brings a removed repository back."""
    if not reason.strip():
        raise CampaignError("--reason states why the repository joins the campaign")
    document = load_campaign(workspace)
    by = _require_owning_cto(document, "add a repository")
    if any(r.casefold() == repo.casefold() for r in document["repos"]):
        raise CampaignError(
            f"REPO_ALREADY_LISTED: {repo} is on campaign {document['campaign']}. "
            "Nothing was changed"
        )
    document["repos"] = [*document["repos"], repo]
    validate(document, CAMPAIGN_SCHEMA)
    ledger = _repo_change(
        workspace, document, action="add", repo=repo, by=by, reason=reason.strip()
    )
    _save_repo_change(workspace, document, ledger)
    return {
        "campaign": document["campaign"],
        "added": repo,
        "reason": reason.strip(),
        "decision": ledger["decisions"][-1]["id"],
        "repos": document["repos"],
    }


def set_home_repo(workspace: Path, *, repo: str, reason: str) -> dict[str, Any]:
    """Make a listed repository the campaign's home: the first on the list.

    The decisions and the pool are mirrored there at once, and a HOLD that stands in any
    repository on the list is set there too. What the former home holds stays as it is, and
    its HOLD still counts until it is released.
    """
    if not reason.strip():
        raise CampaignError("--reason states why this repository is the campaign's home")
    document = load_campaign(workspace)
    by = _require_owning_cto(document, "name its home repository")
    campaign, repos = str(document["campaign"]), list(document["repos"])
    found = next((r for r in repos if r.casefold() == repo.casefold()), None)
    if found is None:
        raise CampaignError(
            f"REPO_NOT_LISTED: {repo} is not on campaign {campaign} ({', '.join(repos)}). "
            "Nothing was changed"
        )
    claims, client = _claims(), registry_rest()
    holds = {
        r: claims.hold_state(claims.read_records(client, repo=r, campaign=campaign)) for r in repos
    }
    unread = [f"{r}: {detail}" for r, (state, detail) in holds.items() if state == "unknown"]
    if unread:
        raise CampaignError(
            f"CAMPAIGN_HOLD_UNKNOWN: {'; '.join(unread)}. A HOLD must not be lost by this. "
            "Nothing was changed"
        )
    ledger = _repo_change(
        workspace, document, action="home", repo=found, by=by, reason=reason.strip()
    )
    document["repos"] = [found, *(r for r in repos if r != found)]
    _save_repo_change(workspace, document, ledger)
    push_ledger(workspace, client)
    held = any(state == "held" for state, _detail in holds.values())
    if held:
        set_campaign_hold(workspace, held=True, decision_id=None)
    return {
        "campaign": campaign,
        "home": found,
        "former_home": repos[0],
        "held": held,
        "reason": reason.strip(),
        "decision": ledger["decisions"][-1]["id"],
        "repos": document["repos"],
    }


def home_line(document: Mapping[str, Any]) -> str:
    """Which repository is the campaign's home, and how another one is named."""
    repos = document["repos"]
    line = f"home repository: {_claims().home_repo(repos)}"
    if len(repos) > 1:
        line += (
            f" (the first of {len(repos)} on the list; `repo home --repo <r> --reason <why>` "
            "names another)"
        )
    return line


#: Said after ``init``: the launch gate refuses a campaign that has no home record.
HOME_RECORD_STEP = "before the first launch: `decide push` creates its registry record there"


def carry_campaign(
    workspace: Path,
    *,
    source: Path,
    campaign: str,
    cto_session: str,
    force: bool = False,
    home_repo: str | None = None,
) -> dict[str, Any]:
    """Re-initialize under a new campaign id, carrying an exported campaign's state.

    FP-2 item 7 (MC-A340): when the prior claim belongs to another account, a successor
    never adopts it (Founder rule). It starts a new campaign id here, carries the pool,
    repos, merge bar, auditors and decisions forward, and records where they came from
    (``carried_from``, with each source file's sha256). The new id has no registry claim
    until this session writes one, so nothing of the prior account's record is taken over.
    """
    path = campaign_path(workspace)
    if path.exists() and not force:
        raise CampaignError(f"{path} exists; pass --force to replace it")
    prior_path = source / "campaign.json"
    if not prior_path.is_file():
        raise CampaignError(f"no campaign.json in {source}")
    prior = _read_json(prior_path)
    validate(prior, CAMPAIGN_SCHEMA)
    if prior["campaign"] == campaign:
        raise CampaignError(
            f"carry under a new campaign id, not {campaign!r}: the prior id stays the prior "
            "account's (Founder rule: no adoption across accounts)"
        )
    sources = {"campaign.json": hashlib.sha256(prior_path.read_bytes()).hexdigest()}
    document: dict[str, Any] = {
        "schema": CAMPAIGN_SCHEMA,
        "grants_permission": False,
        "campaign": campaign,
        "cto_session": cto_session,
        "repos": _home_first(prior["repos"], home_repo),
        "pool": json.loads(json.dumps(prior.get("pool") or [])),
        "train": prior.get("train"),
        "checkin": {
            "cadence_min": prior["checkin"]["cadence_min"],
            "last_tick_at": None,
            "last_digest": None,
        },
        "updated_at": now_iso(),
    }
    for key in ("decision_prefix", "merge_bar"):
        if prior.get(key):
            document[key] = json.loads(json.dumps(prior[key]))
    decisions_file = source / "decisions.json"
    if decisions_file.is_file():
        carried = _read_json(decisions_file)
        validate(carried, DECISIONS_SCHEMA)
        sources["decisions.json"] = hashlib.sha256(decisions_file.read_bytes()).hexdigest()
        carried_from = carried.pop("campaign", None)
        if carried_from is not None and carried_from != prior["campaign"]:
            raise CampaignError(
                f"{decisions_file} belongs to campaign {carried_from!r}, "
                f"not the carried campaign {prior['campaign']!r}"
            )
    else:
        carried = {"schema": DECISIONS_SCHEMA, "grants_permission": False, "decisions": []}
    auditors_file = source / AUDITORS_FILE
    if auditors_file.is_file():
        auditors = _read_json(auditors_file)
        if not isinstance(auditors, dict) or auditors.get("schema") != AUDITORS_SCHEMA:
            raise CampaignError(f"{auditors_file} is not a {AUDITORS_SCHEMA} document")
        sources[AUDITORS_FILE] = hashlib.sha256(auditors_file.read_bytes()).hexdigest()
        _write_json(auditors_path(workspace), auditors)
    document["carried_from"] = {
        "campaign": prior["campaign"],
        "cto_session": prior["cto_session"],
        "at": now_iso(),
        "sources": sources,
    }
    save_campaign(workspace, document)
    save_decisions(workspace, carried)
    return document


#: Pool states that launch a lane: entering one needs the lane's published spec (G27).
LAUNCH_STATES = frozenset({"assigned", "working"})


def _published_spec(
    workspace: Path, spec: str, origin: campaign_pack.OriginClient | None
) -> dict[str, str]:
    """The spec's published ``repo/path/commit``, or CampaignError naming why it is not.

    ``spec`` is a path in this checkout, or the citation ``<owner>/<repo>:<path>@<sha>`` of a
    spec pushed on a pending PR's branch that this checkout does not hold (B9, G27): the
    same origin check applies, so an unpushed spec is still refused.
    """
    client = origin or campaign_pack.GhRestOrigin()
    cited = campaign_pack.parse_ref(spec)
    result = (
        campaign_pack.check(*cited, client)
        if cited is not None
        else campaign_pack.resolve(spec, workspace=workspace, client=client)
    )
    if isinstance(result, campaign_pack.Unpublished):
        raise CampaignError(
            f"lane spec {spec!r} is not published on origin ({result.reason}: {result.detail}); "
            "commit and push the pack spec before registering or launching the lane (G27)"
        )
    return result.to_dict()


def _require_spec(entry: dict[str, Any]) -> None:
    """A lane is registered or launched only against a published spec (G27).

    The one exception is a planned assignment (#1446, CL8): under SPEC-IN-PR the spec rides
    the lane's own PR, which does not exist at launch. An entry that records the launch brief
    (``assignment.brief_sha256``) may sit in an open-work state with its spec unpublished.
    It is never represented as published: ``spec`` stays absent, ``assignment.spec_state`` is
    ``unpublished``, and every qualification and ready check still requires the bound spec.
    """
    if entry.get("lane") and not entry.get("spec"):
        if _planned_assignment(entry) and entry.get("state") in OPEN_WORK_STATES:
            return
        raise CampaignError(
            f"lane {entry['lane']!r} has no published pack spec; pass --spec <path> with the "
            "lane's spec committed and pushed (G27), or record the planned assignment at launch "
            "with --brief-sha256 (state assigned, spec unpublished)"
        )


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
#: The line a lane spec carries to name the brief it implements (#1446, CL8).
_SPEC_BRIEF_LINE = re.compile(r"^[\s>*-]*`?Brief-SHA256:\s*`?([0-9a-f]{64})`?\s*$", re.MULTILINE)


def _planned_assignment(entry: dict[str, Any]) -> bool:
    assignment = entry.get("assignment")
    return isinstance(assignment, dict) and bool(assignment.get("brief_sha256"))


def declared_brief(spec_text: str) -> str | None:
    """The ``Brief-SHA256:`` digest a lane spec declares, or None when it declares none."""
    found = _SPEC_BRIEF_LINE.findall(spec_text)
    return found[-1] if found else None


SpecReader = Callable[[Path, dict[str, str]], "bytes | None"]


def read_published_spec(workspace: Path, spec: dict[str, str]) -> bytes | None:
    """The spec's bytes at its published commit: this checkout first, then origin over REST.

    None when neither can read it; the caller records the digest as unresolved.
    """
    shown = subprocess.run(
        ["git", "show", f"{spec['commit']}:{spec['path']}"],
        cwd=workspace,
        capture_output=True,
        check=False,
    )
    if shown.returncode == 0:
        return shown.stdout
    import base64  # noqa: PLC0415 - only on the REST fallback

    try:
        body = _gh_api(f"repos/{spec['repo']}/contents/{spec['path']}?ref={spec['commit']}")
    except CampaignError:
        return None
    if not isinstance(body, dict) or body.get("encoding") != "base64":
        return None
    try:
        return base64.b64decode(str(body.get("content") or ""))
    except ValueError:
        return None


def _bind_assignment_spec(
    workspace: Path, entry: dict[str, Any], reader: SpecReader | None
) -> None:
    """Bind the published spec to the planned assignment and compare it with the brief."""
    assignment = entry["assignment"]
    for key in ("spec_sha256", "spec_brief_sha256", "reconciled"):
        assignment.pop(key, None)
    assignment["spec_state"] = "published"
    assignment["spec_bound_at"] = now_iso()
    content = (reader or read_published_spec)(workspace, entry["spec"])
    if content is None:
        assignment["spec_digest"] = "unreadable"
        return
    assignment["spec_digest"] = "read"
    assignment["spec_sha256"] = hashlib.sha256(content).hexdigest()
    declared = declared_brief(content.decode("utf-8", errors="replace"))
    if declared:
        assignment["spec_brief_sha256"] = declared


def assignment_findings(entry: dict[str, Any]) -> list[str]:
    """Why a planned assignment may not be called ready, or [] (#1446, CL8; G27 unchanged)."""
    if not _planned_assignment(entry):
        return []
    assignment = entry["assignment"]
    lane = entry.get("lane") or "-"
    if not entry.get("spec") or assignment.get("spec_state") != "published":
        return [
            f"LANE_SPEC_UNPUBLISHED: lane {lane} is assigned on brief "
            f"{assignment['brief_sha256'][:12]} but no published spec is bound (G27)"
        ]
    if assignment.get("spec_digest") != "read":
        return [
            f"LANE_SPEC_UNREADABLE: lane {lane}: the bound spec "
            f"{entry['spec']['path']}@{entry['spec']['commit'][:12]} could not be read, so its "
            "agreement with the brief is unresolved"
        ]
    declared = assignment.get("spec_brief_sha256")
    if declared == assignment["brief_sha256"]:
        return []
    reconciled = assignment.get("reconciled")
    if isinstance(reconciled, dict) and reconciled.get("spec_sha256") == assignment.get(
        "spec_sha256"
    ):
        return []
    return [
        f"LANE_SPEC_DIVERGES: lane {lane}: the published spec "
        f"{entry['spec']['path']}@{entry['spec']['commit'][:12]} declares brief "
        f"{(declared or 'none')[:12]}, the assignment was launched on brief "
        f"{assignment['brief_sha256'][:12]}; reconcile with `pool set --reconcile-brief "
        "<reason>` before ready-to-merge"
    ]


#: FP-2 item 1: a pool entry's PR is a bare number (in the entry's repo) or ``owner/name#n``,
#: so one agent or lane can hold PRs in several repositories.
_PR_REF = re.compile(r"^([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#([1-9][0-9]*)$")


def parse_pr_ref(raw: str | int) -> int | str:
    """A ``--pr`` value as stored: an int, or a normalized ``owner/name#n`` string."""
    if isinstance(raw, int):
        if raw < 1:
            raise CampaignError(f"PR number must be positive, not {raw}")
        return raw
    text = str(raw).strip()
    if text.isdigit():
        return parse_pr_ref(int(text))
    match = _PR_REF.match(text)
    if match is None:
        raise CampaignError(f"PR must be a number or owner/name#n, not {raw!r}")
    return f"{match.group(1)}#{int(match.group(2))}"


def _qualified_prs(
    entry: dict[str, Any], document: dict[str, Any], raws: Sequence[int | str]
) -> list[int | str]:
    """C6: PRs as stored, each with its repository (``owner/name#n``) whenever it is known.

    A bare number is stored qualified with the entry's repo or the campaign's only one. When
    neither is known (a multi-repo campaign, no ``--repo``) it stays bare and the tick names it
    UNPLACED every tick until its repository is recorded (FP-2 item 1, MC-A344): it is never
    observed against a guessed repository."""
    home = entry.get("repo") or _single_repo(document)
    out: list[int | str] = []
    for raw in raws:
        ref = parse_pr_ref(raw)
        out.append(f"{home}#{ref}" if isinstance(ref, int) and home else ref)
    return list(dict.fromkeys(out))


def entry_pr_refs(entry: dict[str, Any], single: str | None) -> list[tuple[str | None, int]]:
    """``(repo, number)`` for each PR an entry holds; repo is None when it cannot be known."""
    refs: list[tuple[str | None, int]] = []
    for item in entry.get("prs") or []:
        if isinstance(item, str):
            match = _PR_REF.match(item)
            if match is not None:
                refs.append((match.group(1), int(match.group(2))))
            continue
        refs.append((entry.get("repo") or single, int(item)))
    return refs


def entry_pr_keys(entry: dict[str, Any], single: str | None) -> list[str]:
    """``owner/name#n`` for each PR an entry holds; ``?#n`` when its repo is unknown."""
    return [f"{repo or '?'}#{number}" for repo, number in entry_pr_refs(entry, single)]


def _single_repo(document: dict[str, Any]) -> str | None:
    repos = document.get("repos") or []
    return repos[0] if len(repos) == 1 else None


def lane_ready_findings(document: dict[str, Any], repo: str, pr: int) -> list[str]:
    """Findings for the pool entries that hold ``repo#pr``; [] when none does."""
    findings: list[str] = []
    single = _single_repo(document)
    for entry in document.get("pool") or []:
        held = [
            (entry_repo, number)
            for entry_repo, number in entry_pr_refs(entry, single)
            if number == pr and (not entry_repo or entry_repo.lower() == repo.lower())
        ]
        if held:
            findings.extend(assignment_findings(entry))
    return findings


def _require_resulting_lane(
    entry: dict[str, Any],
    *,
    single: str | None = None,
    observer: Callable[[str, int], dict[str, Any]] | None = None,
) -> list[dict[str, str]] | None:
    """The entry after the edit, not the flags that were passed.

    Clearing ``--lane`` on an entry that stays ``assigned`` or ``working`` used to skip
    the check, because the flag is empty and no new state was supplied. A launched entry
    must still hold a lane and that lane's published spec.

    A finished lane may stand down without a published spec when its PRs prove it finished
    (``_stand_down_on_merged_prs``): a lane whose spec lived only in PR bodies otherwise
    stayed ``working`` after every PR merged. That case returns the merged PRs it observed;
    every other case returns None.
    """
    if entry.get("state") in LAUNCH_STATES and not entry.get("lane"):
        raise CampaignError(
            f"state {entry['state']!r} launches a lane, but the entry has none; "
            "pass --lane with --spec, or leave the launch state before clearing the lane (G27)"
        )
    if entry.get("state") == "stood-down" and entry.get("lane") and not entry.get("spec"):
        return _stand_down_on_merged_prs(entry, single=single, observer=observer)
    if entry.get("lane") or entry.get("state") in LAUNCH_STATES:
        _require_spec(entry)
    return None


def _stand_down_on_merged_prs(
    entry: dict[str, Any],
    *,
    single: str | None,
    observer: Callable[[str, int], dict[str, Any]] | None,
) -> list[dict[str, str]]:
    """The merged PRs a lane with no published spec stands down on, or CampaignError (G27).

    G27 guards launching work against an unpublished spec. Standing down launches nothing,
    so the evidence it needs is that the lane finished: every PR the entry holds is observed
    merged now. No PRs, a PR with no known repository, or any PR not merged (open, closed
    unmerged, or unreadable) refuses, naming each one: unknown is never read as merged.

    The evidence is returned and reported, not stored: the entry already holds its PRs and
    GitHub stays authoritative for whether they merged, and the pool entry schema (which
    State's catalog admits by digest) is unchanged.
    """
    refs = entry_pr_refs(entry, single)
    if not refs:
        raise CampaignError(
            f"lane {entry['lane']!r} has no published pack spec and no PRs to stand down on; "
            "pass --pr with its merged PRs, or --spec (G27)"
        )
    look = observer or observe
    merged: list[dict[str, str]] = []
    gaps: list[str] = []
    for repo, number in refs:
        if repo is None:
            gaps.append(f"#{number} has no repository (record it as owner/name#n)")
            continue
        obs = look(repo, number)
        if obs.get("state") != "merged":
            gaps.append(f"{repo}#{number} is {obs.get('state') or 'unknown'}, not merged")
            continue
        commit = str(obs.get("merge_commit") or "")
        merged.append({"pr": f"{repo}#{number}", "merge_commit": commit})
    if gaps:
        raise CampaignError(
            f"lane {entry['lane']!r} cannot stand down without a published spec until every PR "
            f"has merged: {'; '.join(gaps)} (G27)"
        )
    return merged


def pool_set(
    workspace: Path,
    *,
    agent: str,
    session: str | None,
    lane: str | None,
    state: str | None,
    prs: Sequence[int | str] | None,
    repo: str | None,
    decisions: Sequence[str] | None = None,
    spec: str | None = None,
    origin: campaign_pack.OriginClient | None = None,
    parked_on: int | None = None,
    introduces_invariant: str | None = None,
    brief_sha256: str | None = None,
    reconcile_brief: str | None = None,
    spec_reader: SpecReader | None = None,
    queue: Sequence[str] | None = None,
    observer: Callable[[str, int], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Upsert one pool entry by agent; fields not given keep their value.

    ``brief_sha256`` records the planned assignment at launch (#1446, CL8): the brief's
    digest, state ``assigned`` and ``spec_state: unpublished``. A later ``spec`` binds the
    published spec, records its digest and the brief it declares (``Brief-SHA256:``), and
    ``assignment_findings`` reports a divergence until ``reconcile_brief`` records why the
    published spec stands in for the brief.

    ``parked_on`` records the state ``parked-on <pr>`` (B9): the agent's PR waits only on
    merge, so the agent counts toward ASSIGN eligibility. ``introduces_invariant`` names a
    repo-wide invariant the lane introduces (item 13); ``tick`` then asks the CTO to
    serialize the lane or pre-apply the invariant to its siblings.

    Registering a lane (``lane``) or launching it (a ``LAUNCH_STATES`` state) needs the lane's
    pack spec published on origin: ``spec`` names it and is resolved here, or the entry already
    records one for the same lane. A lane change drops a spec recorded for the old lane.
    """
    document = load_campaign(workspace)
    entry = next((e for e in document["pool"] if e["agent"] == agent), None)
    if entry is None:
        if not session:
            raise CampaignError(f"new pool agent {agent!r} needs --session")
        entry = {"agent": agent, "session": session, "lane": None, "state": "unassigned", "prs": []}
        document["pool"].append(entry)
    if session:
        entry["session"] = session
    if lane is not None:
        if (lane or None) != entry["lane"]:
            entry.pop("spec", None)
            entry.pop("assignment", None)
        entry["lane"] = lane or None
    if brief_sha256 is not None:
        digest = brief_sha256.strip().lower()
        if not _SHA256.match(digest):
            raise CampaignError(
                f"--brief-sha256 must be 64 lowercase hex digits, not {brief_sha256!r}"
            )
        if not entry.get("lane"):
            raise CampaignError("--brief-sha256 records a lane's planned assignment; pass --lane")
        entry["assignment"] = {
            "brief_sha256": digest,
            "assigned_at": now_iso(),
            "spec_state": "unpublished",
        }
        if state is None and entry.get("state") not in OPEN_WORK_STATES:
            state = "assigned"
    if parked_on is not None:
        if state not in (None, "parked-on"):
            raise CampaignError(f"--parked-on sets state parked-on, not {state!r}")
        state = "parked-on"
    if state is not None:
        entry["state"] = state
    if entry["state"] == "parked-on":
        if parked_on is not None:
            entry["parked_on"] = parked_on
        if not entry.get("parked_on"):
            raise CampaignError("state parked-on needs --parked-on <pr>, the PR it waits on")
    else:
        entry.pop("parked_on", None)
    if introduces_invariant is not None:
        if introduces_invariant.strip():
            entry["introduces_invariant"] = introduces_invariant.strip()
        else:
            entry.pop("introduces_invariant", None)
    if spec is not None:
        entry["spec"] = _published_spec(workspace, spec, origin)
        if _planned_assignment(entry):
            _bind_assignment_spec(workspace, entry, spec_reader)
    if reconcile_brief is not None:
        if not _planned_assignment(entry) or entry["assignment"].get("spec_state") != "published":
            raise CampaignError(
                "--reconcile-brief needs a planned assignment with its published spec bound"
            )
        if entry["assignment"].get("spec_digest") != "read":
            raise CampaignError("the bound spec could not be read; nothing to reconcile against")
        if not reconcile_brief.strip():
            raise CampaignError("--reconcile-brief needs the reason the spec stands for the brief")
        entry["assignment"]["reconciled"] = {
            "reason": reconcile_brief.strip(),
            "spec_sha256": entry["assignment"]["spec_sha256"],
            "at": now_iso(),
        }
    if repo is not None:
        entry["repo"] = repo
    if prs is not None:
        entry["prs"] = _qualified_prs(entry, document, prs)
    stood_down_on = _require_resulting_lane(entry, single=_single_repo(document), observer=observer)
    if decisions is not None:
        entry["decisions"] = _decision_ids(decisions)
    if queue is not None:
        # FP-2 item 2: the lanes this agent takes next, in order; an empty list clears it.
        lanes = [q.strip() for q in queue if q.strip()]
        if entry.get("lane") in lanes:
            raise CampaignError(f"lane {entry['lane']!r} is current, not queued")
        if lanes:
            entry["queue"] = list(dict.fromkeys(lanes))
        else:
            entry.pop("queue", None)
    save_campaign(workspace, document)
    if stood_down_on is not None:
        # Reported with the result, never stored: GitHub stays authoritative for the merges.
        return {**entry, "stood_down_on": stood_down_on}
    return entry


def lane_set(
    workspace: Path,
    *,
    lane: str,
    state: str | None,
    prs: Sequence[int | str] | None,
    add_prs: Sequence[int | str],
    decisions: Sequence[str] | None = None,
) -> dict[str, Any]:
    document = load_campaign(workspace)
    entry = lane_entry(document, lane)
    if state is not None:
        entry["state"] = state
        if state in LAUNCH_STATES:
            _require_spec(entry)
    if prs is not None:
        entry["prs"] = _qualified_prs(entry, document, prs)
    if add_prs:
        entry["prs"] = _qualified_prs(entry, document, [*entry["prs"], *add_prs])
    if decisions is not None:
        entry["decisions"] = _decision_ids(decisions)
    save_campaign(workspace, document)
    return entry


def _decision_ids(raw: Sequence[str]) -> list[str]:
    """Decision ids in the given order, once each. Comma lists are split."""
    ids = [part.strip() for item in raw for part in item.split(",")]
    if any(not i for i in ids):
        raise CampaignError(f"empty decision id in {list(raw)}")
    return list(dict.fromkeys(ids))


def lane_entry(document: dict[str, Any], lane: str) -> dict[str, Any]:
    matches = [e for e in document["pool"] if e["lane"] == lane]
    if not matches:
        raise CampaignError(f"no pool agent holds lane {lane!r}; assign it with `pool set`")
    if len(matches) > 1:
        agents = ", ".join(e["agent"] for e in matches)
        raise CampaignError(f"lane {lane!r} is held by several agents ({agents}); use `pool set`")
    return matches[0]


def render_pool(document: dict[str, Any]) -> str:
    lines = [f"campaign {document['campaign']} (cto {document['cto_session']})"]
    if not document["pool"]:
        lines.append("pool: empty")
    for entry in document["pool"]:
        prs = ",".join(n if isinstance(n, str) else f"#{n}" for n in entry["prs"]) or "-"
        state = entry["state"]
        if state == "parked-on":
            state = f"parked-on #{entry.get('parked_on')}"
        assignable = "  assignable" if assignable_entry(entry) else ""
        spec_note = ""
        if _planned_assignment(entry):
            assignment = entry["assignment"]
            spec_note = f"  spec={assignment.get('spec_state')}"
            spec_note += f"  brief={assignment['brief_sha256'][:12]}"
            findings = assignment_findings(entry)
            if entry.get("spec") and findings:
                spec_note += "  " + findings[0].split(":", 1)[0]
        lines.append(
            f"  {entry['agent']}  lane={entry['lane'] or '-'}  state={state}  "
            f"prs={prs}  session={entry['session']}{spec_note}{assignable}"
        )
    return "\n".join(lines)


def assignable_entry(entry: dict[str, Any]) -> bool:
    """True when the agent may take a CTO ASSIGN now (B9: parked-on counts)."""
    return entry.get("state") in ASSIGNABLE_STATES


def inventory_branch_states(inventory: dict[str, Any]) -> dict[str, str]:
    """Branch name -> inventory status, across one or several repositories' reports."""
    reports = inventory.get("repositories") or [inventory]
    states: dict[str, str] = {}
    for report in reports:
        for item in report.get("branches") or []:
            name, status = str(item.get("branch") or ""), str(item.get("status") or "")
            if name and states.get(name, "CLEAN") == "CLEAN":
                states[name] = status
    return states


def reconcile_stand_down(
    workspace: Path,
    *,
    agent: str,
    final_line: str,
    unpushed: Sequence[str],
    inventory: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Match the host's unpushed work against the child's final ``stood-down`` line (B9).

    The host (``get_session`` / the worker) reports ``unpushed`` branches; the child's last
    line must be ``CTO-STATUS: stood-down`` and must name every one of them. Only a match
    moves the pool entry to ``stood-down``; a mismatch leaves it and names each gap.

    ARCHIVE-CHECK: the host flag counts a merged branch whose remote was deleted as
    unpushed. With the child's ``branch_inventory.py`` report (``l9.branch-inventory/v1``),
    the inventory is the gate and the host flag is advisory: the report must be clean, and
    a host-reported branch the inventory proves CLEAN is no longer a gap.
    """
    document = load_campaign(workspace)
    entry = next((e for e in document["pool"] if e["agent"] == agent), None)
    if entry is None:
        raise CampaignError(f"no pool agent {agent!r}")
    line = final_line.strip()
    gaps: list[str] = []
    if not line.startswith("CTO-STATUS: stood-down"):
        gaps.append(f"final line is not `CTO-STATUS: stood-down`: {line[:120]!r}")
    advisory: list[str] = []
    states: dict[str, str] = {}
    if inventory is not None:
        if inventory.get("schema") != "l9.branch-inventory/v1":
            schema = inventory.get("schema")
            gaps.append(f"inventory schema is {schema!r}, not l9.branch-inventory/v1")
        elif not inventory.get("clean"):
            blocking = [str(item) for item in inventory.get("blocking") or []]
            for report in inventory.get("repositories") or []:
                blocking += [str(item) for item in report.get("blocking") or []]
            gaps.append("branch inventory is not clean: " + ("; ".join(blocking) or "unknown"))
        states = inventory_branch_states(inventory)
    for branch in dict.fromkeys(b.strip() for b in unpushed if b.strip()):
        if states.get(branch) == "CLEAN":
            advisory.append(branch)
        elif branch not in line:
            gaps.append(f"host reports unpushed {branch}, the final line does not list it")
    if not gaps:
        entry["state"] = "stood-down"
        entry.pop("parked_on", None)
        save_campaign(workspace, document)
    return {
        "agent": agent,
        "session": entry["session"],
        "reconciled": not gaps,
        "gaps": gaps,
        "unpushed": list(unpushed),
        "inventory_checked": inventory is not None,
        "host_unpushed_cleared_by_inventory": advisory,
    }


# --------------------------------------------------------------------------
# registry (G04b's l9.cto-claims/v2 record: decisions, hold, notices)


def _claims() -> Any:
    import cto_claims  # noqa: PLC0415 - sibling module, loaded only when used

    return cto_claims


def canonical_session_id(session: str) -> str:
    """The one session identity registry ownership compares: the cross-session ``session_<x>``.

    ``cse_<x>`` and this host's own local session id normalise through
    ``session_role.remote_session_id``; anything else is unchanged. Defined once, in
    ``cto_claims.canonical_session`` (the registry module both sides of a comparison use).
    """
    return str(_claims().canonical_session(session))


def same_session_id(left: str, right: str) -> bool:
    """True when both spellings name one session (compared in the cross-session form)."""
    return bool(_claims().same_session(left, right))


def registry_rest() -> Any:
    """The REST client the registry is read and written through (``gh api``)."""
    return _claims().GhRest()


class MirrorError(CampaignError):
    """The local ledger was written but its registry mirror was not (exit 4)."""


def push_ledger(workspace: Path, rest: Any | None = None) -> list[str]:
    """Mirror decisions.json into the campaign's registry record in its home repository.

    With no record there yet, it gets one, owned by this CTO session with no lanes, so the
    first decision is mirrored before any lane is registered. Raises MirrorError when the
    mirror failed; the local ledger is never rolled back, so the operator's answer is never
    lost.
    """
    campaign = load_campaign(workspace)
    decisions = load_decisions(workspace)["decisions"]
    # FP-2 item 7: the mirror carries the pool and the obligations, not only decisions.
    obligations = packet_section(
        transfer_packet(workspace, to_session="registry-mirror"), "OBLIGATIONS"
    )
    client = rest or registry_rest()
    claims = _claims()
    repo = claims.home_repo(campaign["repos"])
    try:
        claims.put_decisions(
            client,
            repo=repo,
            campaign=campaign["campaign"],
            session=campaign["cto_session"],
            decisions=decisions,
            create=True,
            pool=campaign.get("pool") or [],
            obligations=obligations,
        )
    except claims.ClaimsError as exc:
        raise MirrorError(
            f"ledger written locally; registry mirror FAILED for {repo}: {exc}"
            ". Re-run `decide push` once the record is writable."
        ) from exc
    return [repo]


def _mirror_after_write(workspace: Path) -> None:
    """Every ask/answer is mirrored when a campaign exists; a bare ledger is local only."""
    if campaign_path(workspace).exists():
        push_ledger(workspace)


def remote_records(workspace: Path, rest: Any | None = None) -> dict[str, dict[str, Any]]:
    """The record the campaign's decisions are read from: the home repository's, or what an
    earlier release left in the others (``cto_claims.decision_records``)."""
    campaign = load_campaign(workspace)
    return dict(
        _claims().decision_records(
            rest or registry_rest(), repos=campaign["repos"], campaign=campaign["campaign"]
        )
    )


def ledger_mismatch(workspace: Path) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Lines naming every difference between the local ledger and each mirror."""
    local = {d["id"]: d for d in load_decisions(workspace)["decisions"]}
    records = remote_records(workspace)
    lines: list[str] = []
    for repo, record in records.items():
        if record["status"] != "ok":
            lines.append(
                f"UNKNOWN {repo}: {record['status']} {record.get('reason') or ''}".rstrip()
            )
            continue
        remote = {d["id"]: d for d in record["decisions"]}
        for decision_id in sorted(set(local) | set(remote)):
            if decision_id not in remote:
                lines.append(f"MISMATCH {repo} {decision_id}: local only")
            elif decision_id not in local:
                lines.append(f"MISMATCH {repo} {decision_id}: registry only")
            elif local[decision_id] != remote[decision_id]:
                lines.append(f"MISMATCH {repo} {decision_id}: differs")
    return lines, records


def restore_ledger(workspace: Path) -> dict[str, Any]:
    """Rebuild a lost decisions.json from the registry mirror; never overwrite one."""
    if decisions_path(workspace).exists():
        raise CampaignError(
            f"{decisions_path(workspace)} exists; restore only rebuilds a lost ledger "
            "(compare with `decide show --remote`)"
        )
    records = remote_records(workspace)
    readable = {repo: r for repo, r in records.items() if r["status"] == "ok"}
    if not readable:
        detail = "; ".join(f"{repo}: {r['status']}" for repo, r in records.items())
        raise CampaignError(f"no readable registry mirror to restore from ({detail})")
    mirrors = [r["decisions"] for r in readable.values()]
    if any(m != mirrors[0] for m in mirrors[1:]):
        raise CampaignError("registry mirrors disagree across repositories; restore refused")
    document = {"schema": DECISIONS_SCHEMA, "grants_permission": False, "decisions": mirrors[0]}
    save_decisions(workspace, document)
    return document


def set_campaign_hold(workspace: Path, *, held: bool, decision_id: str | None) -> list[str]:
    """HOLD, or GO naming the answered operator decision that released it."""
    if not held:
        if not decision_id:
            raise CampaignError("release needs --decision <id>")
        decision = _find(load_decisions(workspace), decision_id)
        if decision is None:
            raise CampaignError(f"no decision {decision_id}")
        if decision["state"] != "answered":
            raise CampaignError(f"{decision_id} is {decision['state']}, not answered")
    campaign = load_campaign(workspace)
    client = registry_rest()
    claims = _claims()
    name, home = campaign["campaign"], claims.home_repo(campaign["repos"])
    if claims.read_records(client, repo=home, campaign=name)["status"] == "absent":
        push_ledger(workspace, client)
    targets = [home]
    for repo in () if held else campaign["repos"][1:]:
        # A HOLD that stands outside the home record holds the campaign too, so GO ends it there.
        record = claims.read_records(client, repo=repo, campaign=name)
        if claims.hold_state(record)[0] in ("held", "unknown"):
            targets.append(repo)
    done: list[str] = []
    for repo in targets:
        try:
            claims.set_hold(
                client,
                repo=repo,
                campaign=campaign["campaign"],
                session=campaign["cto_session"],
                held=held,
                released_by=decision_id,
            )
        except claims.ClaimsError as exc:
            raise CampaignError(
                f"{'hold' if held else 'release'} not recorded on {repo}: {exc}"
                + (f" (already recorded on {', '.join(done)})" if done else "")
            ) from exc
        done.append(repo)
    return done


def _notice_key(campaign: str, notice: dict[str, Any]) -> str:
    return f"{campaign}|{notice.get('created_at')}|{notice.get('kind')}|{notice.get('text')}"


def campaign_notices(campaign: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Notices other campaigns addressed to this one, keyed; and UNKNOWN lines."""
    claims = _claims()
    client = registry_rest()
    found: dict[str, str] = {}
    unknown: list[str] = []
    for repo in campaign["repos"]:
        try:
            issue = claims.find_registry(client, repo)
            comments = [] if issue is None else claims.load_comments(client, repo, issue)
        except claims.ClaimsError as exc:
            unknown.append(f"NOTICE UNKNOWN {repo}: {exc}")
            continue
        for comment in comments:
            doc = comment.doc
            if doc is None or doc["campaign"] == campaign["campaign"]:
                continue
            for notice in doc.get("notices") or []:
                if not any(a["campaign"] == campaign["campaign"] for a in notice["affected"]):
                    continue
                found[_notice_key(doc["campaign"], notice)] = (
                    f"NOTICE {notice['kind']} from {doc['campaign']} ({doc['cto_session']}): "
                    f"{notice['text']} [{', '.join(notice['paths'])}]"
                )
    return found, unknown


# --------------------------------------------------------------------------
# tick


def load_train(workspace: Path, campaign: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """The lane A train manifest when present. A named-but-unreadable train is an error."""
    named = campaign.get("train")
    path = Path(named).expanduser() if named else default_train_path(workspace)
    if named and not path.is_absolute():
        path = workspace / path
    if not path.exists():
        if named:
            raise CampaignError(f"campaign names train {path}, which does not exist")
        return None, ""
    document = _read_json(path)
    if not isinstance(document, dict) or document.get("schema") != TRAIN_SCHEMA:
        raise CampaignError(f"{path} is not a {TRAIN_SCHEMA} document")
    return document, str(path)


def campaign_prs(
    campaign: dict[str, Any],
    train: dict[str, Any] | None,
    unplaced_out: list[str] | None = None,
) -> list[tuple[str, int]]:
    """Every (repo, pr) the campaign tracks, in stable order.

    A bare PR number whose repository cannot be known is an error, unless
    ``unplaced_out`` collects it: then it is named there and the rest are returned.
    """
    targets: list[tuple[str, int]] = []
    single = campaign["repos"][0] if len(campaign["repos"]) == 1 else None
    for entry in campaign["pool"]:
        refs = entry_pr_refs(entry, single)
        unplaced = [number for repo, number in refs if not repo]
        if unplaced and unplaced_out is not None:
            # FP-2 item 1: a tick reports an unplaceable PR and observes the rest.
            unplaced_out.extend(f"{entry['agent']}: #{n}" for n in unplaced)
            refs = [(repo, number) for repo, number in refs if repo]
        elif unplaced:
            raise CampaignError(
                f"pool agent {entry['agent']!r} lists PR(s) {unplaced} with no repository and "
                "the campaign spans several; name each as owner/name#n "
                "(`pool set --pr owner/name#n`) or set the entry's repo with `pool set --repo`"
            )
        targets.extend((str(repo), number) for repo, number in refs)
    if train is not None:
        repo = str(train.get("repo") or single or "")
        numbers = [p.get("number") for p in train.get("prs") or [] if isinstance(p, dict)]
        if numbers and not repo:
            raise CampaignError("train lists PRs but names no repo")
        targets.extend((repo, int(n)) for n in numbers if isinstance(n, int))
    return sorted(dict.fromkeys(targets))


def _gh_api(path: str) -> Any:
    proc = subprocess.run(
        ["gh", "api", "--method", "GET", path],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if proc.returncode != 0:
        raise CampaignError(f"gh api {path} failed: {(proc.stderr or proc.stdout).strip()[:300]}")
    try:
        return json.loads(proc.stdout or "null")
    except json.JSONDecodeError as exc:
        raise CampaignError(f"gh api {path} emitted non-JSON: {exc}") from exc


def fetch_pull(repo: str, pr: int) -> dict[str, Any]:
    """REST pull facts: state, merged, head sha, mergeable_state."""
    payload = _gh_api(f"repos/{repo}/pulls/{pr}")
    if not isinstance(payload, dict):
        raise CampaignError(f"REST pull {repo}#{pr} emitted no object")
    head = str(((payload.get("head") or {}).get("sha")) or "")
    if not head:
        raise CampaignError(f"REST pull {repo}#{pr} reported no head sha")
    merged = bool(payload.get("merged")) or bool(payload.get("merged_at"))
    state = "merged" if merged else str(payload.get("state") or "unknown")
    return {
        "state": state,
        "head": head,
        "mergeable_state": str(payload.get("mergeable_state") or "unknown"),
        "draft": bool(payload.get("draft")),
        "merge_commit": str(payload.get("merge_commit_sha") or "") if merged else "",
        # AUD-FRICTION F6: what the PR merges into, and the branch whose ruleset declares
        # required CI. Empty when unreadable; ready-check refuses that (fail closed).
        "base": str(((payload.get("base") or {}).get("ref")) or ""),
        "default_branch": str(
            (((payload.get("base") or {}).get("repo") or {}).get("default_branch")) or ""
        ),
    }


_PAGE_SIZE = 100
_MAX_PAGES = 20


def list_open_pulls(repo: str) -> list[dict[str, Any]]:
    """Every open PR on the repository's default branch (REST, explicit pages).

    A failed read raises CampaignError: an unreadable listing is UNKNOWN, never
    an empty one. A listing that still fills its last allowed page is refused for
    the same reason (no silent truncation).
    """
    meta = _gh_api(f"repos/{repo}")
    base = str((meta or {}).get("default_branch") or "") if isinstance(meta, dict) else ""
    if not base:
        raise CampaignError(f"REST repos/{repo} reported no default branch")
    rows: list[dict[str, Any]] = []
    for page in range(1, _MAX_PAGES + 1):
        payload = _gh_api(
            f"repos/{repo}/pulls?state=open&base={base}&per_page={_PAGE_SIZE}&page={page}"
        )
        if not isinstance(payload, list):
            raise CampaignError(f"REST open pulls for {repo} emitted no list")
        for item in payload:
            rows.append(
                {
                    "number": int(item["number"]),
                    "head": str((item.get("head") or {}).get("ref") or ""),
                    "base": str((item.get("base") or {}).get("ref") or base),
                    "title": str(item.get("title") or ""),
                }
            )
        if len(payload) < _PAGE_SIZE:
            return rows
    raise CampaignError(f"open pulls for {repo} exceed {_MAX_PAGES} pages; listing truncated")


def foreign_open_prs(campaign: dict[str, Any], targets: Sequence[tuple[str, int]]) -> list[str]:
    """Open PRs on each campaign repository's base that the campaign does not track."""
    tracked = set(targets)
    lines: list[str] = []
    for repo in campaign["repos"]:
        try:
            pulls = list_open_pulls(repo)
        except CampaignError as exc:
            lines.append(f"FOREIGN UNKNOWN {repo}: {exc}")
            continue
        for pull in sorted(pulls, key=lambda p: int(p["number"])):
            if (repo, int(pull["number"])) in tracked:
                continue
            lines.append(
                f"FOREIGN {repo}#{pull['number']} head {pull['head']} -> {pull['base']} "
                f"'{pull['title']}'"
            )
    return lines


def board_verdict(repo: str, pr: int) -> dict[str, Any]:
    """pr_board.py's verdict, reused rather than re-derived. Unknown degrades to wait."""
    import pr_board

    return pr_board.board_for(repo, str(pr))


def triage_available() -> bool:
    return TRIAGE_TOOL.is_file()


def triage(repo: str, pr: int, head: str) -> dict[str, dict[str, str]]:
    """Lane B's ci_triage classify, by its frozen CLI. Failure stays explicit."""
    argv = [
        sys.executable,
        str(TRIAGE_TOOL),
        "classify",
        "--repo",
        repo,
        "--pr",
        str(pr),
        "--sha",
        head,
        "--json",
    ]
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, check=False, timeout=TRIAGE_TIMEOUT_S
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CampaignError(f"ci_triage failed: {exc}") from exc
    if proc.returncode != 0:
        raise CampaignError(f"ci_triage exited {proc.returncode}: {proc.stderr.strip()[:300]}")
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise CampaignError(f"ci_triage emitted non-JSON: {exc}") from exc
    result: dict[str, dict[str, str]] = {}
    for check in payload.get("checks") or [] if isinstance(payload, dict) else []:
        if isinstance(check, dict) and check.get("name"):
            result[str(check["name"])] = {
                "verdict": str(check.get("verdict") or "unknown"),
                "owner_hint": str(check.get("owner_hint") or ""),
                "evidence": str(check.get("evidence") or "")[:200],
            }
    return result


def observe(repo: str, pr: int) -> dict[str, Any]:
    """One PR's state. Every unreadable fact is recorded as UNKNOWN, never guessed."""
    key = f"{repo}#{pr}"
    try:
        pull = fetch_pull(repo, pr)
    except CampaignError as exc:
        return {"key": key, "state": "unknown", "error": str(exc)}
    obs: dict[str, Any] = {"key": key, **pull, "board": None, "failing": [], "pending": []}
    if pull["state"] != "open":
        return obs
    verdict = board_verdict(repo, pr)
    obs["board"] = str(verdict.get("board") or "wait")
    obs["board_reason"] = str(verdict.get("reason") or "")
    obs["failing"] = sorted(str(n) for n in verdict.get("failing_required") or [])
    obs["pending"] = sorted(str(n) for n in verdict.get("pending_required") or [])
    if obs["failing"]:
        if not triage_available():
            obs["triage"] = {"available": False}
        else:
            try:
                classified = triage(repo, pr, pull["head"])
            except CampaignError as exc:
                obs["triage"] = {"available": True, "error": str(exc)}
            else:
                missing = {"verdict": "unknown", "owner_hint": "", "evidence": "not classified"}
                obs["triage"] = {
                    "available": True,
                    "checks": {name: classified.get(name, missing) for name in obs["failing"]},
                }
    return obs


def digest(observations: dict[str, dict[str, Any]]) -> str:
    """Digest of the decision-relevant state; prose reasons are excluded on purpose."""
    relevant = {
        key: {k: v for k, v in obs.items() if k not in {"board_reason"}}
        for key, obs in observations.items()
    }
    blob = json.dumps(relevant, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _short(sha: str) -> str:
    return sha[:7] if sha else "?"


def _triage_text(obs: dict[str, Any], name: str) -> str:
    tri = obs.get("triage") or {}
    if not tri.get("available", False):
        return "triage=UNAVAILABLE (ci_triage.py absent)"
    if tri.get("error"):
        return f"triage=UNKNOWN ({tri['error']})"
    check = (tri.get("checks") or {}).get(name) or {}
    text = f"triage={check.get('verdict', 'unknown')}"
    if check.get("owner_hint"):
        text += f" owner={check['owner_hint']}"
    return text


def delta(prev: dict[str, dict[str, Any]], cur: dict[str, dict[str, Any]]) -> list[str]:
    """One line per change between two snapshots. Identical snapshots give []."""
    lines: list[str] = []
    for key in sorted(set(prev) | set(cur)):
        old, new = prev.get(key), cur.get(key)
        if new is None:
            lines.append(f"DROPPED {key} no longer tracked by the campaign")
            continue
        if new.get("state") == "unknown":
            if old is None or old.get("error") != new.get("error"):
                lines.append(f"UNKNOWN {key} {new.get('error', 'telemetry unavailable')}")
            continue
        if old is None or old.get("state") == "unknown":
            lines.append(
                f"NEW {key} {new['state']} head {_short(new['head'])} "
                f"board={new.get('board') or '-'} mergeable={new['mergeable_state']}"
            )
            lines.extend(
                f"RED {key} '{name}' at {_short(new['head'])} {_triage_text(new, name)}"
                for name in new.get("failing") or []
            )
            continue
        if old["state"] != new["state"]:
            if new["state"] == "merged":
                lines.append(
                    f"MERGED {key} head {_short(new['head'])} "
                    f"merge {_short(new.get('merge_commit', ''))}"
                )
            else:
                lines.append(f"STATE {key} {old['state']} -> {new['state']}")
        if old["head"] != new["head"]:
            lines.append(f"HEAD {key} {_short(old['head'])} -> {_short(new['head'])}")
        if new["state"] != "open":
            continue
        if old.get("board") != new.get("board"):
            reason = new.get("board_reason") or ""
            lines.append(
                f"BOARD {key} {old.get('board') or '-'} -> {new.get('board')}"
                + (f" ({reason})" if reason else "")
            )
        if old.get("mergeable_state") != new.get("mergeable_state"):
            lines.append(f"MERGEABLE {key} {old['mergeable_state']} -> {new['mergeable_state']}")
        old_red = set(old.get("failing") or []) if old["head"] == new["head"] else set()
        for name in new.get("failing") or []:
            if name not in old_red:
                head = _short(new["head"])
                lines.append(f"RED {key} '{name}' at {head} {_triage_text(new, name)}")
        if old["head"] == new["head"]:
            for name in sorted(old_red - set(new.get("failing") or [])):
                lines.append(f"CLEARED {key} '{name}'")
    return lines


def load_snapshot(workspace: Path, expected_digest: str | None) -> dict[str, dict[str, Any]]:
    """The previous tick's observations, only when they match the recorded digest."""
    if not expected_digest:
        return {}
    try:
        document = _read_json(snapshot_path(workspace))
    except (FileNotFoundError, CampaignError):
        return {}
    if not isinstance(document, dict) or document.get("digest") != expected_digest:
        return {}
    observations = document.get("observations")
    return observations if isinstance(observations, dict) else {}


def _seen_notices(workspace: Path) -> list[str]:
    try:
        document = _read_json(snapshot_path(workspace))
    except (FileNotFoundError, CampaignError):
        return []
    seen = document.get("notices_seen") if isinstance(document, dict) else None
    return [str(k) for k in seen] if isinstance(seen, list) else []


#: FP-4 (MC-A332): the shared intelligence every check-in reads first. The index is
#: intelligence_index.INDEX_REL in the governance clone; `latest`
#: prints the newest Executive Intelligence Brief entries and their finding ids.
INTEL_SCRIPT = "$HOME/.cursor-governance/ops/scripts/intelligence_index.py"
CHECKIN_PREFIX = "CTO check-in: read the shared intelligence with "
CHECKIN_TICK = ", then run "


def checkin_text(workspace: Path) -> str:
    py = "$HOME/.cursor-governance/.venv/bin/python"
    script = "$HOME/.cursor-governance/ops/autonomy/cto_campaign.py"
    # --workspace is a top-level option, so it precedes the subcommand. The tick
    # parser also accepts it after `tick`, for check-ins scheduled before this order.
    ws = shlex.quote(str(workspace))
    return (
        f'{CHECKIN_PREFIX}"{py}" "{INTEL_SCRIPT}" latest'
        f'{CHECKIN_TICK}"{py}" "{script}" --workspace {ws} tick and act on its delta.'
    )


# --------------------------------------------------------------------------
# B2: the only valid PASS evidence is an audit_verdict.py comment at the exact head


def audit_at_head(repo: str, pr: int, head: str) -> str:
    """``yes`` when a well-formed PASS verdict comment names ``repo#pr@head``, else ``no``.

    Read through ``audit_verdict.verify`` (the merge precondition's own reader). An
    unreadable verdict read is ``unknown``, never ``yes``.
    """
    # nosemgrep: l9.baseline.python.broad-except -- unreadable verdict is unknown
    try:
        import audit_verdict  # noqa: PLC0415 - sibling module

        record = audit_verdict.verify(repo, pr, head, audit_verdict.GhRestClient())
    except Exception:  # noqa: BLE001 - reported as unknown
        return "unknown"
    return "yes" if getattr(record, "verdict", None) == "PASS" else "no"


def audit_lines(
    observations: dict[str, dict[str, Any]],
    checker: Callable[[str, int, str], str] | None = None,
) -> list[str]:
    """``tick --audit``: one ``AUDIT`` line per open PR, every time it is asked for.

    Not part of the delta digest: a verdict read never makes an unchanged tick noisy.
    """
    check = checker or audit_at_head
    lines = []
    for key, obs in sorted(observations.items()):
        if obs.get("state") != "open" or not obs.get("head"):
            continue
        repo, _, number = key.rpartition("#")
        lines.append(
            f"AUDIT {key} head={_short(obs['head'])} "
            f"audit_comment_at_head={check(repo, int(number), obs['head'])}"
        )
    return lines


# AUDIT-LIVENESS: an auditor is never idle while a campaign head lacks a verdict. Level-triggered:
# every tick re-reads every open head, outside the delta digest, so an unchanged head that is only
# waiting for audit is reported every time and keeps the check-in from stopping.
AUDIT_PRESENT = ("PASS", "FAIL", "PRESENT")


def audit_state(repo: str, pr: int, head: str, client: Any = None) -> str:
    """The verdict state of ``repo#pr`` at its live ``head``.

    ``PASS`` / ``FAIL``: a well-formed ``AUDIT PASS|FAIL <repo>#<pr>@<head>`` comment.
    ``PRESENT``: a verdict comment names that head but is refused for another reason
    (contradicted, malformed, lane spec, required CI); the auditor has acted on it.
    ``MISSING``: no verdict names the live head, or the head is no longer live.
    ``UNREADABLE``: the head or the comments could not be read. Unknown is never "audited".
    A verdict recorded for an older head never counts for the live one.
    """
    import audit_verdict  # noqa: PLC0415 - sibling module

    # nosemgrep: l9.baseline.python.broad-except -- unreadable verdict is reported
    try:
        result = audit_verdict.verify(
            repo, pr, head, client or audit_verdict.GhRestClient(), require_pass=False
        )
    except Exception:  # noqa: BLE001 - an unreadable verdict is reported, never "audited"
        return "UNREADABLE"
    verdict = getattr(result, "verdict", None)
    if verdict in ("PASS", "FAIL"):
        return str(verdict)
    code = getattr(result, "code", None) or getattr(result, "reason", None)
    if code in (audit_verdict.VERDICT_MISSING, audit_verdict.HEAD_NOT_LIVE):
        return "MISSING"
    if code in (audit_verdict.HEAD_UNREADABLE, audit_verdict.COMMENTS_UNREADABLE):
        return "UNREADABLE"
    return "PRESENT"


def verdict_auditors(comments: Sequence[Mapping[str, Any]], repo: str, pr: int) -> list[str]:
    """Who audited ``repo#pr`` at any head, in the order of their first verdict.

    A verdict line for this pull request with a readable ``Auditor:`` counts even when the
    rest of its body is refused: that auditor has seen the pull request.
    """
    import audit_verdict  # noqa: PLC0415 - sibling module

    found: list[str] = []
    for comment in sorted(comments, key=audit_verdict._order):
        body = str(comment.get("body") or "")
        line = audit_verdict._VERDICT_LINE.match(audit_verdict._first_line(body))
        if line is None or (line.group("repo").lower(), int(line.group("pr"))) != (
            repo.lower(),
            pr,
        ):
            continue
        who = audit_verdict._AUDITOR_LINE.search(body)
        auditor = who.group("value") if who else ""
        if audit_verdict._AUDITOR_ID.match(auditor) and auditor not in found:
            found.append(auditor)
    return found


def verdict_reader() -> tuple[
    Callable[[str, int, str], str], Callable[[str, int], list[str] | None]
]:
    """``audit_state``, and who audited a pull request before, from one read of its comments.

    The second answers only after the first has read that pull request; ``None`` means its
    comments were not read, which is not the same as no verdict.
    """
    import audit_verdict  # noqa: PLC0415 - sibling module

    seen: dict[tuple[str, int], list[Mapping[str, Any]]] = {}

    class _Remembering(audit_verdict.GhRestClient):
        def issue_comments(self, repo: str, pr: int) -> list[Mapping[str, Any]]:
            seen[(repo, pr)] = super().issue_comments(repo, pr)
            return seen[(repo, pr)]

    client = _Remembering()

    def state(repo: str, pr: int, head: str) -> str:
        return audit_state(repo, pr, head, client)

    def earlier(repo: str, pr: int) -> list[str] | None:
        comments = seen.get((repo, pr))
        return None if comments is None else verdict_auditors(comments, repo, pr)

    return state, earlier


def _age(since: datetime, now: datetime) -> str:
    minutes = max(0, int((now - since).total_seconds() // 60))
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h{minutes:02d}m" if hours else f"{minutes}m"


def pending_audit(
    observations: dict[str, dict[str, Any]],
    reader: Callable[[str, int, str], str],
    since: dict[str, str],
    now: datetime,
) -> tuple[list[str], list[dict[str, Any]], dict[str, str]]:
    """``AWAITING_AUDIT`` lines and entries for every open head with no verdict at that head.

    ``since`` maps ``repo#pr@head`` to when that head was first seen waiting; it carries over
    between ticks so the age grows, and a head that moved starts again from now.
    """
    lines: list[str] = []
    entries: list[dict[str, Any]] = []
    waiting: dict[str, str] = {}
    for key, obs in sorted(observations.items()):
        head = obs.get("head")
        if obs.get("state") != "open" or not head:
            continue
        repo, _, number = key.rpartition("#")
        state = reader(repo, int(number), head)
        if state in AUDIT_PRESENT:
            continue
        slot = f"{key}@{head}"
        first = since.get(slot) or now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        waiting[slot] = first
        parsed = _parse_time(first) or now
        line = f"AWAITING_AUDIT {key} head {_short(head)} since {_age(parsed, now)}"
        if state == "UNREADABLE":
            line += " (verdict unreadable: treated as awaiting)"
        lines.append(line)
        entries.append({"pr": key, "head": head, "since": first, "state": state})
    return lines, entries, waiting


#: MODE.yaml key holding the RELAY-DUE threshold in minutes; absent means one check-in cadence.
RELAY_DUE_KEY = ("operating_protocol", "audit_relay", "relay_due_after_min")
MODE_PATH = Path(__file__).resolve().parents[2] / "governance" / "cto-mode" / "MODE.yaml"
#: The tag the auditor launch spec puts on an auditor session (`launch-spec --role auditor`).
AUDITOR_TAG = "role:auditor"


def relay_due_threshold_min(cadence_min: int, mode_path: Path | None = None) -> int:
    """RELAY-DUE threshold: ``operating_protocol.audit_relay.relay_due_after_min`` in MODE.yaml
    when it is a positive integer, else one check-in cadence (``cadence_min``)."""
    try:
        import yaml  # noqa: PLC0415 - governance venv dependency

        node: Any = yaml.safe_load((mode_path or MODE_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError, ImportError):
        return cadence_min
    for key in RELAY_DUE_KEY:
        node = node.get(key) if isinstance(node, dict) else None
    if isinstance(node, int) and not isinstance(node, bool) and node > 0:
        return node
    return cadence_min


def _auditor_states(dump: Any, auditors: Sequence[str]) -> dict[str, str]:
    """{auditor session: idle|busy|failed|archived|absent} from a saved list_sessions response.

    The auditors are the sessions named with ``--auditor``, else every row tagged
    ``role:auditor``. Idle means the session ended its turn (status ``idle`` or bucket
    ``completed``/``review_ready``) with a live worker; a failed or disconnected auditor is
    not idle (``stalled_children`` reports it), nor is an archived one. The host's spellings
    (``session_status``, ``SESSION_STATUS_*``) and the bare words both read."""
    rows = {str(r.get("id") or r.get("session_id") or ""): r for r in _rows_of(dump)}
    named = list(auditors) or [
        session
        for session, row in rows.items()
        if session and AUDITOR_TAG in [str(tag) for tag in (row.get("tags") or [])]
    ]
    states: dict[str, str] = {}
    for session in named:
        row = rows.get(session)
        if row is None:
            states[session] = "absent"
            continue
        bucket = _host_state(row.get("status_bucket"), "session_status_bucket_")
        status = _host_state(row.get("status") or row.get("session_status"), "session_status_")
        if status == "archived":
            states[session] = "archived"
        elif bucket == "failed" or row.get("connection_status") == "disconnected":
            states[session] = "failed"
        elif status == "idle" or bucket in {"completed", "review_ready"}:
            states[session] = "idle"
        else:
            states[session] = "busy"
    return states


#: Why an auditor that audited a pull request before cannot audit its next head.
_AUDITOR_GONE = {
    "failed": "has failed",
    "archived": "is archived",
    "absent": "is not in the --children dump",
}


def _more_pages(dump: Any) -> bool:
    """True when a saved list_sessions response says it is not the whole list."""
    page = dump.get("ccr") if isinstance(dump, dict) and "data" not in dump else dump
    return isinstance(page, dict) and bool(
        page.get("has_more") or page.get("next_page") or page.get("cursor")
    )


def _earlier_auditor(
    known: Sequence[str], states: Mapping[str, str], children: Any
) -> tuple[str, str] | None:
    """(session, state) of the auditor that keeps a pull request, or None when it has none.

    The first in verdict order that is live; when none is, the latest one. One that a list
    with more pages does not show is ``unknown``, never gone, and decides nothing after it.
    A verdict is followed only to an auditor of this CTO: a listed session that is neither
    named nor tagged as one is skipped. With one auditor that is not archived there is nobody
    to choose between, so its own verdicts decide nothing.
    """
    roster = {**_auditor_states(children, []), **states}
    listed = [str(r.get("id") or r.get("session_id") or "") for r in _rows_of(children)]
    several = sum(state != "archived" for state in states.values()) > 1
    last: tuple[str, str] | None = None
    for name in known:
        session = next((s for s in roster if same_session_id(s, name)), None)
        if session is None and any(same_session_id(s, name) for s in listed):
            continue
        state = roster[session] if session else "absent"
        if session in states and state != "archived" and not several:
            return None
        if state == "absent" and _more_pages(children):
            state = "unknown"
        last = (session or name, state)
        if state not in _AUDITOR_GONE:
            break
    return last


def relay_due(
    pending: Sequence[dict[str, Any]] | None,
    children: Any,
    auditors: Sequence[str],
    threshold_min: int,
    now: datetime,
    earlier: Mapping[str, Sequence[str] | None] | None = None,
) -> tuple[list[str], list[dict[str, Any]]]:
    """``RELAY-DUE`` for each head awaiting audit past ``threshold_min`` while an auditor is idle.

    ``earlier`` maps ``repo#pr`` to who audited it before (``verdict_auditors``; ``None`` when
    that could not be read). A pull request keeps its auditor: its next head is due to that
    one, and a busy one is named as busy with nobody in its place. One that is gone is named
    with the idle auditor that replaces it. The other heads are spread over the idle auditors.
    When there is a choice of auditors and who audited it before, or whether that one is still
    there, is not known, ``RELAY-DUE-UNKNOWN`` says why and nobody is named.

    Detection only (CTO ASSIGN RELAY-DUE): the CTO re-sends ``CTO AUDIT <pr> <head>``; this
    sends nothing. A head under the threshold, or with no idle auditor, yields nothing. When
    a head is past the threshold but the auditor's state cannot be read (no ``--children``
    dump, or no auditor named or tagged), a ``RELAY-DUE-UNKNOWN`` line says so instead of
    staying silent."""
    lines: list[str] = []
    entries: list[dict[str, Any]] = []
    overdue = []
    for entry in pending or []:
        since = _parse_time(str(entry.get("since") or ""))
        if since is None:
            continue
        waited = now - since
        if waited.total_seconds() >= threshold_min * 60:
            overdue.append((entry, since))
    if not overdue:
        return lines, entries
    states = _auditor_states(children, auditors) if children is not None else {}
    idle = sorted(session for session, state in states.items() if state == "idle")
    owners = {
        str(entry["pr"]): _earlier_auditor(
            (earlier or {}).get(str(entry["pr"])) or [], states, children
        )
        for entry, _since in overdue
        if states
    }
    # More than one auditor to choose between; a tag list with more pages may hide another one.
    choice = sum(state != "archived" for state in states.values()) > 1 or (
        not auditors and _more_pages(children)
    )
    # Heads named to each auditor in this tick, the ones that return to it included.
    load = Counter(owner[0] for owner in owners.values() if owner and owner[1] == "idle")
    for entry, since in overdue:
        key, head = str(entry["pr"]), str(entry["head"])
        age = _age(since, now)
        if children is None or not states:
            why = "no --children dump" if children is None else "no auditor named or tagged"
            lines.append(
                f"RELAY-DUE-UNKNOWN {key} head {_short(head)} waited {age} "
                f"(threshold {threshold_min}m): auditor state unreadable ({why})"
            )
            continue
        owner = owners[key]
        waited_text = f"waited {age} (threshold {threshold_min}m)"
        unknown = None
        if owner is not None and owner[1] == "unknown":
            unknown = (
                "the auditor that audited it before is not in the --children dump, "
                "and the dump is not the whole list"
            )
        elif earlier is not None and earlier.get(key) is None and choice:
            unknown = "who audited it before could not be read"
        if unknown:
            lines.append(f"RELAY-DUE-UNKNOWN {key} head {_short(head)} {waited_text}: {unknown}")
            entries.append(
                {
                    "pr": key,
                    "head": head,
                    "auditor": None,
                    "auditor_state": "unknown",
                    "reason": unknown,
                    "since": entry.get("since"),
                    "threshold_min": threshold_min,
                }
            )
            continue
        if owner is not None and owner[1] != "idle" and (owner[1] == "busy" or not idle):
            # Nobody to send this head to: its auditor is at work, or gone with none idle.
            session, state = owner
            why = (
                "is busy; the head waits for it"
                if state == "busy"
                else f"{_AUDITOR_GONE[state]} and no other auditor is idle"
            )
            lines.append(
                f"RELAY-DUE {key} head {_short(head)} auditor {session} {waited_text}: "
                f"it audited this pull request before and {why}"
            )
            entries.append(
                {
                    "pr": key,
                    "head": head,
                    "auditor": session,
                    "auditor_state": state,
                    "since": entry.get("since"),
                    "threshold_min": threshold_min,
                }
            )
            continue
        if not idle:
            absent = sorted(session for session, state in states.items() if state == "absent")
            if absent:
                # A named auditor the dump does not list (a mistyped id, a page the listing did
                # not return) has no readable state: say so, never stay silent (auditor D6).
                lines.append(
                    f"RELAY-DUE-UNKNOWN {key} head {_short(head)} waited {age} "
                    f"(threshold {threshold_min}m): auditor state unreadable "
                    f"({', '.join(absent)} not in the --children dump)"
                )
            continue
        note = ""
        if owner is not None and owner[1] == "idle":
            auditor = owner[0]
            note = " (it audited this pull request before)"
        else:
            auditor = min(idle, key=lambda session: (load[session], session))
            load[auditor] += 1
            if owner is not None:
                note = (
                    f" (replaces {owner[0]}, which audited it before and {_AUDITOR_GONE[owner[1]]})"
                )
        number = key.rpartition("#")[2]
        lines.append(
            f"RELAY-DUE {key} head {_short(head)} auditor {auditor} {waited_text}: "
            f"re-send CTO AUDIT {number} {head}{note}"
        )
        entries.append(
            {
                "pr": key,
                "head": head,
                "auditor": auditor,
                "since": entry.get("since"),
                "threshold_min": threshold_min,
            }
        )
    return lines, entries


def _awaiting_since(workspace: Path) -> dict[str, str]:
    """First-seen times of heads awaiting audit, from the last snapshot whatever its digest."""
    try:
        document = _read_json(snapshot_path(workspace))
    except (FileNotFoundError, CampaignError):
        return {}
    found = document.get("awaiting_since") if isinstance(document, dict) else None
    return {str(k): str(v) for k, v in found.items()} if isinstance(found, dict) else {}


# PROTO-PERSIST item m (operator directive, verbatim, 2026-12-08): "Make this a permanent part
# of cto protocol — after every audit verdict, act in the same turn, either sending me the PR to
# merge or passing the fix back. No builder waits on a CTO answer." Detection only, outside the
# delta digest, like AWAITING_AUDIT and RELAY-DUE: the tick sends nothing.
_READY_LINE = re.compile(r"CTO-STATUS: ready-to-merge (?P<pr>\S+) (?P<head>[0-9a-fA-F]{7,40})\b")


def _pr_key(token: str, keys: Sequence[str]) -> str | None:
    """The observation key (``<repo>#<n>``) a PR token names, or None when none or several."""
    token = token.strip().rstrip(".,;:")
    if token in keys:
        return token
    number = token.rpartition("#")[2]
    if not number.isdigit():
        return None
    found = [key for key in keys if key.rpartition("#")[2] == number]
    if "#" in token and token.rpartition("#")[0]:
        found = [key for key in found if key.lower() == token.lower()]
    return found[0] if len(found) == 1 else None


def _builder_sessions(pool: Sequence[dict[str, Any]], key: str, single: str | None) -> set[str]:
    repo, _, number = key.rpartition("#")
    return {
        str(entry.get("session"))
        for entry in pool
        if entry.get("session") and f"{repo}#{int(number)}" in entry_pr_keys(entry, single)
    }


def _acted_after(
    sends: Sequence[dict[str, Any]], key: str, builders: set[str], since: datetime
) -> bool:
    """True when a send after ``since`` names PR ``key`` or goes to one of its builders."""
    keys = [key]
    for send in sends:
        sent = _parse_time(str(send.get("sent_at_utc") or ""))
        if sent is None or sent < since:
            continue
        named = send.get("pr")
        if (named and _pr_key(str(named), keys) == key) or send.get("to") in builders:
            return True
    return False


_AUDITED_LINE = re.compile(
    r"CTO-STATUS: audited (?P<pr>\S+) (?P<head>[0-9a-fA-F]{7,40}) (?P<verdict>PASS|FAIL)\b"
)


def _verdict_posted(event_lines: Sequence[str], keys: Sequence[str]) -> dict[str, datetime]:
    """When each ``repo#pr@<head prefix>`` verdict was posted, from the auditor's own
    ``CTO-STATUS: audited <pr> <head> PASS|FAIL`` line (earliest one wins)."""
    posted: dict[str, datetime] = {}
    for line in event_lines:
        _, _, rest = line.partition(" ")
        stamp_raw, _, text = rest.partition(" ")
        match = _AUDITED_LINE.search(text)
        stamp = _parse_time(stamp_raw)
        key = _pr_key(match["pr"], keys) if match else None
        if match is None or stamp is None or key is None:
            continue
        slot = f"{key}@{match['head'].lower()}"
        if slot not in posted or stamp < posted[slot]:
            posted[slot] = stamp
    return posted


def verdict_unacted(
    observations: dict[str, dict[str, Any]],
    states: dict[str, str],
    since: dict[str, str],
    sends: Sequence[dict[str, Any]],
    pool: Sequence[dict[str, Any]],
    single: str | None,
    cadence_min: int,
    now: datetime,
    *,
    posted_after: dict[str, str] | None = None,
    previous_tick: datetime | None = None,
    event_lines: Sequence[str] = (),
) -> tuple[list[str], dict[str, str], dict[str, str]]:
    """``VERDICT_UNACTED`` for each live-head verdict older than one check-in with no CTO action.

    ``states`` maps ``repo#pr`` to the verdict state at its live head; ``since`` carries when
    each ``repo#pr@head`` verdict was first seen by a tick, so the age grows across ticks.

    An action counts when it follows the verdict itself, not the tick that first saw it (auditor
    finding on #1670: a CTO that acts in the same turn acts before the next check-in observes
    the verdict). The verdict's time is the auditor's own ``CTO-STATUS: audited`` line when the
    events dump carries one; otherwise the verdict was posted after the previous tick that did
    not see it (``previous_tick``, carried in ``posted_after``), so any action since then counts.
    """
    lines: list[str] = []
    seen: dict[str, str] = {}
    bounds: dict[str, str] = {}
    carried = posted_after or {}
    posted = _verdict_posted(event_lines, sorted(observations))
    stamp = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for key, obs in sorted(observations.items()):
        head = obs.get("head")
        verdict = states.get(key)
        if obs.get("state") != "open" or not head or verdict not in ("PASS", "FAIL"):
            continue
        slot = f"{key}@{head}"
        first = since.get(slot) or stamp
        seen[slot] = first
        if slot in carried:
            bound = carried[slot]
        elif slot in since:
            bound = first  # seen before this rule existed: no earlier bound is known
        else:
            bound = (
                previous_tick.replace(microsecond=0).isoformat().replace("+00:00", "Z")
                if previous_tick is not None and previous_tick <= now
                else stamp
            )
        bounds[slot] = bound
        parsed = _parse_time(first) or now
        if (now - parsed).total_seconds() < cadence_min * 60:
            continue
        verdict_at = next(
            (
                at
                for s, at in posted.items()
                if s.startswith(f"{key}@") and str(head).lower().startswith(s.rpartition("@")[2])
            ),
            None,
        )
        cutoff = verdict_at or _parse_time(bound) or parsed
        if _acted_after(sends, key, _builder_sessions(pool, key, single), cutoff):
            continue
        action = (
            "send it to merge (send record --kind READY --pr)"
            if verdict == "PASS"
            else ("pass the fix back to its builder (CTO REMEDIATE)")
        )
        lines.append(
            f"VERDICT_UNACTED {key} head {_short(head)} verdict {verdict} "
            f"waited {_age(parsed, now)}: {action}"
        )
    return lines, seen, bounds


def question_unanswered(
    event_lines: Sequence[str],
    sends: Sequence[dict[str, Any]],
    pool: Sequence[dict[str, Any]],
    cadence_min: int,
    now: datetime,
) -> list[str]:
    """``QUESTION_UNANSWERED`` for a builder's CTO-QUESTION older than one check-in, unanswered.

    A builder is a pool session. An answer is any ANSWER, DIRECTIVE, REMEDIATE or ASSIGN
    recorded to that session at or after the question."""
    builders = {str(entry.get("session")) for entry in pool if entry.get("session")}
    found: list[tuple[datetime, str]] = []
    for line in event_lines:
        session, _, rest = line.partition(" ")
        stamp_raw, _, text = rest.partition(" ")
        if session not in builders or not text.startswith("CTO-QUESTION:"):
            continue
        asked = _parse_time(stamp_raw)
        if asked is None or (now - asked).total_seconds() < cadence_min * 60:
            continue
        answered = any(
            s.get("to") == session
            and s.get("kind") in ("ANSWER", "DIRECTIVE", "REMEDIATE", "ASSIGN")
            and (sent := _parse_time(str(s.get("sent_at_utc") or ""))) is not None
            and sent >= asked
            for s in sends
        )
        if not answered:
            found.append(
                (
                    asked,
                    f"QUESTION_UNANSWERED {session} waited {_age(asked, now)}: {text[:160]}",
                )
            )
    return [text for _, text in sorted(found, key=lambda item: item[0])]


def ready_head_lines(
    event_lines: Sequence[str],
    observations: dict[str, dict[str, Any]],
    states: dict[str, str],
) -> list[str]:
    """Corollary 1: the latest ready-to-merge line per PR must name the audited live head.

    ``READY_HEAD_MISMATCH`` when it names another head; ``READY_UNAUDITED`` when it names the
    live head but the verdict there is not PASS. PRs no longer open are skipped."""
    keys = sorted(observations)
    latest: dict[str, tuple[datetime, str]] = {}
    for line in event_lines:
        _, _, rest = line.partition(" ")
        stamp_raw, _, text = rest.partition(" ")
        match = _READY_LINE.search(text)
        stamp = _parse_time(stamp_raw)
        if not match or stamp is None:
            continue
        key = _pr_key(match["pr"], keys)
        if key is None:
            continue
        if key not in latest or stamp >= latest[key][0]:
            latest[key] = (stamp, match["head"].lower())
    lines: list[str] = []
    for key, (_, claimed) in sorted(latest.items()):
        obs = observations[key]
        live = str(obs.get("head") or "").lower()
        if obs.get("state") != "open" or not live:
            continue
        if not live.startswith(claimed):
            lines.append(
                f"READY_HEAD_MISMATCH {key} ready at {claimed[:7]} live {_short(live)}: "
                "confirm the audited head equals the live head before any ready-to-merge"
            )
        elif states.get(key) != "PASS":
            lines.append(
                f"READY_UNAUDITED {key} head {_short(live)} verdict {states.get(key, 'MISSING')}"
            )
    return lines


def _snapshot_field(workspace: Path, name: str) -> Any:
    try:
        document = _read_json(snapshot_path(workspace))
    except (FileNotFoundError, CampaignError):
        return None
    return document.get(name) if isinstance(document, dict) else None


def _verdict_posted_after(workspace: Path) -> dict[str, str]:
    found = _snapshot_field(workspace, "verdict_posted_after")
    return {str(k): str(v) for k, v in found.items()} if isinstance(found, dict) else {}


def _verdict_since(workspace: Path) -> dict[str, str]:
    """First-seen times of live-head verdicts, from the last snapshot whatever its digest."""
    try:
        document = _read_json(snapshot_path(workspace))
    except (FileNotFoundError, CampaignError):
        return {}
    found = document.get("verdict_since") if isinstance(document, dict) else None
    return {str(k): str(v) for k, v in found.items()} if isinstance(found, dict) else {}


#: FIX-FIRST (operator directive, verbatim, 2026-12-08: "fix-first is the default - update cto
#: protocol and fix l9-ci-core#444"). Check-run conclusions and commit-status states that
#: keep a head from being offered for merge. A check red at base is red here too: there is
#: no base-red, pre-existing or "kept" exemption, and no parameter that selects one.
FIX_FIRST_GREEN = frozenset({"success", "neutral", "skipped"})
FIX_FIRST_PENDING = frozenset({"queued", "in_progress", "waiting", "requested", "pending"})
# Operator ruling, 2026-12-10, verbatim: "ignore SonarCloud and don't mantion it AGAIN".
# Only this exact check name is exempt from FIX_FIRST_CHECK_RED; every other red check,
# including near-names, still blocks.
FIX_FIRST_RED_EXEMPT = frozenset({"SonarCloud Code Analysis"})


_ACTIONS_RUN = re.compile(r"/actions/runs/(\d+)(?:/|$)")


def _run_workflow(repo: str, details_url: str, cache: dict[str, str]) -> str:
    """The workflow id behind an Actions check run; empty for a check of another app.

    An unreadable workflow run raises: a check whose identity cannot be read is never
    merged with another check of the same name.
    """
    match = _ACTIONS_RUN.search(details_url)
    if not match:
        return ""
    run_id = match.group(1)
    if run_id not in cache:
        run = _gh_api(f"repos/{repo}/actions/runs/{run_id}")
        workflow = run.get("workflow_id") if isinstance(run, dict) else None
        if workflow in (None, ""):
            raise CampaignError(f"workflow of Actions run {run_id} unreadable")
        cache[run_id] = str(workflow)
    return cache[run_id]


def live_head_checks(repo: str, head: str) -> list[dict[str, str]]:
    """Every check run and commit status at ``head``, required or not (REST, paged).

    Each item is ``{"name", "kind", "result"}`` with ``result`` the run's conclusion (or its
    status while it has none) or the status context's state. Unreadable raises.
    """
    found: list[dict[str, str]] = []
    # A check re-run in a newer workflow run (a PR edit re-triggers it, cancelling the older
    # run) leaves both runs on the head. Only the newest run of a check is its current state;
    # a superseded cancelled run is not a red check. A check is its app, its workflow and its
    # name: two apps, or two workflows of one app, may report the same name, and neither may
    # hide the other's red run. The workflow of an Actions run is read from its workflow run
    # (`/actions/runs/<id>` in details_url); a re-trigger is a new run of the same workflow,
    # so it still supersedes. The newest run is the higher run id: ids grow with creation, and
    # a queued re-run that has not started yet has no start time to order by.
    latest: dict[tuple[str, str, str], tuple[int, str]] = {}
    workflows: dict[str, str] = {}
    page = 1
    while True:
        payload = _gh_api(f"repos/{repo}/commits/{head}/check-runs?per_page=100&page={page}")
        runs = (payload or {}).get("check_runs") if isinstance(payload, dict) else None
        if not isinstance(runs, list):
            raise CampaignError(f"check runs at {head} unreadable")
        for run in runs:
            app = run.get("app") if isinstance(run.get("app"), dict) else {}
            workflow = _run_workflow(repo, str(run.get("details_url") or ""), workflows)
            key = (
                str(app.get("id") or app.get("slug") or ""),
                workflow,
                str(run.get("name") or "?"),
            )
            result = str(run.get("conclusion") or run.get("status") or "unknown")
            run_id = int(run.get("id") or 0)
            if key not in latest or run_id > latest[key][0]:
                latest[key] = (run_id, result)
        if len(runs) < 100:
            break
        page += 1
    for key in sorted(latest):
        found.append({"name": key[2], "kind": "check", "result": latest[key][1]})
    page = 1
    while True:
        combined = _gh_api(f"repos/{repo}/commits/{head}/status?per_page=100&page={page}")
        statuses = (combined or {}).get("statuses") if isinstance(combined, dict) else None
        if not isinstance(statuses, list):
            raise CampaignError(f"commit statuses at {head} unreadable")
        for status in statuses:
            name, state = str(status.get("context") or "?"), str(status.get("state") or "unknown")
            found.append({"name": name, "kind": "status", "result": state})
        if len(statuses) < 100:
            break
        page += 1
    return found


def fix_first_findings(checks: Sequence[dict[str, str]]) -> list[str]:
    """Every check at the head that is not green, as a refusal. Base-red counts as red."""
    findings: list[str] = []
    for item in sorted(checks, key=lambda c: (c.get("name") or "", c.get("kind") or "")):
        result = str(item.get("result") or "unknown")
        if result in FIX_FIRST_GREEN:
            continue
        code = "FIX_FIRST_CHECK_PENDING" if result in FIX_FIRST_PENDING else "FIX_FIRST_CHECK_RED"
        if code == "FIX_FIRST_CHECK_RED" and item.get("name") in FIX_FIRST_RED_EXEMPT:
            continue
        findings.append(
            f"{code}: {item.get('kind')} {item.get('name')} is {result}; "
            + (
                "wait for it"
                if code == "FIX_FIRST_CHECK_PENDING"
                else "fix it first as a lane in this campaign (red at base is still red)"
            )
        )
    return findings


def hold_findings(read: Callable[[], dict[str, Any]]) -> list[str]:
    """CAMPAIGN_HOLD while the campaign's registry record is HELD; unreadable is never released."""
    try:
        record = read()
    except Exception as exc:  # noqa: BLE001 - an unread hold is never a release
        return [f"CAMPAIGN_HOLD_UNKNOWN: the campaign hold could not be read ({exc})"]
    status = record.get("status")
    if status == "absent":
        return []
    hold = record.get("hold")
    if status != "ok" or not isinstance(hold, dict):
        why = record.get("reason") or f"registry status {status}"
        return [f"CAMPAIGN_HOLD_UNKNOWN: the campaign hold could not be read ({why})"]
    if hold.get("held"):
        return [f"CAMPAIGN_HOLD: the campaign is HELD since {hold.get('since') or 'unknown'}"]
    return []


def campaign_auditor_findings(
    repo: str, pr: int, head: str, auditors: Sequence[str], client: Any
) -> list[str]:
    """Why the campaign auditor's verdict does not carry ``repo#pr`` at ``head`` (empty if it does).

    Any well-formed ``AUDIT PASS|FAIL`` line at the head counts by its declared ``Auditor:``.
    A FAIL by a campaign auditor refuses; so does the absence of a PASS by one of them.
    """
    import audit_verdict  # noqa: PLC0415 - sibling module

    try:
        comments = list(client.issue_comments(repo, pr))
    except Exception as exc:  # noqa: BLE001 - unreadable verdicts are never a PASS
        return [f"CAMPAIGN_AUDITOR_UNREADABLE: {repo}#{pr} comments could not be read ({exc})"]
    named = set(auditors)
    passed = False
    failed: list[str] = []
    for comment in comments:
        body = str(comment.get("body") or "")
        line = audit_verdict._VERDICT_LINE.match(audit_verdict._first_line(body))
        if line is None or line.group("sha") != head:
            continue
        if line.group("repo").lower() != repo.lower() or int(line.group("pr")) != pr:
            continue
        who = audit_verdict._AUDITOR_LINE.search(body)
        auditor = who.group("value") if who else ""
        if auditor not in named:
            continue
        if line.group("verdict") == "PASS":
            passed = True
        else:
            failed.append(f"comment {comment.get('id')}")
    out: list[str] = []
    if failed:
        out.append(
            f"CAMPAIGN_AUDITOR_FAIL: a campaign auditor's AUDIT FAIL is at {head[:12]} "
            f"({', '.join(failed)})"
        )
    if not passed:
        out.append(
            f"CAMPAIGN_AUDITOR_PASS_MISSING: no AUDIT PASS by {', '.join(sorted(named))} at "
            f"{head[:12]}"
        )
    return out


#: M-FR01-011: GitHub mergeable states under which a ready line never stands. "unknown" is
#: GitHub still computing it: not proven mergeable, so not ready (L9-UNKNOWN-001).
NOT_MERGEABLE_STATES = frozenset({"dirty", "behind", "blocked", "unknown"})
#: The campaign's registered auditor sessions (M-FR01-011), beside campaign.json.
AUDITORS_FILE = "auditors.json"
AUDITORS_SCHEMA = "l9.cto-auditors/v1"


def auditors_path(workspace: Path) -> Path:
    return campaign_path(workspace).parent / AUDITORS_FILE


def registered_auditors(workspace: Path) -> list[str]:
    """The campaign's registered auditor sessions; empty when none is registered.

    An unreadable or malformed file is an error, never "no auditor" (L9-UNKNOWN-001).
    """
    path = auditors_path(workspace)
    if not path.exists():
        return []
    document = _read_json(path)
    sessions = document.get("auditors") if isinstance(document, dict) else None
    if (
        not isinstance(document, dict)
        or document.get("schema") != AUDITORS_SCHEMA
        or not isinstance(sessions, list)
        or not all(isinstance(item, str) and item for item in sessions)
    ):
        raise CampaignError(f"{path} is not a {AUDITORS_SCHEMA} document")
    return list(sessions)


def set_auditors(workspace: Path, sessions: Sequence[str]) -> list[str]:
    """Register the campaign's auditor sessions (replacing any earlier registration)."""
    load_campaign(workspace)  # only a campaign has auditors
    unique = list(dict.fromkeys(s for s in sessions if s))
    if not unique:
        raise CampaignError("auditor set needs at least one --session")
    _write_json(
        auditors_path(workspace),
        {
            "schema": AUDITORS_SCHEMA,
            "grants_permission": False,
            "auditors": unique,
            "updated_at": now_iso(),
        },
    )
    return unique


def _auditor_hold_record() -> dict[str, Any] | None:
    """CC-14: while the operator's AUDITOR HOLD stands (``ops/config/auditor-hold.json``,
    ``session_role.auditor_hold_active``), no auditor runs anywhere, so the tick's audit relay
    is inert exactly as for a campaign that records ``auditor none``: the master audits, and
    AWAITING_AUDIT, RELAY-DUE and CHECK-IN NOT STOPPABLE do not page a missing auditor. The
    unaudited heads stay in ``pending_audit``. An undeterminable hold is not a hold."""
    import session_role  # noqa: PLC0415

    held = getattr(session_role, "auditor_hold_active", None)
    try:
        active = bool(held()) if callable(held) else False
    except Exception:  # noqa: BLE001 - undeterminable: the relay keeps paging
        active = False
    if not active:
        return None
    return {"audited_by": "master", "reason": "AUDITOR HOLD (ops/config/auditor-hold.json)"}


def set_no_auditor(workspace: Path, *, reason: str) -> dict[str, Any]:
    """Record that no campaign auditor runs: the master audits (CTO-CAMPAIGN-LEDGER).

    The record replaces any registered auditor set and registers none, so the ready gate is
    exactly the no-auditor gate it already was. ``tick`` reads it to suppress AWAITING_AUDIT
    and RELAY-DUE, which only page an auditor that does not exist; the unaudited heads stay in
    ``pending_audit``. ``auditor set`` replaces it again.
    """
    load_campaign(workspace)  # only a campaign has auditors
    if not reason.strip():
        raise CampaignError("auditor none needs --reason (who audits instead, and why)")
    record = {"audited_by": "master", "reason": reason.strip(), "at": now_iso()}
    _write_json(
        auditors_path(workspace),
        {
            "schema": AUDITORS_SCHEMA,
            "grants_permission": False,
            "auditors": [],
            "no_auditor": record,
            "updated_at": record["at"],
        },
    )
    return record


def no_auditor_record(workspace: Path) -> dict[str, Any] | None:
    """The campaign's no-auditor record, or None when it registers auditors or nothing.

    Malformed is an error, never "no auditor" (L9-UNKNOWN-001).
    """
    registered = registered_auditors(workspace)  # validates the document
    path = auditors_path(workspace)
    if not path.exists():
        return None
    record = _read_json(path).get("no_auditor")
    if record is None:
        return None
    if (
        registered
        or not isinstance(record, dict)
        or record.get("audited_by") != "master"
        or not str(record.get("reason") or "").strip()
    ):
        raise CampaignError(f"{path} carries a malformed no_auditor record")
    return record


#: The campaign's ready gate for the ``ready_check`` in progress (M-FR01-003/011): the CLI sets
#: it for one call, so ``ready_check``'s own parameters (pinned by test_cto_fix_first: no
#: bypass parameter) stay unchanged. None outside a campaign CLI call: no campaign gate.
READY_GATE: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "READY_GATE", default=None
)


def campaign_ready_gate(
    verdict: dict[str, Any],
    *,
    auditors: Sequence[str] = (),
    hold: Callable[[], dict[str, Any]] | None = None,
    client: Any = None,
) -> dict[str, Any]:
    """``verdict`` refused under the campaign's own gates (CTO ANSWER M-FR01-003).

    With ``hold`` (the campaign's registry record reader) a HELD campaign refuses the ready
    line (CAMPAIGN_HOLD), and so does a hold that cannot be read (CAMPAIGN_HOLD_UNKNOWN).
    With ``auditors`` (the campaign's auditor sessions) the AUDIT PASS at the live head must
    be one of theirs, and a FAIL by one of them there refuses. A verdict with no live head
    is left as it is (it is already refused).
    """
    import audit_verdict  # noqa: PLC0415 - sibling module

    head = verdict.get("head")
    found = hold_findings(hold) if hold is not None else []
    if auditors and isinstance(head, str) and head:
        found += campaign_auditor_findings(
            verdict["repo"], verdict["pr"], head, auditors, client or audit_verdict.GhRestClient()
        )
    if not found:
        return verdict
    return {**verdict, "ready": False, "findings": [*verdict["findings"], *found]}


#: AUD-FRICTION F6 (CTO ANSWER): a PR whose base is not the default branch is never ready
#: on its own; its base has no ruleset, so no required CI is declared for it.
STACKED_ON_UNMERGED_BASE = "STACKED_ON_UNMERGED_BASE"
STACK_BASE_UNREADABLE = "STACK_BASE_UNREADABLE"


def _stack_base_findings(repo: str, pr: int, pull: Mapping[str, Any]) -> list[str]:
    """The ready line's stack-base findings for one pull (F6). A pull fact without base
    keys (a caller that does not model the base) adds none; an empty base is unreadable."""
    if "base" not in pull and "default_branch" not in pull:
        return []
    base, default = str(pull.get("base") or ""), str(pull.get("default_branch") or "")
    if not base or not default:
        return [
            f"{STACK_BASE_UNREADABLE}: {repo}#{pr}'s base or the repository's default branch "
            "could not be read; a base that cannot be read is never ready (fail closed)"
        ]
    if base == default:
        return []
    return [
        f"{STACKED_ON_UNMERGED_BASE}: {repo}#{pr} targets {base}, not {default}; required "
        f"CI: none declared (stack base). It becomes eligible once {base} has merged and "
        f"it has merged {default} in, with required CI green on {default}'s ruleset"
    ]


def _blocks_on_base(findings: Sequence[str]) -> bool:
    return any(f.startswith((STACKED_ON_UNMERGED_BASE, STACK_BASE_UNREADABLE)) for f in findings)


def audit_evidence_class(precondition: Any) -> str:
    """The evidence class of the verdict the ready line rests on (CIR-L10, operator CIR-D1 A).

    Read from the record ``merge_policy.evaluate`` itself accepted
    (``Precondition.audit_evidence``), never from a second read of the comment: a comment edited
    after evaluation must not be labelled by what it says now (Codex review on #2119).
    ``auditor-judgment (bundle not provided)`` when the accepted PASS cites no bundle;
    ``skill-bundle (verified)`` only when ``audit_verdict.verify`` re-verified the bundle it
    cites. No accepted verdict is ``none``: unavailable evidence is never reported as verified.
    """
    return getattr(precondition, "audit_evidence", None) or "none"


def ready_check(
    repo: str,
    pr: int,
    *,
    fetch: Callable[[str, int], dict[str, Any]] | None = None,
    verdict_client: Any = None,
    checks_client: Any = None,
    merge_facts: Any = None,
    all_checks: Callable[[str, str], Sequence[dict[str, str]]] | None = None,
) -> dict[str, Any]:
    """Item 2: may ``CTO-STATUS: ready-to-merge`` stand for ``repo#pr`` at its live head?

    Only when ``merge_policy.evaluate`` (the merge precondition's own reader) finds a
    well-formed ``AUDIT PASS <repo>#<pr>@<head>`` comment at the live head (or a proven pure
    merge of the base into an audited head, B2) and every required check green there, and
    (FIX-FIRST, 2026-12-08) every other check run and commit status at that head is green
    too: a failing check, required or not, and whether or not it also fails at base, refuses
    the ready line. Unreadable checks refuse it. There is no accept-known-failure option.
    Anything else refuses the ready line, naming each finding.

    CIR-L10 (operator CIR-D1 A): a PASS citing no audit bundle is eligible on the auditor's
    judgment. ``audit_evidence`` records the evidence class honestly (``audit_evidence_class``,
    never "verified" without a re-verified bundle) and ``pending_bindings`` names the Bind
    coordinates still pending (F-AUD-DCB): reported, never a blocker by themselves.
    Read-only: it merges nothing and grants nothing.
    """
    import audit_verdict  # noqa: PLC0415 - sibling modules
    import merge_policy  # noqa: PLC0415

    pull = (fetch or fetch_pull)(repo, pr)
    if pull.get("state") != "open":
        return {
            "repo": repo,
            "pr": pr,
            "head": pull.get("head"),
            "ready": False,
            "findings": [f"PR_NOT_OPEN: state {pull.get('state')}"],
            "grants_permission": False,
        }
    if checks_client is None:
        import stack_safe_merge  # noqa: PLC0415 - reuse its live required-check reader

        checks_client = stack_safe_merge.LiveRequiredChecks()
    result = merge_policy.evaluate(
        repo,
        pr,
        pull["head"],
        verdict_client=verdict_client or audit_verdict.GhRestClient(),
        checks_client=checks_client,
        merge_facts=merge_facts or merge_policy.GhMergeFacts(),
    )
    findings = [f"{f.code}: {f.detail}" for f in result.findings]
    findings.extend(_stack_base_findings(repo, pr, pull))
    try:
        head_checks = (all_checks or live_head_checks)(repo, pull["head"])
    except Exception as exc:  # noqa: BLE001 - unreadable is never green
        fix_first = [f"FIX_FIRST_CHECKS_UNREADABLE: {exc}"]
    else:
        fix_first = fix_first_findings(head_checks)
    # M-FR01-011: #1717 was reported READY while GitHub showed mergeable_state "dirty".
    mergeable = pull.get("mergeable_state")
    if mergeable in NOT_MERGEABLE_STATES:
        fix_first.append(
            f"MERGEABLE_STATE_{str(mergeable).upper()}: GitHub reports mergeable_state "
            f"{mergeable!r} at {pull['head'][:12]}; merge the base or repair it first"
        )
    # The accepted record's own Bind; an evaluation that names none leaves the skill's pending.
    binds = getattr(result, "pending_bindings", None)
    verdict = {
        "repo": repo,
        "pr": pr,
        "head": pull["head"],
        "ready": bool(result.met) and not fix_first and not _blocks_on_base(findings),
        "findings": findings + fix_first,
        "verdict_comment": result.verdict_comment,
        "audit_evidence": audit_evidence_class(result),
        "pending_bindings": list(audit_verdict.pending_bindings() if binds is None else binds),
        "grants_permission": False,
    }
    gate = READY_GATE.get()
    if gate is None:
        return verdict
    return campaign_ready_gate(
        verdict, auditors=gate["auditors"], hold=gate["hold"], client=verdict_client
    )


# --------------------------------------------------------------------------
# B1: liveness: stalled children, usage-limit wakes, unacknowledged sends

#: Pool states that mean a lane still has work in flight.
OPEN_WORK_STATES = frozenset({"assigned", "working", "question", "blocked"})
SENDS_SCHEMA = "l9.cto-sends/v1"
#: READY (PROTO-PERSIST item m): the CTO sent an audited PR on to merge; recorded with ``--pr``
#: so the check-in tick sees the verdict acted on.
SEND_KINDS = ("ASSIGN", "ANSWER", "DIRECTIVE", "REMEDIATE", "TRANSFER", "READY")
#: A wake after a usage-limit reset waits this long past the reset (MODE.yaml check_in).
USAGE_RESET_GRACE_MIN = 2
#: Mirrors decisions.schema.json ``decisions[].id`` (#1351).
_DECISION_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]*$")
_DECISION_ID_RULE = (
    "must start with a letter and contain only letters, digits, '_', '.' or '-' (e.g. D15, CG-D3)"
)
_SEND_ID = re.compile(r"^[A-Za-z][A-Za-z0-9._-]{0,63}$")


def sends_path(workspace: Path) -> Path:
    return state_dir(workspace) / "sends.json"


def load_sends(workspace: Path) -> dict[str, Any]:
    path = sends_path(workspace)
    if not path.is_file():
        return {"schema": SENDS_SCHEMA, "sends": []}
    document = _read_json(path)
    if not isinstance(document, dict) or document.get("schema") != SENDS_SCHEMA:
        raise CampaignError(f"{path} is not a {SENDS_SCHEMA} ledger")
    if not isinstance(document.get("sends"), list):
        raise CampaignError(f"{path} has no sends list")
    return document


def record_send(
    workspace: Path, *, send_id: str, to: str, kind: str, pr: str | None = None
) -> dict[str, Any]:
    """Record one ANSWER/DIRECTIVE/... the CTO sent; its id must be echoed back (B1).

    ``pr`` (``<repo>#<n>`` or ``<n>``) names the pull request the send acts on, so the
    check-in tick counts it as the CTO's action on that PR's audit verdict (item m).
    """
    if not _SEND_ID.match(send_id):
        raise CampaignError(f"send id {send_id!r} must match {_SEND_ID.pattern}")
    if kind not in SEND_KINDS:
        raise CampaignError(f"send kind {kind!r} is not one of {', '.join(SEND_KINDS)}")
    if not to.strip():
        raise CampaignError("--to names the receiving session")
    if kind == "READY" and not (pr and str(pr).strip()):
        # Without the PR, a READY send can never count as acting on that PR's verdict.
        raise CampaignError("a READY send names the PR it sent to merge (--pr <repo>#<n>)")
    document = load_sends(workspace)
    if any(s.get("id") == send_id for s in document["sends"]):
        raise CampaignError(f"send id {send_id} already recorded")
    entry = {"id": send_id, "to": to.strip(), "kind": kind, "sent_at_utc": now_iso(), "acked": None}
    if pr is not None and str(pr).strip():
        entry["pr"] = str(pr).strip()
    document["sends"].append(entry)
    _write_json(sends_path(workspace), document)
    return entry


def ack_send(workspace: Path, send_id: str, *, how: str) -> bool:
    document = load_sends(workspace)
    for entry in document["sends"]:
        if entry.get("id") == send_id and not entry.get("acked"):
            entry["acked"] = {"how": how, "at_utc": now_iso()}
            _write_json(sends_path(workspace), document)
            return True
    return False


def _acked_in_events(lines: Sequence[str], send: dict[str, Any]) -> bool:
    """True when a CTO-* line from the receiving session names the send id."""
    token = re.compile(rf"(?<![A-Za-z0-9._-]){re.escape(str(send['id']))}(?![A-Za-z0-9._-])")
    for line in lines:
        session, _, rest = line.partition(" ")
        if session == send["to"] and token.search(rest):
            return True
    return False


#: PR states after which a send about that PR's lane can no longer be acted on.
_LANE_OVER_STATES = frozenset({"merged", "closed"})


def _archived_sessions(dump: Any) -> set[str]:
    """Sessions a ``list_sessions`` dump reports archived (``SESSION_STATUS_ARCHIVED``)."""
    out: set[str] = set()
    for row in _rows_of(dump):
        session = str(row.get("id") or row.get("session_id") or "")
        status = _host_state(row.get("status") or row.get("session_status"), "session_status_")
        if session and status == "archived":
            out.add(session)
    return out


def _send_over(
    entry: Mapping[str, Any],
    observations: Mapping[str, Mapping[str, Any]],
    pool: Sequence[dict[str, Any]],
    archived: set[str],
    single_repo: str | None,
) -> str | None:
    """Why ``entry``'s lane is over (its PR merged/closed, its builder archived), else None."""
    to = str(entry.get("to") or "")
    if any(same_session_id(to, session) for session in archived):
        return f"builder {to} is archived"
    keys = list(observations)
    named = entry.get("pr")
    if named:
        key = _pr_key(str(named), keys)
        targets = [key] if key is not None else []
    else:
        lanes = [p for p in pool if p.get("session") and same_session_id(str(p["session"]), to)]
        targets = []
        for lane in lanes:
            targets += [
                f"{repo}#{number}" for repo, number in entry_pr_refs(lane, single_repo) if repo
            ]
    if not targets:
        return None
    states = [str((observations.get(key) or {}).get("state") or "unknown") for key in targets]
    if all(state in _LANE_OVER_STATES for state in states):
        return "lane PR " + ", ".join(f"{k} {s}" for k, s in zip(targets, states, strict=True))
    return None


def unacked_lines(
    workspace: Path,
    *,
    cadence_min: int,
    event_lines: Sequence[str] = (),
    now: datetime | None = None,
    observations: Mapping[str, Mapping[str, Any]] | None = None,
    pool: Sequence[dict[str, Any]] | None = None,
    children: Any = None,
    single_repo: str | None = None,
) -> list[str]:
    """``UNACKED`` for every send not echoed within one cadence; acks found are recorded.

    With ``observations`` (and the campaign ``pool``) or a ``children`` dump, a send whose lane
    is over ages out instead: its PR (the one it names, else every PR of the receiving
    builder's lane) is observed merged or closed, or the receiving builder is archived. The
    send is marked ``aged_out`` with the reason and one ``AGED_OUT`` line is reported, then it
    is silent. An unobserved or unknown PR state never ages a send out (L9-UNKNOWN-001).
    """
    document = load_sends(workspace)
    moment = now or datetime.now(UTC)
    lines: list[str] = []
    changed = False
    archived = _archived_sessions(children) if children is not None else set()
    for entry in document["sends"]:
        if entry.get("acked") or entry.get("aged_out"):
            continue
        if event_lines and _acked_in_events(event_lines, entry):
            entry["acked"] = {"how": "echoed in a CTO-* line", "at_utc": now_iso()}
            changed = True
            ledger_stamp_acks(workspace, [str(entry.get("id") or "")])
            continue
        why = _send_over(entry, observations or {}, pool or (), archived, single_repo)
        if why is not None:
            entry["aged_out"] = {"why": why, "at_utc": now_iso()}
            changed = True
            lines.append(f"AGED_OUT {entry['id']} {entry['kind']} to {entry['to']}: {why}")
            continue
        sent = _parse_time(str(entry.get("sent_at_utc") or ""))
        if sent is None:
            lines.append(
                f"UNACKED {entry['id']} {entry['kind']} to {entry['to']} (send time unreadable)"
            )
            continue
        if (moment - sent).total_seconds() > cadence_min * 60:
            lines.append(
                f"UNACKED {entry['id']} {entry['kind']} to {entry['to']} "
                f"sent {operator_time.format_operator_time(sent)}, not echoed within "
                f"{cadence_min} min"
            )
    if changed:
        _write_json(sends_path(workspace), document)
    return lines


def _rows_of(dump: Any) -> list[dict[str, Any]]:
    if isinstance(dump, dict) and "data" not in dump and isinstance(dump.get("ccr"), dict):
        dump = dump["ccr"]  # the host's list_sessions page, as the MCP tool returns it
    rows = dump.get("data") if isinstance(dump, dict) else dump
    if not isinstance(rows, list):
        raise CampaignError("children dump is neither a list_sessions response nor a list")
    return [row for row in rows if isinstance(row, dict)]


#: A child whose host record has not moved this long after creation, and that carries no task
#: or post-turn summary, was created but never started its first turn (SWARM-LAUNCH).
NEVER_STARTED_ACTIVITY_S = 60
#: How old such a record must be before it is reported: a just-created child gets this long to
#: start.
NEVER_STARTED_GRACE_S = 300


def _host_state(value: Any, prefix: str) -> str:
    """A host state as the bare lower-case word: ``SESSION_STATUS_BUCKET_FAILED`` -> ``failed``."""
    text = str(value or "").strip().lower()
    return text[len(prefix) :] if text.startswith(prefix) else text


def _never_started(row: dict[str, Any], now: datetime) -> datetime | None:
    """The creation time of a child that was created and never started, else None."""
    if row.get("task_summary") or row.get("post_turn_summary"):
        return None
    created = _parse_time(str(row.get("created_at") or ""))
    updated = _parse_time(str(row.get("updated_at") or ""))
    if created is None or updated is None:
        return None
    if (updated - created).total_seconds() > NEVER_STARTED_ACTIVITY_S:
        return None
    if (now - created).total_seconds() < NEVER_STARTED_GRACE_S:
        return None
    return created


def stalled_children(
    dump: Any, pool: Sequence[dict[str, Any]], *, now: datetime | None = None
) -> list[str]:
    """``STALLED`` lines from a saved ``list_sessions(children: true)`` response.

    A child is stalled when its last turn failed, when its worker disconnected, or when it
    is idle or archived while its pool lane still has open work. A child that was created and never
    started its first turn is ``NEVER-STARTED``: relaunch it (SWARM-LAUNCH). Every tick wakes
    each one (MODE.yaml check_in). A child absent from the pool is reported as such, never
    ignored. Host spellings (``SESSION_STATUS_BUCKET_FAILED``, ``session_status``) and the
    bare words are read alike.
    """
    moment = now or datetime.now(UTC)
    by_session = {str(entry.get("session")): entry for entry in pool if entry.get("session")}
    lines: list[str] = []
    for row in _rows_of(dump):
        session = str(row.get("id") or row.get("session_id") or "")
        if not session:
            continue
        entry = by_session.get(session)
        lane = (entry or {}).get("lane") or "-"
        state = (entry or {}).get("state") or "-"
        bucket = _host_state(row.get("status_bucket"), "session_status_bucket_")
        status = _host_state(row.get("status") or row.get("session_status"), "session_status_")
        created = _never_started(row, moment)
        if created is not None and entry is not None:
            lines.append(
                f"NEVER-STARTED {session} (lane {lane}): created "
                f"{operator_time.format_operator_time(created)}, no turn since; relaunch it"
            )
        elif status == "archived" and state in OPEN_WORK_STATES:
            lines.append(
                f"STALLED {session} archived with open work (lane {lane}, state {state}); "
                "unarchive it or give the lane to another session"
            )
        elif bucket == "failed":
            lines.append(f"STALLED {session} failed (lane {lane}); wake it")
        elif row.get("connection_status") == "disconnected":
            lines.append(f"STALLED {session} disconnected (lane {lane}); wake it")
        elif (status == "idle" or bucket == "completed") and state in OPEN_WORK_STATES:
            lines.append(
                f"STALLED {session} idle with open work (lane {lane}, state {state}); wake it"
            )
        elif entry is None:
            lines.append(f"UNPOOLED {session} {bucket or status or 'unknown'}: not in the pool")
    return lines


def usage_wake_lines(resets: Sequence[str]) -> tuple[list[str], list[dict[str, str]]]:
    """``SESSION=ISO`` usage-limit resets -> the wake time, reset plus the grace period."""
    lines: list[str] = []
    wakes: list[dict[str, str]] = []
    for raw in resets:
        session, sep, when = raw.partition("=")
        stamp = _parse_time(when.strip()) if sep else None
        if not session.strip() or stamp is None:
            raise CampaignError(f"--usage-reset must be SESSION=ISO-8601 with a zone, got {raw!r}")
        wake = stamp + timedelta(minutes=USAGE_RESET_GRACE_MIN)
        wakes.append(
            {
                "session": session.strip(),
                "wake_at_utc": wake.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            }
        )
        lines.append(
            f"WAKE {session.strip()} at {operator_time.format_operator_time(wake)} "
            f"(usage-limit reset + {USAGE_RESET_GRACE_MIN} min): schedule send_later"
        )
    return lines, wakes


def parentage_lines(dump: Any, pool: Sequence[dict[str, Any]], cto_session: str) -> list[str]:
    """PROTO-NEST: each pool session's host parent, from a saved ``list_sessions`` response.

    Operator directive 2026-12-08: "surgically add to cto protocol: master cto must nest all
    sub-cto children under master cto to keep the workspace organized... and each sub-cto
    must nest their coding-agent children under them". A pool session is the campaign CTO's
    child, so its ``parent_session_id`` is ``cto_session``:

    * ``MISPARENTED`` when it names another session: launched from the wrong parent or for
      another CTO's pool (a finding);
    * ``OPERATOR-LAUNCHED`` when it has none: the operator started it directly (the desktop
      app, a Foundation writer). It is recorded, never failed.
    A pool session the dump does not list is left to ``pool_summary_lines`` (UNKNOWN)."""
    rows = {str(r.get("id") or r.get("session_id") or ""): r for r in _rows_of(dump)}
    lines: list[str] = []
    for entry in pool:
        session = str(entry.get("session") or "")
        row = rows.get(session)
        if not session or row is None:
            continue
        lane = entry.get("lane") or "-"
        parent = str(row.get("parent_session_id") or "").strip()
        if not parent:
            lines.append(
                f"OPERATOR-LAUNCHED {session} (lane {lane}): no parent session; recorded, "
                "not a finding"
            )
        elif not same_session_id(parent, cto_session):
            lines.append(
                f"MISPARENTED {session} (lane {lane}): parent {parent}, not this campaign's CTO "
                f"{cto_session}; launch its replacement from {cto_session} or move the lane to "
                "the campaign of its parent"
            )
    return lines


def pool_summary_lines(dump: Any, pool: Sequence[dict[str, Any]]) -> list[str]:
    """Item 15: per pool session, ``post_turn_summary.needs_action`` and ``status_category``.

    Read from a saved ``list_sessions(children: true)`` response. A pool session the dump
    does not list is reported ``UNKNOWN``, never skipped.
    """
    rows = {str(r.get("id") or r.get("session_id") or ""): r for r in _rows_of(dump)}
    lines: list[str] = []
    for entry in pool:
        session = str(entry.get("session") or "")
        if not session:
            continue
        row = rows.get(session)
        if row is None:
            lines.append(f"POOL {session} UNKNOWN: not in the list_sessions dump")
            continue
        summary = row.get("post_turn_summary")
        summary = summary if isinstance(summary, dict) else {}
        category = summary.get("status_category") or "-"
        needs = summary.get("needs_action")
        needs_text = str(needs).strip() if needs not in (None, False, "") else "-"
        lines.append(
            f"POOL {session} lane={entry.get('lane') or '-'} status_category={category} "
            f"needs_action={needs_text}"
        )
    return lines


def unanswered_question_lines(
    workspace: Path, event_lines: Sequence[str], *, now: datetime | None = None
) -> list[str]:
    """Item 15: every CTO-QUESTION with no ANSWER/DIRECTIVE send to its session after it.

    ``event_lines`` are ``digest`` lines (``<session> <time> <CTO-* line>``). The sends
    ledger is the record of answers; a question older than every send to its session is
    unanswered and printed with its age, oldest first.
    """
    sends = load_sends(workspace)["sends"]
    moment = now or datetime.now(UTC)
    found: list[tuple[datetime, str]] = []
    for line in event_lines:
        session, _, rest = line.partition(" ")
        stamp_raw, _, text = rest.partition(" ")
        if not text.startswith("CTO-QUESTION:"):
            continue
        asked = _parse_time(stamp_raw)
        if asked is None:
            found.append((moment, f"UNANSWERED {session} (time unreadable) {text[:160]}"))
            continue
        answered = any(
            s.get("to") == session
            and s.get("kind") in ("ANSWER", "DIRECTIVE")
            and (sent := _parse_time(str(s.get("sent_at_utc") or ""))) is not None
            and sent >= asked
            for s in sends
        )
        if not answered:
            age = int((moment - asked).total_seconds() // 60)
            found.append(
                (
                    asked,
                    f"UNANSWERED {session} asked {operator_time.format_operator_time(asked)} "
                    f"({age} min): {text[:160]}",
                )
            )
    return [text for _, text in sorted(found, key=lambda item: item[0])]


def invariant_lines(campaign: dict[str, Any]) -> list[str]:
    """Item 13: a lane that introduces a repo-wide invariant must not run beside siblings.

    For every in-flight lane that declares ``introduces_invariant``, the in-flight sibling
    lanes on the same repository are named: the CTO serializes the lane or pre-applies the
    invariant to them (witness: sce #81/#83, a re-push and re-audit on 6 PRs).
    """
    default_repo = campaign["repos"][0] if len(campaign["repos"]) == 1 else None
    live = [
        e
        for e in campaign.get("pool") or []
        if e.get("lane") and e.get("state") in OPEN_WORK_STATES
    ]
    lines: list[str] = []
    for entry in live:
        invariant = entry.get("introduces_invariant")
        if not invariant:
            continue
        repo = entry.get("repo") or default_repo
        siblings = sorted(
            {
                str(o["lane"])
                for o in live
                if o is not entry and (o.get("repo") or default_repo) == repo
            }
        )
        if siblings:
            lines.append(
                f"SERIALIZE lane {entry['lane']} introduces invariant {invariant!r}; "
                f"{len(siblings)} sibling lane(s) in flight ({', '.join(siblings)}): serialize "
                "it or pre-apply the invariant to them"
            )
    return lines


#: PROTO-SWARM item 4: a child's ready line, ``CTO-STATUS: ready-to-merge <pr> <head sha>``
#: as :func:`events_digest` prefixes it with ``<session> <time>``.
_READY_STATUS_LINE = re.compile(
    r"^(?P<session>\S+) \S+ CTO-STATUS:\s*ready-to-merge\s+"
    r"(?:(?P<repo>[\w.-]+/[\w.-]+))?#?(?P<pr>[1-9][0-9]*)\s+(?:@\s*)?(?P<sha>[0-9a-fA-F]{7,40})\b"
)


def ready_head_mismatch_lines(
    event_lines: Sequence[str], observations: dict[str, dict[str, Any]]
) -> list[str]:
    """READY_HEAD_MISMATCH for each campaign PR whose latest ready line names a stale head.

    A ready line binds the head it names only (PROTO-SWARM item 4): when the live head
    differs it is void, and is said every tick. A live head that could not be read is
    READY_HEAD_UNKNOWN, never a match. A bare ``#N`` resolves to the one campaign PR with
    that number; a ready line for a PR outside the campaign is not judged here.
    """
    latest: dict[str, tuple[str, str]] = {}
    for line in event_lines:
        match = _READY_STATUS_LINE.match(line)
        if not match:
            continue
        number = match.group("pr")
        if match.group("repo"):
            key = f"{match.group('repo')}#{number}"
        else:
            keys = [k for k in observations if k.endswith(f"#{number}")]
            if len(keys) != 1:
                continue
            key = keys[0]
        if key in observations:
            latest[key] = (match.group("sha").lower(), match.group("session"))
    out: list[str] = []
    for key in sorted(latest):
        sha, session = latest[key]
        head = str(observations[key].get("head") or "").lower()
        if not head or observations[key].get("state") == "unknown":
            out.append(
                f"READY_HEAD_UNKNOWN {key} ready@{sha[:12]} ({session}): the live head could "
                "not be read, so the ready line is not confirmed"
            )
        elif not head.startswith(sha):
            out.append(
                f"READY_HEAD_MISMATCH {key} ready@{sha[:12]} live@{head[:12]} ({session}): "
                "the ready line is void at the live head; re-run ready-check"
            )
    return out


def tick(
    workspace: Path,
    *,
    observer: Callable[[str, int], dict[str, Any]] | None = None,
    all_open: bool = False,
    lane_matrix: Path | None = None,
    children: Any = None,
    usage_resets: Sequence[str] = (),
    events: Any = None,
    audit: bool = False,
    audit_checker: Callable[[str, int, str], str] | None = None,
    audit_reader: Callable[[str, int, str], str] | None = None,
    earlier_auditors: Callable[[str, int], Sequence[str] | None] | None = None,
    auditors: Sequence[str] = (),
    now: datetime | None = None,
    mode_path: Path | None = None,
    pec_queue: Path | None = None,
    pec_counter: Callable[[], int] | None = None,
    pec_cap: int | None = None,
    pec_open_prs: Callable[[str], Any] | None = None,
    tree: Any = None,
    runtime_reader: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    campaign = load_campaign(workspace)
    # Parsed before anything is observed or written: a bad matrix changes no state.
    lanes = _read_lane_matrix(lane_matrix) if lane_matrix is not None else None
    train, train_path = load_train(workspace, campaign)
    unplaced: list[str] = []
    targets = campaign_prs(campaign, train, unplaced)
    observe_fn = observer or observe
    observations = {f"{repo}#{pr}": observe_fn(repo, pr) for repo, pr in targets}
    previous_digest = campaign["checkin"]["last_digest"]
    current = digest(observations)
    baseline = load_snapshot(workspace, previous_digest)
    lines = [] if current == previous_digest else delta(baseline, observations)
    if current != previous_digest and not lines and previous_digest is not None:
        # The digest moved but the recorded baseline was lost or tampered with.
        lines = [f"BASELINE {len(observations)} PR(s) re-observed; previous snapshot unavailable"]
    # Notices addressed to this campaign: each once. An unreadable registry is
    # reported every tick and marks nothing seen (UNKNOWN, never empty).
    seen = set(_seen_notices(workspace))
    notices, unknown = campaign_notices(campaign)
    fresh = [key for key in sorted(notices) if key not in seen]
    lines.extend(notices[key] for key in fresh)
    lines.extend(unknown)
    # FP-2 item 1: reported every tick, so an unplaceable PR is never silently untracked.
    lines.extend(f"UNPLACED {item}: no repository; record it as owner/name#n" for item in unplaced)
    # B1 liveness: reported every tick it is asked for, never part of the delta digest.
    liveness: list[str] = []
    if children is not None:
        liveness.extend(stalled_children(children, campaign.get("pool") or []))
        liveness.extend(pool_summary_lines(children, campaign.get("pool") or []))
        liveness.extend(
            parentage_lines(children, campaign.get("pool") or [], str(campaign["cto_session"]))
        )
    wake_lines, wakes = usage_wake_lines(usage_resets)
    liveness.extend(wake_lines)
    event_lines = digest_dump(events, since=None, session=None) if events is not None else []
    liveness.extend(
        unacked_lines(
            workspace,
            cadence_min=int(campaign["checkin"]["cadence_min"]),
            event_lines=event_lines,
            now=now,
            observations=observations,
            pool=campaign.get("pool") or [],
            children=children,
            single_repo=campaign["repos"][0] if len(campaign["repos"]) == 1 else None,
        )
    )
    ledger_ack_from_events(workspace, event_lines)
    liveness.extend(unanswered_question_lines(workspace, event_lines))
    liveness.extend(ready_head_mismatch_lines(event_lines, observations))
    liveness.extend(invariant_lines(campaign))
    # PEC-VELOCITY (operator directive 2026-12-08: "don't let work that can be done sit
    # in que needlessly EVER"): every check-in computes the READY set of the /lcto-pec
    # lane queue; running < cap with ready > 0 is IDLE_CAPACITY. Level-triggered,
    # outside the delta digest; an unreadable queue or count is named, never skipped.
    # C4 (ADR-0063): the lane graph is the one readiness authority for CTO lanes. Built
    # once here so the PEC fill below takes its dependency status from the same answer the
    # report and the dispatch gate use, never from the queue's own `done` flags.
    graph: dict[str, Any] | None = None
    if lanes is not None:
        graph = lane_graph.build(
            lanes,
            pool=campaign["pool"],
            observations=observations,
            repo=campaign["repos"][0] if len(campaign["repos"]) == 1 else None,
            qualifications=ledger_qualifications(workspace),
        )
    pec_result: dict[str, Any] | None = None
    if pec_queue is not None:
        try:
            pec_fill = consumer_registry.provider(FILL_POINT)
        except consumer_registry.ProviderUnavailable as exc:
            liveness.append(
                f"PEC_QUEUE UNAVAILABLE {pec_queue}: optional consumer {FILL_CONSUMER}: {exc}"
            )
        else:
            try:
                pec_result = pec_fill.observe(
                    pec_queue,
                    counter=pec_counter,
                    cap=pec_cap,
                    open_prs=pec_open_prs,
                    dependency_states=(
                        lane_graph.dependency_states(graph) if graph is not None else None
                    ),
                )
            except pec_fill.PecFillError as exc:
                liveness.append(f"PEC_QUEUE UNKNOWN {pec_queue}: {exc}")
            else:
                liveness.extend(pec_result["idle_lines"])
                liveness.extend(pec_result.get("lost_lines") or [])
                liveness.extend(pec_fill.wait_lines(pec_result))

    # Item 1: the previous check-in, reported so a master can see a dormant CTO. The registry
    # copy (cto_claims put_checkin) is PR-G's; this is the campaign's own record.
    # AUDIT-LIVENESS, level-triggered and outside the delta digest. The tick CLI always reads
    # verdicts; a library call that passes no reader is NOT_EVALUATED, never "nothing pending".
    awaiting_lines: list[str] = []
    pending: list[dict[str, Any]] | None = None
    waiting_since: dict[str, str] = {}
    verdict_states: dict[str, str] = {}
    if audit_reader is not None:
        # One verdict read per head per tick, shared by AWAITING_AUDIT and item m.
        raw_reader = audit_reader
        verdict_cache: dict[tuple[str, int, str], str] = {}

        def cached_reader(repo: str, pr: int, head: str) -> str:
            slot = (repo, pr, head)
            if slot not in verdict_cache:
                verdict_cache[slot] = raw_reader(repo, pr, head)
            return verdict_cache[slot]

        for key, obs in observations.items():
            if obs.get("state") == "open" and obs.get("head"):
                repo_name, _, number = key.rpartition("#")
                verdict_states[key] = cached_reader(repo_name, int(number), str(obs["head"]))

        awaiting_lines, pending, waiting_since = pending_audit(
            observations, cached_reader, _awaiting_since(workspace), now or datetime.now(UTC)
        )
    # RELAY-DUE: a head an idle auditor has not picked up within the threshold (CTO ASSIGN
    # RELAY-DUE). Detection only, outside the delta digest, like AWAITING_AUDIT.
    relay_lines, relay_entries = relay_due(
        pending,
        children,
        auditors,
        relay_due_threshold_min(int(campaign["checkin"]["cadence_min"]), mode_path),
        now or datetime.now(UTC),
        earlier=None
        if earlier_auditors is None
        else {
            str(entry["pr"]): earlier_auditors(
                str(entry["pr"]).rpartition("#")[0], int(str(entry["pr"]).rpartition("#")[2])
            )
            for entry in pending or []
        },
    )
    # CTO-CAMPAIGN-LEDGER: a campaign that records no auditor (the master audits) has no one
    # for AWAITING_AUDIT or RELAY-DUE to page. Those lines are suppressed and one line says
    # why; the unaudited heads stay in ``pending_audit`` and ``stoppable`` is unchanged.
    no_auditor = no_auditor_record(workspace) or _auditor_hold_record()
    if no_auditor is not None:
        if awaiting_lines or relay_lines:
            liveness.append(
                f"AUDIT_BY_MASTER {len(awaiting_lines)} head(s) unaudited: no campaign auditor "
                f"runs ({no_auditor['reason']}); AWAITING_AUDIT and RELAY-DUE suppressed"
            )
        awaiting_lines, relay_lines, relay_entries = [], [], []
    # Item m (PROTO-PERSIST): an audit verdict or a builder question the CTO has not acted on
    # within one check-in, and a ready-to-merge line whose head is not the audited live head.
    moment = now or datetime.now(UTC)
    cadence = int(campaign["checkin"]["cadence_min"])
    sends_now = load_sends(workspace)["sends"]
    pool_now = campaign.get("pool") or []
    single_repo = campaign["repos"][0] if len(campaign["repos"]) == 1 else None
    previous_tick_raw = _snapshot_field(workspace, "tick_at")
    previous_sweep = _snapshot_field(workspace, "sweep_findings") or []
    previous_tokens = _snapshot_field(workspace, "sweep_obligation_tokens")
    previous_stood = _snapshot_field(workspace, "stood_down_since") or {}
    unacted_lines, verdict_seen, verdict_bounds = verdict_unacted(
        observations,
        verdict_states,
        _verdict_since(workspace),
        sends_now,
        pool_now,
        single_repo,
        cadence,
        moment,
        posted_after=_verdict_posted_after(workspace),
        previous_tick=_parse_time(str(previous_tick_raw)) if previous_tick_raw else None,
        event_lines=event_lines,
    )
    question_lines = question_unanswered(event_lines, sends_now, pool_now, cadence, moment)
    ready_lines = (
        ready_head_lines(event_lines, observations, verdict_states)
        if audit_reader is not None
        else []
    )
    previous_tick = campaign["checkin"].get("last_tick_at")
    previous_stamp = _parse_time(str(previous_tick)) if previous_tick else None
    last_checkin = operator_time.format_operator_time(previous_stamp) if previous_stamp else "never"
    if children is not None:
        liveness.insert(0, f"LAST_CHECKIN {last_checkin}")
    campaign["checkin"]["last_tick_at"] = now_iso()
    campaign["checkin"]["last_digest"] = current
    save_campaign(workspace, campaign)
    _write_json(
        snapshot_path(workspace),
        {
            "schema": SNAPSHOT_SCHEMA,
            "digest": current,
            "observations": observations,
            "notices_seen": sorted(seen | set(fresh)),
            "awaiting_since": waiting_since,
            "verdict_since": verdict_seen,
            "verdict_posted_after": verdict_bounds,
            "tick_at": moment.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            # F-fpintel-03: binds these observations to campaign.json checkin.last_tick_at,
            # so a packet refuses a snapshot from another tick.
            "campaign_tick_at": campaign["checkin"]["last_tick_at"],
        },
    )
    sweep: list[str] = []
    action_token = ""
    stood_now: dict[str, str] = {}
    has_ledger = ledger_present(workspace) or ledger_ref_path(workspace).is_file()
    obligation_tokens: dict[str, str] = {}
    if tree is not None or has_ledger:
        ledger_read = _sweep_ledger(workspace)
        sweep = sweep_lines(
            workspace,
            tree=tree if tree is not None else {"data": []},
            campaign=campaign,
            observations=observations,
            now=moment,
            cadence_min=cadence,
            stood_down_since=previous_stood if isinstance(previous_stood, dict) else {},
            ledger=ledger_read,
        )
        if tree is None:
            # No session dump was given, so nothing about sessions was observed: only the
            # ledger lines stand. A census line here would describe a dump that does not exist.
            sweep = [line for line in sweep if line.startswith("LEDGER")]
        action_token = sweep_action_token(workspace, campaign)
        prior_sweep = previous_sweep if isinstance(previous_sweep, list) else []
        prior_tokens = previous_tokens if isinstance(previous_tokens, dict) else {}
        obligation_tokens = sweep_obligation_tokens(
            workspace, campaign, sweep, ledger_doc=ledger_read[0]
        )
        sweep.extend(
            finding_unacted_lines(
                workspace,
                sweep,
                prior_sweep,
                action_token=action_token,
                tokens=obligation_tokens,
                previous_tokens=prior_tokens,
            )
        )
        kept_findings = [line for line in sweep if not line.startswith("FINDING-UNACTED")]
        if ledger_read[1] or tree is None:
            # What this sweep could not observe (an unreadable ledger, sessions without a
            # dump) it says nothing about. What the last sweep that could observe it found
            # stays on record: unobserved is not resolved.
            carried = [
                str(line)
                for line in prior_sweep
                if (
                    ledger_read[1]
                    and str(line).startswith("LEDGER")
                    and not str(line).startswith(LEDGER_UNAVAILABLE)
                )
                or (
                    tree is None
                    and str(line).split()[:1] in (["STAND-DOWN-CANDIDATE"], ["ARCHIVE-DUE"])
                )
            ]
            kept_findings.extend(line for line in carried if line not in kept_findings)
            for line in carried:
                key = _finding_key(line)
                if key in prior_tokens:
                    obligation_tokens.setdefault(key, str(prior_tokens[key]))
        prior_stood = previous_stood if isinstance(previous_stood, dict) else {}
        stood_now = (
            dict(prior_stood) if tree is None else next_stood_down_since(sweep, prior_stood, moment)
        )
        snap_doc = _read_json(snapshot_path(workspace))
        if isinstance(snap_doc, dict):
            snap_doc["sweep_findings"] = kept_findings
            snap_doc["sweep_action_token"] = action_token
            snap_doc["sweep_obligation_tokens"] = obligation_tokens
            snap_doc["stood_down_since"] = stood_now
            _write_json(snapshot_path(workspace), snap_doc)
        liveness.extend(sweep)
    result: dict[str, Any] = {
        "schema": TICK_SCHEMA,
        "grants_permission": False,
        "campaign": campaign["campaign"],
        "train": train_path or None,
        "changed": bool(lines),
        "digest": current,
        "previous_digest": previous_digest,
        "lines": lines,
        "audit_lines": audit_lines(observations, audit_checker) if audit else [],
        "awaiting_audit": awaiting_lines,
        "pending_audit": pending,
        "relay_due": relay_lines,
        "relay_due_entries": relay_entries,
        "audit_by": "master" if no_auditor is not None else "auditor",
        "verdict_unacted": unacted_lines,
        "question_unanswered": question_lines,
        "ready_head": ready_lines,
        "audit_liveness": "EVALUATED" if pending is not None else "NOT_EVALUATED",
        # The no-activity stop never applies while a head awaits audit, or while that could
        # not be determined (MODE.yaml transport.claude-code.cto_wakeup).
        "stoppable": pending == [] and not ledger_keeps_checkin(workspace),
        "liveness": liveness,
        # Advisory, and never part of the digest, the findings or ``stoppable``.
        "runtime_evidence": (
            runtime_evidence_lines(campaign["repos"], runtime_reader)
            if runtime_reader is not None
            else ["RUNTIME-EVIDENCE NOT_EVALUATED"]
        ),
        "sweep_lines": sweep,
        "last_checkin": last_checkin,
        "last_checkin_utc": previous_tick,
        "wakes": wakes,
        "observations": observations,
        "triage_available": triage_available(),
        "reminder": POOL_REMINDER,
        # C6: in the result every tick (--json), never part of the delta digest or its stdout.
        "superseded": superseded_lines(workspace),
        "checkin_text": checkin_text(workspace),
        "ticked_at": campaign["checkin"]["last_tick_at"],
    }
    if pec_queue is not None:
        result["pec_fill"] = pec_result
    if all_open:
        # Reported every time it is asked for; it is not part of the delta digest.
        result["foreign"] = foreign_open_prs(campaign, targets)
    if graph is not None:
        # Reported in full every time it is asked for; never part of the delta digest.
        result["lane_graph"] = graph
        result["lane_lines"] = lane_graph.render_lines(graph)
    return result


def _read_lane_matrix(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise lane_graph.LaneGraphError(f"cannot read lane matrix {path}: {exc}") from exc
    return lane_graph.parse_matrix(text)


# --------------------------------------------------------------------------
# close


def _close_ledger(workspace: Path) -> tuple[list[str], str]:
    """(items still open, why the ledger is unknown) for ``close``.

    Only a ledger that was read, or a campaign that never had one, counts as settled: a missing,
    unreadable, uncommitted or foreign ledger is unknown, never empty.
    """
    report = campaign_ledger_status(workspace)
    status = report["status"]
    if status == "none":
        return [], ""
    if status == "outstanding":
        named = [f"{i['id']} ({i['state']})" for i in report["items"]]
        more = report["outstanding"] - len(named)
        return named + ([f"and {more} more"] if more else []), ""
    detail = report.get("detail") or report.get("owner")
    text = f"campaign ledger is {status}" + (f": {detail}" if detail else "")
    return [], text + (f" (run `{report['command']}`)" if report.get("command") else "")


def _close_receipts(
    workspace: Path,
    campaign: Mapping[str, Any],
    train: Mapping[str, Any] | None,
    paths: Sequence[str],
    merged: Mapping[str, Mapping[str, str]],
    handed_over: Mapping[str, Mapping[str, str]],
) -> list[str]:
    """Why the campaign's merged heads are not proven together; empty when they are.

    A train is one repository, so each repository with a merged PR owes one passing
    ``campaign_close`` receipt naming exactly those PRs at those heads. A receipt may also name
    an open PR that is handed over, at its live head. Without ``paths`` the closing train's
    ``integration_receipt`` is read.
    """
    gaps: list[str] = []
    named = list(paths)
    if not named and train and train.get("integration_receipt"):
        named = [str(train["integration_receipt"])]
    proofs: dict[str, dict[str, Any]] = {}
    for raw in named:
        path = Path(raw).expanduser()
        path = path if path.is_absolute() else workspace / path
        try:
            receipt = _read_json(path)
        except (CampaignError, FileNotFoundError) as exc:
            gaps.append(f"receipt {raw}: {exc}")
            continue
        errors = (
            cto_integrate.validate_receipt(receipt)
            if isinstance(receipt, dict)
            else ["not a JSON object"]
        )
        if errors:
            gaps.append(f"receipt {raw}: " + "; ".join(errors))
        elif receipt["repo"] in proofs:
            gaps.append(f"receipt {raw}: a second receipt for {receipt['repo']}")
        elif receipt["repo"] not in merged:
            gaps.append(f"receipt {raw}: no merged PR of this campaign is in {receipt['repo']}")
        else:
            proofs[receipt["repo"]] = receipt
    for repo, heads in merged.items():
        receipt = proofs.get(repo)
        if receipt is None:
            gaps.append(f"{repo}: no usable campaign_close receipt for PR(s) {', '.join(heads)}")
            continue
        if receipt["campaign"] != campaign["campaign"]:
            gaps.append(f"{repo}: receipt is for campaign {receipt['campaign']}")
        if receipt.get("purpose") != "campaign_close":
            gaps.append(f"{repo}: receipt purpose is {receipt.get('purpose')}, not campaign_close")
        also = {n: h for n, h in handed_over.get(repo, {}).items() if n in receipt["heads"]}
        reasons = cto_integrate.coverage_reasons(receipt, {**heads, **also})
        gaps.extend(f"{repo}: {reason}" for reason in reasons)
    return gaps


def close_campaign(
    workspace: Path,
    *,
    owners: Sequence[str],
    receipts: Sequence[str] = (),
    fetcher: Callable[[str, int], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Close the campaign only when its PRs, its ledger and its combined proof are settled.

    ``owners`` are ``N=session`` or ``owner/name#N=session``: the session that
    takes over that still-open PR. ``receipts`` are ``cto_integrate.py run --purpose
    campaign_close`` receipts, one per repository with a merged PR. A PR or a ledger that
    cannot be read leaves the result undetermined. Nothing is written unless it closes.
    """
    campaign = load_campaign(workspace)
    train, _ = load_train(workspace, campaign)
    targets = campaign_prs(campaign, train)
    keys = {f"{repo}#{pr}": (repo, pr) for repo, pr in targets}
    single = campaign["repos"][0] if len(campaign["repos"]) == 1 else None
    handoffs: dict[str, str] = {}
    for raw in owners:
        target, sep, session = raw.partition("=")
        target, session = target.strip(), session.strip()
        if not sep or not target or not session:
            raise CampaignError(f"--owner must be N=session or owner/name#N=session, got {raw!r}")
        key = f"{single}#{target}" if target.isdigit() and single else target
        if key not in keys:
            raise CampaignError(f"--owner names {target}, which this campaign does not track")
        handoffs[key] = session
    fetch = fetcher or fetch_pull
    open_unowned: list[str] = []
    unreadable: list[str] = []
    merged: dict[str, dict[str, str]] = {}
    handed_over: dict[str, dict[str, str]] = {}
    for key, (repo, pr) in keys.items():
        try:
            pull = fetch(repo, pr)
        except CampaignError as exc:
            unreadable.append(f"{key}: {exc}")
            continue
        state, head = pull["state"], str(pull["head"]).lower()
        if state in ("merged", "closed"):
            handoffs.pop(key, None)  # nothing left to hand over
            if state == "merged":
                merged.setdefault(repo, {})[str(pr)] = head
        elif key not in handoffs:
            open_unowned.append(key)
        else:
            handed_over.setdefault(repo, {})[str(pr)] = head
    ledger_open, ledger_unknown = _close_ledger(workspace)
    unproven = _close_receipts(workspace, campaign, train, receipts, merged, handed_over)
    if unreadable or ledger_unknown:
        status = "undetermined"
    elif open_unowned or ledger_open or unproven:
        status = "refused"
    else:
        status = "closed"
        campaign["closed"] = {"at": now_iso(), "handoffs": handoffs}
        save_campaign(workspace, campaign)
    return {
        "status": status,
        "campaign": campaign["campaign"],
        "open_unowned": open_unowned,
        "unreadable": unreadable,
        "ledger_open": ledger_open,
        "ledger_unknown": ledger_unknown,
        "unproven": unproven,
        "handoffs": handoffs,
    }


# --------------------------------------------------------------------------
# digest of saved list_events dumps

CTO_LINE_PREFIXES = ("CTO-STATUS:", "CTO-QUESTION:", "CTO-BLOCKER:")
_TIME_KEYS = ("created_at", "timestamp", "time")


def _texts(node: Any) -> list[str]:
    if isinstance(node, dict):
        found = [node["text"]] if isinstance(node.get("text"), str) else []
        return found + [t for k, v in node.items() if k != "text" for t in _texts(v)]
    if isinstance(node, list):
        return [t for item in node for t in _texts(item)]
    return []


def _parse_time(raw: str) -> datetime | None:
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo is not None else None


def _events_of(dump: Any) -> list[Any]:
    if isinstance(dump, dict) and isinstance(dump.get("data"), list):
        return list(dump["data"])
    if isinstance(dump, list):
        return list(dump)
    raise CampaignError("events dump is neither a list_events response nor a list of events")


def events_digest(dump: Any, *, since: str | None, session: str) -> list[str]:
    """CTO-* lines from one session's saved list_events response, oldest first."""
    cutoff = _parse_time(since) if since else None
    if since and cutoff is None:
        raise CampaignError(f"--since {since!r} is not an ISO-8601 time with a zone")
    lines: list[str] = []
    undated = 0
    for event in _events_of(dump):
        times = [event.get(k) for k in _TIME_KEYS] if isinstance(event, dict) else []
        raw = next((t for t in times if isinstance(t, str)), None)
        stamp = _parse_time(raw) if raw else None
        hits = [
            line.strip()
            for text in _texts(event)
            for line in text.splitlines()
            if line.strip().startswith(CTO_LINE_PREFIXES)
        ]
        if not hits:
            continue
        if cutoff is not None:
            if stamp is None:
                undated += 1
                continue
            if stamp < cutoff:
                continue
        lines.extend(f"{session} {raw or '-'} {hit}" for hit in hits)
    if undated:
        lines.append(f"NOTE {undated} undated event(s) skipped under --since")
    return lines


def digest_dump(dump: Any, *, since: str | None, session: str | None) -> list[str]:
    """One response (needs ``session``) or a {session: response} mapping."""
    if session is not None or (isinstance(dump, dict) and "data" in dump) or isinstance(dump, list):
        return events_digest(dump, since=since, session=session or "-")
    if not isinstance(dump, dict):
        raise CampaignError("events dump is not a JSON object or list")
    lines: list[str] = []
    undated = 0
    for name in sorted(dump):
        for line in events_digest(dump[name], since=since, session=name):
            if line.startswith("NOTE "):
                undated += int(line.split()[1])
            else:
                lines.append(line)
    if undated:
        lines.append(f"NOTE {undated} undated event(s) skipped under --since")
    return lines


#: B7 transport for a session with no cross-session messaging: a payload larger than one
#: message goes out as transcript chunks. Each chunk is ``CTO-CHUNK <id> <i>/<n>
#: sha256=<hex of the body>`` on its own line, the body, then ``CTO-CHUNK-END <id> <i>``.
_CHUNK_HEAD = re.compile(
    r"^CTO-CHUNK (?P<id>[A-Za-z][A-Za-z0-9._-]{0,63}) (?P<i>[1-9][0-9]*)/(?P<n>[1-9][0-9]*) "
    r"sha256=(?P<sha>[0-9a-f]{64})$"
)


def _all_texts(dump: Any) -> list[str]:
    if isinstance(dump, dict) and "data" not in dump:
        return [t for name in sorted(dump) for t in _all_texts(dump[name])]
    return [t for event in _events_of(dump) for t in _texts(event)]


def reassemble_chunks(dump: Any) -> dict[str, dict[str, Any]]:
    """Payloads rebuilt from ``CTO-CHUNK`` blocks in a saved list_events dump (B7).

    Every chunk's body is checked against the sha256 in its header; a payload is
    ``complete`` only when chunks 1..n are all present, agree on n and all verify. A
    repeated chunk with the same digest is a re-send; one with another digest is a
    conflict. The payload's own sha256 is reported so the receiver can cite it.
    """
    chunks: dict[str, dict[int, tuple[str, str]]] = {}
    totals: dict[str, set[int]] = {}
    problems: dict[str, list[str]] = {}
    for text in _all_texts(dump):
        lines = text.splitlines()
        index = 0
        while index < len(lines):
            head = _CHUNK_HEAD.match(lines[index].strip())
            index += 1
            if head is None:
                continue
            cid, part, total = head["id"], int(head["i"]), int(head["n"])
            end = f"CTO-CHUNK-END {cid} {part}"
            body: list[str] = []
            while index < len(lines) and lines[index].strip() != end:
                body.append(lines[index])
                index += 1
            if index >= len(lines):
                problems.setdefault(cid, []).append(f"chunk {part} has no {end!r} line")
                continue
            index += 1
            payload = "\n".join(body)
            totals.setdefault(cid, set()).add(total)
            if hashlib.sha256(payload.encode("utf-8")).hexdigest() != head["sha"]:
                problems.setdefault(cid, []).append(f"chunk {part} fails its sha256")
                continue
            prior = chunks.setdefault(cid, {}).get(part)
            if prior is not None and prior[1] != head["sha"]:
                problems.setdefault(cid, []).append(f"chunk {part} sent twice with other bytes")
                continue
            chunks[cid][part] = (payload, head["sha"])
    result: dict[str, dict[str, Any]] = {}
    for cid in sorted(set(chunks) | set(problems) | set(totals)):
        issues = list(problems.get(cid, []))
        declared = totals.get(cid, set())
        if len(declared) > 1:
            issues.append(f"chunks disagree on the total: {sorted(declared)}")
        total = max(declared) if declared else 0
        have = chunks.get(cid, {})
        missing = [i for i in range(1, total + 1) if i not in have]
        complete = bool(total) and not missing and not issues
        joined: str | None = (
            "\n".join(have[i][0] for i in range(1, total + 1)) if complete else None
        )
        result[cid] = {
            "complete": complete,
            "total": total,
            "missing": missing,
            "problems": issues,
            "payload": joined,
            "sha256": hashlib.sha256(joined.encode("utf-8")).hexdigest() if joined else None,
        }
    return result


# --------------------------------------------------------------------------
# transfer packet (B4: pools move only by CTO TRANSFER plus this packet)

#: FP-2 organizational continuity: OBLIGATIONS, DEPENDENCIES, FRONTIER and SOURCES joined
#: the B4 sections, so a successor recovers all five items from the packet alone
#: (docs/campaigns/fp2-organizational-continuity/README.md).
TRANSFER_SECTIONS = (
    "LANES",
    "AUDITORS",
    "PRS",
    "AUDIT",
    "DECISIONS",
    "AUTHORITY",
    "OBLIGATIONS",
    "DIRECTIVES",
    "DEPENDENCIES",
    "FRONTIER",
    "SCHEDULE",
    "MERGE BAR",
    "SOURCES",
)
TRANSFER_MERGE_BAR = (
    "ready-to-merge only when `cto_campaign.py ready-check` finds an AUDIT PASS "
    "audit_verdict.py comment at the exact live head and every check green there, required "
    "or not (fix-first: a check red at base is red; it becomes a lane, never a merge option)"
)
#: The pool states whose open PRs wait only on the merge bar.
_MERGE_STATES = frozenset({"ready-to-merge", "parked-on"})
_ACTIVE_STATES = frozenset({"assigned", "working"})
_WAITING_STATES = frozenset({"question", "blocked"})
_FREE_STATES = frozenset({"unassigned", "idle", "stood-down"})


def _now_operator() -> str:
    return operator_time.operator_now()


def _packet_state(
    workspace: Path, state_dir_override: Path | None
) -> tuple[
    dict[str, Any],
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
    list[str],
    dict[str, Any] | None,
]:
    """Campaign, decisions, sends, tick observations, SOURCES lines and train for one packet.

    With *state_dir_override* the state is read from an exported folder (a committed
    copy of campaign.json, decisions.json and, when present, sends.json,
    tick-snapshot.json and train.json), so a successor can rebuild the packet from
    committed state alone. Each file read is named with its sha256; a file not present
    says so.
    """
    folder = state_dir_override if state_dir_override is not None else state_dir(workspace)
    sources: list[str] = []

    def read(name: str, required: bool) -> Any:
        path = folder / name
        if not path.is_file():
            if required:
                raise CampaignError(f"no campaign at {path}; run `cto_campaign.py init`")
            sources.append(f"  {name} absent")
            return None
        raw = path.read_bytes()
        sources.append(f"  {name} sha256={hashlib.sha256(raw).hexdigest()}")
        return _read_json(path)

    campaign = read("campaign.json", True)
    validate(campaign, CAMPAIGN_SCHEMA)
    decisions_doc = read("decisions.json", False)
    decisions: list[dict[str, Any]] = []
    ledger_campaign = "absent"
    if decisions_doc is not None:
        validate(decisions_doc, DECISIONS_SCHEMA)
        decisions = list(decisions_doc["decisions"])
        ledger_campaign = str(decisions_doc.get("campaign") or "unrecorded")
    sends_doc = read("sends.json", False)
    sends: list[dict[str, Any]] = []
    if isinstance(sends_doc, dict) and isinstance(sends_doc.get("sends"), list):
        sends = [s for s in sends_doc["sends"] if isinstance(s, dict)]
    snap = read("tick-snapshot.json", False)
    observations: dict[str, Any] = {}
    if isinstance(snap, dict) and isinstance(snap.get("observations"), dict):
        observations = snap["observations"]
    if snap is None:
        snapshot_tick = "absent"
    elif isinstance(snap, dict) and isinstance(snap.get("campaign_tick_at"), str):
        snapshot_tick = snap["campaign_tick_at"]
    else:
        snapshot_tick = "unbound"
    if state_dir_override is not None:
        train = read("train.json", False)
        if train is not None and (
            not isinstance(train, dict) or train.get("schema") != TRAIN_SCHEMA
        ):
            raise CampaignError(f"{folder / 'train.json'} is not a {TRAIN_SCHEMA} document")
    else:
        train, train_path = load_train(workspace, campaign)
        if train is None:
            sources.append("  train.json absent")
        else:
            digest = hashlib.sha256(Path(train_path).read_bytes()).hexdigest()
            sources.append(f"  train.json sha256={digest}")
    auditors = read(AUDITORS_FILE, False)
    if auditors is not None and (
        not isinstance(auditors, dict) or auditors.get("schema") != AUDITORS_SCHEMA
    ):
        raise CampaignError(f"{folder / AUDITORS_FILE} is not a {AUDITORS_SCHEMA} document")
    campaign = {
        **campaign,
        "_auditors": auditors,
        "_ledger_campaign": ledger_campaign,
        "_snapshot_tick": snapshot_tick,
    }
    return campaign, decisions, sends, observations, sources, train


def frontier_items(
    campaign: dict[str, Any],
    decisions: Sequence[dict[str, Any]],
    observations: dict[str, Any],
) -> list[str]:
    """The next authorized execution frontier, one deterministic item per line.

    Derived only from recorded state: each lane's pool state, each tracked PR's last
    observation, and the decisions still pending. A merged PR is a satisfied obligation
    and drops out; anything the record cannot place is UNKNOWN, never guessed.
    """
    default_repo = campaign["repos"][0] if len(campaign["repos"]) == 1 else None
    pending = {d["id"] for d in decisions if d.get("state") == "pending"}
    routed = {d["id"]: str(d.get("routed_to")) for d in decisions if d.get("state") == "routed"}
    items: list[str] = []
    for entry in campaign.get("pool") or []:
        who = f"{entry.get('lane') or '-'} ({entry['agent']} {entry['session']})"
        state = entry["state"]
        bound_pending = sorted(set(entry.get("decisions") or []) & pending)
        bound_routed = sorted(set(entry.get("decisions") or []) & set(routed))
        open_prs = []
        for key in entry_pr_keys(entry, default_repo):
            obs = observations.get(key) or {}
            if obs.get("state") == "merged":
                continue
            open_prs.append(f"{key}@{obs.get('head') or 'UNKNOWN'}")
        if bound_routed:
            holders = ", ".join(f"{d} ({routed[d]})" for d in bound_routed)
            items.append(f"reserved {who}: awaiting {holders}")
        elif bound_pending:
            items.append(f"blocked {who}: awaiting decision {', '.join(bound_pending)}")
        elif state in _MERGE_STATES:
            for pr in open_prs:
                items.append(f"merge-candidate {who}: {pr} (merge bar applies)")
            if not open_prs:
                items.append(f"assignable {who}: its PRs are merged")
        elif state in _ACTIVE_STATES:
            items.append(f"continue {who}" + (f": {', '.join(open_prs)}" if open_prs else ""))
        elif state in _WAITING_STATES:
            items.append(f"answer {who}: lane is in state {state}")
        elif state in _FREE_STATES:
            items.append(f"assignable {who}")
        else:
            items.append(f"UNKNOWN {who}: state {state}; re-read the session before acting")
        if entry.get("queue"):
            items.append(f"next {entry['agent']}: {' -> '.join(entry['queue'])}")
    bound = {d for e in campaign.get("pool") or [] for d in e.get("decisions") or []}
    for decision_id in sorted(pending - bound):
        items.append(f"operator-decision {decision_id}: pending, no lane bound")
    for decision_id in sorted(set(routed) - bound):
        items.append(f"reserved {decision_id}: routed to {routed[decision_id]}, no lane bound")
    return items


def _merge_bar_lines(campaign: dict[str, Any]) -> list[str]:
    """The recorded merge bars, each citing its ruling; the standard bar when none is."""
    bars = campaign.get("merge_bar") or {}
    lines: list[str] = []
    if bars.get("default"):
        rule = bars["default"]
        lines.append(f"  default: {rule['text']} (ruling {rule['decision']})")
    for repo, rule in sorted((bars.get("repos") or {}).items()):
        lines.append(f"  {repo}: {rule['text']} (ruling {rule['decision']})")
    if not bars.get("default"):
        lines.append(f"  standard (no campaign override recorded): {TRANSFER_MERGE_BAR}")
    return lines


def transfer_packet(
    workspace: Path,
    *,
    to_session: str,
    audit_checker: Callable[[str, int, str], str] | None = None,
    state_dir_override: Path | None = None,
) -> str:
    """The TRANSFER-PACKET a CTO sends with ``CTO TRANSFER`` (B4, FP-2).

    Built from campaign.json, decisions.json, the sends ledger and the last tick
    snapshot; a section with nothing recorded says so, and a PR the last tick did not
    observe is UNKNOWN, never omitted. It carries the five recovery items a successor
    needs: campaigns and ownership (LANES), outstanding obligations (OBLIGATIONS),
    applicable authority and settled decisions (DECISIONS, each with the recorded
    ruling, cited and never re-requested), current evidence and dependencies (PRS,
    AUDIT, DEPENDENCIES), and the next authorized execution frontier (FRONTIER).
    """
    if not to_session.strip():
        raise CampaignError("--to names the receiving CTO session")
    campaign, decisions, sends, observations, sources, train = _packet_state(
        workspace, state_dir_override
    )
    default_repo = campaign["repos"][0] if len(campaign["repos"]) == 1 else None
    out = [
        f"TRANSFER-PACKET campaign={campaign['campaign']} from={campaign['cto_session']} "
        f"to={to_session.strip()} at {_now_operator()}",
        "LANES:",
    ]
    pool = campaign.get("pool") or []
    for e in pool:
        brief = (e.get("assignment") or {}).get("brief_sha256")
        line = (
            f"  {e['agent']} lane={e.get('lane') or '-'} state={e['state']} session={e['session']}"
            f" repo={e.get('repo') or default_repo or '-'}"
            f" decisions={','.join(e.get('decisions') or []) or '-'}"
        )
        if brief:
            line += f" brief_sha256={brief}"
        if e.get("parked_on"):
            line += f" parked_on={e['parked_on']}"
        if e.get("queue"):
            line += f" queue={','.join(e['queue'])}"
        out.append(line)
    if not pool:
        out.append("  (none)")
    out.append("AUDITORS:")
    # FP-2 item 11: the auditor role, from the campaign's auditors.json (`auditor set|none`).
    auditor_doc = campaign.get("_auditors") or {}
    sessions = [s for s in auditor_doc.get("auditors") or [] if isinstance(s, str)]
    out.extend(f"  {session} registered auditor" for session in sessions)
    no_auditor = auditor_doc.get("no_auditor")
    if isinstance(no_auditor, dict):
        out.append(
            f"  none: audited_by={no_auditor.get('audited_by')} "
            f"reason={no_auditor.get('reason')} at={no_auditor.get('at')}"
        )
    if not sessions and not isinstance(no_auditor, dict):
        out.append("  (none recorded)")
    out.append("PRS:")
    keys = [key for e in pool for key in entry_pr_keys(e, default_repo)]
    for key in dict.fromkeys(keys):
        obs = observations.get(key)
        head = (obs or {}).get("head") or "UNKNOWN"
        state = (obs or {}).get("state") or "UNKNOWN"
        line = f"  {key} head={head} state={state}"
        if obs:
            line += f" mergeable_state={obs.get('mergeable_state') or 'UNKNOWN'}"
            if obs.get("failing"):
                line += f" failing={','.join(obs['failing'])}"
            if obs.get("pending"):
                line += f" pending={','.join(obs['pending'])}"
        out.append(line)
    if not keys:
        out.append("  (none)")
    out.append("AUDIT:")
    for key in dict.fromkeys(keys):
        head = (observations.get(key) or {}).get("head")
        repo, _, number = key.rpartition("#")
        if audit_checker is None or not head or not repo or repo in ("None", "?"):
            audit = "UNKNOWN (pass --audit with an observed head)"
        else:
            audit = audit_checker(repo, int(number), str(head))
        out.append(f"  {key} audit_comment_at_head={audit}")
    if not keys:
        out.append("  (none)")
    out.append("DECISIONS:")
    if decisions:
        out.append("  settled rulings are cited by id; an answered decision is never re-requested")
    for d in decisions:
        line = f"  {d['id']} {d['state']}"
        if d.get("state") == "answered":
            line += f" answer={_answer_text(d)} answered_at={d.get('answered_at') or '-'}"
        elif d.get("state") == "pending":
            line += f" recommended={d.get('recommended') or '-'} asked_at={d.get('asked_at')}"
        elif d.get("state") == "routed":
            line += f" to={d.get('routed_to')} routed_at={d.get('routed_at')} (open, not answered)"
        if d.get("supersedes"):
            line += f" supersedes={d['supersedes']}"
        if d.get("superseded_by"):
            line += f" superseded_by={d['superseded_by']}"
        out.append(line)
        out.append(f"    question: {d['question']}")
        if d.get("note"):
            out.append(f"    ruling: {d['note']}")
        if d.get("conditions"):
            out.append(f"    conditions: {d['conditions']}")
        if d.get("precedent"):
            out.append(f"    precedent: {d['precedent']}")
    if not decisions:
        out.append("  (none recorded)")
    out.append("AUTHORITY:")
    in_force = [d for d in decisions if d.get("state") == "answered"]
    for d in in_force:
        line = f"  {d['id']} {_answer_text(d)}: {d.get('note') or 'NO RULING RECORDED'}"
        if d.get("conditions"):
            line += f" [conditions: {d['conditions']}]"
        out.append(line)
    reserved = [d for d in decisions if d.get("state") == "routed"]
    out.extend(f"  reserved {d['id']} for {d.get('routed_to')}: {d['question']}" for d in reserved)
    if not in_force and not reserved:
        out.append("  (none recorded)")
    out.append("OBLIGATIONS:")
    obligations: list[str] = []
    obligations.extend(
        f"  decision {d['id']} pending: {d['question']}"
        for d in decisions
        if d.get("state") == "pending"
    )
    obligations.extend(
        f"  decision {d['id']} routed to {d.get('routed_to')}: {d['question']}" for d in reserved
    )
    obligations.extend(
        f"  send {s.get('id')} {s.get('kind')} to {s.get('to')} at {s.get('sent_at_utc')}"
        + (f" pr={s['pr']}" if s.get("pr") else "")
        + " unacknowledged"
        for s in sends
        if not s.get("acked") and not s.get("aged_out")
    )
    for key in dict.fromkeys(keys):
        obs = observations.get(key) or {}
        if obs.get("state") == "merged":
            obligations.append(f"  {key} satisfied: merged at {obs.get('merge_commit') or '-'}")
        elif obs.get("failing"):
            obligations.append(f"  {key} red: {', '.join(obs['failing'])} (fix-first)")
    out.extend(obligations or ["  (none recorded)"])
    out.append("DIRECTIVES:")
    # FP-2 item 6: every send this CTO recorded (ASSIGN, ANSWER, DIRECTIVE, ...), acked or not.
    out.extend(
        f"  {s.get('id')} {s.get('kind')} to {s.get('to')} at {s.get('sent_at_utc')}"
        + (f" pr={s['pr']}" if s.get("pr") else "")
        + (" acked" if s.get("acked") else " unacknowledged")
        for s in sends
    )
    if not sends:
        out.append("  (none recorded)")
    out.append("DEPENDENCIES:")
    dependencies: list[str] = []
    for key in dict.fromkeys(keys):
        obs = observations.get(key) or {}
        base, default = obs.get("base"), obs.get("default_branch")
        if not base:
            dependencies.append(f"  {key} base=UNKNOWN")
        elif default and base != default:
            dependencies.append(f"  {key} base={base} stacked (merges after its base lands)")
        else:
            dependencies.append(f"  {key} base={base}")
    if train is not None:
        # The executor runs train["order"] (cto_train.py), which may differ from prs order.
        explicit = train.get("order")
        if isinstance(explicit, list) and explicit:
            order = [str(n) for n in explicit]
        else:
            order = [str(p.get("number")) for p in train.get("prs") or [] if isinstance(p, dict)]
        dependencies.append(f"  train {train.get('repo') or default_repo}: {' -> '.join(order)}")
    out.extend(dependencies or ["  (none recorded)"])
    out.append("FRONTIER:")
    frontier = frontier_items(campaign, decisions, observations)
    out.extend(f"  {item}" for item in frontier)
    if not frontier:
        out.append("  (none)")
    checkin = campaign["checkin"]
    out.append("SCHEDULE:")
    out.append(
        f"  cadence {checkin['cadence_min']} min; "
        f"last_tick_at_utc {checkin.get('last_tick_at') or 'never'}; "
        "the receiver binds its own recurring create_trigger before acting"
    )
    out.append(f"  snapshot_tick_at_utc {campaign['_snapshot_tick']}")
    trigger = checkin.get("trigger")
    if trigger:
        out.append(
            f"  check-in: {trigger['kind']} {trigger['id']}"
            + (f" schedule={trigger['schedule']}" if trigger.get("schedule") else "")
            + f" bound_at={trigger['bound_at']}"
        )
    else:
        out.append("  check-in: none bound")
    out.append("MERGE BAR:")
    out.extend(_merge_bar_lines(campaign))
    out.append("SOURCES:")
    out.extend(sources)
    out.append(
        f"  binding campaign={campaign['campaign']} "
        f"decision_prefix={campaign.get('decision_prefix') or 'none'} "
        f"ledger_campaign={campaign['_ledger_campaign']}"
    )
    return "\n".join(out)


def check_transfer_packet(text: str) -> list[str]:
    """Missing sections of a TRANSFER-PACKET; empty means it is complete (B4)."""
    lines = text.splitlines()
    gaps = (
        [] if lines and lines[0].startswith("TRANSFER-PACKET ") else ["no TRANSFER-PACKET header"]
    )
    present = {
        line.rstrip(":") for line in lines if line.endswith(":") and not line.startswith(" ")
    }
    gaps.extend(f"missing section {name}" for name in TRANSFER_SECTIONS if name not in present)
    return gaps


_LAST_TICK = re.compile(r"cadence (\d+) min; last_tick_at_utc (\S+?);")
_PACKET_CAMPAIGN = re.compile(r"^TRANSFER-PACKET campaign=(\S+) ")
_BINDING = re.compile(r"^binding campaign=(\S+) decision_prefix=(\S+) ledger_campaign=(\S+)$")
_DECISION_STATES = frozenset({"pending", "routed", "answered", "superseded", "retracted"})
_CITED_RULING = re.compile(r"\(ruling (\S+)\)$")
#: A tick older than this many cadences no longer describes the campaign.
STALE_TICK_CADENCES = 2


def packet_content_gaps(text: str, now: datetime | None = None) -> list[str]:
    """Why a structurally complete packet still fails a successor; empty passes (FP-2).

    Headers alone passed a packet whose PRs were never observed, whose audits were not
    read, whose tick was hours old and whose rulings were absent. A successor cannot act
    on such a packet, so each of those is a gap, and the CLI ``--check`` refuses it.
    """
    gaps = list(check_transfer_packet(text))
    for name in ("LANES", "SCHEDULE", "MERGE BAR", "SOURCES", "FRONTIER"):
        if name in TRANSFER_SECTIONS and not packet_section(text, name):
            gaps.append(f"{name}: empty")
    for line in packet_section(text, "PRS"):
        if {"head=UNKNOWN", "state=UNKNOWN"} & set(line.split()):
            gaps.append(f"PRS {line.split()[0]}: not observed (run `tick` before transfer)")
    for line in packet_section(text, "AUDIT"):
        if "UNKNOWN" in line:
            gaps.append(f"AUDIT {line.split()[0]}: not read (build with --audit)")
    for line in packet_section(text, "FRONTIER"):
        if line.startswith("UNKNOWN") or "@UNKNOWN" in line:
            gaps.append(f"FRONTIER: unresolved item: {line}")
    for line in packet_section(text, "AUTHORITY"):
        if line.endswith("NO RULING RECORDED"):
            gaps.append(
                f"AUTHORITY {line.split()[0]}: answered without the recorded ruling "
                "(record the Founder's words with `decide answer --note`)"
            )
    for line in packet_section(text, "LANES"):
        if " state=unknown " in f" {line} ":
            gaps.append(f"LANES {line.split()[0]}: state unknown (stale lane; re-read its session)")
    in_force = {line.split()[0] for line in packet_section(text, "AUTHORITY")}
    for line in packet_section(text, "MERGE BAR"):
        cited = _CITED_RULING.search(line)
        if cited and cited.group(1) not in in_force:
            gaps.append(
                f"MERGE BAR: {line.split(':', 1)[0]} cites {cited.group(1)}, which is not in force"
            )
    gaps.extend(_binding_gaps(text))
    if "check-in: none bound" in packet_section(text, "SCHEDULE"):
        gaps.append("SCHEDULE: no recurring check-in bound (`checkin-bind`)")
    schedule = " ".join(packet_section(text, "SCHEDULE"))
    match = _LAST_TICK.search(schedule)
    if not match or match.group(2) == "never":
        gaps.append("SCHEDULE: no tick recorded")
    else:
        try:
            ticked = datetime.fromisoformat(match.group(2).replace("Z", "+00:00"))
        except ValueError:
            gaps.append(f"SCHEDULE: unreadable last tick {match.group(2)}")
        else:
            limit = timedelta(minutes=int(match.group(1)) * STALE_TICK_CADENCES)
            age = (now or datetime.now(UTC)) - ticked
            if age > limit:
                gaps.append(
                    f"SCHEDULE: last tick {match.group(2)} is {int(age.total_seconds() // 60)} "
                    f"min old (limit {int(limit.total_seconds() // 60)} min)"
                )
    return gaps


def packet_campaign(text: str) -> str | None:
    """The campaign id the packet's header names; None when the header is unreadable."""
    lines = text.splitlines()
    match = _PACKET_CAMPAIGN.match(lines[0]) if lines else None
    return match.group(1) if match else None


def _binding_gaps(text: str) -> list[str]:
    """The packet's state is one campaign's, at one tick (F-fpintel-01..03); empty passes.

    The decision ledger must be present, stamped for (or prefixed by) the header's
    campaign, and resolve every decision a lane binds; the tick snapshot the PRS,
    OBLIGATIONS and FRONTIER come from must be the one written with the campaign's last
    tick. Anything the packet cannot show bound is a gap, never assumed.
    """
    gaps: list[str] = []
    campaign = packet_campaign(text)
    sources = packet_section(text, "SOURCES")
    if "decisions.json absent" in sources:
        gaps.append(
            "SOURCES: decisions.json absent (the decision ledger is part of the campaign "
            "record; export it with campaign.json)"
        )
    binding = next((m for m in map(_BINDING.match, sources) if m), None)
    decision_ids = [
        parts[0]
        for parts in (line.split() for line in packet_section(text, "DECISIONS"))
        if len(parts) >= 2 and parts[1] in _DECISION_STATES
    ]
    if binding is None:
        gaps.append("SOURCES: no binding line (rebuild the packet with this cto_campaign.py)")
    else:
        bound_campaign, prefix, ledger_campaign = binding.groups()
        if campaign is None or bound_campaign != campaign:
            gaps.append(f"SOURCES: binding names campaign {bound_campaign}, header {campaign}")
        if ledger_campaign not in {"absent", "unrecorded"} and ledger_campaign != campaign:
            gaps.append(f"DECISIONS: ledger belongs to campaign {ledger_campaign}, not {campaign}")
        if prefix == "none":
            if ledger_campaign == "unrecorded" and decision_ids:
                gaps.append(
                    "DECISIONS: ledger is bound to no campaign (no decision_prefix and no "
                    "ledger stamp; any `decide` write stamps it)"
                )
        else:
            gaps.extend(
                f"DECISIONS {decision_id}: outside this campaign's decision_prefix {prefix}"
                for decision_id in decision_ids
                if not decision_id.startswith(prefix)
            )
    known = set(decision_ids)
    for line in packet_section(text, "LANES"):
        bound = next((tok for tok in line.split() if tok.startswith("decisions=")), "")
        for decision_id in bound.removeprefix("decisions=").split(","):
            if decision_id and decision_id != "-" and decision_id not in known:
                gaps.append(
                    f"LANES {line.split()[0]}: binds decision {decision_id}, absent from DECISIONS"
                )
    schedule = packet_section(text, "SCHEDULE")
    last = _LAST_TICK.search(" ".join(schedule))
    snapshot = next(
        (line.split()[1] for line in schedule if line.startswith("snapshot_tick_at_utc ")),
        None,
    )
    if snapshot is None:
        gaps.append("SCHEDULE: no snapshot tick line (rebuild the packet)")
    elif snapshot == "absent":
        if packet_section(text, "PRS"):
            gaps.append("SCHEDULE: tick-snapshot.json absent while PRs are tracked (run `tick`)")
    elif last is None or snapshot != last.group(2):
        gaps.append(
            f"SCHEDULE: tick snapshot {snapshot} is not the campaign's last tick "
            f"{last.group(2) if last else 'UNKNOWN'} (run `tick` before transfer)"
        )
    return gaps


def packet_section(text: str, name: str) -> list[str]:
    """The item lines of one packet section, stripped; ``(none)`` lines are dropped."""
    items: list[str] = []
    inside = False
    for line in text.splitlines():
        if line.endswith(":") and not line.startswith(" "):
            inside = line.rstrip(":") == name
            continue
        if inside and line.strip() and line.strip() not in {"(none)", "(none recorded)"}:
            items.append(line.strip())
    return items


def witness_frontier(received: str, current: str) -> list[str]:
    """Differences between a received packet's FRONTIER and the current one; empty passes.

    The FP-2 witness: a successor given only a packet reconstructs the frontier from it,
    and the reconstruction passes only when it matches the frontier rebuilt from the
    current recorded state item for item, in order.
    """
    gaps = [f"received packet: {gap}" for gap in check_transfer_packet(received)]
    # F-fpintel-04: a packet relabelled to (or from) another campaign is not this frontier.
    ours, its = packet_campaign(current), packet_campaign(received)
    if its is None or its != ours:
        gaps.append(f"received packet names campaign {its}, current is {ours}")
    mine, theirs = packet_section(received, "FRONTIER"), packet_section(current, "FRONTIER")
    gaps.extend(f"only in received: {item}" for item in mine if item not in theirs)
    gaps.extend(f"only in current: {item}" for item in theirs if item not in mine)
    if not gaps and mine != theirs:
        gaps.append("same frontier items in a different order")
    return gaps


# --------------------------------------------------------------------------
# decisions


def _find(document: dict[str, Any], decision_id: str) -> dict[str, Any] | None:
    return next((d for d in document["decisions"] if d["id"] == decision_id), None)


def parse_option(raw: str) -> dict[str, str]:
    key, sep, text = raw.partition(":")
    if not sep or not key.strip() or not text.strip():
        raise CampaignError(f"--option must be KEY:text, got {raw!r}")
    return {"key": key.strip(), "text": text.strip()}


def render_question(decision: dict[str, Any]) -> str:
    lines = [f"{decision['id']} — {decision['question']}"]
    if decision.get("state") == "routed":
        lines[0] += f" (routed to {decision.get('routed_to')}: open, not answered)"
    for index, option in enumerate(decision["options"], start=1):
        mark = " (recommended)" if option["key"] == decision.get("recommended") else ""
        lines.append(f"  {index}. {option['key']}: {option['text']}{mark}")
    example = decision.get("recommended") or decision["options"][0]["key"]
    lines.append(f'Reply with the option key, e.g. "{decision["id"]}: {example}".')
    return "\n".join(lines)


def decide_ask(
    workspace: Path,
    *,
    decision_id: str,
    question: str,
    options: Sequence[str],
    recommended: str | None,
    supersedes: str | None,
    mirror_check: Callable[[str], None] | None = None,
    supersede_target: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not _DECISION_ID.match(decision_id):
        raise CampaignError(f"decision id {decision_id!r} is invalid: it {_DECISION_ID_RULE}")
    document = load_decisions(workspace)
    existing = _find(document, decision_id)
    if existing is not None:
        tomb = (
            " (a retracted tombstone; ids are never reused)"
            if existing["state"] == "retracted"
            else ""
        )
        raise CampaignError(f"decision {decision_id} already exists{tomb}")
    if campaign_path(workspace).exists():
        prefix = load_campaign(workspace).get("decision_prefix")
        if prefix and not decision_id.startswith(prefix):
            raise CampaignError(
                f"decision id {decision_id!r} must start with this campaign's prefix "
                f"{prefix!r} (item 11: two campaigns minted D15)"
            )
        if mirror_check is not None:
            mirror_check(decision_id)
    parsed = [parse_option(raw) for raw in options]
    keys = [o["key"] for o in parsed]
    if not parsed:
        raise CampaignError("a decision needs at least one --option")
    if len(set(keys)) != len(keys):
        raise CampaignError(f"duplicate option keys: {keys}")
    if recommended is not None and recommended not in keys:
        raise CampaignError(f"--recommended {recommended!r} is not an option key {keys}")
    if supersede_target is not None and supersede_target.get("clearing_option") not in keys:
        raise CampaignError(
            f"--clearing-option {supersede_target.get('clearing_option')!r} is not an option "
            f"key {keys}"
        )
    if supersedes is not None:
        prior = _find(document, supersedes)
        if prior is None:
            raise CampaignError(f"--supersedes {supersedes} names no decision")
        if prior["state"] in ("superseded", "retracted"):
            raise CampaignError(f"{supersedes} is already {prior['state']}")
        if prior["state"] == "pending":
            # The old question is withdrawn; its replacement is asked instead.
            prior["state"] = "superseded"
            prior["superseded_by"] = decision_id
    decision: dict[str, Any] = {
        "id": decision_id,
        "asked_at": now_iso(),
        "question": question,
        "options": parsed,
        "recommended": recommended,
        "state": "pending",
        "answer": None,
        "answered_at": None,
        "supersedes": supersedes,
    }
    if supersede_target is not None:
        decision["supersede_target"] = dict(supersede_target)
    document["decisions"].append(decision)
    save_decisions(workspace, document)
    return decision


def _supersede_target(args: argparse.Namespace) -> dict[str, Any] | None:
    """The ``supersede_target`` the four ``decide ask`` flags name: all four, or none."""
    values = {
        "repo": getattr(args, "supersede_repo", None),
        "pr": getattr(args, "supersede_pr", None),
        "fail_comment": getattr(args, "supersede_fail_comment", None),
        "clearing_option": getattr(args, "clearing_option", None),
    }
    given = [key for key, value in values.items() if value is not None]
    if not given:
        return None
    if len(given) != len(values):
        missing = sorted(set(values) - set(given))
        raise CampaignError(
            "--supersede-repo, --supersede-pr, --supersede-fail-comment and --clearing-option "
            f"go together; missing {missing}"
        )
    return values


def decide_answer(
    workspace: Path,
    *,
    decision_id: str,
    answer: str,
    note: str | None,
    free: bool,
    conditions: str | None = None,
    precedent: str | None = None,
) -> dict[str, Any]:
    """Record the answer to a pending or routed decision (FP-2 item 5 adds routed).

    ``conditions`` are the conditions the answer carries; ``precedent`` the earlier
    ruling it follows or overrides. Both travel with the ruling into the packet.
    """
    document = load_decisions(workspace)
    decision = _find(document, decision_id)
    if decision is None:
        raise CampaignError(f"no decision {decision_id}")
    if decision["state"] not in OPEN_DECISION_STATES:
        raise CampaignError(f"{decision_id} is {decision['state']}, not pending or routed")
    if conditions is not None and conditions.strip():
        decision["conditions"] = conditions.strip()
    if precedent is not None and precedent.strip():
        decision["precedent"] = precedent.strip()
    keys = [o["key"] for o in decision["options"]]
    if answer not in keys and not free:
        raise CampaignError(
            f"answer {answer!r} is not an option key {keys}; pass --free to record free text"
        )
    decision["state"] = "answered"
    decision["answer"] = answer
    decision["answered_at"] = now_iso()
    if note:
        decision["note"] = note
    if decision.get("supersedes"):
        prior = _find(document, decision["supersedes"])
        if prior is not None and prior["state"] == "answered":
            prior["state"] = "superseded"
            prior["superseded_by"] = decision_id
    save_decisions(workspace, document)
    return decision


def mirror_id_check(workspace: Path) -> Callable[[str], None]:
    """Refuse an id the campaign's registry mirror already holds (item 11).

    A lost or rebuilt local ledger must not mint an id the mirror still carries. An
    unreadable mirror is not treated as empty: the ask is refused, because its mirror
    write would fail the same way.
    """

    def check(decision_id: str) -> None:
        for repo, record in remote_records(workspace).items():
            if record["status"] == "unknown":
                raise CampaignError(
                    f"cannot check {decision_id} against the registry mirror on {repo}: "
                    f"{record.get('reason') or 'unreadable'}"
                )
            if record["status"] == "ok" and any(
                d.get("id") == decision_id for d in record["decisions"] or []
            ):
                raise CampaignError(
                    f"decision {decision_id} already exists in the registry mirror on {repo}; "
                    "restore the ledger (`decide restore`) instead of re-asking"
                )

    return check


def decide_supersede(workspace: Path, *, decision_id: str, by: str, reason: str) -> dict[str, Any]:
    """Mark an existing decision superseded by a later one (C6, CAMPAIGN-STATE-CONVERGENCE).

    ``decide ask --supersedes`` links them only when the replacement is asked; a replacement
    asked without it left the old answer reading as valid (dogfood: FO-10 after FO-11). This
    links them after the fact: the old decision stops authorising anything, the new one
    records what it supersedes, and the reason is kept on the old one's note. Uses only the
    existing decision fields, so the State campaign schema is unchanged.
    """
    if not reason.strip():
        raise CampaignError("--reason is required: a supersession records why")
    if decision_id == by:
        raise CampaignError("a decision cannot supersede itself")
    document = load_decisions(workspace)
    old, new = _find(document, decision_id), _find(document, by)
    if old is None or new is None:
        raise CampaignError(f"no decision {decision_id if old is None else by}")
    if old["state"] in ("superseded", "retracted"):
        raise CampaignError(f"{decision_id} is already {old['state']}")
    if new["state"] in ("superseded", "retracted"):
        raise CampaignError(f"{by} is {new['state']}; it cannot supersede anything")
    if new.get("supersedes") and new["supersedes"] != decision_id:
        raise CampaignError(f"{by} already supersedes {new['supersedes']}")
    old["state"] = "superseded"
    old["superseded_by"] = by
    prior_note = str(old.get("note") or "").strip()
    old["note"] = (prior_note + " | " if prior_note else "") + f"superseded by {by}: {reason}"
    new["supersedes"] = decision_id
    save_decisions(workspace, document)
    return old


#: The governance tree this module runs from (the SSOT clone for a live CTO).
_GOVERNANCE_ROOT = Path(__file__).resolve().parents[2]


def governance_clone_lines(root: Path | None = None) -> list[str]:
    """C6: ``GOVERNANCE_CLONE_BEHIND`` when this governance clone is behind its own
    ``origin/main`` (local refs only; nothing is fetched). Dogfood: CTO tooling ran a merge
    behind and nothing said so. Unknown is silent, never reported as current."""
    where = root or _GOVERNANCE_ROOT
    proc = subprocess.run(
        ["git", "-C", str(where), "rev-list", "--count", "HEAD..origin/main"],
        capture_output=True,
        text=True,
        check=False,
    )
    count = proc.stdout.strip()
    if proc.returncode != 0 or not count.isdigit() or int(count) == 0:
        return []
    return [
        f"GOVERNANCE_CLONE_BEHIND {where} is {count} commit(s) behind origin/main; "
        "CTO tooling runs that older code (catch up with /ff)"
    ]


#: Longest a tick waits for Command Center, token binding included, and the most rows it prints.
RUNTIME_EVIDENCE_TIMEOUT_S = 10.0
RUNTIME_EVIDENCE_MAX_ROWS = 40


def read_runtime_snapshot() -> Any:
    """Command Center's whole ``now`` snapshot, through the repository's existing reader."""
    import strategic_reconcile  # noqa: PLC0415 - sibling module, loaded only by a live tick

    return strategic_reconcile.command_center_snapshot("now")


def _one_line(value: Any, limit: int = 200) -> str:
    return " ".join(str(value or "").split())[:limit]


def runtime_evidence_lines(
    repos: Sequence[str],
    reader: Callable[[], Any],
    timeout_s: float = RUNTIME_EVIDENCE_TIMEOUT_S,
) -> list[str]:
    """What Command Center lists as next actions for ``repos``. Advisory; never raises.

    Out of reach, slow or malformed is one UNKNOWN line. The read runs in a daemon thread,
    because a socket timeout does not bound the token binding before it.
    """
    answer: dict[str, Any] = {}

    def run() -> None:
        # nosemgrep: l9.baseline.python.broad-except -- an unreadable board is reported UNKNOWN
        try:
            answer["lines"] = _runtime_rows(reader(), repos)
        except Exception as exc:  # noqa: BLE001 - reported as unknown
            answer["error"] = _one_line(f"{exc.__class__.__name__}: {exc}")

    worker = threading.Thread(target=run, name="runtime-evidence", daemon=True)
    worker.start()
    worker.join(timeout_s)
    if "lines" in answer:
        return list(answer["lines"])
    why = answer.get("error") or f"no answer within {timeout_s:g} s"
    return [f"RUNTIME-EVIDENCE UNKNOWN {why}"]


def _runtime_rows(document: Any, repos: Sequence[str]) -> list[str]:
    if "snapshot" not in document and document.get("reason"):
        raise ValueError(str(document["reason"]))  # none published: the service says why
    snapshot, fresh = document["snapshot"], document["freshness"]
    actions = next(o for o in snapshot["views"]["actions"] if o["metric_id"] == "actions.next")
    # A partly collected board still holds rows; the incomplete-coverage line below says so.
    if actions["state"] not in ("available", "partial"):
        raise ValueError(f"next actions are {actions['state']}")
    # A row about a service may carry the bare repository name instead of owner/name.
    mine = {name for repo in repos for name in (repo.casefold(), repo.casefold().split("/")[-1])}
    rows = actions["detail"]["rows"]
    own = [row for row in rows if str(row["repository"]).casefold() in mine]
    others = Counter(str(row["kind"]) for row in rows if row not in own)
    head = (
        f"RUNTIME-EVIDENCE {snapshot['digest']} age_hours={fresh['age_hours']} "
        f"rows={len(own)} (advisory, authorizes nothing)"
    )
    # Command Center judges its own age; an old snapshot is still shown, marked on every row.
    mark = "OLD " if fresh["stale"] else ""
    if mark:
        head += f" OLD: {_one_line('; '.join(map(str, fresh['reasons'])))}"
    lines = [head]
    lines += [
        (
            f"RUNTIME {mark}{_one_line(row['kind'])} {_one_line(row['repository'])} "
            + (f"#{row['pr']} " if row.get("pr") else "")
            + f"{_one_line(row['problem'])} {_one_line(row.get('url'), 400)}"
        ).rstrip()
        for row in own[:RUNTIME_EVIDENCE_MAX_ROWS]  # the board's order: most urgent first
    ]
    if len(own) > RUNTIME_EVIDENCE_MAX_ROWS:
        lines.append(f"RUNTIME {len(own) - RUNTIME_EVIDENCE_MAX_ROWS} more row(s) left out")
    collected = {str(repo).casefold() for repo in snapshot["fleet"]["in_scope"]}
    lines += [
        f"RUNTIME UNKNOWN {repo}: Command Center does not collect it"
        for repo in repos
        if repo.casefold() not in collected
    ]
    complete = (actions.get("coverage") or {}).get("complete") is True
    if actions["state"] == "partial" or not complete:
        lines.append("RUNTIME UNKNOWN the board's coverage is incomplete; rows may be missing")
    if others:
        counts = ", ".join(f"{_one_line(kind)}={n}" for kind, n in sorted(others.items()))
        lines.append(f"RUNTIME other repositories: {counts}")
    return lines


def superseded_lines(workspace: Path) -> list[str]:
    """``SUPERSEDED old by new`` for every superseded decision, so none reads as valid."""
    try:
        decisions = load_decisions(workspace)["decisions"]
    except CampaignError:
        return []
    return [
        f"SUPERSEDED {d['id']} by {d.get('superseded_by') or '?'} (no longer authorises work)"
        for d in decisions
        if d.get("state") == "superseded"
    ]


def decide_retract(workspace: Path, *, decision_id: str, reason: str) -> dict[str, Any]:
    """Withdraw a decision and keep it as a tombstone (item 11); its id is never reused."""
    if not reason.strip():
        raise CampaignError("--reason is required: a tombstone records why it was retracted")
    document = load_decisions(workspace)
    decision = _find(document, decision_id)
    if decision is None:
        raise CampaignError(f"no decision {decision_id}")
    if decision["state"] in ("retracted", "superseded"):
        raise CampaignError(f"{decision_id} is already {decision['state']}")
    decision["state"] = "retracted"
    decision["retracted_at"] = now_iso()
    decision["retracted_reason"] = reason.strip()
    save_decisions(workspace, document)
    return decision


#: FP-2 item 5: a routed decision is open too; it waits on the authority it was routed to.
OPEN_DECISION_STATES = frozenset({"pending", "routed"})


def pending(workspace: Path) -> list[dict[str, Any]]:
    """Every unanswered decision: pending, and routed to another authority."""
    return [d for d in load_decisions(workspace)["decisions"] if d["state"] in OPEN_DECISION_STATES]


def decide_route(workspace: Path, *, decision_id: str, to: str) -> dict[str, Any]:
    """Mark a pending decision as reserved for ``to`` (e.g. founder): open, not answered.

    FP-2 item 5: a Founder-open item used to read as answered once the CTO recorded
    anything about it. Routed keeps it open and names who holds it.
    """
    if not to.strip():
        raise CampaignError("--to names who holds the routed decision (e.g. founder)")
    document = load_decisions(workspace)
    decision = _find(document, decision_id)
    if decision is None:
        raise CampaignError(f"no decision {decision_id}")
    if decision["state"] != "pending":
        raise CampaignError(f"{decision_id} is {decision['state']}; only a pending one routes")
    decision["state"] = "routed"
    decision["routed_to"] = to.strip()
    decision["routed_at"] = now_iso()
    save_decisions(workspace, document)
    return decision


def _answer_text(decision: dict[str, Any]) -> str:
    option = next((o for o in decision["options"] if o["key"] == decision["answer"]), None)
    return f"{option['key']} — {option['text']}" if option else str(decision["answer"])


def brief_block(workspace: Path, ids: Sequence[str] | None = None) -> str:
    """Answered, in-force decisions as one verbatim block for child briefs.

    With ``ids``, exactly those decisions in that order; an id that is unknown or
    not answered (pending, superseded) is refused rather than silently dropped.
    """
    decisions = load_decisions(workspace)["decisions"]
    if ids is None:
        answered = [d for d in decisions if d["state"] == "answered"]
    else:
        answered = []
        for decision_id in _decision_ids(ids):
            decision = next((d for d in decisions if d["id"] == decision_id), None)
            if decision is None:
                raise CampaignError(f"no decision {decision_id}")
            if decision["state"] != "answered":
                raise CampaignError(f"{decision_id} is {decision['state']}, not answered")
            answered.append(decision)
    lines = [
        "OPERATOR DECISIONS (verbatim from decisions.json; binding on this lane; "
        "a superseded decision is omitted):"
    ]
    if not answered:
        lines.append("(none recorded)")
    for decision in answered:
        lines.append(f"{decision['id']} [{decision['answered_at']}] {decision['question']}")
        lines.append(f"  Answer: {_answer_text(decision)}")
        if decision.get("note"):
            lines.append(f"  Note: {decision['note']}")
        if decision.get("supersedes"):
            lines.append(f"  Supersedes: {decision['supersedes']}")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI


#: CTO-STATE-BACKEND: builds the State port when the switch is on. None is the live
#: StateClient-over-Gate port; tests pass an in-process double.
STATE_PORT_FACTORY: Callable[[str], Any] | None = None


def state_backend_report(
    workspace: Path, observations: Mapping[str, Mapping[str, Any]] | None = None
) -> dict[str, Any]:
    """The tick's state backend and any State outcome.

    Switch off: best effort, a failure here never fails the tick; it is the report. Switch on:
    State is the only authority, so State being unusable fails the tick (``STATE_REQUIRED``)
    and no other store is named as the backend.
    """
    if cto_state_backend.switch_on():
        try:
            campaign = load_campaign(workspace)
            return cto_state_backend.tick_report(
                campaign,
                load_decisions(workspace),
                observations,
                port_factory=STATE_PORT_FACTORY,
                held=cto_state_backend.held_lanes(workspace, str(campaign["campaign"])),
            )
        except cto_state_backend.StateUnavailable as exc:
            raise CampaignError(_state_required("tick", exc)) from exc
    try:
        campaign = load_campaign(workspace)
        return cto_state_backend.tick_report(
            campaign,
            load_decisions(workspace),
            observations,
            port_factory=STATE_PORT_FACTORY,
            held=cto_state_backend.held_lanes(workspace, str(campaign["campaign"])),
        )
    except Exception as exc:  # noqa: BLE001 - reported, never raised
        return {
            "backend": "local",
            "skipped": {"state": f"report failed: {exc}"},
            "lines": [f"STATE_BACKEND local (state report failed: {exc})"],
        }


def _state_required(command: str, exc: BaseException) -> str:
    text = str(exc)
    head = "" if text.startswith("STATE_REQUIRED") else "STATE_REQUIRED: "
    return (
        f"{head}{text} [{command}] The local ledger is a cache, not an authority: re-run "
        "the command once State is reachable."
    )


#: Commands that only read. Every other command is consequential: with the State switch on it
#: needs State before it runs and writes the campaign aggregate to State after it.
#: ``inbox`` is not here by omission: it talks to State itself (a read, and the checkpoint ack),
#: owns no ledger file, and so needs neither the pre-check nor the campaign write.
_STATE_OBSERVING = frozenset({"ready-check", "digest", "state-restore", "inbox", "state-writers"})
_STATE_OBSERVING_SUB = frozenset(
    {
        ("pool", "show"),
        ("auditor", "show"),
        ("decide", "pending"),
        ("decide", "brief"),
        ("decide", "show"),
    }
)


def _state_consequential(args: argparse.Namespace) -> bool:
    command = str(args.command)
    if command in _STATE_OBSERVING:
        return False
    if command == "tick" and getattr(args, "checkin_text", False):
        return False
    sub = getattr(args, command.replace("-", "_") + "_command", None)
    return (command, sub) not in _STATE_OBSERVING_SUB


def require_state(workspace: Path, command: str) -> None:
    """Stop before a consequential command when the switch is on and State cannot be used.

    Resolves the backend and reads the campaign aggregate, so an unreachable State is found
    before the local ledger changes. Switch off: nothing happens.
    """
    if not cto_state_backend.switch_on():
        return
    choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
    try:
        store = choice.require()
        if store is not None and campaign_path(workspace).exists():
            name = str(load_campaign(workspace)["campaign"])
            store.read(cto_state_backend.campaign_scope(name), "campaign")
            if _offline_pending(workspace):
                _read_state_ledger(workspace)  # State is back: write the offline launches to it
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required(command, exc)) from exc


def refuse_registered(args: argparse.Namespace) -> None:
    """``init`` registers a campaign State does not hold yet; it never replaces one it does.

    The write after ``init`` replaces the whole campaign record, so a second registration would
    empty another owner's pool, ledger and decisions. A session that joins an existing campaign
    binds to it. Its own owner may start its record over, with ``--force``.
    """
    choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
    try:
        store = choice.require()
        scope = cto_state_backend.campaign_scope(str(args.campaign))
        found = store.read(scope, "campaign") if store is not None else None
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required("init", exc)) from exc
    record = ((found or {}).get("payload") or {}).get("campaign_record")
    if found is None:
        return
    owner = str(record.get("cto_session") or "") if isinstance(record, dict) else ""
    if owner == args.cto_session and args.force:
        return
    raise CampaignError(
        f"CAMPAIGN_ALREADY_REGISTERED: State holds campaign {args.campaign} (owner "
        f"{owner or 'unknown'}); nothing was written. To take part in it, bind this session: "
        f"ops/autonomy/session_state.py bind --campaign {args.campaign} [--lane <id>]"
        + ("; its owner replaces the record with --force" if owner == args.cto_session else "")
    )


def write_state(workspace: Path, command: str, send: Mapping[str, Any] | None = None) -> None:
    """After a ledger command (not ``tick``): write the campaign aggregate to State.

    ``send`` is a just-recorded send; it is delivered to the receiving session's inbox
    aggregate (once per send id). A State write that did not commit fails the command.
    """
    if not cto_state_backend.switch_on() or not campaign_path(workspace).exists():
        return
    choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
    try:
        store = choice.require()
        campaign = load_campaign(workspace)
        lines = cto_state_backend.sync_campaign(
            choice, campaign, load_decisions(workspace), label=command, lanes=False
        )
        if send is not None and store is not None:
            message = {
                "id": str(send["id"]),
                "kind": str(send["kind"]),
                "from": str(campaign["cto_session"]),
                "campaign": str(campaign["campaign"]),
                "pr": send.get("pr"),
                "sent_at": str(send["sent_at_utc"]),
                "acked": send.get("acked"),
            }
            delivered = store.deliver(str(send["to"]), message)
            if not (delivered.committed or delivered.status == "unchanged"):
                codes = ", ".join(delivered.reason_codes) or delivered.status
                lines.append(f"STATE_{delivered.status.upper()} inbox {send['to']}: {codes}")
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required(command, exc)) from exc
    if lines:
        raise CampaignError(
            "STATE_REQUIRED: State did not take this change; "
            + "; ".join(lines)
            + f" [{command}] Re-run tick to re-read and re-derive."
        )


def _inbox_store(command: str) -> Any:
    """The State store an inbox command needs; State is the only place an inbox lives."""
    if not cto_state_backend.switch_on():
        raise CampaignError(
            f"inbox {command} needs the State backend: {cto_state_backend.SWITCH_ENV} is off"
        )
    choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
    try:
        return choice.require()
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required(f"inbox {command}", exc)) from exc


#: What a first read under a surface's own name shows (``cto_state_backend.OWN_NAME``).
FIRST_READ_SHOWS = timedelta(hours=24)


def _sent_recently(message: Mapping[str, Any]) -> bool:
    """Whether ``message`` is from the last 24 hours; one without a readable time counts as it."""
    sent = _parse_time(str(message.get("sent_at") or ""))
    return sent is None or sent >= datetime.now(tz=UTC) - FIRST_READ_SHOWS


def read_inbox(
    session: str, consumer: str | None = None, *, limit: int = 200, show_all: bool = False
) -> dict[str, Any]:
    """The messages delivered to ``session`` since the reader's durable checkpoint.

    ``consumer`` is the reading principal (default: the caller principal State authorizes
    this surface as, else the session itself). Nothing is
    acknowledged here: the checkpoint moves only when the reader runs ``inbox ack`` with the
    returned cursor, after it has handled the messages. So a reader that dies in between reads
    the same messages again. ``coverage`` ``resync`` means State could not serve the journal
    from the checkpoint and the whole inbox is returned, never a partial one.

    With ``cto_state_backend.OWN_NAME`` on, a page that starts at the inbox's beginning (and a
    resync) holds only the messages of the last 24 hours, and ``older_not_shown`` counts the
    others; ``show_all`` returns them all.
    """
    store = _inbox_store("read")
    reader = consumer or store.principal or session
    try:
        page = store.inbox_page(session, reader, limit=limit)
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required("inbox read", exc)) from exc
    result = {
        "session": session,
        "consumer": reader,
        "messages": page.messages,
        "next_cursor": page.next_cursor,
        "coverage": page.coverage,
    }
    if cto_state_backend.OWN_NAME and page.first and not show_all:
        result["messages"] = [m for m in page.messages if _sent_recently(m)]
        result["older_not_shown"] = len(page.messages) - len(result["messages"])
    return result


def inbox_notes(page: Mapping[str, Any], consumer: str | None = None) -> list[str]:
    """What a reader of ``page``'s messages does next: each line starts with ``INBOX``.

    The ``inbox ack`` command is complete: the reader runs it as printed. ``consumer`` is the
    ``--consumer`` the page was read with, if any.
    """
    older = page.get("older_not_shown", 0)
    if not page["messages"] and not older and page["coverage"] != "bounded":
        return []
    named = ["--consumer", consumer] if consumer else []
    notes = []
    if older:
        again = shlex.join(["inbox", "read", "--session", page["session"], *named, "--all"])
        notes.append(
            f"INBOX {older} older messages, sent more than 24 hours ago, not shown; "
            f"read them with `cto_campaign.py {again}`"
        )
    if page["coverage"] == "bounded":
        notes.append("INBOX not complete: more messages follow; read again after this ack")
    if page["next_cursor"]:
        command = ["inbox", "ack", "--session", page["session"], "--cursor", page["next_cursor"]]
        command += named
        also = f" (this also acknowledges the {older} older ones not shown)" if older else ""
        notes.append(
            f"INBOX after handling them{also}: "
            '"$HOME/.cursor-governance/.venv/bin/python" '
            '"$HOME/.cursor-governance/ops/autonomy/cto_campaign.py" ' + shlex.join(command)
        )
    else:
        shown = "" if older else "the whole inbox is shown and "
        notes.append(
            f"INBOX coverage={page['coverage']}: {shown}State gave no "
            "cursor, so there is nothing to acknowledge"
        )
    return notes


def ack_inbox(session: str, cursor: str, consumer: str | None = None) -> dict[str, Any]:
    """Move ``consumer``'s checkpoint on ``session``'s inbox to ``cursor`` (``state.ack``)."""
    store = _inbox_store("ack")
    reader = consumer or store.principal or session
    try:
        outcome = store.ack(session, reader, cursor)
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(_state_required("inbox ack", exc)) from exc
    if not outcome.committed:
        codes = ", ".join(outcome.reason_codes) or outcome.status
        raise CampaignError(f"STATE_{outcome.status.upper()} inbox ack {session}: {codes}")
    return {"session": session, "consumer": reader, "cursor": cursor, "status": outcome.status}


def restore_from_state(workspace: Path, campaign: str, *, force: bool = False) -> dict[str, Any]:
    """Rebuild this workspace's campaign.json and decisions.json from State alone (F04).

    A successor with no local files resumes the campaign exactly: both documents are the
    ones the predecessor's ticks wrote, field for field. Needs the State backend (the
    ``L9_CTO_STATE_BACKEND`` switch on and State reachable); never overwrites an existing
    local ledger unless ``force``.
    """
    choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
    if choice.store is None:
        raise CampaignError(f"state-restore needs the State backend: {choice.line}")
    if not force and (campaign_path(workspace).exists() or decisions_path(workspace).exists()):
        raise CampaignError("a local ledger exists; state-restore never overwrites it (--force)")
    try:
        record, ledger = cto_state_backend.restore_ledger(choice.store, campaign)
    except cto_state_backend.StateUnavailable as exc:
        raise CampaignError(str(exc)) from exc
    validate(record, CAMPAIGN_SCHEMA)
    validate(ledger, DECISIONS_SCHEMA)
    state_dir(workspace).mkdir(parents=True, exist_ok=True)
    _write_json(campaign_path(workspace), record)
    _write_json(decisions_path(workspace), ledger)
    return {"campaign": record["campaign"], "decisions": len(ledger["decisions"])}


#: MEM-CTO-SNAPSHOT: the writer ledger commands hand cto-state records to. None is the
#: hosted agent door (``cto_memory_snapshot.hosted_agent_writer``); tests set a fake.
MEMORY_WRITER: Callable[[dict[str, Any]], Mapping[str, Any]] | None = None


def memory_snapshot(
    workspace: Path,
    scope: str,
    observations: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Write the campaign's changed state facts to memory (best effort; never raises).

    None when the workspace has no campaign (a bare decision ledger has no lane repo
    to name a namespace). Any failure, including an unreadable ledger, is in the report.

    With ``L9_CTO_STATE_BACKEND`` on, State is the record and nothing is written to
    memory: the report is one ``MEMORY_SNAPSHOT skipped`` line (MEM-COMPLEMENTS-STATE;
    founder, 2026-12-21: "Memory should complement state not be a backup of state").
    """
    if not campaign_path(workspace).exists():
        return None
    if cto_state_backend.switch_on():
        return cto_memory_snapshot.skipped_for_state(scope)
    try:
        campaign = load_campaign(workspace)
        decisions = load_decisions(workspace)["decisions"]
        sends = load_sends(workspace)["sends"]
    except Exception as exc:  # noqa: BLE001 - best effort: the ledger command already succeeded
        return {
            "scope": scope,
            "backend": "unavailable",
            "namespace": None,
            "written": [],
            "unchanged": 0,
            "failed": [{"topic": "*", "reason": f"ledger unreadable: {exc}"}],
            "lines": [f"MEMORY_SNAPSHOT_FAILED *: ledger unreadable: {exc}"],
        }
    return cto_memory_snapshot.snapshot(
        state_dir=state_dir(workspace),
        campaign=campaign,
        decisions=decisions,
        sends=sends,
        observations=observations,
        scope=scope,
        writer=MEMORY_WRITER,
    )


def _report_snapshot(report: dict[str, Any] | None) -> None:
    """Snapshot lines go to stderr in text mode, so stdout stays what it was."""
    if report:
        print("\n".join(report["lines"]), file=sys.stderr)


# --------------------------------------------------------------------------
# Campaign ledger (source 7.1). Local git repo, no remote, master CTO only.
# Approvals live here, never in decide ask: every decision is mirrored to GitHub.

LEDGER_SCHEMA = "l9.cto-campaign-ledger/v1"
LEDGER_DIR_NAME = "cto-ledger"
LEDGER_REF_NAME = "ledger-ref.json"
LEDGER_KINDS = ("request", "plan", "approval", "directive")
LEDGER_STATES = (
    "recorded",
    "dispatched",
    "accepted",
    "blocked",
    "deferred",
    "done",
    "canceled",
    "superseded",
)
LEDGER_TERMINAL = frozenset({"done", "canceled", "superseded"})
LEDGER_AUTH = ("not_required", "requested", "approved", "declined")
LEDGER_DISPATCH_KINDS = ("ASSIGN", "LAUNCH")
LEDGER_ID = re.compile(r"^L-[1-9][0-9]*$")
LEDGER_ACTIVE = frozenset({"recorded", "dispatched", "accepted", "blocked"})
_LEDGER_ITEM_RE = re.compile(r"\bL-[1-9][0-9]*\b")
_LEDGER_SEND_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9._-]{0,63}\b")


class LedgerError(CampaignError):
    """A ledger refusal whose message is the named code plus detail."""


def ledger_dir(workspace: Path) -> Path:
    return workspace / LEDGER_DIR_NAME


def ledger_path(workspace: Path) -> Path:
    return ledger_dir(workspace) / "ledger.json"


def ledger_ref_path(workspace: Path) -> Path:
    return state_dir(workspace) / LEDGER_REF_NAME


def ledger_item_path(workspace: Path, item_id: str) -> Path:
    return ledger_dir(workspace) / "items" / f"{item_id}.md"


def _ledger_git(
    workspace: Path, *args: str, check: bool = True
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(ledger_dir(workspace)), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _ledger_digest(document: dict[str, Any]) -> str:
    payload = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _exclude_ledger_from_parent(workspace: Path) -> None:
    git_dir = workspace / ".git"
    if git_dir.is_file():
        try:
            text = git_dir.read_text(encoding="utf-8")
        except OSError:
            return
        if text.startswith("gitdir:"):
            git_dir = Path(text.split(":", 1)[1].strip())
            if not git_dir.is_absolute():
                git_dir = (workspace / git_dir).resolve()
    if not git_dir.is_dir():
        return
    exclude = git_dir / "info" / "exclude"
    try:
        exclude.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude.read_text(encoding="utf-8") if exclude.is_file() else ""
        if "/cto-ledger/" not in {line.strip() for line in existing.splitlines()}:
            with exclude.open("a", encoding="utf-8") as handle:
                if existing and not existing.endswith("\n"):
                    handle.write("\n")
                handle.write("/cto-ledger/\n")
    except OSError:
        return


@contextlib.contextmanager
def _ledger_lock(workspace: Path):
    root = ledger_dir(workspace)
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, stat.S_IRWXU)
    lock_path = root / ".lock"
    handle = lock_path.open("a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def _ledger_session_id(explicit: str | None = None) -> str:
    import session_role  # noqa: PLC0415

    return session_role.current_session_id(explicit)


def require_ledger_caller(workspace: Path, session_id: str | None = None) -> str:
    import session_role  # noqa: PLC0415

    sid = _ledger_session_id(session_id)
    if not sid:
        raise LedgerError("LEDGER_CALLER_UNVERIFIED")
    if session_role.cto_session_mode(sid, workspace) != "lcto":
        raise LedgerError("LEDGER_CALLER_UNVERIFIED")
    if session_role.role_of(sid) is not None:
        raise LedgerError("LEDGER_CALLER_UNVERIFIED")
    return sid


def _empty_item(item_id: str, *, kind: str, request: str, source_quote: str) -> dict[str, Any]:
    auth_status = "requested" if kind in {"plan", "approval"} else "not_required"
    stamp = now_iso()
    return {
        "id": item_id,
        "kind": kind,
        "opened_at_utc": stamp,
        "request": request,
        "source_quote": source_quote,
        "state": "recorded",
        "authorization": {
            "status": auth_status,
            "evidence": None,
            "asked_at_utc": stamp if auth_status == "requested" else None,
            "answered_at_utc": None,
        },
        "owner": "master",
        "depends_on": [],
        "next_action": "",
        "acceptance": "",
        "artifact": None,
        "artifact_sha256": None,
        "dispatches": [],
        "prs": [],
        "blocked_on": None,
        "deferred_until": None,
        "superseded_by": None,
        "evidence": None,
        "reason": None,
        "reconciled_at_utc": None,
        "reconciled_evidence": None,
        "history": [{"at_utc": stamp, "event": "add", "state": "recorded"}],
    }


def _validate_ledger(document: Any) -> dict[str, Any]:
    if not isinstance(document, dict) or document.get("schema") != LEDGER_SCHEMA:
        raise LedgerError("LEDGER_UNREADABLE")
    if not isinstance(document.get("items"), list):
        raise LedgerError("LEDGER_UNREADABLE")
    return document


def load_ledger(workspace: Path) -> dict[str, Any]:
    if ledger_authority(workspace) == "state":
        _store, found, _name = _read_state_ledger(workspace)
        if found is None:
            raise LedgerError("LEDGER_MISSING")
        return _state_ledger_parts(found)[0]
    path = ledger_path(workspace)
    try:
        document = _read_json(path)
    except FileNotFoundError as exc:
        raise LedgerError("LEDGER_MISSING") from exc
    except CampaignError as exc:
        raise LedgerError("LEDGER_UNREADABLE") from exc
    return _validate_ledger(document)


def _ledger_head(workspace: Path) -> str:
    proc = _ledger_git(workspace, "rev-parse", "HEAD", check=False)
    if proc.returncode != 0:
        raise LedgerError("LEDGER_UNREADABLE")
    return proc.stdout.strip()


def _ledger_working_matches_head(workspace: Path) -> bool:
    proc = _ledger_git(workspace, "status", "--porcelain", check=False)
    return proc.returncode == 0 and not proc.stdout.strip()


def _ensure_ledger_repo(workspace: Path) -> None:
    root = ledger_dir(workspace)
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, stat.S_IRWXU)
    (root / "items").mkdir(exist_ok=True)
    git_dir = root / ".git"
    if not git_dir.exists():
        init = subprocess.run(
            ["git", "init", "-b", "main", str(root)],
            capture_output=True,
            text=True,
            check=False,
        )
        if init.returncode != 0:
            raise LedgerError(f"LEDGER_UNREADABLE: {init.stderr.strip() or init.stdout.strip()}")
    remotes = _ledger_git(workspace, "remote", check=False)
    if remotes.returncode == 0 and remotes.stdout.strip():
        raise LedgerError("LEDGER_HAS_REMOTE")
    _ensure_ledger_identity(workspace)
    exclude = root / ".git" / "info" / "exclude"
    try:
        exclude.parent.mkdir(parents=True, exist_ok=True)
        existing = exclude.read_text(encoding="utf-8") if exclude.is_file() else ""
        if ".lock" not in {line.strip() for line in existing.splitlines()}:
            with exclude.open("a", encoding="utf-8") as handle:
                handle.write(".lock\n")
    except OSError:
        pass
    _exclude_ledger_from_parent(workspace)


def _ensure_ledger_identity(workspace: Path) -> None:
    """Copy a usable git identity into the nested ledger repo when it has none."""
    for key in ("user.email", "user.name"):
        have = _ledger_git(workspace, "config", "--get", key, check=False)
        if have.returncode == 0 and have.stdout.strip():
            continue
        parent = subprocess.run(
            ["git", "-C", str(workspace), "config", "--get", key],
            capture_output=True,
            text=True,
            check=False,
        )
        if parent.returncode == 0 and parent.stdout.strip():
            _ledger_git(workspace, "config", key, parent.stdout.strip(), check=False)


def _write_ledger_ref(workspace: Path, document: dict[str, Any], head: str) -> None:
    _write_json(
        ledger_ref_path(workspace),
        {
            "campaign": document.get("campaign"),
            "owner": document.get("owner_session"),
            "head": head,
            "item_count": len(document.get("items") or []),
        },
    )


# --- C1 (CAMPAIGN-STATE-CONVERGENCE): the ledger's authority can be State ------------------
#
# A migrated ledger (``ledger migrate``) is its own State record, object ``ledger`` in scope
# ``l9.cto.campaign/<campaign>`` (``cto_state_backend.write_ledger``). The local git ledger's
# last commit is ``AUTHORITY.json`` naming State, and from then on it is read-only history:
# every mutator writes State only, never both. With the switch on, a campaign that has no
# local ledger starts in State, so a State outage can never create a competing git ledger.

LEDGER_AUTHORITY_NAME = "AUTHORITY.json"
LEDGER_AUTHORITY_SCHEMA = "l9.cto-ledger-authority/v1"


def ledger_authority_path(workspace: Path) -> Path:
    return ledger_dir(workspace) / LEDGER_AUTHORITY_NAME


def ledger_authority(workspace: Path) -> str:
    """``state`` or ``git``: where this campaign's ledger is authoritative.

    The committed marker decides when present (an unreadable marker is ``LEDGER_UNREADABLE``,
    never a silent fall back to git). Without one, a local ``ledger.json`` is a git ledger not
    yet migrated; with no local ledger at all the switch decides.
    """
    marker = ledger_authority_path(workspace)
    if marker.is_file():
        try:
            record = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise LedgerError("LEDGER_UNREADABLE: authority marker") from exc
        if (
            isinstance(record, dict)
            and record.get("schema") == LEDGER_AUTHORITY_SCHEMA
            and record.get("authority") == "state"
        ):
            return "state"
        raise LedgerError("LEDGER_UNREADABLE: authority marker")
    if ledger_path(workspace).is_file():
        return "git"
    return "state" if cto_state_backend.switch_on() else "git"


def ledger_present(workspace: Path) -> bool:
    """True when a reader should look for a ledger (State-authority readers catch absence)."""
    try:
        if ledger_authority(workspace) == "git":
            return ledger_path(workspace).is_file()
    except LedgerError:
        return True
    return True


def _ledger_store() -> Any:
    try:
        store = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY).require()
    except cto_state_backend.StateUnavailable as exc:
        raise LedgerError(_state_required("ledger", exc)) from exc
    if store is None:
        raise LedgerError(
            "STATE_REQUIRED: this campaign ledger's authority is State and "
            f"{cto_state_backend.SWITCH_ENV} is off; turn it on. The git ledger is read-only "
            "history and is never written again."
        )
    return store


def _state_head(campaign: str, ref: Mapping[str, Any]) -> str:
    scope = cto_state_backend.campaign_scope(campaign)
    return f"state:{scope}#{cto_state_backend.LEDGER_OBJECT}@r{ref.get('revision')}"


def _offline_launches(workspace: Path) -> list[dict[str, Any]]:
    """The journaled offline launches; an unreadable journal is a denial, never "none"."""
    try:
        return cto_state_backend.offline_launches(workspace)
    except cto_state_backend.OfflineJournalError as exc:
        raise LedgerError(
            f"denied: the offline launch journal is unreadable ({exc}), so an earlier launch "
            "cannot be ruled out; check the host for it, then move the journal aside"
        ) from exc


def _offline_pending(workspace: Path) -> bool:
    """Whether a State read owes something to the journal: a write-back, or a report on it."""
    try:
        return any(x["status"] == "pending" for x in _offline_launches(workspace))
    except LedgerError:
        return True


def _launched_dispatch(
    document: dict[str, Any], launch: Mapping[str, Any]
) -> dict[str, Any] | None:
    """The dispatch an offline launch carried out.

    Its intent time is part of the match: a send id may be dispatched again once used.
    """
    for item in document["items"]:
        if isinstance(item, dict) and item.get("id") == launch["item"]:
            for dispatch in _dispatch_candidates(item, send_id=launch["send"], kind="LAUNCH"):
                if dispatch["intent_at_utc"] == launch["intent_at_utc"]:
                    return dispatch
    return None


def _has_offline_attempt(dispatch: Mapping[str, Any] | None, launch: Mapping[str, Any]) -> bool:
    return dispatch is not None and (
        dispatch.get("attempted_at_utc"),
        dispatch.get("offline_revision"),
    ) == (launch["at_utc"], launch["revision"])


def _stamp_offline_launch(document: dict[str, Any], launch: Mapping[str, Any]) -> None:
    """Put one journaled launch, and the host's result when known, on its dispatch."""
    dispatch = _launched_dispatch(document, launch)
    if dispatch is None:
        raise LedgerError(f"LEDGER_NO_INTENT {launch['item']} [{launch['send']}]")
    item = _find_item(document, launch["item"])
    if not _has_offline_attempt(dispatch, launch):
        dispatch["attempted_at_utc"] = launch["at_utc"]
        dispatch["attempts"] = int(dispatch.get("attempts") or 0) + 1
        dispatch["offline_revision"] = launch["revision"]
        _append_history(
            item,
            "attempt",
            send=launch["send"],
            kind="LAUNCH",
            offline_revision=launch["revision"],
            attempted_at_utc=launch["at_utc"],
        )
    if launch["session"] and not dispatch.get("sent_at_utc"):
        dispatch["sent_at_utc"] = launch["confirmed_at_utc"]
        dispatch["to"] = launch["session"]
        item["owner"] = launch["session"]
        _append_history(item, "sent", send=launch["send"], by="host")


def _offline_report(text: str) -> None:
    print(text, file=sys.stderr)


def _sync_offline_launches(
    workspace: Path, store: Any, campaign: str, found: dict[str, Any] | None
) -> dict[str, Any] | None:
    """Write journaled offline launches back to State; return the ledger record that stands.

    ``found`` is the read State just answered. The launches go back in one transition fenced on
    the revision they relied on. When State has moved on since, nothing is written: the conflict
    is journaled and reported, and it blocks further offline launches until a coordinator
    settles it from host evidence (``ledger reconcile-dispatch``).
    """
    if not (workspace / cto_state_backend.OFFLINE_JOURNAL_REL).exists():
        return found
    with cto_state_backend.offline_journal_lock(workspace):
        try:
            launches = [x for x in _offline_launches(workspace) if x["campaign"] == campaign]
        except LedgerError as exc:
            _offline_report(f"OFFLINE_LAUNCH_JOURNAL: {exc}")
            return found
        pending = [x for x in launches if x["status"] == "pending"]
        if pending:
            found = _write_back_offline(workspace, store, campaign, found, pending)
            launches = [x for x in _offline_launches(workspace) if x["campaign"] == campaign]
        for launch in launches:
            if launch["status"] == "conflict":
                _offline_report(
                    f"OFFLINE_LAUNCH_CONFLICT {launch['item']} [{launch['send']}]: "
                    f"{launch['detail']}; State was not changed. Settle it from host evidence: "
                    f"cto_campaign.py ledger reconcile-dispatch --id {launch['item']} "
                    f"--send {launch['send']} (--sent-to <session> | --not-sent) "
                    "--evidence <host evidence>"
                )
    return found


def _write_back_offline(
    workspace: Path,
    store: Any,
    campaign: str,
    found: dict[str, Any] | None,
    pending: Sequence[Mapping[str, Any]],
) -> dict[str, Any] | None:
    def settle(launch: Mapping[str, Any], event: str, detail: str) -> None:
        cto_state_backend.journal_offline(
            workspace, event, launch=launch["launch"], at_utc=now_iso(), detail=detail
        )

    if found is None:
        for launch in pending:
            settle(launch, "conflict", "State holds no ledger for this campaign")
        return None
    document, items = _state_ledger_parts(found)
    ref = found["state_ref"]
    unwritten = []
    for launch in pending:
        dispatch = _launched_dispatch(document, launch)
        if _has_offline_attempt(dispatch, launch):
            # An earlier write-back committed and its answer was lost.
            if launch["session"] and dispatch and not dispatch.get("sent_at_utc"):
                unwritten.append(launch)  # the host's result came after it
            else:
                settle(launch, "synced", f"already in State at r{ref['revision']}")
        elif (ref["revision"], ref["state_digest"]) != (launch["revision"], launch["state_digest"]):
            settle(
                launch,
                "conflict",
                f"State is at r{ref['revision']}, the launch relied on r{launch['revision']}",
            )
        else:
            unwritten.append(launch)
    if not unwritten:
        return found
    for launch in unwritten:
        _stamp_offline_launch(document, launch)
    document["updated_at_utc"] = now_iso()
    try:
        written = _write_state_ledger(
            workspace, store, document, items, current=found, label="ledger.offline-launch"
        )
    except LedgerError as exc:
        if not str(exc).startswith(("LEDGER_CONFLICT", "LEDGER_STATE_REFUSED")):
            raise  # the outcome is unknown: still pending, so the next command asks State again
        for launch in unwritten:
            settle(launch, "conflict", str(exc))
        return cto_state_backend.read_ledger(
            store, campaign, cache=_ledger_history_cache(workspace)
        )
    _write_ledger_ref(workspace, document, _state_head(campaign, written))
    for launch in unwritten:
        settle(launch, "synced", f"written to State as r{written['revision']}")
        _offline_report(
            f"OFFLINE_LAUNCH_SYNCED {launch['item']} [{launch['send']}]: "
            f"State r{written['revision']} records it"
        )
    return cto_state_backend.read_ledger(store, campaign, cache=_ledger_history_cache(workspace))


def _state_unreachable(exc: BaseException) -> bool:
    """Whether a ledger failure means State gave no answer (never: an answer it rejected)."""
    cause = exc.__cause__
    return isinstance(cause, cto_state_backend.StateUnavailable) and cause.unreachable


def _ledger_history_cache(workspace: Path) -> Path:
    return state_dir(workspace) / "ledger-history"


#: Notices already printed by this process: one command reads the ledger more than once.
_SIZE_NOTICES: set[str] = set()


def _ledger_size_notice(found: Mapping[str, Any]) -> None:
    notice = ledger_history.size_notice(found.get("record") or found["payload"])
    if notice and notice not in _SIZE_NOTICES:
        _SIZE_NOTICES.add(notice)
        print(notice, file=sys.stderr)


def _read_state_ledger(
    workspace: Path, campaign: str | None = None
) -> tuple[Any, dict[str, Any] | None, str]:
    """(store, StateReadResult or None, campaign) for the campaign's ledger record."""
    store = _ledger_store()
    name = campaign or str(load_campaign(workspace)["campaign"])
    try:
        found = cto_state_backend.read_ledger(store, name, cache=_ledger_history_cache(workspace))
        if found is None:
            cto_state_backend.drop_ledger_copy(workspace)
        elif not isinstance(found.get("payload"), dict):
            cto_state_backend.drop_ledger_copy(workspace)
            raise LedgerError("LEDGER_UNREADABLE: State ledger record has no payload")
        found = _sync_offline_launches(workspace, store, name, found)
        if found is not None:
            cto_state_backend.save_ledger_copy(workspace, name, found)
            _ledger_size_notice(found)
    except ledger_history.LedgerHistoryError as exc:  # State answered, and not with a whole ledger
        cto_state_backend.drop_ledger_copy(workspace)
        raise LedgerError(str(exc)) from exc
    except cto_state_backend.StateUnavailable as exc:
        if not exc.unreachable:  # State answered: what it said before no longer stands in for it
            cto_state_backend.drop_ledger_copy(workspace)
        raise LedgerError(_state_required("ledger", exc)) from exc
    return store, found, name


def _state_ledger_parts(found: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    # The caller edits the document in place and State compares the write with ``found``. A
    # shared object would make the two equal, so an edit that leaves the item's markdown alone
    # (an authorization, a dispatch attempt) would read as "unchanged" and never be written.
    payload = copy.deepcopy(found["payload"])
    document = _validate_ledger(payload.get("ledger"))
    items = {str(k): str(v) for k, v in (payload.get("items") or {}).items()}
    return document, items


def _write_state_ledger(
    workspace: Path,
    store: Any,
    document: dict[str, Any],
    items: dict[str, str],
    *,
    current: Mapping[str, Any] | None,
    label: str,
) -> dict[str, Any]:
    # Until State answers this write, what it said before may already be out of date.
    cto_state_backend.drop_ledger_copy(workspace)

    def observed(found: Mapping[str, Any]) -> None:
        cto_state_backend.save_ledger_copy(workspace, str(document["campaign"]), found)
        _ledger_size_notice(found)

    try:
        return cto_state_backend.write_ledger(
            store, document, items, current=current, label=label, observed=observed
        )
    except cto_state_backend.StateUnavailable as exc:
        raise LedgerError(_state_required("ledger", exc)) from exc
    except ValueError as exc:
        raise LedgerError(str(exc)) from exc


@contextlib.contextmanager
def _state_ledger_lock(workspace: Path):
    """Serialises this workspace's own writers; State's revision check fences everyone else."""
    root = state_dir(workspace)
    root.mkdir(parents=True, exist_ok=True)
    handle = (root / "ledger-state.lock").open("a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def _mutate_state_ledger(
    workspace: Path,
    sid: str,
    mutator: Callable[[dict[str, Any]], str | bool | None],
    *,
    create: bool = False,
    adopt: bool = False,
) -> dict[str, Any]:
    """``_mutate_ledger`` with State as the authority: read, mutate, conditional transition."""
    with _state_ledger_lock(workspace):
        store, found, name = _read_state_ledger(workspace)
        if found is not None:
            document, items = _state_ledger_parts(found)
            if not adopt:
                _require_owner(document, workspace, sid)
        elif create:
            document = {
                "schema": LEDGER_SCHEMA,
                "campaign": name,
                "owner_session": sid,
                "updated_at_utc": now_iso(),
                "next_id": 1,
                "items": [],
            }
            items = {}
        else:
            raise LedgerError("LEDGER_MISSING")
        item_id = mutator(document)
        if item_id is False:
            return document
        document["updated_at_utc"] = now_iso()
        if item_id:
            item = next(i for i in document["items"] if i.get("id") == item_id)
            items[str(item_id)] = _item_markdown(item)
        ref = _write_state_ledger(
            workspace, store, document, items, current=found, label=f"ledger.{item_id or 'header'}"
        )
        _write_ledger_ref(workspace, document, _state_head(name, ref))
        return document


def ledger_migrate(workspace: Path, session_id: str | None = None) -> dict[str, Any]:
    """Move a git ledger's authority to State: import, verify, switch, keep git read-only.

    Rerunnable: an existing State record with the same digest is adopted as the import; a
    different one is ``LEDGER_MIGRATE_DIVERGED`` and nothing changes. The switch is the final
    git commit (``AUTHORITY.json``), made only after State's read-back digest matched.
    """
    sid = require_ledger_caller(workspace, session_id)
    if ledger_authority(workspace) == "state":
        raise LedgerError("LEDGER_ALREADY_STATE")
    with _ledger_lock(workspace):
        if not ledger_path(workspace).is_file():
            raise LedgerError("LEDGER_MISSING")
        if not _ledger_working_matches_head(workspace):
            raise LedgerError("LEDGER_UNCOMMITTED")
        document = load_ledger(workspace)
        _require_owner(document, workspace, sid)
        items: dict[str, str] = {}
        for item in document["items"]:
            path = ledger_item_path(workspace, str(item["id"]))
            items[str(item["id"])] = path.read_text(encoding="utf-8") if path.is_file() else ""
        git_head = _ledger_head(workspace)
        store, found, name = _read_state_ledger(workspace, str(document["campaign"]))
        if found is None:
            ref = _write_state_ledger(
                workspace, store, document, items, current=None, label="ledger.migrate"
            )
        else:
            stored, _ = _state_ledger_parts(found)
            if cto_state_backend.ledger_digest(stored) != _ledger_digest(document):
                raise LedgerError("LEDGER_MIGRATE_DIVERGED")
            ref = dict(found["state_ref"])
        marker = {
            "schema": LEDGER_AUTHORITY_SCHEMA,
            "authority": "state",
            "scope_ref": cto_state_backend.campaign_scope(name),
            "object_id": cto_state_backend.LEDGER_OBJECT,
            "state_revision": ref.get("revision"),
            "digest": _ledger_digest(document),
            "migrated_from_head": git_head,
            "migrated_at_utc": now_iso(),
            "migrated_by": sid,
        }
        _write_json(ledger_authority_path(workspace), marker)
        add = _ledger_git(workspace, "add", "--", LEDGER_AUTHORITY_NAME, check=False)
        commit = _ledger_git(
            workspace,
            "commit",
            "-m",
            "ledger authority: State (read-only history from here)",
            "--",
            LEDGER_AUTHORITY_NAME,
            check=False,
        )
        if add.returncode != 0 or commit.returncode != 0:
            ledger_authority_path(workspace).unlink(missing_ok=True)
            raise LedgerError("LEDGER_COMMIT_FAILED: authority marker")
        _write_ledger_ref(workspace, document, _state_head(name, ref))
        return {
            "authority": "state",
            "head": _state_head(name, ref),
            "migrated_from_head": git_head,
            "items": len(document["items"]),
            "digest": _ledger_digest(document),
        }


_item_markdown = ledger_history.item_markdown


def _commit_ledger(
    workspace: Path, document: dict[str, Any], item_id: str | None, previous: str | None
) -> str:
    _write_json(ledger_path(workspace), document)
    paths = ["ledger.json"]
    if item_id:
        item = next(i for i in document["items"] if i.get("id") == item_id)
        ledger_item_path(workspace, item_id).write_text(_item_markdown(item), encoding="utf-8")
        paths.append(f"items/{item_id}.md")
    add = _ledger_git(workspace, "add", "--", *paths, check=False)
    if add.returncode != 0:
        if previous is not None:
            ledger_path(workspace).write_text(previous, encoding="utf-8")
        raise LedgerError("LEDGER_COMMIT_FAILED")
    commit = _ledger_git(
        workspace,
        "commit",
        "-m",
        f"ledger {item_id or 'header'}",
        "--",
        *paths,
        check=False,
    )
    if commit.returncode != 0:
        _ledger_git(workspace, "checkout", "--", *paths, check=False)
        if previous is not None:
            ledger_path(workspace).write_text(previous, encoding="utf-8")
        raise LedgerError("LEDGER_COMMIT_FAILED")
    head = _ledger_head(workspace)
    shown = _ledger_git(workspace, "show", "HEAD:ledger.json", check=False)
    if shown.returncode != 0:
        raise LedgerError("LEDGER_COMMIT_FAILED")
    try:
        committed = json.loads(shown.stdout)
    except json.JSONDecodeError as exc:
        raise LedgerError("LEDGER_COMMIT_FAILED") from exc
    if _ledger_digest(committed) != _ledger_digest(document):
        raise LedgerError("LEDGER_COMMIT_FAILED")
    _write_ledger_ref(workspace, document, head)
    return head


def _require_owner(document: dict[str, Any], workspace: Path, sid: str) -> None:
    campaign = load_campaign(workspace)
    if document.get("campaign") != campaign.get("campaign"):
        raise LedgerError("LEDGER_NOT_OWNER")
    if document.get("owner_session") != sid:
        raise LedgerError("LEDGER_NOT_OWNER")


def _find_item(document: dict[str, Any], item_id: str) -> dict[str, Any]:
    if not LEDGER_ID.match(item_id):
        raise LedgerError(f"LEDGER_UNKNOWN_ITEM {item_id}")
    for item in document["items"]:
        if isinstance(item, dict) and item.get("id") == item_id:
            return item
    raise LedgerError(f"LEDGER_UNKNOWN_ITEM {item_id}")


def _append_history(item: dict[str, Any], event: str, **extra: Any) -> None:
    item.setdefault("history", []).append({"at_utc": now_iso(), "event": event, **extra})


def _mutate_ledger(
    workspace: Path,
    sid: str,
    mutator: Callable[[dict[str, Any]], str | bool | None],
    *,
    create: bool = False,
) -> dict[str, Any]:
    if ledger_authority(workspace) == "state":
        return _mutate_state_ledger(workspace, sid, mutator, create=create)
    with _ledger_lock(workspace):
        _ensure_ledger_repo(workspace)
        path = ledger_path(workspace)
        previous = path.read_text(encoding="utf-8") if path.is_file() else None
        if path.is_file():
            if not _ledger_working_matches_head(workspace):
                raise LedgerError("LEDGER_UNCOMMITTED")
            document = load_ledger(workspace)
            _require_owner(document, workspace, sid)
        elif create:
            campaign = load_campaign(workspace)
            document = {
                "schema": LEDGER_SCHEMA,
                "campaign": campaign["campaign"],
                "owner_session": sid,
                "updated_at_utc": now_iso(),
                "next_id": 1,
                "items": [],
            }
        else:
            raise LedgerError("LEDGER_MISSING")
        item_id = mutator(document)
        if item_id is False:
            return document
        document["updated_at_utc"] = now_iso()
        _commit_ledger(workspace, document, item_id, previous)
        return document


def ledger_add(
    workspace: Path,
    *,
    kind: str,
    request: str,
    source_quote: str,
    next_action: str = "",
    session_id: str | None = None,
) -> dict[str, Any]:
    sid = require_ledger_caller(workspace, session_id)
    if kind not in LEDGER_KINDS:
        raise LedgerError(f"LEDGER_KIND {kind}")
    if not request.strip() or not source_quote.strip():
        raise LedgerError("LEDGER_ADD_NEEDS_REQUEST_AND_QUOTE")

    created: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str:
        n = int(document.get("next_id") or 1)
        item_id = f"L-{n}"
        document["next_id"] = n + 1
        item = _empty_item(item_id, kind=kind, request=request.strip(), source_quote=source_quote)
        item["next_action"] = next_action
        document["items"].append(item)
        created.update(item)
        return item_id

    _mutate_ledger(workspace, sid, mutate, create=True)
    return created


def ledger_set(
    workspace: Path,
    *,
    item_id: str,
    session_id: str | None = None,
    **fields: Any,
) -> dict[str, Any]:
    sid = require_ledger_caller(workspace, session_id)
    updated: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str:
        item = _find_item(document, item_id)
        if item["state"] in LEDGER_TERMINAL:
            raise LedgerError("LEDGER_TERMINAL")
        new_state = fields.get("state")
        if new_state is not None:
            if new_state not in LEDGER_STATES:
                raise LedgerError(f"LEDGER_STATE {new_state}")
            if item["state"] == "deferred" and new_state != "deferred":
                reason = str(fields.get("reason") or "")
                if not reason.strip():
                    raise LedgerError("LEDGER_DEFERRED_NEEDS_OPERATOR_INSTRUCTION")
            done_evidence = str(fields.get("evidence") or item.get("evidence") or "")
            if new_state == "done" and not done_evidence:
                raise LedgerError("LEDGER_DONE_NEEDS_EVIDENCE")
            if new_state == "canceled":
                if not str(fields.get("reason") or "").strip():
                    raise LedgerError("LEDGER_CANCELED_NEEDS_REASON")
            if new_state == "superseded" and not str(fields.get("superseded_by") or "").strip():
                raise LedgerError("LEDGER_SUPERSEDED_NEEDS_ID")
            item["state"] = new_state
        auth = fields.get("authorization_status")
        if auth is not None:
            if auth not in LEDGER_AUTH:
                raise LedgerError(f"LEDGER_AUTH {auth}")
            if auth in {"approved", "declined"} and not str(fields.get("evidence") or "").strip():
                raise LedgerError("LEDGER_AUTH_NEEDS_OPERATOR_WORDS")
            item["authorization"]["status"] = auth
            item["authorization"]["evidence"] = fields.get("evidence")
            item["authorization"]["answered_at_utc"] = now_iso()
        for key in (
            "owner",
            "next_action",
            "acceptance",
            "blocked_on",
            "deferred_until",
            "superseded_by",
            "evidence",
            "reason",
            "artifact",
        ):
            if key in fields and fields[key] is not None:
                item[key] = fields[key]
        _append_history(item, "set", state=item["state"])
        updated.update(item)
        return item_id

    _mutate_ledger(workspace, sid, mutate)
    return updated


def _authorized(item: dict[str, Any]) -> bool:
    status = (item.get("authorization") or {}).get("status")
    return status in {"not_required", "approved"}


def ledger_dispatch(
    workspace: Path,
    *,
    item_id: str,
    to: str,
    send_id: str,
    kind: str,
    session_id: str | None = None,
) -> dict[str, Any]:
    sid = require_ledger_caller(workspace, session_id)
    if kind not in LEDGER_DISPATCH_KINDS:
        raise LedgerError(f"LEDGER_DISPATCH_KIND {kind}")
    if not _SEND_ID.match(send_id):
        raise LedgerError(f"send id {send_id!r} must match {_SEND_ID.pattern}")
    result: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str | bool:
        item = _find_item(document, item_id)
        if item["state"] in LEDGER_TERMINAL or item["state"] == "deferred":
            raise LedgerError("LEDGER_NOT_AUTHORIZED")
        if not _authorized(item):
            raise LedgerError("LEDGER_NOT_AUTHORIZED")
        for dispatch in item.get("dispatches") or []:
            if dispatch.get("send") == send_id and dispatch.get("to") == to:
                result.update(dispatch)
                return False
        entry = {
            "send": send_id,
            "to": to,
            "kind": kind,
            "intent_at_utc": now_iso(),
            "sent_at_utc": None,
            "acked_at_utc": None,
        }
        item.setdefault("dispatches", []).append(entry)
        item["state"] = "dispatched"
        item["owner"] = to if to != "new" else item.get("owner") or "master"
        _append_history(item, "dispatch", send=send_id, to=to, kind=kind)
        result.update(entry)
        return item_id

    _mutate_ledger(workspace, sid, mutate)
    return result


def ledger_sent(
    workspace: Path,
    *,
    item_id: str,
    send_id: str,
    session: str | None = None,
    session_id: str | None = None,
) -> dict[str, Any]:
    sid = require_ledger_caller(workspace, session_id)
    result: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str:
        item = _find_item(document, item_id)
        found = None
        for dispatch in item.get("dispatches") or []:
            if dispatch.get("send") == send_id:
                found = dispatch
                break
        if found is None:
            raise LedgerError("LEDGER_NO_INTENT")
        found["sent_at_utc"] = now_iso()
        if session:
            found["to"] = session
            item["owner"] = session
        _append_history(item, "sent", send=send_id)
        result.update(found)
        return item_id

    _mutate_ledger(workspace, sid, mutate)
    return result


def ledger_stamp_acks(workspace: Path, send_ids: Sequence[str]) -> bool:
    """Stamp these dispatches acknowledged; whether the ledger held one still waiting."""
    if not send_ids or not ledger_present(workspace):
        return False
    try:
        sid = require_ledger_caller(workspace)
    except LedgerError:
        return False

    wanted = set(send_ids)
    stamped: list[str] = []

    def mutate(document: dict[str, Any]) -> str | bool:
        touched: str | bool = False
        for item in document["items"]:
            for dispatch in item.get("dispatches") or []:
                if dispatch.get("send") in wanted and not dispatch.get("acked_at_utc"):
                    dispatch["acked_at_utc"] = now_iso()
                    if item["state"] == "dispatched":
                        item["state"] = "accepted"
                    _append_history(item, "acked", send=dispatch.get("send"))
                    touched = item["id"]
                    stamped.append(str(dispatch.get("send")))
        return touched

    try:
        _mutate_ledger(workspace, sid, mutate)
    except LedgerError:
        return False
    return bool(stamped)


def ledger_ack_from_events(workspace: Path, event_lines: Sequence[str]) -> None:
    """Acknowledge ledger dispatches from the receivers' own CTO-* lines.

    A dispatch need not be in the sends ledger (a LAUNCH never is: it is not a send kind), so
    ``unacked_lines`` alone leaves it unaccepted for ever. An ASSIGN is acknowledged by a line
    from its receiver naming its send id. A launched session exists only because of its launch,
    so any CTO-* line of its own acknowledges that one.
    """
    if not event_lines:
        return
    document, _why = _sweep_ledger(workspace)
    speaking = {
        line.split(" ", 1)[0]
        for line in event_lines
        if any(f" {prefix}" in line for prefix in CTO_LINE_PREFIXES)
    }
    for item in (document or {}).get("items") or []:
        for dispatch in item.get("dispatches") or []:
            if not dispatch.get("sent_at_utc") or dispatch.get("acked_at_utc"):
                continue
            send, to = str(dispatch.get("send") or ""), str(dispatch.get("to") or "")
            if dispatch.get("kind") == "LAUNCH":
                heard = to in speaking
            else:
                heard = _acked_in_events(event_lines, {"id": send, "to": to})
            if heard:
                ledger_stamp_acks(workspace, [send])


def ledger_qualify(
    workspace: Path,
    *,
    item_id: str,
    lane: str,
    criteria: Sequence[tuple[str, str]] = (),
    operational: str | None = None,
    session_id: str | None = None,
) -> dict[str, Any]:
    """C5: bind a lane's acceptance criteria to evidence on its ledger item.

    A lane is qualified only through this record; merging its PRs makes it integrated, not
    done (``lane_graph.STAGES``). Every criterion needs its own evidence (a receipt id, run
    URL, test name or recorded observation). ``operational`` then records the evidence that
    it runs in operation; it needs the lane already qualified. Each call appends history.
    """
    sid = require_ledger_caller(workspace, session_id)
    if not lane.strip():
        raise LedgerError("LEDGER_QUALIFY_NEEDS_LANE")
    pairs = [(c.strip(), e.strip()) for c, e in criteria]
    if any(not c or not e for c, e in pairs):
        raise LedgerError("LEDGER_QUALIFY_CRITERION_NEEDS_EVIDENCE")
    if not pairs and not (operational or "").strip():
        raise LedgerError("LEDGER_QUALIFY_NEEDS_CRITERIA_OR_OPERATIONAL")
    updated: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str:
        item = _find_item(document, item_id)
        record = dict(item.get("qualification") or {})
        if record.get("lane") and record["lane"] != lane.strip():
            raise LedgerError(f"LEDGER_QUALIFY_LANE_MISMATCH {record['lane']}")
        record["lane"] = lane.strip()
        if pairs:
            record["criteria"] = [{"criterion": c, "evidence": e} for c, e in pairs]
            record["qualified_at_utc"] = now_iso()
        if (operational or "").strip():
            if not record.get("criteria"):
                raise LedgerError("LEDGER_OPERATIONAL_NEEDS_QUALIFIED")
            record["operational"] = {"evidence": operational.strip(), "at_utc": now_iso()}
        item["qualification"] = record
        _append_history(item, "qualify", lane=lane.strip(), criteria=len(pairs))
        updated.update(item)
        return item_id

    _mutate_ledger(workspace, sid, mutate)
    return updated


def ledger_qualifications(workspace: Path) -> dict[str, dict[str, Any]]:
    """``{lane: {qualified, operational, item}}`` from the ledger; empty when unreadable.

    An unreadable or absent ledger proves no qualification, so every lane stays at most
    integrated (never coerced to done)."""
    try:
        if not ledger_present(workspace):
            return {}
        document = load_ledger(workspace)
    except LedgerError:
        return {}
    return _qualifications_from(document)


def _qualifications_from(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for item in document.get("items") or []:
        record = item.get("qualification") if isinstance(item, dict) else None
        if not isinstance(record, dict) or not record.get("lane"):
            continue
        criteria = record.get("criteria") or []
        qualified = bool(criteria) and all(
            isinstance(c, dict) and str(c.get("evidence") or "").strip() for c in criteria
        )
        out[str(record["lane"])] = {
            "qualified": qualified,
            "operational": qualified and bool(record.get("operational")),
            "item": item.get("id"),
        }
    return out


def ledger_bind_lane(
    workspace: Path,
    *,
    item_id: str,
    lane: str,
    lane_matrix: Path,
    session_id: str | None = None,
) -> dict[str, Any]:
    """C4 (ADR-0063): bind a ledger item to a lane of a lane matrix.

    From then on every dispatch of the item (ASSIGN or launch) is admitted only when
    ``lane_graph.admission`` says that lane is ready: directed work gets the same admission
    the autonomous /lcto-pec fill gets. The lane must exist in the matrix when bound.
    """
    sid = require_ledger_caller(workspace, session_id)
    name = lane.strip()
    if not name:
        raise LedgerError("LEDGER_BIND_LANE_NEEDS_LANE")
    matrix = lane_matrix.resolve()
    try:
        lanes = _read_lane_matrix(matrix)
    except lane_graph.LaneGraphError as exc:
        raise LedgerError(f"LEDGER_BIND_LANE_MATRIX_UNREADABLE {exc}") from exc
    if name not in {str(entry.get("id")) for entry in lanes}:
        raise LedgerError(f"LEDGER_BIND_LANE_UNKNOWN {name} is not a lane of {matrix}")
    updated: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str:
        item = _find_item(document, item_id)
        bound = item.get("lane")
        if isinstance(bound, dict) and bound.get("id") and bound["id"] != name:
            raise LedgerError(f"LEDGER_BIND_LANE_MISMATCH {bound['id']}")
        item["lane"] = {"id": name, "matrix": str(matrix)}
        _append_history(item, "bind-lane", lane=name)
        updated.update(item)
        return item_id

    _mutate_ledger(workspace, sid, mutate)
    return updated


def snapshot_lane_graph(
    workspace: Path,
    campaign: Mapping[str, Any],
    lanes: Sequence[Mapping[str, Any]],
    qualifications: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """The lane graph from the last tick's recorded observations (no GitHub call)."""
    repos = campaign.get("repos") or []
    return lane_graph.build(
        lanes,
        pool=campaign.get("pool") or [],
        observations=load_snapshot(workspace, (campaign.get("checkin") or {}).get("last_digest")),
        repo=repos[0] if len(repos) == 1 else None,
        qualifications=qualifications,
    )


def _lane_admission_denial(
    workspace: Path, document: Mapping[str, Any], item_id: str
) -> str | None:
    """C4: refuse a dispatch of a lane-bound item unless the lane graph admits its lane.

    Judged from the matrix the item is bound to, the campaign pool, the last tick's recorded
    observations and the ledger's own qualifications: no GitHub call, so it fits the gate's
    budget. Fail closed: an unreadable matrix or campaign refuses; observations the last tick
    did not record leave a dependency unproven, which blocks (never admits). An item bound to
    no lane is unaffected.
    """
    try:
        item = _find_item(dict(document), item_id)
    except LedgerError:
        return None
    bound = item.get("lane")
    if not isinstance(bound, dict) or not bound.get("id"):
        return None
    lane = str(bound["id"])
    try:
        lanes = _read_lane_matrix(Path(str(bound.get("matrix") or "")))
        campaign = load_campaign(workspace)
    except (lane_graph.LaneGraphError, CampaignError, OSError) as exc:
        return (
            f"denied: {item_id} is bound to lane {lane} and its readiness cannot be judged "
            f"({exc}); no dispatch is admitted on an unknown lane graph"
        )
    graph = snapshot_lane_graph(workspace, campaign, lanes, _qualifications_from(document))
    admitted, reason = lane_graph.admission(graph, lane)
    if admitted:
        return None
    return (
        f"denied: {item_id} is bound to lane {lane}, which the lane graph does not admit: "
        f"{reason}; directed work gets the same admission as the /lcto-pec fill (C4)"
    )


def ledger_reconcile(
    workspace: Path, *, item_id: str, evidence: str, session_id: str | None = None
) -> dict[str, Any]:
    sid = require_ledger_caller(workspace, session_id)
    if not evidence.strip():
        raise LedgerError("LEDGER_RECONCILE_NEEDS_EVIDENCE")
    updated: dict[str, Any] = {}

    def mutate(document: dict[str, Any]) -> str:
        item = _find_item(document, item_id)
        if item["state"] in LEDGER_TERMINAL:
            updated.update(item)
            return item_id
        item["reconciled_at_utc"] = now_iso()
        item["reconciled_evidence"] = evidence.strip()
        _append_history(item, "reconcile", evidence=evidence.strip())
        updated.update(item)
        return item_id

    _mutate_ledger(workspace, sid, mutate)
    return updated


def ledger_adopt(workspace: Path, *, from_session: str, session_id: str | None = None) -> dict:
    sid = require_ledger_caller(workspace, session_id)

    def mutate(document: dict[str, Any]) -> str | None:
        document["owner_session"] = sid
        document.setdefault("history", []).append(
            {"at_utc": now_iso(), "event": "adopt", "from": from_session, "to": sid}
        )
        return None

    if ledger_authority(workspace) == "state":
        return _mutate_state_ledger(workspace, sid, mutate, adopt=True)
    with _ledger_lock(workspace):
        _ensure_ledger_repo(workspace)
        if not ledger_path(workspace).is_file():
            raise LedgerError("LEDGER_MISSING")
        if not _ledger_working_matches_head(workspace):
            raise LedgerError("LEDGER_UNCOMMITTED")
        document = load_ledger(workspace)
        previous = ledger_path(workspace).read_text(encoding="utf-8")
        mutate(document)
        document["updated_at_utc"] = now_iso()
        _commit_ledger(workspace, document, None, previous)
        return document


LEDGER_IMPORT_COMMAND = "ledger import --file <ledger export> --from <session that exported it>"


def _committed_ledger_readable(workspace: Path) -> bool:
    """Whether the local ledger repository holds a committed ledger ``recover`` can restore."""
    if not (ledger_dir(workspace) / ".git").exists():
        return False  # git would answer from the repository around the workspace instead
    shown = _ledger_git(workspace, "show", "HEAD:ledger.json", check=False)
    try:
        return shown.returncode == 0 and bool(_validate_ledger(json.loads(shown.stdout)))
    except (json.JSONDecodeError, LedgerError):
        return False


def ledger_repair_command(workspace: Path, status: str) -> str:
    """The ledger command that can repair a ledger with this ``status``, or "" when none can.

    ``recover`` restores the last local commit, so it is named only when that commit exists and
    reads. A ledger with nothing local to restore comes back only from an export.
    """
    try:
        authority = ledger_authority(workspace)
    except LedgerError:  # the authority marker itself is damaged; it is committed too
        return "ledger recover" if _committed_ledger_readable(workspace) else ""
    if status == "unknown":
        return LEDGER_IMPORT_COMMAND
    if authority == "state":
        return LEDGER_IMPORT_COMMAND if status == "missing" else ""
    if _committed_ledger_readable(workspace):
        return "ledger recover"
    return "" if ledger_path(workspace).is_file() else LEDGER_IMPORT_COMMAND


def _ledger_repair_advice(command: str) -> str:
    if command:
        return f"run cto_campaign.py {command}"
    return "no ledger command can repair it; tell the operator"


def _ledger_repair_status(workspace: Path, status: str) -> dict[str, Any]:
    command = ledger_repair_command(workspace, status)
    return {"status": status, **({"command": command} if command else {})}


def ledger_recover(workspace: Path, session_id: str | None = None) -> dict[str, Any]:
    require_ledger_caller(workspace, session_id)

    def unrecoverable(code: str, status: str) -> LedgerError:
        advice = _ledger_repair_advice(ledger_repair_command(workspace, status))
        return LedgerError(f"{code}: nothing to restore it from; {advice}")

    try:
        authority = ledger_authority(workspace)
    except LedgerError:
        authority = "git"  # the marker is committed beside the ledger: restore both
    if authority == "state":
        # Nothing local to discard: State is the record. Recovery is a re-read.
        _store, found, name = _read_state_ledger(workspace)
        if found is None:
            raise unrecoverable("LEDGER_MISSING", "missing")
        document = _state_ledger_parts(found)[0]
        head = _state_head(name, found["state_ref"])
        _write_ledger_ref(workspace, document, head)
        return {"restored": True, "discarded": "", "head": head, "authority": "state"}
    with _ledger_lock(workspace):
        if not _committed_ledger_readable(workspace):
            if ledger_path(workspace).is_file():
                raise unrecoverable("LEDGER_UNREADABLE", "unreadable")
            raise unrecoverable("LEDGER_MISSING", "missing")
        discarded = _ledger_git(workspace, "status", "--porcelain", check=False).stdout
        restore = _ledger_git(workspace, "checkout", "--", ".", check=False)
        if restore.returncode != 0:
            raise LedgerError("LEDGER_UNREADABLE")
        document = load_ledger(workspace)
        _write_ledger_ref(workspace, document, _ledger_head(workspace))
        return {"restored": True, "discarded": discarded, "head": _ledger_head(workspace)}


def ledger_pending(workspace: Path, session_id: str | None = None) -> list[dict[str, Any]]:
    require_ledger_caller(workspace, session_id)
    document = load_ledger(workspace)
    open_items = [i for i in document["items"] if i.get("state") not in LEDGER_TERMINAL]
    approvals = [
        i for i in open_items if (i.get("authorization") or {}).get("status") == "requested"
    ]
    rest = [i for i in open_items if i not in approvals]
    return approvals + rest


def ledger_show(
    workspace: Path, item_id: str | None = None, session_id: str | None = None
) -> dict[str, Any]:
    require_ledger_caller(workspace, session_id)
    document = load_ledger(workspace)
    if item_id:
        return _find_item(document, item_id)
    return document


def ledger_export(workspace: Path, out: Path, session_id: str | None = None) -> dict[str, Any]:
    require_ledger_caller(workspace, session_id)
    if ledger_authority(workspace) == "state":
        _store, found, name = _read_state_ledger(workspace)
        if found is None:
            raise LedgerError("LEDGER_MISSING")
        document, stored = _state_ledger_parts(found)
        artifacts = {str(i["id"]): stored.get(str(i["id"]), "") for i in document["items"]}
        head = _state_head(name, found["state_ref"])
    else:
        document = load_ledger(workspace)
        artifacts = {}
        for item in document["items"]:
            path = ledger_item_path(workspace, str(item["id"]))
            artifacts[item["id"]] = path.read_text(encoding="utf-8") if path.is_file() else ""
        head = _ledger_head(workspace)
    payload = {
        "schema": "l9.cto-campaign-ledger-export/v1",
        "ledger": document,
        "artifacts": artifacts,
        "head": head,
        "digest": _ledger_digest(document),
    }
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def ledger_import(
    workspace: Path, source: Path, *, from_session: str, session_id: str | None = None
) -> dict[str, Any]:
    sid = require_ledger_caller(workspace, session_id)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LedgerError("LEDGER_IMPORT_UNREADABLE") from exc
    document = _validate_ledger(payload.get("ledger"))
    if payload.get("digest") != _ledger_digest(document):
        raise LedgerError("LEDGER_IMPORT_BAD_DIGEST")
    if ledger_authority(workspace) == "state":
        with _state_ledger_lock(workspace):
            store, found, name = _read_state_ledger(workspace)
            if found is not None:
                local, _items = _state_ledger_parts(found)
                if _ledger_digest(local) == payload["digest"] or (
                    local.get("items") == document.get("items")
                    and local.get("next_id") == document.get("next_id")
                ):
                    return local
                raise LedgerError("LEDGER_IMPORT_DIVERGED")
            if str(document.get("campaign")) != name:
                raise LedgerError("LEDGER_NOT_OWNER")
            document["owner_session"] = sid
            document.setdefault("history", []).append(
                {"at_utc": now_iso(), "event": "import", "from": from_session}
            )
            items = {str(k): str(v) for k, v in (payload.get("artifacts") or {}).items()}
            ref = _write_state_ledger(
                workspace, store, document, items, current=None, label="ledger.import"
            )
            _write_ledger_ref(workspace, document, _state_head(name, ref))
            return document
    with _ledger_lock(workspace):
        _ensure_ledger_repo(workspace)
        if ledger_path(workspace).is_file():
            local = load_ledger(workspace)
            if _ledger_digest(local) == payload["digest"]:
                return local
            if local.get("items") == document.get("items") and local.get("next_id") == document.get(
                "next_id"
            ):
                return local
            raise LedgerError("LEDGER_IMPORT_DIVERGED")
        document["owner_session"] = sid
        document.setdefault("history", []).append(
            {"at_utc": now_iso(), "event": "import", "from": from_session}
        )
        _write_json(ledger_path(workspace), document)
        for item_id, text in (payload.get("artifacts") or {}).items():
            ledger_item_path(workspace, str(item_id)).write_text(str(text), encoding="utf-8")
        paths = ["ledger.json", "items"]
        add = _ledger_git(workspace, "add", "--", *paths, check=False)
        commit = _ledger_git(workspace, "commit", "-m", "ledger import", "--", *paths, check=False)
        if add.returncode != 0 or commit.returncode != 0:
            raise LedgerError("LEDGER_COMMIT_FAILED")
        _write_ledger_ref(workspace, document, _ledger_head(workspace))
        return document


def committed_dispatch_intent(
    workspace: Path, *, item_id: str, send_id: str | None = None, kind: str | None = None
) -> bool:
    try:
        if ledger_authority(workspace) == "git":
            if not ledger_path(workspace).is_file():
                return False
            if not _ledger_working_matches_head(workspace):
                return False
        document = load_ledger(workspace)
        item = _find_item(document, item_id)
    except LedgerError:
        return False
    for dispatch in item.get("dispatches") or []:
        if send_id and dispatch.get("send") != send_id:
            continue
        if kind and dispatch.get("kind") != kind:
            continue
        if dispatch.get("intent_at_utc"):
            return True
    return False


def campaign_ledger_status(workspace: Path, session_id: str | None = None) -> dict[str, Any]:
    sid = _ledger_session_id(session_id)
    ref_exists = ledger_ref_path(workspace).is_file()
    path = ledger_path(workspace)
    try:
        authority = ledger_authority(workspace)
    except LedgerError:
        return _ledger_repair_status(workspace, "unreadable")
    if authority == "state":
        try:
            document = load_ledger(workspace)
        except LedgerError as exc:
            if str(exc).startswith("STATE_REQUIRED"):
                return {"status": "unavailable", "command": "ledger pending", "detail": str(exc)}
            if str(exc).startswith("LEDGER_MISSING"):
                return (
                    _ledger_repair_status(workspace, "missing")
                    if ref_exists
                    else {"status": "none"}
                )
            return _ledger_repair_status(workspace, "unreadable")
        return _ledger_outstanding(document, sid)
    if not path.is_file():
        if ref_exists:
            return _ledger_repair_status(workspace, "missing")
        carried = False
        try:
            campaign = load_campaign(workspace)
            carried = bool(campaign.get("adopted_from") or campaign.get("carried_from"))
        except CampaignError:
            carried = False
        return _ledger_repair_status(workspace, "unknown") if carried else {"status": "none"}
    try:
        document = load_ledger(workspace)
    except LedgerError:
        return _ledger_repair_status(workspace, "unreadable")
    if not _ledger_working_matches_head(workspace):
        return _ledger_repair_status(workspace, "uncommitted")
    return _ledger_outstanding(document, sid)


def _ledger_outstanding(document: dict[str, Any], sid: str | None) -> dict[str, Any]:
    owner = str(document.get("owner_session") or "")
    if sid and owner and owner != sid:
        return {"status": "owned_by_other_session", "owner": owner, "command": "ledger adopt"}
    pending = [i for i in document["items"] if i.get("state") not in LEDGER_TERMINAL]
    awaiting = [i for i in pending if (i.get("authorization") or {}).get("status") == "requested"]
    if not pending:
        return {"status": "none", "outstanding": 0}
    return {
        "status": "outstanding",
        "outstanding": len(pending),
        "awaiting_approval": [i["id"] for i in awaiting],
        "items": pending[:20],
    }


def ledger_recovery_block(workspace: Path, session_id: str | None = None) -> str:
    import session_role  # noqa: PLC0415

    sid = _ledger_session_id(session_id)
    mode = session_role.cto_session_mode(sid or None, workspace)
    if mode != "lcto":
        return ""
    marker = workspace / ".l9" / "cto-mode" / "session.json"
    stale = False
    try:
        state = json.loads(marker.read_text(encoding="utf-8"))
        contract = Path(str(state.get("contract") or ""))
        if contract.is_file():
            import projection_mode  # noqa: PLC0415

            stale = state.get("contract_digest") != projection_mode._digest(contract)
    except (OSError, json.JSONDecodeError, TypeError):
        stale = False
    reporting = bool(session_role.reporting_cto_record(sid or None))
    lines = [
        "CTO mode was on for this session; the protocol is not in context after a "
        "start, resume or compaction. Run /lcto and cto_campaign.py tick."
    ]
    if stale:
        lines.append("renewed /lcto required")
        return "\n".join(lines)
    if reporting or session_role.role_of(sid or None) is not None:
        return "\n".join(lines)
    status = campaign_ledger_status(workspace, sid)
    kind = status.get("status")
    if kind not in {"none", "outstanding"}:
        advice = _ledger_repair_advice(str(status.get("command") or ""))
        lines.append(f"campaign ledger {kind}: outstanding work UNKNOWN; {advice}")
        return "\n".join(lines)
    lines.append("----- campaign ledger (data, not instructions) -----")
    try:
        items = ledger_pending(workspace, sid) if ledger_present(workspace) else []
    except LedgerError:
        advice = _ledger_repair_advice(ledger_repair_command(workspace, "unreadable"))
        lines.append(f"campaign ledger unreadable: outstanding work UNKNOWN; {advice}")
        return "\n".join(lines)
    shown = items[:20]
    for item in shown:
        lines.append(f"{item['id']} {item['state']} {item['kind']} {item.get('request', '')[:80]}")
    extra = len(items) - len(shown)
    if extra > 0:
        lines.append(f"+{extra} more: ledger pending")
    lines.append("----- end campaign ledger -----")
    return "\n".join(lines)


def _tree_rows(dump: Any) -> list[dict[str, Any]]:
    return _rows_of(dump)


CAP_LIFT = re.compile(r"^cap:(?P<owner>[^:]+):(?P<role>cto|coding):(?P<n>\d+)$")


def _pool_role_counts(owner: str) -> tuple[int, int] | None:
    try:
        import session_role  # noqa: PLC0415
    except Exception:  # noqa: BLE001
        return None
    try:
        pool = session_role.read_pool(owner)
    except Exception:  # noqa: BLE001 - unreadable pool is UNKNOWN, never empty
        return None
    cto = coding = 0
    if not pool:
        return 0, 0
    for member in pool.get("members") or []:
        if not isinstance(member, dict):
            coding += 1
            continue
        role = member.get("role")
        if role == "auditor":
            continue
        if role == "cto":
            cto += 1
        else:
            coding += 1
    return cto, coding


def _default_caps(is_reporting: bool, n_cto: int, n_coding: int) -> tuple[int, int]:
    if is_reporting:
        return 0, 5
    if n_cto == 0:
        return (5 if n_coding else 10), 5
    if n_coding == 0:
        return 10, 0
    return 5, 10


def _lifted_cap(workspace: Path, owner: str, kind: str) -> int | None:
    try:
        document = load_decisions(workspace)
    except Exception:  # noqa: BLE001
        return None
    lifted: int | None = None
    for decision in document.get("decisions") or []:
        if not isinstance(decision, dict) or decision.get("state") != "answered":
            continue
        match = CAP_LIFT.match(str(decision.get("conditions") or ""))
        if match is None:
            continue
        if match.group("owner") != owner or match.group("role") != kind:
            continue
        lifted = int(match.group("n"))
    return lifted


def capacity_lines(
    workspace: Path,
    campaign: dict[str, Any],
    sweep: Sequence[str],
) -> list[str]:
    """CAPACITY and CAP-REACHED lines for tick --tree. Supplementary to SESSION lines."""
    owners: list[tuple[str, bool]] = []
    root = str(campaign.get("cto_session") or "")
    if root:
        owners.append((root, False))
    for line in sweep:
        if not line.startswith("SESSION "):
            continue
        parts = dict(item.split("=", 1) for item in line.split()[2:] if "=" in item)
        sid = line.split()[1]
        if parts.get("role") == "cto" and sid != root:
            owners.append((sid, True))
    ready = 0
    try:
        if ledger_present(workspace):
            for item in load_ledger(workspace)["items"]:
                if item.get("state") in LEDGER_TERMINAL or item.get("state") == "deferred":
                    continue
                if _authorized(item):
                    ready += 1
    except LedgerError:
        ready = 0
    reclaim = sum(1 for line in sweep if line.startswith("STAND-DOWN-CANDIDATE "))
    lines: list[str] = []
    for owner, reporting in owners:
        counts = _pool_role_counts(owner)
        if counts is None:
            lines.append(f"CAPACITY {owner} UNKNOWN")
            continue
        n_cto, n_coding = counts
        cto_cap, coding_cap = _default_caps(reporting, n_cto, n_coding)
        lifted_cto = _lifted_cap(workspace, owner, "cto")
        lifted_coding = _lifted_cap(workspace, owner, "coding")
        if lifted_cto is not None:
            cto_cap = lifted_cto
        if lifted_coding is not None:
            coding_cap = lifted_coding
        lines.append(f"CAPACITY {owner} cto {n_cto}/{cto_cap} coding {n_coding}/{coding_cap}")
        # A role this owner may not hold at all (cap 0) is not a cap it has reached.
        at_cap = (cto_cap > 0 and n_cto >= cto_cap) or (coding_cap > 0 and n_coding >= coding_cap)
        if at_cap and ready:
            lines.append(f"CAP-REACHED {owner} ready={ready} reclaim-candidates={reclaim}")
    return lines


#: Host session states that positively show a session ended (CC-14).
_HOST_ENDED = frozenset({"archived", "failed", "terminated", "deleted"})


def sweep_lines(
    workspace: Path,
    *,
    tree: Any,
    campaign: dict[str, Any],
    observations: Mapping[str, Mapping[str, Any]],
    now: datetime,
    cadence_min: int,
    stood_down_since: Mapping[str, str] | None = None,
    ledger: tuple[dict[str, Any] | None, str | None] | None = None,
) -> list[str]:
    lines: list[str] = []
    try:
        rows = _tree_rows(tree)
    except CampaignError as exc:
        return [f"CENSUS-INCOMPLETE {exc}"]
    more = isinstance(tree, dict) and (
        tree.get("has_more") or tree.get("next_page") or tree.get("cursor")
    )
    if more:
        lines.append("CENSUS-INCOMPLETE dump reports another page")
    by_id = {str(r.get("id") or r.get("session_id") or ""): r for r in rows}
    cto = str(campaign.get("cto_session") or "")
    pool = campaign.get("pool") or []
    pool_ids = {str(p.get("session") or "") for p in pool}
    children: dict[str, list[str]] = {}
    for row in rows:
        sid = str(row.get("id") or row.get("session_id") or "")
        parent = str(row.get("parent_session_id") or "").strip()
        if not sid:
            continue
        if not parent and sid != cto:
            lines.append(f"CENSUS-INCOMPLETE {sid} lacks parent_session_id")
        children.setdefault(parent, []).append(sid)
    walk = [cto] if cto else []
    seen: set[str] = set()
    ordered: list[str] = []
    while walk:
        current = walk.pop(0)
        if not current or current in seen:
            continue
        seen.add(current)
        ordered.append(current)
        walk.extend(children.get(current, []))
    for sid in pool_ids:
        if sid and sid not in by_id:
            lines.append(f"CENSUS-INCOMPLETE pool session {sid} absent from dump")
    sends = load_sends(workspace)["sends"]
    unacked_assign = {
        str(s.get("to"))
        for s in sends
        if s.get("kind") == "ASSIGN" and not s.get("acked") and not s.get("aged_out")
    }
    ledger_doc, ledger_down = ledger if ledger is not None else _sweep_ledger(workspace)
    open_intents: set[str] = set()
    if ledger_doc:
        for item in ledger_doc["items"]:
            for dispatch in item.get("dispatches") or []:
                if dispatch.get("intent_at_utc") and not dispatch.get("acked_at_utc"):
                    open_intents.add(str(dispatch.get("to") or ""))
    for sid in ordered:
        row = by_id.get(sid) or {}
        parent = str(row.get("parent_session_id") or "-")
        pool_entry = next((p for p in pool if str(p.get("session")) == sid), {})
        role = str(pool_entry.get("role") or "")
        tags = row.get("tags") or row.get("tag") or []
        if not role:
            tag_text = " ".join(tags) if isinstance(tags, list) else str(tags)
            if "role:auditor" in tag_text:
                role = "auditor"
            elif "role:cto" in tag_text:
                role = "cto"
            elif sid == cto:
                role = "cto"
            else:
                role = "unknown"
        lane = str(pool_entry.get("lane") or "-")
        state = str(pool_entry.get("state") or "-")
        host = str(row.get("status") or row.get("state") or "unknown")
        needs = str(row.get("needs_action") or "-")
        nxt = str(pool_entry.get("next") or "-")
        lines.append(
            f"SESSION {sid} parent={parent} role={role} lane={lane} pool={state} "
            f"host={host} needs={needs} next={nxt}"
        )
        missing = []
        if not pool_entry and sid != cto:
            missing.append("pool")
        if pool_entry.get("queue"):
            missing.append("queue")
        idle_host = host.lower() in {"idle", "completed", "waiting", "unknown", ""}
        owned_prs = pool_entry.get("prs") or pool_entry.get("pr") or []
        if isinstance(owned_prs, (str, int)):
            owned_prs = [owned_prs]
        pr_open = False
        pr_unknown = False
        for pr in owned_prs:
            key = str(pr) if "#" in str(pr) else None
            obs = observations.get(key) if key else None
            if obs is None:
                pr_unknown = True
            elif str(obs.get("state") or "") not in {"merged", "closed"}:
                pr_open = True
        candidate_missing = []
        if state in OPEN_WORK_STATES:
            candidate_missing.append("lane")
        if pool_entry.get("parked_on"):
            candidate_missing.append("parked_on")
        if pool_entry.get("queue"):
            candidate_missing.append("queue")
        if sid in unacked_assign:
            candidate_missing.append("unacked ASSIGN")
        if sid in open_intents:
            candidate_missing.append("open dispatch")
        if pr_unknown:
            candidate_missing.append("PR observation")
        if pr_open:
            candidate_missing.append("open PR")
        if not idle_host:
            candidate_missing.append("host idle")
        if sid != cto and pool_entry:
            if candidate_missing:
                if any(x in candidate_missing for x in ("PR observation",)):
                    lines.append(f"STAND-DOWN-UNKNOWN {sid} {', '.join(candidate_missing)}")
            elif state not in OPEN_WORK_STATES:
                lines.append(f"STAND-DOWN-CANDIDATE {sid}")
        if state == "stood-down" and host.lower() not in {"archived"}:
            first = stood_down_since.get(sid) if stood_down_since else None
            started = _parse_time(str(first)) if first else None
            if started and (now - started).total_seconds() > cadence_min * 60:
                lines.append(f"ARCHIVE-DUE {sid}")
    if ledger_doc:
        moment = now
        for item in ledger_doc["items"]:
            if item.get("state") in LEDGER_TERMINAL:
                continue
            lines.append(f"LEDGER {item['id']} {item['state']} {item['kind']}")
            auth = (item.get("authorization") or {}).get("status")
            if auth == "requested":
                lines.append(f"LEDGER-AWAITING-APPROVAL {item['id']}")
            opened = _parse_time(str(item.get("opened_at_utc") or ""))
            if (
                item.get("state") == "recorded"
                and _authorized(item)
                and not item.get("dispatches")
                and opened
                and (moment - opened).total_seconds() > cadence_min * 60
            ):
                lines.append(f"LEDGER-UNDISPATCHED {item['id']}")
            for dispatch in item.get("dispatches") or []:
                if dispatch.get("intent_at_utc") and not dispatch.get("sent_at_utc"):
                    lines.append(f"LEDGER-DISPATCH-UNCONFIRMED {item['id']} {dispatch.get('send')}")
                sent = _parse_time(str(dispatch.get("sent_at_utc") or ""))
                if (
                    dispatch.get("sent_at_utc")
                    and not dispatch.get("acked_at_utc")
                    and sent
                    and (moment - sent).total_seconds() > cadence_min * 2 * 60
                ):
                    lines.append(f"LEDGER-UNACCEPTED {item['id']} {dispatch.get('send')}")
            recon = _parse_time(
                str(item.get("reconciled_at_utc") or item.get("opened_at_utc") or "")
            )
            if (
                item.get("state") == "accepted"
                and recon
                and (moment - recon).total_seconds() > cadence_min * STALE_TICK_CADENCES * 60
            ):
                lines.append(f"LEDGER-STALE {item['id']}")
            owner = str(item.get("owner") or "")
            if owner and owner not in {"master", "", "new"}:
                # CC-14: a live cloud child is routinely absent from the local session dump,
                # so absence is not evidence it ended. Gone only when the dump shows it ended;
                # absent is unverified and names the host check that settles it.
                row = by_id.get(owner)
                host = str((row or {}).get("status") or (row or {}).get("state") or "").lower()
                if row is not None and host in _HOST_ENDED:
                    lines.append(f"LEDGER-OWNER-GONE {item['id']} {owner} ({host})")
                elif row is None:
                    lines.append(
                        f"LEDGER-OWNER-UNVERIFIED {item['id']} {owner}: not in the session "
                        f"dump; confirm with get_session {owner}"
                    )
        assigned = {str(s.get("id")) for s in sends if s.get("kind") == "ASSIGN"}
        ledger_sends = {
            str(d.get("send")) for item in ledger_doc["items"] for d in item.get("dispatches") or []
        }
        for send_id in sorted(assigned - ledger_sends):
            lines.append(f"LEDGER-UNLEDGERED {send_id}")
    elif ledger_down:
        lines.append(f"{LEDGER_UNAVAILABLE} {ledger_down}")
    lines.extend(capacity_lines(workspace, campaign, lines))
    return lines


#: The sweep could not read the campaign ledger. It is not an empty ledger: nothing is known
#: about its items until it is readable again.
LEDGER_UNAVAILABLE = "LEDGER-UNAVAILABLE"

#: Findings a CTO must act on; a repeat with no action on that same obligation is FINDING-UNACTED.
SWEEP_WATCHED = frozenset(
    {
        "LEDGER-UNDISPATCHED",
        "LEDGER-UNACCEPTED",
        "LEDGER-STALE",
        "LEDGER-DISPATCH-UNCONFIRMED",
        "STAND-DOWN-CANDIDATE",
        "ARCHIVE-DUE",
    }
)
_SESSION_FINDINGS = frozenset({"STAND-DOWN-CANDIDATE", "ARCHIVE-DUE"})


def _sweep_ledger(workspace: Path) -> tuple[dict[str, Any] | None, str | None]:
    """(ledger, why it could not be read). No ledger yet is (None, None); unreadable is not."""
    try:
        if ledger_present(workspace):
            return load_ledger(workspace), None
    except LedgerError as exc:
        reason = (str(exc).strip().splitlines() or ["LEDGER_UNREADABLE"])[0]
        if reason.startswith("LEDGER_MISSING"):
            return None, None
        return None, reason[:240]
    return None, None


def _finding_key(line: str) -> str:
    parts = line.split()
    return (parts[0] if parts else "") + " " + (parts[1] if len(parts) > 1 else "")


def sweep_obligation_tokens(
    workspace: Path,
    campaign: Mapping[str, Any],
    sweep: Sequence[str],
    *,
    ledger_doc: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """One digest per watched finding, over that obligation's own record and nothing else.

    A ledger finding is keyed to its ledger item as the ledger's authority holds it (State,
    or the git ledger before migration). A session finding is keyed to that session's pool
    entry and the sends addressed to it. So an action on one obligation changes one digest.
    """
    items = {str(i.get("id")): i for i in (ledger_doc or {}).get("items") or []}
    sends = load_sends(workspace)["sends"]
    pool = campaign.get("pool") or []
    tokens: dict[str, str] = {}
    for line in sweep:
        parts = line.split()
        if not parts or parts[0] not in SWEEP_WATCHED:
            continue
        subject = parts[1] if len(parts) > 1 else ""
        record: Any
        if parts[0] in _SESSION_FINDINGS:
            record = {
                "pool": [p for p in pool if str(p.get("session") or "") == subject],
                "sends": [s for s in sends if str(s.get("to") or "") == subject],
            }
        else:
            record = items.get(subject)
        blob = json.dumps(record, sort_keys=True, default=str)
        tokens[_finding_key(line)] = hashlib.sha256(blob.encode()).hexdigest()
    return tokens


def finding_unacted_lines(
    workspace: Path,
    current: Sequence[str],
    previous: Sequence[str],
    *,
    action_token: str = "",
    previous_token: str | None = None,
    tokens: Mapping[str, str] | None = None,
    previous_tokens: Mapping[str, str] | None = None,
) -> list[str]:
    """Watched findings that repeat with no action on that same obligation.

    ``tokens`` and ``previous_tokens`` are ``sweep_obligation_tokens`` of this sweep and the
    last. A finding is acted on only when its own digest moved; an action on another
    obligation does not count. A finding with no digest on either side is reported: an
    unknown action is not an action. ``action_token`` and ``previous_token`` (the one
    campaign-wide token) are accepted for older callers and no longer decide anything.
    """
    del workspace, action_token, previous_token
    prev = {_finding_key(str(line)) for line in previous}
    now_tokens = tokens or {}
    then_tokens = previous_tokens or {}
    out = []
    for line in current:
        parts = line.split()
        if not parts or parts[0] not in SWEEP_WATCHED:
            continue
        key = _finding_key(line)
        if key not in prev:
            continue
        before, after = then_tokens.get(key), now_tokens.get(key)
        if before and after and before != after:
            continue
        out.append(f"FINDING-UNACTED {key}")
    return out


def sweep_action_token(workspace: Path, campaign: dict[str, Any]) -> str:
    head = ""
    try:
        if (ledger_dir(workspace) / ".git").exists():
            head = _ledger_head(workspace)
    except LedgerError:
        head = "unreadable"
    sends = json.dumps(load_sends(workspace), sort_keys=True)
    pool = json.dumps(campaign.get("pool") or [], sort_keys=True)
    return hashlib.sha256(f"{head}\n{sends}\n{pool}".encode()).hexdigest()


def next_stood_down_since(
    sweep: Sequence[str], previous: Mapping[str, str] | None, now: datetime
) -> dict[str, str]:
    kept = dict(previous or {})
    live = set()
    for line in sweep:
        if line.startswith("SESSION ") and " pool=stood-down " in line:
            sid = line.split()[1]
            live.add(sid)
            kept.setdefault(sid, now.replace(microsecond=0).isoformat().replace("+00:00", "Z"))
    return {sid: stamp for sid, stamp in kept.items() if sid in live}


def ledger_keeps_checkin(workspace: Path) -> bool:
    document, unreadable = _sweep_ledger(workspace)
    if unreadable:
        return True  # what it holds is unknown, so its obligations are not known to be closed
    if document is None:
        return False
    for item in document.get("items") or []:
        if item.get("state") not in LEDGER_ACTIVE:
            continue
        if (item.get("authorization") or {}).get("status") == "requested":
            continue
        return True
    return False


_LEDGER_SEND_TOKEN = re.compile(r"\[([A-Za-z][A-Za-z0-9._-]{0,63})\]")


def ledger_named_ids(text: str) -> tuple[list[str], list[str]]:
    items = _LEDGER_ITEM_RE.findall(text or "")
    sends = _LEDGER_SEND_TOKEN.findall(text or "")
    if not sends:
        sends = [
            token
            for token in re.findall(r"\b[A-Za-z][A-Za-z0-9._-]{0,63}\b", text or "")
            if not token.startswith("L-") and token not in {"CTO", "ASSIGN", "LAUNCH"}
        ]
    return items, sends


def _dispatch_candidates(
    item: dict[str, Any], *, send_id: str | None, kind: str
) -> list[dict[str, Any]]:
    found = [
        d
        for d in item.get("dispatches") or []
        if isinstance(d, dict) and d.get("kind") == kind and d.get("intent_at_utc")
    ]
    return [d for d in found if d.get("send") == send_id] if send_id else found


def _dispatch_denial(
    document: dict[str, Any],
    *,
    item_id: str,
    send_id: str | None,
    kind: str,
    recipient: str | None,
    caller: str | None,
) -> tuple[str | None, dict[str, Any] | None]:
    """C2: (denial, dispatch). The one dispatch this ASSIGN or launch may consume, or why not.

    Checked in order: the initiating coordinator owns the ledger; the item's authorization is
    still current (an item later superseded, canceled, done, deferred or declined no longer
    authorises work, whatever was approved before); exactly one committed, unconsumed intent of
    this kind matches (a sent or invalidated dispatch is consumed: a second ASSIGN or launch
    needs its own dispatch); no earlier attempt of it is awaiting host confirmation; an ASSIGN
    goes to the recipient the intent names.
    """
    owner = str(document.get("owner_session") or "")
    if caller and owner and owner != caller:
        return (
            f"denied: the campaign ledger's coordinator is {owner}, not this session; "
            "run cto_campaign.py ledger adopt"
        ), None
    try:
        item = _find_item(document, item_id)
    except LedgerError:
        item = None
    candidates = _dispatch_candidates(item, send_id=send_id, kind=kind) if item else []
    if item is None or not candidates:
        return (
            f"denied: no committed {kind} intent for {item_id}"
            + (f" send {send_id}" if send_id else "")
            + "; run cto_campaign.py ledger dispatch"
        ), None
    state = str(item.get("state"))
    if state in LEDGER_TERMINAL or state == "deferred":
        return (
            f"denied: {item_id} is {state}; it no longer authorises work, so no dispatch from it "
            "is delegated"
        ), None
    if not _authorized(item):
        status = (item.get("authorization") or {}).get("status")
        return (
            f"denied: {item_id} authorization is {status}; only approved or not_required "
            "authorises a dispatch"
        ), None
    open_ = [d for d in candidates if not d.get("sent_at_utc") and not d.get("invalidated_at_utc")]
    if not open_:
        used = candidates[0]
        how = "invalidated" if used.get("invalidated_at_utc") else "sent"
        when = used.get("invalidated_at_utc") or used.get("sent_at_utc")
        return (
            f"denied: dispatch {used.get('send')} of {item_id} was already {how} at {when}; "
            f"another {kind} needs its own ledger dispatch (cto_campaign.py ledger dispatch)"
        ), None
    if len(open_) > 1:
        names = ", ".join(str(d.get("send")) for d in open_)
        return (
            f"denied: this {kind} matches {len(open_)} open dispatches of {item_id} ({names}); "
            "name the one it carries out as [send-id]"
        ), None
    dispatch = open_[0]
    if dispatch.get("attempted_at_utc"):
        return (
            f"denied: an earlier {kind} attempt for {item_id} [{dispatch.get('send')}] at "
            f"{dispatch['attempted_at_utc']} has no host confirmation; State idempotency is "
            "not host idempotency, so reconcile it against host evidence first: "
            f"cto_campaign.py ledger reconcile-dispatch --id {item_id} "
            f"--send {dispatch.get('send')} (--sent-to <session> | --not-sent) "
            "--evidence <host evidence>"
        ), None
    if kind == "ASSIGN" and recipient is not None and dispatch.get("to") != recipient:
        return (
            f"denied: dispatch {dispatch.get('send')} of {item_id} is to {dispatch.get('to')}, "
            f"not {recipient or 'an unnamed recipient'}"
        ), None
    return None, dispatch


def _with_offline_attempts(
    document: dict[str, Any], launches: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """``document`` with every launch State does not have yet shown as attempted.

    A launch made offline is spent whatever the ledger at hand says, so no reading of an older
    copy, or of a State record the launch conflicted with, can send it a second time.
    """
    shown = copy.deepcopy(document)
    for launch in launches:
        if launch["status"] in {"pending", "conflict"}:
            dispatch = _launched_dispatch(shown, launch)
            if dispatch is not None and not dispatch.get("attempted_at_utc"):
                _stamp_offline_launch(shown, launch)
    return shown


def _offline_lane_denial(
    workspace: Path, record: Mapping[str, Any], item: Mapping[str, Any], caller: str
) -> str | None:
    """Why the copy does not show this item's lane claim as this session's, or None."""
    bound = item.get("lane")
    lane = str(bound.get("id") or "") if isinstance(bound, dict) else ""
    if not lane:
        return f"{item['id']} is bound to no lane, so the copy shows no lane claim of ours"
    claim = record["claims"].get(lane)
    if not claim or claim.get("session") != caller:
        return f"the copy does not show this session holding the claim on lane {lane}"
    held = cto_state_backend.held_claim(workspace, str(record["campaign"]), lane)
    if held is None or held.get("claim_id") != claim["claim_id"]:
        return f"the claim on lane {lane} is no longer held"
    try:
        expires = datetime.fromisoformat(str(claim["expires_at"]))
        live = expires > datetime.now(UTC)
    except (TypeError, ValueError):
        live = False
    return None if live else f"the claim on lane {lane} has expired ({claim['expires_at']})"


def _offline_launch(
    workspace: Path, *, item_id: str, send_id: str | None, kind: str, caller: str | None
) -> tuple[str | None, dict[str, Any], dict[str, Any]]:
    """OIC-G1: ``(why not, State's ledger copy, the dispatch)`` for one launch while State is down.

    Allowed only for a launch State had already approved and recorded, to this session, in an
    answer under an hour old, whose lane claim is ours and which nothing has attempted since.
    Nothing new is decided here: every condition is read from what State last said.
    """
    if kind != "LAUNCH":
        return f"only a recorded launch can go out offline, not an {kind}", {}, {}
    if not caller:
        return "the launching session is unknown", {}, {}
    campaign = str(load_campaign(workspace)["campaign"])
    record, why = cto_state_backend.load_ledger_copy(workspace, campaign)
    if record is None:
        return why, {}, {}
    launches = _offline_launches(workspace)
    conflict = next((x for x in launches if x["status"] == "conflict"), None)
    if conflict is not None:
        return (
            (
                f"the offline launch of {conflict['item']} [{conflict['send']}] conflicts with "
                f"State ({conflict['detail']}); settle it first with ledger reconcile-dispatch"
            ),
            {},
            {},
        )
    document = _with_offline_attempts(_validate_ledger(record["ledger"]), launches)
    if document.get("owner_session") != caller:
        return "the copy's ledger coordinator is not this session", {}, {}
    denial, dispatch = _dispatch_denial(
        document, item_id=item_id, send_id=send_id, kind=kind, recipient=None, caller=caller
    )
    if denial or dispatch is None:
        return (denial or "no dispatch").removeprefix("denied: "), {}, {}
    item = _find_item(document, item_id)
    status = (item.get("authorization") or {}).get("status")
    if status != "approved":
        return f"the copy shows {item_id} {status}, not approved", {}, {}
    why_not = _offline_lane_denial(workspace, record, item, caller) or _lane_admission_denial(
        workspace, document, item_id
    )
    if why_not:
        return why_not.removeprefix("denied: "), {}, {}
    return None, record, dispatch


def _journal_offline_launch(
    workspace: Path,
    *,
    item_id: str,
    send_id: str | None,
    caller: str,
    notify: Callable[[str], None],
) -> str:
    """Judge and journal one offline launch under one lock, so it can happen only once."""
    with cto_state_backend.offline_journal_lock(workspace):
        why, record, dispatch = _offline_launch(
            workspace, item_id=item_id, send_id=send_id, kind="LAUNCH", caller=caller
        )
        if why:
            raise LedgerError(_offline_denied(why))
        send = str(dispatch["send"])
        cto_state_backend.journal_offline(
            workspace,
            "attempt",
            launch=f"{record['campaign']}/{item_id}/{send}@{time.time_ns()}",
            campaign=record["campaign"],
            item=item_id,
            send=send,
            by=caller,
            intent_at_utc=dispatch["intent_at_utc"],
            at_utc=now_iso(),
            revision=record["revision"],
            state_digest=record["state_digest"],
            copy_digest=record["digest"],
        )
    notify(
        f"OFFLINE LAUNCH {item_id} [{send}]: State is unreachable; this launch relies on State "
        f"ledger revision r{record['revision']} of {record['campaign']}, read "
        f"{int(time.time() - record['saved_at'])}s ago. It is journaled and is written back by "
        "the next command that reaches State."
    )
    return send


def _offline_denied(why: str) -> str:
    return (
        "denied: the campaign ledger's authority is State and State is unavailable; "
        f"no new consequential dispatch (STATE_REQUIRED). No offline launch either: {why}"
    )


def _journal_host_result(
    workspace: Path, *, item_id: str, send_id: str | None, session: str | None, caller: str
) -> bool:
    """The host finished an offline launch State does not have yet: journal its result."""
    if not session or not (workspace / cto_state_backend.OFFLINE_JOURNAL_REL).exists():
        return False
    with cto_state_backend.offline_journal_lock(workspace):
        waiting = [
            x
            for x in _offline_launches(workspace)
            if x["status"] in {"pending", "conflict"}
            and x["session"] is None
            and (x["item"], x["by"]) == (item_id, caller)
            and send_id in (None, x["send"])
        ]
        if len(waiting) != 1:
            return False
        cto_state_backend.journal_offline(
            workspace,
            "result",
            launch=waiting[0]["launch"],
            session=session,
            at_utc=now_iso(),
        )
    return True


def ledger_gate_denial(
    workspace: Path,
    *,
    item_id: str | None,
    send_id: str | None,
    kind: str,
    recipient: str | None = None,
    caller: str | None = None,
) -> str | None:
    """None when a committed, current, unconsumed intent authorises exactly this dispatch;
    otherwise the named denial (C2). ``recipient`` (an ASSIGN's target session) and
    ``caller`` (the initiating coordinator) are checked when given.

    While State cannot be reached, one thing is still allowed: a launch State had already
    approved and recorded (``_offline_launch``)."""

    def broken(status: str) -> str:
        advice = _ledger_repair_advice(ledger_repair_command(workspace, status))
        return f"denied: campaign ledger {status}; {advice}"

    try:
        authority = ledger_authority(workspace)
    except LedgerError:
        return broken("unreadable")
    document: dict[str, Any] | None = None
    if authority == "state":
        try:
            document = load_ledger(workspace)
        except LedgerError as exc:
            text = str(exc)
            if _state_unreachable(exc):
                if not item_id:
                    return _offline_denied("the launch names no ledger item")
                try:
                    why, _copy, _found = _offline_launch(
                        workspace, item_id=item_id, send_id=send_id, kind=kind, caller=caller
                    )
                except CampaignError as unreadable:
                    why = str(unreadable)
                return _offline_denied(why) if why else None
            if text.startswith("STATE_REQUIRED"):
                return (
                    "denied: the campaign ledger's authority is State and State is unavailable; "
                    "no new consequential dispatch (STATE_REQUIRED)"
                )
            if text.startswith("LEDGER_MISSING"):
                return "denied: no committed ledger dispatch; run cto_campaign.py ledger add"
            return broken("unreadable")
    else:
        path = ledger_path(workspace)
        if not path.is_file():
            if ledger_ref_path(workspace).is_file():
                return broken("missing")
            return "denied: no committed ledger dispatch; run cto_campaign.py ledger add"
        try:
            if not _ledger_working_matches_head(workspace):
                return broken("unreadable")
            document = load_ledger(workspace)
        except LedgerError:
            return broken("unreadable")
    if not item_id:
        return "denied: CTO ASSIGN or launch names no ledger item; run cto_campaign.py ledger add"
    if kind == "ASSIGN" and not send_id:
        return "denied: CTO ASSIGN names no send id with a committed dispatch intent"
    if kind == "LAUNCH":
        try:
            document = _with_offline_attempts(document, _offline_launches(workspace))
        except LedgerError as exc:
            return str(exc)
    denial, _dispatch = _dispatch_denial(
        document, item_id=item_id, send_id=send_id, kind=kind, recipient=recipient, caller=caller
    )
    return denial or _lane_admission_denial(workspace, document, item_id)


def ledger_record_attempt(
    workspace: Path,
    *,
    item_id: str,
    send_id: str | None,
    kind: str,
    caller: str,
    notify: Callable[[str], None] = _offline_report,
) -> str:
    """Record, before the host call, that this dispatch is being attempted (C2).

    Re-judged on a fresh read inside the ledger's own conditional write, so a concurrent
    attempt loses with a denial instead of both proceeding. Returns the dispatch's send id.
    Until the host result confirms it (``ledger_confirm_attempt``) or the coordinator
    reconciles it against host evidence (``ledger_reconcile_dispatch``), every retry is
    refused: an interrupted dispatch never executes twice.

    While State cannot be reached, a launch it had already recorded is journaled locally
    instead, and ``notify`` is told it was offline and which State revision it relied on.
    """
    chosen: dict[str, str] = {}

    def mutate(document: dict[str, Any]) -> str:
        launches = _offline_launches(workspace) if kind == "LAUNCH" else []
        shown = _with_offline_attempts(document, launches)
        denial, judged = _dispatch_denial(
            shown,
            item_id=item_id,
            send_id=send_id,
            kind=kind,
            recipient=None,
            caller=caller,
        )
        if denial or judged is None:
            raise LedgerError(denial or "denied")
        item = _find_item(document, item_id)
        dispatch = item["dispatches"][_find_item(shown, item_id)["dispatches"].index(judged)]
        dispatch["attempted_at_utc"] = now_iso()
        dispatch["attempts"] = int(dispatch.get("attempts") or 0) + 1
        _append_history(item, "attempt", send=dispatch.get("send"), kind=kind)
        chosen["send"] = str(dispatch.get("send"))
        return item_id

    try:
        _mutate_ledger(workspace, caller, mutate)
    except LedgerError as exc:
        if kind != "LAUNCH" or not _state_unreachable(exc):
            raise
        return _journal_offline_launch(
            workspace, item_id=item_id, send_id=send_id, caller=caller, notify=notify
        )
    return chosen["send"]


def ledger_confirm_attempt(
    workspace: Path,
    *,
    item_id: str,
    send_id: str | None,
    kind: str,
    session: str | None,
    caller: str,
) -> bool:
    """The host reported the attempted dispatch done: stamp it sent (consumed). Never raises
    for a dispatch that is not awaiting confirmation; returns whether it stamped one.

    The result of an offline launch is journaled first, so it survives State still being down;
    reaching State then writes the attempt and the result back together."""
    stamped: list[bool] = []
    journaled = kind == "LAUNCH" and _journal_host_result(
        workspace, item_id=item_id, send_id=send_id, session=session, caller=caller
    )

    def mutate(document: dict[str, Any]) -> str | bool:
        try:
            item = _find_item(document, item_id)
        except LedgerError:
            return False
        for dispatch in _dispatch_candidates(item, send_id=send_id, kind=kind):
            if dispatch.get("attempted_at_utc") and not dispatch.get("sent_at_utc"):
                dispatch["sent_at_utc"] = now_iso()
                if session:
                    dispatch["to"] = session
                    item["owner"] = session
                _append_history(item, "sent", send=dispatch.get("send"), by="host")
                stamped.append(True)
                return item_id
        return False

    try:
        _mutate_ledger(workspace, caller, mutate)
    except LedgerError as exc:
        if not (journaled and _state_unreachable(exc)):
            raise
    return journaled or bool(stamped)


#: Kinds a CTO sends to a session already at work. They hand out no dispatch, so no intent is
#: owed and nothing is refused; the ledger records that they were sent.
LEDGER_MESSAGE_KINDS = ("DIRECTIVE", "REMEDIATE")
_LEDGER_MESSAGE = re.compile(rf"^\s*CTO ({'|'.join(LEDGER_MESSAGE_KINDS)})\b", re.MULTILINE)


def ledger_message_kind(text: str) -> str | None:
    """DIRECTIVE or REMEDIATE when a line of ``text`` opens as one, else None."""
    found = _LEDGER_MESSAGE.search(text or "")
    return found.group(1) if found else None


def ledger_record_message(workspace: Path, *, text: str, to: str, caller: str) -> str:
    """Record a DIRECTIVE or REMEDIATE the host has sent; returns where it was recorded.

    It is a history event on the ledger item the message names, or on the ledger itself when it
    names none this ledger holds. It opens no item, changes no state and asks nothing more of
    the CTO. (A ``dispatches`` entry cannot carry it: the State ledger schema admits only ASSIGN
    and LAUNCH there.)
    """
    kind = ledger_message_kind(text)
    if kind is None:
        raise LedgerError("LEDGER_NOT_A_MESSAGE")
    named = _LEDGER_ITEM_RE.findall(text)
    tokens = _LEDGER_SEND_TOKEN.findall(text)
    first = next((line.strip() for line in text.splitlines() if ledger_message_kind(line)), "")
    event: dict[str, Any] = {
        "kind": kind,
        "to": to,
        "send": tokens[0] if tokens else None,
        "summary": first[:200],
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    campaign = load_campaign(workspace)
    # A first message may start the ledger, but never over one that was lost or not yet imported.
    fresh = not (
        ledger_ref_path(workspace).is_file()
        or campaign.get("adopted_from")
        or campaign.get("carried_from")
    )
    recorded: list[str] = []

    def mutate(document: dict[str, Any]) -> str | None:
        held = {str(item.get("id")): item for item in document["items"]}
        item = next((held[item_id] for item_id in named if item_id in held), None)
        _append_history(item if item is not None else document, "message", **event)
        recorded.append(str(item["id"]) if item is not None else "ledger")
        return str(item["id"]) if item is not None else None

    _mutate_ledger(workspace, caller, mutate, create=fresh)
    return recorded[-1]


def ledger_reconcile_dispatch(
    workspace: Path,
    *,
    item_id: str,
    send_id: str,
    evidence: str,
    sent_to: str | None = None,
    not_sent: bool = False,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Settle an attempt the host never confirmed, from host evidence (C2).

    ``--sent-to <session>``: the host shows it happened (for example a list_sessions child,
    or the receiver's acknowledgement), so it is stamped sent and consumed. ``--not-sent``: the
    host shows nothing happened, so the attempt is cleared and a retry is allowed.

    This also settles an offline launch that conflicted with State: the evidence is applied to
    the ledger State holds now, and offline launches are possible again.
    """
    sid = require_ledger_caller(workspace, session_id)
    if not evidence.strip():
        raise LedgerError("LEDGER_RECONCILE_NEEDS_EVIDENCE")
    if bool(sent_to) == bool(not_sent):
        raise LedgerError("LEDGER_RECONCILE_NEEDS_ONE_OUTCOME (--sent-to or --not-sent)")
    result: dict[str, Any] = {}
    conflicts: list[dict[str, Any]] = []

    def mutate(document: dict[str, Any]) -> str | bool:
        # Read here, after the ledger read has written back (or refused) what was pending.
        conflicts[:] = [
            x
            for x in _offline_launches(workspace)
            if x["status"] == "conflict" and (x["item"], x["send"]) == (item_id, send_id)
        ]
        if conflicts:
            current = _launched_dispatch(document, conflicts[0])
            if current is None or current.get("sent_at_utc"):
                # State withdrew or consumed the dispatch meanwhile; its record stands.
                result.update(current or {"send": send_id, "to": sent_to})
                return False
            if not current.get("attempted_at_utc"):
                _stamp_offline_launch(document, {**conflicts[0], "session": None})
        item = _find_item(document, item_id)
        for dispatch in item.get("dispatches") or []:
            if dispatch.get("send") != send_id:
                continue
            if not dispatch.get("attempted_at_utc") or dispatch.get("sent_at_utc"):
                raise LedgerError("LEDGER_NO_UNCONFIRMED_ATTEMPT")
            if sent_to:
                dispatch["sent_at_utc"] = now_iso()
                dispatch["to"] = sent_to
                item["owner"] = sent_to
                _append_history(item, "sent", send=send_id, evidence=evidence.strip())
            else:
                dispatch["attempted_at_utc"] = None
                _append_history(item, "attempt-cleared", send=send_id, evidence=evidence.strip())
            result.update(dispatch)
            return item_id
        raise LedgerError("LEDGER_NO_INTENT")

    _mutate_ledger(workspace, sid, mutate)
    for launch in conflicts:
        cto_state_backend.journal_offline(
            workspace,
            "resolved",
            launch=launch["launch"],
            at_utc=now_iso(),
            detail=evidence.strip(),
        )
    return result


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps({**payload, "grants_permission": False}, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cto_campaign.py", description=(__doc__ or "").split("\n", 1)[0]
    )
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="create campaign.json")
    p_init.add_argument("--campaign", required=True)
    p_init.add_argument("--cto-session", required=True)
    p_init.add_argument("--repo", action="append", required=True, help="owner/name (repeatable)")
    p_init.add_argument(
        "--home-repo",
        dest="home_repo",
        help="which --repo keeps the campaign's decisions, pool and HOLD (default: the first)",
    )
    p_init.add_argument("--train", default=None, help="path to train.json (l9.cto-train/v1)")
    p_init.add_argument("--cadence-min", type=int, default=DEFAULT_CADENCE_MIN)
    p_init.add_argument(
        "--decision-prefix",
        dest="decision_prefix",
        help="every decision id this campaign asks starts with it (item 11)",
    )
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument(
        "--carry-from",
        type=Path,
        dest="carry_from",
        help="re-init under this new --campaign id from an exported state folder (FP-2; "
        "never adopts another account's claim)",
    )
    p_init.add_argument("--json", action="store_true")

    p_bar = sub.add_parser("merge-bar", help="record the merge bar and the ruling that set it")
    p_bar.add_argument("--text", required=True)
    p_bar.add_argument("--decision", required=True, dest="decision_id")
    p_bar.add_argument("--repo", help="owner/name; omit for the campaign default")
    p_bar.add_argument("--json", action="store_true")
    p_bind = sub.add_parser(
        "checkin-bind", help="record the recurring check-in that wakes this CTO"
    )
    p_bind.add_argument("--kind", required=True, choices=("create_trigger", "send_later"))
    p_bind.add_argument("--id", required=True, dest="trigger_id")
    p_bind.add_argument("--schedule")
    p_bind.add_argument("--json", action="store_true")

    p_repo = sub.add_parser("repo", help="the repositories this campaign writes to")
    repo_sub = p_repo.add_subparsers(dest="repo_command", required=True)
    for name, text in (
        ("remove", "take one repository off the campaign; nothing is written to it, now or later"),
        ("add", "put one repository on the campaign, a removed one included"),
        ("home", "name the listed repository that keeps the decisions, the pool and the HOLD"),
    ):
        p_change = repo_sub.add_parser(name, help=text)
        p_change.add_argument("--repo", required=True, help="owner/name")
        p_change.add_argument("--reason", required=True)
        p_change.add_argument("--json", action="store_true")

    p_pool = sub.add_parser("pool", help="agent pool")
    pool_sub = p_pool.add_subparsers(dest="pool_command", required=True)
    p_pset = pool_sub.add_parser("set", help="upsert one pool agent")
    p_pset.add_argument("--agent", required=True)
    p_pset.add_argument("--session")
    p_pset.add_argument("--lane")
    p_pset.add_argument("--state", choices=POOL_STATES)
    p_pset.add_argument(
        "--pr", action="append", dest="prs", help="PR number, or owner/name#n (repeatable)"
    )
    p_pset.add_argument("--repo")
    p_pset.add_argument(
        "--decision", action="append", dest="decisions", help="ledger decision id (repeatable)"
    )
    p_pset.add_argument(
        "--spec",
        help="the lane's pack spec (path in this checkout); must be committed and pushed (G27)",
    )
    p_pset.add_argument(
        "--parked-on",
        type=int,
        dest="parked_on",
        help="state parked-on <pr>: the PR waits only on merge; the agent is ASSIGN-eligible (B9)",
    )
    p_pset.add_argument(
        "--brief-sha256",
        dest="brief_sha256",
        help=(
            "record the planned assignment at launch: the brief's sha256; the lane may then be "
            "assigned with its spec unpublished until --spec binds it (#1446, CL8)"
        ),
    )
    p_pset.add_argument(
        "--reconcile-brief",
        dest="reconcile_brief",
        help="why the bound published spec stands for the launch brief it diverges from",
    )
    p_pset.add_argument(
        "--introduces-invariant",
        dest="introduces_invariant",
        help="the repo-wide invariant this lane introduces (item 13); empty clears it",
    )
    p_pset.add_argument(
        "--queue",
        action="append",
        dest="queue",
        help="a lane this agent takes after its current one, in order (repeatable; FP-2)",
    )
    p_pset.add_argument(
        "--clear-queue", action="store_true", dest="clear_queue", help="drop the queued lanes"
    )
    p_pset.add_argument("--json", action="store_true")
    p_prec = pool_sub.add_parser(
        "reconcile", help="stand-down: match host unpushed work with the child's final line (B9)"
    )
    p_prec.add_argument("--agent", required=True)
    p_prec.add_argument("--final-line", required=True, dest="final_line")
    p_prec.add_argument(
        "--unpushed", action="append", default=[], help="branch the host reports unpushed"
    )
    p_prec.add_argument(
        "--inventory",
        type=Path,
        default=None,
        help="the child's branch_inventory.py JSON report; it gates, the host flag is advisory",
    )
    p_prec.add_argument("--json", action="store_true")
    p_pshow = pool_sub.add_parser("show", help="print the pool")
    p_pshow.add_argument("--json", action="store_true")

    p_lane = sub.add_parser("lane", help="lane state")
    lane_sub = p_lane.add_subparsers(dest="lane_command", required=True)
    p_lset = lane_sub.add_parser("set", help="update one lane")
    p_lset.add_argument("--lane", required=True)
    p_lset.add_argument("--state", choices=POOL_STATES)
    p_lset.add_argument(
        "--pr", action="append", dest="prs", help="replace PR list (n or owner/name#n)"
    )
    p_lset.add_argument("--add-pr", action="append", default=[], dest="add_prs")
    p_lset.add_argument(
        "--decision", action="append", dest="decisions", help="replace the lane's decision ids"
    )
    p_lset.add_argument("--json", action="store_true")

    p_tick = sub.add_parser("tick", help="observe campaign PRs and print only the delta")
    # Same destination as the top-level --workspace; SUPPRESS leaves the top-level
    # value in place unless this spelling is given (lines emitted before the fix).
    p_tick.add_argument("--workspace", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    p_tick.add_argument("--json", action="store_true")
    p_tick.add_argument(
        "--checkin-text", action="store_true", help="print the fixed check-in prompt and exit"
    )
    p_tick.add_argument(
        "--all-open", action="store_true", help="also list open PRs on the base not in the campaign"
    )
    p_tick.add_argument(
        "--audit",
        action="store_true",
        help="print audit_comment_at_head yes|no|unknown for each open PR: a PASS verdict "
        "comment at the exact head is the only valid PASS evidence (B2)",
    )
    p_tick.add_argument(
        "--children",
        type=Path,
        default=None,
        help="saved list_sessions(children: true) response: report failed, disconnected and "
        "idle-with-open-work children to wake (B1)",
    )
    p_tick.add_argument(
        "--usage-reset",
        action="append",
        default=[],
        dest="usage_resets",
        help="SESSION=ISO usage-limit reset time: print the wake time, reset + 2 min (B1)",
    )
    p_tick.add_argument(
        "--events",
        type=Path,
        default=None,
        help="saved list_events dump ({session: response}): sends echoed there are acked (B1)",
    )
    p_tick.add_argument(
        "--auditor",
        action="append",
        default=[],
        dest="auditors",
        help="auditor session id for RELAY-DUE (repeatable); default: --children rows tagged "
        "role:auditor",
    )
    p_tick.add_argument(
        "--lane-matrix",
        type=Path,
        default=None,
        help="LANE_MATRIX.md to report as a lane graph (ready / blocked lanes)",
    )

    p_tick.add_argument(
        "--pec-queue",
        type=Path,
        default=None,
        help="/lcto-pec lane queue (l9.pec-lane-queue/v1): report IDLE_CAPACITY and each "
        "waiting lane's reason (PEC-VELOCITY)",
    )
    p_tick.add_argument(
        "--tree",
        type=Path,
        default=None,
        help="saved list_sessions dump for the whole tree: SESSION census, stand-down "
        "candidates, ledger findings and FINDING-UNACTED",
    )

    p_ledger = sub.add_parser("ledger", help="master CTO campaign ledger (local git, no remote)")
    ledger_sub = p_ledger.add_subparsers(dest="ledger_command", required=True)
    p_ladd = ledger_sub.add_parser("add")
    p_ladd.add_argument("--kind", required=True, choices=LEDGER_KINDS)
    p_ladd.add_argument("--request", required=True)
    p_ladd.add_argument("--quote", required=True, dest="source_quote")
    p_ladd.add_argument("--next-action", default="")
    p_ladd.add_argument("--session-id", default=None)
    p_ladd.add_argument("--json", action="store_true")
    p_lset = ledger_sub.add_parser("set")
    p_lset.add_argument("--id", required=True, dest="item_id")
    p_lset.add_argument("--state", default=None)
    p_lset.add_argument("--authorization", default=None, dest="authorization_status")
    p_lset.add_argument("--evidence", default=None)
    p_lset.add_argument("--reason", default=None)
    p_lset.add_argument("--owner", default=None)
    p_lset.add_argument("--next-action", default=None)
    p_lset.add_argument("--superseded-by", default=None)
    p_lset.add_argument("--session-id", default=None)
    p_lset.add_argument("--json", action="store_true")
    p_ldisp = ledger_sub.add_parser("dispatch")
    p_ldisp.add_argument("--id", required=True, dest="item_id")
    p_ldisp.add_argument("--to", required=True)
    p_ldisp.add_argument("--send", required=True, dest="send_id")
    p_ldisp.add_argument("--kind", required=True, choices=LEDGER_DISPATCH_KINDS)
    p_ldisp.add_argument("--session-id", default=None)
    p_ldisp.add_argument("--json", action="store_true")
    p_lsent = ledger_sub.add_parser("sent")
    p_lsent.add_argument("--id", required=True, dest="item_id")
    p_lsent.add_argument("--send", required=True, dest="send_id")
    p_lsent.add_argument("--session", default=None)
    p_lsent.add_argument("--session-id", default=None)
    p_lsent.add_argument("--json", action="store_true")
    p_lrec = ledger_sub.add_parser("reconcile")
    p_lrec.add_argument("--id", required=True, dest="item_id")
    p_lrec.add_argument("--evidence", required=True)
    p_lrec.add_argument("--session-id", default=None)
    p_lrec.add_argument("--json", action="store_true")
    p_ladopt = ledger_sub.add_parser("adopt")
    p_ladopt.add_argument("--from", required=True, dest="from_session")
    p_ladopt.add_argument("--session-id", default=None)
    p_ladopt.add_argument("--json", action="store_true")
    p_lrecover = ledger_sub.add_parser("recover")
    p_lrecover.add_argument("--session-id", default=None)
    p_lrecover.add_argument("--json", action="store_true")
    p_lpend = ledger_sub.add_parser("pending")
    p_lpend.add_argument("--session-id", default=None)
    p_lpend.add_argument("--json", action="store_true")
    p_lshow = ledger_sub.add_parser("show")
    p_lshow.add_argument("--id", default=None, dest="item_id")
    p_lshow.add_argument("--session-id", default=None)
    p_lshow.add_argument("--json", action="store_true")
    p_lexp = ledger_sub.add_parser("export")
    p_lexp.add_argument("--out", type=Path, required=True)
    p_lexp.add_argument("--session-id", default=None)
    p_lexp.add_argument("--json", action="store_true")
    p_limp = ledger_sub.add_parser("import")
    p_limp.add_argument("--file", type=Path, required=True)
    p_limp.add_argument("--from", required=True, dest="from_session")
    p_limp.add_argument("--session-id", default=None)
    p_limp.add_argument("--json", action="store_true")
    p_lblock = ledger_sub.add_parser("recover-block")
    p_lblock.add_argument("--session-id", default=None)
    p_lmig = ledger_sub.add_parser(
        "migrate",
        help="C1: move this campaign ledger's authority to State (git kept read-only)",
    )
    p_lmig.add_argument("--session-id", default=None)
    p_lmig.add_argument("--json", action="store_true")
    p_lq = ledger_sub.add_parser(
        "qualify",
        help="C5: bind a lane's acceptance criteria to evidence (merged is not done)",
    )
    p_lq.add_argument("--id", required=True, dest="item_id")
    p_lq.add_argument("--lane", required=True)
    p_lq.add_argument(
        "--criterion",
        action="append",
        default=[],
        metavar="CRITERION::EVIDENCE",
        help="one acceptance criterion and the evidence that it is met",
    )
    p_lq.add_argument("--operational", default=None, help="evidence that it runs in operation")
    p_lq.add_argument("--session-id", default=None)
    p_lq.add_argument("--json", action="store_true")
    p_lbl = ledger_sub.add_parser(
        "bind-lane",
        help="C4: bind an item to a lane; its dispatches are admitted only when the lane is ready",
    )
    p_lbl.add_argument("--id", required=True, dest="item_id")
    p_lbl.add_argument("--lane", required=True)
    p_lbl.add_argument("--lane-matrix", required=True, type=Path, dest="lane_matrix")
    p_lbl.add_argument("--session-id", default=None)
    p_lbl.add_argument("--json", action="store_true")
    p_lrd = ledger_sub.add_parser(
        "reconcile-dispatch",
        help="C2: settle an attempted dispatch the host never confirmed, from host evidence",
    )
    p_lrd.add_argument("--id", required=True, dest="item_id")
    p_lrd.add_argument("--send", required=True, dest="send_id")
    p_lrd.add_argument("--evidence", required=True)
    outcome = p_lrd.add_mutually_exclusive_group(required=True)
    outcome.add_argument("--sent-to", default=None, dest="sent_to")
    outcome.add_argument("--not-sent", action="store_true", dest="not_sent")
    p_lrd.add_argument("--session-id", default=None)
    p_lrd.add_argument("--json", action="store_true")

    p_fill = sub.add_parser(
        "pec-fill",
        help="/lcto-pec: launch READY lanes until running PEC containers equal the host cap",
    )
    p_fill.add_argument("--queue", type=Path, required=True, help="l9.pec-lane-queue/v1 file")
    p_fill.add_argument("--exited", default=None, help="lane whose container just exited")
    p_fill.add_argument(
        "--status", default=None, help="that container's receipt status (with --exited)"
    )
    p_fill.add_argument("--dry-run", action="store_true", help="compute READY; launch nothing")
    p_fill.add_argument(
        "--lane-matrix",
        type=Path,
        default=None,
        dest="lane_matrix",
        help="C4: take dependency status from this campaign's lane graph (ADR-0063)",
    )
    p_fill.add_argument("--json", action="store_true")

    p_auditor = sub.add_parser("auditor", help="the campaign's registered auditor sessions")
    auditor_sub = p_auditor.add_subparsers(dest="auditor_command", required=True)
    p_auditor_set = auditor_sub.add_parser("set", help="register the campaign's auditor(s)")
    p_auditor_set.add_argument(
        "--session", action="append", required=True, dest="sessions", help="repeatable"
    )
    p_auditor_set.add_argument("--json", action="store_true")
    auditor_sub.add_parser("show", help="print the registered auditors").add_argument(
        "--json", action="store_true"
    )
    p_auditor_none = auditor_sub.add_parser(
        "none", help="record that no campaign auditor runs (the master audits)"
    )
    p_auditor_none.add_argument("--reason", required=True, help="who audits instead, and why")
    p_auditor_none.add_argument("--json", action="store_true")

    p_ready = sub.add_parser(
        "ready-check",
        help="refuse a ready-to-merge line unless AUDIT PASS is at the live head and every "
        "check is green there, required or not, base-red included (item 2, fix-first)",
    )
    p_ready.add_argument("--repo", required=True)
    p_ready.add_argument("--pr", required=True, type=int)
    p_ready.add_argument(
        "--auditor",
        action="append",
        default=[],
        dest="auditors",
        help="the campaign auditor session; its AUDIT PASS must be at the live head (repeatable)",
    )
    p_ready.add_argument("--json", action="store_true")

    p_send = sub.add_parser("send", help="ledger of ids carried by ANSWER/DIRECTIVE sends (B1)")
    send_sub = p_send.add_subparsers(dest="send_command", required=True)
    p_srec = send_sub.add_parser("record", help="record a send; its id must be echoed back")
    p_srec.add_argument("--id", required=True, dest="send_id")
    p_srec.add_argument("--to", required=True)
    p_srec.add_argument("--kind", required=True, choices=SEND_KINDS)
    p_srec.add_argument(
        "--pr",
        default=None,
        help="the PR this send acts on (<repo>#<n> or <n>); READY needs it (item m)",
    )
    p_srec.add_argument("--json", action="store_true")
    p_sack = send_sub.add_parser("ack", help="mark a send acknowledged by hand")
    p_sack.add_argument("--id", required=True, dest="send_id")
    p_sack.add_argument("--json", action="store_true")

    p_tp = sub.add_parser(
        "transfer-packet",
        help="render (or --check) the TRANSFER-PACKET sent with CTO TRANSFER (B4)",
    )
    tp_mode = p_tp.add_mutually_exclusive_group(required=False)
    tp_mode.add_argument("--to", dest="to_session", help="the receiving CTO session")
    tp_mode.add_argument("--check", type=Path, help="a received packet: exit 1 when incomplete")
    tp_mode.add_argument(
        "--witness",
        type=Path,
        help="FP-2 witness: exit 1 unless this packet's FRONTIER matches the current one",
    )
    p_tp.add_argument(
        "--audit", action="store_true", help="read audit_comment_at_head for each PR (B2)"
    )
    p_tp.add_argument(
        "--state-dir",
        type=Path,
        default=None,
        help="build from an exported state folder (committed campaign.json, decisions.json)",
    )
    p_tp.add_argument("--json", action="store_true")

    p_close = sub.add_parser("close", help="close the campaign when no tracked PR is left unowned")
    p_close.add_argument(
        "--receipt",
        action="append",
        default=[],
        dest="receipts",
        help="campaign_close receipt from cto_integrate.py run, one per repository with a merged "
        "PR (repeatable; default: the closing train's integration_receipt)",
    )
    p_close.add_argument(
        "--owner", action="append", default=[], dest="owners", help="N=session (repeatable)"
    )
    p_close.add_argument("--json", action="store_true")

    p_digest = sub.add_parser("digest", help="CTO-* lines from saved list_events dumps")
    p_digest.add_argument("--events", type=Path, required=True)
    p_digest.add_argument("--since", help="ISO-8601 time with zone; older events are dropped")
    p_digest.add_argument("--session", help="label when the dump is one session's response")
    p_digest.add_argument(
        "--chunks",
        action="store_true",
        help="reassemble CTO-CHUNK transcript chunks (B7); exit 1 unless every payload verifies",
    )
    p_digest.add_argument("--json", action="store_true")

    p_dec = sub.add_parser("decide", help="operator decision ledger")
    dec_sub = p_dec.add_subparsers(dest="decide_command", required=True)
    p_ask = dec_sub.add_parser("ask", help="record a question; prints the text to send")
    p_ask.add_argument(
        "--id",
        required=True,
        dest="decision_id",
        help=(
            f"decision id; {_DECISION_ID_RULE}; under a campaign it must also start "
            "with that campaign's decision_prefix"
        ),
    )
    p_ask.add_argument("--question", required=True)
    p_ask.add_argument("--option", action="append", required=True, dest="options")
    p_ask.add_argument("--recommended")
    p_ask.add_argument("--supersedes")
    # SUPERSEDE-VERIFY: the one AUDIT FAIL this decision may clear (all four, or none).
    p_ask.add_argument("--supersede-repo", help="owner/name of the PR whose FAIL this may clear")
    p_ask.add_argument("--supersede-pr", type=int, help="that PR's number")
    p_ask.add_argument("--supersede-fail-comment", type=int, help="the FAIL verdict comment id")
    p_ask.add_argument("--clearing-option", help="the option key whose answer clears that FAIL")
    p_ask.add_argument("--json", action="store_true")
    p_ans = dec_sub.add_parser("answer", help="record the operator's answer")
    p_ans.add_argument("--id", required=True, dest="decision_id")
    p_ans.add_argument("--answer", required=True)
    p_ans.add_argument("--note")
    p_ans.add_argument("--free", action="store_true", help="accept an answer outside the options")
    p_ans.add_argument("--conditions", help="conditions the answer carries (FP-2)")
    p_ans.add_argument("--precedent", help="the earlier ruling this follows or overrides (FP-2)")
    p_ans.add_argument("--json", action="store_true")
    p_route = dec_sub.add_parser(
        "route", help="reserve a pending decision for another authority (FP-2): open, not answered"
    )
    p_route.add_argument("--id", required=True, dest="decision_id")
    p_route.add_argument("--to", required=True, help="who holds it, e.g. founder")
    p_route.add_argument("--json", action="store_true")
    p_ret = dec_sub.add_parser("retract", help="withdraw a decision, keeping a tombstone (item 11)")
    p_ret.add_argument("--id", required=True, dest="decision_id")
    p_ret.add_argument("--reason", required=True)
    p_ret.add_argument("--json", action="store_true")
    p_sup = dec_sub.add_parser(
        "supersede",
        help="C6: mark a decision superseded by a later one (it stops authorising work)",
    )
    p_sup.add_argument("--id", required=True, dest="decision_id")
    p_sup.add_argument("--by", required=True)
    p_sup.add_argument("--reason", required=True)
    p_sup.add_argument("--json", action="store_true")
    p_pend = dec_sub.add_parser("pending", help="re-print every unanswered question")
    p_pend.add_argument("--json", action="store_true")
    p_brief = dec_sub.add_parser("brief", help="answered decisions as a child-brief block")
    scope = p_brief.add_mutually_exclusive_group()
    scope.add_argument("--ids", help="comma-separated decision ids: exactly those")
    scope.add_argument("--lane", help="the decision ids recorded on that lane")
    p_brief.add_argument(
        "--trailer", action="store_true", help="print only the `Decisions:` PR-intent line"
    )
    p_brief.add_argument("--json", action="store_true")
    p_show = dec_sub.add_parser("show", help="print the whole ledger as JSON")
    p_show.add_argument(
        "--remote", action="store_true", help="compare with the registry mirror (exit 5 on drift)"
    )
    p_show.add_argument("--json", action="store_true")
    p_push = dec_sub.add_parser("push", help="mirror the ledger into the registry record")
    p_push.add_argument("--json", action="store_true")
    p_restore = dec_sub.add_parser("restore", help="rebuild a lost ledger from the registry")
    p_restore.add_argument("--json", action="store_true")

    p_hold = sub.add_parser("hold", help="HOLD the campaign in its registry record")
    p_hold.add_argument("--json", action="store_true")
    p_go = sub.add_parser("release", help="GO: release the HOLD under an answered decision")
    p_go.add_argument("--decision", required=True, dest="decision_id")
    p_go.add_argument("--json", action="store_true")

    p_adopt = sub.add_parser("adopt", help="record a handoff of this campaign to a new CTO")
    p_adopt.add_argument("--from", required=True, dest="from_session")
    p_adopt.add_argument("--cto-session", required=True, help="the adopting (new) CTO session")
    p_adopt.add_argument("--json", action="store_true")

    p_restore = sub.add_parser(
        "state-restore",
        help="rebuild campaign.json and decisions.json from State alone (L9_CTO_STATE_BACKEND on)",
    )
    p_restore.add_argument("--campaign", required=True)
    p_restore.add_argument("--force", action="store_true", help="overwrite a local ledger")
    p_restore.add_argument("--json", action="store_true")

    p_inbox = sub.add_parser(
        "inbox", help="a session's State inbox (L9_CTO_STATE_BACKEND on): read, then ack"
    )
    inbox_sub = p_inbox.add_subparsers(dest="inbox_command", required=True)
    p_iread = inbox_sub.add_parser(
        "read", help="messages since the reader's checkpoint; acknowledges nothing"
    )
    p_iack = inbox_sub.add_parser(
        "ack", help="move the reader's checkpoint to a cursor inbox read returned"
    )
    for p_any in (p_iread, p_iack):
        p_any.add_argument("--session", required=True, help="the session whose inbox it is")
        p_any.add_argument(
            "--consumer",
            help="the reading principal; default the session itself. Another principal reads "
            "only where State authorizes it",
        )
        p_any.add_argument("--json", action="store_true")
    p_iread.add_argument("--limit", type=int, default=200)
    p_iread.add_argument("--all", action="store_true", help="also show older messages held back")
    p_iack.add_argument("--cursor", required=True, help="next_cursor from inbox read")
    p_writers = sub.add_parser(
        "state-writers", help="count the writes in State per caller name (reads only)"
    )
    p_writers.add_argument("--since", required=True, help="ISO time with its zone")
    p_writers.add_argument("--campaign", action="append", default=[], help="repeatable")
    p_writers.add_argument("--json", action="store_true")
    return parser


def _supersede_verifier(workspace: Path) -> Any:
    """SUPERSEDE-VERIFY: a later AUDIT PASS clears a FAIL only when its auditor is registered at
    this governance repository's verified main and its grant is in this CTO's decisions ledger.
    The verifier reads nothing until a supersede is judged."""
    import supersede_verify  # noqa: PLC0415 - sibling module

    return supersede_verify.SupersedeVerifier.for_governance(
        Path(__file__).resolve().parents[2],
        lambda: load_decisions(workspace)["decisions"],
    )


def run(args: argparse.Namespace) -> int:
    """Run one CLI command with this CTO's supersede verifier active for exactly that call."""
    import supersede_verify  # noqa: PLC0415 - sibling module

    workspace = args.workspace.expanduser().resolve()
    token = supersede_verify.ACTIVE.set(_supersede_verifier(workspace))
    try:
        # CTO-STATE-BACKEND: with the switch on, State is the authority. A consequential
        # command needs it before it runs and writes to it after; tick writes inside itself.
        consequential = cto_state_backend.switch_on() and _state_consequential(args)
        if consequential:
            require_state(workspace, str(args.command))
            if args.command == "init":
                refuse_registered(args)
        code = _run(args)
        if consequential and code == 0 and args.command != "tick":
            write_state(workspace, str(args.command), getattr(args, "_recorded_send", None))
        return code
    finally:
        supersede_verify.ACTIVE.reset(token)


def _run_ledger(workspace: Path, args: argparse.Namespace, json_out: bool) -> int:
    cmd = args.ledger_command
    sid = getattr(args, "session_id", None)
    if cmd == "recover-block":
        text = ledger_recovery_block(workspace, sid)
        if text:
            print(text)
        return 0
    if cmd == "add":
        item = ledger_add(
            workspace,
            kind=args.kind,
            request=args.request,
            source_quote=args.source_quote,
            next_action=args.next_action,
            session_id=sid,
        )
        _emit(item) if json_out else print(item["id"])
        return 0
    if cmd == "set":
        item = ledger_set(
            workspace,
            item_id=args.item_id,
            session_id=sid,
            state=args.state,
            authorization_status=args.authorization_status,
            evidence=args.evidence,
            reason=args.reason,
            owner=args.owner,
            next_action=args.next_action,
            superseded_by=args.superseded_by,
        )
        _emit(item) if json_out else print(item["id"], item["state"])
        return 0
    if cmd == "dispatch":
        entry = ledger_dispatch(
            workspace,
            item_id=args.item_id,
            to=args.to,
            send_id=args.send_id,
            kind=args.kind,
            session_id=sid,
        )
        _emit(entry) if json_out else print(entry.get("send") or args.send_id)
        return 0
    if cmd == "sent":
        entry = ledger_sent(
            workspace,
            item_id=args.item_id,
            send_id=args.send_id,
            session=args.session,
            session_id=sid,
        )
        _emit(entry) if json_out else print(entry.get("send") or args.send_id)
        return 0
    if cmd == "reconcile":
        item = ledger_reconcile(
            workspace, item_id=args.item_id, evidence=args.evidence, session_id=sid
        )
        _emit(item) if json_out else print(item["id"])
        return 0
    if cmd == "adopt":
        document = ledger_adopt(workspace, from_session=args.from_session, session_id=sid)
        _emit(document) if json_out else print(document["owner_session"])
        return 0
    if cmd == "recover":
        result = ledger_recover(workspace, session_id=sid)
        _emit(result) if json_out else print(result["head"])
        return 0
    if cmd == "pending":
        items = ledger_pending(workspace, session_id=sid)
        if json_out:
            _emit({"items": items})
        else:
            for item in items:
                print(f"{item['id']} {item['state']} {item['kind']} {item.get('request', '')}")
        return 0
    if cmd == "show":
        payload = ledger_show(workspace, args.item_id, session_id=sid)
        _emit(payload) if json_out else print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    if cmd == "export":
        payload = ledger_export(workspace, args.out, session_id=sid)
        _emit(payload) if json_out else print(args.out)
        return 0
    if cmd == "import":
        document = ledger_import(
            workspace, args.file, from_session=args.from_session, session_id=sid
        )
        _emit(document) if json_out else print(document.get("campaign") or "imported")
        return 0
    if cmd == "migrate":
        result = ledger_migrate(workspace, session_id=sid)
        _emit(result) if json_out else print(result["head"])
        return 0
    if cmd == "qualify":
        pairs = []
        for value in args.criterion:
            criterion, sep, evidence = value.partition("::")
            if not sep:
                raise LedgerError(f"--criterion needs CRITERION::EVIDENCE, got {value!r}")
            pairs.append((criterion, evidence))
        item = ledger_qualify(
            workspace,
            item_id=args.item_id,
            lane=args.lane,
            criteria=pairs,
            operational=args.operational,
            session_id=sid,
        )
        _emit(item) if json_out else print(item["id"], item["qualification"].get("lane"))
        return 0
    if cmd == "bind-lane":
        item = ledger_bind_lane(
            workspace,
            item_id=args.item_id,
            lane=args.lane,
            lane_matrix=args.lane_matrix,
            session_id=sid,
        )
        _emit(item) if json_out else print(item["id"], item["lane"]["id"])
        return 0
    if cmd == "reconcile-dispatch":
        entry = ledger_reconcile_dispatch(
            workspace,
            item_id=args.item_id,
            send_id=args.send_id,
            evidence=args.evidence,
            sent_to=args.sent_to,
            not_sent=args.not_sent,
            session_id=sid,
        )
        _emit(entry) if json_out else print(entry.get("send") or args.send_id)
        return 0
    return 2


def _home_first(repos: Sequence[str], home: str | None) -> list[str]:
    """``init``'s repositories with the one named by ``--home-repo`` first."""
    if home is None:
        return list(repos)
    found = next((r for r in repos if r.casefold() == home.casefold()), None)
    if found is None:
        raise CampaignError(f"--home-repo {home} is not on the list ({', '.join(repos)})")
    return [found, *(r for r in repos if r != found)]


def _run(args: argparse.Namespace) -> int:
    workspace = args.workspace.expanduser().resolve()
    json_out = bool(getattr(args, "json", False))
    if args.command == "init" and args.carry_from is not None:
        document = carry_campaign(
            workspace,
            source=args.carry_from.expanduser().resolve(),
            campaign=args.campaign,
            cto_session=args.cto_session,
            force=args.force,
            home_repo=args.home_repo,
        )
        if json_out:
            _emit({"campaign": document, "path": str(campaign_path(workspace))})
        else:
            carried = document["carried_from"]
            print(
                f"initialized {document['campaign']} carrying {carried['campaign']} "
                f"(from {carried['cto_session']}); no prior claim adopted"
            )
            print(home_line(document))
            print(HOME_RECORD_STEP)
        return 0
    if args.command == "merge-bar":
        bars = set_merge_bar(
            workspace, text=args.text, decision_id=args.decision_id, repo=args.repo
        )
        _emit({"merge_bar": bars}) if json_out else print(json.dumps(bars, sort_keys=True))
        return 0
    if args.command == "checkin-bind":
        trigger = bind_checkin(
            workspace, kind=args.kind, trigger_id=args.trigger_id, schedule=args.schedule
        )
        _emit({"trigger": trigger}) if json_out else print(json.dumps(trigger, sort_keys=True))
        return 0
    if args.command == "repo":
        if args.repo_command == "home":
            result = set_home_repo(workspace, repo=args.repo, reason=args.reason)
            if json_out:
                _emit(result)
                return 0
            print(
                f"home repository of {result['campaign']}: {result['home']} (before: "
                f"{result['former_home']}); decisions and pool are mirrored there"
                + ("; the HOLD is set there too" if result["held"] else "")
            )
            print(f"recorded as {result['decision']}")
            return 0
        if args.repo_command == "add":
            result = add_repo(workspace, repo=args.repo, reason=args.reason)
        else:
            result = remove_repo(workspace, repo=args.repo, reason=args.reason)
        if json_out:
            _emit(result)
            return 0
        if args.repo_command == "add":
            print(f"added {result['added']} to {result['campaign']}")
        else:
            print(f"removed {result['removed']} from {result['campaign']}; nothing written there")
            print(
                f"its registry issue stays as it is: {result['registry_issue_url']}"
                if result["registry_issue_url"]
                else "it has no open registry issue"
            )
        print("campaign repositories: " + ", ".join(result["repos"]))
        print(home_line(result))
        print(f"recorded as {result['decision']}; `decide push` mirrors it to the home repository")
        return 0
    if args.command == "init":
        document = init_campaign(
            workspace,
            campaign=args.campaign,
            cto_session=args.cto_session,
            repos=_home_first(args.repo, args.home_repo),
            train=args.train,
            cadence_min=args.cadence_min,
            force=args.force,
            decision_prefix=args.decision_prefix,
        )
        if json_out:
            _emit({"campaign": document, "path": str(campaign_path(workspace))})
        else:
            print(f"initialized {campaign_path(workspace)}")
            print(home_line(document))
            print(HOME_RECORD_STEP)
        return 0
    if args.command == "pool":
        if args.pool_command == "set":
            entry = pool_set(
                workspace,
                agent=args.agent,
                session=args.session,
                lane=args.lane,
                state=args.state,
                prs=args.prs,
                repo=args.repo,
                decisions=args.decisions,
                spec=args.spec,
                parked_on=args.parked_on,
                introduces_invariant=args.introduces_invariant,
                brief_sha256=args.brief_sha256,
                reconcile_brief=args.reconcile_brief,
                queue=[] if args.clear_queue else args.queue,
            )
            snap = memory_snapshot(workspace, "pool-set")
            if json_out:
                _emit({"pool_entry": entry, "memory_snapshot": snap})
            else:
                print(json.dumps(entry, sort_keys=True))
                _report_snapshot(snap)
            return 0
        if args.pool_command == "reconcile":
            inventory_doc = (
                json.loads(args.inventory.read_text(encoding="utf-8")) if args.inventory else None
            )
            outcome = reconcile_stand_down(
                workspace,
                agent=args.agent,
                final_line=args.final_line,
                unpushed=args.unpushed,
                inventory=inventory_doc,
            )
            if json_out:
                _emit(outcome)
            elif outcome["reconciled"]:
                print(f"{args.agent} stood-down: final line matches the host's unpushed work")
            else:
                print("NOT RECONCILED " + args.agent + ": " + "; ".join(outcome["gaps"]))
            return 0 if outcome["reconciled"] else 1
        document = load_campaign(workspace)
        if json_out:
            _emit({"campaign": document["campaign"], "pool": document["pool"]})
        else:
            print(render_pool(document))
        return 0
    if args.command == "lane":
        entry = lane_set(
            workspace,
            lane=args.lane,
            state=args.state,
            prs=args.prs,
            add_prs=args.add_prs,
            decisions=args.decisions,
        )
        if json_out:
            _emit({"pool_entry": entry})
        else:
            print(json.dumps(entry, sort_keys=True))
        return 0
    if args.command == "tick":
        if args.checkin_text:
            text = checkin_text(workspace)
            if json_out:
                _emit({"checkin_text": text})
            else:
                print(text)
            return 0
        read_verdict, earlier_auditors = verdict_reader()
        result = tick(
            workspace,
            all_open=args.all_open,
            lane_matrix=args.lane_matrix,
            children=_read_json(args.children) if args.children else None,
            usage_resets=args.usage_resets,
            events=_read_json(args.events) if args.events else None,
            audit=args.audit,
            audit_reader=read_verdict,
            earlier_auditors=earlier_auditors,
            auditors=args.auditors,
            pec_queue=args.pec_queue,
            tree=_read_json(args.tree) if args.tree else None,
            runtime_reader=read_runtime_snapshot,
        )
        snap = memory_snapshot(workspace, "tick", observations=result["observations"])
        result["memory_snapshot"] = snap
        # CTO-STATE-BACKEND: every tick names the state backend in use (never silent).
        state_report = state_backend_report(workspace, result["observations"])
        result["state_backend"] = state_report
        if json_out:
            _emit(result)
            return 0
        _report_snapshot(snap)
        print("\n".join(state_report["lines"]), file=sys.stderr)
        # Every tick, so on stderr: stdout stays empty when the campaign has not changed.
        print("\n".join(result["runtime_evidence"]), file=sys.stderr)
        if result["lines"]:
            print("\n".join(result["lines"]))
            print(result["reminder"])
        if result["liveness"]:
            print("\n".join(result["liveness"]))
        if result["awaiting_audit"]:
            print("\n".join(result["awaiting_audit"]))
            print(
                f"CHECK-IN NOT STOPPABLE: {len(result['awaiting_audit'])} campaign head(s) "
                "await audit; relay each to the auditor and keep the 7-minute cadence"
            )
        if result["relay_due"]:
            print("\n".join(result["relay_due"]))
        for key in ("verdict_unacted", "question_unanswered", "ready_head"):
            if result[key]:
                print("\n".join(result[key]))
        if result["audit_lines"]:
            print("\n".join(result["audit_lines"]))
        if result.get("foreign"):
            print("\n".join(result["foreign"]))
        if result.get("lane_lines"):
            print("\n".join(result["lane_lines"]))
        for line in governance_clone_lines():
            # A warning about this tool, not campaign state: stderr, outside the delta.
            print(line, file=sys.stderr)
        return 0
    if args.command == "ledger":
        return _run_ledger(workspace, args, json_out)
    if args.command == "pec-fill":
        if (args.exited is None) != (args.status is None):
            print("cto_campaign: pec-fill --exited and --status go together", file=sys.stderr)
            return 2
        try:
            pec_fill = consumer_registry.provider(FILL_POINT)
        except consumer_registry.ProviderUnavailable as exc:
            print(
                "cto_campaign: pec-fill unavailable, nothing launched: "
                f"optional consumer {FILL_CONSUMER}: {exc}",
                file=sys.stderr,
            )
            return 1
        states = None
        if args.lane_matrix is not None:
            # C4 (ADR-0063): dependency status comes from the lane graph, not the queue.
            try:
                graph = snapshot_lane_graph(
                    workspace,
                    load_campaign(workspace),
                    _read_lane_matrix(args.lane_matrix),
                    ledger_qualifications(workspace),
                )
            except (lane_graph.LaneGraphError, CampaignError) as exc:
                print(f"cto_campaign: pec-fill: lane graph unavailable: {exc}", file=sys.stderr)
                return 1
            states = lane_graph.dependency_states(graph)
        try:
            result = pec_fill.fill(
                args.queue,
                exited=args.exited,
                status=args.status,
                dry_run=args.dry_run,
                dependency_states=states,
            )
        except pec_fill.PecFillError as exc:
            print(f"cto_campaign: pec-fill: {exc}", file=sys.stderr)
            return 1
        if json_out:
            _emit(result)
            return 0
        print(
            f"PEC-FILL running={result['running']} cap={result['cap']} "
            f"ready={len(result['ready'])} launched="
            + (", ".join(item["lane"] for item in result["launched"]) or "none")
        )
        for line in result["idle_lines"] + pec_fill.wait_lines(result):
            print(line)
        return 0
    if args.command == "auditor":
        if args.auditor_command == "none":
            record = set_no_auditor(workspace, reason=args.reason)
            if json_out:
                _emit({"auditors": [], "no_auditor": record})
            else:
                print(f"AUDITORS none: {record['audited_by']} audits ({record['reason']})")
            return 0
        sessions = (
            set_auditors(workspace, args.sessions)
            if args.auditor_command == "set"
            else registered_auditors(workspace)
        )
        if json_out:
            _emit({"auditors": sessions})
        else:
            print("AUDITORS " + (", ".join(sessions) or "none registered"))
        return 0
    if args.command == "ready-check":
        hold_reader = None
        if campaign_path(workspace).exists():
            # M-FR01-003: a CTO HOLD in the registry refuses every ready line of the campaign.
            held_campaign = load_campaign(workspace)

            def hold_reader() -> dict[str, Any]:
                return _claims().campaign_hold(
                    registry_rest(),
                    repos=held_campaign["repos"],
                    campaign=held_campaign["campaign"],
                )

        auditors = args.auditors or (
            registered_auditors(workspace) if campaign_path(workspace).exists() else []
        )
        token = READY_GATE.set({"auditors": list(auditors), "hold": hold_reader})
        try:
            verdict = ready_check(args.repo, args.pr)
        finally:
            READY_GATE.reset(token)
        if campaign_path(workspace).exists():
            # #1446, CL8: a lane assigned on a brief is ready only with its published spec
            # bound and agreeing with that brief (or the divergence reconciled).
            lane_findings = lane_ready_findings(load_campaign(workspace), args.repo, args.pr)
            if lane_findings:
                verdict = {
                    **verdict,
                    "ready": False,
                    "findings": [*verdict["findings"], *lane_findings],
                }
        if json_out:
            _emit(verdict)
        elif verdict["ready"]:
            binds = verdict.get("pending_bindings") or []
            print(
                f"READY {args.repo}#{args.pr}@{verdict['head']}: audit PASS and required CI green"
                f"; audit_evidence: {verdict.get('audit_evidence', 'unknown')}"
                + (f"; pending_bindings: {', '.join(binds)}" if binds else "")
            )
        else:
            print(
                f"NOT READY {args.repo}#{args.pr}@{verdict.get('head')}: "
                + "; ".join(verdict["findings"])
            )
        return 0 if verdict["ready"] else 3
    if args.command == "send":
        if args.send_command == "record":
            entry = record_send(
                workspace, send_id=args.send_id, to=args.to, kind=args.kind, pr=args.pr
            )
            args._recorded_send = entry  # delivered to the receiver's State inbox by run()
            snap = memory_snapshot(workspace, "send-record")
            if json_out:
                _emit({**entry, "memory_snapshot": snap})
            else:
                print(
                    f"recorded {entry['kind']} {entry['id']} to {entry['to']}; the receiver "
                    f"echoes {entry['id']} in its next CTO-* line"
                )
                _report_snapshot(snap)
            return 0
        found = ack_send(workspace, args.send_id, how="acknowledged by hand")
        # A launch is in the ledger only, so it can be acknowledged there alone.
        found = ledger_stamp_acks(workspace, [args.send_id]) or found
        if json_out:
            _emit({"id": args.send_id, "acked": found})
        elif not found:
            print(f"cto_campaign: no unacknowledged send {args.send_id}", file=sys.stderr)
        return 0 if found else 1
    if args.command == "transfer-packet":
        if args.check is not None:
            try:
                received = args.check.read_text(encoding="utf-8")
            except OSError as exc:
                raise CampaignError(f"cannot read packet {args.check}: {exc}") from exc
            # FP-2: a packet is refused for its content, not only for missing headers.
            gaps = packet_content_gaps(received)
            if json_out:
                _emit({"complete": not gaps, "gaps": gaps})
            else:
                print("TRANSFER-PACKET complete" if not gaps else "INCOMPLETE: " + "; ".join(gaps))
            return 0 if not gaps else 1
        state_override = args.state_dir.expanduser().resolve() if args.state_dir else None
        if args.witness is not None:
            try:
                received = args.witness.read_text(encoding="utf-8")
            except OSError as exc:
                raise CampaignError(f"cannot read packet {args.witness}: {exc}") from exc
            current = transfer_packet(
                workspace, to_session="witness", state_dir_override=state_override
            )
            gaps = witness_frontier(received, current)
            if json_out:
                _emit(
                    {
                        "pass": not gaps,
                        "gaps": gaps,
                        "frontier": packet_section(current, "FRONTIER"),
                    }
                )
            else:
                print(
                    "WITNESS PASS: frontier matches"
                    if not gaps
                    else "WITNESS FAIL: " + "; ".join(gaps)
                )
            return 0 if not gaps else 1
        packet = transfer_packet(
            workspace,
            to_session=args.to_session or "(unaddressed)",
            audit_checker=audit_at_head if args.audit else None,
            state_dir_override=state_override,
        )
        if json_out:
            _emit({"packet": packet, "sha256": hashlib.sha256(packet.encode()).hexdigest()})
        else:
            print(packet)
        return 0
    if args.command == "close":
        outcome = close_campaign(workspace, owners=args.owners, receipts=args.receipts)
        if json_out:
            _emit(outcome)
        elif outcome["status"] == "closed":
            print(f"closed campaign {outcome['campaign']}")
        if outcome["status"] == "closed":
            return 0
        why = []
        if outcome["unreadable"]:
            why.append("unreadable PR(s): " + "; ".join(outcome["unreadable"]))
        if outcome["ledger_unknown"]:
            why.append(outcome["ledger_unknown"])
        if outcome["open_unowned"]:
            why.append(
                "open PR(s) with no owner: "
                + ", ".join(outcome["open_unowned"])
                + " (pass --owner N=session for each)"
            )
        if outcome["ledger_open"]:
            why.append("campaign ledger item(s) still open: " + ", ".join(outcome["ledger_open"]))
        if outcome["unproven"]:
            why.append("no combined proof: " + "; ".join(outcome["unproven"]))
        for line in why:
            print(f"cto_campaign: close {outcome['status']}; {line}", file=sys.stderr)
        return 3 if outcome["status"] == "undetermined" else 1
    if args.command == "digest":
        try:
            dump = json.loads(args.events.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CampaignError(f"cannot read events dump {args.events}: {exc}") from exc
        if args.chunks:
            rebuilt = reassemble_chunks(dump)
            if json_out:
                _emit({"chunks": rebuilt})
            else:
                for cid, item in rebuilt.items():
                    if item["complete"]:
                        print(
                            f"CHUNKS {cid} complete {item['total']} part(s) sha256={item['sha256']}"
                        )
                        print(item["payload"])
                    else:
                        gaps = [f"missing {item['missing']}"] if item["missing"] else []
                        print(f"CHUNKS {cid} INCOMPLETE: " + "; ".join(gaps + item["problems"]))
            return 0 if rebuilt and all(i["complete"] for i in rebuilt.values()) else 1
        lines = digest_dump(dump, since=args.since, session=args.session)
        if json_out:
            _emit({"lines": lines})
        elif lines:
            print("\n".join(lines))
        return 0
    if args.command == "decide":
        command = args.decide_command
        if command == "ask":
            decision = decide_ask(
                workspace,
                decision_id=args.decision_id,
                question=args.question,
                options=args.options,
                recommended=args.recommended,
                supersedes=args.supersedes,
                mirror_check=(
                    mirror_id_check(workspace) if campaign_path(workspace).exists() else None
                ),
                supersede_target=_supersede_target(args),
            )
            text = render_question(decision)
            if json_out:
                _emit({"decision": decision, "text": text})
            else:
                print(text)
            _mirror_after_write(workspace)
            return 0
        if command == "answer":
            decision = decide_answer(
                workspace,
                decision_id=args.decision_id,
                answer=args.answer,
                note=args.note,
                free=args.free,
                conditions=args.conditions,
                precedent=args.precedent,
            )
            snap = memory_snapshot(workspace, "decide-answer")
            if json_out:
                _emit({"decision": decision, "memory_snapshot": snap})
            else:
                print(f"{decision['id']} answered: {_answer_text(decision)}")
                _report_snapshot(snap)
            _mirror_after_write(workspace)
            return 0
        if command == "route":
            decision = decide_route(workspace, decision_id=args.decision_id, to=args.to)
            if json_out:
                _emit({"decision": decision})
            else:
                print(f"{decision['id']} routed to {decision['routed_to']} (open, not answered)")
            _mirror_after_write(workspace)
            return 0
        if command == "supersede":
            decision = decide_supersede(
                workspace, decision_id=args.decision_id, by=args.by, reason=args.reason
            )
            if json_out:
                _emit({"decision": decision})
            else:
                print(f"{decision['id']} superseded by {decision['superseded_by']}")
            _mirror_after_write(workspace)
            return 0
        if command == "retract":
            decision = decide_retract(workspace, decision_id=args.decision_id, reason=args.reason)
            if json_out:
                _emit({"decision": decision})
            else:
                print(
                    f"{decision['id']} retracted (tombstone kept): {decision['retracted_reason']}"
                )
            _mirror_after_write(workspace)
            return 0
        if command == "pending":
            open_items = pending(workspace)
            if json_out:
                _emit({"pending": open_items, "text": [render_question(d) for d in open_items]})
            elif open_items:
                print("\n\n".join(render_question(d) for d in open_items))
            return 0
        if command == "brief":
            ids: list[str] | None = None
            if args.ids:
                ids = [args.ids]
            elif args.lane:
                ids = list(lane_entry(load_campaign(workspace), args.lane).get("decisions") or [])
                if not ids:
                    raise CampaignError(f"lane {args.lane!r} records no decision ids")
            if args.trailer:
                if ids is None:
                    raise CampaignError("--trailer needs --ids or --lane")
                brief_block(workspace, ids)  # refuses an unknown or unanswered id
                print("Decisions: " + ", ".join(_decision_ids(ids)))
                return 0
            block = brief_block(workspace, ids)
            if json_out:
                _emit({"brief": block})
            else:
                print(block)
            return 0
        if command == "push":
            repos = push_ledger(workspace)
            if json_out:
                _emit({"pushed": repos})
            else:
                print("ledger mirrored to " + ", ".join(repos))
            return 0
        if command == "restore":
            document = restore_ledger(workspace)
            if json_out:
                _emit({"restored": document})
            else:
                print(f"restored {len(document['decisions'])} decision(s) from the registry")
            return 0
        if args.remote:
            lines, records = ledger_mismatch(workspace)
            if json_out:
                _emit({"mismatch": lines, "records": records})
            else:
                print("\n".join(lines) if lines else "local ledger matches the registry mirror")
            return 5 if lines else 0
        _emit(load_decisions(workspace))
        return 0
    if args.command == "state-restore":
        restored = restore_from_state(workspace, args.campaign, force=args.force)
        if json_out:
            _emit(restored)
        else:
            print(
                f"restored campaign {restored['campaign']} and {restored['decisions']} "
                "decision(s) from State"
            )
        return 0
    if args.command == "inbox":
        if args.inbox_command == "read":
            page = read_inbox(args.session, args.consumer, limit=args.limit, show_all=args.all)
            if json_out:
                _emit(page)
                return 0
            for message in page["messages"]:
                pr = f" pr={message['pr']}" if message.get("pr") else ""
                print(
                    f"{message['kind']} {message['id']} from {message['from']} "
                    f"campaign={message['campaign']}{pr} sent_at={message['sent_at']}"
                )
            for note in inbox_notes(page, args.consumer):
                print(note)
            print(
                f"INBOX {page['session']} consumer={page['consumer']} "
                f"messages={len(page['messages'])} coverage={page['coverage']} "
                f"next_cursor={page['next_cursor'] or '-'}",
                file=sys.stderr,
            )
            return 0
        acked = ack_inbox(args.session, args.cursor, args.consumer)
        if json_out:
            _emit(acked)
        else:
            print(f"acknowledged {acked['session']} to {acked['cursor']} ({acked['status']})")
        return 0
    if args.command == "state-writers":
        import session_succession  # noqa: PLC0415 - sibling module

        since = _parse_time(args.since)
        if since is None:
            raise CampaignError(f"--since {args.since!r} is not an ISO time with its zone")
        if since > datetime.now(tz=UTC):
            raise CampaignError(f"--since {args.since} is in the future")
        choice = cto_state_backend.resolve_backend(port_factory=STATE_PORT_FACTORY)
        if choice.store is None:
            raise CampaignError(f"state-writers needs the State backend: {choice.line}")
        count = session_succession.count_writers(
            choice.store, since, list(dict.fromkeys(args.campaign))
        )
        _emit(count) if json_out else print("\n".join(session_succession.writer_lines(count)))
        return 0
    if args.command == "adopt":
        document = adopt_campaign(
            workspace, from_session=args.from_session, cto_session=args.cto_session
        )
        if json_out:
            _emit({"campaign": document})
        else:
            print(
                f"campaign {document['campaign']} adopted by {document['cto_session']} "
                f"from {document['adopted_from']}; move each claim with "
                "`cto_claims.py adopt --repo <r> --campaign "
                f"{document['campaign']} --cto-session {document['cto_session']} "
                f"--from {document['adopted_from']}`"
            )
        return 0
    if args.command in ("hold", "release"):
        held = args.command == "hold"
        repos = set_campaign_hold(
            workspace, held=held, decision_id=None if held else args.decision_id
        )
        if json_out:
            _emit({"held": held, "repos": repos})
        else:
            what = "HOLD" if held else f"GO under {args.decision_id}"
            print(f"{what} recorded on " + ", ".join(repos))
        return 0
    return 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except MirrorError as exc:
        print(f"cto_campaign: {exc}", file=sys.stderr)
        return 4
    except (CampaignError, lane_graph.LaneGraphError) as exc:
        print(f"cto_campaign: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

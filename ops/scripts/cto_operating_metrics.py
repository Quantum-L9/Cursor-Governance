#!/usr/bin/env python3
"""Founder-load operating metrics from a CTO campaign's own ledgers (FP-5, MC-A332).

Read-only. Input is one campaign state directory holding the files cto_campaign.py
writes (``.l9/cto-mode/`` or a committed snapshot of it):

  decisions.json   l9.cto-decisions/v1   (required)
  sends.json       l9.cto-sends/v1       (optional; absent means UNKNOWN, never zero)
  campaign.json    l9.cto-campaign/v1    (optional)

Metrics (``l9.cto-operating-metrics/v1``):

- founder_interventions: decisions the Founder answered (``state == answered``),
  plus superseded and pending counts.
- repeated_authorization_requests: decisions that re-ask an earlier one, by an
  explicit ``supersedes`` link or by the same normalized question text.
- manual_relays: decisions whose ``note`` or ``question`` records a relay
  (the ledger has no structured relay field, so this is a text rule and says so).
- session_recovery_burden: TRANSFER sends plus an ``adopted_from`` campaign
  adoption. UNKNOWN when sends.json is absent.
- operational_capabilities_activated: no ledger field records it; always UNKNOWN.

Each answered decision is classified against MODE.yaml
``decision_classification_contract``, first rule that fires:

1. ``avoidable`` when it re-asks an earlier decision;
2. ``authority_reserved`` when its question or note names a reserved subject
   (merge, deploy, admission, secrets, scope or authority grants, publication,
   breakglass, Docker or infrastructure files);
3. ``owner_judgment`` when the answer differs from the recommendation (the owner
   chose something the CTO did not propose, so the question was not redundant);
4. otherwise ``avoidable``: the owner confirmed the recommendation on a subject
   no reservation names, an evidence- or policy-determined choice the CTO could
   have resolved itself.

The classification is a keyword rule, reported as ``inferred`` with the rule that fired.

Usage: cto_operating_metrics.py --campaign-dir DIR [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "l9.cto-operating-metrics/v1"

#: Subjects MODE.yaml reserves to the operator (authority_reserved; operator-reserved
#: secrets, admin settings, C1 and deploys; merge, admission and breakglass under L-1).
RESERVED = re.compile(
    r"\b(merge|merges|deploy\w*|production|admission|admit\w*|secret\w*|token|breakglass|"
    r"authori[sz]\w*|grant\w*|scope|relaunch|publish\w*|push|release|settings|ruleset|"
    r"docker\w*|compose|infra\w*)\b",
    re.IGNORECASE,
)
RELAY = re.compile(r"\brelay\w*\b", re.IGNORECASE)


class MetricsError(Exception):
    """A required ledger is missing or malformed."""


def _load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MetricsError(f"{path.name}: {exc}") from exc


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())


def classify(decision: dict[str, Any], repeated: bool) -> dict[str, str]:
    text = f"{decision.get('question') or ''} {decision.get('note') or ''}"
    if repeated:
        return {"class": "avoidable", "rule": "re_asks_an_earlier_decision", "basis": "inferred"}
    match = RESERVED.search(text)
    if match:
        return {
            "class": "authority_reserved",
            "rule": f"names_reserved_subject:{match.group(0).lower()}",
            "basis": "inferred",
        }
    answer, recommended = decision.get("answer"), decision.get("recommended")
    if answer is not None and recommended is not None and answer != recommended:
        return {
            "class": "owner_judgment",
            "rule": "answer_differs_from_recommendation",
            "basis": "inferred",
        }
    return {
        "class": "avoidable",
        "rule": "confirmed_recommendation_unreserved",
        "basis": "inferred",
    }


def compute(campaign_dir: Path) -> dict[str, Any]:
    ledger = _load(campaign_dir / "decisions.json")
    decisions = ledger.get("decisions") if isinstance(ledger, dict) else None
    if not isinstance(decisions, list):
        raise MetricsError("decisions.json has no decisions list")
    sends_path = campaign_dir / "sends.json"
    sends = None
    if sends_path.is_file():
        document = _load(sends_path)
        sends = document.get("sends") if isinstance(document, dict) else None
        if not isinstance(sends, list):
            raise MetricsError("sends.json has no sends list")
    campaign_path = campaign_dir / "campaign.json"
    campaign = _load(campaign_path) if campaign_path.is_file() else {}

    states: dict[str, int] = {}
    seen_questions: dict[str, str] = {}
    repeats: list[dict[str, str]] = []
    relays: list[str] = []
    classified: list[dict[str, str]] = []
    for d in decisions:
        if not isinstance(d, dict):
            raise MetricsError("a decision is not a mapping")
        state = str(d.get("state"))
        states[state] = states.get(state, 0) + 1
        did = str(d.get("id"))
        key = _norm(str(d.get("question") or ""))
        earlier = seen_questions.get(key) if key else None
        repeated = bool(d.get("supersedes")) or earlier is not None
        if repeated:
            repeats.append(
                {
                    "id": did,
                    "of": str(d.get("supersedes") or earlier),
                    "how": "supersedes" if d.get("supersedes") else "same_question",
                }
            )
        if key and key not in seen_questions:
            seen_questions[key] = did
        if RELAY.search(f"{d.get('question') or ''} {d.get('note') or ''}"):
            relays.append(did)
        if state == "answered":
            classified.append({"id": did, **classify(d, repeated)})

    by_class = {k: 0 for k in ("authority_reserved", "owner_judgment", "avoidable")}
    for c in classified:
        by_class[c["class"]] += 1
    if sends is None:
        recovery: dict[str, Any] = {
            "value": None,
            "status": "UNKNOWN",
            "reason": "sends.json absent",
        }
        send_kinds: dict[str, int] | None = None
    else:
        send_kinds = {}
        for s in sends:
            kind = str(s.get("kind")) if isinstance(s, dict) else "malformed"
            send_kinds[kind] = send_kinds.get(kind, 0) + 1
        transfers = send_kinds.get("TRANSFER", 0)
        adopted = 1 if campaign.get("adopted_from") else 0
        recovery = {
            "value": transfers + adopted,
            "status": "observed",
            "transfers": transfers,
            "adoptions": adopted,
        }
    return {
        "schema": SCHEMA,
        "campaign": campaign.get("campaign"),
        "grants_permission": False,
        "founder_interventions": {
            "answered": states.get("answered", 0),
            "pending": states.get("pending", 0),
            "superseded": states.get("superseded", 0),
            "reserved": by_class["authority_reserved"],
            "owner_judgment": by_class["owner_judgment"],
            "avoidable": by_class["avoidable"],
            "classification": classified,
        },
        "repeated_authorization_requests": {"value": len(repeats), "items": repeats},
        "manual_relays": {"value": len(relays), "ids": relays, "basis": "text_rule_relay"},
        "session_recovery_burden": recovery,
        "operational_capabilities_activated": {
            "value": None,
            "status": "UNKNOWN",
            "reason": "no ledger field records capability activation",
        },
        "sends_by_kind": send_kinds,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--campaign-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = compute(args.campaign_dir)
    except MetricsError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "UNKNOWN", "reason": str(exc)}))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

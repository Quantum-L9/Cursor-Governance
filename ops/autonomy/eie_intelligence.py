"""Read EIE ``l9-ops`` intelligence through Gate and hand it to the reconciler as claims.

L9-DOMAIN-OPERATIONALIZATION-01 increment 3 (2026-12-31): Cursor-Governance
qualifies as the first operational consumer of EIE ``l9-ops`` intelligence,
beside CEG (``planner_ceg.py`` / ``topology_ceg.py``). EIE's ``converge`` is a
registered Gate action answering response.v2: ``fields`` plus per-field
``field_evidence`` (``state``: observed/inferred/conflicting/unknown,
``value``, ``confidence``, ``sources`` with ``source_ref`` lineage,
``derivation`` for inferred fields, ``conflict.candidates`` when disputed).

**Bounded egress.** Everything goes through Gate under this module's own key
(``l9-ops-eie-reader``, via ``cto_state_backend.gate_client_overrides``).
:class:`GateEiePort` admits the ``converge`` action for tenant ``l9-ops``
only and raises :class:`EieActionRefused` on anything else -- the same shape
as ``planner_ceg.GateCegPort``. No direct HTTP, no MCP, no EIE package import.

**Claims, never rungs.** :func:`eie_items` translates one converge answer
into ``strategic_reconcile`` items with ``claim_status="hypothesized"``:
EIE's evidence state is intelligence to check, not proof. A ``conflicting``
field yields a claim naming both candidates and admitting neither; an
``unknown`` field yields no item at all (absence is not a value); an
``inferred`` field names its derivation inputs. Lineage (``source_ref`` per
source) rides in the statement and the locator, so a claim can always be
traced back to the Topology packet edge it rests on.

**No manual transfer.** The reading is produced by :func:`read_repository`
over the port; ``strategic_reconcile.evidence_bundle(..., eie=...)`` consumes
it in-process like the CEG frontier reading. Nothing here writes to EIE, to
CEG, or to Memory: ``authority_effect`` is ``none``.

Outcomes stay apart, classified by exception type via ``planner_ceg.classify``
semantics: ``FORBIDDEN`` (Gate/EIE refused the caller), ``REFUSED`` (EIE
refused the request), ``EIE_UNAVAILABLE`` (no identity, no client, no answer).
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Protocol

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _path in (str(_ROOT), str(_HERE)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import cto_state_backend as backend  # noqa: E402
import planner_ceg  # noqa: E402
import strategic_reconcile  # noqa: E402

from ops.memory.plan_write import semantic_digest  # noqa: E402

READING_SCHEMA = "l9.eie-l9-ops-reading/v1"
TENANT = "l9-ops"
#: The only EIE action this module may send.
ACTIONS = frozenset({"converge"})
CALLER = "l9-ops-eie-reader"
EIE_UNAVAILABLE = "EIE_UNAVAILABLE"
OK = planner_ceg.OK
FAILURE_PACKET = planner_ceg.FAILURE_PACKET

#: The evidence kinds this module emits into a reconcile bundle.
EIE_FIELD = "eie_field_evidence"

#: Field states EIE response.v2 may report (field_evidence entries).
_KNOWN_STATES = frozenset({"observed", "inferred", "conflicting", "unknown"})


class EieActionRefused(RuntimeError):
    """An action or tenant this module may not use. Nothing was sent."""


class EiePort(Protocol):
    """One EIE action for tenant ``l9-ops``: a payload out, the response payload back."""

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]: ...


class GateEiePort:
    """The live port: the Gate SDK, signing as ``l9-ops-eie-reader``, tenant ``l9-ops`` only."""

    def __init__(self, caller: str = CALLER) -> None:
        try:
            from constellation_node_sdk import GateClient  # noqa: PLC0415
            from constellation_node_sdk.gate.config import (  # noqa: PLC0415
                get_gate_client_config_from_env,
            )
        except ImportError as exc:
            raise backend.StateUnavailable(f"Gate SDK not installed ({exc.name})") from exc
        overrides = backend.gate_client_overrides(caller=caller)
        try:
            config = get_gate_client_config_from_env(**overrides)
            self._client = GateClient(config)
        except Exception as exc:  # noqa: BLE001 - a configuration gap means no client
            raise backend.StateUnavailable(
                f"Gate client not configured: {type(exc).__name__}"
            ) from exc
        node = str(config.local_node)
        self._tenant = {
            "actor": node,
            "on_behalf_of": node,
            "originator": node,
            "org_id": TENANT,
        }

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action not in ACTIONS:
            raise EieActionRefused(
                f"EIE_INTELLIGENCE_BOUNDED: {action} is not sent; this reader uses "
                f"{' and '.join(sorted(ACTIONS))} on {TENANT} only"
            )
        packet = asyncio.run(
            self._client.execute(action=action, payload=payload, tenant=self._tenant)
        )
        answer = dict(packet.payload)
        if packet.header.packet_type == FAILURE_PACKET:
            raise planner_ceg.CegFailure(
                str(answer.get("error") or "UNNAMED"), str(answer.get("message", ""))
            )
        return answer


def session_port() -> EiePort:
    """The bounded client for a session that asks. Gate lets this key ``converge`` only."""
    return GateEiePort()


def classify(exc: BaseException) -> tuple[str, str]:
    """``(outcome, detail)`` of a call that raised. Types decide, never prose.

    Mirrors ``planner_ceg.classify``: authority refusals are ``FORBIDDEN``,
    row/request refusals ``REFUSED``, everything else ``EIE_UNAVAILABLE``.
    """
    if isinstance(exc, EieActionRefused):
        return planner_ceg.FORBIDDEN, str(exc)
    if isinstance(exc, planner_ceg.CegFailure):
        if exc.error in planner_ceg.AUTHORITY_ERRORS:
            return planner_ceg.FORBIDDEN, f"{exc.error}: {exc.message}"
        if exc.error in planner_ceg.ROW_ERRORS:
            return planner_ceg.REFUSED, f"{exc.error}: {exc.message}"
        return EIE_UNAVAILABLE, f"{exc.error}: {exc.message}"
    return EIE_UNAVAILABLE, f"{type(exc).__name__}: {exc}"


def read_repository(
    repository_id: str,
    observations: list[dict[str, Any]],
    *,
    open_port: Callable[[], EiePort] = session_port,
) -> dict[str, Any]:
    """Ask EIE to converge one repository from its Topology observations.

    ``observations`` are request-v2.1 observation entries (``field``, ``value``,
    ``source_kind``, ``source_ref``, ``observed_at``, ``confidence``) -- the
    shape the EIE producer emits. The answer is sealed with a digest over the
    request and the evidence, so an edited count is not what EIE answered.
    """
    document: dict[str, Any] = {
        "schema": READING_SCHEMA,
        "tenant": TENANT,
        "repository_id": repository_id,
        "authority_effect": "none",
    }
    payload = {
        "entity": {"repository_id": repository_id},
        "observations": observations,
    }
    try:
        answer = open_port().call("converge", payload)
    except EieActionRefused:
        raise
    except Exception as exc:  # noqa: BLE001 - every failure is classified and reported
        outcome, detail = classify(exc)
        return {**document, "status": outcome, "detail": detail}
    evidence = answer.get("field_evidence") if isinstance(answer, dict) else None
    if not isinstance(evidence, dict) or not evidence:
        return {**document, "status": EIE_UNAVAILABLE, "detail": "no field_evidence in answer"}
    # Seal the answer itself (repository + evidence), recomputable from the
    # reading alone -- the same pattern as planner_ceg's frontier digest.
    sealed = {"repository_id": repository_id, "field_evidence": evidence}
    return {
        **document,
        "status": OK,
        "fields": answer.get("fields") or {},
        "field_evidence": evidence,
        "reading_digest": semantic_digest(sealed),
    }


def _source_refs(entry: Mapping[str, Any]) -> list[str]:
    refs: list[str] = []
    for source in entry.get("sources") or []:
        if isinstance(source, Mapping) and isinstance(source.get("source_ref"), str):
            refs.append(source["source_ref"])
    return refs


def _statement(repository_id: str, field: str, entry: Mapping[str, Any]) -> str:
    state = entry.get("state")
    refs = ", ".join(_source_refs(entry)) or "no source ref"
    if state == "conflicting":
        candidates = (entry.get("conflict") or {}).get("candidates") or []
        values = ", ".join(
            json.dumps(c.get("value"), sort_keys=True) for c in candidates if isinstance(c, Mapping)
        )
        return (
            f"EIE reports {repository_id} {field} conflicting ({values}); "
            f"neither candidate is admitted. Sources: {refs}."
        )
    value = json.dumps(entry.get("value"), sort_keys=True)
    confidence = entry.get("confidence")
    conf = f", confidence {confidence}" if confidence is not None else ""
    if state == "inferred":
        derivation = entry.get("derivation") or {}
        inputs = derivation.get("input_sources") or {}
        named = "; ".join(f"{name} from {', '.join(refs)}" for name, refs in sorted(inputs.items()))
        return f"EIE infers {repository_id} {field} = {value}{conf} from {named or refs}."
    superseded = entry.get("superseded") or {}
    note = ""
    if superseded.get("candidates"):
        note = " An earlier value was superseded by observed_at."
    return f"EIE observes {repository_id} {field} = {value}{conf} from {refs}.{note}"


def eie_items(reading: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """One hypothesized claim per known field of one sealed EIE reading.

    Mirrors ``strategic_reconcile._ceg_items``: a reading that is not this
    schema, not ``OK``, or whose digest does not recompute yields no items
    and one typed unavailable reason. ``unknown`` fields yield nothing --
    EIE abstained, and abstention is not evidence of absence.
    """
    if not isinstance(reading, dict) or reading.get("schema") != READING_SCHEMA:
        return [], [{"kind": EIE_FIELD, "reason": f"NOT_AN_EIE_READING: {READING_SCHEMA}"}]
    repository_id = reading.get("repository_id")
    evidence = reading.get("field_evidence")
    if reading.get("status") != OK or not isinstance(evidence, dict):
        return [], [
            {
                "kind": EIE_FIELD,
                "locator": str(repository_id),
                "reason": f"{reading.get('status')}: EIE reading not usable",
            }
        ]
    digest = reading.get("reading_digest")
    sealed = {
        "repository_id": repository_id,
        "field_evidence": evidence,
    }
    # An edited evidence entry is not what EIE answered: refuse the reading.
    if not isinstance(repository_id, str) or digest != semantic_digest(sealed):
        return [], [{"kind": EIE_FIELD, "reason": "EIE_READING_DIGEST_MISMATCH"}]
    items: list[dict[str, Any]] = []
    for field in sorted(evidence):
        entry = evidence[field]
        if not isinstance(entry, Mapping):
            continue
        state = entry.get("state")
        if state not in _KNOWN_STATES or state == "unknown":
            continue
        items.append(
            strategic_reconcile._item(
                f"eie:{repository_id}#{field}@{digest}",
                semantic_digest(entry),
                EIE_FIELD,
                f"eie:{TENANT}/converge/{repository_id}#{field}@{digest}",
                _statement(repository_id, field, entry),
                subject_refs=[repository_id],
                claim_status="hypothesized",
            )
        )
    return items, []

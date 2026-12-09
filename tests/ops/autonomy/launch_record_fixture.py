"""Shared fixture for CG#1623: an auditor seed launched by a commissioned CTO.

A seed the auditor attestation accepts ends in the ``L9-Launch-Record:`` line that
``cto_mode.py launch-spec --commission-event`` renders, and the auditor's host transcript
holds a ``get_event`` of the parent's commissioning event: the operator's typed ``/lcto``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import session_role  # noqa: E402

COMMISSION_UUID = "9c0ffee0-0000-4000-8000-00000000c7a0"


def launched_seed(body: str, parent: str, *, commission: str = COMMISSION_UUID) -> str:
    """``body`` plus the launch record ``parent`` would render for it."""
    body = body.rstrip("\n")
    assigned = session_role.seed_assignment(body)
    assert assigned is not None, "fixture body must be an auditor assignment"
    record = session_role.build_launch_record(
        cto_session=parent,
        lane=assigned["lane"],
        lane_pr=assigned["lane_pr"],
        body=body,
        commission_event=commission,
        nonce="00" * 16,
    )
    return body + "\n" + session_role.encode_launch_record(record)


def commission_input(parent: str, uuid: str = COMMISSION_UUID) -> dict[str, str]:
    return {"session_id": parent, "event_uuid": uuid}


#: What the server records on an operator-typed prompt (observed 2026-12-09 with get_event on
#: a master CTO session's own typed prompt): the client it was typed in, and when it arrived.
OPERATOR_CLIENT = {"client_platform": "web", "server_received_wall_ms": 1796777930110}


def commission_response(uuid: str = COMMISSION_UUID, text: Any = "/lcto", **catchall: Any) -> str:
    """A get_event result: by default an operator-typed ``/lcto`` (no inbound origin, the
    client evidence the server records). A keyword set to None drops that key."""
    fields = {**OPERATOR_CLIENT, **catchall}
    fields = {key: value for key, value in fields.items() if value is not None}
    user = {
        "uuid": uuid,
        "internal_anthropic_catchall": {"message": {"content": text, "role": "user"}, **fields},
    }
    return json.dumps({"ccr": {"data": [{"user": user}]}})

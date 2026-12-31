# COMMAND-CENTER: make the CTO sweep read Command Center

Campaign L9-CONSUMPTION-12-31.

Brief-SHA256: 2818e065deaf80c973480926a27d8fc1a20ccec95bd8e98c54519c395f338c3d

Command Center lists next actions every 15 minutes, and `commands/lcto.md` ("Runtime evidence")
tells each CTO to read them once per sweep. Nothing makes that happen.

## B. Is it read?

**UNKNOWN who reads it.** Looked at on 2026-12-31, for 2026-12-26 to 2026-12-31.

- The service's request log holds method, path and status. It names no caller and no tool, and an
  MCP read is only `POST /mcp`. All clients that use the shared token look the same.
- 21 captured pieces of that log, most about 50 minutes long and some overlapping, show MCP clients
  connecting and more answered posts than connecting needs. So something beyond connecting happens. If
  a connection is `initialize`, `notifications/initialized` and `tools/list`, that is 2 or 3 extra
  posts in most pieces since 2026-12-30. A `ping` would look the same as a read.
- No piece holds a shell read of `view=actions`.
- The pull requests and issues searched, and this repository's documents, hold no record of a CTO
  sweep that read `actions`. Absence there proves nothing: no sweep has to publish it.

The record that would answer it: one line per tool call in the service's log with the tool, the view
and a caller name the client sends. Owner: `Quantum-L9/l9-command-center`, plus the name in
`ops/command_center_client.py`. For sweeps alone, the tick output of part C is enough.

## D. Four services that send no telemetry

Confirmed in the snapshot collected 2026-12-31T21:47:04Z
(`sha256:ac9f957f427b07d960d85a4b4de03dc04d9311b9a41974a5401924f99d8d2631`). The cause is the same for
all four: **never sent**. At its deployed commit each has the OpenTelemetry API only, no SDK and no
exporter, serves no `/metrics`, and is not a scrape target. The deployment does give each the collector's
address, so configuration is not what is missing.

Command Center decides this state from metrics alone: a scrape (`up`) or a pushed `target_info`.
Traces do not change it. A Gate_SDK bump, with or without its `telemetry` extra, therefore does not
clear any of the four: the SDK exports spans only, and starts only inside its own node runtime, which
none of the four uses.

| Service | Server | Fix | Owner |
|---|---|---|---|
| cursor-governance | standard library | serve `/metrics` in `environment/agents/adapters/manus/mcp_server.py`, and one scrape target | Cursor-Governance; the target is l9-command-center's |
| l9-command-center | standard library | serve `/metrics`, and one scrape target | l9-command-center |
| l9-feedback-gateway | plain ASGI | the same, or a recorded decision to stay outside (its issue 25 asks) | l9-feedback-gateway |
| l9-ops-mcp | Starlette | the same | L9-Ops-MCP; outside this campaign |

Each fix needs a release and a deployment of the service and of l9-command-center, on the operator's
instruction. Until then the state is true and is not an outage. None of the four is fixed in this lane
(CTO ANSWER S6-M5): they go to the master with their owners.

## C. Design (approved with one change, CTO ANSWER S6-M5)

CTO GATE S6-M6 and REMEDIATE S6-M8: built before lane HOME-REPO, in `ops/autonomy/cto_campaign.py`, `commands/lcto.md` and
`tests/ops/autonomy/test_cto_campaign_runtime_evidence.py`; `tests/ops/autonomy/conftest.py` keeps every
autonomy test off the network. The lines go to stderr, because a tick of an
unchanged campaign prints nothing on stdout.

A hosted session's script can reach Command Center: `make cc-read VIEW=actions` answered in 1.3 s from
a cloud session, with the token bound in-process. The connector is not needed.

- **Entry point:** `cto_campaign.py tick`, which the scheduled check-in text already runs.
- **Read:** one GET of the whole snapshot through the existing
  `strategic_reconcile.command_center_snapshot("now")`. The `actions` view cuts its rows; the snapshot
  does not.
- **Print:** the snapshot digest and its age; every row of a campaign repository, whatever its kind,
  with its kind and link, most urgent first; and a count by kind of the rows of other repositories. If
  the list is cut, the output says how many rows were left out.
- **Time limit:** the read, token binding included, has a short fixed limit. A slow answer is UNKNOWN and
  never delays the tick beyond it.
- **Old:** when the snapshot's own marker says it is stale, its rows are still printed, marked `OLD`.
- **Not collected:** a campaign repository outside Command Center's scope is named UNKNOWN, not clean.
- **Unavailable:** one line, `RUNTIME-EVIDENCE UNKNOWN <reason>`. The tick completes with exit 0.
- **Advisory:** its own result key, outside the delta digest, the sweep findings and `stoppable`. No
  merge, launch or assignment code reads it. A library call that passes no reader is `NOT_EVALUATED`.

## Acceptance

- A test shows the tick reports the digest and the actions when Command Center answers.
- A test shows the tick completes and says UNKNOWN when it does not, and when it is slower than the limit.
- A test shows an old snapshot is printed and marked.
- A test shows a `workflow_failing` row of a campaign repository is printed, and a cut list says how many
  rows it left out.
- A test shows `stoppable`, the delta digest and the findings are the same with and without rows.

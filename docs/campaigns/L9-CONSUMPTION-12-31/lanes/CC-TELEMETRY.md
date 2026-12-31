# CC-TELEMETRY: the services that sent no telemetry report

Campaign L9-CONSUMPTION-12-31.

Brief-SHA256: 0c4c7e2ccad8db080a93248ffaa920dab3375e602faef284c74724990d31a4ef

Built and merged only. No release, deployment or version step is part of this lane.

## What is reused

`constellation_node_sdk.runtime.observability` of `Quantum-L9/Gate_SDK` v1.4.0
(`e0b2e027a6511bb38cd7e77f398c5b70afdd84b0`), which uses `prometheus_client`.

- `Quantum-L9/Enrichment.Inference.Engine` v3.2.0
  (`0627a23b7ba99fcc6f6b41490dff2b3efa5e48a6`) serves its `/metrics` through that package's node app.
- `Quantum-L9/Constellation.Gate` v1.6.0 (`48f2e581eabb03690ce493cdd4afb09a89b77fe0`) keeps a copy of
  its own with other names and labels. It is not reused.

The package was chosen because it is shared, this repository already locks it, and Command Center already
asks the metrics store for its names. No new framework or package.

| Metric | Labels |
|---|---|
| `constellation_node_requests_total` | `service`, `result` (accepted, rejected, failed) |
| `constellation_node_execution_seconds` | `service` |
| `constellation_node_ready` | `service` |

`service` is the deployment project id. A path, tool, argument or caller is never a label. Requests to
`/health` and `/metrics` are not counted. 4xx is rejected, 5xx or an exception is failed.

## Who may read `/metrics`

As for the services that report today: no token on the runtime network, and 404 at the public address,
which the ingress answers before the request reaches the service. On 2026-12-31 the public addresses of
the services in this lane all answered 404 for `/metrics`.

## Per repository

| Repository | Change |
|---|---|
| Cursor-Governance | `/metrics` in `environment/agents/adapters/manus/mcp_server.py`; tests in `tests/test_mcp_transport.py` beside it |
| l9-command-center | `/metrics`; one log line per tool call with tool, view and time; three scrape targets; its own repository in the board's scope |
| l9-feedback-gateway | `/metrics` by the same pattern |

A scrape target that has never answered is shown as not reporting and raises no alert. One that answered
before and stopped is unreachable and alerts.

## A merge releases nothing

`.github/workflows/l9-release.yml` here and in l9-command-center runs on `push: tags: "v*.*.*"` or by
hand; its `pull_request` trigger covers only changes to that file and skips the publishing job. In
l9-feedback-gateway it runs by hand only. No version changes in this lane.

## Acceptance

- For each of the three services a test reads `/metrics` from the running application in process and finds
  `constellation_node_requests_total` for its own service name.
- A test shows one log line per tool call with tool, view and time, without arguments or a token.
- A test shows a target without `/metrics` as not reporting, without an alarm.
- A test shows Command Center's own repository in its scope.

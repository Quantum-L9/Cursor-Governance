# L9 Enforceable Autonomy Control Plane

Wave 1 converts autonomy orchestration from IDE convention into validated,
machine-readable contracts.

## Properties enforced

- Campaigns require resolved base SHAs.
- Autonomous merge, admin merge, and force push are forbidden.
- Executors require synthesis inputs.
- Mutation roles require exclusive write claims.
- Read-only roles cannot request write claims.
- Reviewers must be independent from executors.
- Reviews must consume verifier outputs.
- Every action declares a typed completion artifact.
- Role cardinality is validated before execution.
- Action graphs must be acyclic and dependency-complete.

## Compile and lint the W7 graph

Compiling and linting are Python calls; there is no command line for them. Run
the Python blocks of this file from the repository root, in order: together they
are one script.

```python
from autonomy.compiler.graph_compiler import compile_graph
from autonomy.models import CampaignAuthorization, DeploymentManifest
from autonomy.policy_loader import load_example, load_policy
from autonomy.validation.graph_linter import GraphLinter

campaign = load_example("w7-campaign.json")
campaign["base_state"]["commit_sha"] = "abc1234"  # your resolved base SHA
deployment = load_example("w7-deployment.json")
actions = load_example("w7-actions.json")

manifest = DeploymentManifest.from_dict(deployment)
graph = compile_graph(CampaignAuthorization.from_dict(campaign), manifest, actions).to_dict()

GraphLinter(
    deployment=manifest,
    role_policy=load_policy("role-capabilities"),
    pipeline_policy=load_policy("pipeline-invariants"),
    resource_policy=load_policy("resource-classes"),
).assert_valid(graph)
```

Run tests:

```bash
python -m unittest discover -s autonomy/tests -v
```

## Wave boundaries

Wave 1 only compiles and validates authority and topology.

It intentionally does not yet grant leases or mediate tools. Runtime mutation
must remain disabled until Wave 2 is installed and its capability gateway is
active.

---

# Wave 2 — Enforcement Runtime

Wave 2 installs the runtime that enforces the Wave 1 graph.

## Runtime properties

- SQLite-backed durable campaign state.
- Exactly one active lease per action.
- Resource claims are checked transactionally.
- Write claims are exclusive.
- Agent identity is bound to each lease.
- Leases must be acknowledged before tools are authorized.
- Role capabilities are enforced at the tool gateway.
- Campaign operation and path scope are enforced.
- Global merge, force-push, secret, and test-weakening capabilities are denied.
- Heartbeat base-SHA drift revokes the lease.
- Typed artifacts are checked against action completion predicates.
- Dependency artifacts must remain valid.
- Accepted artifacts complete actions and release claims.
- Runtime decisions are appended to a hash-linked receipt chain.
- Optional HMAC receipt signatures use `L9_AUTONOMY_RECEIPT_KEY`.

## Use the runtime

The runtime is a Python API, `AutonomyRuntime`; there is no command line for it.
Program Execution drives it this way for its tasks. The example continues the
one above and keeps its database in a temporary folder.

```python
import tempfile
from pathlib import Path

from autonomy.runtime.engine import AutonomyRuntime

runtime = AutonomyRuntime.from_repository(
    repository_root=".",
    database_path=Path(tempfile.mkdtemp()) / "runtime.sqlite3",
)
runtime.bootstrap(
    campaign_payload=campaign,
    deployment_payload=deployment,
    graph_payload=graph,
)
campaign_id = campaign["campaign_id"]

# Ready work
runtime.scheduler.refresh_readiness(campaign_id)

# Issue and acknowledge a lease
lease = runtime.leases.issue(
    campaign_id=campaign_id,
    action_id="campaign-coordinator",
    agent_id="cursor-agent-001",
)
runtime.leases.acknowledge(
    lease_id=lease.lease_id,
    agent_id="cursor-agent-001",
    accepted_capabilities=["campaign.inspect", "graph.inspect", "status.inspect"],
)

# Authorize one tool call: read `allowed` and `code` of the decision
decision = runtime.gateway.authorize(
    lease_id=lease.lease_id,
    agent_id="cursor-agent-001",
    capability="campaign.inspect",
)
assert decision.allowed, decision.code

# Heartbeat
runtime.leases.heartbeat(
    lease_id=lease.lease_id,
    agent_id="cursor-agent-001",
    observed_base_sha="abc1234",
    status="running",
    progress={"completed_units": 3, "total_units": 8},
)
```

## Submit a typed artifact

`artifacts.submit` takes the envelope as a mapping:

```python
runtime.artifacts.submit(
    lease_id=lease.lease_id,
    agent_id="cursor-agent-001",
    artifact={
        "artifact_id": "artifact-unique-id",
        "kind": "CampaignStatus",
        "campaign_id": campaign_id,
        "graph_id": graph["graph_id"],
        "action_id": "campaign-coordinator",
        "lease_id": lease.lease_id,
        "producer_agent_id": "cursor-agent-001",
        "base_sha": "abc1234",
        "input_artifacts": [],
        "payload": {"campaign_id": campaign_id, "state": "EXECUTING"},
    },
)
```

## Sweep stale leases and verify the receipts

```python
runtime.leases.sweep()
assert runtime.receipts.verify(campaign_id) == []
```

## Runtime database

The default database is:

```text
.l9/autonomy/runtime.sqlite3
```

Do not commit it. `.l9/` is already gitignored.

## Security boundary

Wave 2 mediates capability decisions in the runtime. The IDE must still be
wired so every relevant tool invocation calls the gateway before execution.
Wave 3 supplies peer-neutral root-autonomy conformance, the deployment handshake,
surface renderers, the JSON-line bridge, and negative/chaos validation.

---

# Wave 3 — Mandatory Peer Deployment and Conformance

Wave 3 makes every canonically bound peer surface a constrained orchestration
client. Provider availability remains a Program Execution readiness concern.

## Enforcement boundary

A peer surface may not start autonomous work unless:

1. its adapter configuration passes every blocking conformance check;
2. the requested action is READY in the compiled DAG;
3. the scheduler selects the action under resource capacity;
4. the runtime issues a lease bound to one agent identity;
5. the agent acknowledges the exact role capability set;
6. every tool call passes through the capability gateway;
7. heartbeats preserve lease and base-SHA validity;
8. completion is represented by a valid typed artifact;
9. required verifier and reviewer dependencies complete;
10. human authorization and merge gates remain outside autonomy.

Points 3 and 5 describe launches through `AdapterOrchestrator.request_agent()` and
`acknowledge_agent()`. Program Execution's `grant.py` issues and acknowledges its
leases directly, with `leases.issue()` and `leases.acknowledge()`, as the example in
Wave 2 does.

## Supported adapter control surface

Use `AdapterConformance.run()` in-process or the JSON-line bridge below.
Registration and deployment must resolve canonical peer bindings; provider
reachability is checked by Program Execution readiness.

## JSON-line bridge

```bash
python -m autonomy.adapters.bridge --root .
```

It lets a host that is not written in Python use the adapter operations (register,
request and acknowledge an agent, authorize a tool, heartbeat, submit an
artifact, status, sweep). It reads one JSON object per line from standard input,
answers each with one line, and ends with the input. No host uses it today.

## Tool and heartbeat calls

`autonomy.adapters.tool_hook` is a library: call `pre_tool_use()` and
`post_tool_use()`. Give `pre_tool_use()` the session, lease and agent as arguments,
all three. If one is missing, `L9_ADAPTER_SESSION_ID`, `L9_LEASE_ID` and
`L9_AGENT_ID` must all be set, otherwise the call is refused. When the call names no
capability, the tool name must be in `TOOL_CAPABILITY_MAP`; any other name is refused.
For a heartbeat call `AdapterOrchestrator.heartbeat()`.

## Production rule

Do not expose direct repository mutation tools alongside the mediated adapter.

```text
peer task → canonical peer binding → adapter session → runtime lease → capability gateway → tool
```

A direct side channel around the gateway is a deployment defect. The conformance
check requires the adapter configuration to declare `direct_tool_access: false`.

---

# Wave 4 — Swarm Concurrency

Wave 4 removes artificial serialization from the control plane without moving
the authority boundary. The invariant:

```text
MAXIMIZE LEGAL PARALLELISM.

No independent READY action may remain idle while compatible execution
capacity exists.

Read-only work is bounded by available capacity.
Mutation work is bounded by actual claim conflict, not by global serialization.
Concurrency never expands authority.
```

## What bounds a cycle

| Bound | Source | Effect |
|---|---|---|
| Provider ceiling | `resource-classes.json` → `global.provider_concurrency_ceiling` | Absolute upstream slot count (500) |
| Control reservation | `global.reserved_control_slots` | Keeps 20 slots for coordinator/synthesis/retry traffic → 480 worker slots |
| Class capacity | `classes.<name>.capacity` | Per-workload-family pool |
| Campaign budgets | campaign `budgets.max_{read,mutation,poll}_agents` | Campaign authority ceiling on *concurrent* read / mutation / poll workers |
| Role cardinality | deployment `required_roles.<role>.max` | Authorization ceiling on concurrent workers of a role |
| Claims | claim registry | Mutation collision prevention |

`fill_policy: saturate` (the default) means the scheduler admits **every**
remaining legal action until one of those bounds is hit.

Behavioral global fields: `provider_concurrency_ceiling`,
`reserved_control_slots`, `fill_policy`, `adaptive_backpressure`. Descriptive
fields, kept because they document intent: `target_total_concurrency`,
`force_parallel_ready_actions`, `backfill`, `mutation_parallelism`,
`read_parallelism`, and per-class `target_concurrency` / `min_concurrency` —
saturation already admits everything legal, and the scheduler never manufactures
or promotes work to reach a floor.

## Caller batch limits cannot serialize the swarm

```python
scheduler.next_actions(campaign_id, limit=4)  # ignored under saturate
scheduler.next_actions(campaign_id, hard_limit=4)  # explicit safety ceiling
```

`limit` is the legacy caller batch size: under `fill_policy: saturate` it is
recorded in telemetry and ignored. `hard_limit` is a deliberate safety ceiling
and always truncates.

## Mutation concurrency

Mutation actions are limited by claim conflict, not by a global writer count.
Disjoint exclusive claims run concurrently; overlapping ones do not:

```text
mutate-auth  claim repo:addons-auth   ┐
mutate-api   claim repo:addons-api    ├─ all admitted in one cycle
mutate-docs  claim repo:docs          ┘

mutate-a     claim repo:shared        ┐
mutate-b     claim repo:shared        ┴─ one admitted, one stays READY
```

`autonomy.runtime.claims.claims_collide` is the single compatibility rule:
the registry enforces it transactionally at lease time (and stays
authoritative), the scheduler pre-filters admission with it, and the linter uses
it to tell a real ordering constraint from a serialization-only edge.

Overlap is scope-aware, not exact-key. `autonomy.runtime.claims.resource_keys_overlap`
classifies a claim key first, and the classification decides how it compares:

| Key shape | Example | Overlap rule |
|---|---|---|
| Path-scoped — explicit `path:` namespace, or no `:` at all | `path:src/api`, `src/**`, `README.md` | containment and glob: a directory scope collides with anything under it, and a glob segment is assumed to match |
| Opaque — any other namespaced key | `target-lineage:TARGET-001`, `repository:declared` | exact equality only |

So `src` and `src/module.py` **do** collide, and so do `src/**` and `src/*.py`,
while `docs/a.md` and `docs/b.md` run concurrently. Uncertainty resolves toward
conflict: an empty, absolute, or escaping path scope is treated as the whole
repository rather than as something narrow.

**Still true for opaque keys:** `repo:addons/auth` and
`repo:addons/auth/security.py` are `repo:`-namespaced, so they compare by
equality and do **not** collide despite the nesting their text suggests.
Declare overlapping scopes as path-scoped keys, or under one shared key, to
serialize them.

## Bottleneck telemetry

Silent underutilization is a scheduler defect, so every cycle attributes every
non-admitted READY action:

```python
cycle = runtime.scheduler.next_cycle(campaign_id)
print(cycle.render())
```

```text
ready=287 running=191 selected=224 available_global_slots=289
blocked_dependency=31 blocked_claim=12 blocked_resource_capacity=20
blocked_campaign_budget=0 blocked_role_cardinality=0 blocked_global_capacity=0
blocked_unknown_resource_class=0 blocked_human_gate=0
```

`cycle.underutilized()` is true when READY work was left idle while global
capacity remained. `AutonomyRuntime.status()` publishes the same counters under
`scheduling`.

## Provider backpressure

When the provider throttles (HTTP 429), report it instead of shrinking batch
sizes locally:

```python
runtime.scheduler.record_provider_throttle()  # multiplicative decrease
runtime.scheduler.record_provider_recovery()  # additive increase
```

Both are governed by `global.adaptive_backpressure` and only ever move the
effective provider ceiling — never a capability, scope, or claim.

## Wide graphs, not deep graphs

A 480-slot scheduler is worthless against a chain. The compiler publishes
`parallel_layers`, `max_parallel_width`, and `serial_depth` on every compiled
graph, and the linter fails closed on serialization-only edges:

| Code | Severity | Meaning |
|---|---|---|
| `PIPE-SERIAL-SIBLING` | ERROR | Same role and kind, no conflicting claim: emit as siblings, or declare `metadata.serialization_justification` |
| `PIPE-RESOURCE-CLASS-UNKNOWN` | ERROR | Action names a class the resource policy does not declare |
| `PIPE-RESOURCE-CLASS-MUTATION` | ERROR | Mutation action parked in a read-only class |
| `PIPE-RESOURCE-CLASS-WIDTH` | WARNING | Read-only action occupying a mutation class |

Human gates, cross-kind pipeline steps, and genuinely conflicting claims are
never flagged.

## Background execution

`autonomy.adapters.claude_code.adapter.BACKGROUND_ROLES` runs every
parallel-safe analytical role in the background: `context_compiler`, `recon`,
`synthesis`, `verifier`, `reviewer`, `failure_classifier`, `poller`, `sentinel`,
`evidence_writer`.

Mutation roles (`MUTATION_ROLES`) are foreground by default and background on
request:

```python
build_claude_task(deployment, background_mutation_roles=True)
```

That flag only decides whether one orchestrating session detaches its writers —
the scheduler already admits non-conflicting mutations concurrently either way.
Leases, mandatory hooks, heartbeats, claims, and `L9_DIRECT_TOOL_ACCESS=0` /
`L9_AUTONOMOUS_MERGE=0` are identical in both modes.

## Editing policies

`autonomy/policy_loader.py` is generated — the JSON under `autonomy/policies`,
`autonomy/examples`, and `autonomy/tests/golden` is the source of truth:

```bash
make autonomy-policy-embed   # re-embed after editing any of that JSON
make autonomy-policy-check   # fail on drift (also covered by the test suite)
```

## Authority is unchanged

Nothing in Wave 4 touches capability enforcement, filesystem containment, lease
validation, claim validation, mandatory hooks, campaign authorization,
direct-tool restrictions, or the human-only merge gate. Concurrency increases
throughput only.

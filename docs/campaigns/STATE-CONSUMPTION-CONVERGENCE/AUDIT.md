# STATE-CONSUMPTION-CONVERGENCE: audit and registers

Founder mandate of 2027-01-01 (revised): every agent-facing State consumer converges on

```
Agent -> L9-Ops-MCP -> Gate SDK -> Constellation.Gate -> L9 State -> MongoDB
```

Memory is out of scope. This file is the audit and its registers. It is a development record, not
operational state: nothing here is read by a command.

Evidence was read on 2027-01-01 at Cursor-Governance `28dc4b5`, l9-state `d8b5c31`, L9-Ops-MCP
`7d0009f` (and open #85 at `463f9e9`), Constellation.Gate `2e2a939`, l9-command-center `e3cdeff`,
l9-deploy `6bb0ae5`. A row marked UNKNOWN was not established.

## 1. Topology before

| Consumer | Route to State | Identity State records | Live |
|---|---|---|---|
| Claude Code hooks and CLIs (`ops/autonomy/*`) | Gate SDK in the agent process, key `claude-code-state-v1` from Infisical | `quantum-l9` (the tenant; `OWN_NAME` is off) | yes, this session's own record was written this way |
| Cursor hooks and CLIs | none: no key, switch off | - | no |
| Manus | none | - | no |
| ChatGPT | L9-Ops-MCP 0.8.0, key `chatgpt-state-v1` held by the server | `chatgpt` | yes, own sessions only |
| Command Center | its own Gate key, `state.get` only | `quantum-l9` | yes, read only |

All live State traffic of Cursor-Governance passes one class, `GateStatePort`
(`ops/autonomy/cto_state_backend.py`). No code path reaches MongoDB directly.

## 2. Drift register

| # | Finding | Evidence | Root cause | Remediation | Status |
|---|---|---|---|---|---|
| D1 | Agents hold a Gate SDK and a Gate signing key | `state-binding.json` `gate_identity.surfaces` | State was wired as a library call before a shared front existed | `state_ops_port.py` + `agent_transport.route`; L9-Ops-MCP serves `state_call` per surface | built, route not flipped (section 6) |
| D2 | L9-Ops-MCP signs every State call as `chatgpt` and admits no other surface | `hosted/config.py`, `hosted/gate.py`; #85 `BINDABLE` | one key, one node | one key and node per actor, held by the server | built on the L9-Ops-MCP branch |
| D3 | No sign-in for an unattended caller | `hosted/auth.py` refuses client-credentials | person-only design | a `machine` binding per (subject, client) | built on the L9-Ops-MCP branch |
| D4 | Campaign HOLD lives only in GitHub registry comments | `cto_claims.set_hold`; contract `record_kinds.campaign` | HOLD predates the State backend | REGISTRY-STATE part 2 (open lane, #2576 follow-up) | owned by that lane; not duplicated here |
| D5 | Claims `adopt`, `reclaim`, `adopt-lanes`, notices change ownership only in GitHub | `cto_claims.py` | same | REGISTRY-STATE part 1, #2576 | in flight, audit failed at `80d9c0a` |
| D6 | A failed GitHub mirror stops the State write of a decision | `cto_campaign.py:1277`, `:8573` | mirror ordered before State | #2576 | in flight |
| D7 | Release authorization and receipt are Markdown in the l9-state source repository | CANONICAL_LAW §6.2.28 item 5; 13 files in `release-approvals/` | law names a git path | none here: no State consumer reads or writes them, so it does not block consumption | dispositioned separately (operator ruling 2027-01-01); §6.2.28 unchanged |
| D8 | 36 "L9 CTO lane registry" issues in 26 repositories hold machine-written records; one repository is public | search of open issues; Cursor-Governance#1198 | registry was the first store | #2576 moves authority; archives l9-state #176/#177 keep history | in flight |
| D9 | Registry archives are kept on a branch of the l9-state source repository | l9-state #174-#178 | no private place for history | history only, never a runtime authority; leave | accepted as archive |
| D10 | `L9_STATE_MONGO_URI` is declared and bound on the agent surface | `ops/secrets/infisical-cursor-governance.yaml:111` | left from provisioning | remove the name from the agent project once no operator tool needs it | blocked: owner of the name UNKNOWN |
| D11 | All Claude sessions are one principal, `quantum-l9` | `OWN_NAME = False` | claims and checkpoints belong to the name that made them | the ops-mcp route signs as `claude-code`; drain before the flip (section 6) | planned with the flip |
| D12 | Deployed l9-state 0.1.4 selects no scope policy | l9-state `docs/SCOPE_POLICY.md` | policy ships unselected | l9-state #168/#173 must grant `claude-code`, `cursor`, `manus` | blocked: section 7 |
| D13 | Session debt, handoffs, role, pool and assignment records are local files | `session_debt.py`, `session_role.py` | never moved | not part of this change; each needs its own record kind | open |
| D14 | Ledger authority can stay in a local git repository with the switch on | `cto_campaign.py:5682` | per-campaign marker | `ledger migrate` exists; run per live campaign | open: live run evidence UNKNOWN |
| D15 | Resume text names Memory where State owns work | `MODE.yaml:431` vs rule 03 | older text | text only | open |
| D16 | SDK pin differs: 1.4.1 (`pyproject.toml`) vs 1.3.4 (`state-binding.json`) | both files | binding not followed | #2577 owns `state-binding.json` | in flight |

## 3. Routing inventory

The full command table is in the session's audit; its summary:

| Record | Writer | Destination today | Intended |
|---|---|---|---|
| campaign, pool, lanes, ledger, inbox, sends | `cto_campaign.py` | State through `GateStatePort`; local file first | State through L9-Ops-MCP |
| lane claim, path reservation | `cto_claims.py register/release/renew/expire` | State, then a GitHub mirror | State through L9-Ops-MCP |
| session record, succession | `session_state.py`, `session_succession.py`, hooks | State | State through L9-Ops-MCP |
| planner view | `planner_state.py` | State, read only | State through L9-Ops-MCP |
| HOLD | `cto_campaign.py hold/release` | GitHub comment | State (D4) |
| claim adoption, notices | `cto_claims.py adopt/reclaim/notice` | GitHub comment | State (D5) |
| release approval and receipt | an agent, by hand | Markdown in l9-state | State (D7) |
| audit verdict | `audit_verdict.py` | PR comment | stays: it is review text on the PR it judges |
| session debt, handoff | `session_debt.py` | local file | open (D13) |

Every live-port construction site now goes through `cto_state_backend.open_live_port`, so the
route is chosen in one place.

## 4. Capability parity, L9-Ops-MCP against the Gate SDK route

`state_call` carries State's own request for the eleven actions this consumer or State's journal
uses. Parity is therefore by action, and every record kind above rides on them unchanged. It is a
State-only adapter: a fixed action list, each request checked against State's published request
schema, identity and tenant taken from the sign-in binding, and offered only to a machine client.
A person's sign-in keeps the typed tools and is never offered it.

| Action | Gate SDK route | L9-Ops-MCP 0.8.0 | L9-Ops-MCP with `state_call` |
|---|---|---|---|
| `state.get`, `state.list`, `state.history`, `state.events`, `state.operation.inspect` | yes | yes, typed tools | yes |
| `state.create`, `state.transition` | yes | own `chatgpt-*` session only | yes, by scope policy |
| `state.claim`, `state.renew`, `state.release` | yes | own session only | yes |
| `state.ack` | yes | no | yes |
| `state.tombstone`, `state.restore` | not used | no | no |

### Smallest sufficient permissions

State's scope policy (l9-state #173, format v2) gives a principal one access level over a list of
areas. L9-Ops-MCP narrows further per call, reads and writes judged separately.

| Principal | At State | Narrowed at L9-Ops-MCP |
|---|---|---|
| `claude-code` | read and write: campaign, inbox, repo, session, session index | same, `state_call` (machine client) |
| `cursor` | as `claude-code`: it runs the same CLIs | same |
| `manus` | read and write: the same five areas | reads all five; writes only session and session index |
| `chatgpt` | read and write: campaign, inbox, repo, session (as drafted) | reads those four; writes only its own `chatgpt-*` sessions, typed tools only |
| `command-center` | read: campaign, repo (as drafted) | not a caller of L9-Ops-MCP's State tools |
| `quantum-l9` | as drafted, until nobody signs as the tenant | never used on the ops-mcp route |

## 5. Migration register

| Legacy store | Authority now | Mechanism | Status |
|---|---|---|---|
| master ledger in local git | State record `#ledger` once migrated | `cto_campaign.py ledger migrate` (rerunnable, digest read-back, diverged copies refused) | exists; per-campaign live runs UNKNOWN |
| lane registry comments | GitHub | #2576, then archives #176/#177 | in flight, not duplicated |
| HOLD comments | GitHub | REGISTRY-STATE part 2 | planned by that lane |
| release records | Markdown in l9-state | none | stays, by operator ruling (D7) |
| `quantum-l9` claims and inbox checkpoints | State, under the tenant name | expire (claims, at most one hour) and re-read (checkpoints) at the route flip | planned with the flip |

## 6. What the route flip needs, in order

1. L9-Ops-MCP release with per-actor keys, machine sign-in and `state_call`, deployed to C2.
2. Each surface's State signing key placed in Infisical project `l9-ops-mcp`; Gate's caller policy
   for `claude-code-state-v1` lists the eleven actions (and `cursor-state-v1`, `manus-state-v1`
   exist).
3. One Auth0 machine client per unattended surface, bound in `L9_OPS_PRINCIPALS_JSON` with grant
   `machine`; its id and secret in Infisical project `cursor-governance` under the names
   `state-binding.json` gives.
4. l9-state scope policy grants the surfaces their areas before it is selected.
5. Live qualification on the ops-mcp route with a witness scope (an explicit port, not the flip).
6. `agent_transport.route` becomes `ops-mcp`. Then, and only then: the Gate SDK dependency, the
   agent-side signing key and `gate_identity.surfaces` are retired.

Steps 1 to 4 change production and each needs the operator's release or deploy instruction.

## 7. Blocked, with owner

| Item | Blocker | Owner |
|---|---|---|
| Deploy of the L9-Ops-MCP change | release and deploy authority | operator |
| Gate caller policy and new surface keys | Gate policy data is production configuration | operator, through l9-deploy |
| l9-state grants for `cursor`, `manus` and the full `claude-code` areas | #168 and #173 are another session's held drafts | that session, then operator |
| ChatGPT governance tools for other actors | governance MCP admits only `chatgpt` (`callers.v1.yaml`) | out of scope of State consumption |
| Cursor and Manus live qualification | neither surface is provisioned at all | follows steps 2 to 4 |

## 8. Retirement register

Nothing is retired yet: no path is retired before its replacement is qualified live.

| Path | Retire when | Note |
|---|---|---|
| `GateStatePort` as the agent route, `gate_identity.surfaces`, agent-side `L9_STATE_SIGNING_PRIVATE_KEY_CLAUDE_CODE` | section 6 step 6 | named callers (`l9-ops-planner`, `l9-ops-session`) are other Gate consumers and stay |
| `ops/scripts/install_state_client.py` and the private client wheel | same | already unused by the port since #2557 |
| GitHub registry as a writer | #2576 and its part 2 merged and qualified | archives stay read-only |
| `L9_STATE_MONGO_URI` on the agent surface | its user is established | D10 |

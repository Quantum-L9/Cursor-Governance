# 21 · L9 capability access roadmap v3.0

**One SDK, one key per kind of caller, one Gate.**
Every capability is a service behind Gate. Access is a grant, never an install.

- **Status:** founder-directed roadmap, published December 25, 2026. The architecture is settled; the steps are proposed. It authorizes no merge, release or deploy.
- **Replaces:** L9-Ops-MCP Renaissance v1.0 (December 5) and v2.0 (December 10) as the plan for giving agents access to L9.

## At a glance

**Setting up a consumer**

1. Install the Gate SDK.
2. Create its key and store it in Infisical. That is agent work, not the founder's.
3. Grant only the actions the founder chooses.
4. Ask Gate to confirm what the key can do.

**The steps, State first**

1. **Governance calls State through the SDK,** so normal sessions can use it.
2. **Grant list and history,** and record writes under the real agent name.
3. **Save, find and resume,** finished by the existing campaign.
4. **Gate explains each action,** so agents can use new ones without outside knowledge. State's formats are already defined, so for State this is mostly wiring.
5. **Make Gate safe to depend on:** grants without restarts, and more than one copy.
6. **Move Memory behind Gate,** including the founder's law change.
7. **Bring in Command Center and Governance.**
8. **Chat apps are the one gap.** ChatGPT and ordinary Claude chats can't install the SDK. They are out of scope, and the Memory connector keeps serving them. If they need more later, Gate can get a small MCP entrance; that still doesn't need Ops-MCP.

Section 4 gives the detail and the finish line for each step.

## 1. The architecture

```text
Consumer (agent session, hook, script, service)
  = Gate SDK + its own key
        |
        v
      Gate          checks the key, tenant and action; routes the call
        |
        +-- State          live
        +-- CEG, EIE       live
        +-- Memory         to move (step 6)
        +-- next service   register, then grant
```

| Rule | Meaning |
|---|---|
| One install | Consumers install the Gate SDK. No capability ships its own client package. |
| One key per kind of caller | Claude Code, Cursor and each service prove who they are. The SDK alone opens nothing. |
| Access is a grant | The founder chooses which actions each key may use. |
| Capabilities stay behind Gate | Consumers never hold a service address, a database login or service code. |
| The SDK changes only for transport | Adding a capability never needs an SDK release or a consumer pin update. |

## 2. How it is operated

**Add a capability**

1. Build the service and declare its actions in its product topology.
2. Register the actions and the service address in Gate, then release Gate.
3. Grant the actions to the chosen keys.

Consumers change nothing.

**Add a consumer**

Follow the four steps under "Setting up a consumer" above.

## 3. What was proven on December 25

All from one ordinary cloud session, using only the Gate SDK already installed there.

| Claim | Evidence |
|---|---|
| State works with no State code installed | 23 of 25 checks passed: save, read, update, old versions, conflicts, claims, safe retries |
| Another process can recover the work | It read back the objective, decisions, unfinished work and next step |
| Gate publishes what a caller may use | 26 actions behind Gate, 9 granted to the Claude Code key |
| Gate knows the real agent | It accepts `claude-code` for this key and refuses `cursor` |
| Access is enforced | Ungranted actions and another tenant were refused |

The two failed checks were `state.list` and `state.history`. Gate has not granted them to this key.

**Not proven:** `state.list` itself, behaviour under load, more than one Gate copy, and Memory through Gate.

## 4. Steps

State comes first. Steps 4 and 5 can run alongside step 3. Memory waits for step 5.

### Step 1. Governance calls State through the SDK

- **Change:** `ops/autonomy/cto_state_backend.py` calls Gate directly and no longer imports the private State client.
- **Why:** the private client could not be installed in this session, so State was unavailable at both starts.
- **Also:** add tests for the request formats the client used to check.
- **Done when:** a normal new session, with `l9-state` not attached, records itself in State at its first start.
- **Overlap:** open PR #2357 fixes other start problems. The part of it that waits for the client to install becomes unnecessary. Settle that before either change merges.

### Step 2. Grants and names

- **Change:** grant `state.list` and `state.history` to the Claude Code key. Do not grant delete or restore.
- **Change:** record writes under `claude-code`, not under the shared tenant name used today.
- **Check first:** what happens to claims already held under the old name.
- **Done when:** Gate lists 11 actions for the key, and a new State receipt names `claude-code`.

### Step 3. Save, find and resume

- **Save:** the agent records decisions, unfinished work and the next step as they happen, not only at session end.
- **Find:** file session records by repository. A list request covers one scope, and today every session is its own scope.
- **Resume:** continue automatically only when exactly one unfinished session matches. Otherwise show the candidates.
- **Do not use events for finding.** Acknowledging them hides them from every session with the same identity.
- **Owner:** the existing campaign L9-UNIVERSAL-AGENT-MEMORY-01 (its PR-3 and PR-4). No new campaign.
- **Done when:** session B, started fresh in a normal environment, states A's objective, decisions, unfinished work and next step with no help, three times in a row on real work.

### Step 4. Gate explains each action

- **Change:** publish a description and the request and response format for each action, taken from the service's own product topology. State's topology already names a format for all 13 of its actions.
- **Why:** today the menu has names only, so a caller still needs outside knowledge to use a new action.
- **Done when:** an agent uses an action it has never seen, using only what Gate returned.

### Step 5. Gate is safe to depend on

- **Change:** apply grant changes without a restart.
- **Change:** make retry protection survive a restart and work across copies. It is kept in process memory today, so Gate must run as one copy.
- **Why:** once Memory is behind Gate, a Gate restart interrupts Memory too.
- **Done when:** a grant takes effect with no interruption, and one Gate copy can stop without failing calls.

### Step 6. Memory moves behind Gate

- **Law:** make Memory a node and end its hosted-service exception. This is a Foundation release, so it needs the founder's admission and its place in the release order.
- **Service:** add a Gate entrance beside the current one. Data and logic stay as they are.
- **Identity:** map the name Gate proves to the agent and namespaces Memory already knows. Every write must still name its author.
- **Move:** hooks first, then agent sessions. Keep the current connector until both work.
- **Done when:** a session searches and writes Memory through the SDK, and each record names the right agent.

### Step 7. Everything else

- Bring Command Center and Governance reads behind Gate, one at a time.
- Remove each separate connection only after its replacement is in use.

### Step 8. Chat apps (out of scope for now)

- ChatGPT and ordinary Claude chats cannot install the SDK or hold a key. The Memory connector keeps serving them.
- If they need more later, add a small MCP entrance to Gate that builds its tools from step 4. That needs no separate product.
- Manus may be able to run the SDK. Untested.

## 5. L9-Ops-MCP

- **Decision:** superseded. Nothing new is built on it, and no consumer is connected to it.
- **Why:** it was meant to be the one front door. Gate and the SDK already are.
- **Do not connect it as it stands.** Its memory tools bypass Memory, and callers choose their own trust level.
- **Kept in place** under the founder's rule not to delete code while the architecture settles. Archiving it is a separate founder decision.
- **Check before archiving:** a service definition for a Manus connector (`l9-ops.service`) still points at it. Whether it is running is unknown.

## 6. Risks

| Risk | Handling |
|---|---|
| Gate becomes critical to everything | Step 5 comes before Memory moves |
| A stolen key exposes everything granted to it | Small grants, one key per kind of caller, no delete rights for agents |
| All sessions of one agent share an identity | Accepted for now. Claims prevent accidental overwrites, not a hostile session |
| Each call takes about 0.7 seconds | Fine for deliberate use. Hooks need a time limit and must never block a session |

## 7. Decisions

**Made by the founder on December 25**

- State continuity comes before the Odoo query.
- Gate is the single door, and Memory becomes a standard service behind it.
- The Gate SDK is the only thing consumers install. Access is granted when each consumer is configured.
- L9-Ops-MCP is obsolete.

**Still open**

- When to lift the release hold. Steps 1 and 3 need merges; steps 2, 4, 5 and 6 need a Gate or Memory change to go live.
- Where the Memory law change sits in the Foundation release order.
- Whether to archive L9-Ops-MCP later.

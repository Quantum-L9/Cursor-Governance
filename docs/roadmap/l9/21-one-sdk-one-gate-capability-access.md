# 21 · L9 capability access roadmap v3.0

**One SDK, one key per kind of caller, one Gate.**
Every capability is a service behind Gate. Access is a grant, never an install.

- **Status:** founder-directed roadmap, published December 25, 2026. The architecture is settled; the steps are proposed. It authorizes no merge, release or deploy.
- **Replaces:** L9-Ops-MCP Renaissance v1.0 (December 5) and v2.0 (December 10) as the plan for giving agents access to L9.
- **For agents:** read "At a glance", then section 3, then the step you are working on. Section 6 lists mistakes already made once. File references were read on December 25, 2026; check current source before relying on them.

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

**Order:** steps 1, 2 and 3 run in sequence. Steps 4 and 5 can run alongside step 3. Step 6 waits for step 5. Step 7 comes last.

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

**Why the SDK never needs a capability update.** Its one application call is `GateClient.execute(action, payload, tenant, idempotency_key, timeout_ms)`. The payload is opaque to it: carried, never interpreted. The caller names an action and never a destination; Gate knows which service owns it. An SDK released before a capability existed can still call that capability.

**Who owns what**

| Concern | Owner |
|---|---|
| Building, signing and sending a request | `Quantum-L9/Gate_SDK` (package `constellation-node-sdk`) |
| Who may call what, and where it goes | `Quantum-L9/Constellation.Gate` |
| Meaning, data and rules of a capability | That capability's own service |
| When agents use a capability, and the commands they use | `Quantum-L9/Cursor-Governance` |
| Which kinds of product exist, and their obligations | `Quantum-L9/.github` |
| Running and deploying services | `Quantum-L9/l9-deploy` |

**Memory and State stay different.** State holds what is happening now: objective, decisions, unfinished work, next step. Memory holds what was learned and why. Memory is never a backup or a copy of State.

## 2. How it is operated

### Add a consumer

1. **Install the Gate SDK.** Pin the released version, as every other dependency is pinned.
2. **Create its key.** Use an ed25519 pair. The private key goes to Infisical and is bound in-process, never written to the environment, a file, chat or a log. Gate receives only the public half.
3. **Add its record to Gate's access policy.** Gate reads one JSON value, `L9_KEY_ALLOWED_ACTIONS_JSON`:

   ```json
   {
     "<key id>": {
       "node": "<caller name>",
       "kind": "consumer",
       "tenants": ["quantum-l9"],
       "actions": ["state.get", "state.create"]
     }
   }
   ```

   - `node` is the name this key proves. Gate refuses two keys that claim the same one.
   - `actions` is the whole grant. An action not listed is refused.
   - `principals` is optional. It lists other names the key may act for. Leave it out unless one is needed.
   - Use `consumer` for agents and applications. `worker` is for registered services.
   - The key's algorithm and public key are declared in Gate's verifying-key settings as well. In staging and production every verifying key must have a policy record.

4. **Restart Gate.** It reads this policy once, at startup, until step 5 is done.
5. **Confirm.** Ask Gate what the key holds, and compare it with what the founder chose:

   ```python
   receipt = await gate_client.activate(tenant="quantum-l9")
   # receipt.granted_actions   what this key may call
   # receipt.routable_actions  everything Gate can currently route
   ```

   Pass the tenant. The SDK's default is `l9`, and Gate answers 403 when the key is not approved for that tenant.

### Add a capability

1. **Build the service** as a node: its own runtime, a health check, and an adapter that exposes its actions through the Gate SDK.
2. **Declare its actions** in its `product-topology.yaml` under `interfaces.actions`. Each action names its request and result contract. Every action id starts with the owner's name, such as `state.` or `memory.`.
3. **Register the actions in Gate.** `register_node_actions.py generate` turns the topology into a committed document. It accepts only products whose kind is `node`. See `constellation-gate/docs/NODE_ACTION_REGISTRATION.md` in the Gate repository.
4. **Add the service's address and actions** to Gate's node registry. In staging and production that file is the topology; services cannot register themselves.
5. **Release and deploy Gate** so it routes the new actions.
6. **Grant the actions** to the chosen keys.

Consumers change nothing.

### Call a capability

```python
packet = await gate_client.execute(
    action="state.get",
    tenant="quantum-l9",
    payload={"contract_version": "1.0", "scope_ref": scope, "object_id": object_id},
    timeout_ms=20000,
)
result = dict(packet.payload)
```

- **Writes** also pass `idempotency_key`. For State it is the request's `operation_id`.
- **Omit empty optional fields.** Do not send them as `null`.
- **A refusal by Gate** raises an exception (HTTP 403). It means the key, tenant, name or action is not allowed.
- **A refusal by the service** comes back as a normal result with a status and reason. Check for it; the call itself succeeded.
- **A timeout is not a failure.** The write may have happened. Look the operation up with `state.operation.inspect` before sending it again, and reuse the same `operation_id`.

## 3. What was proven on December 25

All from one ordinary cloud session, against live State, using only the Gate SDK already installed there. No State code was loaded.

| Claim | Evidence |
|---|---|
| State works with no State code installed | 23 of 25 checks passed |
| Another process can recover the work | It read back the objective, decisions, unfinished work and next step |
| Gate publishes what a caller may use | 26 routable actions, 9 granted to the Claude Code key |
| Gate knows the real agent | It accepts `claude-code` for this key and refuses `cursor` |
| Access is enforced | Ungranted actions and another tenant were refused |
| Speed | About 0.7 seconds per call |

**The State checks in detail**

| Behaviour | Result |
|---|---|
| Create, read, update, read an old version | Worked |
| Repeat the same request | Returned the original receipt; nothing was duplicated |
| Create something that exists | Refused: `OBJECT_ALREADY_EXISTS` |
| Save over a newer version | Refused: `REVISION_CONFLICT`; the newer version was untouched |
| Invalid content, unknown format version | Refused: `INVALID_REQUEST`, `SCHEMA_DIGEST_MISMATCH` |
| Claim, renew, release | Worked |
| Second claim, or a write without the claim | Refused: `CLAIM_ACTIVE`, `CLAIM_REQUIRED`, `CLAIM_STALE_FENCE` |
| Events, acknowledgement, operation lookup | Worked |
| `state.list` and `state.history` | **Refused by Gate: not granted to this key** |
| `state.tombstone` | Refused by Gate: not granted, and it should stay that way |

**What the Claude Code key holds today:** `state.create`, `state.get`, `state.transition`, `state.claim`, `state.renew`, `state.release`, `state.events`, `state.ack`, `state.operation.inspect`.

**Not proven:** `state.list` and `state.history` themselves, behaviour under load, more than one Gate copy, Memory through Gate, and any of this from Cursor.

**Left behind by the test:** one labelled object, `gate-sdk-test-56bbe414`, in that session's own scope. The key cannot delete it. It is harmless and is not real work.

## 4. The steps in detail

### Step 1. Governance calls State through the SDK

**Outcome:** a normal session reaches State with nothing installed beyond the Gate SDK.

**Today**

- `ops/autonomy/cto_state_backend.py` already signs and sends through the Gate SDK. But `GateStatePort` also imports `l9_state.client` and `l9_state.models` from the private State package.
- That package comes from a private GitHub release, installed at session start by `ops/scripts/install_state_client.py`. The install failed at both starts of the December 25 session, because `Quantum-L9/l9-state` was not attached to it.
- When it is missing, State reports itself unavailable. Hooks print one line and carry on, so sessions silently leave no record.

**Change**

- Make `GateStatePort.call` send the action and payload straight to `GateClient.execute`.
- Keep `gate_client_overrides`. It already selects the key and binds it from Infisical.
- Keep everything in `CtoStateStore`: request building, content-derived operation ids, and reconciliation after an unknown outcome. The December 25 test ran that class unchanged over an SDK-only port.
- Take the package out of the call path. Leave the installer and its binding in the tree, unused, until the founder asks for their removal.

**What the private client was doing, so nothing is lost**

| It did | Replace with |
|---|---|
| Checked request formats before sending | Tests against the contract fixtures in `tests/ops/autonomy/fixtures/l9_state_contract` |
| Dropped empty optional fields | The same rule in the port |
| Passed `operation_id` as the idempotency key for writes | The same rule in the port; without it a retry is not protected at Gate |
| Parsed replies into typed objects | Read `status`, `code` and `reason_codes` from the reply |

**Watch for**

- Several tests replace or expect the private client: `test_cto_state_backend.py`, `test_cto_claims_state.py`, `test_planner_state.py`, `test_session_state.py`, `tests/ops/state/`. Keep what they assert; change how they reach State.
- CTO campaigns use the same backend. A mistake here affects claims and ledgers, not only session records.
- Open PR #2357 fixes other start problems: too short a time budget, missing repositories, a poor objective line. Those are still needed. The part that waits for the client to install becomes unnecessary. Settle that before either change merges.

**Done when:** a new session, with `l9-state` not attached, records itself in State at its very first start, and the CTO State tests still pass.

### Step 2. Grants and names

**Outcome:** agents can search State, and every record says which agent wrote it.

**Change A: grants.** Add `state.list` and `state.history` to the Claude Code key. Do not grant `state.tombstone` or `state.restore`. Gate must restart to pick this up.

**Change B: names.** Writes go out today with the tenant as a plain string, so State records the writer as `quantum-l9`. Send the full tenant context instead, using the name the key proves:

```python
tenant = {
    "org_id": "quantum-l9",
    "actor": "claude-code",
    "on_behalf_of": "claude-code",
    "originator": "claude-code",
}
```

The name must be exactly the key's `node`. The registry form `l9.actor-registry/global@1#claude-code` is refused.

**Check before switching names**

- **Claims.** State ties a claim to its holder's name and refuses anyone else (`CLAIM_HOLDER_MISMATCH`). A claim taken as `quantum-l9` cannot be used as `claude-code`. Switch when no claims are held, or let them expire first.
- **Inboxes.** State remembers how far each reader has read, by name. A new name may read old messages again. Handling them twice must be harmless.
- **`consumer_ref`.** List and event requests must carry the same name the caller proves. Change both together. `CtoStateStore` takes it from the port's `principal`.

**Cursor** has no State key yet. Give it its own when it needs State; never lend it Claude Code's.

**Done when:** Gate lists 11 actions for the key, `state.list` returns results, and a new receipt names `claude-code`.

### Step 3. Save, find and resume

**Outcome:** a new session continues earlier work without the founder explaining it.

**Owner:** the existing campaign L9-UNIVERSAL-AGENT-MEMORY-01, in its PR-3 and PR-4. Do not start another campaign. Its register is in PR #2357.

**Save**

- The session record already has fields for this: `next_action`, `unfinished_work`, `decisions`, `holds`, `blockers`. Nothing fills in the first three today; the hooks only carry them forward.
- The agent must write them, because a hook can see that a session ended but not what was decided. Save when a decision is made or a piece of work changes state, not only at the end. A session can stop without warning.
- An update replaces the whole record. Read it, change it, write it back with the version you read. If State reports a conflict, read again and redo the change. Never force it.
- The record format refuses unknown fields. A new field needs a format change that State must admit first.
- Keep out secrets, private reasoning and transcripts.

**Find**

- Today each session is filed under its own scope, `l9.session/<session id>`. A list request covers exactly one scope, so there is no way to ask for "all recent sessions".
- File work under a scope that can be known in advance, such as one per repository, with the session id as the object. The exact scope name is a design choice for the campaign. Settle it before many records exist.
- A session that covers several repositories needs a rule: file it under each, or under one main repository.
- `state.list` returns references, not contents. Read each candidate to see its objective and whether it is finished.
- **Do not find sessions through events.** Events are a queue. Once any Claude session acknowledges them, no other Claude session sees them. This happened in the December 25 test.

**Resume**

- Exactly one unfinished match: continue it, and say which record was used.
- Several matches: show the candidates and let the founder choose. Resuming the wrong work with confidence is the worst outcome.
- No match, or State unavailable: say so. Do not guess, and do not fall back to Memory as if it were the record.
- Take a claim before continuing, so two sessions do not continue the same work.
- Treat a recovered record as information, not permission. Holds still apply. Check live state before acting on anything it says.

**How agents use it:** one small command with a short skill, offering save, find, resume and claim. It holds no State logic of its own; it uses the backend from step 1.

**Done when:** all of these hold, three times in a row, on real work, in normal sessions:

- session A stops partway through;
- session B, started fresh, states A's objective, decisions, unfinished work and next step with no help;
- B names the exact record it used;
- with State unavailable, B says so and invents nothing.

### Step 4. Gate explains each action

**Outcome:** an agent can use a capability it has never seen.

**Today**

- `activate` returns action names. Gate's `/v1/capabilities` returns the action, its owner and a version. Neither says what an action does or what to send.
- The information already exists upstream. State's topology names a request and result contract for all 13 of its actions, and its repository holds the matching schemas.
- Gate's registration step reads that topology but keeps only the action names.

**Change**

- Carry a short description, the request format and the result format from the service's topology into Gate's registration document.
- Return them for the actions a key holds, and only those.
- Mark which actions change something, and which need an idempotency key.
- The service stays the author. Gate publishes a copy tied to the exact topology version, so a stale copy is detected.

**Watch for**

- CEG and EIE have no product topology in Gate; their actions are listed by hand. They need topologies, or stay undescribed for now.
- Gate deliberately keeps addresses and other internal details out of these replies. Keep it that way.

**Done when:** an agent given only the SDK, a key and Gate's reply makes a correct first call to an action it has never used.

### Step 5. Gate is safe to depend on

**Outcome:** changing a grant or losing one copy of Gate interrupts nobody.

**Today**

- The access policy and the service list are read once, at startup. Every grant or new capability means a restart.
- Retry protection is kept in the memory of one process. A restart loses it, and two copies would not share it. Gate therefore runs as one copy.

**Change**

- Apply policy changes without a restart. Check the new policy completely before using it, and keep the old one if it is invalid.
- Keep retry protection somewhere that survives a restart and is shared by all copies.
- Then run more than one copy.

**Watch for**

- Repeated-packet detection is lost on restart too. Fix both together.
- State protects its own writes by operation id, whatever Gate does. Not every service does. Check each one before relying on Gate's protection.
- Removing a grant must take effect as reliably as adding one.

**Done when:** a grant takes effect with no interruption, a removed grant is refused, and one Gate copy can stop during use without failing calls or repeating writes.

### Step 6. Memory moves behind Gate

**Outcome:** Memory is reached like every other capability, and its special case ends.

**Why it fits:** Memory is already deployed separately and called remotely. Only its entrance differs. L9 law excuses that difference with an exception that sets aside 20 obligations. Moving Memory lets the exception end.

**Change A: law, in `Quantum-L9/.github`**

- Current law forbids it: the hosted-service exception may not be used to gain Gate admission. See `semantics/product_kinds.yaml` and the October 14, 2026 amendment in ADR-011.
- Make Memory a `node` and retire the exception. Architecture rules and patterns that refer to it change too.
- This is a Foundation release. It needs the founder's admission and its place in the release order. No agent admits it.

**Change B: the service, in `Quantum-L9/l9-graphiti-memory`**

- Add a Gate entrance beside the existing one, calling the same `MemoryService`. Data and rules do not change.
- Declare the actions in a product topology. The existing operation names, such as `memory.search`, `memory.hydrate` and `memory.write_agent`, already have the right shape. Gate takes the prefix from the product id, so the id must produce `memory`.
- Start with search, hydrate, get and the ordinary agent write. Leave out delete, export and other administrative operations.

**Change C: identity**

- Memory decides who may read and write from its own sign-in. Behind Gate it must do so from the name Gate proves.
- Map each proven name to the agent and namespaces Memory already knows. Do not create a second permission system.
- Every write must still name its author. Hooks and agents have different rights today; keep that difference, which probably means separate keys.

**Change D: consumers**

- Move hooks first. They already run without the connector, so a problem is contained.
- Then move agent sessions. Keep the connector working until both are proven.
- Search and write must return the same results and receipts through either entrance. Prove that before switching.

**Watch for**

- Do not move Memory before step 5. A Gate restart would interrupt Memory for everyone.
- Each hop adds time. Session start already has a tight limit.
- The published Memory package contains the server code. Consumers stop needing it after this step, but versions already published stay public.

**Done when:** a session searches and writes Memory through the SDK, each record names the right agent, an ungranted key is refused, and hooks no longer use the old entrance.

### Step 7. Command Center and Governance

**Outcome:** agents hold one connection.

**Today:** each has its own MCP address and a shared token. A shared token proves the caller holds the token, not who the caller is.

**Change**

- Bring them behind Gate one at a time, starting with Command Center's two read-only operations.
- Command Center already reads State through Gate using only the SDK. Its `state_reader.py` is a working example of a hosted service doing this.
- Its web page and human login are separate and do not change.
- For Governance, list what its MCP offers and who uses it before moving anything.

**Done when:** agents use the replacement in real sessions. Only then remove the separate connection.

### Step 8. Chat apps (out of scope for now)

- ChatGPT and ordinary Claude chats cannot install the SDK or hold a key. The Memory connector keeps serving them, including after step 6.
- If they need more later, add a small MCP entrance to Gate that builds its tools from step 4. It needs real sign-in for each person, and it may not forward a person's login to other services; the MCP standard forbids that.
- It must hold no capability code. That needs no separate product.
- Manus may be able to run the SDK. Untested.

## 5. L9-Ops-MCP

- **Decision:** superseded. Nothing new is built on it, and no consumer is connected to it.
- **Why:** it was meant to be the one front door. Gate and the SDK already are.
- **Do not connect it as it stands.** Its memory tools bypass Memory, and callers choose their own trust level.
- **Kept in place** under the founder's rule not to delete code while the architecture settles. Archiving it is a separate founder decision.
- **Check before archiving:** a service definition for a Manus connector (`ops/systemd/l9-ops.service`) still points at it. Whether it is running is unknown.
- **Its two roadmaps** stay in the tree as history. Where they disagree with this document, this one applies.

## 6. Mistakes already made once

| Mistake | What is true |
|---|---|
| "State needs its own client package" | The Gate SDK alone is enough |
| "Attach `l9-state` to every session" | Not needed after step 1 |
| "Publish a small client for each capability" | No. One SDK, and no capability code in consumers |
| "Merged means available" | The State client binding was merged while sessions still could not install it. Test from a normal session |
| "Gate refuses to name the real agent" | It accepts the exact name the key proves, and nothing else |
| "Gate says 403, so the key has no access" | The tenant may simply be missing or wrong |
| "Use events to find other sessions" | Events disappear for everyone with the same name once acknowledged |
| "Recovered records mean agents learned something" | On December 25 all 28 session records loaded from Memory held the same default sentence |

## 7. Risks

| Risk | Handling |
|---|---|
| Gate becomes critical to everything | Step 5 comes before Memory moves |
| A stolen key exposes everything granted to it | Small grants, one key per kind of caller, no delete rights for agents |
| All sessions of one agent share an identity | Accepted for now. Claims prevent accidental overwrites, not a hostile session |
| Each call takes about 0.7 seconds | Fine for deliberate use. Hooks need a time limit and must never block a session |
| A service trusts Gate for more than Gate proves | Gate proves the key, tenant, name and action. The service still checks its own rules |

## 8. Decisions

**Made by the founder on December 25, 2026**

- State continuity comes before the Odoo query.
- Gate is the single door, and Memory becomes a standard service behind it. This was the original vision.
- The Gate SDK is the only thing consumers install. Access is granted when each consumer is configured.
- L9-Ops-MCP is obsolete.
- Releases are on hold, and no lanes are launched while strategy is being settled.

**Still open**

- When to lift the hold. Steps 1 and 3 need merges; steps 2, 4, 5 and 6 need a live change to Gate or Memory.
- Where the Memory law change sits in the Foundation release order.
- How session records are filed, so they can be found (step 3).
- Whether to archive L9-Ops-MCP later.

## 9. Words used here

| Word | Meaning |
|---|---|
| **Action** | One thing a service can do, such as `state.get` |
| **Claim** | A temporary hold on a piece of work, so two sessions do not both change it |
| **Consumer** | Anything that calls a capability: an agent session, a hook, a script, a service |
| **Grant** | An action listed for a key in Gate's policy |
| **Node** | A separately deployed service reached through Gate |
| **Product topology** | A service's own declaration of its actions and formats |
| **Scope** | The folder a State record is filed under |
| **Tenant** | The organization a call belongs to. Here, `quantum-l9` |

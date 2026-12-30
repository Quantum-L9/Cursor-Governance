# L-27: State continuity evidence matrix

Assignment L-27 of campaign `ADOPT-12-27`, measured 2026-12-30. Public repository: refs,
digests, codes and receipt ids only. Every test write went to `work.L27-*` and
`work.WITNESS-4` in the test campaign `L9-STATE-CAMPAIGN-CONTINUITY-01-WITNESS-B`.
`ADOPT-12-27` was read and never written.

| # | Point | Verdict |
|---|---|---|
| 1 | Exact campaign and decision identity, full digests | **proven** |
| 2 | Refusal of a different principal | **split**: Gate refuses an identity its key does not hold, proven. State refusing a second principal of the same tenant: **not proven, and by its contract it would not refuse** |
| 3 | Stale writer refused by State itself | **proven** |
| 4 | Retry after an unknown outcome writes once | **proven**, with an injected lost answer |
| 5 | Retention and scope | **split**: policy binding, retained revisions and scope separation proven. Expiry and erasure **not proven**: nothing runs them |
| 6 | Recovery after the agent's own container was replaced | **split**: the work comes back from State, proven. Coming back unaided: **false in the one case tried**, the new container had no State client |
| 7 | State client in a fresh child, and a launch that carries the campaign line | **proven for one child**; the client is not reliably present (point 6) |

## The running tuple

| Part | Evidence |
|---|---|
| State v0.1.3 | l9-deploy run `51704286195`, receipt `sha256:834a9b76494168675d8b09bca65d180ece602735d0028875ac41dcbf1f6eda25`, status PASS, commit `884c0750abdf09f0cc01e886ca66ac94c28e41fd`, image `ghcr.io/quantum-l9/l9-state@sha256:3df3731327417e9115c9847d6d2906f025513baf4f60439ad5c8f3bdab22ae75` |
| Gate 1.5.0 | l9-deploy run `52071885224`; its own `/v1/health` on 2026-12-30: `healthy`, `prod`, `1.5.0` |
| Cursor-Governance `main` | `724829ef550a4d68debb7bb8d15bc09594f68cfa`, in this session and in the child |
| Client | `l9-state` 0.1.3, `constellation-node-sdk` 1.4.0 |

Conformance run `52469732300` is not the deployed commit. It ran on
`d555829451a16b833dd17c6f462c7401cf60dee5`, whose `src/`, `contracts/` and `schemas/` equal
v0.1.3 and whose node SDK is 1.4.0 instead of 1.3.4. The run on the deployed commit itself is
`51703336012`: 78 of 78 cases in memory, 78 of 78 on MongoDB 9.0, and 38 passed with 2 skipped
in the MongoDB evidence files. "Conformance" below means that run. State does not report its
own version through Gate; its version rests on the receipt and on l9-deploy listing no later
State deploy as of 2026-12-30.

"Live" means [`l27-live-probe.py`](l27-live-probe.py) against the deployed State through Gate,
run `20261230T023636Z`. It calls the port below `CtoStateStore`, so a refusal is State's or
Gate's and not this client's.

## 1. Exact identity: proven

`l9.cto.campaign/ADOPT-12-27/campaign`, revision 13, active:

- state digest `2bd67128ddb46bb38a1a89505909bb96b306f9bee5cb471a961e9b88d262b847`
- schema digest `bf734e4a19f1c15bd678cb25a535d53309c1e82a901018a3d0d6e7ace885d45a`

The digest was recomputed from the payload that was read and is equal. Reading revision 13 by
number returned the same ref and payload, and the payload names the campaign. Decisions `AD-D1`
and `AD-D2` are inside it. A decision has no digest of its own: its identity is its id plus this
record's revision and digest.

## 2. A different principal: split

| Attempt | Answer | Who refused |
|---|---|---|
| Read as another tenant | HTTP 403 | Gate |
| Read as this tenant with another actor | HTTP 403 | Gate |
| Read events for a consumer that is not the caller | `SCOPE_FORBIDDEN` | State |

**What State enforces.** Tenants are isolated, and `consumer_ref` must be the caller. With no
`ScopeAuthorizationPort`, which the deployed node does not configure, its contract
(`STATE_OPERATION_SEMANTICS.yaml`, `authorization.base_policy_rule`) lets any principal of the
tenant perform every action in any scope of that tenant.

**What only the consumer enforces.** Every session signs as the one principal `quantum-l9`, so
State cannot tell sessions apart. That one session may not write over its successor
(`SUPERSEDED`, #2405) is a check in `session_state.py`. So is who owns a campaign or a lane.

**Smallest missing test:** one read and one write in the test campaign by a second principal of
the same tenant. It needs a second signing identity (owner: operator). If it must be refused,
State needs a scope authorization policy first (owner: l9-state).

## 3. Stale writer: proven

| Write | State's answer | Receipt |
|---|---|---|
| Old revision | `REVISION_CONFLICT` | `receipt.0cd0684dea734006a13227385d395582` |
| Current revision, wrong digest | `STATE_DIGEST_CONFLICT` | `receipt.a7b81053f6e44f599b1d34584b40f929` |
| A released claim's fence, after a newer claim | `CLAIM_STALE_FENCE` | `receipt.a2dc798e5ef14e009149b86e75270d1a` |
| No claim while another holds one | `CLAIM_REQUIRED` | `receipt.4ac53bf28ada4084986fc404074b586f` |

The record's ref was unchanged after all four. The two fences were 1 and 2. This covers a
writer that sends what it last read. A writer that re-reads first is current to State; stopping
that one is the consumer check in point 2.

## 4. Retry writes once: proven

| Case | Observed |
|---|---|
| Answer lost after State committed | client asked `state.operation.inspect`, sent nothing more; one revision added |
| Request lost before it was sent | inspect said not found, client sent it once; one revision added |
| Exact retry of a create four days old | the original receipt, `receipt.1b1ed401030f4563939f8c860e943b07` |
| That operation id with a changed body | `IDEMPOTENCY_COLLISION`; record unchanged |

The loss was injected in the client, not on the network. The client's reconciliation is #2235.

**Gate answers recent retries before State does.** Gate caches an answer for a day by tenant,
actor, action and key, without the payload. A retry inside that day got the first receipt back,
and so did a *changed* body under the same id, where State alone says `IDEMPOTENCY_COLLISION`.
That is Gate's documented behaviour (`docs/dispatch-semantics.md`, "Response cache"). The last
two rows therefore use an operation from 2026-12-26, past the cache. This client is not exposed:
its create and transition ids are digests of the whole request, and its other ids are new per
call. Another consumer that reuses an id would be told its changed write had committed.

## 5. Retention and scope: split

| Claim | Status |
|---|---|
| A record is bound to an admitted retention policy | proven: another policy digest got `RETENTION_POLICY_NOT_ADMITTED`, and nothing was created |
| A record is bound to an admitted schema | proven: `SCHEMA_DIGEST_MISMATCH`, and nothing was created |
| Earlier revisions stay readable | proven: revision 0 after later writes, and revision 0 of a four-day-old record |
| One scope's object or cursor is not usable in another | proven: `OBJECT_NOT_FOUND`, `CURSOR_SCOPE_MISMATCH` |
| Scope as a permission boundary inside the tenant | not provided (point 2) |
| Data expires or is erased on schedule | **not proven**: `RETENTION_LIFECYCLE.md` says no retention executor or scheduler is active and the policy decision interface is unresolved |

**Smallest missing test:** none until someone decides a retention period (owner: operator, then
l9-state). Until then records are kept.

## 6. The agent's own container replaced: split

One hosted session, `f853f949-7c45-5e5a-be53-ac9ecd0c25c7`, 2026-12-30. It wrote an open item and
a next step, was archived, and was unarchived after #2449 let the pool guard prove whose child it
is. The host gave it a new container. Its local marker directory was new, so nothing came from
the old disk.

| Step | Container | Observed |
|---|---|---|
| Before | `container_01KQkNfRytw2uJCYSQ2JEp5e` | `work.WITNESS-4` rev 1 written; `READY` |
| Resumed, 03:09Z | `container_01CjS2AhsQMuipUMULAZfRWi` | **no State client** (`release … has no readable asset`); hooks said `UNAVAILABLE`; `ready` = `PENDING`, exit 1; nothing written, nothing invented |
| Remedy the hook names, 03:11Z | same | read access to l9-state, then `install_state_client.py`: client 0.1.3 installed; still `PENDING` on the calls right after |
| Next prompt, 03:13Z | same | `HYDRATED` with the prompt: its own open item and next step returned; `READY`; no `bind` was run |

`work.WITNESS-4` is still rev 1, `aea4dad21e8e0f9cc3b2b12a05fc9aa0d2d5e4f0fd47fa0174b512167250541c`:
the replacement read what the first container committed. The session's own record went on from
rev 3 to rev 6, `20f813376837ceb7a5d201e4d7e94cde08db1751295724ea267f7d6547f24c3c`.

**What this proves.** State keeps the work through a container replacement, and the session gets
it back once it can reach State. Without State it says so and guesses nothing.

**What it does not prove.**

- Recovery without help. The missing client is seam S5. This session had been told not to repair
  it, so whether an agent left alone would follow the hook's instruction was not tested.
- Which source named the campaign. The resumed transcript still holds the launch prompt's
  `Campaign:` line. Recovery from State's own binding record alone is shown only with the local
  marker deleted (#2405).

The hook said it retries "on the next tool call". The code waited 30 seconds between tries
(`PENDING_RETRY_SECONDS`), so calls made sooner did nothing.

**Second case, with the S5 remedy in the launch prompt** (child
`4f26ad0c-33fa-5640-8fbc-ad3ae59d1a78`, launched with the changed prompt, hooks still those of
`main` `d6c38fa7`):

| Step | Container | Observed |
|---|---|---|
| Fresh launch | `container_01VeeaQ25zKRtx1qrEU3fPmH` | client present; `HYDRATED`, `READY`; the remedy was not run |
| Replaced, told only to continue its lane | `container_019ghNpbtqPkn2b2o6VMXiN7` | client missing; the child took read access and ran the installer by itself; client installed |
| The calls right after | same | still `PENDING`: the 30-second wait above |

The change that removes that wait after an install is in the hook, and a hosted session runs the
hooks of `main`. It is covered by a regression test and **not yet proven in a hosted session**.

**Smallest missing test:** after the hook change is on `main`, launch a new child, replace its
container, and tell it to continue; it passes if the first tool call after its own install says
`HYDRATED`. A new child, because both earlier ones now keep their l9-state access. Owner: this lane.
Removing the installer step altogether still needs the client wheel readable by a session whose
only source is Cursor-Governance (operator or l9-state).

## 7. A fresh child: proven once

Child `f853f949-…` was launched 2026-12-30 with `cto_mode.py launch-spec` from the workspace
that holds the test campaign, then `create_session`. Its brief had no `Campaign:` line;
`launch-spec` added it. Governance was its only source.

| Check | Observed |
|---|---|
| State client | `l9-state` 0.1.3 present before the first tool call; nobody installed it by hand |
| Binding | `HYDRATED … (binding: explicit, the launch prompt)`, delivered with the first prompt |
| `session_state.py ready` | `READY`; campaign rev 0 `69645db8dd35a26f8d3e9075c74bd37eb109136b1b8b19ce06cd2090f7aa48fe` |
| Checkpoint | `work.WITNESS-4` rev 1 committed |

This is the launch path `/lcto` uses, run by this lane's session and not by a session in `/lcto`
mode. The client is not reliably there: two of four children lacked it on 2026-12-26, and this same
child lacked it after its container was replaced (point 6). A second child had it at launch and lacked it after
its container was replaced. That is four of eight container starts.

**Smallest missing test:** the same start-up check on the next few children a `/lcto` CTO
launches for real work. Owner: that CTO.

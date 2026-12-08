# A3 — Identity-bound auditor contribution publication (SPEC)

Campaign `conformance-auditor-2026-12-08`, lane A3, CTO session
`session_01X2K62GWdheSYeusfD9UQQJ`. Builder session `session_01X2K62LPPVghdKyumpmzNSn`.
Base `origin/main` `ef1eff32403e01f8490ddbde895750726d7d42b4`.

Governing projection: `l9.projection/coding-agent-execution@1`, bundle `acbd296b0714`,
`Quantum-L9/.github` `aa10386465ed4945be11b1ce4c37678c8219fd39` (mode ACTIVE,
`ADMITTED_AND_CURRENT`). Cited source classes: `invariants` (L9-AUTH-001, L9-AUTH-002,
L9-MONOTONIC-001, L9-EVIDENCE-001, L9-UNKNOWN-001, L9-VALIDATION-001, L9-CORRECTNESS-001),
`contracts` (`l9.contract/authority-boundary@1`, `l9.contract/evidence-and-receipt@1`,
`l9.contract/unknown-and-degradation@1`), `authority_model` (`agent_must_not_self_expand_authority`).
Foundation identity and audit law read in the authority checkout at the same revision:
`semantics/invariants.yaml:192-211` (L9-IDENTITY-003..006), `semantics/invariants.yaml:359`
(L9-AUDIT-001), `semantics/contracts.yaml:1454` (`l9.contract/independent-audit@1`).

Status: **Q1–Q3 answered (master ruling CA-Q3, CTO ANSWER M-A3-5). Done in this lane: change classifier (`contribution_scope_reasons`), host observer (`environment/agents/adapters/claude-code/hooks/session_assignment_posttool.py` → `session_role.observe_assignment`, registered for `get_session|get_event` in both settings files) and reader (`session_role.assignment_decision`). Pending: the receipt-store protection in GATE-FX (M-A3-3) and `GATE A3` for the call sites in `first_publication_gate.py`, `open_pr_after_gate.sh` and `run_pr_gate.sh`.**

## 1. Problem, verified against `origin/main`

| Claim in the advisory source (PR #1608 head `3ac557e`) | Observed at `ef1eff3` |
|---|---|
| The ADR-0052 file-scope rule refuses a new file on an open PR | True for a raw `git push` only: `ops/autonomy/first_publication_gate.py:875-921` (`_scope_expanding_files`) and `:987-1004` (deny), called from the PreToolUse plane `ops/autonomy/local_execution_gate.py:762` |
| `make pr` enforces the same rule | **False.** `ops/scripts/open_pr_after_gate.sh:420` pushes `HEAD` to an open PR with no footprint check; no file under `ops/scripts/` or `ops/make/` calls `first_publication_gate` or computes a PR footprint (grep at `ef1eff3`). CANONICAL_LAW §6.2.10 (2026-10-04) item 2 is therefore enforced on one transport only |
| Placeholder-first is the standing workaround | True: `AGENTS.md:2750-2777` (Q14), issues #1484 and #1266 OPEN; #1431, #1521 CLOSED |
| The local gate would refuse an intentionally failing test | True for Governance workspaces: `ops/scripts/run_pr_gate.sh:865-900` runs the governance pytest registry for `ssot` / `ssot_checkout` kinds |

## 2. Identity qualification (the prerequisite)

Four dimensions must agree (source §4): identity (which execution instance), assignment (which
lane and responsibility), authorization (which effects), evidence (what is actually published).
Each candidate below was judged on one question: can a builder session in the same swarm
produce it?

| Candidate | Evidence | Builder can produce it? | Qualifies |
|---|---|---|---|
| `session_role.py` role record | `ops/autonomy/session_role.py:815-843` `_register` writes any role for the calling session with no authority check; `:15-18` declares records narrowing-only; `:907-914` `clear` removes the record | Yes: `register-auditor` | No |
| `L9-Session-Role: auditor` trailer / `l9-auditor-authored` marker | `session_role.py:77-81`; `trailer` (`:901-906`) prints it for any self-registered auditor | Yes | No |
| Host session id | `session_role.py:105-109` reads it from process environment | Yes (its own id) | No: identifies the instance, not the assignment |
| Runtime ActorIdentity / SurfaceIdentity | `ops/memory/agent_identity.py:295-335` resolves actor `claude-code`, surface `claude-code-web` from `CLAUDE_CODE_REMOTE` / `CLAUDE_CODE_ENTRYPOINT` | Yes: every swarm session resolves the same values | No: L9-IDENTITY-003 forbids surface identity as operation authorship; it carries no role or lane |
| `identity-attribution@1` projection | `governance/projection-bindings/identity-attribution.yaml:12-23` binds a bundle CG only verifies | n/a | No: a vocabulary of actor/surface kinds, not an instance assertion |
| Host env markers | `CLAUDE_CODE_CHILD_SESSION=1`, `L9_AGENT_ROLE=implementation-agent` in this session | Yes: identical in every child | No |
| Server session tags (`lane:`, `cto:`) | `get_session` on this session returns `tags: [campaign:conformance-auditor, cto:session_01X2K62GWdheSYeusfD9UQQJ, lane:A3]` | Yes: `set_session_tags` is in a child's toolset; `ops/autonomy/swarm_role_gate.py:75-91` denies it only to a *registered* child, and registration is self-cleared (`session_role.py:907-914`) | No |
| Host transcript turn origin | The ASSIGN turn in this session's transcript carries `origin.kind: task-notification`, `clientPlatform: claude_code_mcp_seed`, no sender | Transcript is a local file | No: names no sender |
| GitHub authorship | every swarm session pushes and comments as the same GitHub identity through the proxy | Yes | No |
| CTO pool record | `environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py` writes `$HOME/.l9/cto/pools/<cto>.json` with the launched role | No, but it lives in the **CTO's** container; a cloud child cannot read it | Not reachable |
| **Server `parent_session_id` + seed event** | `get_session` (this session): `parent_session_id: session_01X2K62GWdheSYeusfD9UQQJ`; `get_event` on the seed: `inbound_origin: mcp_create_session`, `created_at` = session creation, text `CTO ASSIGN A3 … Brief-Kind: builder …` | **No.** Both are written by the parent's `create_session`; no tool lets the child rewrite its parent or its seed event | **Yes, as evidence** |

### Finding

1. **Every locally held or session-writable marker is self-declared.** No role record, trailer,
   marker, digest, session id, environment marker, tag or GitHub artifact distinguishes an
   auditor from a builder under the same CTO. Granting the contribution effect on any of them
   would let a builder register itself as an auditor and gain write scope, which
   L9-AUTH-001 and `authority_model.agent_authority` (`agent_must_not_self_expand_authority`)
   forbid.
2. **Qualifying evidence exists server-side.** The pair (`parent_session_id`, seed event with
   `inbound_origin: mcp_create_session`) is written by the CTO's own `create_session` and is
   immutable to the child. The seed carries the CTO-authored assignment (`CTO ASSIGN <lane>`,
   `Brief-Kind:` per `ops/autonomy/cto_mode.py:20-38,74`).
3. **No sanctioned transport brings it to the effect-time decision today.** The only reader is
   the MCP tool surface (`get_session`, `get_event`) invoked by the model. A value the model
   relays into the gate is self-declared again (L9-IDENTITY-004: consume an assertion, do not
   re-derive from relayed evidence). No file in this repository reads the session API from a
   subprocess, and using the session's ingress credential for that is undocumented; it is not
   attempted.
4. **Chosen attestation (proposed, pending Q1).** A host PostToolUse observer, of the same kind
   as `swarm_pool_posttool.py`, records the *tool response* of the session's own
   `get_session` / `get_event` (host-supplied, not model-authored) as an
   `l9.session-assignment/v1` receipt: host session ids, `parent_session_id`, seed event uuid,
   `inbound_origin`, seed sha256, parsed lane, parsed `Brief-Kind`, the named lane PR
   (`<owner>/<repo>#<n>`), and the hook provenance (`hook_event_name`, `session_id`,
   `transcript_path`). The receipt store is write-protected against the model by
   `coding_agent_binding_gate.py`, the same pattern as `.l9/cto-mode/campaign.json`
   (`coding_agent_binding_gate.py:410`). This is the §6.2.13 pattern (host hook writes, gates
   protect the store, the reader validates provenance), and its strength is the same.
   The reader (`session_role.assignment_reasons`) trusts no receipt field: it re-reads the
   host-written transcript the receipt points at and requires (a) an assistant `tool_use` of
   `get_event` and the non-error `tool_result` answering it, whose event is the
   `mcp_create_session` seed with `Brief-Kind: auditor`, a `CTO ASSIGN` line and
   `Lane-PR: <owner>/<repo>#<n>`, digest-equal to the receipt; and (b) a `get_session` tool
   result whose `parent_session_id` is the CTO. (b) closes a builder that launches its own
   session with an auditor seed: that session's parent is the builder. The auditor launch
   brief must therefore carry a `Lane-PR:` line (A1 owns the launch shape).
   **Audit F1 (#1637 at `f6436d8`), fixed.** The reader takes neither the transcript path nor
   the remote id from the receipt. `session_role.host_transcript` derives this session's
   transcript from the host (`~/.claude/projects/*/<host session id>.jsonl`). It accepts
   exactly one match, resolved through symlinks and still inside the projects directory;
   none, several, or one that escapes is refused. The receipt's `remote_session_id` must
   equal the host's `remote_session_id()`. A builder-written JSONL file anywhere else is
   never read.
5. **Residual limits (stay explicit, L9-UNKNOWN-001).** (a) An assignment delivered later by
   `send_message` to an idle pool member is not a seed event; whether the server records its
   sender has not been observed, so only a seed-delivered auditor assignment qualifies until it
   is. (b) The auditor brief must name the lane PR, or the lane-to-PR binding is unknown and the
   decision denies.

## 3. Contribution-scope decision (Phase 2, one predicate, effect time)

One function in `ops/autonomy/session_role.py`, `contribution_decision(...)`, called by
`first_publication_gate._scope_expanding_files` before it reports expansion, and by the
publisher before every push attempt including the bounded-recover retry
(`open_pr_after_gate.sh` `_push_with_bounded_recover`). A path outside the PR footprint is
admitted only when **all** hold; anything unknown denies:

1. **Identity + assignment:** a live `l9.session-assignment/v1` receipt for the current host
   session with valid hook provenance, `Brief-Kind: auditor`, `parent_session_id` equal to the
   role record's `cto_session`, and a named PR equal to the open PR of the branch being pushed.
2. **Contribution confined to new tests:** every out-of-footprint path is *added* (git status
   `A` against the remote tip) and matches `tests/**/test_*.py` under a collected root. No
   out-of-footprint modify, delete or rename.
3. **No weakening:** none of the added or changed paths is `conftest.py`, `__init__.py` under a
   test root, `pytest.ini`, `pyproject.toml`, `setup.cfg`, `tox.ini`, `.github/workflows/**`, or
   a CI/requiredness or publication-policy file; an added test carries no `skip`, `skipif`,
   `xfail`, `collect_ignore`, `importorskip` or `pytestmark` that disables collection.
4. **Current coordinates:** the remote tip read at decision time equals the tip the diff was
   computed against; the push re-runs the decision after any fetch/merge, so a moved head is
   re-validated, never reused (L9-ADMISSION-001, L9-COORD-001).
5. **Implementation footprint untouched by the auditor:** in-footprint non-test paths changed
   by the auditor's outgoing commits are denied (the existing binding gate already confines
   auditor writes to test paths, `coding_agent_binding_gate.py:609-616`).

The decision only admits a publication. It confers no merge, verdict or readiness
(`l9.contract/independent-audit@1` `a_verdict_confers_no_merge_publication_admission_or_execution_authority`).

## 4. Expected-red

A contributed criterion that fails is `implementation REJECTED`, `criterion VALID`. The
publisher may carry it; CI stays red; no skip flag, no green status, no merge-gate waiver. In a
Governance workspace the local pytest stage (`run_pr_gate.sh:865-900`) would refuse it first;
changing that stage is outside this lane while #1599 edits the file (Q3).

## 5. Acceptance (tests, through the real entrypoints)

`tests/ops/autonomy/test_auditor_contribution_publication.py` drives
`first_publication_gate.first_publication_verdict` (the real PreToolUse entry) and the
publisher predicate against a real temporary git repository with a bare remote and a stubbed
GitHub REST layer for the PR file list:

| §10 witness | Expected |
|---|---|
| assigned auditor adds a new `tests/**/test_*.py` to its lane PR | admitted |
| builder with a self-written auditor role record and no receipt | denied |
| builder with a forged receipt lacking hook provenance | denied |
| valid auditor, receipt names another PR | denied |
| auditor adds a non-test file / modifies product code | denied |
| auditor adds `conftest.py` or `pytest.ini`, or a test with `pytest.mark.skip` | denied |
| remote tip moves between evaluation and push | re-evaluated; stale decision not reused |
| intentionally failing contributed test | admitted for publication; the test still fails (implementation REJECTED) |
| agent-generated approval presented as CTO/human authorization (M-A3-4): model-written receipt, relayed transcript line, self-posted comment read back, `send_message` relay, builder-launched seed, digest mismatch | refused (`tests/ops/autonomy/test_auditor_assignment_attestation.py`) |
| builder-forged transcript + receipt outside the host transcript location, a duplicate under another project, a symlink escaping the projects dir, a receipt naming another remote id (audit F1) | refused (`test_auditor_assignment_attestation.py`; auditor criterion in `test_auditor_assignment_attestation_audit.py`) |

Every existing test in `tests/ops/autonomy/test_auditor_authored_gate*.py` and the
first-publication gate tests passes unchanged.

## 6. CTO answers (CA-Q3, M-A3-5) and residual gaps

- **Q1 approved.** The observer records only from the tool response of this session's own
  `get_session` / `get_event`. Ownership is the hook payload's `session_id` plus the host's
  remote id for it (`CLAUDE_CODE_REMOTE_SESSION_ID`, in the hook process). A tool argument is
  compared against that, never used as the source. It records only an `mcp_create_session` seed
  carrying `Brief-Kind: auditor`, `CTO ASSIGN` and `Lane-PR:`, whose observed parent equals the
  session's registered CTO. The receipt binds session, parent, seed event uuid and seed sha256.
  `get_session` must be observed before `get_event`, or nothing is recorded.
- **Q2 approved.** The publisher check applies only to sessions that hold a receipt; builders see
  no change. The general footprint gap is filed as #1616 and not fixed here.
- **Q3 approved as scoped.** Expected-red applies only to a receipt-holding auditor publishing only
  newly admitted test files. A failure confined to those files is expected-red; nothing is marked
  green; CI stays red.

Residual gaps (L9-UNKNOWN-001; each denies, none is weakened):

1. **No fresh host response at effect time.** The publisher and the PreToolUse gate are
   subprocesses; neither can call `get_session` / `get_event`. The freshest sanctioned re-check
   is the host-written transcript: every read re-derives the seed and the parent from the
   recorded `tool_use` + `tool_result` pair. Seed and parent are immutable server-side, so the
   observation cannot go stale. The transcript and the receipt store are local files, though,
   and their integrity rests on the GATE-FX protection (M-A3-3).
2. **"Registered CTO" is checked as equality, not registration.** The child sees that the
   server parent equals the `cto_session` it registered under. Whether that parent holds a CTO
   role record cannot be read from the child's container (`$HOME/.l9/cto/roles` of the parent).
   Defence in depth: a parent that is a registered child is refused `create_session` by
   `swarm_role_gate.py:75-91`. An unregistered session that launches its own "auditor" passes the
   equality check only if the auditor registered under it, and is then its own CTO in
   everything this lane can observe. UNKNOWN; reported to the CTO.
3. **`send_message` ASSIGN does not qualify.** It is not a seed event (`inbound_origin` differs)
   and is never recorded. An auditor must be launched with its assignment as the
   `create_session` seed, and the seed must carry `Lane-PR:` (A1 owns the launch shape).

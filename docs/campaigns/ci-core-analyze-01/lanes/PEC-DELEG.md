# PEC-DELEG — what lands in PR #1635 (split)

Campaign `ci-core-analyze-01`. Builder lane, Quantum-L9/Cursor-Governance.
CTO ASSIGN 2026-12-08; master-ordered split (CTO DIRECTIVE, 2026-12-08).
Auditor: auditor-2.

## What this PR lands

Three deliverables that do not depend on the invocation-model change, each with
its own tests:

1. **DeepSeek route initialization**: one governed, idempotent writer of the
   host route file, bound through `capability_bind`, credential named only.
2. **CONTEXT7_API_KEY forwarding**: by name only into the PEC container; the
   stack-proof FAILs naming the cause when it is unbound.
3. **No synthesized invocation**: `ops/make/campaign.mk` no longer writes
   `L9_PE_OPERATOR_INVOCATION`. Under the current law (pre-CL16) the operator's
   own words are still required, so nothing synthesizes them.

## What it does not land

- The option (A) delegation grant (`delegate campaign <id>` receipt kind and
  chain checks) is withdrawn: CL15/CL16 superseded it. No grant kind, no chain
  check, and no change to `campaign_authority.py` or
  `operator_merge_instruction.py` is in this PR.
- The CL16 retirement of the invocation gate (`campaign_authority.py`, the law,
  profile and contract updates) and the `/l9-plan` handoff change (Q4) wait for
  a follow-up PR, cut after the operator authorizes CL16 directly in the
  builder's session. The host classifier refused that edit as "Undermining
  Oversight" on relayed authority alone.

## Chain map (as found at `origin/main` e01b2b6)

| Link | Where | What it does |
|---|---|---|
| Profile authority | `ops/autonomy/surface_profile.yaml:233,241` | `campaign_execution` block; `invocation_evidence_env: L9_PE_OPERATOR_INVOCATION` |
| Invocation reader | `environment/program-execution/scripts/campaign_authority.py:51,165-181` | `DEFAULT_INVOCATION_ENV`; `operator_invocation()` reads the operator's words from the caller's environment, refuses `OPERATOR_INVOCATION_REQUIRED` / `OPERATOR_INVOCATION_NOT_A_STATEMENT` |
| Invocation record | `campaign_authority.py:345` (`record_invocation`) | appends each run's invocation to `runtime/INVOCATION.json` |
| Runner admission | `environment/program-execution/scripts/run_campaign.py:7303-7317` | `admit_operator_invocation()` before any compile, write or execution |
| Container config | `environment/program-execution/container/pec-container.yaml:46,49,54` | route `host_path ~/.l9/pe/inference-route.json`, provider `claude-code-direct`, `invocation_env_name` |
| Container refusals | `environment/program-execution/container/pec_container.py` (was `:478-484`, `:503`) | `OPERATOR_INVOCATION_REQUIRED` when the variable is empty; `INFERENCE_ROUTE_FILE_MISSING` when the route file is absent |
| Make entry | `ops/make/program-execution.mk:193,207` | `pec-container` target; `DRY_RUN=1` adds `--dry-run`; exit 3 = BLOCKED |
| Route reader | `environment/program-execution/peer_execution/inference_route.py:43,47,122,178` | `L9_PE_INFERENCE_ROUTE`; only `DEEPSEEK_API_KEY`; `load_route`; `worker_environment` binds the value in-process |
| Credential binding | `ops/secrets/capability_bind.py:368,423` | `bind()` (value, in-process), `bind_status()` (name and source only) |
| Session role | `ops/autonomy/session_role.py:98-99,112,815-835` | records at `$HOME/.l9/cto/roles/<session>.json`, `L9_SESSION_ROLE_DIR` override, `remote_session_id`, `cto_session` |
| CTO reporting line | `session_role.py:764` (`register_cto`), `:721` (`recorded_instruction`) | a CTO that reports to a master; reparent needs a host-recorded instruction |
| Receipt store | `ops/autonomy/operator_merge_instruction.py:1883,1888` | `default_store_path` (hook writer), `account_store_path` (agent-run readers: password-database home, no override) |
| Corroboration | `operator_merge_instruction.py:2443,2531` | `transcript_corroborates`, `_bound_and_corroborated`: a human turn of the recording session's host transcript |
| Relay filter | `operator_merge_instruction.py:581,652` | `RELAY_MARKERS`, `sanitize_prompt`: a relayed turn is never an instruction |
| lcto-pec launch | `ops/autonomy/cto_mode.py:503-549`; `governance/lcto-pec-mode/MODE.yaml:56,93-101` | `launch-spec --role cto --mode lcto-pec`; worker model, route variable, credential name |

### Findings that shaped the lane

1. **The master's grant is not readable from CTO-PEC.** Every cloud session runs
   in its own container (`CLAUDE_CODE_CONTAINER_ID`). The host prompt hook writes
   receipts to that container's store. Inside a container the host exposes
   `CLAUDE_CODE_CHILD_SESSION=1` and `CLAUDE_CODE_REMOTE_SESSION_ID`, but no
   parent session id. Parentage and the master's transcript are reachable only
   through the remote-session API the agent calls, so a copy is agent-supplied
   evidence, the same class as a relayed quote. Raised as CTO-QUESTION Q1; made
   moot by the operator decisions CL15/CL16, so option (A) is not in this PR.
2. **Role records only narrow.** `session_role.py` says so (its docstring) and
   honours `L9_SESSION_ROLE_DIR`. A reader an agent runs must not take the role
   record from an environment-named directory (#1615 lesson).
3. **`ops/make/campaign.mk:41-43` synthesized an invocation**
   (`L9_PE_OPERATOR_INVOCATION="make campaign <plan>"`) when a plan path was given
   and the variable was empty, contrary to "the runner never writes it". Removed
   in this lane (CTO ANSWER Q3); see **Q3** below.
4. **Route write.** The host classifier refused a heredoc that hand-wrote the
   route file. Nothing governed wrote it.

## DeepSeek route initialization (separate deliverable)

CTO ANSWER 2026-12-08: route initialization is its own deliverable inside this
lane, with its own tests.

**Writer.** `environment/program-execution/container/route_init.py` is the one
writer of the host route file `pec-container.yaml` mounts
(`inference_route.host_path`, `~/.l9/pe/inference-route.json`). No agent
hand-writes it, and `pec_container.py` never writes it: an absent file is still
`INFERENCE_ROUTE_FILE_MISSING`, and the refusal names this command.

**Content.** The committed canonical document
`environment/program-execution/container/inference-route.json`
(schema `l9.pe-inference-route.v1`), serialized one fixed way
(`json.dumps(indent=2, sort_keys=True)` plus a newline). Only documented fields:
provider `claude-code-direct`, `ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`,
`ANTHROPIC_MODEL=deepseek-v4-pro[1m]`, credential `DEEPSEEK_API_KEY` delivered as
`ANTHROPIC_AUTH_TOKEN`, `clear_env [ANTHROPIC_API_KEY, CLAUDE_CODE_OAUTH_TOKEN]`,
and the flash model through the variables Claude Code's own documentation names
(CTO ANSWER Q2):

- `CLAUDE_CODE_SUBAGENT_MODEL=deepseek-flash[1m]`: "The default model for
  subagents, agent team teammates, and workflow agents that aren't assigned a
  model another way" (https://code.claude.com/docs/en/model-config;
  https://code.claude.com/docs/en/sub-agents, "Choose a model"). The docs note it
  does not change the built-in Explore and Plan subagents unless
  `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` (v2.1.257+); this route does not force it,
  and a sub-agent definition's own `model` still takes precedence.
- `ANTHROPIC_DEFAULT_HAIKU_MODEL=deepseek-flash[1m]`: "The model to use for
  `haiku`, or background functionality" (https://code.claude.com/docs/en/model-config).
  `ANTHROPIC_SMALL_FAST_MODEL` is documented only as deprecated in its favour, so
  it is not set.

Gap recorded: MODE.yaml reserves flash for *read-only recon* sub-agents. The
documented variable is the default for every sub-agent that names no model, so a
worker sub-agent that should run on v4-pro must name its model.

**Behaviour.**

| Step | Rule |
|---|---|
| Validate | The bytes are loaded by the worker's own reader (`inference_route.load_route`) before anything is written; an invalid document is `ROUTE_CANONICAL_INVALID`. |
| Bind | `capability_bind.bind_status(DEEPSEEK_API_KEY)`, which reports name and source only. Unbound is `ROUTE_CREDENTIAL_UNBOUND`, and nothing is written. |
| Idempotent | Identical bytes on disk are `unchanged` (no write). Absent is `written`, atomically (temporary file, then `os.replace`). |
| Diverged | A different file is never overwritten silently (`ROUTE_FILE_DIVERGED`). `--replace` rewrites it to the canonical bytes and reports `replaced`. |
| Check | `--check` reports `would_write` / `would_replace` and writes nothing. |
| Secret | The file, the report and the log name the credential and hold no value. |

Usage: `python3 environment/program-execution/container/route_init.py [--check] [--replace] [--target PATH]`.
Exit 0 written or unchanged, 3 refused.

**Tests** (`tests/environment/program-execution/test_pec_route_init.py`):
`test_route_init_is_idempotent_and_names_the_credential_only`,
`test_route_file_holds_no_secret_value`, `test_route_init_refuses_an_unbound_credential`,
`test_route_init_never_silently_overwrites_a_diverged_file`,
`test_route_init_check_writes_nothing`, `test_canonical_route_is_what_the_worker_reader_accepts`,
`test_binding_goes_through_capability_bind`,
`test_the_container_entrypoint_never_writes_the_route`,
`test_flash_model_is_set_through_the_documented_claude_code_variables`.

## CONTEXT7_API_KEY forwarding (separate deliverable)

CTO ANSWER 2026-12-08: the same discipline as `DEEPSEEK_API_KEY`.

| Rule | Where |
|---|---|
| `pec-container.yaml` `context7.credential_env_names: [CONTEXT7_API_KEY]` (schema: `pec-container.schema.json` `context7`, required) | config |
| `pec_container.py` forwards it as `--env CONTEXT7_API_KEY` (NAME only) when the caller's environment holds it, beside the proxy names; never `NAME=value`, never in `container_env`, the route file or the receipt | entrypoint |
| Inside the container, `context7_stack_proof.resolve_context7()` uses a forwarded key or binds it in-process from Infisical through `ops/secrets/capability_bind.py` (the forwarded machine identity); the value never enters `os.environ`, argv or the receipt | `environment/program-execution/scripts/context7_stack_proof.py:163-195` (unchanged) |
| Unbound: `_headers()` raises `CONTEXT7_API_KEY missing on the live stack-proof path (source=…)`; the stack-proof FAILs with that cause, never a skip | `context7_stack_proof.py:184-195` (unchanged, now pinned) |

Tests (`tests/environment/program-execution/test_pec_context7_forwarding.py`):
`test_config_names_the_key_and_carries_no_value`, `test_the_key_is_forwarded_by_name_only`,
`test_an_absent_key_is_not_forwarded`, `test_an_unbound_key_fails_the_stack_proof_by_name`.

## Q3: `make campaign` never writes the invocation

`ops/make/campaign.mk` no longer sets or exports `L9_PE_OPERATOR_INVOCATION`; its
header comment no longer calls the plan path the invocation. Tests
(`tests/environment/program-execution/test_campaign_mk_invocation.py`): no assignment
or export in the fragment, and the recipe passes an absent invocation through
unset (run with a stand-in interpreter).

What depended on the synthesis (origin: #1059, `b746903b`):

- `skills/l9-plan/SKILL.md:75` says "The command line is the operator invocation"
  and `skills/l9-plan/scripts/render_campaign_source.py:701` prints
  `make campaign <plan.md>` as the operator's `next` line. An operator who runs
  that line now also supplies their words
  (`L9_PE_OPERATOR_INVOCATION="<their words>" make campaign <plan.md>`); the bare
  line is refused `OPERATOR_INVOCATION_REQUIRED`. The handoff change (Q4) goes
  with the CL16 follow-up PR, not this one.
- Inside a PEC container `inner.sh` step 8 runs `make campaign`; the invocation is
  forwarded by name, so the container never relied on the synthesis.
- No test pinned the synthesis; `test_launchability.py:629,674,843,858` set the
  variable explicitly.

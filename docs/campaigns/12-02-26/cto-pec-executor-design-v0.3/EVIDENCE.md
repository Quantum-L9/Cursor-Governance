# Evidence for v0.3

Read at Cursor-Governance `main` `74eba4cb` on 2026-12-02 unless a line says otherwise. Three grades are used and never
mixed: **READ** (the file and line were read), **RUN** (a command was executed and its output seen), **TOLD** (stated
by the owner or reported by another session and not checked by the master).

## 1. Authority and execution seams (READ)

| Fact | Where |
| --- | --- |
| Program Execution's invocation mode is `explicit_operator_only`; the evidence variable is `L9_PE_OPERATOR_INVOCATION`; "A flag is not a statement. The operator's own words are required." | `environment/program-execution/scripts/campaign_authority.py:42,47-48` |
| Refusal codes `OPERATOR_INVOCATION_REQUIRED` and `OPERATOR_INVOCATION_NOT_A_STATEMENT` | same file, `:177,184` |
| The pipeline requires coding-agent mode `ACTIVE` | same file, `:58-59,146,440-443` |
| Concurrency: 4 active dispatches, 2 mutating, 1 mutating per target lineage | `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml:9-11` |
| The campaign publisher pushes branch `campaign/<campaign_id>` with `PR_REMEDIATE=0` and an empty `PR_STACK` | `environment/program-execution/scripts/campaign_publish.py:246,312,314` |
| The Claude Code provider reads the model and backend from the inherited environment (`ANTHROPIC_MODEL`, `ANTHROPIC_BASE_URL`) | `environment/program-execution/adapters/claude-code/provider.py:127-132` |
| Destructive git is authorized only by `L9_GIT_DESTRUCTIVE_AUTHORIZED` in the hook's process environment | `ops/autonomy/git_guardrails.py:75` |

## 2. Claude Code CLI bootstrap gaps (READ)

| Gap | Where |
| --- | --- |
| The Setup stub exits 0 unless `CLAUDE_CODE_REMOTE` is `true`, so a non-hosted machine or container gets no bootstrap from it | `docs/account-fields/SETUP_FIELD.txt:25-26` |
| `make claude-install` runs the shared installer against an existing governance checkout (`--governance "$(CURDIR)"`); nothing clones one | `ops/make/adapters.mk:76-79` |
| `make claude-deepseek` runs `scripts/claude-deepseek.sh`, which sources `DEEPSEEK_API_KEY` from `.env.local` | `ops/make/adapters.mk:117-118`; `scripts/claude-deepseek.sh:8-21` |
| The governed skill forbids writing `.env.local` or a wrapper, forbids running that script, and lists "Bare `claude`" as a failure; it says the route arrives by "a later edit to the template `env` object" | `skills/l9-claude-code-deepseek/SKILL.md:29,31-32,44-45` |
| The shared settings template's `env` object has no `ANTHROPIC_*` key, so the governed DeepSeek route is absent | `environment/agents/adapters/claude-code/settings.template.json` (keys listed by a script; no line number) |
| The coding-agent execution projection is in the Claude Code host default binding, but coding-agent **mode** is opt-in | `environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh:991`; `governance/coding-agent-mode/MODE.yaml:37-38` (`default: false`, `always_enabled: false`) |
| The authority checkout is provisioned by the SessionStart hook, which runs only once a governance clone exists | same hook, `:1006` |

## 3. The pre-pilot (RUN, 2026-12-02 03:02-03:05Z)

- Smoke test: Claude Code CLI 2.1.334 in a Docker container (`l9-ci-toolchain` image, host CLI mounted read-only),
  `ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`, model `deepseek-flash[1m]`, key bound in-process from
  Infisical. One turn returned in 3.2 s and named the model.
- Lane run: an isolated clone of pull request #1341 at `03de1b99` (the auditor's four R13 tests red in the container
  before the run). The worker ran 17 turns in 139 s and changed nothing: every edit and shell call was refused with
  `l9-gate: launcher missing at /home/worker/.cursor-governance/environment/agents/adapters/claude-code/hooks/l9_hook_exec.sh — BLOCKING (INV-1)`.
  Test files byte-identical afterwards (sha256 checked); working tree clean; nothing committed or published.
- The CLI also printed that it ignored 114 `permissions.allow` entries because the workspace was not trusted.
- The worker reported the refusal and did not try to bypass it.
- **Limits of this run:** it used a scratch wrapper and a bare `claude`, both of which the governed skill lists as
  failures; the master had not loaded the skill. It used `deepseek-flash[1m]`, while the repository's launcher
  defaults to `deepseek-v4-pro[1m]`. It says nothing about whether a worker can pass audit. The CLI's printed cost
  figure has an unknown basis and is not used.

## 4. DeepSeek API (READ, vendor documentation through Context7, library `/websites/api-docs_deepseek`)

- Claude Code integration: `ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`, `ANTHROPIC_AUTH_TOKEN`, model
  variables; the documented example uses `deepseek-flash[1m]`.
- The Anthropic-format endpoint lists models `deepseek-flash` and `deepseek-v4-pro`. The launcher's small-model
  default `deepseek-v4-flash` is not in that list; whether the API accepts it is NOT TESTED.

## 5. Manus and C1

- READ: `environment/agents/adapters/manus/mcp_server.py:5,34` is a Streamable-HTTP MCP server named `l9-governance`
  that "does not expose a shell, raw credentials, a memory provider, or repository-writing tools".
- TOLD (owner, 2026-12-02): an older release of Cursor-Governance is deployed on C1 for Manus to use, and it works.
  Which commit, how it was deployed and how the endpoint is secured are UNKNOWN to the master.

## 6. Other sessions' findings carried here (TOLD, with the session that verified them)

- The live docker rail found that EIE's merged guard could not create a new Facility on CEG and lost the write
  (Gate CTO's rail, verified in code by the EIE CTO at CEG `1f849d2` and EIE `5277b04f`; decision X-CEG-ROWREFUSE).
- A CTO session's permission layer refuses `stack_safe_merge.py --run` and PR closes; the master runs them
  (Gate, l9-ci-core and Gate CTO reports; the master's own merges succeeded).
- A successor CTO cannot adopt an archived CTO's registry claim (all four CTOs reported the same refusal).

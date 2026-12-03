# Evidence for v0.3

Read at Cursor-Governance `main` `74eba4cb` on 2026-12-02 unless a line says otherwise. Three grades are used and never
mixed: **READ** (the file and line were read), **RUN** (a command was executed and its output seen), **TOLD** (stated
by the owner or reported by another session and not checked by the master).

## 1. Authority and execution seams (READ)

| Fact | Where |
| --- | --- |
| Program Execution's invocation mode is `explicit_operator_only`; the evidence variable is `L9_PE_OPERATOR_INVOCATION`; "A flag is not a statement. The operator's own words are required." | `environment/program-execution/scripts/campaign_authority.py:42,47-48` |
| Refusal codes `OPERATOR_INVOCATION_REQUIRED` and `OPERATOR_INVOCATION_NOT_A_STATEMENT` | same file, `:177,184` |
| The run is refused unless the session's coding-agent mode reports `ACTIVE` (`if mode != MODE_ACTIVE`) | same file, `:58-59,456` |
| Concurrency: 4 active dispatches, 2 mutating, 1 mutating per target lineage | `environment/program-execution/registry/EXECUTION_CONCURRENCY_POLICY.yaml:9-11` |
| The campaign publisher pushes branch `campaign/<campaign_id>` with `PR_REMEDIATE=0` and an empty `PR_STACK` | `environment/program-execution/scripts/campaign_publish.py:246,312,314` |
| The Claude Code provider labels a run's model and backend from its own environment (`ANTHROPIC_MODEL` or `CLAUDE_MODEL`; `ANTHROPIC_BASE_URL`). How the worker subprocess's environment is built was not traced by the master; v0.2 ARCHITECTURE says the shared subprocess runner inherits the parent environment | `environment/program-execution/adapters/claude-code/provider.py:127-132` |
| The human authorization for destructive git, `L9_GIT_DESTRUCTIVE_AUTHORIZED`, is read from the gate's own process environment | `ops/autonomy/git_guardrails.py:75,579,618` |

## 2. Claude Code CLI bootstrap gaps (READ)

| Gap | Where |
| --- | --- |
| The Setup stub exits 0 unless `CLAUDE_CODE_REMOTE` is `true`, so a non-hosted machine or container gets no bootstrap from it | `docs/account-fields/SETUP_FIELD.txt:25-26` |
| `make claude-install` runs the shared installer against an existing governance checkout (`--governance "$(CURDIR)"`), and the installer "never clones governance" | `ops/make/adapters.mk:76-79`; `environment/agents/adapters/claude-code/install.sh:27` |
| `make claude-deepseek` runs `scripts/claude-deepseek.sh`, which sources `DEEPSEEK_API_KEY` from `.env.local` | `ops/make/adapters.mk:117-118`; `scripts/claude-deepseek.sh:8-21` |
| The governed skill forbids writing `.env.local` or a wrapper, forbids running that script, and lists "Bare `claude`" as a failure; it says the route arrives by "a later edit to the template `env` object" | `skills/l9-claude-code-deepseek/SKILL.md:29,31-32,44-45` |
| The shared settings template's `env` object has no `ANTHROPIC_*` key, so the governed DeepSeek route is absent | `environment/agents/adapters/claude-code/settings.template.json` (keys listed by a script; no line number) |
| The coding-agent execution projection is in the Claude Code host default binding, but coding-agent **mode** is opt-in | `environment/agents/adapters/claude-code/hooks/session_start_claude_governance.sh:991`; `governance/coding-agent-mode/MODE.yaml:37-38` (`default: false`, `always_enabled: false`) |
| The SessionStart hook provisions the authority checkout through `ops/scripts/ensure_authority_checkout.sh` and reports "provisioner unavailable" when that script is missing. Inference, not a cited line: the hook and the script live in the governance clone, so neither runs before a clone exists | same hook, `:1006-1010` |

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
- RUN, same day: the master's `cto_campaign.py decide` wrote its ledger locally and printed "registry mirror FAILED"
  for every repository (no claim to write to, or a claim owned by an archived CTO session).
- **Limits of this run:** it used a scratch wrapper and a bare `claude`, both of which the governed skill lists as
  failures; the master had not loaded the skill. It used `deepseek-flash[1m]`, while the repository's launcher
  defaults to `deepseek-v4-pro[1m]` and, for the small model, `deepseek-v4-flash` (`scripts/claude-deepseek.sh:33,36-37`). It says nothing about whether a worker can pass audit. The CLI's printed cost
  figure has an unknown basis and is not used.

## 4. DeepSeek API (READ, vendor documentation through Context7, library `/websites/api-docs_deepseek`)

- Claude Code integration: `ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`, `ANTHROPIC_AUTH_TOKEN`, model
  variables; the documented example uses `deepseek-flash[1m]`.
- The Anthropic-format endpoint lists models `deepseek-flash` and `deepseek-v4-pro`. The launcher's small-model
  default `deepseek-v4-flash` is not in that list; whether the API accepts it is NOT TESTED.

## 5. Manus and C1

- READ: `environment/agents/adapters/manus/mcp_server.py:2,5-6,34` is a Streamable-HTTP MCP server named
  `l9-governance` that "does not expose a shell, raw credentials, a memory provider, or repository-writing tools".
- TOLD (owner, 2026-12-02): an older release of Cursor-Governance is deployed on C1 for Manus to use, and it works.
  Which commit, how it was deployed and how the endpoint is secured are UNKNOWN to the master.

## 6. Other sessions' findings carried here (TOLD, with the session that verified them)

- The live docker rail found that EIE's merged guard could not create a new Facility on CEG and lost the write
  (Gate CTO's rail, verified in code by the EIE CTO at CEG `1f849d2` and EIE `5277b04f`; master ruling
  X-CEG-ROWREFUSE). READ by the master before merging EIE #473: its check runs (52 success, 0 failed) and the audit
  verdict posted on the pull request for the merged head.
- A CTO session's permission layer refuses `stack_safe_merge.py --run` and pull-request closes (reported by the Gate
  and l9-ci-core CTOs); RUN: the master's own merges and closes succeeded.
- A successor CTO cannot adopt an archived CTO's registry claim (the Gate, l9-ci-core and Cursor-Governance CTOs
  reported the refusal; the EIE handoff records the same).

## 7. The pre-pilot re-run through the governed path (RUN, 2026-12-03 02:19-02:28Z)

Container: `l9-ci-toolchain:core-cf4c06c3152a`, Claude Code CLI mounted read-only, Infisical machine identity passed
by name only (`-e L9_INFISICAL_CLIENT_ID -e L9_INFISICAL_CLIENT_SECRET`). No wrapper, no key file, no bare `claude`.

- **Bootstrap:** the single file `environment/agents/adapters/claude-code/cli/bootstrap.sh` cloned governance (pinned
  to the branch under test), ran the shared `install.sh` and provisioned the authority checkout
  (`AUTHORITY: PROVISIONED … main=d58d004`): rc=0 in 42 s. Launcher `hooks/l9_hook_exec.sh` and `.venv` present.
  Receipt `DEGRADED` for one component only: the gitleaks download is blocked by the sandbox egress (reported, not
  hidden). `settings`, `skills`, `rules`, `capabilities`, `memory`, `mcp` READY.
- **Probe:** `claude-code-direct` PASS with `route_host: api.deepseek.com`, `route_model: deepseek-v4-pro[1m]`,
  `route_credential: DEEPSEEK_API_KEY` bound from Infisical.
- **Lane:** `make campaign INTENT=<one-task activate seed> CAMPAIGN_UNTIL=execute`, coding-agent mode ACTIVE, the
  operator invocation set to the owner's HX-PREPILOT words. Stages `activate → blueprint → admit → bootstrap → arm →
  execute`, tasks 1/1 completed, 0 failed, 73 s end to end. Nothing published (`host_pr` empty).
- **Worker:** 6 turns, 51 s, 19,997 input + 74,880 cache-read + 2,185 output tokens (1,412 thinking), exit 0,
  validation `git diff --check` PASS. It changed only the declared path
  (`environment/program-execution/peer_execution/README.md`): a 16-line section on the worker environment
  fingerprint whose every claim matches `subprocess_runner.py` (master read it against the source). No `l9-gate`
  refusal; the 2026-12-02 `launcher missing` failure did not recur.
- **Local commit:** `commit_host_emit` ran (0.4 s). The commit SHA is UNKNOWN: the container was removed with the
  run, and only the program state directory was kept.
- **Pilot-only adjustment:** with governance pinned to a non-main branch, the clone had no `origin/main`, so the
  first attempt refused at `git worktree add … origin/main`. Governance lanes always base on `origin/main`
  (`run_campaign.py:838`); the re-run pointed the clone's origin at GitHub and fetched `main`, as a production
  clone of `main` already has. No code change.
- **Limits:** one docs lane; nothing here says a worker passes audit on code. Cost is not computed (DeepSeek's
  per-token price was not read).

# Program Execution container

One governed entrypoint that runs a Program Execution campaign inside a
container. It replaces the hand-written `outer.sh` / `inner.sh` pair every CTO
carried (lane L3-P2A, design pack C9:
`docs/campaigns/12-02-26/cto-pec-executor-design-v0.3/DESIGN.md`).

```bash
make -f ops/make/program-execution.mk PYTHON=.venv/bin/python pec-container \
  CAMPAIGN=<campaign source path> WS=<target repository checkout> \
  [WORKERS=<n>] [CONFIG=<path>] [DRY_RUN=1]
```

`ops/make/program-execution.mk` stays out of the root Make graph
(CANONICAL_LAW `PROGRAM_EXECUTION_REGISTERED_STAGE_V1`), so the target is
reached with `-f`, the same as every other `program-execution-*` target.
The master CTO decided this on 2026-12-03 (Q11): registering the target in
the root graph would need a CANONICAL_LAW amendment, so the entrypoint is the
`-f` form.

| File | Role |
| --- | --- |
| `pec-container.yaml` | Every setting. All values are non-secret. Credentials appear only as variable names. |
| `pec-container.schema.json` | Its schema. An unknown key or a wrong type refuses the run. |
| `pec_container.py` | Host side: validates settings, collects blockers, renders one `docker run`, follows it and writes the receipt. |
| `inner.sh` | The fixed in-container steps. See the next section. |
| `route_preflight.py` | Checks that the provider's route exists and its credential binds. Otherwise BLOCKED. |
| `campaign_preflight.py` | The E7 check: the authority checkout is non-shallow and holds every revision the campaign cites, and each commit-id `expected_revision` equals the workspace HEAD. Otherwise BLOCKED. |

## In-container steps

1. **Tools.** Every `runtime.required_commands` entry is on PATH (bash, git,
   make), plus Node when the target needs it. List only a tool the container
   calls and the image carries; a listed tool the image lacks blocks every run.
2. **Bootstrap.** `cli/bootstrap.sh`: governance clone-if-absent, the shared
   installer, and the authority checkout. Step 2b then checks every tool
   `make pr` needs.
3. **Authority.** `L9_AUTHORITY_ROOT` is exported only after bootstrap,
   because the provisioner skips when it is already set. Then
   `campaign_preflight.py` runs (E7).
4. **Coding-agent.** `coding_agent_mode.py on` must report ACTIVE.
5. **Route.** `route_preflight.py`.
6. **Toolchain (B1).** A validation venv at `toolchain.venv`, with the
   target's `python_packages` and every `requirements_files` entry present in
   WS. `L9_PE_PYTHON` points at it, because workers cannot `pip install`.
7. **Baseline (B3).** The target's `validation_command` runs once and is
   logged to `$HOME/pec-baseline-validation.log`. It is recorded, not a gate.
8. **Campaign.** `make campaign`.

## Settings by ledger item

- **Targets (B1, B3).** `targets` is chosen by the WS checkout's origin
  (`owner/name`), with `default` otherwise. Each target sets its Python
  packages, requirements files, validation command, and whether it needs
  Node. The host's Node install is mounted read-only when it does. An
  optional `pythonpath` names relative import roots (a `src` layout); it is
  exported as `PYTHONPATH` for the baseline and the campaign, and each
  validation resolves it inside its own task worktree.
  `Quantum-L9/l9-graphiti-memory` uses it, because that repository ships no
  requirements file and its tests import from `src`.
  An optional `installable: false` declares a target that is not an installable
  package (`Quantum-L9/l9-ci-core`). `pec.exec_env` then skips the editable
  install and validates with the toolchain interpreter, with the target's
  `pythonpath` roots on `PYTHONPATH`, resolved inside each task worktree. It
  arrives as `L9_PE_TARGET_INSTALLABLE` / `L9_PE_TARGET_PYTHONPATH`. A target
  that does not declare it is installed editable, and a failed install stays a
  named `ExecEnvError`. Validation runs either way.
- **Plumbing (B4).**
  - `--network host`; proxy and CA variables, including `UV_NATIVE_TLS=1`.
  - The Claude binary is mounted read-only.
  - HOME is a host directory under `runtime.run_root`, so worktrees outlive
    the container.
  - The worker's write scope stops at its own work (HX3, design C6). Only
    the target workspace and the run directory are writable. Inside the run
    directory, the governance clone and the authority checkout are re-mounted
    read-only. The one exception is the governance clone's `.venv`, which the
    installer builds and which gets its own writable mount. Bytecode writes are
    off (`PYTHONDONTWRITEBYTECODE=1`).
  - A rendered plan's Blueprint is mounted writable only if it neither is,
    sits inside, nor contains a governance tree (at any depth) or an authority
    checkout. Otherwise the run is BLOCKED (`RENDERED_PLAN_ARTIFACT_UNSAFE`).
  - The git identity and `safe.directory` are set through `GIT_*` variables;
    no git config file is written.
- **Surface (B5).** `L9_GOVERNANCE_SURFACE=claude-code`,
  `L9_PE_AGENT_REF=claude-code`, `L9_PE_SURFACE=claude-code-cli`,
  `CLAUDE_CODE_ENTRYPOINT=cli`, and `L9_PE_INFERENCE_ROUTE`.
  A requesting instruction (`invocation_record.instruction_env_names`:
  `L9_PE_INVOCATION_INSTRUCTION`, legacy `L9_PE_OPERATOR_INVOCATION`) is
  forwarded by name when the caller sets it, for the run's audit record only.
  Who invokes is not a gate (CL16): a run with none is not blocked.

- **Tools for `make pr` (H1).** `tools.make_pr_required` lists every tool
  `make pr` calls inside the container: bash, git, make, python3, uv, gh and
  gitleaks. The source is `ops/make/publish.mk` target `pr` and the scripts it
  runs. Each must be mounted, image-provided or bootstrap-provided, else BLOCKED
  before dispatch. gh and gitleaks are read-only mounts of host binaries whose
  reported version must equal Core's binary lock. Core owns both pins
  (l9-ci-core #438, vendored under `ops/config/vendor/l9-ci-core` and read by
  `ops/scripts/core_binary_lock.py`); each mount names its lock with
  `core_lock`, and no version is written in this directory. An unverifiable
  lock is `TOOL_LOCK_UNVERIFIED`. Inside the container, step 2b re-checks
  every tool on PATH. `GH_TOKEN` and `GITHUB_TOKEN` are forwarded by name only,
  and only when `campaign.until` is `pr`.

## Secrets

The Infisical machine identity, the proxy variables and any requesting
instruction are passed as `--env NAME`. The docker client reads
each value from the caller's environment, so no value appears in argv, the
settings, the receipt or the log. `DEEPSEEK_API_KEY` is never read on the host.
Inside the container the worker binds it in-process
(`peer_execution/inference_route.py`).

A missing route file, an unset machine identity or an unbindable key is
**BLOCKED** (exit 3). The run never falls back to the default (Anthropic)
backend.

## Receipt

Each run writes its own receipt,
`<WS>/.l9/pec-container/runs/<run id>/receipt.json` (`l9.pec-container.receipt/v1`),
where the run id is the container name. Parallel containers on one WS therefore
never overwrite each other's receipt (PEC-VELOCITY), and there is no shared
"latest" file. Resolve one run's receipt with
`pec_container.py receipt --workspace <WS> --run <run id>` (no `--run` lists every
run's receipt); inside the container `PEC_RUN_ID` and `PEC_RECEIPT` name the run
being executed and published. The receipt records:

- `container_id`, `container_name` and `status`: `dry_run`, `blocked`,
  `running`, `succeeded`, `failed`, `timeout` or `interrupted` (the runner was
  stopped by SIGTERM, SIGHUP or Ctrl-C and stopped its container first; Ctrl-C
  then re-raises KeyboardInterrupt);
- the campaign path and its sha256;
- the image, workers, budget, stage, blockers and exit code;
- `run_dir` and `program_worktrees`: where the campaign's commits land.

Program Execution never writes the target checkout in WS. For an existing
repository it clones the target into `<run_dir>/.l9/program-worktrees/<campaign_id>`
and commits verified tasks on `campaign/<campaign_id>` there. With
`until: execute`, read or fetch the results from that clone; WS is used only
for the preflight, toolchain and baseline steps.

The container is kept after it exits so it can be inspected. Remove it with
`docker rm <container_id>`.

## Host cap, resource floor and refill (PEC-VELOCITY)

Operator directive (2026-12-08): "increase container cap to 8 for higher velocity
and concurrent production using PEC - it's slower so running more containers
concurrently compensates for it's lack of coding speed - but the tortoise won the
race - so steady progress is the key - but don't let work that can be done sit in
que needlessly EVER".

- Every container carries the label `l9.pec-campaign=<run id>`. Under a host-wide
  launch lock (`~/.l9/pec-container/launch.lock`), just before `docker run`, the
  runner counts this host's running pec-campaign containers and refuses the launch
  past `campaign_host.max_concurrent_containers` (8) of
  `registry/EXECUTION_CONCURRENCY_POLICY.yaml` as `PEC_CONTAINER_CAP_REACHED`.
  An uncountable host is `PEC_CONTAINER_COUNT_UNKNOWN`.
- A launch is refused as `HOST_RESOURCE_FLOOR` while available memory or idle CPUs
  (CPU count minus the 1-minute load) are below `campaign_host.resource_floor`, and
  as `HOST_RESOURCE_UNKNOWN` when either cannot be measured. Every refusal is a
  named blocker in the run's receipt.
- A run launched from an /lcto-pec lane queue (`L9_PEC_QUEUE`, `L9_PEC_LANE`, set by
  `cto_campaign.py pec-fill`) refills the queue when its container exits
  (`pec_fill.py`, in this directory). Root reaches that module only through the
  `provides` key of `environment/contracts/autonomy/MANIFEST.yaml`, and only when
  `pec-fill` or `tick --pec-queue` is used. A launch the cap or floor refused returns
  its lane to the queue and refills nothing.

Per-container limits in `pec-container.yaml` are unchanged.

## Limits

- **`WORKERS`.** The runner enforces only `registry/EXECUTION_CONCURRENCY_POLICY.yaml`
  (`max_active_dispatches`). Any other value is refused
  (`WORKERS_NOT_ENFORCEABLE`) rather than silently ignored.
- **Image.** No Dockerfile is built. The image is `image.ref`, or else the
  governance docker sandbox image from its receipt
  (`python3 ops/scripts/docker_sandbox.py ensure`).
- **No patches.** The runner applies no patch to the governance clone. A run
  that needs one is a defect for its owning lane, not a runner step.

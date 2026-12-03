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

| File | Role |
| --- | --- |
| `pec-container.yaml` | Every setting. All values are non-secret. Credentials appear only as variable names. |
| `pec-container.schema.json` | Its schema. An unknown key or a wrong type refuses the run. |
| `pec_container.py` | Host side: validates settings, collects blockers, renders one `docker run`, follows it and writes the receipt. |
| `inner.sh` | In-container steps, fixed: `cli/bootstrap.sh` → coding-agent mode `on` (must be ACTIVE) → route preflight → `L9_PE_PYTHON` → `make campaign`. |
| `route_preflight.py` | Checks that the provider's route exists and its credential binds. Otherwise BLOCKED. |

## Secrets

The Infisical machine identity, the proxy variables and
`L9_PE_OPERATOR_INVOCATION` are passed as `--env NAME`. The docker client reads
each value from the caller's environment, so no value appears in argv, the
settings, the receipt or the log. `DEEPSEEK_API_KEY` is never read on the host.
Inside the container the worker binds it in-process
(`peer_execution/inference_route.py`).

A missing route file, an unset machine identity or an unbindable key is
**BLOCKED** (exit 3). The run never falls back to the default (Anthropic)
backend.

## Receipt

`<WS>/.l9/pec-container/receipt.json` (`l9.pec-container.receipt/v1`) records:

- `container_id`, `container_name` and `status`: `dry_run`, `blocked`,
  `running`, `succeeded`, `failed` or `timeout`;
- the campaign path and its sha256;
- the image, workers, budget, stage, blockers and exit code.

The container is kept after it exits so it can be inspected. Remove it with
`docker rm <container_id>`.

## Limits

- **`WORKERS`.** The runner enforces only `registry/EXECUTION_CONCURRENCY_POLICY.yaml`
  (`max_active_dispatches`). Any other value is refused
  (`WORKERS_NOT_ENFORCEABLE`) rather than silently ignored.
- **Image.** No Dockerfile is built. The image is `image.ref`, or else the
  governance docker sandbox image from its receipt
  (`python3 ops/scripts/docker_sandbox.py ensure`).
- **No patches.** The runner applies no patch to the governance clone. A run
  that needs one is a defect for its owning lane, not a runner step.

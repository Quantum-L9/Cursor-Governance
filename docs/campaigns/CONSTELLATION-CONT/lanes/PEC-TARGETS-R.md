# Lane PEC-TARGETS-R — remediate #1694: the WS mount is never the campaign's target, STACK_ON reaches the container, and four more targets

## EVIDENCE
- #1694 (`agent/claude-code/PEC-TARGETS-META-TOP`, audited head c49fc718) has the standing verdict AUDIT FAIL, comment 7533428869.
  - `build_plan` sets `TARGET_CHECKOUT=/workspace`, and `/workspace` is WS mounted writable.
  - inner.sh step 8 runs `make campaign`, which passes `--target-checkout` (`ops/make/campaign.mk`).
  - A rendered-plan campaign (`run_campaign._run_rendered_plan`) passes that path to `default_ensure_target_checkout` and treats it as its exclusive clone. A dirty tree is quarantined (renamed away) and a clean one is reset with `git checkout -B <default> origin/<default>`.
  - run_campaign's own `--target-checkout` help says the clone is "inspected read-only".
- CTO-TOP blocker. `run_campaign.campaign_stack_base` reads `STACK_ON` from the environment, but `pec_container.build_plan` never puts it into the container. A lane whose WS is on an open PR's branch is therefore isolated from origin/main, and its commit reverts the parent PR's files.
- Audit observation: `TARGET` was the raw origin owner/name, not the matched config key.

## SPEC
1. A container campaign never takes the writable WS mount as its exclusive target.
   - It does not move, reset or quarantine the operator's WS.
   - The architecture compile still receives `TARGET`.
   - Executable criterion: the auditor's `test_audit_container_campaign_never_takes_the_ws_mount_as_its_exclusive_target` (auditor commit 005fd5c9). It lands as the auditor's own commit through AUD-PATCH-ROUTE, applied with `git am`, and the builder never edits it. It passes, and the PR's own tests still pass.
2. STACK_ON forwarding. When `STACK_ON` is set on the host, it reaches the container environment, so the in-container campaign isolates from the stack base. When it is unset, nothing changes. Tests cover both directions.
3. Container targets for `Quantum-L9/l9-state`, `Quantum-L9/l9-semantic-compiler-engine`, `Quantum-L9/Enrichment.Inference.Engine` and `Quantum-L9/Cognitive.Engine.Graphs`.
   - Each is pinned from its own lock file at origin/main, including the dev extras its own gate needs: pytest-asyncio and pymongo for l9-state.
   - Each `validation_command` is that repository's documented local gate.
   - The schema test and `environment/program-execution/MANIFEST.json` are extended accordingly.
4. `TARGET` is the matched config key, not the raw origin casing.
5. Write paths are this spec (child PR only), plus `pec_container.py`, `pec-container.yaml`, `pec-container.schema.json`, `MANIFEST.json` and `tests/environment/program-execution/test_pec_meta_topology_targets.py`. `run_campaign.py` is not touched.

## Lane decisions

Recorded by the builder.

- **No TARGET_CHECKOUT at all.** The container no longer sets it.
  - A read-only mount would make the rendered-plan path fail on its exclusive-clone step.
  - A separate copy would be a new clone that run_campaign already creates itself (`program-worktrees/<id>`).
  - `TARGET` alone is what the in-container compile needs (`run_campaign` `target_override or os.environ["TARGET"]`).
  - The read-only grounding the compile took from WS (`existing_target_checkout`) is given up. The campaign keeps its own program worktree, as it did before c49fc718.
- **STACK_ON by value.** The host's `STACK_ON`, stripped, is written into the container env. It is not forwarded by name. It is non-secret, so it appears in the plan and the receipt.
  - `campaign_stack.parse_stack_on`, inside the container, stays its one validator. There is no second parser here.
  - A blank value sets nothing.
- **TARGET casing.** A configured target is passed as its config key. An origin with no configured target passes through as read.
- **Gate_SDK git source.** `constellation-node-sdk` is a git dependency in l9-state, EIE and CEG. The schema's `python_packages` now also admits exactly `git+https://github.com/Quantum-L9/<repo>.git@<40-hex>`.
  - This is the commit each repository's uv.lock resolved for tag `v1`: bc1c74c for l9-state, 5c1cfc2 for EIE and CEG.
  - A tag, a short id, a foreign owner, or the `name @ url` form (inner.sh splits on whitespace) is refused.
- **Pins per target.**
  - l9-state (uv.lock @354a177): runtime and `dev` extra from uv.lock. ruff, mypy and pytest come from its Core-stamped `requirements-ci.txt`, which is what its `make setup` installs.
  - l9-semantic-compiler-engine (@9294e4e): no uv.lock exists. Its own `requirements-ci.txt` supplies the toolchain. PyYAML 6.0.3 and jsonschema 4.26.0 are the versions those Core stubs are cut for, inside the pyproject ranges. setuptools and wheel use its build-system pins.
  - Enrichment.Inference.Engine (uv.lock @3763140): the project plus the `dev` and `ci` groups (the `full` profile). Extras are spelled as their locked members. ruff, mypy and pytest come from the Core consumer pins at the installer's CORE_REF ff4d6c9.
  - Cognitive.Engine.Graphs (uv.lock @d5493ec): the project plus the `dev`, `ci` and `tools` (yamllint) groups. uv comes from `tools/deps/uv-bootstrap.txt` because repo-validate runs `uv lock --check`. Core tool pins are at `v2`, which is ff4d6c9.
  - Transitive dependencies are not pinned and resolve at install time. This is the same limitation the audit noted for topology.
- **Validation.** Every new target's gate is `make validate && make check && make test`, the documented make-v1/v2 facade.
  - l9-state and the compiler default `PYTHON ?= python3`, so `PYTHON=python` makes them use the toolchain interpreter on PATH.
  - EIE and CEG resolve `python3` themselves when no `.venv` exists.
- **CEG install mode.** No `installable` declaration. `[tool.uv] package = false` is already detected by `exec_env._uv_package_disabled`. `test_pec_target_installable` also pins l9-ci-core as the only declared non-installable target.

## UNKNOWN
- Whether the container's Python satisfies EIE's and CEG's `requires-python <3.13`. NOT RUN in a container.
- Container egress to github.com for the Gate_SDK git pins and EIE's networked `validate_sdk_pin.py --verify-tag`. `git ls-remote` for Gate_SDK succeeded from the builder's session; the container was not tested.

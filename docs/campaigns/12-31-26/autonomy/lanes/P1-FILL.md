Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: P1-FILL
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance

# P1-FILL: move the PEC container fill out of root and break its load cycle

## CONTEXT
"PEC" means the whole Program Execution (PE) subsystem under `environment/program-execution/`. Law requires a one-way dependency: PE consumes root governance, root never needs PE. PE stays installed and must keep working: do not plan, propose or perform its removal.

Today `ops/autonomy/pec_fill.py` is a PE module living in root. It loads PE's `campaign_host.py` and `pec_container.py` by path, and `environment/program-execution/container/pec_container.py` loads `ops/autonomy/pec_fill.py` back: a cycle. `ops/autonomy/cto_campaign.py` imports it unconditionally at module load, so every ordinary `/lcto` session loads it. It serves two optional features only: `cto_campaign.py pec-fill` and `cto_campaign.py tick --pec-queue`.

The audit behind this is in the Dev-Pack zip in `docs/campaigns/12-31-26/autonomy/` on branch `docs/autonomy-grants-packs-12-31-26` (do not open L9-ROLE-GRANTS-Design-Pack.zip). Do not repeat it; re-check what you use against current origin/main.

## WRITE PATHS
- `ops/autonomy/pec_fill.py` (removed by the move)
- `environment/program-execution/container/pec_fill.py` (new location)
- `environment/program-execution/container/pec_container.py`
- `environment/program-execution/container/README.md`
- `ops/autonomy/consumer_registry.py` (new, small)
- `ops/autonomy/cto_campaign.py`
- `environment/contracts/autonomy/MANIFEST.yaml`
- `ops/scripts/validate_autonomy_contracts.py`
- `tests/ops/autonomy/test_pec_fill.py`, `tests/ops/autonomy/test_consumer_registry.py`, `tests/ops/autonomy/test_cto_lane_admission.py`
- `tests/environment/program-execution/test_pec_velocity.py`, `tests/environment/program-execution/test_pec_velocity_audit.py`
- `docs/campaigns/12-31-26/autonomy/lanes/P1-FILL.md` (this spec)
- PE manifest files that the existing generators rewrite because of the move, and `ops/config/python-contract.json` only where a moved test path must follow

Text that names the old path in `commands/lcto-pec.md`, `governance/cto-mode/MODE.yaml` and `governance/lcto-pec-mode/MODE.yaml` belongs to a later lane. List those lines in the pull request. If a test forces one of them to change now, that is a CTO-QUESTION.

## SPEC
Commit this brief as `docs/campaigns/12-31-26/autonomy/lanes/P1-FILL.md` in the same pull request.

- Move the module into the PE tree with its behaviour unchanged. PE's container then loads its own sibling, and the cycle is gone.
- Root reaches the two optional features through the existing consumer entry `program-execution-autonomy-consumer` in `environment/contracts/autonomy/MANIFEST.yaml`. Add one key there that names the module an optional consumer provides for a named root extension point. `ops/autonomy/consumer_registry.py` reads that key and loads the module when asked. Root code names the extension point, never a PE path.
- Keep the reader minimal: a function that returns the provider for an extension point or says it is unavailable. No plugin framework, no discovery scan, no hook, no startup check, no cache, no second registry. A later lane reuses it for the manifest generators, so take that shape into account but do not build that lane.
- The reader accepts only a path inside the governance clone that the tracked manifest names. It never takes a path from an environment variable, the workspace or an argument.
- `cto_campaign.py` loads the provider only when `pec-fill` or `--pec-queue` is used. When the provider is absent, `pec-fill` exits non-zero with one plain line that names the missing consumer and launches nothing; `tick --pec-queue` reports the queue as unavailable and finishes the rest of the tick. A `tick` without `--pec-queue` behaves exactly as today.
- Dependency status for a PEC queue still comes from the lane graph (ADR-0063). Do not add a second readiness source.
- Before moving it, find every loader and every name bound to the old path, including tests that load it by path.

Acceptance criteria:
- No Python file in `ops/autonomy/` names `pec_container`, `campaign_host` or a path under `environment/program-execution` for this feature, and importing `cto_campaign` loads no PE module. A test proves the second point.
- With PE present, the existing fill, halt, own-pull-request, lost-runner and container-exit tests pass with their assertions unchanged; only paths and import lines change.
- With PE absent, in a temporary copy of the needed files and never in a live checkout, `cto_campaign` imports, an ordinary `tick` works, `pec-fill` refuses honestly with no launch, and `tick --pec-queue` reports the queue unavailable and still prints the rest.
- A manifest entry that names a missing file, or a path outside the clone, is refused with a readable reason, each covered by a test.
- `validate_autonomy_contracts.py` passes with the consumer entry present and with it removed together with PE.
- The pull request names the revert point and says what a running `/lcto` or `/lcto-pec` session will notice after its governance clone updates.

## NON-GOALS
- Changing the fill algorithm, the container cap, halt semantics or anything about how PE launches workers.
- Grants, role checks, gates, hooks, `make pr`, `ops/scripts/run_pr_gate.sh`, `ops/scripts/open_pr_after_gate.sh`, `ops/config/merge-authority.json`, `CANONICAL_LAW.md`, `AGENTS.md`.
- The boundary guard test and its allowlist (`tests/ops/autonomy/test_root_pe_boundary.py`, `root_pe_boundary_allowlist.json`): lane P1-GUARD owns them. If it has merged when you publish, merge main into your branch and check your change passes it.

## PUBLISH
Run the targeted tests, commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Own the pull request until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the pull request number and head. Never merge.

## REPORT
Your first CTO-STATUS carries the coding-agent mode JSON. Do not change code before it says ACTIVE. The mode and any blocker come first; after that report blockers, questions and completion only.

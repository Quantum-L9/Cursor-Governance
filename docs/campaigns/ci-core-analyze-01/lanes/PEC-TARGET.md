# PEC-TARGET — a non-installable target verifies without an editable install

Campaign `ci-core-analyze-01`. Builder lane, one PR in
Quantum-L9/Cursor-Governance. Priority P1. CTO ASSIGN, 2026-12-08.

## Defect

CTO-PEC re-ran CI-LAT-6-SHADOW with a budget (container
`pec-campaign_source-20261208T034931Z-fa2e31`). The run finished inside its
budget, but `pec verify` refused it:

- `pec.exec_env` provisions a consumer task worktree with an editable install
  of the target (`_target_python` under `L9_PE_PYTHON`, `_consumer_project_python`
  otherwise).
- `Quantum-L9/l9-ci-core` is not an installable package. Its pyproject holds
  tool configuration plus a `dev` extra, and its tests run as
  `python -m unittest` over `tools/` and `tests/`.
- The build failed with ExecEnvError ("Failed to build ... when getting
  requirements to build editable"), exit 2, and nothing was committed.
- SINK-RETIRE-Q1 and F-JUDGE-1 target the same repository and would fail the
  same way.

## Does exec_env honour `pythonpath`? No.

`pythonpath` (the `l9-graphiti-memory` target) reaches `inner.sh`, which
exports it as `PYTHONPATH` for the baseline and the campaign. But
`exec_env._clean_environ` strips `PYTHONPATH` before every validation command,
by design (#1399). So it never reaches `pec verify` or a worker's validation,
and adding `pythonpath: [.]` alone could not fix the defect. This lane takes
the brief's step 2: an explicit declaration.

## Fix

| Piece | Where |
|---|---|
| A target may declare `installable: false`, a boolean added to the targets schema. | `environment/program-execution/container/pec-container.schema.json` |
| `Quantum-L9/l9-ci-core` target: `installable: false`, `pythonpath: [.]`, its own requirement files installed into the toolchain at run time (`requirements_files: [requirements-ci.txt, requirements-repo-runtime.txt]`, no `python_packages`), and no baseline `validation_command`, so lanes' declared validations verify. | `environment/program-execution/container/pec-container.yaml` |
| The container exports `L9_PE_TARGET_INSTALLABLE` (`true`/`false`) and `L9_PE_TARGET_PYTHONPATH`, next to `PEC_PYTHONPATH`. | `environment/program-execution/container/pec_container.py` (target-derived env entries only) |
| `target_installable()` refuses any value other than true or false. Declared `false` means no editable install: the toolchain interpreter is used, and the declared roots, resolved inside the task worktree, are set on `PYTHONPATH`. Each root must stay inside the worktree. Declared `false` without an `L9_PE_PYTHON` toolchain is a named ExecEnvError. | `core/.../scripts/pec/exec_env.py` |
| The worker gets the same `PYTHONPATH` through the existing `provider.worker_exec_environment`, which already forwards a resolved `PYTHONPATH`. | no change |
| The container README documents the declaration. | `environment/program-execution/container/README.md` |

There is no implicit fallback. When a target is unset or `true`, behaviour is
unchanged: an editable install, `PYTHONPATH` stripped, and a failed install is
a named `ExecEnvError` (#1399).

## Fence

- PEC-DELEG (#1635) edits `pec_container.py` at the plan, target-selection,
  receipt and provision hunks, and `pec-container.yaml` at `inference_route`.
- This lane adds three lines to the target-derived container env entries, one
  target in `targets:`, and one schema property after `node`. None of these
  overlap a #1635 hunk.
- The invocation, forwarding and credential blocks are untouched.
- `campaign_authority.py` is untouched.

## Acceptance (tests: `tests/environment/program-execution/test_pec_target_installable.py`)

1. **A non-installable target verifies with the lane's declared validations.**
   `python -m unittest discover` passes. The interpreter is the toolchain, and
   `PYTHONPATH` is the worktree root. No task venv is created. Roots resolve per
   worktree, and the worker receives the same `PYTHONPATH`.
2. **An installable target is unchanged** (declaration unset or `true`). It is
   installed editable into the exec-env venv, `UV_PROJECT_ENVIRONMENT` is set,
   and no `PYTHONPATH` is set even when one is declared.
3. **An undeclared, uninstallable target is a named failure**: `ExecEnvError`,
   "editable install of target 'pec-target-core' failed".
4. **Verification is never skipped.** A failing unittest gives FAIL. An empty
   run (zero tests) gives FAIL. An unreadable declaration, a root outside the
   worktree, and a declared target with no toolchain are each a named
   `ExecEnvError`.
5. The container declaration validates against the schema, and no other target
   changed its install mode.

## Evidence

- Targeted: the new file (17 tests), plus the PEC worker-environment,
  memory-target, worker-exec-env and exec_env suites: 158 passed.
- Full suite NOT RUN; CI runs it.
- PE manifests were regenerated with the owning generators;
  `validate_manifest.py` reports PASS.
- Witness after merge: CTO-PEC re-runs CI-LAT-6-SHADOW, and it must verify and
  commit.

## Toolchain for l9-ci-core (CTO ANSWER, 2026-12-08; read by the CTO on l9-ci-core main)

The target mirrors the repository's own setup instead of a copied list:

- `Repo.mk:34-36` `repo-setup` runs `pip install -r requirements-ci.txt`, then
  `-r requirements-repo-runtime.txt`.
- `requirements-ci.txt`: PyYAML==6.0.3, types-PyYAML==6.0.12.20260724. This
  matches `pyproject.toml:18-19`, `[project.optional-dependencies] dev`.
- `requirements-repo-runtime.txt`: jsonschema==4.26.0, mypy==2.3.0,
  ruff==0.16.1, types-jsonschema==4.26.0.20261006.

`inner.sh` step 6 installs each `requirements_files` entry from the target
checkout (`-r $PEC_WORKSPACE/<file>`), so the toolchain carries exactly the
repository's pins with no copy kept in PEC. All six are pinned with `==`, so
there is no unpinned-dependency finding. One caveat: `inner.sh` only prints
"skipped" when a listed file is absent. A future removal of either file would
show up as a missing import at validation, not at setup.

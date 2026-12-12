# CODING-AGENT-RUNTIME-ALIGN — classify the l9-coding-agent packaged files so runtime alignment passes

Lane: CODING-AGENT-RUNTIME-ALIGN (builder), 2026-12-11. Authority: CTO ASSIGN (founder refinement 07:0xZ, relayed by the
master), FIX-FIRST. The architecture is frozen and no PEC is involved. This is a pre-existing defect that lane ADM-CANONICAL-FORM
found and deferred. Coding-agent mode was ACTIVE: `l9.projection/coding-agent-execution@1` ADMITTED_AND_CURRENT, bundle
@acbd296b0714, authority origin/main @8dfbd788.

## Before (main @74a26ec0)

```text
$ .venv/bin/python skills/l9-coding-agent/scripts/validate_runtime_alignment.py
FAIL: lazy bootstrap validation failed: FAIL: unclassified packaged file: scripts/selector_parity.json | FAIL: unclassified packaged file: tests/fixtures/selector_evaluator/SOURCE.json | FAIL: unclassified packaged file: tests/fixtures/selector_evaluator/check_admission_closure.py.fixture | FAIL: unclassified packaged file: tests/test_selection_currency.py | FAIL: unclassified packaged file: tests/test_selection_partition.py
```

## Where the classification is read

- `skills/l9-coding-agent/scripts/validate_runtime_alignment.py:166-168` runs `scripts/validate_lazy_bootstrap.py` on the pack.
- `skills/l9-coding-agent/scripts/validate_lazy_bootstrap.py:144-155` takes the union of every list under
  `runtime/MANIFEST.yaml` `package_inventory`. It compares that set with every file under the pack, excluding `__pycache__` and
  `*.pyc`, then reports each file found but not listed as `unclassified packaged file` and each listed file that is missing as
  `inventory references missing file`.
- The class names are labels only. The validator reads `package_inventory` as one flat set (`:145-146`), and no class has
  behaviour of its own. The intake check at `:63-70` additionally requires the canonical binding verifier to appear in that set.
- `runtime/MANIFEST.yaml:188` states the composition invariant `every_packaged_file_is_classified_in_package_inventory`.
- No generator writes `package_inventory`. A search of `ops/`, `tools/` and `skills/` found no writer. The list is authored by
  hand, so it was edited by hand.

## Classification (explicit, no wildcard)

| File | Class | Precedent |
|---|---|---|
| `scripts/selector_parity.json` | `validation_scripts` | It is data that `scripts/verify_canonical_binding.py` loads at run time (`SELECTOR_PARITY_PATH`, `verify_canonical_binding.py:981`). That verifier is classified `validation_scripts` (`runtime/MANIFEST.yaml:130`), as is every other file under `scripts/` (`:127-130`). |
| `tests/test_selection_currency.py` | `validation_tests` | Neighbour: `tests/test_coding_agent_canonical_binding.py` is `validation_tests` (`runtime/MANIFEST.yaml:132`). |
| `tests/test_selection_partition.py` | `validation_tests` | Same neighbour (`:132`). |
| `tests/fixtures/selector_evaluator/SOURCE.json` | `validation_tests` | Test support data read only by the pack's tests (`tests/test_coding_agent_canonical_binding.py:168`). There is no fixture class. The fixture belongs with the tests that consume it, and a new class would only add a label with no behaviour. |
| `tests/fixtures/selector_evaluator/check_admission_closure.py.fixture` | `validation_tests` | Installed byte-identical by the tests (`tests/test_selection_currency.py:29`, `tests/test_selection_partition.py:30`, `tests/test_coding_agent_canonical_binding.py:171`). |

The five paths are listed one per line in `runtime/MANIFEST.yaml` `package_inventory`. The human-readable "File inventory" in
`skills/l9-coding-agent/MANIFEST.md` lists the same packaged files and lacked the same five, so it gains the same entries in
sorted order. No validator logic changed: `scripts/validate_lazy_bootstrap.py` and `scripts/validate_runtime_alignment.py` are
untouched.

## After (this branch)

```text
$ .venv/bin/python skills/l9-coding-agent/scripts/validate_runtime_alignment.py
PASS: l9-coding-agent 1.4.5 runtime alignment; 59 behavior cases; lazy bootstrap closed
$ .venv/bin/python skills/l9-coding-agent/scripts/validate_lazy_bootstrap.py skills/l9-coding-agent
PASS: lazy bootstrap closes 16 semantic owners and classifies 37 packaged files
```

## Tests

The command below passed 263 tests in 59.90s:

```text
$ .venv/bin/python -m pytest -q skills/l9-coding-agent/tests tests/skills/l9_coding_agent tests/test_coding_projection.py \
    tests/ops/scripts/test_skill_compiler_resource_refs.py \
    tests/skills/l9_global_architect/test_validate_runtime_alignment.py \
    tests/skills/l9_global_architect/test_architecture_intelligence_binding.py \
    tests/skills/l9_pr_audit/test_canonical_authority_binding.py \
    tests/ops/scripts/test_pr_ci_test_coverage.py tests/ops/scripts/test_required_ci_collects_all_tests.py
263 passed in 59.90s
```

No test pins `package_inventory` itself. The suites above cover the pack, every test that runs or references the pack's
validators, and the CI-collection guards.

An invocation note, to correct a false failure: `tests/skills/l9_global_architect/test_validate_runtime_alignment.py::test_registry_resolves_single_active_gar`
fails with `ModuleNotFoundError: No module named 'ops'` when the bare `.venv/bin/pytest` entry point runs it. It fails the same
way on unmodified main @74a26ec, because that entry point does not put the repository root on `sys.path`. Under
`python -m pytest` with the root on `PYTHONPATH`, the form CI uses (`Repo.mk:289`), it passes. That is not a defect in this lane or on main. The full suite was NOT RUN (gate);
CI is the record.

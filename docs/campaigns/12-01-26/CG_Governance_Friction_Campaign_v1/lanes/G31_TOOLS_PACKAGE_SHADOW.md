# Lane G31: The Manus adapter's `tools` package must not shadow the repository's `tools`

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G31` (TOOLS_PACKAGE_SHADOW), priority P1-HIGH,
  decision-free defect (CTO ASSIGN G31-AUDIT, 2026-12-01; takes priority over the G30 builder audit).
- Spec authored by the independent auditor (lane-g), red test first. The builder (lane-a) copies the
  test verbatim and writes the fix. The auditor does not write the fix.
- Base: `main` @ `78af226ffe492b14354934405a1b44a16f52a4a5`. Write: `Quantum-L9/Cursor-Governance` only, the paths under BUILDER WRITE
  PATHS.

## FINDING

The nightly full suite (`l9-lint-test.yml`, `run_python_test_suites.py --profile ci`) has concluded
`failure` on all 8 scheduled runs (2026-11-24, its first, through 2026-12-01). The latest, run
46594738875, job 142460956558, analysed here:
`48 failed, 8883 passed, 15 skipped, 6 warnings, 2 errors`. All 50 failing ids carry
`ModuleNotFoundError: No module named 'tools.authority'` (48 FAILED, plus 2 collection ERRORs for
`tests/test_canonical_identity_projection.py` and `tests/test_coding_projection.py`).

## CAUSE (confirmed on `78af226ffe492b14354934405a1b44a16f52a4a5`)

- `environment/agents/adapters/manus/tests/conftest.py:14-19` inserts the adapter root
  (`environment/agents/adapters/manus`) at `sys.path[0]` and runs `from tools.base import RuntimeContext`.
- The adapter's `tools/` is a **regular** package (`environment/agents/adapters/manus/tools/__init__.py`).
  The repository's `tools/` (holding `tools/authority/`) is a **namespace** package: it has no
  `__init__.py`.
- The import caches the adapter package as `sys.modules['tools']` for the rest of the pytest session.
  Every later `import tools.authority` resolves inside the adapter package and fails.
- Evidence, one interpreter with `PYTHONPATH` at the repository root: before the conftest's import,
  `tools.__path__` is `[<repo>/tools]` with no `__file__`. Afterwards,
  `sys.modules['tools'].__file__` is `environment/agents/adapters/manus/tools/__init__.py`, and
  `import tools.authority` raises `No module named 'tools.authority'`.
- Exact reproduction: one session, a Manus test first, then the ten affected modules in the nightly's
  collection order, gives `48 failed, 210 passed, 2 errors in 26.09s`. The 50 failing ids are **identical** to the nightly's 50
  (diffed id by id). Without the Manus test first, the same ten modules give `308 passed`.
- Why it is nightly-only: no pull-request job collects the Manus tests and those modules in one session
  (see G30). Under `-n auto`, each worker collects the whole tree, `environment/…` before `tests/…`, so
  the Manus conftest always loads first in every worker.

## TEST (verbatim: create `tests/ops/scripts/test_tools_package_not_shadowed.py`)

Inside `tests/ops/scripts`, so it runs in `make test-fast` on every pull request. Each case runs one
pytest session in a subprocess, the way the nightly root suite runs. It never runs `ops/scripts/tests`
as a directory.

```python
"""The repository's ``tools`` namespace package survives the Manus adapter tests (G31).

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G31): the nightly full suite has failed
every night since 2026-11-24 with 48 failed and 2 errors, all
``ModuleNotFoundError: No module named 'tools.authority'``. The Manus adapter's test conftest
puts the adapter root at ``sys.path[0]`` and imports its regular package ``tools``
(``environment/agents/adapters/manus/tools/__init__.py``). That module is cached as
``sys.modules['tools']`` for the rest of the pytest session, so every later
``import tools.authority`` (the repository's namespace package ``tools/``, which has no
``__init__.py``) resolves inside the Manus package and fails.

Each test runs one pytest session in a subprocess, the way the nightly root suite runs
(cwd and ``PYTHONPATH`` at the repository root): Manus tests first, then a consumer of
``tools.authority``. It never runs ``ops/scripts/tests`` as a directory.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MANUS_TESTS = "environment/agents/adapters/manus/tests"
SHADOW = "No module named 'tools.authority'"


def _session(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(REPO), "TESTING": "true"}
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_XDIST_WORKER", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:xdist", *args],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


def test_tools_authority_is_collectable_after_the_manus_tests() -> None:
    proc = _session("--collect-only", "-q", MANUS_TESTS, "tests/test_coding_projection.py")
    output = proc.stdout + proc.stderr
    assert SHADOW not in output, output[-4000:]
    assert proc.returncode == 0, output[-4000:]
    assert "tests/test_coding_projection.py::" in proc.stdout


def test_tools_authority_imports_in_a_test_run_after_a_manus_test() -> None:
    # A Manus test runs first in the same session; then a test that imports tools.authority
    # at call time (not only at collection) must still find the repository package.
    proc = _session(
        "-q",
        f"{MANUS_TESTS}/test_tools_binding.py",
        "tests/ops/scripts/test_ensure_authority_checkout.py",
    )
    output = proc.stdout + proc.stderr
    assert SHADOW not in output, output[-4000:]
    assert proc.returncode == 0, output[-4000:]


def test_the_repository_tools_package_is_a_namespace_package() -> None:
    # The shadow is possible only because the repository's tools/ has no __init__.py while
    # the Manus adapter's tools/ does. Pin the repository side so the fix stays in the adapter.
    assert (REPO / "tools" / "authority").is_dir()
    assert not (REPO / "tools" / "__init__.py").exists()
```

## RED OUTPUT on `78af226ffe492b14354934405a1b44a16f52a4a5`

Command: `.venv/bin/python -m pytest tests/ops/scripts/test_tools_package_not_shadowed.py -q -p no:cacheprovider --tb=short`

```text
E     ==================================== ERRORS ====================================
E     _______________ ERROR collecting tests/test_coding_projection.py _______________
E     ImportError while importing test module '/root/.l9/gov-worktrees/lane-g__g31-tools-shadow/tests/test_coding_projection.py'.
E     Hint: make sure your test modules/packages have valid Python names.
E     Traceback:
E     tests/test_coding_projection.py:28: in <module>
E         from ops.scripts import coding_projection_status as status  # noqa: E402
E         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E     ops/scripts/coding_projection_status.py:48: in <module>
E         from tools.authority.verify_coding_projection import (  # noqa: E402
E     E   ModuleNotFoundError: No module named 'tools.authority'
E     =========================== short test summary info ============================
E     ERROR tests/test_coding_projection.py
E     !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
E     178 tests collected, 1 error in 0.54s
E
E   assert "No module n...s.authority'" not in 'environment...r in 0.54s\n'
E
E     "No module named 'tools.authority'" is contained here:
E       undError: No module named 'tools.authority'
E       =========================== short test summary info ============================
E       ERROR tests/test_coding_projection.py
E       !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
    …
FAILED tests/ops/scripts/test_tools_package_not_shadowed.py::test_tools_authority_is_collectable_after_the_manus_tests
FAILED tests/ops/scripts/test_tools_package_not_shadowed.py::test_tools_authority_imports_in_a_test_run_after_a_manus_test
2 failed, 1 passed in 7.60s
```

## PROOF (master addendum): the ten modules after a Manus test, one session, nightly order

```bash
PYTHONPATH=$PWD TESTING=true .venv/bin/python -m pytest \
  environment/agents/adapters/manus/tests/test_tools_binding.py \
  tests/ops/autonomy/test_architect_mode.py \
  tests/ops/autonomy/test_coding_agent_binding_gate_swarm_child.py \
  tests/ops/autonomy/test_coding_agent_mode.py \
  tests/ops/autonomy/test_cto_mode.py \
  tests/ops/autonomy/test_host_binding.py \
  tests/ops/autonomy/test_planner_mode.py \
  tests/ops/scripts/test_ensure_authority_checkout.py \
  tests/test_canonical_identity_projection.py \
  tests/test_coding_projection.py \
  tests/test_operating_plane_v2_projection.py \
  -q -p no:cacheprovider -p no:xdist --continue-on-collection-errors
```

| tree | result | `No module named 'tools.authority'` |
|---|---|---|
| `main` @ `78af226f` | `48 failed, 210 passed, 2 errors in 26.09s` | 50 |
| the prototype fix below (auditor scratch, not published) | `314 passed in 39.87s` | 0 |

The auditor's re-audit of the builder's PR runs exactly this command at the builder's head and requires
0 `tools.authority` import errors, plus the test above green and the whole Manus suite green
(`environment/agents/adapters/manus/tests`, 178 passed and 55 subtests passed on `main`).

## PROPOSED FIX BOUNDARY (binding, master)

- **Write only:** the Manus adapter and its test conftest (`environment/agents/adapters/manus/**`),
  plus the new test above.
- **Never:** add `tools/__init__.py` to the repository (pinned by
  `test_the_repository_tools_package_is_a_namespace_package`); skip or deselect a test; touch an
  assertion; change the nightly runner or `ops/config/python-contract.json` to split or ignore the
  Manus suite.
- The fix is the builder's. Two shapes were checked in auditor scratch:
  - **(A) Conftest-only, verified green.** The conftest keeps the adapter's package but extends that
    package's `__path__` with the repository's `tools/`, so repository subpackages still resolve.
    Results: the G31 test 3 passed; the Manus suite 178 passed with 55 subtests; the proof `314 passed in 39.87s`.
    The prototype, for reference only: these lines are inserted in
    `environment/agents/adapters/manus/tests/conftest.py` directly after
    `from tools.base import RuntimeContext  # noqa: E402`:

    ```python
    # G31 prototype: the adapter's regular package `tools` is cached as sys.modules['tools'] for the
    # whole session; extend its search path with the repository's namespace package so
    # `tools.authority` (and every other repository subpackage) still resolves after these tests.
    import tools as _adapter_tools  # noqa: E402

    if str(REPO_ROOT / "tools") not in _adapter_tools.__path__:
        _adapter_tools.__path__.append(str(REPO_ROOT / "tools"))
    ```

  - **(B) Rename the adapter package**, for example `manus_tools`. This needs path strings changed in
    `contracts/tools.v1.yaml`, `mcp_server.py`, `infisical_mcp_server.py` and
    `validate_manus_adapter.py`. A plain rename left `test_tools_contracts.py::test_every_registry_module_exists`
    red (`tools/binding.py` missing). Any edit to a Manus test's expected paths would touch an
    assertion, which is out of bounds, so (B) needs the registry and test paths kept consistent
    without changing what a test asserts.

## BUILDER WRITE PATHS

- `tests/ops/scripts/test_tools_package_not_shadowed.py` (the test above, verbatim)
- `environment/agents/adapters/manus/**` (the fix)

## DONE

- The three tests above pass. The proof command shows 0 `tools.authority` errors. The Manus suite and
  the ten modules pass unchanged. `make pr` is green.
- The next nightly shows no `tools.authority` failure.
- The auditor re-audits the builder's PR at its exact head.

## NON-GOALS

- No change to the repository's `tools/` layout, the test runner, the suite registry or any assertion.

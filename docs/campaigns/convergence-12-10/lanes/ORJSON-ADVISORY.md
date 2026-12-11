# ORJSON-ADVISORY: clear the consumer canary's orjson advisories

Lane: builder. Repository: Quantum-L9/Cursor-Governance. Authority: master CTO,
cross-campaign defect routed to CG, 2026-12-11 02:39Z, FIX-FIRST. Architecture is
frozen and there is no PEC. This lane blocks l9-ci-core#537 (L26).

## Defect

The CG consumer canary (l9-ci-core job 149694550847) fails pip-audit on three
advisories against `orjson 3.11.9` in CG `uv.lock`:

| Advisory | Aliases | Defect | Affected range (OSV) |
|---|---|---|---|
| PYSEC-2026-4403 | CVE-2026-111182, GHSA-8w9h-qcf8-jg86 | `loads()` key-cache hash collision substitutes keys | 2.0.10 – 3.13.0 |
| PYSEC-2026-4405 | CVE-2026-111189, GHSA-xx49-6mph-j9xm | `loads()` use-after-free on a released memoryview | 3.5.0 – 3.13.0 |
| PYSEC-2026-4406 | CVE-2026-120506, GHSA-x24x-6cph-g679 | `dumps()` heap overflow closing nested arrays | 3.8.4 – 3.8.9, 3.10.6 – 3.13.0 |

OSV `last_affected` is 3.13.0, the latest orjson release on PyPI (read
2026-12-11). No orjson version is free of all three advisories.

## Evidence

**Import evidence.** langgraph is a runtime dependency (`pyproject.toml`
`langgraph>=0.2`, `langgraph-checkpoint-sqlite>=2.0`). CG imports
`langgraph.graph` (`workflows/dags/pr_train_dag.py:36`,
`workflows/dags/gmp/graph.py:7`, `workflows/harvest_deploy.py:73` and others),
`langgraph.graph.message` (`workflows/state.py:22`) and `langgraph.checkpoint.sqlite`
(`workflows/dags/_runtime/durable_checkpointer.py:14`). An import probe of exactly
those three modules on the base lock loaded `orjson`, `langgraph_sdk` and
`langsmith`. So orjson was loaded at runtime, not merely locked.

**Dependency path, before** (`uv tree --invert --package orjson`, base `c589e838`):

```
orjson v3.11.9
├── langgraph-sdk v0.4.6
│   └── langgraph v1.2.24
│       └── cursor-governance v2.0.0
└── langsmith v0.10.9
    └── langchain-core v1.5.0
        └── langgraph v1.2.24 / langgraph-checkpoint / langgraph-prebuilt / langgraph-sdk
```

Both edges are hard requirements, not extras: `langgraph-sdk 0.4.6` requires
`orjson` and imports it unconditionally (`langgraph_sdk/errors.py:8`,
`langgraph_sdk/sse.py:10`, its http transports). `langsmith 0.10.9` requires
`orjson; platform_python_implementation != 'PyPy'`. CG runs CPython. A narrower
langgraph requirement cannot drop them: every langgraph release depends on
langchain-core, and langchain-core depends on langsmith. A uv override that drops
orjson would break the unconditional `import orjson` in langgraph-sdk. That is
silent degradation (L9-DEGRADE-001), so it was rejected.

**Upstream fix.** Current upstream releases dropped orjson for `meteorjson`, the
patched fork Trail of Bits published alongside the advisories
(github.com/trailofbits/meteorjson, 3.13.0, uploaded 2026-12-09):

| Package | Latest | JSON requirement |
|---|---|---|
| langsmith | 0.16.12 | `meteorjson>=3.13.0; platform_python_implementation != "PyPy"` |
| langgraph-sdk | 0.4.16 | `meteorjson>=3.13.0` |

OSV returns no vulnerabilities for `meteorjson`. Its licence is
`MPL-2.0 AND (Apache-2.0 OR MIT)`, the same as orjson's, so the GPL/AGPL licence
audit is unaffected.

## Decision

Option (i), the preferred option: a resolution that removes orjson without
weakening anything.

```
uv lock --upgrade-package langsmith --upgrade-package langgraph-sdk
  Updated langgraph-sdk v0.4.6 -> v0.4.16
  Updated langsmith v0.10.9 -> v0.16.12
  Added meteorjson v3.13.0
  Removed orjson v3.11.9
```

Only `uv.lock` changes. `pyproject.toml` is untouched: its existing lower bounds
already admit these versions, and no override is added. No other package moved.
`httpx2`, which langsmith 0.16.12 now requires, was already in the base lock.

After the change, `uv tree --invert --package orjson` names no package. The same
import probe loads `langgraph_sdk` and `langsmith` but not `orjson`.

The orjson → meteorjson substitution is declared by the dependency owners,
langsmith and langgraph-sdk, in their own requirements. CG does not substitute it
(L9-COMPAT-001, `l9.contract/unknown-and-degradation@1`). CG's own claim covers
only the tests below. It does not claim semantic equivalence.

Option (ii), a narrow advisory exception, is therefore not used. It was also not
available in place. CG's `ops/scripts/run_pr_security.sh` passes no
`--ignore-vuln`, and Core's consumer pip-audit step (`.github/workflows/security.yml`
at l9-ci-core `c0e7cd53`) reads no consumer exception file. Core's only exceptions
file (`.github/actions/install-semgrep/audit-exceptions.yaml`) covers Core's own
toolchain audit. No file under `ops/config/` was touched, and no Core change is
needed.

## Verification

Canary audit, reproduced from Core `security.yml`: the whole lock exported, then
pip-audit 2.9.0 with `--no-deps`.

```
uv export --frozen --all-packages --no-emit-workspace --no-hashes \
  --format requirements.txt --all-groups --all-extras --output-file all.txt
pip-audit --desc off --no-deps -r all.txt     # via uvx --from pip-audit==2.9.0
```

| Lock | Verdict | Exit |
|---|---|---|
| before (`c589e838`) | `Found 3 known vulnerabilities in 1 package` — orjson 3.11.9 PYSEC-2026-4405, PYSEC-2026-4403, PYSEC-2026-4406 | 1 |
| after (this lane) | `No known vulnerabilities found` | 0 |

Runtime: `pytest -o pythonpath=. tests/workflows` on the lane venv, synced from the
new lock: `161 passed`. This covers the langgraph DAGs, the durable checkpointer
and its resume path.

No audit tooling was touched, so there are no audit-tooling tests to run. The full
suite is NOT RUN (gate). It belongs to CI.

Governing coordinates: coding-agent mode ACTIVE,
`l9.projection/coding-agent-execution@1`, bundle @acbd296b0714, authority checkout
`Quantum-L9/.github` @e2e0bab9.

## Residual risk

meteorjson is a new package from a new publisher in the closure. It replaces orjson
one for one. The publisher is the advisories' own reporter, and the source is
public. The licence is unchanged.

# Lane MEM-FOLLOW-DEPLOYED — campaign cg-consolidation-12-11

CTO: session_017xwbxvJ7QdzetnFhzKPGCJ. Copy of the CTO lane spec
(`.l9/cto-mode/lanes/MEM-FOLLOW-DEPLOYED.md` in the CTO workspace).

## Spec

Operator, typed in the master session on 2026-12-11 (verbatim): "that means you
and https://github.com/Quantum-L9/Cursor-Governance must be using the newest
memory on c1 without additional repinning - that which is on c1 is that which
should be used (newest) - that's why we release and deploy to enable
capabilities and unlock leverage - as it is unlocked it must be enabled and used
immediately".

- Declare `ops/config/memory-binding.json` a binding consumer of the CI binding
  engine's "deployed" source (l9-ci-core lane M-ASN-CI-29), so bump PRs arrive
  automatically when C1 deploys. Read the engine's consumer schema in
  Quantum-L9/l9-ci-core and use exactly its shape. If the "deployed" source
  hasn't landed there yet, report CTO-BLOCKER naming the l9-ci-core lane/PR and
  stage only what doesn't depend on it.
- runtime_binding: judge compatibility by contract_version
  (memory-control-plane/v1) against the live server. A package-version lag
  behind C1 is reported, never degrades or blocks, and triggers the bump.
  Tests: a lagging version with a matching contract yields "reported, not
  degraded"; a contract mismatch still fails closed.
- Don't touch the rules text (lane MEM-ON rewrites rules 03/87/98). Don't
  hand-pin a version (#2017 carries the one-off 3.4.8 bump).

## Findings

| Item | Evidence |
|---|---|
| Engine consumer shape | `Quantum-L9/l9-ci-core@e0b464a` `.l9/bindings.schema.json` (`l9.bindings/v1`, closed). `class` ∈ {library, deployed, contract}. `deployed` = "l9-deploy owns the environment; no pull request exists" (`tools/l9_bindings/model.py:197-299`): a deploy *target* that dispatches, the opposite direction of a source that bumps a consumer pin. No binding field names a deployment as the version source. |
| Existing consumer edge | `.l9/bindings.yaml` already declares `memory` as a `contract` binding on `Quantum-L9/l9-graphiti-memory` channel `v3` writing `ops/config/memory-binding.json` (`expected_package_version`, `release_evidence.package_version`, `source.ref`, `release_evidence.artifact_sha256`), proof `memory-cross-repo.yml`, `auto_pr: true`. It follows the newest *released* v3, not what C1 runs. |
| Deployed source | Landed in l9-ci-core #552 (`5158319`, lane CIA-BIND-FOLLOW-DEPLOYED, M-ASN-CI-29): optional `version_source: {kind: deployed-readiness, url, field, environment?}` on `library` and `contract` bindings, refused on `deployed`; the version resolves to tag `v<version>` in the channel; `plan|converge --event` reads an `l9.deployed.v1` payload (`.l9/deployed-event.schema.json`) on stdin, and the scheduled poll is the fallback. Unheld by CTO REMEDIATE #2020 (master M-NOT-CG-98). |
| Live C1 | `/healthz` reports `package_version` 3.4.7, `contract_version` memory-control-plane/v1 (2026-12-11T21:12Z): pin aligned. |

## Change (staged, independent of the engine)

- `ops/memory/runtime_binding.py`: `judge_live_server(manifest, healthz)` →
  `LiveServerCompatibility` with verdicts `aligned`, `lagging`
  (`bump_required`), `ahead`, `contract_mismatch` (fail closed), `unknown`
  (never compatible). Versions compare numerically.
- `ops/scripts/emit_claude_readiness.py`: one healthz GET feeds both
  `memory_service_version` and a new `memory_live_binding` observation. A lag
  stays READY and prints `bump_required`. A contract mismatch turns the service
  DEGRADED, and so memory_native_activation is never READY. A malformed contract
  is never echoed.

## Binding (after l9-ci-core #552)

`.l9/bindings.yaml` `memory` gains:

- `version_source: {kind: deployed-readiness, url: https://memory.quantumaipartners.com/readyz, field: package_version, environment: production}`.
- The coupled lock: `lock: uv.lock`, `package: l9-graphite-memory`, `refresh: python3 ops/scripts/memory_pin_refresh.py --package {package} --version {version} --lock {lock}`. The refresh moves the exact pins in `pyproject.toml` first, because `uv lock --upgrade-package` stays inside the project's own constraints. It then locks, and puts `pyproject.toml` back if the lock fails.
- `revision` also writes `release_evidence.memory_sha`, and `revision_note` writes `release_evidence.memory_tag` from `{tag}`.

Decisions:

- **The binding stays `contract`-class, not `library`.** Core allows `file` and `fields`, which are needed to rewrite `ops/config/memory-binding.json`, only on a contract binding. A library binding cannot carry the manifest. Core's own `docs/CONVERGENCE.md` example declares exactly this contract-class shape.
- **`environment: production`, as relayed.** Core's example uses `c1`. The value only narrows which `l9.deployed.v1` events select the binding, so it must match the environment l9-deploy sends.

Evidence: Core `python -m tools.l9_bindings validate` on this checkout prints `bindings: 1 declared for Quantum-L9/Cursor-Governance`. `plan` read `/readyz` → 3.4.8 and resolved tag `v3.4.8` in channel v3. It then stopped at the release-document GET (HTTP 403 from this session, which has no API access to l9-graphiti-memory; the engine's CI token has it).

## Tests

`tests/ops/memory/test_live_server_compatibility.py` (13) and five new cases in
`tests/ops/scripts/test_emit_claude_readiness.py`. They cover: a lagging version
with a matching contract is reported, not degraded; a contract mismatch fails
closed; an unreadable or unjudgeable service is UNKNOWN; and the receipt-level
behaviour.

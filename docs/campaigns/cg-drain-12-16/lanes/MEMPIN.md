# MEMPIN — 3.4.10 companion changes for #2174

Campaign: cg-drain-12-16. Master CTO: session_0144YsS2LFjbsxeV43XGghwv.
Decisions: DR4, DR13, DR17 item 2 ("No hand-pin").

## Objective

Make Cursor-Governance #2174 (binding engine: memory 3.4.8 -> 3.4.10, head
3ed56061, branch `l9/binding/memory/3.4.10`) green, through a stacked child PR
whose base is `l9/binding/memory/3.4.10`.

## Red checks at 3ed56061

- `Analyze (central Core)`: `make test` failed 3 tests:
  - `tests/ops/memory/test_agent_assertion.py::test_cursor_claude_cli_and_mobile_use_full_canonical_refs` — `assert '3.4.10' == '3.4.8'`
  - `tests/ops/memory/test_agent_assertion.py::test_missing_entrypoint_and_adapter_id_leave_surface_unknown` — `assert '3.4.10' == '3.4.8'`
  - `tests/ops/memory/test_canonical_epoch.py::test_epoch_matches_the_binding_manifest` — `assert '3.4.8' == '3.4.10'`
- `Exact-head memory lifecycle proof`:
  `##[error]expected artifact l9_graphite_memory-3.4.8-py3-none-any.whl was not built; got: l9_graphite_memory-3.4.10-py3-none-any.whl`

## Scope

Port from closed #2134 (`refs/pull/2134/head` = 8bb208be) only the non-pin
changes main lacks that the 3.4.10 pin needs for those two checks:

- 71101566 minus `ops/config/memory-binding.json` (the engine's pin file):
  the proof derives the wheel name from distribution + version and refuses a
  contradictory `package_version`; `memory-canonical-epoch.json` moves to
  3.4.10; tests read the pin from the binding instead of hardcoding it.
- af8aaf4e: the proof's MCP writes name `repository` and its reads assert the
  ADR-111 filter-and-report shape; `hosted_hook_transport` mirrors the bound
  read schemas.
- a275b1b6: the lifecycle-proof comment names the 3.4.10 pin.
- Amendment (CTO REMEDIATE #2182, MEMPIN-2): corrections to the
  `release_evidence` metadata in `ops/config/memory-binding.json` are permitted.
  Exactly these fields were edited: top-level `description`, `source.ref_note`,
  `release_evidence.description`, `release_evidence.memory_tag_object_sha`,
  `release_evidence.artifact`, `release_evidence.sdist`,
  `release_evidence.sdist_sha256`, `release_evidence.publish_run` and
  `release_evidence.build`. Pinned versions and digests are untouched
  (`expected_package_version`, `source.ref`, `release_evidence.memory_sha`,
  `release_evidence.memory_tag`, `release_evidence.package_version`,
  `release_evidence.artifact_sha256`). From gap (m) onward the binding engine
  derives these fields.

## Non-goals

No pin edits (`ops/config/memory-binding.json`, `pyproject.toml`, `uv.lock`),
no `memory_pin_refresh.py` rewrite, no rule, root-file or receipt-contract
prose changes: none of them is needed for either red check.

## Acceptance

With this child merged into #2174's branch, #2174's `Analyze (central Core)`
and `Exact-head memory lifecycle proof` pass, shown on the child PR's own CI.
Targeted memory tests pass. Full suite NOT RUN (gate).

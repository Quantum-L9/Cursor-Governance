# GMP-132

**Task:** Build scoped pytest performance plan
**Tier:** RUNTIME

## TODOs

- record-baseline:  REPLACE Record selected test counts, hook durations, and total gate duration for the six-file change before the repair.
- scope-pytest-suites:  REPLACE Make scoped pytest runs pass selected paths into every applicable pytest suite, with suite-relative path rewriting and unchanged command-sequence behavior.
- reconcile-owned-paths:  REPLACE Add tests/environment/program_execution to program-execution-fast-roots owned_paths and update the nightly coverage assertion.
- scope-precommit-hooks:  REPLACE Scope adr-identity and max-velocity to their inputs, and make tests-no-docs incremental on the publication path while keeping the full scan for full verification.
- map-precommit-tests:  REPLACE Add shell_owners mappings so pre-commit configuration changes select the catalog and hook-contract tests.
- verify-and-remeasure:  REPLACE Run the focused tests and remeasure selected counts, hook durations, and total gate duration for the six-file change.

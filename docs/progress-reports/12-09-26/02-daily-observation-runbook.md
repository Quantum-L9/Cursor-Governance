# Daily constellation observation — runbook (existing tools only)

This runbook produces the Topology delta that feeds the Executive Intelligence Brief. It adds no service, workflow or schedule. Topology's T-3 specification forbids adding a schedule there, so the cadence comes from an operator-owned Claude Code scheduled task.

**Inputs**
- The released pair, installed from release assets:
  - Meta-Injector v4.6.0 (`d2aa9e6`)
  - Topology v4.1.0 (`ec92dc8`): `l9-topology` from the v4.1.0 wheel, with `SHA256SUMS` verified
- The previous inventory: the last delivered `revision-inventory.json` under `Cursor-Governance/docs/progress-reports/<date>/first-light-ii/`.

**Steps** (the scripts in `process/` are the reference invocations; adjust the scratch root)

1. **Inventory.** Run `process/snapshot.py`. It records `git ls-remote HEAD` for every organization repository and fetches only heads that changed. A repository that is unreadable is recorded as `EMPTY_OR_UNREADABLE`. It is never treated as unchanged.
2. **Emit.** Run `process/emit_rmps.py` to produce Meta repository-model packets for changed repositories. Unchanged repositories reuse the previous packets, keyed by revision.
3. **Compile.**
   - `process/compile_parts.sh` runs `l9-topology compile-packet` per partition, using `process/partitions.json`.
   - `process/post_parts.sh` runs `validate-packet`, `render-report` (16 formats) and `verify-determinism`.
   - Stop and report if validation or determinism does not pass.
4. **Compare.**
   - Run `l9-topology query-claims --compare-bundle <previous packet>` per partition, then `process/summarize_diff.py`.
   - For each changed producer, run `l9-topology impact --direction downstream --resolution-aware`.
   - Run `process/analyze.py`, then `process/compare.py <previous analysis> <current analysis> <out>`.
5. **Deliver.** Add the delta YAML, comparison, inventory and receipts under `docs/progress-reports/<date>/` in Cursor-Governance, using `PR_REMEDIATE=0 make pr`.

**Truthfulness rules**
- A missing observation is reported as a gap and never as absence.
- Partitions without a determinism pass are reported as `PENDING` or `FAILED`.
- Known blind spots must be restated in every brief:
  - `.l9/meta-authority.yaml` writer pins
  - vendored `SOURCE.txt` lineage
  - `.l9/ci.json` org-CI declarations

**Retention limit.** Packets are 230–390 MB per partition and are not kept in the repository. There is no durable packet store, because Memory publication is blocked. Two kinds of comparison are therefore available:
- **Aggregate comparison** (`compare.py`) runs against the committed `analysis*.json`.
- **Claim-level comparison** (`query-claims --compare-bundle`) needs the previous packet. In a fresh session, rebuild that packet from the previous committed inventory (frozen revisions) before comparing, or report the claim-level diff as `NOT RUN`.

**Runtime observed (2026-12-09, this container):** about 15 minutes per partition for compile, render and determinism. Change-only emission completed in minutes for 12 changed repositories.

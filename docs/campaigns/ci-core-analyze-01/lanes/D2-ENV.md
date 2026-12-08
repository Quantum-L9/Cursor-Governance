# D2-ENV — Cloud environment realization (decision CL3=A)

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Issues: #1389, #931, #1184, #903, #1070.

## Ownership

| Concern | Owner | This repository's role |
|---|---|---|
| Environment realization (setup path, bootstrap) | Cursor-Governance | implements |
| Shared CI toolchain pins (gh, gitleaks binary locks) | Core (`Quantum-L9/l9-ci-core` #438, CORE-PINS) | consumes, never re-pins |
| Compiler coordinates | compiler release authority, recorded in the committed bundle locks | consumes, never re-pins |
| Network hosts, default repository set, `make pr` permission | operator (environment settings) | lists what it needs; changes nothing |

No new toolchain lock and no new bootstrap framework.

## Task

1. `ops/scripts/bootstrap_agent_environment.sh` and the setup path preinstall gitleaks and gh
   at Core's locked versions and digests, with no runtime download where avoidable.
2. Install the semantic compiler at the exact consumer pin.
3. Keep the hosted setup stub in sync with its canonical source, with a drift check.

## Acceptance criteria

- Bootstrap installs gitleaks and gh from Core's lock with digest verification and fails
  closed on mismatch (test).
- Compiler install uses the consumer pin (test).
- Setup stub drift is detected against its canonical source (test).

## Realization

- **Compiler (#931).** The consumer pin is the single `producer.revision` / `version` every
  `generated/governance/*/bundle.lock.json` records, the same field the trusted replay
  workflow installs from. `ops/scripts/semantic_compiler_pin.py` resolves it (none or several
  is an error), installs `git archive` of that commit from a session-attached checkout of the
  private `Quantum-L9/l9-semantic-compiler-engine` into `~/.local/share/l9-semantic-compiler/<pin>`,
  writes the install receipt last, and links `l9-semantic-compiler` into `~/.local/bin`.
  `check` fails when the linked compiler is absent or off-pin. The bootstrap installs when a
  checkout is attached, reports an absent compiler without counting it, and counts a failed or
  off-pin install as DEGRADED. Tests: `tests/ops/scripts/test_semantic_compiler_pin.py`.
- **Stub drift (#903).** Static drift between the stub and the pasted field text was already
  checked (`test_setup_field_render.py`), and the live check compares the session's
  `L9_STUB_REVISION` with the stub's. The gap: a stub body change without a revision bump read
  as "same". `verify_account_env.STUB_REVISION_CHECKSUMS` binds each released revision to its
  bytes, and `stub_body_drift()` fails otherwise. Tests:
  `environment/agents/adapters/claude-code/tests/test_setup_stub_revision_drift.py`.
- **gitleaks / gh (#1389).** Core's `gh-2.106.1.json` and `gitleaks-8.24.3.json` locks
  (#438) are vendored byte for byte at Core main `f750d4bb` under
  `ops/config/vendor/l9-ci-core/binary-locks/`, with commit, path and sha256 in
  `ops/config/core-binary-locks.source.json`. `ops/scripts/core_binary_lock.py` (stdlib only)
  is the one reader: it verifies the vendored bytes, installs only an asset whose sha256 is the
  lock's, discards a mismatching asset with nothing installed, and keeps a verified asset cached
  so the cached cloud environment downloads once and sessions install offline. The setup path
  (replacing the apt `gh` install), the shared bootstrap (replacing the unverified gitleaks
  download and `GITLEAKS_PIN`) and `run_pr_security.sh` all read it. An off-lock binary is
  DEGRADED. Tests: `tests/ops/scripts/test_core_binary_lock.py`.

## PEC container (CTO answer D15, folded into this lane)

- `pec-container.yaml` carried gh `2.89.0` and gitleaks `8.24.3` as its own pins. Each mount
  now names its Core lock (`core_lock`); `pec_container.py` reads the version through
  `core_binary_lock.py`, and an unverifiable lock blocks as `TOOL_LOCK_UNVERIFIED` before
  dispatch. No version literal remains in the PEC directory.
- `environment/program-execution/container/prove_make_pr.sh` runs a real governed
  `OPEN_PR=0 PR_REMEDIATE=0 make pr` in the PEC image with the Core-locked tools mounted
  read-only at `/opt/l9-tools/bin`, as the PEC plan mounts them. Results are in the PR body.
- Negative tests (`tests/environment/program-execution/test_pec_make_pr_negatives.py`): a
  missing locked tool stops before any container; an altered lock refuses the plan; a `make
  pr` refusal is the run's result; a refused L4 release never reaches `make pr`. An expired
  task lease is already refused at dispatch (`test_pec_lease_cap.py`); the `pr` stage holds no
  lease check of its own (raised to the CTO).

## Operator-only environment settings this lane needs

| Setting | Need | Issue |
|---|---|---|
| Default repository set | add `Quantum-L9/l9-semantic-compiler-engine` (read) so the setup path can install the compiler at the pin | #931 |
| Default repository set | add `Quantum-L9/l9-ci-core` so the Core-served required check can be diagnosed without a mid-session `add_repo` | #1184 |
| Permissions | allow `make pr` / `l9 pr` in the governance workspace so the host classifier does not refuse the sanctioned publish path | #1070 |
| Network hosts | `github.com` release downloads for gh and gitleaks (redirect to `release-assets.githubusercontent.com` / `objects.githubusercontent.com`) at setup time only; the cached environment then installs offline | #1389 |

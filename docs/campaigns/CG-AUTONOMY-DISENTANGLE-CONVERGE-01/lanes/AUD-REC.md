Campaign: CG-AUTONOMY-DISENTANGLE-CONVERGE-01
Lane: AUD-REC
Brief-Kind: builder
Repository: Quantum-L9/Cursor-Governance
Brief-SHA256: 86ae6e73d212459f4594e12f53f1828087e66e71071800c85cd5579197cf2dc8

# AUD-REC: record this campaign's auditor

## CONTEXT
Urgent and very small. Lane AUD-TWO, which three other CTOs wait for, needs one test patch from this campaign's auditor. A builder may apply an auditor's patch only when `docs/campaigns/<campaign>/cto-grants.json` on `origin/main` names that auditor. This lane adds that file. After it you get another lane.

Pull request #2480 is the accepted example: `docs/campaigns/SCE-FULL-PRODUCT-REALIZATION-01/cto-grants.json` and its lane spec.

## WRITE PATHS
- `docs/campaigns/CG-AUTONOMY-DISENTANGLE-CONVERGE-01/cto-grants.json`
- `docs/campaigns/CG-AUTONOMY-DISENTANGLE-CONVERGE-01/lanes/AUD-REC.md`

## SPEC
Commit this brief as `docs/campaigns/CG-AUTONOMY-DISENTANGLE-CONVERGE-01/lanes/AUD-REC.md`, and add one line `Brief-SHA256: <digest>` with the digest your CTO sends you. If it has not arrived when you publish, publish without it.

`cto-grants.json` follows `governance/cto-mode/schemas/cto-grants.schema.json` (`l9.cto-grants/v1`): campaign `CG-AUTONOMY-DISENTANGLE-CONVERGE-01`, an empty `grants` list, and exactly one entry in `auditors`:

| Field | Value |
|---|---|
| `session` | `session_01X2K62KUzoCKe3j1tJJTBW5` |
| `cto_session` | `session_01X2K62G8gMFX9RNFDNaFrNQ` |
| `author` | `Claude <noreply@anthropic.com>` |
| `brief_sha256` | `90b5cb8f74c37cabfcf6ebf89458fc3e64a33409fdf2b488576329664b02a170` |

The CTO supplies all four values. The auditor does not write this file.

Acceptance criteria:
- `ops/scripts/validate_cto_grants.py` passes on the repository with the new file.
- The file holds exactly the auditor above and no path grants.
- The pull request changes only the two files in WRITE PATHS.

## NON-GOALS
- Any path grant, any change to the schema or the validator, and any other campaign's file.

## PUBLISH
Commit your own paths, then in two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, and `PR_REMEDIATE=1 make pr`. Write `CTO-STATUS: published` with the pull request number and head as soon as it is open. Own it until CI is green, threads are resolved and it has no conflict, then write `CTO-STATUS: ready-to-merge` with the number and head. Never merge.

## REPORT
Your first CTO-STATUS carries the coding-agent mode JSON. Do not change files before it says ACTIVE. The mode and any blocker come first; after that report blockers, questions, publication and completion only.

# Evidence

| ID | Status | Observation |
| --- | --- | --- |
| D01 | BLOCKED | Candidate policy path exists. Admission record is absent. Cursor mirror stays `canonical: false`. |
| D02 | NOT_PROVEN | Local mirror has 13 invariants and 8 controls. Admitted-successor census waits on admission. |
| D03 | NOT_PROVEN | CTRL-006/007 consistency against an admitted release is unproven. |
| D04 | NOT_PROVEN | Applicability register was not re-observed. |
| D05 | BLOCKED | `verify_release.py` exited 1. Trust keys are empty. No verified signature. |
| D06 | NOT_PROVEN | Consumer pin remains the candidate with signature UNKNOWN. |
| D07 | NOT_PROVEN | Live behavioral probes were not run as campaign proof. Ordinary authorized work is unchanged by this pack. |
| D08 | NOT_PROVEN | Unit checks cover unknown critical assertion, tampered digest, and mutable `main`. Live owning-action receipts are absent. |
| D09 | NOT_PROVEN | Lane M stays preparatory until a verified release. |
| D10 | NOT_PROVEN | No disposable pull request showed `Analyze (central Core)` failing on a policy failure. |
| D11 | NOT_PROVEN | No safe negative pull request showed a live ruleset denial. |
| D12 | NOT_PROVEN | Live bypass actors were not re-observed. |
| D13 | NOT_PROVEN | One writer per worktree. Publication URLs are recorded after `make pr`. |
| D14 | NOT_PROVEN | Publication path is `make pr`. Owner admission and merge have not occurred. |
| D15 | BLOCKED | Remaining blocker is the missing owner key and signature. |
| D16 | NOT_PROVEN | Operating-plane action inventory was not reclassified. |
| L8-POS | NOT_PROVEN | Consumer binding does not yet accept a verified release, because verification has not succeeded. |
| L8-NEG-MAIN | PASS | Validator rejects a mutable `main` ref. |
| L8-NEG-DIGEST | PASS | Validator rejects a changed digest. |
| L8-NEG-ASSERTION | PASS | Validator rejects an unknown critical assertion. |
| L8-NEG-PERSONAL | NOT_PROVEN | No owning-action receipt was collected for a forbidden personal-account destination. |
| L8-CORE | NOT_PROVEN | Live Core failure on a disposable pull request was not shown. |
| L8-RULESET | NOT_PROVEN | Live ruleset denial was not shown. |

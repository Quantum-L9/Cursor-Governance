# Acceptance

A lane is accepted when its PR is green on its current head, every review thread is fixed or answered and
resolved, it has no conflict, and the lane's own proof below holds. The campaign is accepted when every
undecided lane is merged and every decision-gated lane is merged or recorded as declined.

## Per lane

| Lane | Proof | Publication |
|---|---|---|
| G01 | two-repo case: `cd B && git push -u origin b` with session root A resolves repository B; `cd "$X" && git push` (dynamic) denies as unresolvable; existing `-C` / `--git-dir` cases unchanged | PR green on head, threads resolved |
| G02 | no children + flag ⇒ method `merge`, `requested_by_caller` recorded, head kept; no children, no flag ⇒ unchanged (`squash`); children + flag ⇒ `merge` (no change), reason names both; flag does not skip authorization, head-sha or never-waive refusals | PR green on head, threads resolved |
| G03 | canonical prompt byte-match in `test_swarm_role_gate_launch.py` updated to the new text; a guard that no protocol file says a reporting CTO merges on a relayed directive (if D1 = a); brief item and ASSIGN wording present (`test_cto_mode.py`); `tests/ops/autonomy/test_merge_gate_swarm_child.py` unchanged and green | PR green on head, threads resolved |
| G04 | close refuses with an open unowned PR; passes when all merged/closed or owned; unreadable ⇒ undetermined; a notice for this campaign appears once in the tick delta; unreadable registry ⇒ UNKNOWN, not empty; `tick --all-open` lists a foreign open PR on the base; digest prints only CTO-* lines from a fixture dump; release without a stood-down line is refused | PR green on head, threads resolved |
| G05 | a foreign open PR on the base is listed and included; train run with an altered base tree reports MISMATCH | PR green on head, threads resolved |
| G06 | a blocker fixture with old `updated_at` prints dormant days and behind-by; the verdict is still BLOCK; compare failure prints UNKNOWN staleness, verdict unchanged | PR green on head, threads resolved |
| G07 | venv deleted, fingerprint unchanged ⇒ reinstall, not cached ready; `--budget 0` runs in the foreground and exits non-zero on failure; fallback with mismatched host minor refuses and logs; bare-python system hook in a fixture config ⇒ warning | PR green on head, threads resolved |
| G08 | a consumer-origin workspace with an unpushed branch and an open finding appears in `handoff.json`; friction still lands in the governance ledger | PR green on head, threads resolved |
| G09 | one-byte-different fixture fails the compare; fetch failure ⇒ UNKNOWN/skip-with-reason, not pass (documented exception per rule 95); bounded-literal-selection test still passes with the new path; measured test-fast duration and coverage recorded in the PR | PR green on head, threads resolved |
| G10 | existing doc/contract validators that read this file (find with `grep -rl DEGRADED_MODE_CONTRACT tests`) | PR green on head, threads resolved |
| G11 | rule standard and manifest checks run by `make pr` | PR green on head, threads resolved |
| G12 | Core rule id on a test path ⇒ `upstream:core`; same rule on product code ⇒ `code` (unchanged) | PR green on head, threads resolved |
| G13 | send_message to a non-pool session with a pool record ⇒ deny; to a pool member or the master ⇒ allow; no pool record ⇒ unchanged behaviour | PR green on head, threads resolved |
| G14 | workflow lint (actionlint); a dry-run report lists a squash-merged branch | PR green on head, threads resolved |
| G15 | ci_parity manifest validation; root-file append-only gate; lane-list test | PR green on head, threads resolved |

## Campaign-wide

- Nothing in any lane weakens a gate, a test, or merge authority. Each loosening is behind an operator
  decision in `CAMPAIGN.md` §C, and a lane carrying one names it in its PR.
- Protected root files: only G15 appends to `AGENTS.md`; G09's `Repo.mk` change is an addition. The
  root-file append-only gate is green on every PR.
- Every item in `SOURCE_EVIDENCE.md` ends with a disposition: merged lane, declined decision, external owner
  notified, host workaround documented, or in flight elsewhere.
- Full suite: a chat turn may not run `make test` (gate, `local_execution_gate.py:455-486`). Lanes report the
  targeted tests run plus CI; the full suite is CI's.

## Not acceptance

- A lane PR opened. A design statement. A brief's word that something is fixed.

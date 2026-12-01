# Acceptance

A lane is accepted when its PR is green on its current head, every review thread is fixed or answered and
resolved, it has no conflict, and the lane's own proof below holds. The campaign is accepted when every
undecided lane is merged and every decision-gated lane is merged or recorded as declined.

## Per lane

| Lane | Proof | Publication |
|---|---|---|
| G19 | `gh pr merge`, REST PUT, curl PUT, MCP `merge_pull_request`, `enable_pr_auto_merge` ⇒ deny in `disabled` and `strict`; `stack_safe_merge.py --repo … --pr … --head-sha … --run` ⇒ allow (subject to policy and verdict); `rg 'gh pr merge' ops/` ⇒ not a merge attempt; policy `audit_required` + no verdict / stale verdict / FAIL ⇒ deny; valid PASS ⇒ allow; unreadable merge-policy.json ⇒ deny; never-waive set still denied first; reporting CTO `stack_safe_merge.py --run` ⇒ deny; master ⇒ allow (subject to verdict) | PR green on head, threads resolved |
| G20 | PASS at live head ⇒ VALID; head moved ⇒ INVALID (stale); auditor == builder ⇒ INVALID; one decision NARROWED ⇒ INVALID (partial carry-out fails); malformed line or JSON / API failure ⇒ INVALID, never VALID; an auditor test edited on the lane branch after PASS ⇒ INVALID | PR green on head, threads resolved |
| G02 | declared parent with no open child ⇒ `merge`, head kept, override recorded; repo `allow_merge_commit=false` + stacked child ⇒ exit 5 `RETARGET_CHILD`, no merge call made; declared `squash` with an open child ⇒ refused; `--run` without a verdict where policy requires one ⇒ refused; with a stale verdict ⇒ refused; train run with an altered base tree ⇒ MISMATCH | PR green on head, threads resolved |
| G13 | auditor `send_message` ⇒ deny; auditor Edit of `ops/x.py` ⇒ deny; of `tests/ops/test_x.py` on `audit/…` ⇒ allow; steer a non-pool session with a pool record ⇒ deny; pool member or master ⇒ allow; no record ⇒ unchanged; held campaign ⇒ `create_session` and `CTO ASSIGN` denied; after a recorded GO ⇒ allowed; unreadable hold ⇒ deny; CTO Edit of `ops/x.py` ⇒ deny; of `.l9/cto-mode/x.json` or a declared cto path ⇒ allow; second auditor launch in one pool ⇒ deny | PR green on head, threads resolved |
| G04a | ledger survives deletion of the local file (restored from the registry mirror); `release` without an answered decision ⇒ refused; `decide brief --ids D1,D6` ⇒ exactly those; close / notices / all-open / digest cases from rev1 | PR green on head, threads resolved |
| G04b | v1 record still reads; round-trip of decisions/verdicts/hold; unreadable registry ⇒ UNKNOWN, never empty; release without stood-down ⇒ refused | PR green on head, threads resolved |
| G03a | no protocol file says a reporting CTO merges; auditor prompt renders and byte-matches; launch-spec `--role auditor` carries the sentinel; `refresh` on a behind clone ⇒ stops with BEHIND; on a current clone ⇒ prints the diff; hierarchy roles present and each names its enforcing gate or lane | PR green on head, threads resolved |
| G21 | Root-file append-only gate green; the PR body carries the protected-root stamp | PR green on head, threads resolved |
| G23 | `skills/l9-pr-audit/scripts/self_test.py` extended: auditor mode with no lane spec ⇒ audit FAILED (closed); a finding ⇒ one failing test file under a test path carrying the finding id; no product path touched; a decision NARROWED ⇒ verdict FAIL; all CARRIED and tests green ⇒ PASS bound to the head; read-only mode output unchanged (existing self-test cases) | PR green on head, threads resolved |
| G01 | two-repo case: `cd B && git push -u origin b` with session root A resolves repository B; `cd "$X" && git push` (dynamic) denies as unresolvable; existing `-C` / `--git-dir` cases unchanged | PR green on head, threads resolved |
| G26 | `auditor_mode.py on` reports ACTIVE against an admitted bundle and BLOCKED/STALE otherwise (same cases as the coding-agent mode tests); binding ref and digest match the released profile; a mismatch fails closed | PR green on head, threads resolved |
| G27 | spec path not on origin ⇒ dispatch refused; launch-spec output carries path@commit; verdict without a spec reference ⇒ INVALID; close with unpublished pack content ⇒ refused | PR green on head, threads resolved |
| G22 | inventory test fails on a planted `gh pr merge` instruction in a skill fixture and passes on the tree; `skills/l9-pr-remediation/scripts/self_test.py` unchanged and green | PR green on head, threads resolved |
| G24 | the four repro prompts ⇒ no route; `/ff`, `/autonomy`, `/pr 812` ⇒ still route; task-notification and hand-back payloads ⇒ no additionalContext; `test_characterization.py`, `test_scale.py` green | PR green on head, threads resolved |
| G03b | brief item, ASSIGN scope wording, memory status line and master-role clause present | PR green on head, threads resolved |
| G05 | a foreign open PR on the base is listed and included; an excluded PR carries its reason | PR green on head, threads resolved |
| G06 | a blocker fixture with old `updated_at` prints dormant days and behind-by; the verdict is still BLOCK; compare failure prints UNKNOWN staleness, verdict unchanged | PR green on head, threads resolved |
| G07 | venv deleted, fingerprint unchanged ⇒ reinstall, not cached ready; `--budget 0` runs in the foreground and exits non-zero on failure; fallback with mismatched host minor refuses and logs; bare-python system hook in a fixture config ⇒ warning | PR green on head, threads resolved |
| G08 | a consumer-origin workspace with an unpushed branch and an open finding appears in `handoff.json`; friction still lands in the governance ledger | PR green on head, threads resolved |
| G09 | one-byte-different fixture fails the compare; fetch failure ⇒ UNKNOWN/skip-with-reason, not pass (documented exception per rule 95); bounded-literal-selection test still passes with the new path; measured test-fast duration and coverage recorded in the PR | PR green on head, threads resolved |
| G10 | existing doc/contract validators that read this file (find with `grep -rl DEGRADED_MODE_CONTRACT tests`) | PR green on head, threads resolved |
| G11 | rule standard and manifest checks run by `make pr` | PR green on head, threads resolved |
| G12 | Core rule id on a test path ⇒ `upstream:core`; same rule on product code ⇒ `code` (unchanged) | PR green on head, threads resolved |
| G14 | workflow lint (actionlint); a dry-run report lists a squash-merged branch | PR green on head, threads resolved |
| G15 | ci_parity manifest validation; root-file append-only gate; lane-list test | PR green on head, threads resolved |
| G25 | doc link check run by `make pr` | PR green on head, threads resolved |

## Campaign-wide

- Nothing in any lane weakens a gate, a test, or merge authority. Each loosening is behind an operator
  decision in `CAMPAIGN.md` §C, and a lane carrying one names it in its PR.
- Protected root files: only G21 appends to `AGENTS.md` and `CANONICAL_LAW.md`; G09's `Repo.mk` change (D11) is an addition. The
  root-file append-only gate is green on every PR.
- Every item in `SOURCE_EVIDENCE.md` ends with a disposition: merged lane, declined decision, external owner
  notified, host workaround documented, or in flight elsewhere.
- Full suite: a chat turn may not run `make test` (gate, `local_execution_gate.py:455-486`). Lanes report the
  targeted tests run plus CI; the full suite is CI's.

- Every lane PR carries a PASS audit verdict for its final head (`AUDIT_AGENT.md`), with every linked
  ledger decision CARRIED. The merge-tool lanes are accepted only when `test_single_merge_path_inventory.py`
  passes and the auditor's repository-wide search finds no other merge path.
- Auditor tests that landed with a lane stay in the tree; no later lane weakens, skips or deletes them.

## Not acceptance

- A lane PR opened. A design statement. A brief's word that something is fixed.

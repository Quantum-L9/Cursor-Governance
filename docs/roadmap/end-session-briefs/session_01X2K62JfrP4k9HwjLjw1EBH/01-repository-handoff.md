# End-session brief 1 of 2 — Repository handoff (PR #1684)

## Still to do

```text
publication: 1684
objective: Swarm coding agent (CTO session_01X2K62HQm161oxvQHXctmSb, campaign ci-core-analyze-01): lanes PROTO-FIXFIRST (#1645 merged), INTEGRATE-MERGED (#1652 merged), GATE-FX-2 (#1674 merged), [M-80] SWARM-GATE-TIMEOUT (#1684, stacked #1692), [M-112] CORE-CODEQL-DEPENDABOT (l9-ci-core #462, stacked #468). Stood down under CTO DIRECTIVE HALT [M-163].
status: Open PRs: CG#1684 @cd463536 AUDIT FAIL (3 builder cache tests still expect a cached clear; G13 refuses the builder edit, so auditor-2 must patch them via AUD-PATCH-ROUTE; 2 more red checks from main's uncollected tests/governance/test_ci_core_pec_campaign_sources.py). CG#1692 @b3221b26 (stacked on #1684, own change confirmed by auditor; FAIL inherits #1684's 3 tests plus main's test_core_binary_lock dangling-symlink defect). l9-ci-core#468 @4d4e27df READY (stacked on #462, all green). l9-ci-core#462 @e2ba4ec AUDIT FAIL (unclassified test module) fixed by #468 once merged into its branch.
published: none
completed: none
not completed: none
blocked:
  - main-uncollected-governance-test: origin/main 9ace7848b (#1687) added tests/governance/test_ci_core_pec_campaign_sources.py without a REPO_TEST_FAST_PATHS line in Repo.mk; test_pr_ci_test_coverage and test_required_ci_collects_all_tests fail on every PR merge ref (seen on #1684 job 147801700807) — outside my lanes' footprint (Repo.mk); raised as CTO-QUESTION for a lane | unblock: a human decision, then session_debt.py close
  - core-binary-lock-dangling-symlink: tests/ops/scripts/test_core_binary_lock.py:226 guards with Path.exists(), which is False for a dangling symlink, so a /usr/bin and /bin name collision on a dangling link raises FileExistsError (runner image with /bin/grub-ntldr-img; #1692 job 147800884622). Fix: os.path.lexists. — test file outside #1692 footprint; raised as CTO-QUESTION | unblock: a human decision, then session_debt.py close
decisions: none
conflicts: none
human actions:
  - decide main-uncollected-governance-test: origin/main 9ace7848b (#1687) added tests/governance/test_ci_core_pec_campaign_sources.py without a REPO_TEST_FAST_PATHS line in Repo.mk; test_pr_ci_test_coverage and test_required_ci_collects_all_tests fail on every PR merge ref (seen on #1684 job 147801700807) — outside my lanes' footprint (Repo.mk); raised as CTO-QUESTION for a lane
  - decide core-binary-lock-dangling-symlink: tests/ops/scripts/test_core_binary_lock.py:226 guards with Path.exists(), which is False for a dangling symlink, so a /usr/bin and /bin name collision on a dangling link raises FileExistsError (runner image with /bin/grub-ntldr-img; #1692 job 147800884622). Fix: os.path.lexists. — test file outside #1692 footprint; raised as CTO-QUESTION
next actions:
  - auditor-2: commit the deny-only restatement of test_a_cache_hit_skips_the_network, test_an_unreadable_state_is_never_cached and test_a_cache_entry_from_the_future_or_another_key_is_not_a_hit on CG#1684 (spec in the [M-158] CTO-BLOCKER), then merge #1684's head into #1692's branch
  - main: add REPO_TEST_FAST_PATHS += tests/governance/test_ci_core_pec_campaign_sources.py to Repo.mk, and use os.path.lexists at tests/ops/scripts/test_core_binary_lock.py:226
  - merge l9-ci-core#468 into #462's branch, then #462 once green and re-audited
  - someone with write on l9-meta-injector: re-run Organization CI (Core) on Dependabot PRs #172/#173 (stale OOM runs from 2026-12-03, fixed by Core #431)
open questions: none
risks: none
verification: none
```

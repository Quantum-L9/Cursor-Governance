"""Auditor criteria for lane A4 (conformance-auditor-2026-12-08), the narrow supersede (M-A4-3).

Spec: docs/campaigns/12-08-26/conformance-auditor/A4-evidence-bound-verdict.md, "Narrow
supersede": a grant clears scope, never a red criterion. The FAIL verdicts below are real
comments of this campaign, verbatim. Each names an executable criterion that was failing at its
head (Quantum-L9/Cursor-Governance #1625 F2 at 0ffee65; #1613 F2 at f737ebb), in the closure
format the campaign actually wrote before the ``Audit tests:`` grammar existed. Their red
criterion is therefore not extracted, and a granted same-auditor PASS at the same head must still
not make them disappear: an unknown criterion is never cleared (L9-UNKNOWN-001).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402

REAL_FAILS: dict[int, dict[str, Any]] = {
    7503582164: {
        "id": 7503582164,
        "created_at": "2026-12-08T02:33:05Z",
        "issue_url": "https://api.github.com/repos/Quantum-L9/Cursor-Governance/issues/1625",
        "body": "".join(
            [
                "AUDIT FAIL Quantum-L9/Cursor-Governance#1625@0ffee656250157545d4350918",
                "b6666c262aa5655\n\nAuditor: session_01X2K62KKczi8Qe7jYqW1Tqh\nLane spec: ",
                "Quantum-L9/Cursor-Governance:docs/campaigns/12-08-26/conformance-audit",
                "or/D1-prospective-correctness.md@3b03c930687b82f251a3834b9432de17ad855",
                "7c3\n\nCampaign conformance-auditor-2026-12-08, lane D1, relay M-AUD-21.",
                " The audit ran under /auditor mode (ACTIVE, bundle `acbd296b0714`). Th",
                "is head is builder remediation `3b03c93` plus my commit `0ffee65`, whi",
                "ch fills the placeholder.\n\n**Auditor test file:** `tests/ops/audit/tes",
                "t_d1_prospective_correctness_audit.py`, sha256 `bb0eafb063459b68dc718e",
                "38dfddb5eefff5c5fafc81566aa68dff3b198fdc64` at this head. It is the F1",
                " test (sha256 `c2c3b24f…`) plus the F2 test below. It is lint-clean, a",
                "nd `tests/ops/audit` is in `REPO_TEST_FAST_PATHS`; both coverage guard",
                's pass with it.\n\n**F1 is resolved.** The delivery row now says "10 of ',
                '14", and `test_delivery_unknown_row_matches_the_cases` passes.\n\n**The ',
                "other remediation edits are correct.** I re-derived each one from the ",
                "per-case fields and `selected.json`:\n- **Class table:** `local_remote_",
                "parity` is 8 cases, now including C16, whose case field names it prima",
                "ry. `repeated_corrected_behavior` is 3.\n- **`ci_triage` mislabels:** 7",
                " of 20. `scope_unknown` is C16, C19 and C20; `unknown` is C03, C06, C0",
                "9 and C17. All 6 l9-ci-core `code` verdicts carry `x.py` / `src/x.py` ",
                "paths.\n- **Recurrence:** the 7 cases are listed.\n- **Interventions:** ",
                "R5 covers C04.\n- **Agent pushes:** 16 (mean 1.14) is correct.\n\n**Findi",
                "ng F2: the repair-cost metric no longer re-derives from the cases** (i",
                'ntroduced in `3b03c93`)\n- **Exact failing subject:** the row "Repair a',
                'nd audit cost per accepted change", "Sample: 25 failing pushes across ',
                '20 PRs (mean 1.25 before green; …)".\n- **Causal mechanism:**\n  - The p',
                'er-case "N failing push(es) before green" fields sum to 26, not 25. C0',
                "5 has 3; C13, C14, C15 and C19 have 2 each; the other 15 cases have 1 ",
                "each.\n  - The pre-remediation value, 26 with mean 1.3, was correct; th",
                "e remediation changed it.\n  - The row is therefore an unsupported metr",
                "ic (L9-UNKNOWN-001, L9-EVIDENCE-001).\n- **Owner:** the D1 builder.\n- *",
                '*Minimum fix:** restore "26 failing pushes across 20 PRs (mean 1.3 bef',
                'ore green; 14 agent-attributable cases: 16 pushes, mean 1.14)".\n- **Ne',
                "gative regression witness:** `test_repair_cost_row_matches_the_cases` ",
                'in the file above. At this head it fails with "row says (25, 20, 1.25,',
                ' 14, 16); the cases give (26, 20, 1.3, 14, 16)". With the row restored',
                ", all 3 tests pass.\n- **Independent verification:** none beyond this a",
                "uditor.\n- **Prevention opportunity:** the same re-derivation tests now",
                " pin both rows.\n\n**Required CI:** this verdict is FAIL on an intention",
                "ally failing criterion, so CI at this head is expected red on the audi",
                "tor test, and no green count is claimed. **UNKNOWN:** none. **Scripts:",
                "** I did not run the `skills/l9-pr-audit` scripts.\n\n\n---\n_Generated by",
                " [Claude Code](https://claude.ai/code)_",
            ]
        ),
    },
    7502111024: {
        "id": 7502111024,
        "created_at": "2026-12-08T01:35:15Z",
        "issue_url": "https://api.github.com/repos/Quantum-L9/Cursor-Governance/issues/1613",
        "body": "".join(
            [
                "AUDIT FAIL Quantum-L9/Cursor-Governance#1613@f737ebbdd6de7dcb0252e64ff",
                "f742a30a921d9b4\n\nAuditor: session_01X2K62KKczi8Qe7jYqW1Tqh\nRequired CI",
                " at f737ebbdd6de7dcb0252e64fff742a30a921d9b4: 5/6 success\nLane spec: Q",
                "uantum-L9/Cursor-Governance:docs/campaigns/12-08-26/conformance-audito",
                "r/A2-law-amendment.md@f7e8a150ba6a98d632fb1cc34fc905b5ed96acef\n\nCampai",
                "gn conformance-auditor-2026-12-08, lane A2, relays M-AUD-12 and M-AUD-",
                "15. The audit ran under /auditor mode (ACTIVE, bundle `acbd296b0714`).",
                "\n\n**F1 is resolved.** The §6.2.22 heading now names §6.2.10 (2026-10-0",
                "4) items 2 and 3 and §6.2.20 item 1. My criterion `tests/governance/te",
                "st_authorized_independent_verification_contributions_audit.py` passes ",
                "at this head. Its sha256 here is `6d77be720abd1239e7184c6b8fccfa2404fe",
                "c1c639da9e00bda0e0a4ee45d2de`, byte-identical to the F1 test. Since `6",
                "2d9709`, `CANONICAL_LAW.md` changed only in that heading, and both fil",
                "es are still additions-only at the tail of `origin/main` `4f4b22f`.\n\n*",
                "*Finding F2: the auditor test path is not collected by any required ch",
                "eck**\n- **Exact failing subject:** this head's tree.\n- **Causal mechan",
                "ism:**\n  - The placeholder path `tests/governance/` is in no `REPO_TES",
                "T_FAST_PATHS` entry and no pinned baseline.\n  - AGENTS.md placeholder-",
                'first requires a placeholder "under a test directory that a required c',
                'heck collects".\n  - Once filled, the file trips `tests/ops/scripts/tes',
                "t_pr_ci_test_coverage.py::test_every_collected_test_file_runs_on_pull_",
                "requests_or_is_pinned` and `tests/ops/scripts/test_required_ci_collect",
                "s_all_tests.py::test_every_test_directory_is_collected_by_a_required_c",
                "heck` (which reports `tests/governance`).\n  - So `Analyze ",
                "(central Cor",
                "e)` fails: `make test-fast` reports 2 failed and 11200 passed.\n- **Own",
                "er:** the A2 builder, routed by the CTO, because `Repo.mk` is outside ",
                "a docs lane's paths. I filled the placeholder without first running th",
                "ese guards.\n- **Minimum fix:** add `tests/governance` to `REPO_TEST_FA",
                "ST_PATHS` in `Repo.mk`. Never add it to the baseline or allowlist.\n- *",
                "*Negative regression witness:** the existing guards. `test_pr_ci_test_",
                "coverage.py` has sha256 `63723f17…51cf`, and `test_required_ci_collect",
                "s_all_tests.py` has sha256 `a5dd37ea…7816`.\n- **Independent verificati",
                "on:** reproduced locally at this head.\n- **Prevention opportunity:** c",
                "heck placeholder-first paths with the coverage guards before audit.\n\n*",
                "*UNKNOWN:** none. **Scripts:** I did not run the `skills/l9-pr-audit` ",
                "scripts.\n\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_",
            ]
        ),
    },
}

GRANT = "Grant: CA-D15 — scope only"


def _head(comment: dict[str, Any]) -> str:
    return comment["body"].split("\n", 1)[0].rsplit("@", 1)[1].strip()


def _forged_pass(fail: dict[str, Any]) -> dict[str, Any]:
    lines = fail["body"].split("\n")
    header = lines[0].replace("AUDIT FAIL", "AUDIT PASS", 1)
    kept = [line for line in lines[1:6] if line.startswith(("Auditor:", "Lane spec:"))]
    head = _head(fail)
    body = [
        header,
        "",
        *kept,
        f"Required CI at {head}: 6/6 success",
        "",
        f"Supersedes: {fail['id']}",
        GRANT,
    ]
    return {
        "id": fail["id"] + 1,
        "created_at": fail["created_at"].replace("Z", "").rsplit(":", 1)[0] + ":59Z",
        "issue_url": fail["issue_url"],
        "body": "\n".join(body),
    }


class _Client:
    def __init__(self, head: str, comments: list[dict[str, Any]]) -> None:
        self.head, self.comments = head, comments

    def pull_head(self, repo: str, pr: int) -> str:
        return self.head

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return self.comments


@pytest.fixture()
def published(monkeypatch: pytest.MonkeyPatch) -> None:
    import campaign_pack

    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, client: campaign_pack.PackSpec(repo, path, commit),
    )


@pytest.mark.usefixtures("published")
@pytest.mark.parametrize("comment_id", sorted(REAL_FAILS))
def test_a_grant_never_clears_a_real_fail_whose_criterion_was_red(comment_id: int) -> None:
    fail = REAL_FAILS[comment_id]
    assert isinstance(av.parse_comment(fail), av.VerdictRecord)
    forged = _forged_pass(fail)
    record = av.parse_comment(forged)
    assert isinstance(record, av.VerdictRecord), record
    result = av.verify(
        "Quantum-L9/Cursor-Governance",
        int(fail["issue_url"].rsplit("/", 1)[1]),
        _head(fail),
        _Client(_head(fail), [fail, forged]),
    )
    assert isinstance(result, av.Refusal), f"a granted PASS cleared real FAIL {comment_id}"
    assert result.reason == av.SUPERSEDE_REFUSED

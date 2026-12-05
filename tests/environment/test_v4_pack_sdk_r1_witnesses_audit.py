"""Audit Cursor-Governance #1516 (V4-PACK-LANES, auditor-2): lanes cite real facts.

Two findings.

1. SDK-R1-COVERAGE: the witnesses contradict the CTO ruling on ``.pyfixture``.

The CTO ruled that ``.pyfixture`` counts as out of language for SDK-R1-COVERAGE:
with the named-rule reading, the SDK's own Python run would be permanently
INCOMPLETE (232/239). The lane's behaviour already says an out-of-language
declared target does not degrade coverage, yet its witnesses still make the
``.pyfixture`` drop the known-bad and require that same run to report PARTIAL.
A lane whose witnesses contradict its behaviour and the ruling cannot be the
spec an auditor judges #160 against.

2. LSP-CONSENT-REMEDIATION: its base names LSP #95 "merged as
``7bac1ac5d4fd4be36d16a59f0aa2f05ff0fd5d10``", a commit that does not exist
(GitHub: "No commit found for SHA"). #95's merge commit is
``7bac1ac516f3211b56a7d84fc43c8781a82483ac``: same 8-character prefix, wrong
remainder. An order whose acceptance is repeated "at 7bac1ac5" must name the
real commit.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

PACK = (
    Path(__file__).resolve().parents[2]
    / "docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4"
)


def _order(order_id: str) -> dict[str, object]:
    campaign = json.loads((PACK / "campaign.json").read_text(encoding="utf-8"))
    (order,) = [o for o in campaign["orders"] if o["id"] == order_id]
    return order


class SdkR1CoverageWitnessesFollowTheRulingTests(unittest.TestCase):
    def test_the_pyfixture_drop_is_not_the_known_bad(self) -> None:
        witnesses = _order("SDK-R1-COVERAGE")["witnesses"]
        assert isinstance(witnesses, dict)
        self.assertNotIn(".pyfixture", witnesses["known_bad"])

    def test_the_known_good_does_not_require_the_pyfixture_run_to_be_partial(
        self,
    ) -> None:
        witnesses = _order("SDK-R1-COVERAGE")["witnesses"]
        assert isinstance(witnesses, dict)
        self.assertNotIn("the same run reports PARTIAL", witnesses["known_good"])

    def test_the_rendered_lane_matches(self) -> None:
        lane = (PACK / "lanes" / "SDK-R1-COVERAGE.md").read_text(encoding="utf-8")
        self.assertNotIn("(`.pyfixture`) that Semgrep 1.186.0 silently drops", lane)


REAL_MERGE = "7bac1ac516f3211b56a7d84fc43c8781a82483ac"
INVENTED_MERGE = "7bac1ac5d4fd4be36d16a59f0aa2f05ff0fd5d10"


class LspConsentRemediationNamesTheRealMergeTests(unittest.TestCase):
    def test_the_base_names_the_real_merge_commit(self) -> None:
        base = str(_order("LSP-CONSENT-REMEDIATION")["base"])
        self.assertNotIn(INVENTED_MERGE, base)
        self.assertIn(REAL_MERGE, base)

    def test_no_pack_file_names_the_invented_commit(self) -> None:
        offenders = [
            str(path.relative_to(PACK))
            for path in sorted(PACK.rglob("*"))
            if path.is_file()
            and path.suffix in {".json", ".md"}
            and INVENTED_MERGE in path.read_text(encoding="utf-8")
        ]
        self.assertEqual([], offenders)


# Audit #1516 recheck at 33d547c8 (auditor-2). INT-EMIT's new authority line
# reads "pack identity pending D14", but DECISIONS.md records no operator
# decision D14, and inside this pack a bare "D14" already names the carried V3
# D14 (offline JSON validation). The pack disambiguated operator decisions D10
# and D13 by name; D14 needs the same: recorded as pending, with its options.
class OperatorDecisionD14IsRecordedTests(unittest.TestCase):
    def test_decisions_records_operator_decision_d14_as_pending(self) -> None:
        decisions = (PACK / "DECISIONS.md").read_text(encoding="utf-8")
        self.assertIn("### Operator decision D14", decisions)
        section = decisions.split("### Operator decision D14", 1)[1]
        section = section.split("\n## ", 1)[0].split("\n### ", 1)[0]
        self.assertIn("pending", section.lower())
        self.assertGreaterEqual(section.count("\n> "), 3, "three options, verbatim")

    def test_int_emit_names_the_operator_decision_not_the_v3_one(self) -> None:
        authority = str(_order("INT-EMIT").get("authority", ""))
        self.assertNotRegex(authority, r"(?<!operator decision )\bD14\b")


if __name__ == "__main__":
    unittest.main()

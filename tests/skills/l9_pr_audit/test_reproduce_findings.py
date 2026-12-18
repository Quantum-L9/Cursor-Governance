"""Scripted reproduction of merge-blocking findings (scripts/reproduce_findings.py).

Every git repository here is a throwaway under tmp_path; nothing reaches the network.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest

from tests.skills.l9_pr_audit import test_run_tests as fixtures

SKILL = Path(__file__).resolve().parents[3] / "skills" / "l9-pr-audit"
rf = fixtures._load(
    "reproduce_findings", "_l9_reproduce_findings", SKILL / "scripts" / "reproduce_findings.py"
)
audit = fixtures.audit

FAILS = [sys.executable, "-c", "print('boom: A is 2'); raise SystemExit(1)"]


def finding(fid: str, check: dict | None, prs: tuple[int, ...] = (1,), **extra: object) -> dict:
    doc = {"id": fid, "prs": list(prs), "merge_blocking": True, **extra}
    if check is not None:
        doc["reproduction"] = check
    return doc


def lane(run: Path, name: str, *findings: dict) -> None:
    (run / "lanes").mkdir(exist_ok=True)
    (run / "lanes" / f"{name}.json").write_text(json.dumps({"findings": list(findings)}))


def command(expect: str, argv: list[str] = FAILS, ref: str = "pr/1", **extra: object) -> dict:
    return {"kind": "command", "ref": ref, "argv": argv, "expect_result": expect, **extra}


def source(pattern: str, expect: str, path: str = "src/a.py", ref: str = "pr/1") -> dict:
    return {"kind": "source", "ref": ref, "path": path, "pattern": pattern, "expect": expect}


def verdicts(audit: dict, *findings: dict) -> dict[str, str]:
    lane(audit["run"], "one", *findings)
    return rf.run_all(audit["run"], audit["clone"])


@pytest.mark.parametrize(
    "check,want",
    [
        (command("FAIL"), "REPRODUCED"),
        (command("PASS"), "NOT_REPRODUCED"),
        (command("FAIL", expect_output=r"A is 2$"), "REPRODUCED"),
        (command("FAIL", expect_output=r"A is 3"), "NOT_REPRODUCED"),
        (command("FAIL", expect_output=r"("), "INCONCLUSIVE"),
        (command("FAIL", ref="pr/9"), "INCONCLUSIVE"),
        (source(r"^A = 2$", "PRESENT"), "REPRODUCED"),
        (source(r"^A = 1$", "PRESENT"), "NOT_REPRODUCED"),
        (source(r"^A = 1$", "ABSENT"), "REPRODUCED"),
        (source(r"^A = 2$", "ABSENT"), "NOT_REPRODUCED"),
        (source(r"^A = 1$", "PRESENT", ref="base:1"), "REPRODUCED"),
        (source(r"x", "PRESENT", path="src/missing.py"), "INCONCLUSIVE"),
        (source(r"(", "PRESENT"), "INCONCLUSIVE"),
    ],
)
def test_the_verdict_is_the_check_outcome(audit: dict, check: dict, want: str) -> None:
    assert verdicts(audit, finding("F-1", check)) == {"F-1": want}


def test_a_blocker_without_a_check_gets_no_verdict(audit: dict) -> None:
    assert verdicts(audit, finding("F-1", None), finding("F-2", source("A", "PRESENT"))) == {
        "F-1": "UNCHECKED",
        "F-2": "REPRODUCED",
    }
    merged = json.loads(rf.merge(audit["run"]).read_text())
    assert [v["finding_id"] for v in merged["verifications"]] == ["F-2"]


def test_a_non_blocking_finding_is_not_reproduced(audit: dict) -> None:
    assert verdicts(audit, finding("F-1", command("FAIL"), merge_blocking=False)) == {}
    assert rf.merge(audit["run"]) is None


def test_the_merged_file_is_a_valid_verifier_file_bound_to_the_frozen_heads(audit: dict) -> None:
    verdicts(
        audit, finding("F-1-1", command("FAIL")), finding("F-1-2", source("B", "PRESENT"), (1, 2))
    )
    doc = json.loads(rf.merge(audit["run"]).read_text())
    schema = json.loads((SKILL / "schemas" / "finding-verification.schema.json").read_text())
    jsonschema.validate(doc, schema)
    assert doc["verifier_lane"] == "machine"
    by_id = {v["finding_id"]: v for v in doc["verifications"]}
    assert by_id["F-1-2"]["pr_heads"] == [
        {"pr": 1, "head_sha": audit["heads"][1]},
        {"pr": 2, "head_sha": audit["heads"][2]},
    ]


def test_a_second_run_is_identical_and_executes_nothing(audit: dict) -> None:
    bump = finding("F-1", command("PASS", argv=fixtures.BUMP))
    assert verdicts(audit, bump) == {"F-1": "REPRODUCED"}
    first = rf.merge(audit["run"]).read_bytes()
    assert rf.run_all(audit["run"], None) == {"F-1": "REPRODUCED"}  # no clone needed: kept verdict
    assert rf.merge(audit["run"]).read_bytes() == first
    assert audit["count"]() == 1


def test_a_changed_check_or_head_discards_the_kept_verdict(audit: dict) -> None:
    assert verdicts(audit, finding("F-1", source(r"^A = 2$", "PRESENT"))) == {"F-1": "REPRODUCED"}
    assert verdicts(audit, finding("F-1", source(r"^A = 2$", "ABSENT"))) == {
        "F-1": "NOT_REPRODUCED"
    }
    frozen = audit["run"] / "frozen-pr-set.json"
    doc = json.loads(frozen.read_text())
    doc["prs"][0]["head_sha"] = audit["base"]
    frozen.write_text(json.dumps(doc))
    assert rf.merge(audit["run"]) is None  # the verdict was for another head


def test_lane_scope_touches_only_that_lane(audit: dict) -> None:
    lane(audit["run"], "one", finding("F-1", source("A", "PRESENT")))
    lane(
        audit["run"],
        "two",
        finding(
            "F-2",
            source("B", "PRESENT"),
            (2,),
        ),
    )
    assert rf.run_all(audit["run"], audit["clone"], "one") == {"F-1": "REPRODUCED"}
    kept = sorted(p.name for p in (audit["run"] / rf.MACHINE_DIR).glob("*.json"))
    assert kept == ["F-1.json"]


def test_parent_findings_are_reproduced_and_verify_files_are_not_read(audit: dict) -> None:
    lane(audit["run"], "verify-checker", finding("F-9", source("A", "PRESENT")))
    (audit["run"] / "judgment.json").write_text(
        json.dumps(
            {
                "parent_findings": [
                    finding("F-P", source(r"^B = 2$", "PRESENT", "src/b.py", "pr/2"), (2,))
                ]
            }
        )
    )
    assert rf.run_all(audit["run"], audit["clone"]) == {"F-P": "REPRODUCED"}


def test_a_new_check_without_a_clone_is_refused(audit: dict) -> None:
    lane(audit["run"], "one", finding("F-1", source("A", "PRESENT")))
    with pytest.raises(SystemExit, match="needs the audited clone"):
        rf.run_all(audit["run"], None)


def test_the_lane_schema_accepts_both_check_kinds_and_refuses_others() -> None:
    schema = json.loads((SKILL / "schemas" / "lane-findings.schema.json").read_text())
    sub = {"$ref": "#/$defs/reproduction", "$defs": schema["$defs"]}
    jsonschema.validate(command("FAIL", expect_output="x", env={"A": "1"}), sub)
    jsonschema.validate(source("x", "ABSENT", ref="merged:1+2"), sub)
    for bad in (
        {"kind": "ci", "pr": 1},
        command("ERROR"),
        {**source("x", "PRESENT"), "argv": ["x"]},
    ):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, sub)

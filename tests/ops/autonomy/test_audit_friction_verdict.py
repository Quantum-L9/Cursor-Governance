"""Verdict grammar, stack-base required CI and concurrent-job guidance (lane AUD-FRICTION).

Spec: docs/campaigns/ci-core-analyze-01/lanes/AUD-FRICTION.md.

* F2: the parser stays strict, and each refusal of a required-CI or lane-spec line names
  the exact expected line with an example. The grammar is written out in the
  ``audit_verdict.py`` docstring, its ``--help``, and the auditor system prompt.
* F6: a base that declares no required checks is stated as
  ``Required CI at <sha>: none declared (stack base)`` and recorded so; ``0/0 success`` is
  refused as malformed, and both the verdict and the merge precondition report the
  explicit ``REQUIRED_CI_NONE_DECLARED`` state, never a green one.
* F8: auditor and builder guidance say one clone or worktree per lane or PR for
  concurrent jobs.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import audit_verdict as av  # noqa: E402
import merge_policy  # noqa: E402

GH = "Quantum-L9/Cursor-Governance"
PR = 4242
HEAD = "b" * 40
SPEC_COMMIT = "c" * 40
LANE_SPEC = f"Lane spec: {GH}:docs/campaigns/x/lanes/L.md@{SPEC_COMMIT}"
MODE = ROOT / "governance" / "cto-mode" / "MODE.yaml"
NONE_DECLARED = f"Required CI at {HEAD}: none declared (stack base)"


def _comment(body: str) -> dict[str, Any]:
    return {
        "id": 77,
        "created_at": "2030-01-01T00:00:00Z",
        "issue_url": f"https://api.github.com/repos/{GH}/issues/{PR}",
        "body": body,
    }


def _body(*, ci: str | None, spec: str = LANE_SPEC, verdict: str = "PASS") -> str:
    lines = [f"AUDIT {verdict} {GH}#{PR}@{HEAD}", "", "Auditor: auditor-1", spec]
    if ci is not None:
        lines.append(ci)
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- F2


@pytest.mark.parametrize(
    "ci",
    [
        f"Required CI at {HEAD}: 6/6 success (all green, see run 123)",
        f"Required CI at {HEAD}: 6/6 success.",
        f"Required CI at {HEAD}: 6/6 success — PR checks only",
    ],
)
def test_text_after_success_is_still_refused_and_the_refusal_names_the_form(ci: str) -> None:
    result = av.parse_comment(_comment(_body(ci=ci)))
    assert isinstance(result, av.Refusal) and result.reason == av.REQUIRED_CI_MALFORMED, result
    assert f"Required CI at {HEAD}: <n>/<m> success" in result.detail, result.detail
    assert "nothing may follow 'success'" in result.detail, result.detail


@pytest.mark.parametrize(
    "spec",
    [
        "Lane spec: the PEC-GENERATORS doc in this PR",
        f"Lane spec: docs/campaigns/x/lanes/L.md@{SPEC_COMMIT}",
        f"Lane spec: https://github.com/{GH}/blob/{SPEC_COMMIT}/docs/campaigns/x/lanes/L.md",
        f"Lane spec: {GH}:docs/campaigns/x/lanes/L.md@{SPEC_COMMIT[:7]}",
    ],
    ids=["prose", "no-repo", "url", "short-sha"],
)
def test_a_prose_lane_spec_is_still_refused_and_the_refusal_names_the_form(spec: str) -> None:
    result = av.parse_comment(_comment(_body(ci=f"Required CI at {HEAD}: 1/1 success", spec=spec)))
    assert isinstance(result, av.Refusal) and result.reason == av.LANE_SPEC_MALFORMED, result
    assert "Lane spec: <owner>/<repo>:<path>@<40-hex commit>" in result.detail, result.detail
    assert "Lane spec: Quantum-L9/" in result.detail, result.detail  # an example


def test_the_grammar_is_in_the_docstring_and_the_help() -> None:
    assert av.VERDICT_GRAMMAR.strip() in (av.__doc__ or "")
    for line in (
        "Required CI at <40-hex sha>: <n>/<m> success",
        "Required CI at <40-hex sha>: none declared (stack base)",
        "Lane spec: <owner>/<repo>:<path>@<40-hex commit>",
    ):
        assert line in av.VERDICT_GRAMMAR
    done = subprocess.run(
        [sys.executable, str(ROOT / "ops/autonomy/audit_verdict.py"), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert av.VERDICT_GRAMMAR.strip() in done.stdout


def test_the_check_command_reports_the_refusal_locally(tmp_path: Path) -> None:
    body = tmp_path / "verdict.md"
    body.write_text(_body(ci=f"Required CI at {HEAD}: 6/6 success, all green"), encoding="utf-8")
    script = str(ROOT / "ops/autonomy/audit_verdict.py")
    done = subprocess.run(
        [sys.executable, script, "check", str(body)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 1
    assert av.REQUIRED_CI_MALFORMED in done.stdout
    body.write_text(_body(ci=f"Required CI at {HEAD}: 6/6 success"), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, script, "check", str(body)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stdout + done.stderr


def _prompt(name: str) -> str:
    return yaml.safe_load(MODE.read_text(encoding="utf-8"))["operating_protocol"][name]


def test_the_auditor_prompt_carries_the_exact_grammar() -> None:
    prompt = _prompt("auditor_system_prompt")
    for line in (
        "Required CI at <40-hex head sha>: <n>/<m> success",
        "Required CI at <40-hex head sha>: none declared (stack base)",
        "Lane spec: <owner>/<repo>:<path>@<40-hex commit>",
        "nothing may follow",
        "audit_verdict.py check",
    ):
        assert line in prompt, line


# --------------------------------------------------------------------------- F6


def test_none_declared_parses_and_is_recorded() -> None:
    result = av.parse_comment(_comment(_body(ci=NONE_DECLARED)))
    assert isinstance(result, av.VerdictRecord), result
    assert result.required_ci is not None and result.required_ci.none_declared
    assert not result.required_ci.green
    record = result.to_dict()
    assert record["required_ci"] == {"sha": HEAD, "passed": 0, "total": 0, "none_declared": True}
    av.validate_record(record)  # raises when the record breaks the verdict schema


def test_zero_of_zero_is_malformed_and_names_the_explicit_form() -> None:
    result = av.parse_comment(_comment(_body(ci=f"Required CI at {HEAD}: 0/0 success")))
    assert isinstance(result, av.Refusal) and result.reason == av.REQUIRED_CI_MALFORMED, result
    assert "none declared (stack base)" in result.detail


class _Client:
    def __init__(self, body: str) -> None:
        self.body = body

    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return [_comment(self.body)]


def test_a_pass_stating_none_declared_is_refused_explicitly(monkeypatch) -> None:
    # The lane spec is published (campaign_pack.check returns no Unpublished).
    monkeypatch.setattr(av.campaign_pack, "check", lambda *_a, **_k: object())
    result = av.verify(GH, PR, HEAD, _Client(_body(ci=NONE_DECLARED)))
    assert isinstance(result, av.Refusal), result
    assert result.reason == av.REQUIRED_CI_NONE_DECLARED, result
    assert "none declared (stack base)" in result.detail


class _Verdicts:
    def __init__(self, body: str) -> None:
        self.body = body

    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        return [_comment(self.body)]


class _NoChecks:
    def required_contexts(self, repo: str, pr: int) -> Sequence[str]:
        return ()

    def context_states(self, repo: str, sha: str) -> Mapping[str, str]:
        return {}


class _Facts:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"no merge facts in this test ({name})")


def test_the_merge_precondition_reports_none_declared_explicitly(monkeypatch) -> None:
    monkeypatch.setattr(av.campaign_pack, "check", lambda *_a, **_k: object())
    result = merge_policy.evaluate(
        GH,
        PR,
        HEAD,
        verdict_client=_Verdicts(_body(ci=NONE_DECLARED)),
        checks_client=_NoChecks(),
        merge_facts=_Facts(),
    )
    codes = [finding.code for finding in result.findings]
    assert not result.met
    assert merge_policy.REQUIRED_CI_NONE_DECLARED in codes, result.findings
    assert merge_policy.LIVE_CHECKS_NOT_GREEN not in codes, result.findings
    detail = " ".join(finding.detail for finding in result.findings)
    assert "required CI: none declared (stack base)" in detail


# --------------------------------------------------------------------------- F8


@pytest.mark.parametrize("name", ["auditor_system_prompt", "child_system_prompt"])
def test_guidance_says_one_clone_per_concurrent_job(name: str) -> None:
    prompt = _prompt(name)
    assert "CONCURRENT JOBS" in prompt
    assert "one clone or worktree per lane or PR" in prompt

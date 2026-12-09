"""VAULT-ACCESS E2 (CTO FR-M5): read code-scanning alerts with no operator action.

A ``workflow_dispatch`` workflow whose one job holds ``security-events: read``
reads the code-scanning alerts API with the run's own ``GITHUB_TOKEN`` and
keeps the result as an artifact receipt. No App token, no PAT, no secret.
First use: the #1654 post-hoc read of CodeQL alerts #179-186.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import read_code_scanning_alerts as rcs  # noqa: E402

WORKFLOW = REPO / ".github/workflows/code-scanning-read.yml"


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- workflow


def test_the_workflow_runs_only_on_dispatch() -> None:
    triggers = _workflow()[True]  # YAML 1.1 reads the bare key `on` as True
    assert set(triggers) == {"workflow_dispatch"}


def test_the_job_holds_only_read_permissions() -> None:
    """security-events: read for the alerts; contents: read only to check out the script."""
    wf = _workflow()
    assert wf["permissions"] == {}
    jobs = wf["jobs"]
    assert list(jobs) == ["read"]
    assert jobs["read"]["permissions"] == {"contents": "read", "security-events": "read"}


def test_no_secret_and_no_app_token_is_used() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "secrets." not in text
    assert "create-github-app-token" not in text
    assert "GH_TOKEN: ${{ github.token }}" in text


def test_inputs_reach_run_steps_through_env_only() -> None:
    """No `${{ inputs.* }}` / `${{ github.event.* }}` interpolated into a shell line."""
    for step in _workflow()["jobs"]["read"]["steps"]:
        run = step.get("run", "")
        assert not re.search(r"\$\{\{\s*(inputs|github\.event)\.", run), step.get("name")


def test_every_action_is_pinned_to_a_full_sha() -> None:
    for step in _workflow()["jobs"]["read"]["steps"]:
        uses = step.get("uses")
        if uses:
            assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", uses), uses


def test_the_receipt_is_kept_as_an_artifact() -> None:
    steps = _workflow()["jobs"]["read"]["steps"]
    uploads = [s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    assert uploads[0]["with"]["path"] == "code-scanning-read.json"


# --------------------------------------------------------------------------- script


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("", []),
        ("179-186", list(range(179, 187))),
        ("179, 181,190-191", [179, 181, 190, 191]),
        ("5,5,3", [3, 5]),
    ],
)
def test_alert_numbers_parse(spec: str, expected: list[int]) -> None:
    assert rcs.parse_numbers(spec) == expected


@pytest.mark.parametrize("spec", ["0", "a-b", "9-3", "1-5000", "1;rm -rf /", "-3"])
def test_bad_alert_numbers_are_refused(spec: str) -> None:
    with pytest.raises(ValueError):
        rcs.parse_numbers(spec)


def _alert(n: int, state: str = "open") -> dict:
    return {
        "number": n,
        "state": state,
        "dismissed_reason": None,
        "created_at": "2026-12-01T00:00:00Z",
        "fixed_at": None,
        "html_url": f"https://github.com/o/r/security/code-scanning/{n}",
        "rule": {"id": "py/clear-text-logging", "security_severity_level": "high"},
        "tool": {"name": "CodeQL"},
        "most_recent_instance": {
            "ref": "refs/heads/main",
            "location": {"path": "ops/x.py", "start_line": 12},
            "message": {"text": "This logs a secret"},
        },
    }


def test_named_alerts_are_read_one_by_one_whatever_their_state() -> None:
    calls: list[str] = []

    def fetch(path: str) -> object:
        calls.append(path)
        n = int(path.rsplit("/", 1)[1])
        return _alert(n, "fixed" if n % 2 else "dismissed")

    receipt = rcs.read(
        "Quantum-L9/Cursor-Governance", numbers=[179, 180], state="open", tool="", fetch=fetch
    )
    assert calls == [
        "repos/Quantum-L9/Cursor-Governance/code-scanning/alerts/179",
        "repos/Quantum-L9/Cursor-Governance/code-scanning/alerts/180",
    ]
    assert receipt["schema"] == rcs.SCHEMA
    assert [a["number"] for a in receipt["alerts"]] == [179, 180]
    first = receipt["alerts"][0]
    assert first == {
        "number": 179,
        "state": "fixed",
        "rule": "py/clear-text-logging",
        "severity": "high",
        "tool": "CodeQL",
        "path": "ops/x.py",
        "line": 12,
        "message": "This logs a secret",
        "ref": "refs/heads/main",
        "dismissed_reason": None,
        "created_at": "2026-12-01T00:00:00Z",
        "fixed_at": None,
        "html_url": "https://github.com/o/r/security/code-scanning/179",
    }
    assert receipt["errors"] == []


def test_a_listing_pages_until_a_short_page() -> None:
    pages = {1: [_alert(n) for n in range(1, 101)], 2: [_alert(101)]}
    calls: list[str] = []

    def fetch(path: str) -> object:
        calls.append(path)
        page = int(re.search(r"[?&]page=(\d+)", path).group(1))
        return pages.get(page, [])

    receipt = rcs.read("o/r", numbers=[], state="open", tool="CodeQL", fetch=fetch)
    assert len(receipt["alerts"]) == 101
    assert len(calls) == 2
    for part in ("state=open", "tool_name=CodeQL", "per_page=100"):
        assert part in calls[0]


def test_a_refused_read_is_kept_as_evidence_not_dropped() -> None:
    def fetch(path: str) -> object:
        raise rcs.ReadError(403, '{"message":"Resource not accessible by integration"}')

    receipt = rcs.read("o/r", numbers=[179], state="open", tool="", fetch=fetch)
    assert receipt["alerts"] == []
    assert receipt["errors"] == [
        {
            "target": "alerts/179",
            "status": 403,
            "error": '{"message":"Resource not accessible by integration"}',
        }
    ]


def test_bad_state_and_repo_are_refused() -> None:
    with pytest.raises(ValueError):
        rcs.read("o/r", numbers=[], state="everything", tool="", fetch=lambda _p: [])
    with pytest.raises(ValueError):
        rcs.read("o/r/../x", numbers=[], state="open", tool="", fetch=lambda _p: [])


def test_cli_writes_the_receipt_and_exits_nonzero_on_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fetch(path: str) -> object:
        if path.endswith("/180"):
            raise rcs.ReadError(404, "Not Found")
        return _alert(int(path.rsplit("/", 1)[1]))

    monkeypatch.setattr(rcs, "gh_fetch", fetch)
    out = tmp_path / "r.json"
    code = rcs.main(["--repo", "o/r", "--numbers", "179-180", "--out", str(out)])
    receipt = json.loads(out.read_text(encoding="utf-8"))
    assert code == 1
    assert [a["number"] for a in receipt["alerts"]] == [179]
    assert receipt["errors"][0]["status"] == 404

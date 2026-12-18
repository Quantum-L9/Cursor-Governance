"""pr_live: one REST read says whether a PR is still open at the head being worked on.

The cases a remediation lane gets wrong without it: testing or publishing onto a
PR that already merged or closed, and working from a head that moved. Unreadable
state must never read as "open".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pr_live  # noqa: E402

SLUG = "octo/widgets"
HEAD = "a" * 40
OTHER = "b" * 40


@pytest.fixture
def probe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Write the injected PR-state probe file and point merged_state at it."""

    def write(entry: Any, pr: int = 7) -> None:
        path = tmp_path / "probe.json"
        path.write_text(json.dumps({f"{SLUG}#{pr}": entry}), encoding="utf-8")
        monkeypatch.setenv("L9_STACK_PROBE_FILE", str(path))

    return write


def test_open_without_expected_head_is_exit_0(probe: Any) -> None:
    probe({"state": "open", "head": HEAD})
    result = pr_live.check(SLUG, 7)
    assert result["status"] == "open"
    assert result["exit_code"] == 0
    assert result["head"] == HEAD


def test_open_at_expected_head_is_exit_0_full_and_short_sha(probe: Any) -> None:
    probe({"state": "open", "head": HEAD})
    assert pr_live.check(SLUG, 7, HEAD)["exit_code"] == 0
    assert pr_live.check(SLUG, 7, HEAD[:7].upper())["exit_code"] == 0


def test_head_moved_is_exit_4(probe: Any) -> None:
    probe({"state": "open", "head": OTHER})
    result = pr_live.check(SLUG, 7, HEAD)
    assert result["status"] == "head_moved"
    assert result["exit_code"] == 4
    assert OTHER in pr_live.render(result)
    assert "Re-plan" in pr_live.render(result)


def test_merged_is_exit_3_with_who_and_when_in_est(probe: Any) -> None:
    probe(
        {
            "state": "closed",
            "merged": True,
            "merged_by": "octocat",
            "merged_at": "2026-12-18T17:41:00Z",
            "merge_commit_sha": "c" * 40,
            "head": HEAD,
        }
    )
    result = pr_live.check(SLUG, 7, HEAD)
    assert result["status"] == "merged"
    assert result["exit_code"] == 3
    line = pr_live.render(result)
    assert "by octocat" in line
    assert "2026-12-18 12:41 PM EST" in line
    assert "Stop work on this PR" in line


def test_merged_wins_over_a_moved_head(probe: Any) -> None:
    probe({"state": "closed", "merged": True, "merged_by": "octocat", "head": OTHER})
    assert pr_live.check(SLUG, 7, HEAD)["exit_code"] == 3


def test_closed_unmerged_is_exit_3_with_when_in_est(probe: Any) -> None:
    probe({"state": "closed", "merged": False, "closed_at": "2026-12-18T04:05:00Z", "head": HEAD})
    result = pr_live.check(SLUG, 7)
    assert result["status"] == "closed"
    assert result["exit_code"] == 3
    # 04:05 UTC is the previous evening at UTC-5.
    assert "2026-12-17 11:05 PM EST" in pr_live.render(result)


def test_probe_entry_without_a_state_is_unavailable_not_open(probe: Any) -> None:
    probe({"head": HEAD})
    result = pr_live.check(SLUG, 7, HEAD)
    assert result["status"] == "unavailable"
    assert result["exit_code"] == 5


def test_pr_absent_from_the_probe_is_unavailable(probe: Any) -> None:
    probe({"state": "open", "head": HEAD}, pr=8)
    assert pr_live.check(SLUG, 7)["exit_code"] == 5


def test_open_without_a_full_head_sha_is_unavailable(probe: Any) -> None:
    probe({"state": "open", "head": "abc123"})
    assert pr_live.check(SLUG, 7)["exit_code"] == 5


def test_unreadable_probe_file_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(bad))
    result = pr_live.check(SLUG, 7)
    assert result["exit_code"] == 5
    assert "could not be read" in result["reason"]


def test_too_short_expected_head_is_refused(probe: Any) -> None:
    probe({"state": "open", "head": HEAD})
    assert pr_live.check(SLUG, 7, "aaa")["exit_code"] == 5


def test_live_path_makes_exactly_one_rest_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    routes: list[str] = []

    def rest(route: str) -> dict[str, Any]:
        routes.append(route)
        return {
            "state": "closed",
            "merged": True,
            "merged_by": {"login": "octocat"},
            "merged_at": "2026-12-18T17:41:00Z",
            "merge_commit_sha": "c" * 40,
            "head": {"sha": HEAD},
        }

    monkeypatch.setattr(pr_live.stack_safe_merge, "_gh_rest_json", rest)
    result = pr_live.check(SLUG, 7)
    assert routes == [f"repos/{SLUG}/pulls/7"]
    assert result["status"] == "merged"
    assert result["by"] == "octocat"
    assert result["when_est"] == "2026-12-18 12:41 PM EST"


def test_live_read_failure_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)

    def rest(route: str) -> dict[str, Any]:
        raise RuntimeError("gh api failed: 502")

    monkeypatch.setattr(pr_live.stack_safe_merge, "_gh_rest_json", rest)
    result = pr_live.check(SLUG, 7)
    assert result["exit_code"] == 5
    assert "502" in result["reason"]


@pytest.mark.parametrize(
    ("entry", "head", "code", "stream"),
    [
        ({"state": "open", "head": HEAD}, HEAD, 0, "out"),
        ({"state": "closed", "merged": True, "merged_by": "octocat", "head": HEAD}, HEAD, 3, "err"),
        ({"state": "open", "head": OTHER}, HEAD, 4, "err"),
        ({"head": HEAD}, HEAD, 5, "err"),
    ],
)
def test_cli_exit_codes(
    probe: Any,
    capsys: pytest.CaptureFixture[str],
    entry: dict[str, Any],
    head: str,
    code: int,
    stream: str,
) -> None:
    probe(entry)
    assert pr_live.main(["check", "--repo", SLUG, "--pr", "7", "--head", head]) == code
    captured = capsys.readouterr()
    assert f"{SLUG}#7" in (captured.out if stream == "out" else captured.err)


def test_cli_json_carries_the_verdict(probe: Any, capsys: pytest.CaptureFixture[str]) -> None:
    probe({"state": "open", "head": HEAD})
    assert pr_live.main(["check", "--repo", SLUG, "--pr", "7", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "open"
    assert payload["exit_code"] == 0


def test_est_is_fixed_utc_minus_5_am_pm() -> None:
    assert pr_live.est("2026-07-01T14:30:00Z") == "2026-07-01 09:30 AM EST"
    assert pr_live.est(None) == "time not reported"
    assert pr_live.est("soon").startswith("time unparseable")

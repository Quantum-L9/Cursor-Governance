"""The trusted replay's data-only bundle extraction fails closed on every non-regular entry."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
EXTRACTOR = REPO / "tools/authority/extract_bundle_data.py"
TRUSTED = REPO / ".github/workflows/l9-projection-bundle-trusted-replay.yml"
ROOT = "generated/governance/architecture_intelligence"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@invalid", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


class Subject:
    """An untrusted repository whose commit carries a bundle directory."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir()
        _git(root, "init", "-q")
        self.bundle = root / ROOT
        (self.bundle / "projections").mkdir(parents=True)
        (self.bundle / "bundle.lock.json").write_text('{"schema": "x"}\n')
        (self.bundle / "projections/a.projection.json").write_text('{"a": 1}\n')

    def commit(self) -> str:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "subject")
        return _git(self.root, "rev-parse", "HEAD")


def _extract(subject: Subject, commit: str, dest: Path, path: str = ROOT) -> tuple[int, dict]:
    completed = subprocess.run(
        [
            sys.executable,
            str(EXTRACTOR),
            "--git-dir",
            str(subject.root),
            "--commit",
            commit,
            "--path",
            path,
            "--dest",
            str(dest),
        ],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    return completed.returncode, json.loads(completed.stdout)


def _refused(result: tuple[int, dict], reason: str, dest: Path) -> dict:
    code, report = result
    assert (code, report["status"], report["reason"]) == (1, "REFUSED", reason), report
    assert not dest.exists(), "a refused extraction must write nothing"
    return report


@pytest.fixture
def subject(tmp_path: Path) -> Subject:
    return Subject(tmp_path / "subject")


def test_regular_bundle_is_extracted_byte_for_byte(subject: Subject, tmp_path: Path) -> None:
    commit = subject.commit()
    dest = tmp_path / "out"
    code, report = _extract(subject, commit, dest)
    assert (code, report["status"], report["files"]) == (0, "EXTRACTED", 2), report
    for rel in ("bundle.lock.json", "projections/a.projection.json"):
        assert (dest / rel).read_bytes() == (subject.bundle / rel).read_bytes()
        assert stat.S_IMODE((dest / rel).stat().st_mode) == 0o600
        assert not (dest / rel).is_symlink()


@pytest.mark.parametrize("target", ["../../../../etc/passwd", "bundle.lock.json", "/etc/passwd"])
def test_symlink_is_refused(subject: Subject, tmp_path: Path, target: str) -> None:
    (subject.bundle / "projections/link.projection.json").symlink_to(target)
    report = _refused(
        _extract(subject, subject.commit(), tmp_path / "out"), "NON_REGULAR_ENTRY", tmp_path / "out"
    )
    assert report["detail"]["entries"][0]["mode"] == "120000"


def test_gitlink_is_refused(subject: Subject, tmp_path: Path) -> None:
    subject.commit()
    foreign = _git(subject.root, "rev-parse", "HEAD")
    _git(subject.root, "update-index", "--add", "--cacheinfo", f"160000,{foreign},{ROOT}/vendored")
    _git(subject.root, "commit", "-q", "-m", "gitlink")
    commit = _git(subject.root, "rev-parse", "HEAD")
    report = _refused(
        _extract(subject, commit, tmp_path / "out"), "NON_REGULAR_ENTRY", tmp_path / "out"
    )
    assert report["detail"]["entries"][0] == {
        "path": f"{ROOT}/vendored",
        "mode": "160000",
        "type": "commit",
    }


def test_executable_file_is_refused(subject: Subject, tmp_path: Path) -> None:
    script = subject.bundle / "projections/run.sh"
    script.write_text("#!/bin/sh\necho pwned\n")
    script.chmod(0o755)
    report = _refused(
        _extract(subject, subject.commit(), tmp_path / "out"), "NON_REGULAR_ENTRY", tmp_path / "out"
    )
    assert report["detail"]["entries"][0]["mode"] == "100755"


def test_bundle_root_that_is_a_symlink_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "subject"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "real").mkdir()
    (root / "real/bundle.lock.json").write_text("{}\n")
    (root / "generated/governance").mkdir(parents=True)
    (root / ROOT).symlink_to("../../real")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "symlinked root")
    subject = Subject.__new__(Subject)
    subject.root = root
    _refused(
        _extract(subject, _git(root, "rev-parse", "HEAD"), tmp_path / "out"),
        "NON_REGULAR_ENTRY",
        tmp_path / "out",
    )


def test_bundle_below_a_symlinked_ancestor_is_refused_as_absent(tmp_path: Path) -> None:
    root = tmp_path / "subject"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "elsewhere/governance/architecture_intelligence").mkdir(parents=True)
    (root / "elsewhere/governance/architecture_intelligence/bundle.lock.json").write_text("{}\n")
    (root / "generated").symlink_to("elsewhere")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "symlinked ancestor")
    subject = Subject.__new__(Subject)
    subject.root = root
    _refused(
        _extract(subject, _git(root, "rev-parse", "HEAD"), tmp_path / "out"),
        "BUNDLE_ABSENT",
        tmp_path / "out",
    )


def test_absent_bundle_is_refused(subject: Subject, tmp_path: Path) -> None:
    commit = subject.commit()
    _refused(
        _extract(subject, commit, tmp_path / "out", path="generated/nothing"),
        "BUNDLE_ABSENT",
        tmp_path / "out",
    )


@pytest.mark.parametrize("path", ["../outside", "/etc", "generated/../etc", "a//b", ""])
def test_unsafe_path_argument_is_refused(subject: Subject, tmp_path: Path, path: str) -> None:
    _refused(
        _extract(subject, subject.commit(), tmp_path / "out", path=path),
        "UNSAFE_PATH",
        tmp_path / "out",
    )


@pytest.mark.parametrize(
    ("commit", "reason"),
    [("not-a-sha", "COMMIT_MALFORMED"), ("0" * 40, "GIT_OBJECT_UNRESOLVED")],
)
def test_bad_commit_is_refused(subject: Subject, tmp_path: Path, commit: str, reason: str) -> None:
    subject.commit()
    _refused(_extract(subject, commit, tmp_path / "out"), reason, tmp_path / "out")


def test_existing_destination_is_refused(subject: Subject, tmp_path: Path) -> None:
    dest = tmp_path / "out"
    dest.mkdir()
    code, report = _extract(subject, subject.commit(), dest)
    assert (code, report["reason"]) == (1, "DESTINATION_EXISTS")
    assert list(dest.iterdir()) == []


def test_trusted_workflow_reads_pull_requests_only_as_data() -> None:
    workflow = yaml.safe_load(TRUSTED.read_text())
    triggers = workflow[True] if True in workflow else workflow["on"]
    # TRUSTED-REPLAY-TRIGGER (master ruling M-ANS-CG-117): pull_request replaces
    # pull_request_target, whose runs all ended in startup_failure from 2026-12-03. A fork
    # pull request must run no job, so no fork code ever meets GH_TOKEN.
    assert "pull_request_target" not in triggers
    same_repo = "github.event.pull_request.head.repo.full_name == github.repository"
    replay_if = " ".join(str(workflow["jobs"]["replay"].get("if", "")).split())
    assert same_repo in replay_if, "replay must skip fork pull requests"
    # M-ANS-CG-228: the status job never runs on pull_request, so no fork or same-repository
    # pull request ever posts the attestation's commit status.
    status_if = " ".join(str(workflow["jobs"]["status"].get("if", "")).split())
    assert "github.event_name != 'pull_request'" in status_if
    text = TRUSTED.read_text()
    assert "tar -x" not in text and "git archive" not in text
    assert "tools/authority/extract_bundle_data.py" in text
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            with_ = step.get("with") or {}
            if "secrets.GH_TOKEN" in json.dumps(step):
                # The credential appears only on checkouts of the two private repositories
                # replay reads (the pinned compiler, and Quantum-L9/.github since it went
                # private on 2026-11-16), and is never persisted.
                assert step["uses"].startswith("actions/checkout@")
                assert with_["repository"] in {
                    "Quantum-L9/l9-semantic-compiler-engine",
                    "Quantum-L9/.github",
                }
                assert with_["persist-credentials"] is False
            if str(step.get("uses", "")).startswith("actions/checkout@"):
                ref = str(with_.get("ref", ""))
                assert "pull_request.head" not in ref, "the pull request head is never checked out"
            if str(step.get("uses", "")).startswith("actions/upload-artifact@"):
                assert str(with_["path"]).endswith("attestation.json"), (
                    "only the attestation uploads"
                )


def test_trusted_workflow_holds_no_repository_publication_authority() -> None:
    """Replay attests; repository changes publish only through the Cursor-Governance SSOT."""
    workflow = yaml.safe_load(TRUSTED.read_text())
    triggers = workflow[True] if True in workflow else workflow["on"]
    assert set(triggers) == {"pull_request", "push", "workflow_dispatch"}
    assert set(triggers["workflow_dispatch"]["inputs"]) == {"subject_pr"}
    assert set(workflow["jobs"]) == {"replay", "status"}
    # TRUSTED-REPLAY-TRIGGER: a fork pull request runs no job, and the driver is never the
    # pull request's merge commit (github.sha on pull_request).
    same_repo = "github.event.pull_request.head.repo.full_name == github.repository"
    assert same_repo in " ".join(str(workflow["jobs"]["replay"].get("if", "")).split())
    checkout = next(
        step
        for step in workflow["jobs"]["replay"]["steps"]
        if step.get("with", {}).get("path") == "trusted"
    )
    assert checkout["with"]["ref"] == (
        "${{ github.event_name == 'pull_request' && "
        "github.event.repository.default_branch || github.sha }}"
    )
    assert workflow["permissions"] == {}
    for name, job in workflow["jobs"].items():
        granted = {scope for scope, level in job["permissions"].items() if level == "write"}
        assert granted <= ({"statuses"} if name == "status" else set()), (name, granted)
    text = TRUSTED.read_text()
    for forbidden in (
        "git push",
        "git commit",
        "git switch",
        "gh pr create",
        "pulls --method POST",
    ):
        assert forbidden not in text, forbidden


# --- Master ruling M-ANS-CG-228 (audit F03): a pull_request run is advisory -----------------
# Under pull_request the definition comes from the pull request, so its verdict is never the
# attestation. The authoritative attestation is the push-to-main run.

REPLAY_STATUS_CONTEXT = "l9/projection-bundle-trusted-replay"
NAMED_STATUS_CONSUMERS = ("ops/autonomy/merge_policy.py", "ops/autonomy/pr_board.py")
CODE_ROOTS = ("ops", "skills", "tools", "autonomy", "environment")


def test_trusted_replay_pull_request_run_posts_no_commit_status() -> None:
    jobs = yaml.safe_load(TRUSTED.read_text())["jobs"]
    status_if = " ".join(str(jobs["status"].get("if", "")).split())
    assert "github.event_name != 'pull_request'" in status_if, status_if
    writers = {
        name
        for name, job in jobs.items()
        if (job.get("permissions") or {}).get("statuses") == "write"
    }
    assert writers == {"status"}, writers
    replay_steps = " ".join(str(step) for step in jobs["replay"]["steps"])
    assert "/statuses/" not in replay_steps, "the replay job must post no commit status"


def test_merge_policy_pr_board_and_admission_consume_no_replay_status() -> None:
    listed = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--", *CODE_ROOTS],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    code = [
        path
        for path in listed
        if path.endswith(".py") and "/tests/" not in f"/{path}" and "/test_" not in f"/{path}"
    ]
    for consumer in NAMED_STATUS_CONSUMERS:
        assert consumer in code, f"{consumer} must exist and be scanned"
    consumers = [
        path
        for path in code
        if REPLAY_STATUS_CONTEXT in (REPO / path).read_text(encoding="utf-8", errors="replace")
    ]
    assert consumers == [], consumers


# --- A profile the pull request introduces (CONTROL-PLANE-ADMISSION-RECOVERY) ---------------
# The replay driver comes from protected main, so it cannot know a profile the pull request
# registers. On the advisory pull_request run that is its own verdict, not a replay failure;
# the authoritative push-to-main run still fails closed on it, and a real mismatch still fails.


def _attest(tmp_path: Path, **env: str) -> dict[str, str]:
    steps = yaml.safe_load(TRUSTED.read_text())["jobs"]["replay"]["steps"]
    (step,) = [s for s in steps if s.get("id") == "attest"]
    output = tmp_path / "output"
    output.write_text("")
    base = {
        "PRESENT": "true",
        "TRUSTED": "true",
        "AUTHORITY_TRUSTED": "true",
        "DRIVER": "true",
        "PROFILE_KNOWN": "true",
        "EVENT": "pull_request",
        "REPLAY_EXIT": "",
        "SUBJECT": "a" * 40,
        "COMPILER": "b" * 40,
        "AUTHORITY": "c" * 40,
        "DIGEST": "sha256:" + "d" * 64,
        "DRIVER_REF": "e" * 40,
        "BUNDLE": "autonomy",
        "PROFILE": "l9.projection/autonomy@1",
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
        "RUNNER_TEMP": str(tmp_path),
        "PATH": os.environ["PATH"],
    }
    subprocess.run(["bash", "-e", "-c", step["run"]], env={**base, **env}, check=True)
    return dict(line.split("=", 1) for line in output.read_text().splitlines() if "=" in line)


@pytest.mark.parametrize(
    ("env", "verdict", "reason"),
    [
        (
            {"PROFILE_KNOWN": "false", "EVENT": "pull_request"},
            "NOT_APPLICABLE",
            "PROFILE_NOT_ON_PROTECTED_MAIN",
        ),
        ({"PROFILE_KNOWN": "false", "EVENT": "push"}, "FAIL", "PROFILE_NOT_ON_PROTECTED_MAIN"),
        ({"PROFILE_KNOWN": "true", "REPLAY_EXIT": "2"}, "FAIL", "REPLAY_MISMATCH_OR_ERROR"),
        ({"PROFILE_KNOWN": "true", "REPLAY_EXIT": "0"}, "PASS", "BYTE_FOR_BYTE_MATCH"),
    ],
)
def test_an_unregistered_profile_is_not_applicable_only_on_the_advisory_run(
    tmp_path: Path, env: dict[str, str], verdict: str, reason: str
) -> None:
    out = _attest(tmp_path, **env)
    assert (out["verdict"], out["reason"]) == (verdict, reason)


def test_the_replay_never_runs_a_profile_the_trusted_driver_does_not_register() -> None:
    steps = yaml.safe_load(TRUSTED.read_text())["jobs"]["replay"]["steps"]
    (replay,) = [s for s in steps if s.get("id") == "replay"]
    assert "steps.gate.outputs.profile_known == 'true'" in replay["if"]

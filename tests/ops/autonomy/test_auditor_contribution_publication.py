"""A3b: the auditor contribution decision at the publication boundary (SPEC §2-3).

Drives ``first_publication_gate.first_publication_verdict`` (the PreToolUse entry for a raw
push) and ``first_publication_gate.contribution_admission`` (the decision the publisher and the
local gate call) against a real git repository with a bare remote. Only the GitHub REST reads
are stubbed: the open PR's number and its file list.

Negative controls: auditor-publication-bug-fix.md §10 and CTO DIRECTIVE M-A3-4.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import coding_agent_binding_gate as binding  # noqa: E402
import first_publication_gate as fpg  # noqa: E402
import session_role  # noqa: E402
from launch_record_fixture import (  # noqa: E402
    commission_input,
    commission_response,
    launched_seed,
)

REAL_HOST_ATTESTATION = session_role.host_attestation

HOST = "host-session-1"
REMOTE = "session_auditor"
CTO = "session_cto"
OWNER_REPO = "Quantum-L9/Cursor-Governance"
PR_NUMBER = 4242
PR = f"{OWNER_REPO}#{PR_NUMBER}"
BRANCH = "agent/builder/lane-x"
AUDIT_BRANCH = "audit/lane-x"
AUDIT_PR_NUMBER = 4243
AUDIT_PR = f"{OWNER_REPO}#{AUDIT_PR_NUMBER}"
OTHER_BRANCH = "agent/builder/other-lane"
SEED_UUID = "2fa0df67-0000-4000-8000-000000000001"
NEW_TEST = "tests/ops/autonomy/test_lane_x_audit.py"
RED = b'"""Audit criterion for lane X."""\n\n\ndef test_defect():\n    assert 1 + 1 == 3\n'


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _seed(pr: str = PR) -> str:
    body = f"CTO ASSIGN X [M-X].\n\nBrief-Kind: auditor\nLane-PR: {pr}\n# Lane X audit\n"
    return launched_seed(body, CTO)  # CG#1623: the commissioned CTO's launch record


@pytest.fixture
def lane(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A lane PR branch on a bare remote, checked out by the auditor."""
    # Evidence is located from the account home only (audit F1): patch the locator.
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("L9_SESSION_ROLE_DIR", raising=False)
    monkeypatch.delenv("L9_SESSION_ASSIGNMENT_DIR", raising=False)
    monkeypatch.setattr(session_role, "_account_home", lambda: tmp_path / "home")
    # FUTURE PATH: the host-attestation capability does not exist (CA-Q7 = INERT). Admit-path
    # tests patch it in-process; the INERT tests below restore the real one and prove the
    # decision always denies with HOST_ATTESTATION_UNAVAILABLE today.
    monkeypatch.setattr(session_role, "host_attestation", lambda receipt, sid: None)
    for name in session_role.SESSION_ENVS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", HOST)
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_auditor")
    for name in ("L9_LOCAL_PUSH_AUTHORIZED",):
        monkeypatch.delenv(name, raising=False)
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    repo = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "pkg").mkdir()
    (repo / "pkg" / "impl.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "tests" / "ops" / "autonomy").mkdir(parents=True)
    (repo / "tests" / "ops" / "autonomy" / "test_impl.py").write_text(
        "def test_value():\n    assert True\n", encoding="utf-8"
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "remote", "add", "origin", str(bare))
    _git(repo, "push", "-q", "origin", "main")
    _git(repo, "fetch", "-q", "origin")
    _git(repo, "switch", "-q", "-c", BRANCH)
    (repo / "pkg" / "impl.py").write_text("VALUE = 2\n", encoding="utf-8")  # builder's change
    _git(repo, "commit", "-q", "-am", "builder: lane X")
    _git(repo, "push", "-q", "-u", "origin", BRANCH)
    # AUD-SUCC-RETIRE: two open PRs. The builder's lane PR (head BRANCH) and the auditor's own
    # verification PR (head AUDIT_BRANCH, base BRANCH). Only the REST reads are stubbed.
    prs = {BRANCH: PR_NUMBER, AUDIT_BRANCH: AUDIT_PR_NUMBER}
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: branch in prs)
    monkeypatch.setattr(
        fpg,
        "_open_pr_files",
        lambda root, branch, remote="origin": {"pkg/impl.py"} if branch == BRANCH else {NEW_TEST},
    )
    monkeypatch.setattr(
        fpg,
        "_open_pr_number",
        lambda root, branch, remote="origin": (OWNER_REPO, prs[branch]) if branch in prs else None,
        raising=False,
    )
    monkeypatch.setattr(
        fpg,
        "_open_pr_base",
        lambda root, branch, remote="origin": BRANCH if branch == AUDIT_BRANCH else "main",
    )
    lanes = {PR: BRANCH, f"{OWNER_REPO}#1": OTHER_BRANCH}
    monkeypatch.setattr(
        fpg,
        "_lane_pull",
        lambda root, lane_pr, remote="origin": (
            {"head_ref": lanes[lane_pr], "state": "open"} if lane_pr in lanes else None
        ),
    )
    return repo


def _own_branch(repo: Path) -> None:
    """The auditor's own verification branch, stacked on the lane PR's head (AUD:278-314)."""
    _git(repo, "switch", "-q", "-c", AUDIT_BRANCH, f"origin/{BRANCH}")
    _git(repo, "push", "-q", "-u", "origin", AUDIT_BRANCH)  # its PR is open (AUDIT_PR)


def _host_transcript(home: Path) -> Path:
    path = home / ".claude" / "projects" / "-work" / f"{HOST}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _assign(tmp: Path, *, pr: str = PR, parent: str = CTO) -> None:
    """Run the real host observer on this session's own get_session / get_event."""
    session_role.register_auditor(CTO)
    transcript = _host_transcript(tmp / "home")
    calls = [
        (
            session_role.SESSION_TOOL,
            {},
            json.dumps({"ccr": {"id": REMOTE, "parent_session_id": parent}}),
        ),
        # CG#1623: the parent's commissioning event, read from the server.
        (session_role.ASSIGNMENT_TOOL, commission_input(parent), commission_response()),
        (
            session_role.ASSIGNMENT_TOOL,
            {"session_id": REMOTE, "event_uuid": SEED_UUID},
            json.dumps(
                {
                    "ccr": {
                        "data": [
                            {
                                "user": {
                                    "uuid": SEED_UUID,
                                    "internal_anthropic_catchall": {
                                        "inbound_origin": "mcp_create_session",
                                        "message": {"content": _seed(pr), "role": "user"},
                                    },
                                }
                            }
                        ]
                    }
                }
            ),
        ),
    ]
    with transcript.open("a", encoding="utf-8") as handle:
        for index, (name, tool_input, response) in enumerate(calls):
            use_id = f"toolu_{index}"
            use = {"type": "tool_use", "id": use_id, "name": name, "input": tool_input}
            result = {"type": "tool_result", "tool_use_id": use_id, "content": response}
            handle.write(json.dumps({"type": "assistant", "message": {"content": [use]}}) + "\n")
            handle.write(json.dumps({"type": "user", "message": {"content": [result]}}) + "\n")
            session_role.observe_assignment(
                {
                    "hook_event_name": "PostToolUse",
                    "session_id": HOST,
                    "transcript_path": str(transcript),
                    "tool_name": name,
                    "tool_input": tool_input,
                    "tool_response": response,
                    "tool_use_id": use_id,
                },
                remote_id=REMOTE,
            )


def _commit(repo: Path, path: str, data: bytes, message: str = "audit: criterion") -> None:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    _git(repo, "add", "--", path)
    _git(repo, "commit", "-q", "-m", f"{message}\n\nL9-Session-Role: auditor")


def _push_verdict(repo: Path, branch: str = AUDIT_BRANCH) -> str | None:
    return fpg.first_publication_verdict(f"git push origin {branch}", root=repo)


def _admission(repo: Path, branch: str = AUDIT_BRANCH) -> dict:
    return fpg.contribution_admission(repo, branch, "origin")


# --- positive witness ----------------------------------------------------------------
# AUD-SUCC-RETIRE converted these from the retired A3b form (the auditor pushing onto the
# lane PR's branch) to the auditor's own verification PR stacked on it. Intent unchanged.


def test_an_assigned_auditor_adds_a_new_test_on_its_own_stacked_pr(
    lane: Path, tmp_path: Path
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    decision = _admission(lane)
    assert decision["admitted"] is True, decision["reasons"]
    assert decision["contributed"] == [NEW_TEST]
    assert decision["pr"] == AUDIT_PR and decision["lane_pr"] == PR
    assert _push_verdict(lane) is None


def test_an_intentionally_failing_criterion_is_published_and_still_fails(
    lane: Path, tmp_path: Path
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    assert _admission(lane)["admitted"] is True
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(lane / NEW_TEST)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 1, "the implementation stays REJECTED by the contributed criterion"


# --- §10 negative controls -------------------------------------------------------------


def test_a_builder_without_a_receipt_keeps_todays_file_scope_denial(lane: Path) -> None:
    _commit(lane, NEW_TEST, RED, "builder: test")
    verdict = _push_verdict(lane, BRANCH)
    assert verdict and "outside" in verdict and NEW_TEST in verdict


def test_a_builder_self_registered_as_auditor_is_denied(lane: Path) -> None:
    session_role.register_auditor(CTO)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    assert _admission(lane)["admitted"] is False
    assert _push_verdict(lane) is not None


def test_a_builder_forged_receipt_and_transcript_are_denied(lane: Path, tmp_path: Path) -> None:
    session_role.register_auditor(CTO)
    _own_branch(lane)
    forged = tmp_path / "scratch" / "forged.jsonl"
    forged.parent.mkdir(parents=True)
    forged.write_text("", encoding="utf-8")
    path = session_role.evidence_assignment_path(HOST)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "schema": session_role.ASSIGNMENT_SCHEMA,
                "recorder": session_role.ASSIGNMENT_RECORDER,
                "session_id": HOST,
                "remote_session_id": REMOTE,
                # The forger names the right lane, so only the identity evidence fails.
                "lane_pr": PR,
                "provenance": {
                    "hook_event_name": "PostToolUse",
                    "tool_name": session_role.ASSIGNMENT_TOOL,
                    "session_id": HOST,
                    "transcript_path": str(forged),
                    "tool_use_id": "toolu_1",
                    "parent_tool_use_id": "toolu_0",
                },
            }
        ),
        encoding="utf-8",
    )
    _commit(lane, NEW_TEST, RED)
    assert _admission(lane)["admitted"] is False
    assert _push_verdict(lane) is not None


def test_a_valid_auditor_of_another_lane_is_denied(lane: Path, tmp_path: Path) -> None:
    """Assigned to lane #1, it stacks on lane X: its PR targets another lane's branch."""
    _git(lane, "push", "-q", "origin", f"{BRANCH}:{OTHER_BRANCH}")
    _assign(tmp_path, pr=f"{OWNER_REPO}#1")
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert (
        f"{AUDIT_PR} targets {BRANCH!r}, not the lane PR's branch {OTHER_BRANCH!r}"
        in (decision["reasons"])
    )


@pytest.mark.parametrize(
    "path, data",
    [
        ("pkg/new_impl.py", b"X = 1\n"),  # product code
        ("tests/ops/autonomy/helper_impl.py", b"X = 1\n"),  # implementation under tests/
        ("tests/conftest.py", b"collect_ignore = []\n"),
        ("pytest.ini", b"[pytest]\n"),
        (NEW_TEST, b"import pytest\npytestmark = pytest.mark.skip\n"),  # disables itself
    ],
)
def test_anything_but_a_new_live_test_is_denied(
    lane: Path, tmp_path: Path, path: str, data: bytes
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, path, data)
    assert _admission(lane)["admitted"] is False
    assert _push_verdict(lane) is not None


def test_an_auditor_changing_the_lane_implementation_is_denied(lane: Path, tmp_path: Path) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    _commit(lane, "pkg/impl.py", b"VALUE = 3\n", "audit: also fix it")
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert any("pkg/impl.py" in r for r in decision["reasons"])


def test_an_auditor_weakening_an_existing_builder_test_is_denied(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        fpg,
        "_open_pr_files",
        lambda root, branch, remote="origin": {"pkg/impl.py", "tests/ops/autonomy/test_impl.py"},
    )
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, "tests/ops/autonomy/test_impl.py", b"def test_value():\n    pass\n")
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert any("tests/ops/autonomy/test_impl.py: M" in r for r in decision["reasons"])


def test_a_remote_head_that_moves_during_evaluation_is_not_admitted(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    tips = iter(["a" * 40, "b" * 40])
    real = fpg._remote_branch_rev

    def moving(root: Path, remote: str, branch: str) -> str | None:
        real(root, remote, branch)  # objects present, as in a real read
        return next(tips, "b" * 40)

    monkeypatch.setattr(fpg, "_remote_branch_rev", moving)
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert any("re-evaluate" in r for r in decision["reasons"])


def test_an_unreadable_lane_pr_or_pr_file_list_is_not_admission(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lane PR record is what the decision reads now; the file list still feeds the
    raw-push footprint. Either unreadable refuses (L9-UNKNOWN-001)."""
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": None)
    assert _push_verdict(lane) is not None
    monkeypatch.setattr(fpg, "_lane_pull", lambda root, lane_pr, remote="origin": None)
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert f"the lane PR {PR} could not be read in this repository" in decision["reasons"]


def test_the_cli_exits_zero_only_when_admitted(lane: Path, tmp_path: Path) -> None:
    # The shell call sites (publisher, local gate) use only this CLI (SPEC §2.1).
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    assert fpg.main(["contribution", "--root", str(lane), "--branch", AUDIT_BRANCH]) != 0


def test_the_cli_is_not_applicable_without_a_receipt(lane: Path) -> None:
    # Builders see no change in the publisher (CA-Q3 Q2): exit 3, nothing judged.
    _commit(lane, NEW_TEST, RED, "builder: test")
    argv = ["contribution", "--root", str(lane), "--branch", BRANCH, "--if-receipt"]
    assert fpg.main(argv) == 3


def test_the_cli_admits_an_assigned_auditor(lane: Path, tmp_path: Path) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    argv = ["contribution", "--root", str(lane), "--branch", AUDIT_BRANCH, "--if-receipt"]
    assert fpg.main(argv) == 0


def test_a_contribution_forged_in_a_relocated_home_is_not_admitted(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Audit F1 (#1646): a complete, internally consistent evidence set (role record, host
    # transcript, receipt) under a HOME and L9_* directories the builder chose is never
    # read: the decision only looks under the account home.
    fake = tmp_path / "home"
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    # Control: while that tree IS the account home, the same evidence is admitted.
    assert _admission(lane)["admitted"] is True
    monkeypatch.setattr(session_role, "_account_home", lambda: tmp_path / "account")
    monkeypatch.setenv("HOME", str(fake))
    monkeypatch.setenv("L9_SESSION_ROLE_DIR", str(fake / ".l9" / "cto" / "roles"))
    monkeypatch.setenv("L9_SESSION_ASSIGNMENT_DIR", str(fake / ".l9" / "cto" / "assignments"))
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert "this session is not a registered auditor" in decision["reasons"]
    assert _push_verdict(lane) is not None


# --- CA-Q7 = INERT: with no host-attestation capability, admission always denies -------


def _inert(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_role, "host_attestation", REAL_HOST_ATTESTATION)


def test_inert_complete_valid_evidence_is_still_denied(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    _inert(monkeypatch)
    reasons = session_role.assignment_decision(PR)
    assert len(reasons) == 1 and reasons[0].startswith(session_role.HOST_ATTESTATION_UNAVAILABLE)
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert any(r.startswith("HOST_ATTESTATION_UNAVAILABLE") for r in decision["reasons"])
    verdict = _push_verdict(lane)
    assert verdict is not None and "HOST_ATTESTATION_UNAVAILABLE" in verdict


def test_inert_cli_refuses_so_the_publisher_pushes_nothing(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    _inert(monkeypatch)
    argv = ["contribution", "--root", str(lane), "--branch", AUDIT_BRANCH, "--if-receipt"]
    assert fpg.main(argv) == 1


def test_the_store_the_binding_gate_protects_is_the_one_the_decision_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #1620 protects $HOME/.l9/cto/assignments as the hook process sees HOME; the decision
    # reads the account home's store. With the hook's HOME equal to the account home (the
    # host case), both name one directory.
    account = tmp_path / "account"
    monkeypatch.setenv("HOME", str(account))
    monkeypatch.setattr(session_role, "_account_home", lambda: account)
    store = session_role.evidence_assignment_path("sid").parent
    roots = binding.assignment_store_roots({})
    assert store in roots or store.resolve() in roots


# --- AUD-SUCC-RETIRE PR 1: the auditor's own stacked PR replaces producer-branch pushes ----
# Spec: docs/campaigns/convergence-12-10/lanes/AUD-SUCC-RETIRE.md (AUD:278-314, :493).


def test_an_assigned_auditor_pushing_its_criterion_onto_the_producer_branch_is_denied(
    lane: Path, tmp_path: Path
) -> None:
    """The retired A3b route: the same new test, committed on the lane PR's own branch."""
    _assign(tmp_path)
    _commit(lane, NEW_TEST, RED)
    decision = _admission(lane, BRANCH)
    assert decision["admitted"] is False
    assert any("producer's branch" in r and "denied" in r for r in decision["reasons"])
    verdict = _push_verdict(lane, BRANCH)
    assert verdict is not None and "producer's branch" in verdict


def test_an_assigned_auditor_changing_a_file_inside_the_producer_footprint_is_denied(
    lane: Path, tmp_path: Path
) -> None:
    """In-footprint, so no file-scope rule refuses it; the producer branch is still not the
    auditor's to write."""
    _assign(tmp_path)
    _commit(lane, "pkg/impl.py", b"VALUE = 3\n", "audit: fix it myself")
    verdict = _push_verdict(lane, BRANCH)
    assert verdict is not None and "producer's branch" in verdict


def test_a_registered_auditor_without_a_receipt_updates_no_producer_pr(lane: Path) -> None:
    session_role.register_auditor(CTO)
    _commit(lane, "pkg/impl.py", b"VALUE = 3\n", "audit: unassigned")
    verdict = _push_verdict(lane, BRANCH)
    assert verdict is not None
    assert "no assignment receipt names this session's lane PR" in verdict


def test_a_builder_in_footprint_update_is_unchanged(lane: Path) -> None:  # control
    _commit(lane, "pkg/impl.py", b"VALUE = 3\n", "builder: fix")
    assert _push_verdict(lane, BRANCH) is None


def test_the_auditor_pr_is_never_merge_ready_red_or_green(lane: Path, tmp_path: Path) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    red = _admission(lane)
    assert red["admitted"] is True and red["merge_ready"] is False
    assert red["merge_ready_reason"] == fpg.AUDITOR_PR_NOT_MERGE_READY
    green = b'"""Audit criterion for lane X."""\n\n\ndef test_defect():\n    assert 1 + 1 == 2\n'
    _commit(lane, NEW_TEST.replace("audit", "audit_green"), green)
    passing = _admission(lane)
    assert passing["admitted"] is True and passing["merge_ready"] is False


def test_a_first_publication_of_the_auditor_branch_is_judged_without_its_pr(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """make pr's local gate asks before the auditor's PR exists (the expected-red path)."""
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    monkeypatch.setattr(fpg, "_open_pr_number", lambda root, branch, remote="origin": None)
    decision = _admission(lane)
    assert decision["admitted"] is True, decision["reasons"]
    assert decision["pr"] is None and decision["lane_pr"] == PR
    assert decision["contributed"] == [NEW_TEST]


def test_an_auditor_pr_that_targets_main_is_denied(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    monkeypatch.setattr(fpg, "_open_pr_base", lambda root, branch, remote="origin": "main")
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert f"{AUDIT_PR} targets 'main', not the lane PR's branch {BRANCH!r}" in decision["reasons"]


def test_a_closed_lane_pr_admits_nothing(
    lane: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    monkeypatch.setattr(
        fpg,
        "_lane_pull",
        lambda root, lane_pr, remote="origin": {"head_ref": BRANCH, "state": "closed"},
    )
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert f"the lane PR {PR} is not open" in decision["reasons"]


def test_a_later_builder_push_is_not_an_auditor_change(lane: Path, tmp_path: Path) -> None:
    """The auditor's changes are read from where it forked: a builder push to the lane after
    the auditor branched is not attributed to the auditor."""
    _assign(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    _git(lane, "switch", "-q", BRANCH)
    _commit(lane, "pkg/impl.py", b"VALUE = 4\n", "builder: more")
    _git(lane, "push", "-q", "origin", BRANCH)
    _git(lane, "switch", "-q", AUDIT_BRANCH)
    decision = _admission(lane)
    assert decision["admitted"] is True, decision["reasons"]
    assert decision["contributed"] == [NEW_TEST]


# --- the auditor identity rides the verified #1905/#1917 commission chain --------------------

MASTER = "session_master_x"
SUB_SEED_UUID = "5eed0000-0000-4000-8000-0000000000d1"
MASTER_LCTO_UUID = "1c70a5e7-0000-4000-8000-0000000000d2"


def _event_json(uuid: str, text: str, origin: str | None) -> str:
    catchall: dict = {"message": {"content": text, "role": "user"}}
    if origin:
        catchall["inbound_origin"] = origin
    return json.dumps(
        {"ccr": {"data": [{"user": {"uuid": uuid, "internal_anthropic_catchall": catchall}}]}}
    )


def _assign_under_a_sub_cto(tmp: Path, *, sub_parent: str = MASTER) -> None:
    """The CTO is a sub-CTO a master launched; the auditor reads every hop (COMMISSION CHECK)."""
    session_role.register_auditor(CTO)
    body = f"CTO ASSIGN X [M-X].\n\nBrief-Kind: auditor\nLane-PR: {PR}\n# Lane X audit"
    record = session_role.build_launch_record(
        cto_session=CTO,
        lane="X",
        lane_pr=PR,
        body=body,
        commission_event=SUB_SEED_UUID,
        nonce="00" * 16,
        delegation=[{"session": MASTER, "event_uuid": MASTER_LCTO_UUID}],
    )
    seed = body + "\n" + session_role.encode_launch_record(record)
    sub_seed = f'ROLE: CTO.\nsession_role.py" register-cto --reports-to {MASTER}.\n'
    calls = [
        (
            session_role.SESSION_TOOL,
            {},
            json.dumps({"ccr": {"id": REMOTE, "parent_session_id": CTO}}),
        ),
        (
            session_role.ASSIGNMENT_TOOL,
            commission_input(CTO, SUB_SEED_UUID),
            _event_json(SUB_SEED_UUID, sub_seed, session_role.SEED_ORIGIN),
        ),
        (
            session_role.SESSION_TOOL,
            {"session_id": CTO},
            json.dumps({"ccr": {"id": CTO, "parent_session_id": sub_parent}}),
        ),
        (
            session_role.ASSIGNMENT_TOOL,
            commission_input(MASTER, MASTER_LCTO_UUID),
            commission_response(uuid=MASTER_LCTO_UUID),
        ),
        (
            session_role.ASSIGNMENT_TOOL,
            {"session_id": REMOTE, "event_uuid": SEED_UUID},
            _event_json(SEED_UUID, seed, session_role.SEED_ORIGIN),
        ),
    ]
    transcript = _host_transcript(tmp / "home")
    with transcript.open("a", encoding="utf-8") as handle:
        for index, (name, tool_input, response) in enumerate(calls):
            use_id = f"toolu_chain_{index}"
            use = {"type": "tool_use", "id": use_id, "name": name, "input": tool_input}
            result = {"type": "tool_result", "tool_use_id": use_id, "content": response}
            handle.write(json.dumps({"type": "assistant", "message": {"content": [use]}}) + "\n")
            handle.write(json.dumps({"type": "user", "message": {"content": [result]}}) + "\n")
            session_role.observe_assignment(
                {
                    "hook_event_name": "PostToolUse",
                    "session_id": HOST,
                    "transcript_path": str(transcript),
                    "tool_name": name,
                    "tool_input": tool_input,
                    "tool_response": response,
                    "tool_use_id": use_id,
                },
                remote_id=REMOTE,
            )


def test_an_auditor_commissioned_through_a_verified_chain_publishes_its_own_pr(
    lane: Path, tmp_path: Path
) -> None:
    _assign_under_a_sub_cto(tmp_path)
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    decision = _admission(lane)
    assert decision["admitted"] is True, decision["reasons"]


def test_an_auditor_under_a_forged_chain_publishes_nothing(lane: Path, tmp_path: Path) -> None:
    _assign_under_a_sub_cto(tmp_path, sub_parent="session_rogue_launcher")
    _own_branch(lane)
    _commit(lane, NEW_TEST, RED)
    decision = _admission(lane)
    assert decision["admitted"] is False
    assert any("the claimed reporting line is forged" in r for r in decision["reasons"])

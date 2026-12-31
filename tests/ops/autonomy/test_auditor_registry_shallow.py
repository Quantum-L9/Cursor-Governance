"""Lane AUD-SHALLOW: a shallow clone cannot hide who registered an auditor.

git shows the oldest commit a shallow clone has as the one that added everything. Both
readers of ``cto-grants.json`` judged that commit's message, so an auditor that registered
itself counted wherever the adding commit was missing: the normal state of a cloud session.

Spec: docs/campaigns/12-31-26/autonomy/lanes/AUD-SHALLOW.md.
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import audit_evidence  # noqa: E402
import audit_patch  # noqa: E402
import coding_agent_binding_gate as gate  # noqa: E402
import first_publication_gate as fpg  # noqa: E402
import local_execution_gate  # noqa: E402
import merge_gate  # noqa: E402
import session_role  # noqa: E402
import supersede_verify as sv  # noqa: E402

CTO = "session_cto"
AUDITOR = "session_aud"
AUTHOR = "Auditor <auditor@example.invalid>"
GRANTS = "docs/campaigns/c1/cto-grants.json"
LAWFUL = "docs: register\n\nClaude-Session: https://claude.ai/code/session_builder"
ITSELF = f"docs: register\n\nClaude-Session: https://claude.ai/code/{AUDITOR}"
TRAILER = f"docs: register\n\n{session_role.AUDITOR_TRAILER}"
LANE = "lane"

#: (counts the auditor, the refusal text) for one reader in one clone.
Reader = Callable[[Path], tuple[bool, str]]


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return done.stdout.decode().strip()


def _commit(repo: Path, rel: str, text: str, message: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "add", rel)
    _git(repo, "commit", "-q", "-m", message)


def _origin(tmp_path: Path, message: str) -> Path:
    """A governance remote: two commits, the registration, then two later commits."""
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    _git(origin, "config", "user.email", "agent@example.invalid")
    _git(origin, "config", "user.name", "agent")
    _commit(origin, "a.txt", "0\n", "first")
    _commit(origin, "a.txt", "0.5\n", "second")
    entry = {
        "session": AUDITOR,
        "cto_session": CTO,
        "author": AUTHOR,
        "brief_sha256": "a" * 64,
    }
    document = {
        "schema": gate.CTO_GRANTS_SCHEMA,
        "campaign": "c1",
        "grants": [],
        "auditors": [entry],
    }
    _commit(origin, GRANTS, json.dumps(document), message)
    _commit(origin, "a.txt", "1\n", "later one")
    _commit(origin, "a.txt", "2\n", "later two")
    return origin


def _clone(origin: Path, depth: int | None, name: str = "a clone") -> Path:
    clone = origin.parent / name
    options = [f"--depth={depth}"] if depth else []
    subprocess.run(
        ["git", "clone", "-q", *options, origin.as_uri(), str(clone)],
        check=True,
        capture_output=True,
    )
    _git(clone, "config", "user.email", "agent@example.invalid")
    _git(clone, "config", "user.name", "agent")
    return clone


def _by_supersede_verifier(repo: Path) -> tuple[bool, str]:
    verifier = sv.SupersedeVerifier.for_governance(repo, list)
    verdict = SimpleNamespace(
        head_sha="h", auditor=AUDITOR, issued_at="x", comment_id=1, repo="o/r", pr=1
    )
    text = verifier("o/r", 1, "h", verdict, verdict) or ""
    sha = sv.verified_main(repo)
    assert sha is not None
    return AUDITOR in (sv.registered_auditor_sessions(repo, sha) or ()), text


def _by_binding_gate(repo: Path) -> tuple[bool, str]:
    registered = gate.registered_auditors(repo, CTO, session_role)
    message = (
        f"test: x\n\n{session_role.AUDITOR_TRAILER}\n"
        f"Claude-Session: https://claude.ai/code/{AUDITOR}"
    )
    commit = gate._AuditorCommit(author=AUTHOR, message=message, paths=["tests/test_x.py"])
    return AUDITOR in registered, gate.verify_auditor_commit(commit, registered, session_role) or ""


@pytest.fixture(params=[_by_supersede_verifier, _by_binding_gate], ids=["supersede", "gate"])
def read(request: pytest.FixtureRequest) -> Reader:
    return request.param


def _command(text: str) -> list[str]:
    found = re.search(r"git -C .*$", text)
    assert found is not None, text
    return shlex.split(found.group(0))


@pytest.mark.parametrize("message", [ITSELF, TRAILER], ids=["names_itself", "auditor_trailer"])
@pytest.mark.parametrize("depth", [1, 2, None])
def test_a_self_registered_auditor_never_counts(
    tmp_path: Path, read: Reader, message: str, depth: int | None
) -> None:
    counted, text = read(_clone(_origin(tmp_path, message), depth))
    assert not counted
    assert AUDITOR in text


@pytest.mark.parametrize("depth", [1, 2])
def test_a_lawful_auditor_is_refused_until_the_named_command_has_run(
    tmp_path: Path, read: Reader, depth: int
) -> None:
    clone = _clone(_origin(tmp_path, LAWFUL), depth)
    counted, text = read(clone)
    assert not counted
    assert f"{clone} is a shallow clone" in text
    command = _command(text)
    assert command == ["git", "-C", str(clone), "fetch", "--unshallow", "origin", "main"]
    assert _git(clone, "rev-parse", "--is-shallow-repository") == "true"  # reading fetched nothing

    subprocess.run(command, check=True, capture_output=True)
    counted, text = read(clone)
    assert counted
    assert "shallow" not in text


def test_a_shallow_clone_that_holds_the_adding_commit_below_its_edge_counts_it(
    tmp_path: Path, read: Reader
) -> None:
    clone = _clone(_origin(tmp_path, LAWFUL), 4)
    assert _git(clone, "rev-parse", "--is-shallow-repository") == "true"
    counted, text = read(clone)
    assert counted
    assert "shallow" not in text
    # One commit less, and the adding commit is itself the edge: its own parent is missing.
    assert not read(_clone(tmp_path / "origin", 3, "edge"))[0]


def test_an_auditor_that_no_commit_is_seen_to_add_is_refused(tmp_path: Path, read: Reader) -> None:
    """``git log -S`` shows no merge commit, so an entry added inside one has no known author."""
    origin = _origin(tmp_path, LAWFUL)
    entry = (origin / GRANTS).read_text(encoding="utf-8")
    _git(origin, "checkout", "-q", "-b", "side", "HEAD~3")  # before the registration
    _commit(origin, "b.txt", "1\n", "side")
    _git(origin, "checkout", "-q", "-B", "main", "HEAD~1")
    _commit(origin, "a.txt", "3\n", "main")
    _git(origin, "merge", "-q", "--no-ff", "--no-commit", "side")
    _commit(origin, GRANTS, entry, LAWFUL)
    clone = _clone(origin, None)
    assert _git(clone, "log", f"-S{AUDITOR}", "--format=%H", "--", GRANTS) == ""
    counted, text = read(clone)
    assert not counted
    assert f"the commit that registered it cannot be read in {clone}" in text


def test_a_worktree_of_a_shallow_clone_is_judged_like_the_clone(
    tmp_path: Path, read: Reader
) -> None:
    clone = _clone(_origin(tmp_path, ITSELF), 1)
    tree = tmp_path / "tree"
    _git(clone, "worktree", "add", "-q", str(tree))
    counted, text = read(tree)
    assert not counted
    assert f"{tree} is a shallow clone" in text


@pytest.mark.parametrize("state", ["a folder", "not text"])
def test_an_unreadable_shallow_state_is_a_refusal(tmp_path: Path, state: str) -> None:
    """Judged on the shared rule: git itself stops on most broken shallow files."""
    if state == "a folder":
        (tmp_path / "shallow").mkdir()
    else:
        (tmp_path / "shallow").write_bytes(b"\xff\xfe")
    log = f"{'a' * 40}\n{LAWFUL}\0".encode()

    def run(_args: list[str]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess([], 0, b"shallow\n", b"")

    messages, unknown = sv.adding_commit_messages(tmp_path, log, run)
    assert messages == []
    assert unknown is not None and "cannot be read" in unknown

    failed: subprocess.CompletedProcess[bytes] = subprocess.CompletedProcess([], 128, b"", b"")
    assert sv.adding_commit_messages(tmp_path, log, lambda _args: failed)[1] is not None
    assert sv.adding_commit_messages(tmp_path, b"gpg: noise\n" + log, run)[1] is not None


def test_the_transfer_tools_pass_the_reason_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clone = _clone(_origin(tmp_path, LAWFUL), 1)
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    common = {"transcript": tmp_path / "none.jsonl", "auditor_session": AUDITOR, "lane_pr": "o/r#1"}
    with pytest.raises(audit_patch.TransferRefused) as patch:
        audit_patch.receive(clone, event_uuid="e", **common)
    with pytest.raises(audit_evidence.TransferRefused) as evidence:
        audit_evidence.receive(clone, event_uuids=["e"], carrier="session_x", **common)
    for refused in (patch, evidence):
        assert _command(str(refused.value))[:3] == ["git", "-C", str(clone)]


def test_the_gate_names_the_command_when_it_refuses_the_patch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clone = _clone(_origin(tmp_path, LAWFUL), 1)
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    message = (
        f"test: x\n\n{session_role.AUDITOR_TRAILER}\n"
        f"Claude-Session: https://claude.ai/code/{AUDITOR}"
    )
    _git(clone, "checkout", "-q", "-b", "side")
    _git(clone, "config", "user.name", "Auditor")
    _git(clone, "config", "user.email", "auditor@example.invalid")
    _commit(clone, "tests/test_x.py", "def test_x():\n    pass\n", message)
    _git(clone, "format-patch", "-1", "HEAD", "-o", str(clone / ".l9"))
    _git(clone, "checkout", "-q", "main")

    def apply() -> gate.Decision:
        return gate.evaluate(
            "Bash",
            {"command": "git am .l9/0001-test-x.patch"},
            cwd=clone,
            env={},
            session_id="sess-1",
            is_child=lambda _sid: False,
            role_of=lambda _sid: session_role.ROLE_CHILD,
        )

    refused = apply()
    assert not refused.allow
    assert f"git -C '{clone}' fetch --unshallow origin main" in refused.reason
    _git(clone, "fetch", "-q", "--unshallow", "origin", "main")
    assert apply().allow


@pytest.mark.parametrize("path", ["pkg/new.py", "tests/test_new.py", "pkg/impl.py"])
def test_publishing_without_an_auditor_commit_is_decided_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    clone = _clone(_origin(tmp_path, LAWFUL), 1)
    _git(clone, "checkout", "-q", "-b", LANE)
    _commit(clone, "pkg/impl.py", "V = 1\n", "lane")
    _git(clone, "push", "-q", "-u", "origin", LANE)
    _commit(clone, path, "V = 2\n", "more")
    monkeypatch.setattr(fpg, "_open_pr", lambda *_a: True)
    monkeypatch.setattr(fpg, "_open_pr_files", lambda *_a, **_k: {"pkg/impl.py"})
    monkeypatch.setattr(fpg, "_registered_session", lambda: (CTO, {"session_builder"}))
    now = fpg.open_pr_update_decision(clone, LANE)
    assert now["allowed"] is (path == "pkg/impl.py")
    # Before this change the shallow clone counted the auditor.
    monkeypatch.setattr(gate, "_self_registered", lambda *_a: None)
    assert gate.registered_auditors(clone, CTO, session_role) == {AUDITOR: AUTHOR}
    assert fpg.open_pr_update_decision(clone, LANE) == now


@pytest.mark.parametrize(
    "role", [session_role.ROLE_CHILD, session_role.ROLE_CTO, session_role.ROLE_AUDITOR]
)
def test_the_gates_allow_the_named_command_for_every_role(
    tmp_path: Path, read: Reader, role: str
) -> None:
    clone = _clone(_origin(tmp_path, LAWFUL), 1)
    command = shlex.join(_command(read(clone)[1]))
    for cwd in (clone, tmp_path):
        decision = gate.evaluate(
            "Bash",
            {"command": command},
            cwd=cwd,
            env={},
            session_id="sess-1",
            is_child=lambda _sid: role == session_role.ROLE_CHILD,
            role_of=lambda _sid: role,
        )
        assert decision.allow, decision.reason
        event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
        assert merge_gate.evaluate("Bash", event["tool_input"], root=cwd, event=event) is None
        assert local_execution_gate.evaluate("Bash", event["tool_input"], root=cwd) is None

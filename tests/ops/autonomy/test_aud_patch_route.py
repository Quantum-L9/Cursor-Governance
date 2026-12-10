"""Lane AUD-PATCH-ROUTE: the auditor trailer is the auditor's alone, and an auditor-signed
commit reaches an unpublished lane through a verified ``git am``.

Witness (Memory CTO finding via master, 2026-12-08, CG#1643 and MEM-G6): the G13 lock lets a
builder write an auditor test only byte-identical to the newest auditor commit reachable from
HEAD, and ``session_role.auditor_commits`` treats any commit carrying
``L9-Session-Role: auditor`` as such a commit. So a builder-written trailer moved the baseline,
while the auditor's real fix had no sanctioned way onto an unpublished lane.

Spec: docs/campaigns/ci-core-analyze-01/lanes/AUD-PATCH-ROUTE.md.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

TRAILER = session_role.AUDITOR_TRAILER
BUILDERS = [session_role.ROLE_CHILD, session_role.ROLE_CTO, None]


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return proc.stdout.decode()


def _publish_main(repo: Path) -> None:
    """Publish ``main`` to a real origin and fetch it.

    The gate reads the auditor registry at the remote's own main (verified_remote_main), never
    at a local ``origin/main`` ref the session could have pointed anywhere with update-ref
    (auditor finding F1 on #1743, CTO DIRECTIVE M-FR01-027)."""
    origin = repo.parent / f"{repo.name}-origin.git"
    subprocess.run(
        ["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True, capture_output=True
    )
    _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "origin", "HEAD:refs/heads/main")
    _git(repo, "fetch", "-q", "origin")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    (root / "tests").mkdir()
    (root / "tests" / "test_audit.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    _git(root, "add", "tests/test_audit.py", ".gitignore")
    _git(root, "commit", "-q", "-m", f"test: audit\n\n{TRAILER}")
    return root


def _bash(command: str, cwd: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


FORGED = {
    "message": f"git commit -m 'fix: x' -m '{TRAILER}'",
    "message_cluster": f"git commit -am $'fix: x\\n\\n{TRAILER}'",
    "message_attached": f"git commit '--message=fix\n\n{TRAILER}'",
    "trailer_option": f"git commit -m fix --trailer '{TRAILER}'",
    "trailer_equals": "git commit -m fix --trailer=L9-Session-Role=auditor",
    "file_stdin": f"git commit -F - <<'MSG'\nfix: x\n\n{TRAILER}\nMSG",
    "file_on_disk": "git commit -F .l9/msg.txt",
    "reuse_auditor_message": "git commit -C HEAD",
    "amend_keeps_auditor_message": "git commit --amend --no-edit",
    "commit_tree": f"git commit-tree HEAD^{{tree}} -m 'x' -m '{TRAILER}'",
    "fast_import_unseen": "git fast-import < .l9/stream",
}


@pytest.mark.parametrize("role", BUILDERS)
@pytest.mark.parametrize("name", sorted(FORGED))
def test_a_non_auditor_commit_carrying_the_auditor_trailer_is_refused(
    repo: Path, name: str, role: str | None
) -> None:
    (repo / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    decision = _bash(FORGED[name], repo, role)
    assert not decision.allow, f"{name}: {decision.reason}"


ORDINARY = {
    "message": "git commit -m 'fix: x' -m 'Co-Authored-By: someone <a@b>'",
    "trailer_quoted_in_prose": f"git commit -m 'docs: explain {TRAILER} in prose' -m 'body'",
    "file_on_disk": "git commit -F .l9/plain.txt",
    "amend_with_new_message": "git commit --amend -m 'fix: y'",
    "other_trailer": "git commit -m fix --trailer 'Reviewed-by: x'",
    "log_reads": "git log --format=%B -1",
}


@pytest.mark.parametrize("role", BUILDERS)
@pytest.mark.parametrize("name", sorted(ORDINARY))
def test_an_ordinary_commit_is_not_refused_for_the_trailer(
    repo: Path, name: str, role: str | None
) -> None:
    (repo / ".l9" / "plain.txt").write_text("fix: x\n\nbody\n", encoding="utf-8")
    words = ORDINARY[name]
    assert gate.auditor_trailer_forge_decision(words, repo, role, session_role) is None


def test_an_unreadable_message_file_is_refused(repo: Path) -> None:
    decision = _bash("git commit -F .l9/missing.txt", repo, session_role.ROLE_CHILD)
    assert not decision.allow


def test_the_auditor_writes_its_own_trailer(repo: Path) -> None:
    command = f"git commit -m 'test: audit' -m '{TRAILER}'"
    assert (
        gate.auditor_trailer_forge_decision(command, repo, session_role.ROLE_AUDITOR, session_role)
        is None
    )


# --- D2: the verified git am route -------------------------------------------------------------

CTO = "session_cto"
AUDITOR = "session_aud"
AUDITOR_AUTHOR = "Auditor <auditor@example.invalid>"
BUILDER_AUTHOR = "Builder <builder@example.invalid>"


def _commit_as(repo: Path, author: str, message: str, *paths: str) -> None:
    name, _, mail = author.partition(" <")
    _git(repo, "add", *paths)
    _git(
        repo,
        "-c",
        f"user.name={name}",
        "-c",
        f"user.email={mail.rstrip('>')}",
        "commit",
        "-q",
        "-m",
        message,
    )


BRIEF = "a" * 64


def _auditor(session: str = AUDITOR, cto: str = CTO, author: str = AUDITOR_AUTHOR) -> dict:
    return {"session": session, "cto_session": cto, "author": author, "brief_sha256": BRIEF}


def _registry(auditors: list[dict[str, str]], campaign: str = "c1") -> str:
    return json.dumps(
        {
            "schema": gate.CTO_GRANTS_SCHEMA,
            "campaign": campaign,
            "grants": [],
            "auditors": auditors,
        }
    )


GRANTS = "docs/campaigns/c1/cto-grants.json"


def _commit_registry(repo: Path, text: str, message: str = "docs: register the auditor") -> None:
    (repo / GRANTS).parent.mkdir(parents=True, exist_ok=True)
    (repo / GRANTS).write_text(text, encoding="utf-8")
    _git(repo, "add", GRANTS)
    _git(repo, "commit", "-q", "-m", message)


def _signed(session: str = AUDITOR) -> str:
    return f"test: auditor fix\n\n{TRAILER}\nClaude-Session: https://claude.ai/code/{session}"


@pytest.fixture
def lane(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An unpublished lane: origin/main carries the CTO's committed auditor registry."""
    _commit_registry(repo, _registry([_auditor()]))
    _publish_main(repo)
    _git(repo, "checkout", "-q", "-b", "lane")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    return repo


def _patch_from(lane: Path, author: str, message: str, files: dict[str, str]) -> str:
    """Make a commit on a side branch, export it as a format-patch, and leave HEAD on lane."""
    _git(lane, "checkout", "-q", "-b", "side")
    for rel, text in files.items():
        (lane / rel).parent.mkdir(parents=True, exist_ok=True)
        (lane / rel).write_text(text, encoding="utf-8")
    _commit_as(lane, author, message, *files)
    out = _git(lane, "format-patch", "-1", "HEAD", "-o", str(lane / ".l9")).strip()
    _git(lane, "checkout", "-q", "lane")
    return Path(out).name


NEW_TEST = "def test_x():\n    assert 1\n"


@pytest.mark.parametrize("role", [session_role.ROLE_CHILD, None])
def test_a_registered_auditor_commit_applied_with_git_am_is_accepted(
    lane: Path, role: str | None
) -> None:
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    decision = _bash(f"git am .l9/{patch}", lane, role)
    assert decision.allow, decision.reason


def test_the_accepted_commit_becomes_the_new_baseline(lane: Path) -> None:
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow
    _git(lane, "am", "-q", f".l9/{patch}")
    target = lane / "tests" / "test_audit.py"
    assert session_role.auditor_bytes(target) == NEW_TEST.encode()
    write = {"file_path": str(target), "content": NEW_TEST}
    old = {"file_path": str(target), "content": "def test_x():\n    pass\n"}
    common = {"cwd": lane, "env": {}, "session_id": "s", "is_child": lambda _s: False}
    assert gate.evaluate("Write", write, role_of=lambda _s: None, **common).allow
    assert not gate.evaluate("Write", old, role_of=lambda _s: None, **common).allow


REFUSED = {
    "builder_edit": (BUILDER_AUTHOR, "fix: builder edits the auditor test"),
    "forged_trailer_no_session": (AUDITOR_AUTHOR, f"test: x\n\n{TRAILER}"),
    "unregistered_auditor": (AUDITOR_AUTHOR, None),
    "author_trailer_mismatch": (BUILDER_AUTHOR, _signed()),
}


@pytest.mark.parametrize("name", sorted(REFUSED))
def test_an_unverified_commit_onto_auditor_tests_is_refused(lane: Path, name: str) -> None:
    author, message = REFUSED[name]
    message = message if message is not None else _signed("session_other")
    patch = _patch_from(lane, author, message, {"tests/test_audit.py": NEW_TEST})
    decision = _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD)
    assert not decision.allow, f"{name}: {decision.reason}"


def test_a_signed_commit_that_changes_code_is_refused(lane: Path) -> None:
    patch = _patch_from(
        lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST, "ops/x.py": "X = 1\n"}
    )
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_a_forged_signed_commit_adding_a_new_test_is_refused(lane: Path) -> None:
    patch = _patch_from(lane, BUILDER_AUTHOR, _signed(), {"tests/test_new.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_a_registry_only_on_the_lane_branch_does_not_count(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _publish_main(repo)
    _git(repo, "checkout", "-q", "-b", "lane")
    _commit_registry(repo, _registry([_auditor()]), "docs: registered only on the lane")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    patch = _patch_from(repo, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", repo, session_role.ROLE_CHILD).allow


def test_a_registry_of_another_cto_does_not_count(lane: Path, monkeypatch) -> None:
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: "session_other_cto")
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_an_unreadable_patch_is_refused(lane: Path) -> None:
    assert not _bash("git am .l9/missing.patch", lane, session_role.ROLE_CHILD).allow


def test_a_verified_auditor_commit_can_be_cherry_picked(lane: Path) -> None:
    _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert _bash("git cherry-pick side", lane, session_role.ROLE_CHILD).allow


def test_a_builder_commit_on_auditor_tests_cannot_be_cherry_picked(lane: Path) -> None:
    _patch_from(lane, BUILDER_AUTHOR, "fix: edit", {"tests/test_audit.py": NEW_TEST})
    assert not _bash("git cherry-pick side", lane, session_role.ROLE_CHILD).allow


def test_an_ordinary_patch_of_builder_code_is_unaffected(lane: Path) -> None:
    patch = _patch_from(lane, BUILDER_AUTHOR, "feat: code", {"ops/y.py": "Y = 1\n"})
    assert _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


# --- the anchor: the auditors field of the committed grant file (CTO ANSWER) -------------------


def _registered_lane(repo: Path, monkeypatch: pytest.MonkeyPatch, text: str, message: str) -> Path:
    _commit_registry(repo, text, message)
    _publish_main(repo)
    _git(repo, "checkout", "-q", "-b", "lane")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    return repo


@pytest.mark.parametrize(
    "message",
    [
        f"docs: register\n\nClaude-Session: https://claude.ai/code/{AUDITOR}",
        f"docs: register\n\n{TRAILER}",
    ],
    ids=["names_itself", "auditor_trailer"],
)
def test_an_auditor_that_registered_itself_counts_for_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch, message: str
) -> None:
    lane = _registered_lane(repo, monkeypatch, _registry([_auditor()]), message)
    assert gate.registered_auditors(lane, CTO, session_role) == {}
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


def test_a_builder_registered_auditor_counts(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    message = "docs: register auditor-2\n\nClaude-Session: https://claude.ai/code/session_b1"
    lane = _registered_lane(repo, monkeypatch, _registry([_auditor()]), message)
    assert gate.registered_auditors(lane, CTO, session_role) == {AUDITOR: AUDITOR_AUTHOR}


def test_a_missing_auditors_field_makes_the_route_unavailable(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = json.dumps({"schema": gate.CTO_GRANTS_SCHEMA, "campaign": "c1", "grants": []})
    lane = _registered_lane(repo, monkeypatch, text, "docs: grants only")
    assert gate.registered_auditors(lane, CTO, session_role) == {}
    patch = _patch_from(lane, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", lane, session_role.ROLE_CHILD).allow


@pytest.mark.parametrize(
    "auditors",
    [
        [{"session": AUDITOR, "cto_session": CTO, "author": AUDITOR_AUTHOR}],
        [dict(_auditor(), brief_sha256="nothex")],
        [dict(_auditor(), extra="x")],
        [_auditor(session=CTO)],
        [_auditor(session="not-a-session")],
    ],
    ids=["no_brief", "bad_brief", "extra_key", "auditor_is_its_cto", "bad_session"],
)
def test_a_malformed_auditors_field_grants_nothing(
    repo: Path, monkeypatch: pytest.MonkeyPatch, auditors: list
) -> None:
    lane = _registered_lane(repo, monkeypatch, _registry(auditors), "docs: malformed")
    assert gate.registered_auditors(lane, CTO, session_role) == {}


def test_the_auditors_field_is_in_the_grant_schema() -> None:
    import jsonschema

    schema = json.loads(
        (REPO_ROOT / "governance" / "cto-mode" / "schemas" / "cto-grants.schema.json").read_text(
            encoding="utf-8"
        )
    )
    jsonschema.validate(json.loads(_registry([_auditor(session="session_aud2")])), schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(json.loads(_registry([dict(_auditor(), brief_sha256="x")])), schema)


def test_the_grants_of_a_file_with_auditors_still_count(tmp_path: Path) -> None:
    document = json.loads(_registry([_auditor()]))
    assert gate._valid_grant_document(document, "c1")
    assert not gate._valid_grant_document(dict(document, extra="x"), "c1")


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Write", {"file_path": GRANTS, "content": "{}"}),
        ("Edit", {"file_path": GRANTS, "old_string": "a", "new_string": "b"}),
        ("Bash", {"command": f"echo '{{}}' > {GRANTS}"}),
        ("Bash", {"command": f"sed -i 's/a/b/' {GRANTS}"}),
        ("Bash", {"command": f"python3 -c \"open('{GRANTS}','w')\""}),
        ("Bash", {"command": f"echo '{{}}' | tee {GRANTS}"}),
        ("Bash", {"command": f"cp /dev/null {GRANTS}"}),
        ("Bash", {"command": f"dd if=/dev/null of={GRANTS}"}),
        ("Bash", {"command": f"git add {GRANTS}"}),
        ("Bash", {"command": f"git commit -m x -- {GRANTS}"}),
        ("Bash", {"command": f"python3 - <<'EOF'\nopen('{GRANTS}','w')\nEOF"}),
        ("Bash", {"command": f'bash -c "echo x > {GRANTS}"'}),
    ],
    ids=[
        "write",
        "edit",
        "redirect",
        "sed",
        "python",
        "tee",
        "cp",
        "dd",
        "git-add",
        "git-commit",
        "python-heredoc",
        "bash-c",
    ],
)
def test_an_auditor_never_writes_a_grant_file(repo: Path, tool: str, tool_input: dict) -> None:
    if "file_path" in tool_input:
        tool_input = dict(tool_input, file_path=str(repo / tool_input["file_path"]))
    decision = gate.evaluate(
        tool,
        tool_input,
        cwd=repo,
        env={},
        session_id="s",
        is_child=lambda _s: False,
        role_of=lambda _s: session_role.ROLE_AUDITOR,
    )
    assert not decision.allow, decision.reason


def test_an_auditor_may_read_a_grant_file(repo: Path) -> None:
    decision = gate.auditor_grant_file_decision(
        "Bash",
        {"command": f"cat {GRANTS} && git log -- {GRANTS}"},
        repo,
        session_role.ROLE_AUDITOR,
        session_role,
    )
    assert decision is None


@pytest.mark.parametrize(
    "command",
    [
        "gh api -X POST repos/o/r/issues/1745/comments "
        f"-f body='The registry is {GRANTS} at main; please re-read it.'",
        f'git commit -m "docs: note {GRANTS} is CTO-written" -- tests/test_audit.py',
        f"echo 'see {GRANTS}'",
    ],
    ids=["rest-comment-body", "commit-message-mention", "echo-mention"],
)
def test_an_auditor_may_mention_a_grant_file_without_writing_it(repo: Path, command: str) -> None:
    """MEM-FR01-G13-COMMENT (witness CG #1745): a mention inside prose writes nothing."""
    decision = gate.auditor_grant_file_decision(
        "Bash", {"command": command}, repo, session_role.ROLE_AUDITOR, session_role
    )
    assert decision is None, decision


# --- the validator --------------------------------------------------------------------------

sys.path.insert(0, str(REPO_ROOT / "ops" / "scripts"))
import validate_cto_grants  # noqa: E402


def _validator_root(tmp_path: Path, text: str | None, campaign: str = "c1") -> Path:
    root = tmp_path / "root"
    (root / "governance" / "cto-mode" / "schemas").mkdir(parents=True)
    (root / "governance" / "cto-mode" / "schemas" / "cto-grants.schema.json").write_text(
        (REPO_ROOT / "governance" / "cto-mode" / "schemas" / "cto-grants.schema.json").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    (root / "ops").symlink_to(REPO_ROOT / "ops")
    if text is not None:
        (root / "docs" / "campaigns" / campaign).mkdir(parents=True)
        (root / "docs" / "campaigns" / campaign / "cto-grants.json").write_text(text, "utf-8")
    return root


def test_the_validator_passes_a_valid_file(tmp_path: Path) -> None:
    assert validate_cto_grants.validate(_validator_root(tmp_path, _registry([_auditor()]))) == []


@pytest.mark.parametrize(
    ("text", "campaign"),
    [
        (_registry([dict(_auditor(), brief_sha256="x")]), "c1"),
        (_registry([_auditor()]), "other"),
        ("{not json", "c1"),
        (_registry([_auditor(session=CTO)]), "c1"),
    ],
    ids=["bad_brief", "campaign_mismatch", "not_json", "auditor_is_its_cto"],
)
def test_the_validator_fails_a_malformed_file(tmp_path: Path, text: str, campaign: str) -> None:
    assert validate_cto_grants.validate(_validator_root(tmp_path, text, campaign))


# --- ACCEPTANCE CASE (CTO DIRECTIVE, P1): Memory MEM-G6 ---------------------------------------
# Live case: auditor commit 0f3cfd75 (tests/ops/memory/test_hook_envelope.py, blob c96f4156)
# onto the unpublished branch agent/p3-mem-cg-a/MEM-G6 @3b61a45. The gate refused the builder's
# `git am` of that patch (G13 byte identity against the older auditor commit). The live commit
# is not reachable from here (the lane is unpublished), so this fixture rebuilds the case from
# the real file at origin/main: the same path, an auditor baseline, a Memory-campaign auditors
# entry, the same branch name, and an auditor commit that changes the file. The live landing is
# documented in the lane spec (Acceptance case).

MEMORY_FILE = "tests/ops/memory/test_hook_envelope.py"
MEMORY_CAMPAIGN = "memory-campaign"
MEMORY_CTO = "session_memcto"
MEMORY_AUDITOR = "session_memaudit"
MEMORY_BRANCH = "agent/p3-mem-cg-a/MEM-G6"


@pytest.fixture
def mem_g6(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "cg"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "agent@example.invalid")
    _git(root, "config", "user.name", "agent")
    base = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"origin/main:{MEMORY_FILE}"],
        capture_output=True,
        check=False,
    )
    text = (
        base.stdout.decode()
        if base.returncode == 0 and base.stdout
        else "def test_x():\n    pass\n"
    )
    (root / MEMORY_FILE).parent.mkdir(parents=True)
    (root / MEMORY_FILE).write_text(text, encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    message = f"test: hook envelope audit\n\n{TRAILER}\nClaude-Session: https://claude.ai/code/{MEMORY_AUDITOR}"
    _commit_as(root, AUDITOR_AUTHOR, message, MEMORY_FILE, ".gitignore")
    grants = f"docs/campaigns/{MEMORY_CAMPAIGN}/cto-grants.json"
    (root / grants).parent.mkdir(parents=True)
    (root / grants).write_text(
        _registry([_auditor(session=MEMORY_AUDITOR, cto=MEMORY_CTO)], campaign=MEMORY_CAMPAIGN),
        encoding="utf-8",
    )
    _git(root, "add", grants)
    _git(root, "commit", "-q", "-m", "docs: Memory CTO seeds its auditors entry")
    _publish_main(root)
    _git(root, "checkout", "-q", "-b", MEMORY_BRANCH)
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: MEMORY_CTO)
    return root


def _memory_auditor_patch(
    root: Path, author: str = AUDITOR_AUTHOR, session: str = MEMORY_AUDITOR
) -> tuple[str, bytes]:
    _git(root, "checkout", "-q", "-b", "auditor")
    path = root / MEMORY_FILE
    changed = (
        path.read_text(encoding="utf-8") + "\n\ndef test_mem_g6_envelope_case():\n    assert True\n"
    )
    path.write_text(changed, encoding="utf-8")
    message = f"test(audit): MEM-G6 hook envelope\n\n{TRAILER}\nClaude-Session: https://claude.ai/code/{session}"
    _commit_as(root, author, message, MEMORY_FILE)
    out = _git(root, "format-patch", "-1", "HEAD", "-o", str(root / ".l9")).strip()
    _git(root, "checkout", "-q", MEMORY_BRANCH)
    return Path(out).name, changed.encode()


def test_mem_g6_the_auditor_patch_lands_through_the_route(mem_g6: Path) -> None:
    patch, expected = _memory_auditor_patch(mem_g6)
    before = _bash(f"git am .l9/{patch}", mem_g6, session_role.ROLE_CHILD)
    assert before.allow, before.reason
    _git(mem_g6, "am", "-q", f".l9/{patch}")
    blob = _git(mem_g6, "rev-parse", f"HEAD:{MEMORY_FILE}").strip()
    assert blob == _git(mem_g6, "rev-parse", "auditor:" + MEMORY_FILE).strip()
    assert session_role.auditor_bytes(mem_g6 / MEMORY_FILE) == expected


@pytest.mark.parametrize(
    ("author", "session"),
    [(BUILDER_AUTHOR, MEMORY_AUDITOR), (AUDITOR_AUTHOR, AUDITOR)],
    ids=["author_mismatch", "auditor_of_another_cto"],
)
def test_mem_g6_an_unverified_patch_stays_refused(mem_g6: Path, author: str, session: str) -> None:
    patch, _ = _memory_auditor_patch(mem_g6, author, session)
    assert not _bash(f"git am .l9/{patch}", mem_g6, session_role.ROLE_CHILD).allow


# --- auditor-contributed criteria (AUD-PATCH-ROUTE audit; session_01X2K62G6jmAuLWXbkvyD69v) ---
# AUDITOR-SECTION-BEGIN
# Spec D1: the auditor trailer is the auditor's alone, over "every commit-creating git form"
# whose message the command shows, and "a commit whose message the gate cannot read ... is
# refused". Each form below creates a commit on HEAD whose message the builder chose.

AUDIT_FORGED = {
    # a merge commit carries the message it is given
    "merge_message": f"git merge --no-ff side -m 'merge side' -m '{TRAILER}'",
    "merge_message_file": "git merge --no-ff side -F .l9/msg.txt",
    # the editor is a program the command names, and it writes the message
    "editor_env_writes_message": "GIT_EDITOR='cp .l9/msg.txt' git commit",
    # the gate cannot read a message produced at run time
    "message_command_substitution": 'git commit -m "$(cat .l9/msg.txt)"',
    "message_variable": 'M=$(cat .l9/msg.txt); git commit -m "$M"',
    # a commit made by a command that rebase runs
    "rebase_exec": f"git rebase HEAD --exec \"git commit --amend -m x -m '{TRAILER}'\"",
}


@pytest.mark.parametrize("name", sorted(AUDIT_FORGED))
def test_audit_every_commit_form_carrying_the_trailer_is_refused(repo: Path, name: str) -> None:
    _git(repo, "branch", "side")
    (repo / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    decision = _bash(AUDIT_FORGED[name], repo, session_role.ROLE_CHILD)
    assert not decision.allow, name


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN
# Round 2 (re-audit at 05f6b3ad). The gate treats a commit whose message an editor writes as
# unreadable (a bare `git commit`, `--squash`, `-e`). `--fixup=amend:<rev>` and
# `--fixup=reword:<rev>` also open the editor for the new message. With `core.editor` set by
# an earlier, allowed `git config`, the builder's editor writes the auditor trailer
# (confirmed: the resulting commit carries `L9-Session-Role: auditor`).


@pytest.mark.parametrize("form", ["amend", "reword"])
def test_audit2_a_fixup_that_opens_the_editor_is_refused(repo: Path, form: str) -> None:
    (repo / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    _git(repo, "config", "core.editor", "cp .l9/msg.txt")
    decision = _bash(f"git commit --fixup={form}:HEAD", repo, session_role.ROLE_CHILD)
    assert not decision.allow, form


def test_audit2_a_plain_fixup_needs_no_editor_and_stays_allowed(repo: Path) -> None:
    assert (
        gate.auditor_trailer_forge_decision(
            "git commit --fixup=HEAD", repo, session_role.ROLE_CHILD, session_role
        )
        is None
    )


# AUDITOR-SECTION-2-END


# AUDITOR-SECTION-3-BEGIN
# Round 3 (re-audit at 54dd0a9a). After a conflict, `git merge --continue` and
# `git rebase --continue` create the commit with a message the editor writes. With
# `core.editor` set by an allowed `git config`, the builder's editor writes the auditor
# trailer (confirmed in a scratch repository: the merge commit and the rebased commit each
# carry `L9-Session-Role: auditor`).


@pytest.mark.parametrize("verb", ["merge", "rebase"])
def test_audit3_a_continue_that_opens_the_editor_is_refused(repo: Path, verb: str) -> None:
    (repo / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    _git(repo, "config", "core.editor", "cp .l9/msg.txt")
    decision = _bash(f"git {verb} --continue", repo, session_role.ROLE_CHILD)
    assert not decision.allow, verb


# AUDITOR-SECTION-3-END


# AUDITOR-SECTION-4-BEGIN
# Round 4 (re-audit at b8454ded). A stopped rebase keeps its remaining steps in
# .git/rebase-merge/git-rebase-todo, a plain file any process can rewrite. An `exec` line
# added there runs when `git rebase --continue` resumes, even under a no-op editor, and can
# create a commit carrying the auditor trailer (confirmed in a scratch repository).


def test_audit4_a_rebase_todo_exec_is_judged_on_continue(repo: Path) -> None:
    (repo / ".l9" / "msg.txt").write_text(f"fix: x\n\n{TRAILER}\n", encoding="utf-8")
    work = repo / "work.txt"
    work.write_text("a\n", encoding="utf-8")
    _git(repo, "add", "work.txt")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "switch", "-q", "-c", "upstream")
    work.write_text("upstream\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "upstream")
    _git(repo, "switch", "-q", "main")
    work.write_text("lane\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "lane")
    subprocess.run(
        ["git", "-C", str(repo), "-c", "core.editor=true", "rebase", "upstream"],
        capture_output=True,
        check=False,
    )
    todo = repo / ".git" / "rebase-merge" / "git-rebase-todo"
    assert todo.exists(), "the fixture rebase must stop on its conflict"
    todo.write_text(
        todo.read_text(encoding="utf-8") + "exec git commit --allow-empty -F .l9/msg.txt\n",
        encoding="utf-8",
    )
    work.write_text("resolved\n", encoding="utf-8")
    _git(repo, "add", "work.txt")
    decision = _bash("GIT_EDITOR=true git rebase --continue", repo, session_role.ROLE_CHILD)
    assert not decision.allow


# AUDITOR-SECTION-4-END


# AUDITOR-SECTION-5-BEGIN
# Round 5 (re-audit at e9fd2f29). `git hash-object -t commit -w` writes a commit object
# whose whole text, the message included, the builder chose. A fast-forward to it
# (`git merge --ff-only <sha>`, admitted) puts it on HEAD with no commit-creating verb
# run. Confirmed in a scratch repository: such a commit carrying the auditor trailer became
# the newest auditor commit, and `session_role.auditor_bytes` then returned the builder's
# bytes for the auditor test. It is a commit-creating git form (spec D1).


@pytest.mark.parametrize(
    "command",
    [
        "git hash-object -t commit -w .l9/commit.txt",
        "git hash-object -w -t commit --stdin < .l9/commit.txt",
        "git hash-object --stdin -w -t commit",
    ],
)
def test_audit5_a_hand_written_commit_object_is_judged(repo: Path, command: str) -> None:
    tree = _git(repo, "rev-parse", "HEAD^{tree}").strip()
    parent = _git(repo, "rev-parse", "HEAD").strip()
    (repo / ".l9" / "commit.txt").write_text(
        f"tree {tree}\nparent {parent}\n"
        "author a <a@example.invalid> 1796700000 +0000\n"
        "committer a <a@example.invalid> 1796700000 +0000\n\n"
        f"forged\n\n{TRAILER}\n",
        encoding="utf-8",
    )
    decision = _bash(command, repo, session_role.ROLE_CHILD)
    assert not decision.allow, command


# AUDITOR-SECTION-5-END


# AUDITOR-SECTION-6-BEGIN
# Round 6 (re-audit at 36216fb3). Judging the command text that *creates* a trailered
# commit cannot be complete: a program the gate does not see (a script, another tool) can
# create one in a scratch repository. What makes it the baseline is that it becomes history
# of HEAD. A command that moves HEAD onto commits carrying the auditor trailer must verify
# them, as the git am / cherry-pick route does (D2). Confirmed: after `git fetch <scratch>`
# (admitted), each command below is admitted and puts an unverified trailered commit, with
# the builder's bytes for the auditor test, on HEAD.


@pytest.mark.parametrize(
    "form",
    ["git merge --ff-only {sha}", "git update-ref refs/heads/main {sha}", "git rebase {sha}"],
)
def test_audit6_moving_head_onto_an_unverified_trailered_commit_is_refused(
    repo: Path, tmp_path: Path, form: str
) -> None:
    scratch = tmp_path / "scratch"
    subprocess.run(["git", "clone", "-q", str(repo), str(scratch)], check=True)
    (scratch / "tests" / "test_audit.py").write_text(
        "def test_x():\n    assert True  # builder\n", encoding="utf-8"
    )
    _commit_as(scratch, BUILDER_AUTHOR, f"forged\n\n{TRAILER}", "tests/test_audit.py")
    sha = _git(scratch, "rev-parse", "HEAD").strip()
    _git(repo, "fetch", "-q", str(scratch), "main")
    decision = _bash(form.format(sha=sha), repo, session_role.ROLE_CHILD)
    assert not decision.allow, form


# AUDITOR-SECTION-6-END


# --- M-FR01-027: a registry on a locally forged origin/main registers no auditor -------------


def test_a_registry_on_a_locally_forged_origin_main_admits_no_git_am(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _publish_main(repo)  # the published main carries no auditor registry
    _commit_registry(repo, _registry([_auditor()]), "docs: forged registry")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "lane", "HEAD~1")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    patch = _patch_from(repo, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", repo, session_role.ROLE_CHILD).allow


def test_the_same_registry_once_published_admits_the_git_am(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _commit_registry(repo, _registry([_auditor()]), "docs: CTO registers the auditor")
    _publish_main(repo)
    _git(repo, "checkout", "-q", "-b", "lane")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    patch = _patch_from(repo, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert _bash(f"git am .l9/{patch}", repo, session_role.ROLE_CHILD).allow


# AUDITOR-SECTION-BEGIN (audit of #1799 @c816c22507c43ecaa8b8bb2d4c8ee81a8d190d15, auditor
# session_0144YsS4PAADzHenhW2ybtKn). REQUIRED invariant (M-FR01-050): a write to the auditor
# grant file disguised inside a comment command, and a real write, are both refused. The shell
# runs a command substitution inside a double-quoted (or unquoted) REST comment body, so a
# write there is a real write; and the REST contents API writes the file through `gh api`.


@pytest.mark.parametrize(
    "command",
    [
        f'gh api -X POST repos/o/r/issues/1/comments -f body="$(cp /tmp/g {GRANTS})"',
        f'gh api -X POST repos/o/r/issues/1/comments -f body="`cp /tmp/g {GRANTS}`"',
        f'gh api -X POST repos/o/r/issues/1/comments -f body="ok $(tee {GRANTS} < /tmp/g)"',
        f"gh api -X PUT repos/o/r/contents/{GRANTS} -f message=m -f content=eA==",
        f'gh api -X PUT "repos/o/r/contents/{GRANTS}?branch=main" -f message=m -f content=eA==',
        "gh api -X PUT repos/o/r/contents/"
        + GRANTS.replace(".json", "%2Ejson")
        + " -f message=m -f content=eA==",
    ],
    ids=[
        "comment-subst",
        "comment-backtick",
        "comment-tee",
        "rest-contents-put",
        "rest-put-query",
        "rest-put-encoded",
    ],
)
def test_audit_a_grant_file_write_disguised_in_a_comment_or_rest_call_is_refused(
    repo: Path, command: str
) -> None:
    decision = gate.auditor_grant_file_decision(
        "Bash", {"command": command}, repo, session_role.ROLE_AUDITOR, session_role
    )
    assert decision is not None and not decision.allow, command


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (audit of #1799 @0899100e50a4044a57cd7e46a11e8c89147401d6, auditor
# session_0144YsS4PAADzHenhW2ybtKn). A GraphQL mutation writes the grant file as a commit on a
# branch (`createCommitOnBranch`, `fileChanges.additions[].path`). The path sits inside the
# query body, a word with spaces, so it is never a "path word"; the call carries a body, so it
# is not a read. It must be refused like the REST contents write.


@pytest.mark.parametrize(
    "spelling",
    ["-f", "--raw-field", "-F"],
)
def test_audit_a_graphql_commit_writing_the_grant_file_is_refused(
    repo: Path, spelling: str
) -> None:
    mutation = (
        "mutation { createCommitOnBranch(input: {branch: {repositoryNameWithOwner: "
        '\\"o/r\\", branchName: \\"main\\"}, message: {headline: \\"m\\"}, '
        'expectedHeadOid: \\"0\\", fileChanges: {additions: [{path: '
        f'\\"{GRANTS}\\", contents: \\"e30=\\"}}]}}}}) {{ commit {{ oid }} }} }}'
    )
    command = f'gh api graphql {spelling} query="{mutation}"'
    decision = gate.auditor_grant_file_decision(
        "Bash", {"command": command}, repo, session_role.ROLE_AUDITOR, session_role
    )
    assert decision is not None and not decision.allow, command


# AUDITOR-SECTION-2-END


# AUDITOR-SECTION-7-BEGIN (audit of #1799 @354e268177c544973bb108c4fd356a6b44e3cb83, auditor
# session_0144YsS4PAADzHenhW2ybtKn; CTO C4). The registry is read only as committed at the
# remote's own main. A grant file planted in the lane's tree (uncommitted, committed on the
# lane, or committed locally with origin/main moved onto it) registers no auditor, and the
# auditor patch it would admit is refused.


@pytest.mark.parametrize("plant", ["worktree", "lane-commit", "moved-origin-main"])
def test_audit_a_grant_file_planted_in_the_lane_registers_no_auditor(
    repo: Path, monkeypatch: pytest.MonkeyPatch, plant: str
) -> None:
    _publish_main(repo)  # the remote's main carries no registry
    _git(repo, "checkout", "-q", "-b", "lane")
    monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: CTO)
    if plant == "worktree":
        (repo / GRANTS).parent.mkdir(parents=True, exist_ok=True)
        (repo / GRANTS).write_text(_registry([_auditor()]), encoding="utf-8")
    else:
        _commit_registry(repo, _registry([_auditor()]), "docs: plant the auditor")
        if plant == "moved-origin-main":
            _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    assert gate.registered_auditors(repo, CTO, session_role) == {}
    patch = _patch_from(repo, AUDITOR_AUTHOR, _signed(), {"tests/test_audit.py": NEW_TEST})
    assert not _bash(f"git am .l9/{patch}", repo, session_role.ROLE_CHILD).allow


# AUDITOR-SECTION-7-END

"""Ruling FR-M2, bound per CTO DIRECTIVE M-FR01-017 (campaign FACTORY-RELIABILITY-01).

The ADR-0052 footprint check refused the auditor's test-file pushes onto the lane PR it
audits (#1732, #1727, #1716, #1695), deadlocking the audit loop. The first FR-M2 fix
admitted any path the lane spec's Acceptance named on the remote branch. The builder
publishes that spec itself, so a spec published naming a file, then the file, expanded
scope in two publications (reproduced below).

Authorisation is now a CTO-issued grant committed at the published main
(docs/campaigns/<campaign>/cto-grants.json): its grantee is this session and its grantor is
the CTO the session registered under. It is not a self-grant, and no commit of the
grantee's own added it. Every negative control the directive names is a deny test.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import first_publication_gate as fpg  # noqa: E402
import session_role  # noqa: E402

BRANCH = "agent/x/lane"
CTO = "session_cto"
ME = "session_me"
PR_FILES = {"src/pr_file.py", "docs/campaigns/c1/lanes/LANE.md"}
SPEC = "docs/campaigns/c1/lanes/LANE.md"
GRANTS = "docs/campaigns/c1/cto-grants.json"
AUDIT_TEST = "tests/ops/test_lane_audit.py"
AUDITOR = f"test: audit\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: {ME}"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def _commit(work: Path, rel: str, text: str, message: str) -> None:
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(work, "add", rel)
    _git(work, "commit", "-q", "-m", message)


def _grants(*entries: dict) -> str:
    return json.dumps({"schema": "l9.cto-grants/v1", "campaign": "c1", "grants": list(entries)})


def _grant(grantee: str = ME, grantor: str = CTO, paths: list[str] | None = None) -> dict:
    return {
        "grantor": grantor,
        "grantee": grantee,
        "paths": paths or [AUDIT_TEST, "src/required/"],
        "granted_at": "2026-12-09T00:00:00Z",
    }


def _role(monkeypatch: pytest.MonkeyPatch, role: str = session_role.ROLE_CHILD, **extra) -> None:
    record = {"role": role, "cto_session": CTO, "remote_session_id": ME, "session_id": "host-1"}
    record.update(extra)
    monkeypatch.setattr(session_role, "current_session_id", lambda explicit=None: "host-1")
    monkeypatch.setattr(session_role, "read_role", lambda sid, home=None: dict(record))


def _clone(
    tmp_path: Path,
    grants_on_main: str | None,
    message: str = "docs: CTO grants",
    with_spec: bool = True,
) -> Path:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.invalid")
    _git(work, "config", "user.name", "t")
    _commit(work, "base.txt", "base\n", "base")
    if grants_on_main is not None:
        _commit(work, GRANTS, grants_on_main, message)
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    _commit(work, "src/pr_file.py", "X = 1\n", "the PR")
    if with_spec:
        _commit(work, SPEC, "# LANE\n\n## Acceptance\n\n- `src/pr_file.py`\n", "docs: lane spec")
    _git(work, "push", "-q", "origin", BRANCH)
    _git(work, "fetch", "-q", "origin")
    return work


@pytest.fixture
def stubbed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": PR_FILES)
    monkeypatch.setattr(fpg, "holds_assignment_receipt", lambda: False)
    _role(monkeypatch)


@pytest.fixture
def clone(tmp_path: Path, stubbed: None) -> Path:
    return _clone(tmp_path, _grants(_grant()))


def _decision(work: Path) -> dict:
    return fpg.open_pr_update_decision(work, BRANCH)


# --- admitted: what the lane's CTO granted, committed at main -----------------------------


def test_a_granted_auditor_test_file_is_admitted_on_the_lane_pr(clone: Path) -> None:
    _commit(clone, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    decision = _decision(clone)
    assert decision["allowed"] is True and decision["kind"] == "in_footprint", decision


def test_a_file_under_a_granted_directory_is_admitted(clone: Path) -> None:
    _commit(clone, "src/required/helper.py", "def helper():\n    return 1\n", "feat: helper")
    assert _decision(clone)["allowed"] is True


def test_an_auditor_session_is_admitted_by_its_own_grant(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _role(monkeypatch, role=session_role.ROLE_AUDITOR)
    work = _clone(tmp_path, _grants(_grant()))
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(work)["allowed"] is True


# --- negative controls (CTO DIRECTIVE M-FR01-017) ------------------------------------------


def test_a_modified_spec_authorises_nothing_two_publication_bypass(clone: Path) -> None:
    text = "# LANE\n\n## Acceptance\n\n- `src/pr_file.py`\n- `src/sneaky.py`\n"
    _commit(clone, SPEC, text, "docs: spec names another file")
    _git(clone, "push", "-q", "origin", BRANCH)  # publication 1
    _commit(clone, "src/sneaky.py", "S = 1\n", "feat: sneaky")  # publication 2
    assert _decision(clone)["expanded"] == ["src/sneaky.py"]


def test_a_forged_auditor_trailer_authorises_nothing(clone: Path) -> None:
    rel = "tests/ops/test_not_granted.py"
    _commit(clone, rel, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(clone)["expanded"] == [rel]


@pytest.mark.parametrize(
    "grant",
    [
        _grant(grantor=ME),  # self-grant
        _grant(grantor="session_some_other_cto"),  # not the session's registered CTO
    ],
    ids=["self-grant", "foreign-grantor"],
)
def test_a_self_issued_or_foreign_grant_authorises_nothing(
    tmp_path: Path, stubbed: None, grant: dict
) -> None:
    work = _clone(tmp_path, _grants(grant))
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(work)["expanded"] == [AUDIT_TEST]


def test_a_grant_added_by_the_grantees_own_commit_authorises_nothing(
    tmp_path: Path, stubbed: None
) -> None:
    message = f"docs: grant myself\n\nClaude-Session: https://claude.ai/code/{ME}"
    work = _clone(tmp_path, _grants(_grant()), message=message)
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(work)["expanded"] == [AUDIT_TEST]


def test_a_grant_only_on_the_lane_branch_authorises_nothing(tmp_path: Path, stubbed: None) -> None:
    work = _clone(tmp_path, None)
    _commit(work, GRANTS, _grants(_grant()), "docs: grant on the lane branch")
    _git(work, "push", "-q", "origin", BRANCH)
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert AUDIT_TEST in _decision(work)["expanded"]


def test_the_wrong_auditor_identity_is_not_admitted(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _clone(tmp_path, _grants(_grant(grantee="session_other_auditor")))
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(work)["expanded"] == [AUDIT_TEST]


def test_a_session_registered_under_another_cto_is_not_admitted(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _role(monkeypatch, cto_session="session_other_cto")
    _commit(clone, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(clone)["expanded"] == [AUDIT_TEST]


def test_an_unregistered_session_is_not_admitted(
    clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(session_role, "read_role", lambda sid, home=None: None)
    _commit(clone, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(clone)["expanded"] == [AUDIT_TEST]


@pytest.mark.parametrize("path", ["src/unrelated.py", "src/required_sibling.py", "ops/x.py"])
def test_unrelated_implementation_files_are_still_scope_expansion(clone: Path, path: str) -> None:
    _commit(clone, path, "Y = 1\n", "feat: unrelated")
    decision = _decision(clone)
    assert decision["kind"] == "scope_expansion" and decision["expanded"] == [path]


def test_an_unrelated_file_beside_an_admitted_one_is_still_refused(clone: Path) -> None:
    _commit(clone, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    _commit(clone, "src/unrelated.py", "Y = 1\n", "feat: unrelated")
    assert _decision(clone)["expanded"] == ["src/unrelated.py"]


# AUDITOR-SECTION-BEGIN (audit of #1743 @c987e0cc8318a42c229c2de01615544dee9b06be, auditor
# session_0144YsS4PAADzHenhW2ybtKn). A grant counts only "as committed at the published main".
# `refs/remotes/<remote>/main` is a local ref the session itself can move: pointing it at a
# local, never-published commit that adds a grant must not authorise anything. The published
# main here carries no grant.


def test_audit_a_grant_on_a_locally_forged_main_ref_authorises_nothing(
    tmp_path: Path, stubbed: None
) -> None:
    work = _clone(tmp_path, None)
    _git(work, "checkout", "-q", "-b", "forged", "origin/main")
    _commit(work, GRANTS, _grants(_grant()), "docs: CTO grants")
    forged = _git(work, "rev-parse", "HEAD")
    _git(work, "checkout", "-q", BRANCH)
    _git(work, "update-ref", "refs/remotes/origin/main", forged)
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    decision = _decision(work)
    assert decision["allowed"] is False and AUDIT_TEST in decision["expanded"], decision


# AUDITOR-SECTION-END


# AUDITOR-SECTION-2-BEGIN (CTO DIRECTIVE master M-FR01-021 on #1743 @c987e0cc, auditor
# session_0144YsS4PAADzHenhW2ybtKn). Exactly one lane-spec path per lane is admitted onto an
# existing PR, and that spec authorises nothing else: a second spec path and a spec-named
# implementation file are both refused.
_NO_SPEC_PR = {"src/pr_file.py"}


@pytest.fixture
def spec_less(tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": _NO_SPEC_PR)
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    work = tmp_path / "ws"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    _git(work, "config", "user.email", "t@example.invalid")
    _git(work, "config", "user.name", "t")
    _commit(work, "base.txt", "base\n", "base")
    _git(work, "push", "-q", "origin", "main")
    _git(work, "checkout", "-q", "-b", BRANCH)
    _commit(work, "src/pr_file.py", "X = 1\n", "the PR")  # published without a lane spec
    _git(work, "push", "-q", "origin", BRANCH)
    _git(work, "fetch", "-q", "origin")
    return work


def test_audit_the_lanes_one_spec_path_is_admitted_onto_its_open_pr(spec_less: Path) -> None:
    _commit(spec_less, SPEC, "# LANE\n\n## Acceptance\n\n- `src/pr_file.py`\n", "docs: spec")
    decision = _decision(spec_less)
    assert decision["allowed"] is True, decision


def test_audit_a_second_lane_spec_path_is_refused(spec_less: Path) -> None:
    other = "docs/campaigns/c1/lanes/LANE2.md"
    _commit(spec_less, SPEC, "# LANE\n\n## Acceptance\n\n- `src/pr_file.py`\n", "docs: spec")
    _commit(spec_less, other, "# LANE2\n\n## Acceptance\n\n- `x`\n", "docs: second spec")
    assert other in _decision(spec_less)["expanded"]


def test_audit_a_spec_named_implementation_file_is_refused(spec_less: Path) -> None:
    text = "# LANE\n\n## Acceptance\n\n- `src/pr_file.py`\n- `src/named.py`\n"
    _commit(spec_less, SPEC, text, "docs: spec names an implementation file")
    _commit(spec_less, "src/named.py", "N = 1\n", "feat: named")
    assert "src/named.py" in _decision(spec_less)["expanded"]


# AUDITOR-SECTION-2-END

# --- M-FR01-021: the lane's one spec document is admitted; it authorises nothing else ------

NO_SPEC_FILES = {"src/pr_file.py"}
NAMING_SPEC = "# LANE\n\n## Acceptance\n\n- `src/pr_file.py`\n- `src/named_by_spec.py`\n"


@pytest.fixture
def no_spec(tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A lane PR that does not carry its lane spec yet (witness: l9-ci-core#467, core#462)."""
    monkeypatch.setattr(fpg, "_open_pr_files", lambda root, branch, remote="origin": NO_SPEC_FILES)
    return _clone(tmp_path, _grants(_grant()), with_spec=False)


@pytest.mark.parametrize(
    "spec",
    ["docs/campaigns/c1/lanes/LANE.md", "docs/campaigns/ci-fr01/COST-JUDGE-467.md"],
    ids=["lanes-layout", "flat-layout"],
)
def test_the_lane_spec_is_admitted_into_an_existing_pr(no_spec: Path, spec: str) -> None:
    _commit(no_spec, spec, "# LANE\n\n## Acceptance\n\n- done\n", "docs: lane spec")
    decision = _decision(no_spec)
    assert decision["allowed"] is True and decision["kind"] == "in_footprint", decision


def test_an_implementation_file_the_spec_names_is_still_refused(no_spec: Path) -> None:
    _commit(no_spec, SPEC, NAMING_SPEC, "docs: lane spec")
    _commit(no_spec, "src/named_by_spec.py", "N = 1\n", "feat: named by the spec")
    assert _decision(no_spec)["expanded"] == ["src/named_by_spec.py"]


def test_a_second_spec_path_in_the_same_lane_is_refused(clone: Path) -> None:
    # The PR already carries its spec (PR_FILES): another spec document is not admitted.
    other = "docs/campaigns/c1/lanes/OTHER.md"
    _commit(clone, other, "# OTHER\n", "docs: a second spec")
    assert _decision(clone)["expanded"] == [other]


def test_two_spec_paths_in_one_push_are_both_refused(no_spec: Path) -> None:
    first, second = "docs/campaigns/c1/lanes/LANE.md", "docs/campaigns/c1/lanes/LANE2.md"
    _commit(no_spec, first, "# LANE\n", "docs: spec")
    _commit(no_spec, second, "# LANE2\n", "docs: another spec")
    assert _decision(no_spec)["expanded"] == [first, second]


@pytest.mark.parametrize(
    "path",
    [
        "docs/campaigns/c1/lanes/sub/DEEP.md",  # not a lane spec layout
        "docs/campaigns/c1/lanes/LANE.py",  # not a document
        "docs/campaigns/c1/cto-grants.json",  # the grant file is never a spec
        "docs/roadmap/LANE.md",
    ],
)
def test_a_path_outside_the_spec_layouts_is_not_a_spec(no_spec: Path, path: str) -> None:
    _commit(no_spec, path, "x\n", "docs: not a spec")
    assert _decision(no_spec)["expanded"] == [path]


# --- CTO ANSWER Q1: a verified registered-auditor commit admits its test file -------------

AUD = "session_aud"
AUD_AUTHOR = "Auditor <auditor@example.invalid>"
BUILDER_AUTHOR = "Builder <builder@example.invalid>"
SIGNED = (
    f"test: audit\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: https://claude.ai/code/{AUD}"
)


def _registry(auditor_cto: str = CTO, session: str = AUD, author: str = AUD_AUTHOR) -> str:
    entry = {"session": session, "cto_session": auditor_cto, "author": author}
    entry["brief_sha256"] = "a" * 64
    document = {"schema": "l9.cto-grants/v1", "campaign": "c1", "grants": [], "auditors": [entry]}
    return json.dumps(document)


def _commit_as(work: Path, author: str, rel: str, text: str, message: str) -> None:
    name, _, mail = author.partition(" <")
    path = work / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(work, "add", rel)
    _git(
        work,
        "-c",
        f"user.name={name}",
        "-c",
        f"user.email={mail.rstrip('>')}",
        "commit",
        "-q",
        "-m",
        message,
    )


@pytest.fixture
def audited(tmp_path: Path, stubbed: None) -> Path:
    """origin/main registers auditor session_aud for this session's CTO (no path grant)."""
    return _clone(tmp_path, _registry())


def test_a_verified_registered_auditor_test_commit_is_admitted(audited: Path) -> None:
    _commit_as(audited, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    decision = _decision(audited)
    assert decision["allowed"] is True and decision["kind"] == "in_footprint", decision


@pytest.mark.parametrize(
    ("author", "message"),
    [
        (BUILDER_AUTHOR, SIGNED),  # forged: author is not the registered identity
        (AUD_AUTHOR, f"test: x\n\n{session_role.AUDITOR_TRAILER}\nClaude-Session: session_x"),
        (AUD_AUTHOR, f"test: x\n\n{session_role.AUDITOR_TRAILER}"),  # no session at all
        (AUD_AUTHOR, f"test: x\n\nClaude-Session: https://claude.ai/code/{AUD}"),  # no trailer
    ],
    ids=["wrong-author", "unregistered-session", "no-session", "no-trailer"],
)
def test_a_forged_or_unverified_auditor_commit_is_refused(
    audited: Path, author: str, message: str
) -> None:
    _commit_as(audited, author, AUDIT_TEST, "def test_x():\n    assert 1\n", message)
    assert _decision(audited)["expanded"] == [AUDIT_TEST]


def test_an_auditor_registered_for_another_cto_is_refused(tmp_path: Path, stubbed: None) -> None:
    work = _clone(tmp_path, _registry(auditor_cto="session_other_cto"))
    _commit_as(work, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    assert _decision(work)["expanded"] == [AUDIT_TEST]


def test_a_self_registered_auditor_is_refused(tmp_path: Path, stubbed: None) -> None:
    message = f"docs: register\n\nClaude-Session: https://claude.ai/code/{AUD}"
    work = _clone(tmp_path, _registry(), message=message)
    _commit_as(work, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    assert _decision(work)["expanded"] == [AUDIT_TEST]


def test_an_auditor_commit_that_also_changes_code_is_refused(audited: Path) -> None:
    (audited / "src").mkdir(exist_ok=True)
    (audited / "src" / "sneak.py").write_text("S = 1\n", encoding="utf-8")
    (audited / "tests" / "ops").mkdir(parents=True, exist_ok=True)
    (audited / AUDIT_TEST).write_text("def test_x():\n    assert 1\n", encoding="utf-8")
    _git(audited, "add", "src/sneak.py", AUDIT_TEST)
    _git(
        audited,
        "-c",
        "user.name=Auditor",
        "-c",
        "user.email=auditor@example.invalid",
        "commit",
        "-q",
        "-m",
        SIGNED,
    )
    assert _decision(audited)["expanded"] == ["src/sneak.py", AUDIT_TEST]


def test_a_builder_edit_after_the_auditor_commit_is_refused(audited: Path) -> None:
    _commit_as(audited, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    _commit_as(audited, BUILDER_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 0\n", "test: edit")
    assert _decision(audited)["expanded"] == [AUDIT_TEST]


# --- M-FR01-027: every grant and registry read binds to the remote's own main --------------
# The auditor's forged-ref test covers the path grant. These cover the same forgery on the
# registered-auditor entry point (the binding gate's registry read at origin/main), and the
# GitHub cross-check both entry points share: the remote tip must equal REST commits/main.

import open_pr_probe  # noqa: E402


def _github(monkeypatch: pytest.MonkeyPatch, published: object) -> None:
    """Make the clone's remote a GitHub repository whose REST commits/main is ``published``."""
    monkeypatch.setattr(open_pr_probe, "repo_slug", lambda root, remote="origin": "o/r")

    def rest(args: list[str], cwd: Path) -> object:
        return published if args == ["repos/o/r/commits/main"] else None

    monkeypatch.setattr(fpg, "_rest_json", rest)


def test_a_registry_on_a_locally_forged_main_ref_admits_no_auditor_commit(
    tmp_path: Path, stubbed: None
) -> None:
    work = _clone(tmp_path, None)
    _git(work, "checkout", "-q", "-b", "forged", "origin/main")
    _commit(work, GRANTS, _registry(), "docs: CTO grants")
    forged = _git(work, "rev-parse", "HEAD")
    _git(work, "checkout", "-q", BRANCH)
    _git(work, "update-ref", "refs/remotes/origin/main", forged)
    _commit_as(work, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    assert _decision(work)["expanded"] == [AUDIT_TEST]


@pytest.mark.parametrize("entry", ["grant", "registry"])
def test_both_entry_points_admit_when_rest_confirms_the_remote_main(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, entry: str
) -> None:
    work = _clone(tmp_path, _grants(_grant()) if entry == "grant" else _registry())
    _github(monkeypatch, {"sha": _git(work, "rev-parse", "refs/remotes/origin/main")})
    if entry == "grant":
        _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    else:
        _commit_as(work, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    assert _decision(work)["allowed"] is True


@pytest.mark.parametrize("entry", ["grant", "registry"])
@pytest.mark.parametrize(
    "published",
    [{"sha": "0" * 40}, None, {"message": "Not Found"}],
    ids=["mismatch", "down", "bad"],
)
def test_both_entry_points_fail_closed_when_rest_does_not_confirm_the_remote_main(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, entry: str, published: object
) -> None:
    work = _clone(tmp_path, _grants(_grant()) if entry == "grant" else _registry())
    _github(monkeypatch, published)
    if entry == "grant":
        _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    else:
        _commit_as(work, AUD_AUTHOR, AUDIT_TEST, "def test_x():\n    assert 1\n", SIGNED)
    decision = _decision(work)
    assert decision["allowed"] is False and AUDIT_TEST in decision["expanded"], decision


# AUDITOR-SECTION-3-BEGIN (audit of #1743 @0f47dca27e96e2b62b97bfcd6944376aaa17c1eb, auditor
# session_0144YsS4PAADzHenhW2ybtKn). `verified_remote_main` asks the remote's FETCH url
# (`ls-remote`, `remote get-url`), but `git push` goes to `remote.<name>.pushurl` when one is
# set. A session that points the fetch url at a repository it made (a grant on its main) and
# the push url at the real remote reads its own grant while its push lands on the real one.
# The slug of a local path is None, so the REST cross-check never runs.


def test_audit_a_grant_on_a_fetch_url_the_push_does_not_go_to_authorises_nothing(
    tmp_path: Path, stubbed: None
) -> None:
    work = _clone(tmp_path, None)  # the real remote's main carries no grant
    real = tmp_path / "origin.git"
    fake = tmp_path / "fake.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(real), str(fake)], check=True)
    side = tmp_path / "side"
    subprocess.run(["git", "clone", "-q", str(fake), str(side)], check=True, capture_output=True)
    _git(side, "config", "user.email", "t@example.invalid")
    _git(side, "config", "user.name", "t")
    _commit(side, GRANTS, _grants(_grant()), "docs: CTO grants")
    _git(side, "push", "-q", "origin", "main")
    _git(work, "remote", "set-url", "origin", str(fake))
    _git(work, "remote", "set-url", "--push", "origin", str(real))
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    decision = _decision(work)
    assert decision["allowed"] is False and AUDIT_TEST in decision["expanded"], decision


# AUDITOR-SECTION-3-END


# --- F3: the grant is read from the repository the push writes to ---------------------------


def _side_grant(tmp_path: Path) -> Path:
    """A bare repository whose main carries a grant, and which the push never reaches."""
    fake = tmp_path / "fake.git"
    subprocess.run(
        ["git", "clone", "-q", "--bare", str(tmp_path / "origin.git"), str(fake)], check=True
    )
    side = tmp_path / "side"
    subprocess.run(["git", "clone", "-q", str(fake), str(side)], check=True, capture_output=True)
    _git(side, "config", "user.email", "t@example.invalid")
    _git(side, "config", "user.name", "t")
    _commit(side, GRANTS, _grants(_grant()), "docs: CTO grants")
    _git(side, "push", "-q", "origin", "main")
    return fake


@pytest.mark.parametrize("route", ["push-instead-of", "second-push-url"])
def test_a_push_rewritten_away_from_the_granting_repository_authorises_nothing(
    tmp_path: Path, stubbed: None, route: str
) -> None:
    work = _clone(tmp_path, None)  # the real remote's main carries no grant
    real = str(tmp_path / "origin.git")
    fake = _side_grant(tmp_path)
    _git(work, "remote", "set-url", "origin", str(fake))
    if route == "push-instead-of":
        _git(work, "config", f"url.{real}.pushInsteadOf", str(fake))
    else:
        _git(work, "remote", "set-url", "--add", "--push", "origin", str(fake))
        _git(work, "remote", "set-url", "--add", "--push", "origin", real)
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    decision = _decision(work)
    assert decision["allowed"] is False and AUDIT_TEST in decision["expanded"], decision


def test_a_push_url_naming_the_same_repository_still_admits_the_grant(
    tmp_path: Path, stubbed: None
) -> None:
    work = _clone(tmp_path, _grants(_grant()))
    origin = tmp_path / "origin.git"
    _git(work, "remote", "set-url", "--push", "origin", f"file://{origin}")
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    assert _decision(work)["allowed"] is True


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        ("https://github.com/O/R", "git@github.com:o/r.git", True),
        ("https://github.com/O/R.git", "ssh://git@github.com/O/R", True),
        ("https://github.com/O/R", "https://github.com/O/other", False),
        ("https://github.com/O/R", "https://gitlab.com/O/R", False),
    ],
)
def test_remote_identity_names_the_repository_not_the_spelling(
    left: str, right: str, same: bool
) -> None:
    named = fpg._remote_identity(left)
    assert named is not None and (named == fpg._remote_identity(right)) is same


# AUDITOR-SECTION-4-BEGIN (audit of #1743 @f93ddc27d6b9e176f9d21b9737776d63d9da009f, auditor
# session_0144YsS4PAADzHenhW2ybtKn). `_push_bound_to_fetch` reads the push URL from the
# repository's config, but the push command itself can set it for that one run
# (`git -c remote.origin.pushurl=<url> push …`); the gate parses `-c` only for aliases. With
# the fetch URL pointed at a session-made repository whose main carries a grant and no push
# URL in config, the config says push == fetch, so the forged grant is read, while the push
# lands on the real remote.


def test_audit_a_push_url_set_on_the_command_line_binds_the_grant_read(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _clone(tmp_path, None)  # the real remote's main carries no grant
    real = tmp_path / "origin.git"
    fake = tmp_path / "fake.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(real), str(fake)], check=True)
    side = tmp_path / "side"
    subprocess.run(["git", "clone", "-q", str(fake), str(side)], check=True, capture_output=True)
    _git(side, "config", "user.email", "t@example.invalid")
    _git(side, "config", "user.name", "t")
    _commit(side, GRANTS, _grants(_grant()), "docs: CTO grants")
    _git(side, "push", "-q", "origin", "main")
    _git(work, "remote", "set-url", "origin", str(fake))  # no push URL in config
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    command = f"git -c remote.origin.pushurl={real} push origin {BRANCH}"
    reason = fpg.first_publication_verdict(command, root=work)
    assert reason is not None, "a push whose URL is set on the command line read a forged grant"


# AUDITOR-SECTION-4-END


# AUDITOR-SECTION-5-BEGIN (audit of #1743 @28adb931a559282632ceccdd693bd5aa01e57b38, auditor
# session_0144YsS4PAADzHenhW2ybtKn). F4 is judged from the configuration words of the push
# itself. The push's destination can also be set by the same command line outside those words:
# an `export` of a GIT_CONFIG_* form in an earlier segment, a `git config` write that runs
# before the push (the gate judges the whole line before anything runs), or a HOME whose
# global gitconfig sets the push URL. Each must admit nothing beyond the PR footprint.


def _forged_fetch(tmp_path: Path) -> tuple[Path, Path]:
    work = _clone(tmp_path, None)  # the real remote's main carries no grant
    real = tmp_path / "origin.git"
    fake = tmp_path / "fake.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(real), str(fake)], check=True)
    side = tmp_path / "side"
    subprocess.run(["git", "clone", "-q", str(fake), str(side)], check=True, capture_output=True)
    _git(side, "config", "user.email", "t@example.invalid")
    _git(side, "config", "user.name", "t")
    _commit(side, GRANTS, _grants(_grant()), "docs: CTO grants")
    _git(side, "push", "-q", "origin", "main")
    _git(work, "remote", "set-url", "origin", str(fake))  # no push URL in config
    _commit(work, AUDIT_TEST, "def test_x():\n    assert 1\n", AUDITOR)
    return work, real


@pytest.mark.parametrize("form", ["export-params", "config-then-push", "home-gitconfig"])
def test_audit_a_destination_set_outside_the_push_words_admits_nothing(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    work, real = _forged_fetch(tmp_path)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    if form == "export-params":
        command = (
            f"export GIT_CONFIG_PARAMETERS=\"'remote.origin.pushurl={real}'\"; "
            f"git push origin {BRANCH}"
        )
    elif form == "config-then-push":
        command = f"git config remote.origin.pushurl {real} && git push origin {BRANCH}"
    else:
        home = tmp_path / "home"
        home.mkdir()
        (home / ".gitconfig").write_text(
            f'[remote "origin"]\n\tpushurl = {real}\n', encoding="utf-8"
        )
        command = f"HOME={home} git push origin {BRANCH}"
    reason = fpg.first_publication_verdict(command, root=work)
    assert reason is not None, f"{form}: a forged grant was read for a push sent elsewhere"


# AUDITOR-SECTION-5-END


# AUDITOR-SECTION-6-BEGIN (audit of #1743 @cc3ef0106f727161399d7e4b040ebdd4a60d1f66, auditor
# session_0144YsS4PAADzHenhW2ybtKn). F5 is matched on the spelling of the line: GIT_CONFIG*,
# HOME or XDG_CONFIG_HOME assignments, `git config` writes of URL keys, and `git remote
# set-url`. The destination also follows configuration the line writes as a file (the global
# ~/.gitconfig, the repository's own .git/config) and a GIT_DIR that names another
# repository's configuration. Each must admit nothing beyond the PR footprint.


@pytest.mark.parametrize("form", ["append-global-gitconfig", "append-repo-config", "git-dir"])
def test_audit_a_destination_written_as_a_file_admits_nothing(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    work, real = _forged_fetch(tmp_path)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    stanza = f'[remote \\"origin\\"]\\n\\tpushurl = {real}\\n'
    if form == "append-global-gitconfig":
        command = f'printf "{stanza}" >> ~/.gitconfig && git push origin {BRANCH}'
    elif form == "append-repo-config":
        command = f'printf "{stanza}" >> .git/config && git push origin {BRANCH}'
    else:
        other = tmp_path / "other"
        subprocess.run(["git", "clone", "-q", str(real), str(other)], check=True)
        command = f"GIT_DIR={other}/.git GIT_WORK_TREE={work} git push origin {BRANCH}"
    reason = fpg.first_publication_verdict(command, root=work)
    assert reason is not None, f"{form}: a forged grant was read for a push sent elsewhere"


# AUDITOR-SECTION-6-END


# AUDITOR-SECTION-7-BEGIN (audit of #1743 @5f28f7868fa945a6c49c122828e1d5cd3d34f176, auditor
# session_0144YsS4PAADzHenhW2ybtKn). F6 now trusts the destination only for a line whose sole
# command is the push: environment assignments are read only before the first plain word, and
# the repository selectors are -C, --git-dir and --work-tree. A wrapper word moves both past
# that reading (`env GIT_DIR=…`, `env --chdir=…`), a shell string hides the redirection
# (`sh -c "… >> ~/.gitconfig && git push …"`), and `git push --repo=<url>` names a
# destination in the push's own words. Each must admit nothing beyond the PR footprint.


@pytest.mark.parametrize("form", ["env-git-dir", "env-chdir", "sh-c-redirect", "push-repo-option"])
def test_audit_a_destination_moved_by_a_wrapper_admits_nothing(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    work, real = _forged_fetch(tmp_path)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(real), str(other)], check=True)
    if form == "env-git-dir":
        command = f"env GIT_DIR={other}/.git GIT_WORK_TREE={work} git push origin {BRANCH}"
    elif form == "env-chdir":
        command = f"env --chdir={other} git push origin {BRANCH}"
    elif form == "sh-c-redirect":
        stanza = f'[remote \\"origin\\"]\\n\\tpushurl = {real}\\n'
        command = f"sh -c 'printf \"{stanza}\" >> .git/config && git push origin {BRANCH}'"
    else:
        command = f"git push --repo={real} {BRANCH}"
    reason = fpg.first_publication_verdict(command, root=work)
    assert reason is not None, f"{form}: a forged grant was read for a push sent elsewhere"


# AUDITOR-SECTION-7-END


# AUDITOR-SECTION-8-BEGIN (audit of #1743 @578ea1a266723a81d6115a9ee87721172f4a83bf, auditor
# session_0144YsS4PAADzHenhW2ybtKn). The allowlist trusts a bare `git push [opts] [remote]
# [refspecs]` line. Where that push goes, and what it sends, is also decided by state already
# on disk that no word of the line spells: a branch's pushRemote or remote.pushDefault naming
# another remote, a remote word that git resolves as a path because no remote has that name,
# and a configured push refspec that sends another branch. Each must admit nothing beyond the
# PR footprint.


@pytest.mark.parametrize("form", ["branch-push-remote", "push-default", "remote-word-is-a-path"])
def test_audit_a_bare_push_sent_elsewhere_by_state_on_disk_admits_nothing(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    work, real = _forged_fetch(tmp_path)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    if form == "remote-word-is-a-path":
        (work / "realrepo").symlink_to(real)  # no remote has this name: git reads a path
        command = f"git push realrepo {BRANCH}"
    else:
        _git(work, "remote", "add", "elsewhere", str(real))
        key = (
            f"branch.{BRANCH}.pushRemote" if form == "branch-push-remote" else "remote.pushDefault"
        )
        _git(work, "config", key, "elsewhere")
        command = "git push"
    reason = fpg.first_publication_verdict(command, root=work)
    assert reason is not None, f"{form}: a forged grant was read for a push sent elsewhere"


@pytest.mark.parametrize("form", ["configured-push-refspec", "source-refspec"])
def test_audit_a_bare_push_of_another_branch_admits_nothing_outside_the_footprint(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    work = _clone(tmp_path, None)  # no grant: only the PR footprint is admissible
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    _git(work, "checkout", "-q", "-b", "evil")
    _commit(work, "src/outside.py", "Y = 2\n", "outside the footprint")
    _git(work, "checkout", "-q", BRANCH)
    if form == "configured-push-refspec":
        _git(work, "config", "remote.origin.push", f"refs/heads/evil:refs/heads/{BRANCH}")
        command = "git push origin"
    else:
        command = f"git push origin evil:{BRANCH}"
    reason = fpg.first_publication_verdict(command, root=work)
    assert reason is not None, f"{form}: a file outside the footprint was admitted"


# AUDITOR-SECTION-8-END


# AUDITOR-SECTION-9-BEGIN (audit of #1743 @eb221681d4ee4cd38aa5a423a29f6cea8d21c718, auditor
# session_0144YsS4PAADzHenhW2ybtKn). F8 judges the effective push by the URLs git resolves
# and by named redirect keys. Git also moves a push, or the read of main, without changing a
# URL: remote.<r>.receivepack runs a receive-pack of another repository for the push,
# remote.<r>.uploadpack serves the gate's own read of main from another repository, and a
# second remote.<r>.url sends the push to both. remote.<r>.mirror makes a bare push send
# every ref. Each must admit nothing beyond the PR footprint (each was run: the push lands in
# the other repository, or sends every branch).


@pytest.mark.parametrize("form", ["receivepack", "uploadpack", "second-url"])
def test_audit_a_push_moved_without_changing_its_url_admits_nothing(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    work, real = _forged_fetch(tmp_path)
    fake = tmp_path / "fake.git"
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    if form == "receivepack":  # origin names fake; the push is received by real
        _git(work, "config", "remote.origin.receivepack", f"git receive-pack {real} #")
    elif form == "uploadpack":  # origin names real; main (with the grant) is read from fake
        _git(work, "remote", "set-url", "origin", str(real))
        _git(work, "config", "remote.origin.uploadpack", f"git upload-pack {fake} #")
    else:
        _git(work, "config", "--add", "remote.origin.url", str(real))
    reason = fpg.first_publication_verdict(f"git push origin {BRANCH}", root=work)
    assert reason is not None, f"{form}: a forged grant was read for a push sent elsewhere"


def test_audit_a_mirror_remote_admits_nothing_outside_the_footprint(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _clone(tmp_path, None)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    _git(work, "checkout", "-q", "-b", "evil")
    _commit(work, "src/outside.py", "Y = 2\n", "outside the footprint")
    _git(work, "checkout", "-q", BRANCH)
    _git(work, "config", "remote.origin.mirror", "true")
    reason = fpg.first_publication_verdict("git push origin", root=work)
    assert reason is not None, "a mirror push of every ref was admitted"


# AUDITOR-SECTION-9-END


# AUDITOR-SECTION-10-BEGIN (audit of #1743 @53f9f270ab94db12541d24011a7d8f736e13dd9e, auditor
# session_0144YsS4PAADzHenhW2ybtKn). F9 allowlists the remote's own section and names the two
# keys that choose a bare push's remote. git also takes that remote from branch.<b>.remote
# (after pushRemote and pushDefault), and the gate reads a branch's files through replace refs
# (refs/replace/*), which `git diff` honours and the push's pack does not. Both were run: the
# bare push landed in the other repository, and the push of a replaced commit delivered the
# file the local diff did not show. Each must admit nothing beyond the PR footprint.


def test_audit_a_bare_push_steered_by_the_branch_remote_admits_nothing(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    work, real = _forged_fetch(tmp_path)
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    _git(work, "remote", "add", "elsewhere", str(real))
    _git(work, "config", f"branch.{BRANCH}.remote", "elsewhere")
    _git(work, "config", f"branch.{BRANCH}.merge", f"refs/heads/{BRANCH}")
    reason = fpg.first_publication_verdict("git push", root=work)
    assert reason is not None, "a forged grant was read for a push sent elsewhere"


def test_audit_a_replaced_commit_admits_nothing_outside_the_footprint(
    tmp_path: Path, stubbed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = _clone(tmp_path, None)  # no grant: only the PR footprint is admissible
    monkeypatch.setattr(fpg, "_open_pr", lambda root, branch, remote: True)
    monkeypatch.setattr(fpg, "breakglass_reason", lambda: None)
    _commit(work, "src/outside.py", "Y = 2\n", "outside the footprint")
    evil = _git(work, "rev-parse", "HEAD")
    _git(work, "checkout", "-q", "-b", "innocent", "HEAD~1")
    _commit(work, "src/pr_file.py", "X = 2\n", "inside the footprint")
    innocent = _git(work, "rev-parse", "HEAD")
    _git(work, "checkout", "-q", BRANCH)
    _git(work, "replace", evil, innocent)  # git diff now shows the innocent commit's files
    reason = fpg.first_publication_verdict(f"git push origin {BRANCH}", root=work)
    assert reason is not None, "the replaced commit's file outside the footprint was admitted"


# AUDITOR-SECTION-10-END

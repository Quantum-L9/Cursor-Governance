"""CG#1699 (session friction ``cto-grants-brief-digest-required``), CG side only.

Lane AUDITOR-CONVERGE, campaign FACTORY-RELIABILITY-01 (CTO ANSWER M-FR01-003): the
per-repository ``cto-grants.json`` files belong to those repositories' owners; this repository
owns the schema and the validator. Two defects kept the owners from publishing a valid file:

1. ``validate_cto_grants.py --root <other checkout>`` read the schema and the binding gate from
   ``<root>``, so in any repository but this one it failed on an unreadable schema.
2. ``brief_sha256`` was required but never defined precisely, and nothing produced it: a CTO
   that kept no digest could not write a valid ``auditors`` entry. It is now defined as the
   ``brief.sha256`` ``cto_mode.py launch-spec`` prints (sha256 of the brief file's bytes), and
   ``--auditor-entry`` computes it. The schema keeps it required; nothing is weakened.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[3]
VALIDATOR = ROOT / "ops" / "scripts" / "validate_cto_grants.py"
SCHEMA = ROOT / "governance" / "cto-mode" / "schemas" / "cto-grants.schema.json"
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import session_role  # noqa: E402

AUDITOR = "session_01AuditorPortable"
CTO = "session_01CtoPortable"
AUTHOR = "Claude <noreply@anthropic.com>"


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=cwd,
    )


def _other_repo(tmp_path: Path, document: dict) -> Path:
    """A checkout of another repository: grant files only, no schema, no gate."""
    other = tmp_path / "l9-ci-core"
    campaign = other / "docs" / "campaigns" / document["campaign"]
    campaign.mkdir(parents=True)
    (campaign / "cto-grants.json").write_text(json.dumps(document), encoding="utf-8")
    return other


def _entry(brief_sha256: str) -> dict[str, str]:
    return {"session": AUDITOR, "cto_session": CTO, "author": AUTHOR, "brief_sha256": brief_sha256}


def _document(campaign: str, *auditors: dict[str, str]) -> dict:
    return {
        "schema": "l9.cto-grants/v1",
        "campaign": campaign,
        "grants": [],
        "auditors": [*auditors],
    }


def test_a_valid_file_in_another_repository_validates(tmp_path: Path) -> None:
    other = _other_repo(tmp_path, _document("ci-core-pec-2026-12", _entry("a" * 64)))
    done = _run("--root", str(other), cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "PASS" in done.stdout


def test_an_invalid_file_in_another_repository_still_fails_loudly(tmp_path: Path) -> None:
    other = _other_repo(tmp_path, _document("ci-core-pec-2026-12", _entry("nothex")))
    done = _run("--root", str(other), cwd=tmp_path)
    assert done.returncode == 1
    assert "schema" in done.stdout and "unreadable schema" not in done.stdout


def test_another_repository_with_no_grant_file_is_not_a_pass(tmp_path: Path) -> None:
    """Empty discovery is not evidence (rules/45): a repository with no file fails."""
    other = tmp_path / "l9-sdk"
    other.mkdir()
    done = _run("--root", str(other), cwd=tmp_path)
    assert done.returncode == 1
    assert "no docs/campaigns/*/cto-grants.json" in done.stdout


def test_this_repository_still_validates() -> None:
    done = _run("--root", str(ROOT))
    assert done.returncode == 0, done.stdout + done.stderr


def test_auditor_entry_computes_the_launch_spec_brief_digest(tmp_path: Path) -> None:
    brief = tmp_path / "AUDITOR.md"
    brief.write_bytes(b"# Audit lane X\nBrief-Kind: auditor\n\xe2\x80\x94 bytes, not text\n")
    done = _run(
        "--auditor-entry",
        "--session",
        AUDITOR,
        "--cto-session",
        CTO,
        "--author",
        AUTHOR,
        "--brief",
        str(brief),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    entry = json.loads(done.stdout)
    assert entry == _entry(hashlib.sha256(brief.read_bytes()).hexdigest())
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(_document("c", entry), schema)
    assert gate._valid_grant_document(_document("c", entry), "c")


@pytest.mark.parametrize(
    ("args", "reason"),
    [
        (["--session", AUDITOR, "--cto-session", CTO, "--author", AUTHOR], "--brief"),
        (["--session", CTO, "--cto-session", CTO, "--author", AUTHOR, "--brief", "{brief}"], "own"),
        (
            ["--session", "nope", "--cto-session", CTO, "--author", AUTHOR, "--brief", "{brief}"],
            "session",
        ),
        (
            [
                "--session",
                AUDITOR,
                "--cto-session",
                CTO,
                "--author",
                AUTHOR,
                "--brief",
                "{missing}",
            ],
            "brief",
        ),
    ],
    ids=["no-brief", "own-cto", "bad-session", "unreadable-brief"],
)
def test_auditor_entry_refuses_what_the_gate_would_refuse(
    tmp_path: Path, args: list[str], reason: str
) -> None:
    brief = tmp_path / "AUDITOR.md"
    brief.write_text("Brief-Kind: auditor\n", encoding="utf-8")
    argv = [a.format(brief=brief, missing=tmp_path / "missing.md") for a in args]
    done = _run("--auditor-entry", *argv)
    assert done.returncode == 2, done.stdout + done.stderr
    assert reason in json.loads(done.stdout)["error"]


def test_the_schema_defines_what_brief_sha256_hashes_and_keeps_it_required() -> None:
    auditor = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]["auditor"]
    assert "brief_sha256" in auditor["required"]
    assert auditor["properties"]["brief_sha256"]["pattern"] == "^[0-9a-f]{64}$"
    description = auditor["properties"]["brief_sha256"]["description"]
    assert "launch-spec" in description and "--auditor-entry" in description


# --- Wave 2 (CTO DIRECTIVE M-FR01-017): the cross-repository flow, end to end -----------
#
# CG#1699 wave 2 (CTO DIRECTIVE M-FR01-017): the cross-repository grant flow, end to end.
#
# A consumer repository (no governance files of its own) runs the whole route the CTO uses:
#
# 1. **Generation.** The auditor's launch brief is committed in the campaign (W6:
#    ``docs/campaigns/<campaign>/lanes/<LANE>.brief.md``).
#    ``validate_cto_grants.py --auditor-entry --brief <it>`` prints the ``auditors`` entry. Its
#    ``brief_sha256`` is the sha256 of the brief's bytes, which is the ``brief.sha256``
#    ``cto_mode.py launch-spec --role auditor`` prints for the brief it commissioned.
# 2. **Validation.** ``validate_cto_grants.py --root <consumer> --verify-briefs`` reads the schema
#    and the gate from this governance checkout. It also requires every auditor digest to match
#    a brief committed in that campaign, so a digest of any other text is refused.
# 3. **Contribution.** The registered auditor's commit, applied by the builder with ``git am`` in
#    the consumer checkout, passes ``coding_agent_binding_gate``. An unregistered auditor, a
#    forged author, another CTO's registry and a malformed grant file are still refused.

CAMPAIGN = "consumer-campaign-1"
CF_CTO = "session_01ConsumerCto"
CF_AUDITOR = "session_01ConsumerAuditor"
AUDITOR_AUTHOR = "Auditor <auditor@example.invalid>"
BRIEF_REL = f"docs/campaigns/{CAMPAIGN}/lanes/LANE-X.brief.md"
GRANTS_REL = f"docs/campaigns/{CAMPAIGN}/cto-grants.json"
BRIEF_TEXT = (
    "Brief-SHA256: (recorded by the CF_CTO)\n\n# Audit lane LANE-X\n"
    "Brief-Kind: auditor\nLane-PR: Quantum-L9/l9-consumer#7\n\n## SCOPE\nAudit it.\n"
)
NEW_TEST = "def test_x():\n    assert 1\n"


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    return done.stdout.decode()


def _validator(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=cwd,
    )


def _cf_entry(brief: Path, *, session: str = CF_AUDITOR, cto: str = CF_CTO) -> dict[str, str]:
    done = _validator(
        "--auditor-entry",
        "--session",
        session,
        "--cto-session",
        cto,
        "--author",
        AUDITOR_AUTHOR,
        "--brief",
        str(brief),
        cwd=brief.parent,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(done.stdout)


def _grants(*auditors: dict[str, str]) -> str:
    return json.dumps(
        {"schema": "l9.cto-grants/v1", "campaign": CAMPAIGN, "grants": [], "auditors": [*auditors]},
        indent=2,
    )


@pytest.fixture
def consumer(tmp_path: Path) -> Path:
    """A consumer checkout: an auditor test, the committed brief, no governance files."""
    repo = tmp_path / "l9-consumer"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "builder@example.invalid")
    _git(repo, "config", "user.name", "builder")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_audit.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".l9/\n", encoding="utf-8")
    (repo / ".l9").mkdir()
    (repo / BRIEF_REL).parent.mkdir(parents=True)
    (repo / BRIEF_REL).write_text(BRIEF_TEXT, encoding="utf-8")
    _git(repo, "add", "tests/test_audit.py", ".gitignore", BRIEF_REL)
    _git(repo, "commit", "-q", "-m", f"test: audit\n\n{session_role.AUDITOR_TRAILER}")
    assert not (repo / "governance").exists() and not (repo / "ops").exists()
    return repo


def _publish_grants(repo: Path, text: str) -> None:
    """The CF_CTO's builder commits the grant file and publishes it to the real origin.

    The gate reads the auditor registry at the remote's own main
    (``first_publication_gate.verified_remote_main``), never at a local ``origin/main`` ref
    a session could have moved with update-ref (#1743/#1799 audit F1, CTO DIRECTIVE
    M-FR01-027), so the grant reaches origin by a push and the ref by a fetch."""
    (repo / GRANTS_REL).write_text(text, encoding="utf-8")
    _git(repo, "add", GRANTS_REL)
    _git(repo, "commit", "-q", "-m", "docs: register the campaign auditor")
    origin = repo.parent / f"{repo.name}-origin.git"
    if not origin.exists():
        subprocess.run(
            ["git", "init", "-q", "--bare", "-b", "main", str(origin)],
            check=True,
            capture_output=True,
        )
        _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "origin", "HEAD:refs/heads/main")
    _git(repo, "fetch", "-q", "origin")


def _auditor_patch(repo: Path, *, author: str = AUDITOR_AUTHOR, session: str = CF_AUDITOR) -> str:
    """The auditor's commit as a format-patch; HEAD is left on the builder's lane."""
    _git(repo, "checkout", "-q", "-b", "auditor-side")
    (repo / "tests" / "test_audit.py").write_text(NEW_TEST, encoding="utf-8")
    name, _, mail = author.partition(" <")
    _git(repo, "add", "tests/test_audit.py")
    message = (
        f"test: auditor finding\n\n{session_role.AUDITOR_TRAILER}\n"
        f"Claude-Session: https://claude.ai/code/{session}"
    )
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
    out = _git(repo, "format-patch", "-1", "HEAD", "-o", str(repo / ".l9")).strip()
    _git(repo, "checkout", "-q", "lane")
    return Path(out).name


def _git_am(repo: Path, patch: str) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": f"git am .l9/{patch}"},
        cwd=repo,
        env={},
        session_id="builder-session",
        is_child=lambda _sid: False,
        role_of=lambda _sid: session_role.ROLE_CHILD,
    )


@pytest.fixture
def builder_of(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    def bind(cto: str) -> None:
        monkeypatch.setattr(gate, "_lane_cto_session", lambda _roles: cto)

    return bind


def _lane(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "lane")


# --- the whole flow ---------------------------------------------------------------------------


def test_the_commissioned_auditor_contributes_through_the_consumer_route(
    consumer: Path, builder_of, tmp_path: Path
) -> None:
    entry = _cf_entry(consumer / BRIEF_REL)
    assert entry["brief_sha256"] == hashlib.sha256((consumer / BRIEF_REL).read_bytes()).hexdigest()
    _publish_grants(consumer, _grants(entry))
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer)
    decision = _git_am(consumer, patch)
    assert decision.allow, decision.reason


# --- the digest must be the commissioned brief's ----------------------------------------------


def test_a_digest_of_any_other_brief_is_refused(consumer: Path, tmp_path: Path) -> None:
    other = tmp_path / "OTHER.brief.md"
    other.write_text(BRIEF_TEXT.replace("LANE-X", "LANE-Y"), encoding="utf-8")
    _publish_grants(consumer, _grants(_cf_entry(other)))
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1
    assert "matches no Brief-Kind: auditor brief committed at HEAD" in checked.stdout


def test_a_brief_edited_after_registration_is_refused(consumer: Path, tmp_path: Path) -> None:
    _publish_grants(consumer, _grants(_cf_entry(consumer / BRIEF_REL)))
    (consumer / BRIEF_REL).write_text(BRIEF_TEXT + "\nWiden the scope.\n", encoding="utf-8")
    _git(consumer, "commit", "-q", "-am", "docs: widen the brief after registration")
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1
    assert "matches no Brief-Kind: auditor brief committed at HEAD" in checked.stdout


def test_a_brief_of_another_campaign_does_not_count(consumer: Path, tmp_path: Path) -> None:
    elsewhere = consumer / "docs" / "campaigns" / "other-campaign" / "lanes" / "Z.brief.md"
    elsewhere.parent.mkdir(parents=True)
    elsewhere.write_text(BRIEF_TEXT.replace("LANE-X", "LANE-Z"), encoding="utf-8")
    _publish_grants(consumer, _grants(_cf_entry(elsewhere)))
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1


def test_a_brief_that_is_not_an_auditor_brief_gets_no_entry(tmp_path: Path) -> None:
    builder = tmp_path / "BUILDER.md"
    builder.write_text("# Lane\nBrief-Kind: builder\n\n## SPEC\n- x\n", encoding="utf-8")
    done = _validator(
        "--auditor-entry",
        "--session",
        CF_AUDITOR,
        "--cto-session",
        CF_CTO,
        "--author",
        AUDITOR_AUTHOR,
        "--brief",
        str(builder),
        cwd=tmp_path,
    )
    assert done.returncode == 2
    assert "Brief-Kind: auditor" in json.loads(done.stdout)["error"]


# M-FR01-035 (3): only a committed Brief-Kind: auditor blob counts.


def test_a_digest_matching_a_non_auditor_file_in_the_campaign_is_refused(
    consumer: Path, tmp_path: Path
) -> None:
    """A lane spec committed in the campaign is not a commissioned auditor brief."""
    spec = consumer / f"docs/campaigns/{CAMPAIGN}/lanes/LANE-X.md"
    spec.write_text("# Lane LANE-X spec\n\n## SPEC\n- the lane does X\n", encoding="utf-8")
    _git(consumer, "add", str(spec.relative_to(consumer)))
    _git(consumer, "commit", "-q", "-m", "docs: lane spec")
    entry = dict(_cf_entry(consumer / BRIEF_REL))
    entry["brief_sha256"] = hashlib.sha256(spec.read_bytes()).hexdigest()
    _publish_grants(consumer, _grants(entry))
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1
    assert "matches no Brief-Kind: auditor brief committed at HEAD" in checked.stdout


def test_a_brief_only_in_the_working_tree_is_refused(consumer: Path, tmp_path: Path) -> None:
    """The working tree is not evidence: the brief must be the committed blob."""
    loose = consumer / f"docs/campaigns/{CAMPAIGN}/lanes/LANE-W.brief.md"
    loose.write_text(BRIEF_TEXT.replace("LANE-X", "LANE-W"), encoding="utf-8")
    _publish_grants(consumer, _grants(_cf_entry(loose)))
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1
    assert "matches no Brief-Kind: auditor brief committed at HEAD" in checked.stdout


def test_a_root_that_is_not_a_git_checkout_cannot_verify_briefs(tmp_path: Path) -> None:
    root = tmp_path / "not-a-repo"
    (root / BRIEF_REL).parent.mkdir(parents=True)
    (root / BRIEF_REL).write_text(BRIEF_TEXT, encoding="utf-8")
    (root / GRANTS_REL).write_text(_grants(_cf_entry(root / BRIEF_REL)), encoding="utf-8")
    checked = _validator("--root", str(root), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1
    assert "cannot read the auditor briefs committed at HEAD" in checked.stdout


# --- unauthorized or malformed grants stay refused --------------------------------------------


def test_an_unregistered_auditor_is_refused(consumer: Path, builder_of) -> None:
    _publish_grants(consumer, _grants(_cf_entry(consumer / BRIEF_REL)))
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer, session="session_01SomeoneElse")
    assert not _git_am(consumer, patch).allow


def test_a_forged_author_is_refused(consumer: Path, builder_of) -> None:
    _publish_grants(consumer, _grants(_cf_entry(consumer / BRIEF_REL)))
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer, author="Builder <builder@example.invalid>")
    assert not _git_am(consumer, patch).allow


def test_another_ctos_registry_grants_this_builder_nothing(consumer: Path, builder_of) -> None:
    _publish_grants(consumer, _grants(_cf_entry(consumer / BRIEF_REL)))
    _lane(consumer)
    builder_of("session_01AnotherCto")
    patch = _auditor_patch(consumer)
    assert not _git_am(consumer, patch).allow


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        json.dumps({"schema": "l9.cto-grants/v1", "campaign": "wrong-dir", "grants": []}),
        json.dumps(
            {
                "schema": "l9.cto-grants/v1",
                "campaign": CAMPAIGN,
                "grants": [],
                "auditors": [
                    {"session": CF_AUDITOR, "cto_session": CF_CTO, "author": AUDITOR_AUTHOR}
                ],
            }
        ),
        json.dumps(
            {
                "schema": "l9.cto-grants/v1",
                "campaign": CAMPAIGN,
                "grants": [],
                "auditors": [
                    {
                        "session": CF_AUDITOR,
                        "cto_session": CF_CTO,
                        "author": AUDITOR_AUTHOR,
                        "brief_sha256": "Z" * 64,
                    }
                ],
            }
        ),
        json.dumps(
            {
                "schema": "l9.cto-grants/v1",
                "campaign": CAMPAIGN,
                "grants": [],
                "auditors": [
                    {
                        "session": CF_CTO,
                        "cto_session": CF_CTO,
                        "author": AUDITOR_AUTHOR,
                        "brief_sha256": "a" * 64,
                    }
                ],
            }
        ),
    ],
    ids=["not-json", "campaign-mismatch", "entry-without-digest", "bad-hex", "self-grant"],
)
def test_a_malformed_grant_file_fails_validation_and_grants_nothing(
    consumer: Path, builder_of, tmp_path: Path, text: str
) -> None:
    _publish_grants(consumer, text)
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 1
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer)
    assert not _git_am(consumer, patch).allow


def test_a_grant_only_on_the_lane_branch_grants_nothing(consumer: Path, builder_of) -> None:
    """The gate reads origin/main: a registry the builder wrote on its lane does not count."""
    _git(consumer, "update-ref", "refs/remotes/origin/main", "HEAD")
    _lane(consumer)
    (consumer / GRANTS_REL).write_text(_grants(_cf_entry(consumer / BRIEF_REL)), encoding="utf-8")
    _git(consumer, "add", GRANTS_REL)
    _git(consumer, "commit", "-q", "-m", "docs: register on the lane")
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer)
    assert not _git_am(consumer, patch).allow


def test_a_grant_naming_another_cto_is_refused(consumer: Path, builder_of, tmp_path: Path) -> None:
    """Unauthorized: the entry registers the auditor under a CTO that is not this builder's."""
    entry = _cf_entry(consumer / BRIEF_REL, cto="session_01NotThisBuildersCto")
    _publish_grants(consumer, _grants(entry))
    checked = _validator("--root", str(consumer), "--verify-briefs", cwd=tmp_path)
    assert checked.returncode == 0, checked.stdout  # well-formed, so validation alone passes
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer)
    assert not _git_am(consumer, patch).allow


def test_an_auditor_that_is_not_the_ctos_child_is_refused(consumer: Path, builder_of) -> None:
    """Unauthorized: a session the CTO never registered (not its auditor child) contributes."""
    _publish_grants(consumer, _grants(_cf_entry(consumer / BRIEF_REL)))
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer, session="session_01NotTheCtosChild")
    decision = _git_am(consumer, patch)
    assert not decision.allow
    assert "session_01NotTheCtosChild" in decision.reason


def test_an_auditor_that_registers_itself_counts_for_nothing(consumer: Path, builder_of) -> None:
    """Self-grant: the entry is added by the auditor's own commit, so it grants nothing."""
    (consumer / GRANTS_REL).write_text(_grants(_cf_entry(consumer / BRIEF_REL)), encoding="utf-8")
    _git(consumer, "add", GRANTS_REL)
    _git(
        consumer,
        "commit",
        "-q",
        "-m",
        f"docs: register myself\n\n{session_role.AUDITOR_TRAILER}\n"
        f"Claude-Session: https://claude.ai/code/{CF_AUDITOR}",
    )
    _git(consumer, "update-ref", "refs/remotes/origin/main", "HEAD")
    _lane(consumer)
    builder_of(CF_CTO)
    patch = _auditor_patch(consumer)
    assert not _git_am(consumer, patch).allow

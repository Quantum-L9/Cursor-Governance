"""An auditor's evidence bundle reaches a GitHub commit byte-identical, carried by someone else.

The bundles are the skill's own (``swarm_audit.run`` then ``conclude``) over a real git history,
and the last step is the real ``audit_verdict.verify``, which this route changes nothing in.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import audit_evidence as ev  # noqa: E402
import audit_patch  # noqa: E402
import audit_verdict as av  # noqa: E402
import campaign_pack  # noqa: E402

REPO, PR = "Quantum-L9/Cursor-Governance", 4242
LANE_PR = f"{REPO}#{PR}"
AUDITOR, BUILDER, CARRIER = "session_auditor", "session_builder", "session_carrier"
EVENTS = ["41e07886-bde7-4006-93d1-377ff130daa6", "51e07886-bde7-4006-93d1-377ff130daa6"]
GUIDE = "docs/guide.md"
LAW = "AGENTS.md"
OLD = "".join(f"line {i} of the guide says what a reader does next\n" for i in range(40))
NEW = OLD.replace("line 7 ", "line seven ")
PATCH = "@@ -5,7 +5,7 @@\n-line 7 of the guide says what a reader does next\n+line seven of it\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _commit(repo: Path, files: dict[str, str], message: str = "change") -> str:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
        _git(repo, "add", "--", rel)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


class Audit:
    """One audited change, its judged bundle, and a carrier's own checkout."""

    def __init__(self, tmp: Path) -> None:
        self.repo = tmp / "carrier"
        self.repo.mkdir()
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "config", "user.email", "c@example.invalid")
        _git(self.repo, "config", "user.name", "Carrier")
        law = "# Law\n\n- A guide MUST say what a reader does next, in docs/guide.md.\n" * 20
        self.base = _commit(self.repo, {GUIDE: OLD, LAW: law})
        self.head = _commit(self.repo, {GUIDE: NEW})
        self.transcript = tmp / "carrier.jsonl"
        self.transcript.touch()
        self.reads = 0
        self.bundle = self._bundle(tmp)

    def fetch(self, kind: str, first: str, second: str) -> bytes | None:
        if kind == "patch":
            return PATCH.encode() if first == GUIDE else None
        return ev.Origin(self.repo, REPO, self.base, self.head)(kind, first, second)

    def _bundle(self, tmp: Path) -> Path:
        skill = ev._skill()
        snapshot = tmp / "snapshot.json"
        snapshot.write_text(
            json.dumps(
                {
                    "repository": REPO,
                    "pr_number": PR,
                    "base_sha": self.base,
                    "head_sha": self.head,
                    "intent": {"source_kind": "PR_BODY", "original_pr_prompt_available": False},
                    "files": [
                        {
                            "path": GUIDE,
                            "previous_path": None,
                            "status": "modified",
                            "additions": 1,
                            "deletions": 1,
                            "patch": PATCH,
                            "base_content": OLD,
                            "head_content": NEW,
                        }
                    ],
                    "ci_failures": [],
                    "review_threads": [],
                },
                indent=1,
            )
        )
        doc = skill.run(
            argparse.Namespace(
                out=tmp / "run",
                snapshot=snapshot,
                frozen_set=None,
                combined_proof=None,
                composition_evidence=[],
                base_tree=None,
                head_tree=self.repo,
                law_file=[LAW],
                authority_root=None,
                max_mutations=0,
                test_command=None,
                timeout=60,
                allow_shell=False,
                admitted_subjects=False,
            )
        )
        judgment = tmp / "judgment.json"
        owed = skill.owed_items(
            doc["probes"],
            doc["composition"],
            doc["mutation_probes"],
            doc["mutation_candidates_unexecuted"],
        )
        judgment.write_text(
            json.dumps(
                {
                    "schema": "l9.pr-audit.swarm-judgment/v1",
                    "repository": REPO,
                    "pr_number": PR,
                    "head_sha": self.head,
                    "dispositions": [
                        {
                            "item": item,
                            "disposition": "PASS",
                            "rationale": "read by the auditor",
                            "evidence": [GUIDE],
                        }
                        for item in owed
                    ],
                }
            )
        )
        out = tmp / "judged"
        final = skill.conclude(argparse.Namespace(bundle=tmp / "run", judgment=judgment, out=out))
        assert final["conclusion"]["outcome"] == "NO_FINDINGS", final["conclusion"]
        self.digest = final["evidence_binding"]["digest"]
        return out

    def export(self) -> list[str]:
        return ev.export(self.bundle, auditor_session=AUDITOR, fetch=self.fetch)

    def host_read(self, stdout: str, *, event: str = EVENTS[0], session: str = AUDITOR) -> None:
        """The carrier's get_event of the auditor's export, as the host records it."""
        block = {"type": "tool_result", "is_error": False, "tool_use_id": "a", "content": stdout}
        user = {
            "uuid": event,
            "internal_anthropic_catchall": {"message": {"content": [block], "role": "user"}},
        }
        self.reads += 1
        use = {
            "type": "tool_use",
            "id": f"u{self.reads}",
            "name": audit_patch.EVENT_TOOL,
            "input": {"session_id": session, "event_uuid": event},
        }
        result = {"type": "tool_result", "tool_use_id": f"u{self.reads}", "content": "preview"}
        text = json.dumps({"ccr": {"data": [{"user": user}]}})
        with self.transcript.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"type": "assistant", "message": {"content": [use]}}) + "\n")
            record = {"type": "user", "message": {"content": [result]}, "toolUseResult": text}
            handle.write(json.dumps(record) + "\n")

    def receive(self, **overrides: Any) -> tuple[Path, str]:
        kwargs: dict[str, Any] = {
            "transcript": self.transcript,
            "auditor_session": AUDITOR,
            "event_uuids": EVENTS[:1],
            "lane_pr": LANE_PR,
            "carrier": CARRIER,
            "fetch": self.fetch,
            "auditors": {AUDITOR: "Claude <noreply@anthropic.com>"},
            "writers": {BUILDER},
        }
        return ev.receive(self.repo, **{**kwargs, **overrides})

    def refused(self, match: str, **overrides: Any) -> None:
        with pytest.raises(ev.TransferRefused, match=match):
            self.receive(**overrides)
        assert not (self.repo / ev.EVIDENCE_DIR).exists(), "a refused transfer writes nothing"


@pytest.fixture
def audit(tmp_path: Path) -> Audit:
    return Audit(tmp_path)


def _files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


# --- the accepted transfer -------------------------------------------------------------------


def test_the_carried_bundle_is_byte_identical_to_the_auditors(audit: Audit) -> None:
    [line] = audit.export()
    audit.host_read(line)
    path, digest = audit.receive()
    assert path == Path("reports/audit-evidence") / f"pr-{PR}" / audit.head
    assert digest == audit.digest
    assert _files(audit.repo / path) == _files(audit.bundle)


def test_the_frame_names_what_github_holds_instead_of_carrying_it(audit: Audit) -> None:
    [line] = audit.export()
    frame = ev.decode(line.split(" ")[2])
    packed = frame["files"]
    assert packed[f"inputs/law/{LAW}"] == {"blob": LAW}
    assert packed[f"ledgers/pr-{PR}-ledger.json"] == {"ledger": True}
    assert packed[ev.SNAPSHOT]["snapshot"]["slots"] == [
        ["patch", GUIDE, ""],
        ["blob", audit.base, GUIDE],
        ["blob", audit.head, GUIDE],
    ]
    assert "line 12 of the guide" not in json.dumps(frame)


def test_a_file_github_does_not_hold_is_carried_whole(audit: Audit) -> None:
    lines = ev.export(audit.bundle, auditor_session=AUDITOR, fetch=lambda *_: None)
    audit.host_read(lines[0])
    path, _ = audit.receive(fetch=lambda *_: None)
    assert _files(audit.repo / path) == _files(audit.bundle)


def test_a_long_frame_travels_in_parts(audit: Audit, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ev, "MAX_LINE", len(audit.export()[0]) * 2 // 3)
    first, second = audit.export()
    audit.host_read(first, event=EVENTS[0])
    audit.host_read(second, event=EVENTS[1])
    audit.refused("0 L9-AUDIT-EVIDENCE/1 1/2 frames", event_uuids=EVENTS[::-1])
    path, _ = audit.receive(event_uuids=EVENTS)
    assert _files(audit.repo / path) == _files(audit.bundle)


def test_a_frame_that_needs_too_many_parts_is_refused(
    audit: Audit, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ev, "MAX_LINE", 50)
    with pytest.raises(ev.TransferRefused, match="at most 6 are read"):
        audit.export()


# --- the unchanged verdict check, on the committed bytes -------------------------------------


class _Committed:
    """The verdict's reader over the carrier's repository."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        done = subprocess.run(
            ["git", "-C", str(self.repo), "show", f"{sha}:{path}"], capture_output=True, check=False
        )
        return done.stdout if done.returncode == 0 else None


class _Client:
    def __init__(self, head: str, body: str) -> None:
        self.head, self.body = head, body

    def pull_head(self, repo: str, pr: int) -> str:
        return self.head

    def issue_comments(self, repo: str, pr: int) -> list[dict[str, Any]]:
        url = f"https://api.github.com/repos/{REPO}/issues/{PR}"
        at = "2030-01-01T00:00:00Z"
        return [{"id": 1, "created_at": at, "updated_at": at, "issue_url": url, "body": self.body}]


def _verdict(audit: Audit, path: Path, commit: str) -> Any:
    body = (
        f"AUDIT PASS {LANE_PR}@{audit.head}\n\nAuditor: {AUDITOR}\n"
        f"Required CI at {audit.head}: 1/1 success\n"
        f"Lane spec: {REPO}:docs/lane.md@{'f' * 40}\n"
        f"Audit evidence: {REPO}:{path.as_posix()}/{ev.DOC}@{commit} sha256:{audit.digest}\n"
    )
    client = _Client(audit.head, body)
    return av.verify(REPO, PR, audit.head, client, evidence_reader=_Committed(audit.repo))


@pytest.fixture
def carried(audit: Audit, monkeypatch: pytest.MonkeyPatch) -> tuple[Audit, Path]:
    monkeypatch.setattr(
        campaign_pack,
        "check",
        lambda repo, path, commit, _: campaign_pack.PackSpec(repo, path, commit),
    )
    audit.host_read(audit.export()[0])
    return audit, audit.receive()[0]


def _commit_evidence(audit: Audit, path: Path) -> str:
    _git(audit.repo, "add", "--", path.as_posix())
    _git(audit.repo, "commit", "-q", "-m", "evidence")
    return _git(audit.repo, "rev-parse", "HEAD")


def test_a_verdict_citing_the_carried_bundle_is_verified(carried: tuple[Audit, Path]) -> None:
    audit, path = carried
    record = _verdict(audit, path, _commit_evidence(audit, path))
    assert isinstance(record, av.VerdictRecord), record
    assert av.evidence_class(record) == "skill-bundle (verified)"


@pytest.mark.parametrize("rel", [ev.DOC, ev.SNAPSHOT, "inputs/judgment.json", f"inputs/law/{LAW}"])
def test_one_byte_changed_by_the_carrier_is_refused(carried: tuple[Audit, Path], rel: str) -> None:
    audit, path = carried
    target = audit.repo / path / rel
    if not target.is_file():  # the judgment's place is the skill's to choose
        [target] = [p for p in (audit.repo / path).rglob("*judgment*.json") if p.is_file()]
    raw = target.read_bytes()
    changed = re.sub(rb"[a-z]", lambda m: b"z" if m.group() != b"z" else b"y", raw, count=1)
    assert len(changed) == len(raw) and changed != raw
    target.write_bytes(changed)
    result = _verdict(audit, path, _commit_evidence(audit, path))
    assert isinstance(result, av.Refusal), result
    assert result.reason == av.AUDIT_EVIDENCE_UNVERIFIED


# --- refused transfers -----------------------------------------------------------------------


def test_a_builder_never_carries_its_own_audit(audit: Audit) -> None:
    audit.host_read(audit.export()[0])
    audit.refused("a builder never carries its own audit", carrier=BUILDER)
    audit.refused("a builder never carries its own audit", carrier=AUDITOR)


def test_a_carrier_that_cannot_be_told_from_a_builder_is_refused(audit: Audit) -> None:
    audit.host_read(audit.export()[0])
    audit.refused("own id is unknown", carrier="")


def test_unreadable_commits_are_not_an_absent_builder(
    audit: Audit, monkeypatch: pytest.MonkeyPatch
) -> None:
    audit.host_read(audit.export()[0])
    monkeypatch.setattr(ev, "lane_writers", lambda *_: None)
    audit.refused("commits could not be read", writers=None)


def test_an_unregistered_auditor_is_refused(audit: Audit) -> None:
    audit.host_read(audit.export()[0])
    audit.refused("not an auditor registered", auditors={})


def _reframed(audit: Audit, change: Any) -> str:
    frame = ev.decode(audit.export()[0].split(" ")[2])
    change(frame)
    return ev.encode(frame)[0]


@pytest.mark.parametrize(
    ("change", "match"),
    [
        (lambda f: f.update(digest="0" * 64), "digest is not the one"),
        (lambda f: f.update(auditor_session="session_other"), "names another auditor"),
        (lambda f: f.update(pr=7), "is for Quantum-L9/Cursor-Governance#7"),
        (lambda f: f["files"].pop(f"inputs/law/{LAW}"), "not the ones it binds"),
        (lambda f: f["files"].update({"../x": {"text": "x"}}), "unusable file"),
        (lambda f: f["files"].update(extra={"text": "x"}), "not the ones it binds"),
        (lambda f: f["files"].update({f"inputs/law/{LAW}": {"text": "x"}}), "not the bytes"),
        (lambda f: f["files"].update({f"inputs/law/{LAW}": {"blob": "absent"}}), "does not hold"),
        (lambda f: f["files"].update({f"inputs/law/{LAW}": {"url": "x"}}), "unknown way"),
    ],
)
def test_a_rewritten_frame_is_refused(audit: Audit, change: Any, match: str) -> None:
    audit.host_read(_reframed(audit, change))
    audit.refused(match)


@pytest.mark.parametrize(
    "ref",
    [
        ["blob", "HEAD", GUIDE],
        ["blob", "--batch", GUIDE],
        ["blob", "a" * 40, "../secret"],
        ["blob", "a" * 40, "/etc/passwd"],
        ["patch", "../secret", ""],
        ["tree", "a" * 40, GUIDE],
    ],
)
def test_a_reference_is_checked_before_git_sees_it(audit: Audit, ref: list[str]) -> None:
    def change(frame: dict[str, Any]) -> None:
        frame["files"][ev.SNAPSHOT]["snapshot"]["slots"][0] = ref

    def fetch(kind: str, first: str, second: str) -> bytes | None:
        assert [kind, first, second] != ref, "an unchecked reference reached the fetch"
        return audit.fetch(kind, first, second)

    audit.host_read(_reframed(audit, change))
    audit.refused("unusable reference", fetch=fetch)


def test_a_judgment_rewritten_with_its_digests_still_fails_the_verdict(audit: Audit) -> None:
    """Whoever recomputes every digest gets another digest than the auditor stated."""
    [target] = [p for p in audit.bundle.rglob("*judgment*.json") if p.is_file()]
    document = json.loads((audit.bundle / ev.DOC).read_text())
    target.write_text(target.read_text().replace("read by the auditor", "read by nobody else"))
    skill = ev._skill()
    judgment = json.loads(target.read_text())
    document["inputs"]["judgment"]["sha256"] = skill.sha256_file(target)
    rebound = skill._finish(audit.bundle, document, judgment)
    assert rebound["evidence_binding"]["digest"] != audit.digest


def test_no_read_is_refused_and_a_patch_frame_is_not_evidence(audit: Audit) -> None:
    audit.refused("records 0 reads")
    audit.host_read(f"{audit_patch.FRAME_TAG} AAAA")
    audit.refused("carries 0 L9-AUDIT-EVIDENCE/1 1/1 frames")


def test_an_existing_directory_is_never_overwritten(audit: Audit) -> None:
    audit.host_read(audit.export()[0])
    audit.receive()
    with pytest.raises(ev.TransferRefused, match="already exists"):
        audit.receive()


def test_export_refuses_a_bundle_that_does_not_verify(audit: Audit) -> None:
    (audit.bundle / "inputs" / "stray.json").write_text("{}")
    with pytest.raises(ev.TransferRefused, match="not the ones it binds"):
        audit.export()


def test_the_cli_refuses_with_a_reason(
    audit: Audit, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLAUDE_CODE_REMOTE_SESSION_ID", "cse_carrier")
    monkeypatch.setattr(ev, "registered", lambda *_: {})
    argv = ["receive", "--repo-dir", str(audit.repo), "--auditor-session", AUDITOR]
    argv += ["--event-uuid", EVENTS[0], "--lane-pr", LANE_PR, "--transcript", str(audit.transcript)]
    assert ev.main(argv) == 4
    assert json.loads(capsys.readouterr().err)["admitted"] is False

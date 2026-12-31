#!/usr/bin/env python3
"""Auditor-to-builder test-patch transfer over the host's cross-session event read (AUD-XFER).

Spec: docs/campaigns/cg-drain-12-16/lanes/AUD-XFER.md. Procedure:
docs/campaigns/cg-drain-12-16/AUDITOR_PATCH_TRANSFER.md.

Before this helper the auditor printed ``git format-patch`` output in its transcript and a
model copied it, rebuilt it and re-sent it. Now nothing is retyped:

* ``export`` (the auditor): frames ``git format-patch -1 --stdout <commit>`` as ONE line,
  ``L9-AUDIT-PATCH/1 <base64 of a JSON binding>``, printed by its own Bash tool. The binding
  names the campaign, finding, repository, PR, audited head, the auditor session the commit's
  trailer names, the source commit, and the sha256 of the original patch bytes, which travel
  base64-encoded so whitespace trimming cannot alter them.
* the builder reads that tool result itself with the host's
  ``mcp__claude-code-remote__get_event`` (registered auditor session id + event uuid). The
  host records the call and its result in the builder's own transcript.
* ``receive`` (the builder): finds that call in its OWN host transcript, takes the source
  session from the recorded tool input (never from the payload), and refuses unless that
  session is an auditor this builder's CTO registered in a committed ``cto-grants.json`` at the
  remote's verified main (``coding_agent_binding_gate.registered_auditors``); the event is one
  tool result of that session holding exactly one frame; the digest matches; the binding names
  this lane's repository and PR; the builder's HEAD and the PR's live head are the audited
  head; the mail is the source commit, carries the auditor trailer, the registered author and
  test paths only (``verify_auditor_commit``); and the event and patch were not received
  before nor the change already applied. It writes the original bytes to
  ``.l9/audit-patch/<finding>-<sha12>.mbox`` with a receipt, and prints the ``git am`` line.

The builder then runs that ``git am`` through its Bash tool, where the PreToolUse
``auditor_patch_route_decision`` judges it as before: this helper adds transport and refusal,
never a second enforcement path, and changes no gate rule.

What it does not claim: the host transcript is the same evidence ``session_role`` already
reads; it is not host attestation, which stays unavailable (#1623, CA-Q7).
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import session_role  # noqa: E402

FRAME_TAG = "L9-AUDIT-PATCH/1"
SCHEMA = "l9.audit-patch/v1"
RECEIPT_SCHEMA = "l9.audit-patch-receipt/v1"
EVENT_TOOL = "mcp__claude-code-remote__get_event"
STATE_DIR = Path(".l9") / "audit-patch"
LEDGER = "ledger.json"

_SHA = re.compile(r"[0-9a-f]{40}")
_LANE_PR = re.compile(r"(?P<repo>[\w.-]+/[\w.-]+)#(?P<pr>\d+)")
_FINDING = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_MAIL_FROM = re.compile(r"\AFrom (?P<sha>[0-9a-f]{40}) ")
_BINDING_KEYS = frozenset(
    {
        "schema",
        "campaign",
        "finding_id",
        "repo",
        "pr",
        "audited_head",
        "auditor_session",
        "source_commit",
        "patch_sha256",
        "patch_b64",
    }
)


class TransferRefused(Exception):
    """The transfer is refused; the message says why."""


@dataclass(frozen=True)
class Received:
    mbox: Path
    receipt: Path
    binding: dict[str, Any]


# --- git -----------------------------------------------------------------------------------


def _git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=stdin,
        capture_output=True,
        timeout=30,
        check=False,
    )
    if done.returncode != 0:
        raise TransferRefused(f"git {args[0]} failed: {done.stderr.decode(errors='replace')[:200]}")
    return done.stdout


def _rev(repo: Path, rev: str) -> str:
    return _git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()


def _patch_id(repo: Path, patch: bytes) -> str | None:
    out = _git(repo, "patch-id", "--stable", stdin=patch).decode().split()
    return out[0] if out else None


# --- the binding ---------------------------------------------------------------------------


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode_frame(binding: dict[str, Any]) -> str:
    raw = json.dumps(binding, sort_keys=True, separators=(",", ":")).encode()
    return f"{FRAME_TAG} {base64.b64encode(raw).decode()}"


def decode_frame(b64: str) -> dict[str, Any]:
    try:
        binding = json.loads(base64.b64decode(b64, validate=True))
    except (binascii.Error, ValueError) as exc:
        raise TransferRefused(f"the frame is not base64 JSON ({exc})") from exc
    if not isinstance(binding, dict) or set(binding) != _BINDING_KEYS:
        raise TransferRefused("the frame is not an l9.audit-patch/v1 binding")
    if binding["schema"] != SCHEMA:
        raise TransferRefused(f"the frame schema is not {SCHEMA}")
    for key in ("audited_head", "source_commit"):
        if not isinstance(binding[key], str) or not _SHA.fullmatch(binding[key]):
            raise TransferRefused(f"the frame's {key} is not a full commit sha")
    if not isinstance(binding["pr"], int) or isinstance(binding["pr"], bool):
        raise TransferRefused("the frame's pr is not a number")
    for key in ("campaign", "finding_id", "repo", "auditor_session", "patch_sha256", "patch_b64"):
        if not isinstance(binding[key], str) or not binding[key]:
            raise TransferRefused(f"the frame's {key} is empty")
    if not _FINDING.fullmatch(binding["finding_id"]):
        raise TransferRefused("the frame's finding_id is not a plain identifier")
    return binding


def patch_bytes(binding: dict[str, Any]) -> bytes:
    """The original patch bytes, refused unless their sha256 is the bound one."""
    try:
        patch = base64.b64decode(binding["patch_b64"], validate=True)
    except binascii.Error as exc:
        raise TransferRefused(f"the patch is not base64 ({exc})") from exc
    if _digest(patch) != binding["patch_sha256"]:
        raise TransferRefused("the patch bytes do not match the bound sha256 (tampered)")
    return patch


def _session_of(message: str) -> str | None:
    import coding_agent_binding_gate as binding  # noqa: PLC0415 - heavy; the one trailer reader

    values = binding._trailer_values(message, binding._SESSION_TRAILER, session_role)
    sessions = [value.rstrip("/").rsplit("/", 1)[-1] for value in values]
    return sessions[0] if len(sessions) == 1 else None


def _one_mail(patch: bytes) -> Any:
    import coding_agent_binding_gate as binding  # noqa: PLC0415

    try:
        text = patch.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise TransferRefused("the patch is not UTF-8") from exc
    mails = binding._mails(text)
    if len(mails) != 1:
        raise TransferRefused(f"the patch holds {len(mails)} commits, not exactly one")
    return mails[0]


# --- export (the auditor) ------------------------------------------------------------------


def export(
    repo: Path, *, campaign: str, finding_id: str, lane_pr: str, audited_head: str, commit: str
) -> str:
    """The one-line frame for ``commit``, the auditor's commit on top of ``audited_head``."""
    lane = _LANE_PR.fullmatch(lane_pr)
    if lane is None:
        raise TransferRefused(f"{lane_pr!r} is not <owner>/<name>#<n>")
    if not _FINDING.fullmatch(finding_id):
        raise TransferRefused("finding_id is not a plain identifier")
    source = _rev(repo, commit)
    head = _rev(repo, audited_head)
    parents = _git(repo, "rev-list", "--parents", "-n1", source).decode().split()[1:]
    if parents != [head]:
        raise TransferRefused("the commit is not a single-parent child of the audited head")
    patch = _git(repo, "format-patch", "-1", "--stdout", source)
    mail = _one_mail(patch)
    if not session_role._carries_auditor_trailer(mail.message):
        raise TransferRefused(f"the commit does not carry {session_role.AUDITOR_TRAILER!r}")
    outside = [path for path in mail.paths if not session_role.is_test_path(path)]
    if outside or not mail.paths:
        raise TransferRefused(f"the commit changes {outside[:1] or 'nothing'}, not tests only")
    session = _session_of(mail.message)
    if session is None:
        raise TransferRefused("the commit does not name exactly one Claude-Session")
    return encode_frame(
        {
            "schema": SCHEMA,
            "campaign": campaign,
            "finding_id": finding_id,
            "repo": lane.group("repo"),
            "pr": int(lane.group("pr")),
            "audited_head": head,
            "auditor_session": session,
            "source_commit": source,
            "patch_sha256": _digest(patch),
            "patch_b64": base64.b64encode(patch).decode(),
        }
    )


# --- receive (the builder) -----------------------------------------------------------------


def _result_text(record: dict[str, Any], block: dict[str, Any]) -> Any:
    """The full tool result: the host keeps it in ``toolUseResult`` and shows the model only a
    preview in ``message.content`` once it is large (``<persisted-output>``)."""
    full = record.get("toolUseResult")
    if isinstance(full, (str, list)):
        return full
    return block.get("content")


def recorded_reads(transcript: Path, session: str, event_uuid: str) -> list[Any]:
    """Every non-error result the host transcript records for a ``get_event`` whose recorded
    input names ``session`` and ``event_uuid``. Assistant text is never a tool result."""
    uses: set[str] = set()
    found: dict[str, Any] = {}
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        message = record.get("message") if isinstance(record, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if record.get("type") == "assistant" and block.get("type") == "tool_use":
                tool_input = block.get("input")
                if (
                    block.get("name") == EVENT_TOOL
                    and isinstance(tool_input, dict)
                    and tool_input.get("session_id") == session
                    and tool_input.get("event_uuid") == event_uuid
                    and isinstance(block.get("id"), str)
                ):
                    uses.add(block["id"])
            elif (
                record.get("type") == "user"
                and block.get("type") == "tool_result"
                and not block.get("is_error")
                and block.get("tool_use_id") in uses
            ):
                found[block["tool_use_id"]] = _result_text(record, block)
    return list(found.values())


def frame_from_event(response: Any, event_uuid: str, *, tag: str = FRAME_TAG) -> str:
    """The base64 of the one frame a get_event result carries inside one of the session's
    own tool results. A typed or relayed message, several frames, or several events refuse."""
    document = session_role._as_json(response)
    ccr = document.get("ccr") if isinstance(document, dict) else None
    ccr = ccr if isinstance(ccr, dict) else document
    data = ccr.get("data") if isinstance(ccr, dict) else None
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise TransferRefused("the event read is not one server event")
    user = data[0].get("user")
    catchall = user.get("internal_anthropic_catchall") if isinstance(user, dict) else None
    if not isinstance(catchall, dict) or user.get("uuid") != event_uuid:
        raise TransferRefused("the event read is not the named event")
    if catchall.get("inbound_origin"):
        raise TransferRefused("the event arrived from outside the session, not its own tool")
    message = catchall.get("message")
    blocks = message.get("content") if isinstance(message, dict) else None
    if not isinstance(blocks, list):
        raise TransferRefused("the event is not a tool result of the auditor session")
    frames: list[str] = []
    for block in blocks:
        if not isinstance(block, dict) or block.get("type") != "tool_result":
            raise TransferRefused("the event is not a tool result of the auditor session")
        if block.get("is_error"):
            raise TransferRefused("the event is an errored tool result")
        text = block.get("content")
        if isinstance(text, list):
            parts = [b.get("text") for b in text if isinstance(b, dict) and b.get("type") == "text"]
            text = "\n".join(p for p in parts if isinstance(p, str))
        if isinstance(text, str):
            frames.extend(_frames(tag, text))
    if len(frames) != 1:
        raise TransferRefused(f"the event carries {len(frames)} {tag} frames, not one")
    return frames[0]


def _frames(tag: str, text: str) -> list[str]:
    """The base64 of every ``tag`` frame that stands on a line of its own."""
    return re.findall(rf"(?m)^{re.escape(tag)} ([A-Za-z0-9+/=]+)\s*$", text)


def live_pr_head(repo: str, pr: int) -> str | None:
    """The PR's head sha as GitHub publishes it (REST), or None."""
    done = subprocess.run(
        ["gh", "api", "--method", "GET", f"repos/{repo}/pulls/{pr}", "--jq", ".head.sha"],
        capture_output=True,
        timeout=30,
        check=False,
    )
    sha = done.stdout.decode().strip()
    return sha if done.returncode == 0 and _SHA.fullmatch(sha) else None


def registered(repo: Path) -> dict[str, str]:
    """{auditor session: author} this builder's CTO registered, read at verified main."""
    import coding_agent_binding_gate as binding  # noqa: PLC0415

    cto = binding._lane_cto_session(session_role)
    return binding.registered_auditors(repo, cto, session_role) if cto else {}


def _ledger(repo: Path) -> tuple[Path, dict[str, Any]]:
    path = repo / STATE_DIR / LEDGER
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        document = {}
    if not isinstance(document, dict) or not isinstance(document.get("received"), list):
        document = {"schema": "l9.audit-patch-ledger/v1", "received": []}
    return path, document


def _already_applied(repo: Path, patch: bytes, source: str, paths: tuple[str, ...]) -> bool:
    if (
        subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", source, "HEAD"],
            capture_output=True,
            timeout=30,
            check=False,
        ).returncode
        == 0
    ):
        return True
    wanted = _patch_id(repo, patch)
    if wanted is None:
        return False
    for sha in _git(repo, "log", "--format=%H", "HEAD", "--", *paths).decode().split():
        if _patch_id(repo, _git(repo, "show", "--format=", sha)) == wanted:
            return True
    return False


def receive(
    repo: Path,
    *,
    transcript: Path,
    auditor_session: str,
    event_uuid: str,
    lane_pr: str,
    auditors: dict[str, str] | None = None,
    pr_head: str | None = None,
) -> Received:
    """Verify the read the builder's host recorded and stage the original bytes for ``git am``.

    ``auditors`` and ``pr_head`` default to the live registry at verified main and the PR's
    live head; tests pass them explicitly."""
    lane = _LANE_PR.fullmatch(lane_pr)
    if lane is None:
        raise TransferRefused(f"{lane_pr!r} is not <owner>/<name>#<n>")
    registry = registered(repo) if auditors is None else auditors
    if auditor_session not in registry:
        why = getattr(registry, "refused", {}).get(auditor_session)
        raise TransferRefused(
            f"{auditor_session} is not an auditor this lane's CTO registered in a committed "
            "cto-grants.json at verified main" + (f": {why}" if why else "")
        )
    reads = recorded_reads(transcript, auditor_session, event_uuid)
    if len(reads) != 1:
        raise TransferRefused(
            f"the host transcript records {len(reads)} get_event reads of "
            f"{auditor_session}/{event_uuid}, not exactly one"
        )
    binding = decode_frame(frame_from_event(reads[0], event_uuid))
    patch = patch_bytes(binding)
    if binding["auditor_session"] != auditor_session:
        raise TransferRefused("the frame names another auditor than the session it was read from")
    if binding["repo"].lower() != lane.group("repo").lower() or binding["pr"] != int(
        lane.group("pr")
    ):
        raise TransferRefused(
            f"the frame is bound to {binding['repo']}#{binding['pr']}, not {lane_pr}"
        )
    head = _rev(repo, "HEAD")
    if head != binding["audited_head"]:
        raise TransferRefused(
            f"stale head: the frame audited {binding['audited_head'][:12]}, HEAD is {head[:12]}"
        )
    live = live_pr_head(binding["repo"], binding["pr"]) if pr_head is None else pr_head
    if live != binding["audited_head"]:
        raise TransferRefused(
            f"stale head: the PR's live head is {str(live)[:12]}, not the audited head"
        )
    from_line = _MAIL_FROM.match(patch.decode("utf-8", errors="replace"))
    if from_line is None or from_line.group("sha") != binding["source_commit"]:
        raise TransferRefused("the patch is not the bound source commit")
    mail = _one_mail(patch)
    import coding_agent_binding_gate as gate  # noqa: PLC0415

    reason = gate.verify_auditor_commit(mail, registry, session_role)
    if reason is not None:
        raise TransferRefused(f"the commit is not the registered auditor's: {reason}")
    if _session_of(mail.message) != auditor_session:
        raise TransferRefused("the commit's Claude-Session is not the session it was read from")
    ledger_path, ledger = _ledger(repo)
    for entry in ledger["received"]:
        if (
            entry.get("source_event") == event_uuid
            or entry.get("patch_sha256") == binding["patch_sha256"]
        ):
            raise TransferRefused("replay: this event or patch was already received")
    if _already_applied(repo, patch, binding["source_commit"], mail.paths):
        raise TransferRefused("duplicate: the change is already applied on HEAD")
    state = repo / STATE_DIR
    state.mkdir(parents=True, exist_ok=True)
    stem = f"{binding['finding_id']}-{binding['patch_sha256'][:12]}"
    mbox = state / f"{stem}.mbox"
    mbox.write_bytes(patch)
    receipt_doc = {
        "schema": RECEIPT_SCHEMA,
        **{k: v for k, v in binding.items() if k not in {"schema", "patch_b64"}},
        "source_event": event_uuid,
        "source_session_from": "host transcript get_event tool input",
        "mbox": str(mbox.relative_to(repo)),
        "mbox_sha256": _digest(mbox.read_bytes()),
        "host_attestation": session_role.HOST_ATTESTATION_UNAVAILABLE,
    }
    receipt = state / f"{stem}.receipt.json"
    receipt.write_text(json.dumps(receipt_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    ledger["received"].append(
        {
            "source_event": event_uuid,
            "patch_sha256": binding["patch_sha256"],
            "finding_id": binding["finding_id"],
        }
    )
    ledger_path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return Received(mbox, receipt, binding)


# --- CLI -----------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export", help="auditor: print the one-line frame for a commit")
    exp.add_argument("--repo-dir", type=Path, default=Path.cwd())
    exp.add_argument("--campaign", required=True)
    exp.add_argument("--finding", required=True)
    exp.add_argument("--lane-pr", required=True, help="<owner>/<name>#<n>")
    exp.add_argument("--audited-head", required=True)
    exp.add_argument("--commit", default="HEAD")
    rec = sub.add_parser("receive", help="builder: verify a recorded get_event read")
    rec.add_argument("--repo-dir", type=Path, default=Path.cwd())
    rec.add_argument("--auditor-session", required=True)
    rec.add_argument("--event-uuid", required=True)
    rec.add_argument("--lane-pr", required=True)
    rec.add_argument("--transcript", type=Path, help="default: this host session's transcript")
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            frame = export(
                args.repo_dir,
                campaign=args.campaign,
                finding_id=args.finding,
                lane_pr=args.lane_pr,
                audited_head=args.audited_head,
                commit=args.commit,
            )
            print(frame)
            return 0
        transcript = args.transcript or session_role.host_transcript(
            session_role.current_session_id()
        )
        if transcript is None:
            raise TransferRefused("this session's host transcript cannot be located")
        got = receive(
            args.repo_dir.resolve(),
            transcript=transcript,
            auditor_session=args.auditor_session,
            event_uuid=args.event_uuid,
            lane_pr=args.lane_pr,
        )
    except TransferRefused as exc:
        print(json.dumps({"admitted": False, "reason": str(exc)}), file=sys.stderr)
        return 4
    print(json.dumps({"admitted": True, "receipt": str(got.receipt)}))
    print(f"git am {got.mbox}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

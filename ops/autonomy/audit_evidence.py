#!/usr/bin/env python3
"""Auditor-to-carrier transfer of a swarm-auditor evidence bundle.

``audit_verdict.py`` accepts a cited bundle only from a GitHub commit, and an auditor may push
nothing. So the auditor's bytes are committed by somebody else, and the auditor states their
digest in its own verdict. Nothing here changes what the verdict check requires.

* ``export`` (the auditor) prints one line, ``L9-AUDIT-EVIDENCE/1 <part>/<parts> <base64>``. A
  bundle is mostly copies of what GitHub already holds, so the frame carries only what is unique:
  file contents and patches of the audited change are named by commit and path, and the change
  ledger is rebuilt from the snapshot. Export rebuilds the bundle from the frame first and refuses
  unless every byte is the original. A frame too long for one tool result is printed in parts, one
  call each.
* the carrier reads those tool results with the host's cross-session event read, as for a test
  patch (``audit_patch``).
* ``receive`` (the carrier) rebuilds the bundle from the recorded read, requires every file's
  sha256 to be the one the bundle binds, re-verifies it with the skill's own
  ``swarm_audit.verify`` and writes it under ``reports/audit-evidence/``. It refuses a carrier
  that wrote any commit of the audited pull request: a builder never carries its own audit.

The carrier commits that directory unchanged on a branch of its own, in a pull request that is
never merged. A changed byte then fails ``audit_verdict`` (sha256, digest or re-derivation).

The host transcript is the same evidence ``session_role`` reads; it is not host attestation
(#1623, CA-Q7).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import lzma
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import audit_patch  # noqa: E402
import session_role  # noqa: E402
from audit_patch import TransferRefused  # noqa: E402

FRAME_TAG = "L9-AUDIT-EVIDENCE/1"
SCHEMA = "l9.audit-evidence/v1"
DOC = "swarm-audit.json"
SNAPSHOT = "inputs/snapshot.json"
EVIDENCE_DIR = Path("reports") / "audit-evidence"
#: The host shows and stores a tool result whole only below 30,000 characters.
MAX_LINE = 28_000
MAX_PARTS = 6
#: A rebuilt bundle larger than this is refused before it is written.
MAX_BUNDLE = 64 * 1024 * 1024

SWARM_AUDIT = _HERE.parents[1] / "skills" / "l9-pr-audit" / "scripts" / "swarm_audit.py"
_FIELDS = {"schema", "repo", "pr", "audited_head", "auditor_session", "digest", "files"}
_SLOT = re.compile(rb"\x00(\d+)\x00")
_TRAILER = re.compile(r"^Claude-Session:\s*\S*?(session_[A-Za-z0-9]+)\s*$", re.M | re.I)

#: ``(kind, first, second)`` -> bytes: ``("blob", rev, path)`` or ``("patch", path, "")``.
Fetch = Callable[[str, str, str], bytes | None]


def _skill() -> Any:
    name = "_l9_audit_evidence_swarm"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, SWARM_AUDIT)
        if spec is None or spec.loader is None:
            raise TransferRefused(f"{SWARM_AUDIT} cannot be loaded")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe(rel: str) -> bool:
    return bool(rel) and not rel.startswith("/") and not {"", ".", ".."} & set(rel.split("/"))


# --- what GitHub already holds ---------------------------------------------------------------


class Origin:
    """The audited change's blobs (local clone) and patches (GitHub compare)."""

    def __init__(self, clone: Path, repo: str, base: str, head: str) -> None:
        self.clone, self.repo, self.base, self.head = clone, repo, base, head
        self._patches: dict[str, str] | None = None

    def __call__(self, kind: str, first: str, second: str) -> bytes | None:
        if kind == "blob":
            done = subprocess.run(
                ["git", "-C", str(self.clone), "cat-file", "blob", f"{first}:{second}"],
                capture_output=True,
                timeout=60,
                check=False,
            )
            return done.stdout if done.returncode == 0 else None
        if self._patches is None:
            self._patches = self._compare()
        patch = self._patches.get(first)
        return None if patch is None else patch.encode()

    def _compare(self) -> dict[str, str]:
        done = subprocess.run(
            [
                "gh",
                "api",
                "--method",
                "GET",
                f"repos/{self.repo}/compare/{self.base}...{self.head}",
            ],
            capture_output=True,
            timeout=60,
            check=False,
        )
        if done.returncode != 0:
            return {}
        files = json.loads(done.stdout).get("files") or []
        return {f["filename"]: f["patch"] for f in files if isinstance(f.get("patch"), str)}


# --- packing ---------------------------------------------------------------------------------


def _literal(data: bytes) -> bytes:
    """``data`` as the JSON string literal a snapshot stores it as."""
    return json.dumps(data.decode("utf-8")).encode()


def _pack_snapshot(raw: bytes, fetch: Fetch) -> dict[str, Any]:
    """``raw`` with every value GitHub holds replaced by a numbered slot."""
    snapshot = json.loads(raw)
    slots: list[list[str]] = []
    body = raw
    for item in snapshot["files"]:
        path, before = item["path"], item.get("previous_path") or item["path"]
        for key, ref in (
            ("patch", ["patch", path, ""]),
            ("base_content", ["blob", snapshot["base_sha"], before]),
            ("head_content", ["blob", snapshot["head_sha"], path]),
        ):
            value = item.get(key)
            if not isinstance(value, str) or len(value) < 64:
                continue
            literal = json.dumps(value).encode()
            if fetch(*ref) == value.encode() and literal in body:
                body = body.replace(literal, b"\x00%d\x00" % len(slots))
                slots.append(ref)
    return {"slots": slots, "text": body.decode("utf-8")}


def _pack(rel: str, raw: bytes, files: dict[str, bytes], head: str, fetch: Fetch) -> Any:
    if rel == SNAPSHOT:
        return {"snapshot": _pack_snapshot(raw, fetch)}
    if rel.startswith("ledgers/") and _ledger(files[SNAPSHOT]) == raw:
        return {"ledger": True}
    if rel.startswith("inputs/law/"):
        source = rel.removeprefix("inputs/law/")
        if fetch("blob", head, source) == raw:
            return {"blob": source}
    try:
        return {"text": raw.decode("utf-8")}
    except UnicodeDecodeError:
        return {"base64": base64.b64encode(raw).decode()}


def _ledger(snapshot: bytes) -> bytes:
    skill = _skill()
    return skill.dump(skill.bcl.build(json.loads(snapshot))).encode()


def _unpack(packed: dict[str, Any], head: str, fetch: Fetch) -> dict[str, bytes]:
    """The bundle's files. Every byte is checked against the bundle's own binding afterwards."""

    def held(*ref: str) -> bytes:
        # The reference comes from the frame, so its shape is checked before git or GitHub sees it.
        kind, first, second = ref
        named = first if kind == "patch" else second
        full = kind == "patch" or audit_patch._SHA.fullmatch(first) is not None
        if kind not in ("blob", "patch") or not full or not _safe(named):
            raise TransferRefused(f"the frame names an unusable reference {str(ref)[:80]}")
        data = fetch(*ref)
        if data is None:
            raise TransferRefused(f"GitHub does not hold {ref[0]} {ref[1]} {ref[2]}".rstrip())
        return data

    out: dict[str, bytes] = {}
    size = 0
    for rel in sorted(packed, key=lambda r: r != SNAPSHOT):  # the ledger needs the snapshot
        entry = packed[rel]
        if not _safe(rel) or not isinstance(entry, dict) or len(entry) != 1:
            raise TransferRefused(f"the frame names an unusable file {rel[:80]!r}")
        [(how, value)] = entry.items()
        if how == "snapshot":
            refs = value["slots"]
            data = _SLOT.sub(
                lambda m, refs=refs: _literal(held(*refs[int(m.group(1))])),
                value["text"].encode("utf-8"),
            )
        elif how == "ledger" and SNAPSHOT in out:
            data = _ledger(out[SNAPSHOT])
        elif how == "blob":
            data = held("blob", head, value)
        elif how == "text":
            data = value.encode("utf-8")
        elif how == "base64":
            data = base64.b64decode(value, validate=True)
        else:
            raise TransferRefused(f"the frame packs {rel[:80]!r} in an unknown way")
        size += len(data)
        if size > MAX_BUNDLE:
            raise TransferRefused("the rebuilt bundle is too large")
        out[rel] = data
    return out


def _check(files: dict[str, bytes], frame: dict[str, Any]) -> None:
    """``files`` is the bundle whose digest the frame states, for the pull request it names."""
    try:
        document = json.loads(files[DOC])
        binding = document["evidence_binding"]
        bound = binding["files"]
        subject = (document["repository"], document["pr_number"], document["head_sha"])
    except (KeyError, TypeError, ValueError) as exc:
        raise TransferRefused(f"{DOC} is absent or unusable ({exc})") from exc
    if binding.get("digest") != frame["digest"]:
        raise TransferRefused("the bundle's digest is not the one the frame states")
    if subject != (frame["repo"], frame["pr"], frame["audited_head"]):
        raise TransferRefused(f"the bundle audits {subject}, not the pull request the frame names")
    if set(bound) != set(files) - {DOC}:
        raise TransferRefused("the bundle's files are not the ones it binds")
    changed = sorted(rel for rel, sha in bound.items() if _sha256(files[rel]) != sha)
    if changed:
        raise TransferRefused(f"{changed[0]} is not the bytes the auditor bound")
    with tempfile.TemporaryDirectory(prefix="l9-audit-evidence-") as scratch:
        write(files, Path(scratch))
        errors = _skill().verify(Path(scratch))
    if errors:
        raise TransferRefused(f"the bundle does not verify: {errors[0]}")


def write(files: dict[str, bytes], root: Path) -> None:
    for rel, data in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


# --- export (the auditor) --------------------------------------------------------------------


def _tag(part: int, parts: int) -> str:
    return f"{FRAME_TAG} {part}/{parts}"


def encode(frame: dict[str, Any]) -> list[str]:
    raw = json.dumps(frame, sort_keys=True, separators=(",", ":")).encode()
    text = base64.b64encode(lzma.compress(raw, preset=9)).decode()
    chunks = [text[i : i + MAX_LINE] for i in range(0, len(text), MAX_LINE)]
    if len(chunks) > MAX_PARTS:
        raise TransferRefused(f"the frame needs {len(chunks)} parts; at most {MAX_PARTS} are read")
    return [f"{_tag(i, len(chunks))} {chunk}" for i, chunk in enumerate(chunks, 1)]


def decode(b64: str) -> dict[str, Any]:
    try:
        reader = lzma.LZMADecompressor(memlimit=256 * 1024 * 1024)
        raw = reader.decompress(base64.b64decode(b64, validate=True), MAX_BUNDLE)
        frame = json.loads(raw)
    except (ValueError, lzma.LZMAError) as exc:
        raise TransferRefused(f"the frame does not decode ({exc})") from exc
    if not isinstance(frame, dict) or set(frame) != _FIELDS or frame["schema"] != SCHEMA:
        raise TransferRefused(f"the frame is not {SCHEMA}")
    if not isinstance(frame["files"], dict):
        raise TransferRefused("the frame carries no files")
    return frame


def export(bundle: Path, *, auditor_session: str, fetch: Fetch) -> list[str]:
    """The frame for ``bundle``, one line per part, proven to rebuild it byte for byte."""
    files = {
        p.relative_to(bundle).as_posix(): p.read_bytes()
        for p in sorted(bundle.rglob("*"))
        if p.is_file()
    }
    try:
        document = json.loads(files[DOC])
        head = document["head_sha"]
        frame = {
            "schema": SCHEMA,
            "repo": document["repository"],
            "pr": document["pr_number"],
            "audited_head": head,
            "auditor_session": auditor_session,
            "digest": document["evidence_binding"]["digest"],
            "files": {rel: _pack(rel, raw, files, head, fetch) for rel, raw in files.items()},
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise TransferRefused(f"{bundle} is not a swarm-auditor bundle ({exc})") from exc
    _check(files, frame)
    if _unpack(frame["files"], head, fetch) != files:
        raise TransferRefused("the frame does not rebuild the bundle byte for byte")
    return encode(frame)


# --- receive (the carrier) -------------------------------------------------------------------


def lane_writers(repo: str, pr: int) -> set[str] | None:
    """The sessions the pull request's commits name, or None when they cannot be read."""
    found: set[str] = set()
    for page in range(1, 4):  # GitHub lists at most 250 commits of a pull request
        done = subprocess.run(
            [
                "gh",
                "api",
                "--method",
                "GET",
                f"repos/{repo}/pulls/{pr}/commits?per_page=100&page={page}",
                "--jq",
                "[.[].commit.message]",
            ],
            capture_output=True,
            timeout=60,
            check=False,
        )
        if done.returncode != 0:
            return None
        messages = json.loads(done.stdout)
        for message in messages:
            found.update(_TRAILER.findall(message))
        if len(messages) < 100:
            return found
    return None


def registered(repo: Path, carrier: str) -> dict[str, str]:
    """The auditors registered by the carrier's CTO, or by the carrier when it is that CTO."""
    import coding_agent_binding_gate as gate  # noqa: PLC0415 - heavy; the one registry reader

    cto = gate._lane_cto_session(session_role) or carrier
    return gate.registered_auditors(repo, cto, session_role) if cto else {}


def receive(
    repo: Path,
    *,
    transcript: Path,
    auditor_session: str,
    event_uuids: list[str],
    lane_pr: str,
    carrier: str,
    fetch: Fetch | None = None,
    auditors: dict[str, str] | None = None,
    writers: set[str] | None = None,
) -> tuple[Path, str]:
    """The written bundle directory (relative to ``repo``) and the digest it carries.

    ``fetch``, ``auditors`` and ``writers`` default to GitHub and the live registry; tests pass
    them explicitly."""
    lane = audit_patch._LANE_PR.fullmatch(lane_pr)
    if lane is None:
        raise TransferRefused(f"{lane_pr!r} is not <owner>/<name>#<n>")
    name, number = lane.group("repo"), int(lane.group("pr"))
    if not carrier:
        raise TransferRefused(
            "this session's own id is unknown, so it cannot be told from a builder"
        )
    registry = registered(repo, carrier) if auditors is None else auditors
    if auditor_session not in registry:
        why = getattr(registry, "refused", {}).get(auditor_session)
        raise TransferRefused(
            f"{auditor_session} is not an auditor registered in a committed cto-grants.json"
            + (f": {why}" if why else "")
        )
    wrote = lane_writers(name, number) if writers is None else writers
    if wrote is None:
        raise TransferRefused("the pull request's commits could not be read")
    if carrier in wrote or carrier == auditor_session:
        raise TransferRefused(
            f"{carrier} wrote commits of {lane_pr}: a builder never carries its own audit"
        )
    chunks: list[str] = []
    for part, event in enumerate(event_uuids, 1):
        reads = audit_patch.recorded_reads(transcript, auditor_session, event)
        if len(reads) != 1:
            raise TransferRefused(
                f"the host transcript records {len(reads)} reads of event {event}, not one"
            )
        tag = _tag(part, len(event_uuids))
        chunks.append(audit_patch.frame_from_event(reads[0], event, tag=tag))
    frame = decode("".join(chunks))
    if frame["auditor_session"] != auditor_session:
        raise TransferRefused("the frame names another auditor than the session it was read from")
    if (frame["repo"], frame["pr"]) != (name, number):
        raise TransferRefused(f"the frame is for {frame['repo']}#{frame['pr']}, not {lane_pr}")
    head = str(frame["audited_head"])
    if not audit_patch._SHA.fullmatch(head):
        raise TransferRefused("the frame's audited_head is not a full commit sha")
    if fetch is None:
        fetch = Origin(repo, name, _base_of(frame), head)
    files = _unpack(frame["files"], head, fetch)
    _check(files, frame)
    relative = EVIDENCE_DIR / f"pr-{number}" / head
    if (repo / relative).exists():
        raise TransferRefused(f"{relative} already exists")
    write(files, repo / relative)
    return relative, frame["digest"]


def _base_of(frame: dict[str, Any]) -> str:
    """The audited base, read from the document the frame carries inline."""
    try:
        document = json.loads(frame["files"][DOC]["text"])
        base = document["base_sha"]
    except (KeyError, TypeError, ValueError) as exc:
        raise TransferRefused(f"the frame's {DOC} is unusable ({exc})") from exc
    if not isinstance(base, str) or not audit_patch._SHA.fullmatch(base):
        raise TransferRefused("the audited base is not a full commit sha")
    return base


# --- CLI -------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export", help="auditor: print the one-line frame for a bundle")
    exp.add_argument("--bundle", type=Path, required=True)
    exp.add_argument("--clone", type=Path, required=True, help="clone holding the audited commits")
    exp.add_argument("--part", type=int, default=1, help="which part to print (default: 1)")
    rec = sub.add_parser("receive", help="carrier: rebuild, verify and write the bundle")
    rec.add_argument("--repo-dir", type=Path, default=Path.cwd())
    rec.add_argument("--auditor-session", required=True)
    rec.add_argument("--event-uuid", required=True, action="append", help="repeat, in part order")
    rec.add_argument("--lane-pr", required=True, help="<owner>/<name>#<n>")
    rec.add_argument("--transcript", type=Path, help="default: this host session's transcript")
    args = parser.parse_args(argv)
    me = session_role.remote_session_id()
    try:
        if args.command == "export":
            if not me:
                raise TransferRefused("this session's own id is unknown")
            document = json.loads((args.bundle / DOC).read_text(encoding="utf-8"))
            origin = Origin(
                args.clone, document["repository"], document["base_sha"], document["head_sha"]
            )
            lines = export(args.bundle, auditor_session=me, fetch=origin)
            if not 1 <= args.part <= len(lines):
                raise TransferRefused(f"there are {len(lines)} parts; {args.part} is not one")
            print(lines[args.part - 1])
            return 0
        transcript = args.transcript or session_role.host_transcript(
            session_role.current_session_id()
        )
        if transcript is None:
            raise TransferRefused("this session's host transcript cannot be located")
        path, digest = receive(
            args.repo_dir.resolve(),
            transcript=transcript,
            auditor_session=args.auditor_session,
            event_uuids=args.event_uuid,
            lane_pr=args.lane_pr,
            carrier=me,
        )
    except (TransferRefused, OSError, KeyError, ValueError) as exc:
        print(json.dumps({"admitted": False, "reason": str(exc)}), file=sys.stderr)
        return 4
    print(json.dumps({"admitted": True, "path": path.as_posix(), "digest": digest}))
    print(
        f"Audit evidence: <owner>/<repo>:{path.as_posix()}/{DOC}@<commit that adds it> "
        f"sha256:{digest}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

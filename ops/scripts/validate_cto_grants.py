#!/usr/bin/env python3
"""Validate every campaign grant file, including its ``auditors`` field (AUD-PATCH-ROUTE).

``docs/campaigns/<campaign>/cto-grants.json`` carries the path grants a master gives its lane
CTOs and, optionally, the ``auditors`` the campaign's CTO launched. The binding gate reads it
only as committed at ``origin/main`` and treats a malformed file as granting nothing, so a bad
edit fails silently there. This validator makes it fail loudly instead.

Each file must pass two checks:

* the JSON schema ``governance/cto-mode/schemas/cto-grants.schema.json``;
* the gate's own shape check, ``coding_agent_binding_gate._valid_grant_document``, which also
  requires ``campaign`` to equal the directory the file lives in.

The validator reads the grant files in the working tree of ``--root`` (default: the current
directory), which may be a checkout of any repository. The schema and the gate are always this
governance checkout's own (CG#1699): another repository carries neither. A file that cannot be
read or parsed is a failure, never a skip, and a root with no grant file is not a pass.

``--auditor-entry`` prints one ``auditors`` entry for a CTO to commit: ``brief_sha256`` is the
sha256 of the auditor brief file's bytes, the ``brief.sha256`` that ``cto_mode.py launch-spec``
prints for that brief. The entry is checked against the schema and the gate before it is
printed; a refusal exits 2 with the reason. The brief must be one ``launch-spec --role auditor``
accepts (``Brief-Kind: auditor``, ``cto_mode.judge_brief``).

``--verify-briefs`` (CG#1699 wave 2) also binds each auditor entry to its commissioned brief:
its ``brief_sha256`` must equal the sha256 of a file committed under that campaign's own
``docs/campaigns/<campaign>/`` (W6 commits each launch brief there), so a digest of any other
text, a brief edited after registration, or another campaign's brief is a failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

#: This governance checkout: the schema and the gate are read here, never from ``--root``.
GOVERNANCE = Path(__file__).resolve().parents[2]
SCHEMA_REL = Path("governance/cto-mode/schemas/cto-grants.schema.json")
GATE_DIR_REL = Path("ops/autonomy")
GRANTS_GLOB = "docs/campaigns/*/cto-grants.json"


def _gate() -> Any:
    sys.path.insert(0, str(GOVERNANCE / GATE_DIR_REL))
    try:
        import coding_agent_binding_gate as gate  # noqa: PLC0415
    finally:
        sys.path.pop(0)
    return gate


def _cto_mode() -> Any:
    sys.path.insert(0, str(GOVERNANCE / GATE_DIR_REL))
    try:
        import cto_mode  # noqa: PLC0415
    finally:
        sys.path.pop(0)
    return cto_mode


def _schema() -> dict[str, Any]:
    return json.loads((GOVERNANCE / SCHEMA_REL).read_text(encoding="utf-8"))


def _campaign_digests(campaign_dir: Path) -> set[str]:
    """sha256 of every file under one campaign directory (its committed briefs among them)."""
    return {
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in campaign_dir.rglob("*")
        if path.is_file() and path.name != "cto-grants.json"
    }


def _brief_problems(rel: Path, campaign_dir: Path, document: dict[str, Any]) -> list[str]:
    digests = _campaign_digests(campaign_dir)
    problems = []
    for entry in document.get("auditors", []):
        digest = entry["brief_sha256"]
        if digest not in digests:
            problems.append(
                f"{rel}: auditor {entry['session']} brief_sha256 {digest[:12]} matches no brief "
                f"committed under {campaign_dir.name}/ (commit the launch brief verbatim, W6)"
            )
    return problems


def validate(root: Path, *, verify_briefs: bool = False) -> list[str]:
    """Every problem found under ``root``; an empty list means every grant file is valid.

    With ``verify_briefs`` each auditor entry must also name a brief committed in its campaign.
    """
    import jsonschema  # noqa: PLC0415 - a locked governance dependency

    gate = _gate()
    try:
        schema = _schema()
    except (OSError, ValueError) as exc:
        return [f"{SCHEMA_REL}: unreadable schema ({exc})"]
    paths = sorted(root.glob(GRANTS_GLOB))
    if not paths:
        return [f"{root}: no {GRANTS_GLOB} to validate"]
    problems: list[str] = []
    for path in paths:
        rel = path.relative_to(root)
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{rel}: unreadable ({exc})")
            continue
        try:
            jsonschema.validate(document, schema)
        except jsonschema.ValidationError as exc:
            problems.append(f"{rel}: schema: {exc.message}")
            continue
        if not gate._valid_grant_document(document, path.parent.name):
            problems.append(
                f"{rel}: the binding gate would read this file as granting nothing (campaign "
                f"must equal {path.parent.name!r}; an auditor may not be its own cto_session)"
            )
            continue
        if verify_briefs:
            problems.extend(_brief_problems(rel, path.parent, document))
    return problems


def auditor_entry(
    session: str, cto_session: str, author: str, brief: Path | None
) -> dict[str, str]:
    """One ``auditors`` entry, or ValueError naming why the gate would refuse it."""
    import jsonschema  # noqa: PLC0415 - a locked governance dependency

    if brief is None:
        raise ValueError("--auditor-entry needs --brief <the auditor brief file>")
    try:
        raw = brief.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"cannot read the brief {brief}: {exc}") from exc
    reason, kind = _cto_mode().judge_brief(text)
    if reason or kind != "auditor":
        raise ValueError(
            f"{brief} is not a Brief-Kind: auditor brief that launch-spec --role auditor "
            f"accepts ({reason or 'kind ' + kind})"
        )
    entry = {
        "session": session,
        "cto_session": cto_session,
        "author": author,
        "brief_sha256": hashlib.sha256(raw).hexdigest(),
    }
    if session == cto_session:
        raise ValueError("an auditor may not be its own cto_session")
    try:
        jsonschema.validate(entry, {"$defs": _schema()["$defs"], "$ref": "#/$defs/auditor"})
    except jsonschema.ValidationError as exc:
        raise ValueError(f"schema: {exc.message} (check --session / --cto-session)") from exc
    if not _gate()._valid_auditor(entry):
        raise ValueError("the binding gate would read this entry as granting nothing")
    return entry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--auditor-entry",
        action="store_true",
        help="print one auditors entry (needs --session, --cto-session, --author, --brief)",
    )
    parser.add_argument("--session", default="", help="--auditor-entry: the auditor's session")
    parser.add_argument("--cto-session", default="", help="--auditor-entry: the launching CTO")
    parser.add_argument("--author", default="", help="--auditor-entry: 'Name <email>'")
    parser.add_argument("--brief", type=Path, default=None, help="--auditor-entry: brief file")
    parser.add_argument(
        "--verify-briefs",
        action="store_true",
        help="each auditor brief_sha256 must match a brief committed in its campaign directory",
    )
    args = parser.parse_args(argv)
    if args.auditor_entry:
        try:
            entry = auditor_entry(args.session, args.cto_session, args.author, args.brief)
        except ValueError as exc:
            print(json.dumps({"entry": None, "error": str(exc)}))
            return 2
        print(json.dumps(entry, sort_keys=True))
        return 0
    problems = validate(args.root.resolve(), verify_briefs=args.verify_briefs)
    for problem in problems:
        print(f"FAIL: {problem}")
    if problems:
        return 1
    print("PASS: every campaign cto-grants.json is valid (schema and binding-gate shape)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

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

The validator reads the working tree of ``--root`` (default: the current directory). A file
that cannot be read or parsed is a failure, never a skip.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA_REL = Path("governance/cto-mode/schemas/cto-grants.schema.json")
GATE_DIR_REL = Path("ops/autonomy")
GRANTS_GLOB = "docs/campaigns/*/cto-grants.json"


def validate(root: Path) -> list[str]:
    """Every problem found under ``root``; an empty list means every grant file is valid."""
    import jsonschema  # noqa: PLC0415 - a locked governance dependency

    sys.path.insert(0, str(root / GATE_DIR_REL))
    try:
        import coding_agent_binding_gate as gate  # noqa: PLC0415
    finally:
        sys.path.pop(0)
    try:
        schema = json.loads((root / SCHEMA_REL).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{SCHEMA_REL}: unreadable schema ({exc})"]
    problems: list[str] = []
    for path in sorted(root.glob(GRANTS_GLOB)):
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
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    problems = validate(args.root.resolve())
    for problem in problems:
        print(f"FAIL: {problem}")
    if problems:
        return 1
    print("PASS: every campaign cto-grants.json is valid (schema and binding-gate shape)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

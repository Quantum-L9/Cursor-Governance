"""Root documents owned by the Semantic Compiler: verify their digests, never write them.

``l9-semantic-compiler repo-contracts`` lists every document it compiled in
``.l9/repo-contracts.json`` (``compiled_documents``: path and sha256). This module only compares
bytes with that list. Regeneration, and proof that the list matches the declared inputs, belong
to the compiler (``repo-contracts --check``). A repository without the list is unaffected.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from doc_policy import resolve_under_root

INDEX_PATH = ".l9/repo-contracts.json"
HEADER_MARKER = "<!-- l9:compiled-document "
ROOT_DOCUMENTS = ("AGENTS.md", "ARCHITECTURE.md", "CLAUDE.md", "README.md", "llm.txt")
_DIGEST = re.compile(r"^(?:sha256:)?([0-9a-f]{64})$")


def _listed(root: Path, findings: list[str]) -> dict[str, str]:
    index = root / INDEX_PATH
    if not index.is_file():
        return {}
    try:
        declared = json.loads(index.read_text(encoding="utf-8")).get("compiled_documents", [])
        listed = {}
        for entry in declared:
            match = _DIGEST.match(entry["sha256"])
            if entry["path"] not in ROOT_DOCUMENTS or match is None or entry["path"] in listed:
                raise ValueError(f"invalid compiled_documents entry: {entry!r}")
            listed[entry["path"]] = match.group(1)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        findings.append(f"{INDEX_PATH} is unreadable: {exc}")
        return {}
    return listed


def compiled_document_state(root: Path) -> dict[str, Any]:
    """``{status, documents, findings}``; ``documents`` maps each listed path to verified or not."""
    findings: list[str] = []
    listed = _listed(root, findings)
    documents: dict[str, bool] = {}
    for rel, digest in sorted(listed.items()):
        target = resolve_under_root(root, rel)
        verified = (
            target is not None
            and target.is_file()
            and hashlib.sha256(target.read_bytes()).hexdigest() == digest
        )
        documents[rel] = verified
        if not verified:
            findings.append(
                f"{rel} is not the compiled document {INDEX_PATH} lists; "
                "change its declared source and regenerate it with l9-semantic-compiler"
            )
    for rel in ROOT_DOCUMENTS:
        target = resolve_under_root(root, rel)
        if rel in listed or target is None or not target.is_file():
            continue
        with target.open(encoding="utf-8", errors="replace") as handle:
            if handle.readline().startswith(HEADER_MARKER):
                findings.append(f"{rel} says it is compiled but {INDEX_PATH} does not list it")
    status = "FAIL" if findings else "PASS" if listed else "NotApplicable"
    return {"status": status, "documents": documents, "findings": findings}

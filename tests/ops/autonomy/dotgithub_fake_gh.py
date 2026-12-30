"""A ``gh`` on PATH that serves Quantum-L9/.github from a dict, for the §6.2.26 suites.

The protected-path rule reads GitHub through the real readers (``org_dotgithub`` and
``merge_authority_switch.changed_files``), so the fake stands where the process boundary is:
one JSON file maps each endpoint to its answer, and an endpoint it does not know fails as
HTTP 404. ``git`` fails too, so an unreadable policy cannot be fetched from the real one.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = "Quantum-L9/.github"
POLICY_SHA = "c" * 40
#: L9-ORG-007 protected_paths as the organization policy ships them.
ORG_PATHS = (
    "policies/ORG_INVARIANTS.yaml",
    "policies/validate_org_policy.py",
    ".github/workflows/**",
    ".github/CODEOWNERS",
)

_GH = """#!{python}
import json, sys
from pathlib import Path

answers = json.loads(Path({answers!r}).read_text(encoding="utf-8"))
args = sys.argv[1:]
with Path({log!r}).open("a", encoding="utf-8") as log:
    log.write(json.dumps(args) + "\\n")
endpoint = args[1] if args[:1] == ["api"] and len(args) > 1 else ""
if endpoint not in answers:
    sys.stderr.write("gh: Not Found (HTTP 404)\\n")
    sys.exit(1)
sys.stdout.write(answers[endpoint] if isinstance(answers[endpoint], str)
                 else json.dumps(answers[endpoint]))
"""


def policy_text(paths: tuple[str, ...] | list[str]) -> str:
    listed = "".join(f"      - {path}\n" for path in paths)
    return (
        "invariants:\n  - id: L9-ORG-006\n    protected_paths:\n      - unrelated/**\n"
        f"  - id: L9-ORG-007\n    protected_paths:\n{listed}"
    )


class FakeGh:
    """Edit ``answers`` and call ``write`` to change what GitHub says."""

    def __init__(self, tmp: Path) -> None:
        self.log = tmp / "gh-calls.jsonl"
        self.path = tmp / "gh-answers.json"
        self.answers: dict[str, Any] = {}
        self.set_policy(policy_text(ORG_PATHS))

    def write(self) -> None:
        self.path.write_text(json.dumps(self.answers), encoding="utf-8")

    def set_policy(self, text: str | None) -> None:
        """The policy at the default-branch head; None makes the repository unreadable."""
        contents = f"repos/{REPO}/contents/policies/ORG_INVARIANTS.yaml?ref={POLICY_SHA}"
        if text is None:
            self.answers.pop(contents, None)
        else:
            self.answers[f"repos/{REPO}"] = {"default_branch": "main"}
            self.answers[f"repos/{REPO}/commits/main"] = {"sha": POLICY_SHA}
            encoded = base64.b64encode(text.encode()).decode()
            self.answers[contents] = {"type": "file", "encoding": "base64", "content": encoded}
        self.write()

    def set_pull(
        self,
        number: int | str,
        files: list[str | dict[str, str]],
        *,
        count: int | None = None,
        repo: str = REPO,
    ) -> None:
        rows = [{"filename": f, "status": "modified"} if isinstance(f, str) else f for f in files]
        self.answers[f"repos/{repo}/pulls/{number}"] = {
            "number": int(number),
            "changed_files": len(rows) if count is None else count,
        }
        for page in range(len(rows) // 100 + 1):
            self.answers[f"repos/{repo}/pulls/{number}/files?per_page=100&page={page + 1}"] = rows[
                page * 100 : (page + 1) * 100
            ]
        self.write()

    def calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]


def install(monkeypatch: pytest.MonkeyPatch, tmp: Path) -> FakeGh:
    fake = FakeGh(tmp)
    binaries = tmp / "fake-bin"
    binaries.mkdir(exist_ok=True)
    gh = _GH.format(python=sys.executable, answers=str(fake.path), log=str(fake.log))
    for name, text in (("gh", gh), ("git", "#!/bin/sh\nexit 128\n")):
        path = binaries / name
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaries}{os.pathsep}{os.environ['PATH']}")
    return fake

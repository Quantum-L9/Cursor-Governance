"""A ``gh`` on PATH that serves Quantum-L9/.github from a dict, for the §6.2.26 suites.

The owner-authorized-path rule reads GitHub through the real readers (``org_dotgithub`` and
``merge_authority_switch.changed_files``), so the fake stands where the process boundary is:
one JSON file maps each endpoint to its answer, and an endpoint it does not know fails as
HTTP 404.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = "Quantum-L9/.github"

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


class FakeGh:
    """Edit ``answers`` and call ``write`` to change what GitHub says."""

    def __init__(self, tmp: Path) -> None:
        self.log = tmp / "gh-calls.jsonl"
        self.path = tmp / "gh-answers.json"
        self.answers: dict[str, Any] = {}
        self.write()

    def write(self) -> None:
        self.path.write_text(json.dumps(self.answers), encoding="utf-8")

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
    gh = binaries / "gh"
    gh.write_text(
        _GH.format(python=sys.executable, answers=str(fake.path), log=str(fake.log)),
        encoding="utf-8",
    )
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaries}{os.pathsep}{os.environ['PATH']}")
    return fake

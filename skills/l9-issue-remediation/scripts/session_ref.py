#!/usr/bin/env python3
"""Plan and apply the conditional TODO.md session reference.

Updates TODO.md only when it already exists and this run owns a checkout.
Never creates TODO.md. Does not open a pull request.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from pack_io import gh_api, refuse  # noqa: E402

HEADING = "## Issue unblock (session reference)"
_ORIGIN = re.compile(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$")


def plan_session_ref(repo: str, todo_exists: bool, checkout: str | None) -> dict:
    """Return the session-reference action for one owning repository."""
    if not todo_exists:
        return {"repo": repo, "action": "skip", "reason": "absent", "path": "TODO.md"}
    if checkout:
        return {
            "repo": repo,
            "action": "update",
            "checkout": checkout,
            "path": "TODO.md",
        }
    return {
        "repo": repo,
        "action": "todo_update_deferred",
        "path": "TODO.md",
        "reason": "no checkout owned by this run",
    }


def checkout_repo(checkout: str) -> str:
    """``owner/repo`` of a checkout, from its ``origin``."""
    done = subprocess.run(
        ["git", "-C", checkout, "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=False,
    )
    match = _ORIGIN.search(done.stdout.strip())
    if done.returncode != 0 or not match:
        raise refuse("INVALID_CHECKOUT", f"{checkout} has no GitHub origin")
    return match.group(1)


def read_session_refs(repos: list[str], checkouts: list[str]) -> list[dict]:
    """The session-reference action of each repository this run touched.

    A checkout of the run answers for its own repository, else GitHub does.
    """
    owned = {checkout_repo(path).lower(): path for path in checkouts}
    plans = []
    for repo in repos:
        checkout = owned.get(repo.lower())
        if checkout:
            exists = (Path(checkout) / "TODO.md").is_file()
        else:
            try:
                exists = bool(gh_api(f"repos/{repo}/contents/TODO.md"))
            except SystemExit as exc:
                if "HTTP 404" not in str(exc):
                    answer = {"repo": repo, "action": "unknown", "path": "TODO.md"}
                    plans.append({**answer, "reason": str(exc)})
                    continue
                exists = False
        plans.append(plan_session_ref(repo, exists, checkout))
    return plans


def refresh_session_ref(checkout: Path, section: str) -> dict:
    """Refresh the session-reference section when TODO.md already exists."""
    path = Path(checkout) / "TODO.md"
    if not path.is_file():
        return {"action": "skip", "reason": "absent", "path": str(path)}
    text = path.read_text(encoding="utf-8")
    block = f"{HEADING}\n\n{section.strip()}\n"
    if HEADING in text:
        before, rest = text.split(HEADING, 1)
        next_heading = rest.find("\n## ")
        after = rest[next_heading + 1 :] if next_heading >= 0 else ""
        text = before.rstrip() + "\n\n" + block + ("\n" + after if after else "")
    else:
        text = block + "\n" + text
    path.write_text(text, encoding="utf-8")
    return {"action": "update", "path": str(path)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--todo-exists", action="store_true")
    parser.add_argument("--checkout", default="")
    parser.add_argument("--section", default="")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    plan = plan_session_ref(args.repo, args.todo_exists, args.checkout or None)
    if args.apply and plan["action"] == "update":
        plan.update(refresh_session_ref(Path(args.checkout), args.section))
    print(json.dumps(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

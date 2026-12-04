#!/usr/bin/env python3
"""Render lanes/<ORDER>.md and briefs/<ORDER>.md from campaign.json (the single source).

Usage:
    python3 tools/render_lanes.py           # write the rendered files
    python3 tools/render_lanes.py --check   # exit 1 when any rendered file differs (drift)
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAMPAIGN = "CI-CONSTELLATION-OPERATIONAL-CONVERGENCE"
PACK = "docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4"
BANNER = "<!-- rendered from campaign.json by tools/render_lanes.py; edit campaign.json -->\n"
LAUNCHABLE = {"READY_LOCAL", "READY_STACKED"}


def bullets(items: list[str]) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "- none"


def lane(o: dict) -> str:
    pr = "new branch"
    if o.get("existing_pr"):
        pr = f"existing PR #{o['existing_pr']} (finish in place)"
    deps = ", ".join(o.get("depends_on_orders") or []) or "none"
    return (
        BANNER
        + f"# {o['id']} — phase {o['phase']}, wave {o['wave']}, {o['readiness']}\n\n"
        + f"- Repository: `{o['repo']}`\n- Base: `{o['base']}`\n- PR ownership: {pr}\n"
        + f"- Order dependencies: {deps}\n- Work units (V3): {', '.join(o['work_units'])}\n"
        + f"- Acceptance cases: {', '.join(o['tests'])}\n- Findings: {', '.join(o['findings'])}\n\n"
        + f"## Required behaviour\n\n{o['behavior']}\n\n"
        + f"## Allowed write scope\n\n{bullets(o['write_scope'])}\n\n"
        + f"## Read-only dependencies\n\n{bullets(o['read_only'])}\n\n"
        + f"## Prohibited\n\n{bullets(o['prohibited'])}\n\n"
        + "## Witnesses\n\n"
        + f"- Known-bad: {o['witnesses']['known_bad']}\n"
        + f"- Known-good: {o['witnesses']['known_good']}\n\n"
        + "## Native validation (resolve from the target's Repo.mk before running)\n\n"
        + f"{bullets(o['validation'])}\n\n"
        + f"## Acceptance\n\n{o['acceptance']}\n\n"
        + f"## Stop conditions\n\n{bullets(o['stop'])}\n\n"
        + "## Completion receipt\n\n"
        + "Return: base and head SHAs, commands run with exit codes, the known-bad red "
        + "before and green after, PR number and head (only when published through "
        + "`make pr`), CI run ids, residual "
        + "blockers and the next owner. All acceptance cases stay NOT_RUN until that "
        + "evidence exists.\n"
    )


def start(o: dict) -> str:
    if o.get("receipt_only"):
        return (
            "Read-only lane: use the pinned checkouts at the base SHAs; "
            "write only the lane receipt "
            "outside every repository.\n"
        )
    if o.get("existing_pr"):
        return (
            f"Finish PR #{o['existing_pr']} in place: "
            f"`git fetch origin {o['head_ref']}`, then create "
            f"a worktree on that branch with the governance `worktree_add_wired.sh`. Do not use "
            "`agent_worktree_start.sh` (it branches from `origin/main` and would open a new PR).\n"
        )
    if o["readiness"] == "READY_STACKED":
        return (
            "Stacked: start from the parent PR head with `L9_TASK_BASE_AUTHORIZED=<campaign rev 4 "
            "D18 stack on the parent PR>` (rule 96 §2) and `agent_worktree_start.sh --base "
            f"origin/{o['stack_parent_ref']}`. Pass `--base` explicitly: without it, "
            "`PR_STACK=auto` resolves the open-PR chain tip, which is ambiguous while several PRs "
            "are open.\n"
        )
    return "Start a dedicated worktree with the governance `agent_worktree_start.sh`.\n"


def publish(o: dict) -> str:
    if o.get("receipt_only"):
        return "No commit and no PR. Return the receipt named in the lane spec.\n"
    stack = "PR_STACK=auto " if o["readiness"] == "READY_STACKED" else "PR_STACK= "
    where = f"; it advances PR #{o['existing_pr']}" if o.get("existing_pr") else ""
    return (
        "Scoped commits, then `l4_local.py authorize-release` and, as a separate call, "
        f"`{stack}PR_REMEDIATE=0 make pr` from the governance clone with `WS` set to the lane "
        f"worktree{where}. No raw push, no merge, no release, no settings change.\n"
    )


def brief(o: dict) -> str:
    access = "read-only" if o.get("receipt_only") else "write, lane paths only"
    return (
        BANNER
        + "Brief-Kind: builder\n\n"
        + f"# Launch brief: {o['id']}\n\n## CAMPAIGN\n\n"
        + f"- Campaign `{CAMPAIGN}` revision 4. Pack `{PACK}/` "
        + "(README.md, DECISIONS.md, LANE_MATRIX.md).\n"
        + f"- REPOSITORIES: `{o['repo']}` ({access}); every other repository read-only.\n"
        + f"- Base: `{o['base']}`.\n"
        + "- "
        + start(o)
        + "- First action: `/coding-agent` mode on; no code change until it reports ACTIVE.\n\n"
        + "## DECISIONS\n\nRead DECISIONS.md D18-D24 before any change. "
        + "D19 (no Core change that forces a consumer CI failure or repin) "
        + "binds every Core lane.\n\n"
        + f"## SPEC\n\n`{PACK}/lanes/{o['id']}.md`.\n\n"
        + "## PUBLISH\n\n"
        + publish(o)
    )


def rendered() -> dict[pathlib.Path, str]:
    doc = json.loads((ROOT / "campaign.json").read_text())
    out: dict[pathlib.Path, str] = {}
    for o in doc["orders"]:
        out[ROOT / "lanes" / f"{o['id']}.md"] = lane(o)
        if o["readiness"] in LAUNCHABLE:
            out[ROOT / "briefs" / f"{o['id']}.md"] = brief(o)
    return out


def main() -> int:
    files = rendered()
    if "--check" in sys.argv:
        drift = [p for p, t in files.items() if not p.is_file() or p.read_text() != t]
        for d in ("lanes", "briefs"):
            for p in (ROOT / d).glob("*.md"):
                if p not in files:
                    drift.append(p)
        for p in drift:
            print("DRIFT", p.relative_to(ROOT))
        print("RENDER CHECK " + ("FAIL" if drift else "PASS"))
        return 1 if drift else 0
    for p, t in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    print(f"rendered {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())

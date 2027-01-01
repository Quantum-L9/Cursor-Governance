#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from render_campaign_source import campaign_consumer_installed  # noqa: E402
from sync_cursor_plan_template import _under_repo  # noqa: E402

# Keep in parity with SKILL.md ## Validation fenced block.
INVOKED = [
    "validate_pack_structure.py",
    "validate_exemplary_skill.py",
    "route_plan.py",
    "validate_plan_document.py",
    "validate_plan_kernel_receipt.py",
    "render_campaign_source.py",
    "self_test.py",
]


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)


def skill_validation_scripts() -> list[str]:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    block = re.search(r"## Validation\s+.*?```bash\n(.*?)```", text, re.S)
    if not block:
        return []
    names = re.findall(r"scripts/([a-zA-Z0-9_./-]+\.py)", block.group(1))
    return names


def campaign_stamp_plan(tmp: str) -> Path:
    """Write the plan file an admitting render must stamp."""
    plan_md = Path(tmp) / "plan_campaign.plan.md"
    plan_md.write_text("---\nname: campaign\noverview: proof\n---\n\n# body\n", encoding="utf-8")
    return plan_md


def campaign_stamp_next_line(errors: list[str], stdout: str, plan_md: Path) -> None:
    """The next line names only the plan the renderer just stamped (CL16 form)."""
    expected = f'make -C "$HOME/.cursor-governance" campaign INTENT={plan_md.resolve()}'
    if expected not in stdout:
        errors.append("an admitted render must print the stamped plan as the next line")


def campaign_stamp_requires_plan_md(errors: list[str], tmp: str) -> None:
    """An admitting render that skips --plan-md is not a deliverable."""
    without_md = run(
        [
            sys.executable,
            "scripts/render_campaign_source.py",
            "fixtures/plan_campaign.json",
            "--out",
            str(Path(tmp) / "no_md.yaml"),
        ]
    )
    if without_md.returncode != 1 or "must stamp" not in without_md.stderr:
        errors.append("an admitting render without --plan-md must be refused")


def campaign_admission(errors: list[str], tmp: str) -> None:
    """Program Execution's own checks admit the fixture; an unvalidated write is refused."""
    out = Path(tmp) / "CAMPAIGN_SOURCE.yaml"
    plan_md = campaign_stamp_plan(tmp)
    admitted = run(
        [
            sys.executable,
            "scripts/render_campaign_source.py",
            "fixtures/plan_campaign.json",
            "--out",
            str(out),
            "--plan-md",
            str(plan_md),
        ]
    )
    if admitted.returncode != 0 or "ADMITTED" not in admitted.stdout:
        errors.append(
            "render_campaign_source.py did not admit fixtures/plan_campaign.json:\n"
            f"{admitted.stdout}\n{admitted.stderr}"
        )
    campaign_stamp_next_line(errors, admitted.stdout, plan_md)
    campaign_stamp_requires_plan_md(errors, tmp)
    broken = json.loads((ROOT / "fixtures" / "plan_campaign.json").read_text("utf-8"))
    broken["todos"][0].pop("validation", None)
    broken_path = Path(tmp) / "plan_campaign_no_validation.json"
    broken_path.write_text(json.dumps(broken), encoding="utf-8")
    refused = run(
        [
            sys.executable,
            "scripts/render_campaign_source.py",
            str(broken_path),
            "--out",
            str(Path(tmp) / "refused.yaml"),
            "--no-check",
        ]
    )
    if refused.returncode != 1 or "no validation command" not in refused.stderr:
        errors.append("render_campaign_source.py accepted a writing todo without validation")


def campaign_not_installed(errors: list[str], tmp: str) -> None:
    """Without Program Execution: one plain refusal, and the plan file is untouched."""
    plan_md = campaign_stamp_plan(tmp)
    before = plan_md.read_bytes()
    out = Path(tmp) / "CAMPAIGN_SOURCE.yaml"
    refused = run(
        [
            sys.executable,
            "scripts/render_campaign_source.py",
            "fixtures/plan_campaign.json",
            "--out",
            str(out),
            "--plan-md",
            str(plan_md),
        ]
    )
    lines = refused.stderr.splitlines()
    if (
        refused.returncode != 1
        or len(lines) != 1
        or "Program Execution is not installed" not in lines[0]
    ):
        errors.append(f"expected one plain refusal without the consumer\n{refused.stderr}")
    if "ADMITTED" in refused.stdout or out.exists() or plan_md.read_bytes() != before:
        errors.append("a refused campaign render left an admission, an output or a stamp")


def main() -> int:
    errors: list[str] = []
    listed = skill_validation_scripts()
    if not listed:
        errors.append("SKILL.md ## Validation bash block missing or has no scripts")
    for name in INVOKED:
        if name != "self_test.py" and name not in listed:
            errors.append(f"SKILL.md Validation missing invoked script: {name}")
    for name in listed:
        if name not in INVOKED:
            errors.append(f"SKILL.md Validation lists uninvoked script: {name}")

    checks = [
        [sys.executable, "scripts/validate_pack_structure.py", "."],
        [sys.executable, "scripts/validate_exemplary_skill.py", "."],
        [sys.executable, "scripts/route_plan.py", "--self-test"],
        [sys.executable, "scripts/validate_plan_document.py", "fixtures/plan_pass.json"],
        [
            sys.executable,
            "scripts/validate_plan_kernel_receipt.py",
            "fixtures/plan_kernel_pass.plan.md",
        ],
    ]
    for cmd in checks:
        proc = run(cmd)
        if proc.returncode != 0:
            errors.append(
                f"command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}"
            )

    kernel_fail_cases = [
        ("fixtures/plan_kernel_fail_etc.plan.md", "G_PLAN_ETC"),
        ("fixtures/plan_kernel_fail_either.plan.md", "G_PLAN_EITHER_OR"),
        ("fixtures/plan_kernel_fail_empty_deltas.plan.md", "G_PLAN_DELTAS"),
        ("fixtures/plan_kernel_fail_sha.plan.md", "G_PLAN_SHA"),
        ("fixtures/plan_kernel_fail_missing_ra.plan.md", "G_PLAN_KERNEL_PASS"),
        ("fixtures/plan_kernel_fail_order.plan.md", "G_PLAN_ORDER"),
    ]
    for rel, needle in kernel_fail_cases:
        proc = run([sys.executable, "scripts/validate_plan_kernel_receipt.py", rel])
        if proc.returncode == 0:
            errors.append(f"expected FAIL for {rel}")
        elif needle not in proc.stdout and needle not in proc.stderr:
            errors.append(
                f"expected {needle} in failure output for {rel}\n{proc.stdout}\n{proc.stderr}"
            )

    # Fail fixtures must fail
    fail_cases = [
        ("fixtures/plan_fail_format.json", "G_SCHEMA"),
        ("fixtures/plan_fail_shallow.json", "G_"),
        ("fixtures/plan_fail_ungrounded.json", "G_TODO_GROUND"),
        ("fixtures/plan_fail_quality.json", "G_"),
        ("fixtures/plan_fail_precommit_config.json", "G_PRECOMMIT_CONFIG"),
    ]
    for rel, needle in fail_cases:
        proc = run([sys.executable, "scripts/validate_plan_document.py", rel])
        if proc.returncode == 0:
            errors.append(f"expected FAIL for {rel}")
        elif needle not in proc.stdout and needle not in proc.stderr:
            errors.append(
                f"expected {needle} in failure output for {rel}\n{proc.stdout}\n{proc.stderr}"
            )

    # Helpers smoke (legacy + default PE/autonomy projector)
    for cmd in (
        [sys.executable, "scripts/render_plan_markdown.py", "fixtures/plan_pass.json"],
        [sys.executable, "scripts/render_plan_pe_autonomy.py", "fixtures/plan_pass.json"],
        [sys.executable, "scripts/emit_gmp_phase0.py", "fixtures/plan_pass.json"],
    ):
        proc = run(cmd)
        if proc.returncode != 0:
            errors.append(f"helper failed: {' '.join(cmd)}\n{proc.stderr}")

    pe = run([sys.executable, "scripts/render_plan_pe_autonomy.py", "fixtures/plan_pass.json"])
    if pe.returncode == 0:
        out = pe.stdout
        needles = (
            "environment/program-execution",
            "@autonomy",
            "isProject: false",
            "Execute via @environment/program-execution",
        )
        if not campaign_consumer_installed():
            needles = ("isProject: false", "## Execute: Program Execution is not installed")
            if "@environment/" in out:
                errors.append("PE render named an execution path that is not installed")
        for needle in needles:
            if needle not in out:
                errors.append(f"render_plan_pe_autonomy.py missing required marker: {needle}")
    else:
        errors.append(f"PE autonomy render failed\n{pe.stderr}")

    build = run(
        [
            sys.executable,
            "scripts/render_plan_pe_autonomy.py",
            "fixtures/plan_pass.json",
            "--execute-via=cursor-build",
        ]
    )
    if build.returncode == 0:
        out = build.stdout
        if "Execute via Cursor Build" not in out:
            errors.append("cursor-build render missing Execute via Cursor Build")
        if "kind: simple" not in out or "execute_via: cursor-build" not in out:
            errors.append("cursor-build render missing kind/execute_via frontmatter")
        if "make -C" in out and "campaign INTENT" in out:
            errors.append("cursor-build render retained make campaign pipeline")
        if "## Execute via @environment/program-execution" in out:
            errors.append("cursor-build render retained PE execute heading")
        if "run through **[@environment/program-execution]" in out:
            errors.append("cursor-build render retained PE Execute blockquote")
        if "pipeline: environment/program-execution" in out:
            errors.append("cursor-build render retained PE machine-stub pipeline")
        if "project→Lock→claim→render→autonomy lanes" in out:
            errors.append("cursor-build render retained PE convergence next-action")
        if "PR_STACK=auto" not in out:
            errors.append("cursor-build render missing stacked PR_STACK=auto")
        if "make pr" not in out:
            errors.append("cursor-build render missing make pr after Build")
        if "PR URL" not in out:
            errors.append("cursor-build render missing PR URL proof")
        if "**never** branch from `origin/main`" not in out:
            errors.append("cursor-build render missing never-branch-from-main when open PR exists")
    else:
        errors.append(f"cursor-build render failed\n{build.stderr}")

    embedded = run(
        [
            sys.executable,
            "scripts/render_plan_pe_autonomy.py",
            "fixtures/plan_pass.json",
            "--execute-via=embedded",
        ]
    )
    if embedded.returncode == 0:
        out = embedded.stdout
        if "## Handoff to Caller" not in out:
            errors.append("embedded render missing Handoff to Caller section")
        if "kind: simple" not in out or "execute_via: embedded" not in out:
            errors.append("embedded render missing kind/execute_via frontmatter")
        if "pipeline: embedded" not in out:
            errors.append("embedded render missing embedded machine-stub pipeline")
        if "## Execute via @environment/program-execution" in out:
            errors.append("embedded render retained PE execute heading")
        if "Execute via Cursor Build" in out:
            errors.append("embedded render leaked Cursor Build execute heading")
        # Embedded is planning evidence only: no live execution authority at all.
        for banned in (
            "Press **Build**",
            "PR_STACK=auto",
            "PR_REMEDIATE=0",
            "make pr",
            "display the PR URL",
            "agent_worktree_start.sh",
            "make campaign",
            "Program Lock",
            "Controller lease",
        ):
            if banned in out:
                errors.append(f"embedded render leaked execution authority: {banned}")
    else:
        errors.append(f"embedded render failed\n{embedded.stderr}")

    bad_mode = run(
        [
            sys.executable,
            "scripts/render_plan_pe_autonomy.py",
            "fixtures/plan_pass.json",
            "--execute-via=not-a-mode",
        ]
    )
    if bad_mode.returncode == 0:
        errors.append("invalid --execute-via unexpectedly succeeded")

    # Campaign mode: the fixture plan renders as a campaign-source.v2 that
    # Program Execution's own front door, compiler and launchability admit, and
    # a writing todo without validation is refused rather than synthesized.
    # An admitting run must stamp --plan-md; the next line names only the
    # stamped plan.
    with tempfile.TemporaryDirectory(prefix="l9-plan-self-test-") as tmp:
        if campaign_consumer_installed():
            campaign_admission(errors, tmp)
        else:
            campaign_not_installed(errors, tmp)

    # Local Cursor mirror: optional, but fail-closed when present and drifted.
    sync = run([sys.executable, "scripts/sync_cursor_plan_template.py", ".", "--check"])
    if sync.returncode not in {0, 1}:
        errors.append(
            f"sync_cursor_plan_template.py --check errored ({sync.returncode}): "
            f"{sync.stdout}\n{sync.stderr}"
        )
    elif sync.returncode == 1:
        errors.append(
            "Cursor _TEMPLATE.plan.md drifted from SSOT — run "
            "python3 scripts/sync_cursor_plan_template.py .\n"
            f"{sync.stderr}"
        )

    # Governed consumer layout: .cursor/plans → external home plans dir.
    with tempfile.TemporaryDirectory() as tmp:
        fake_repo = Path(tmp) / "repo"
        home_plans = Path(tmp) / "home-plans"
        (fake_repo / ".cursor").mkdir(parents=True)
        home_plans.mkdir()
        os.symlink(home_plans, fake_repo / ".cursor" / "plans")
        try:
            mirror = _under_repo(fake_repo, ".cursor", "plans", "_TEMPLATE.plan.md")
            expected = (fake_repo / ".cursor" / "plans" / "_TEMPLATE.plan.md").resolve()
            if mirror.resolve() != expected:
                errors.append(f"symlink mirror path unexpected: {mirror}")
        except SystemExit as exc:
            errors.append(f"home-symlink .cursor/plans wrongly rejected: {exc}")
        try:
            _under_repo(fake_repo, "..", "escape")
            errors.append("expected .. segment to be rejected")
        except SystemExit:
            # Expected: path-traversal ".." must raise SystemExit; no error to record.
            pass

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS: self_test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

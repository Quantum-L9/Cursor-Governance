#!/usr/bin/env python3
"""Pack self-test for l9-plan-simple GAR wire + section receipt (both handoff modes)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import chdir, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
REPO = ROOT.parents[1]
PLAN_PASS = REPO / "skills" / "l9-plan" / "fixtures" / "plan_pass.json"
RENDER = REPO / "skills" / "l9-plan" / "scripts" / "render_plan_pe_autonomy.py"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from generate_plan_section_receipt import build_receipt  # noqa: E402
from validate_plan_section_receipt import check_receipt  # noqa: E402

EVIDENCE = PLAN_PASS.relative_to(REPO).as_posix()
GAR_SCRIPTS = REPO / "skills" / "l9-global-architect" / "scripts"
if str(GAR_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(GAR_SCRIPTS))
sys.dont_write_bytecode = True
from write_plan_run import write_run  # noqa: E402

# Repo-root paths: the scripts confine CLI arguments to the working directory,
# so the SKILL.md Validation block is documented and run from the repo root.
INVOKED = [
    "skills/l9-plan/scripts/validate_plan_document.py",
    "skills/l9-plan-simple/scripts/generate_plan_section_receipt.py",
    "skills/l9-plan-simple/scripts/validate_plan_section_receipt.py",
    "skills/l9-plan-simple/scripts/self_test.py",
]


def _run(
    cmd: list[str], cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, env=env)


def _skill_validation_scripts() -> list[str]:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    block = re.search(r"## Validation\s+.*?```bash\n(.*?)```", text, re.S)
    if not block:
        return []
    return re.findall(
        r"skills/(?:_archived/)?[a-zA-Z0-9_.-]+/scripts/[a-zA-Z0-9_./-]+\.py",
        block.group(1),
    )


@contextmanager
def _working_folder() -> Iterator[Path]:
    """A small git repository in a temporary directory, with the evidence file the run names.

    The tools read only under their working directory and want a git work tree as the
    workspace, so the checks run from here. An inherited ``GIT_*`` variable could name another
    repository, so git runs here without them.
    """
    with tempfile.TemporaryDirectory(prefix="l9-plan-simple-self-test-") as tmp:
        hold = Path(tmp).resolve()
        evidence = hold / EVIDENCE
        evidence.parent.mkdir(parents=True)
        evidence.write_bytes(PLAN_PASS.read_bytes())
        settings = ("user.name=t", "user.email=t@example.invalid", "commit.gpgsign=false")
        git = ["git", *(part for item in settings for part in ("-c", item))]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for step in (["init", "-q"], ["add", "--", EVIDENCE], ["commit", "-q", "-m", "base"]):
            proc = _run([*git, *step], cwd=hold, env=env)
            if proc.returncode != 0:
                raise RuntimeError(f"git {step[0]} failed: {proc.stderr or proc.stdout}")
        with chdir(hold):
            yield hold


def _render(src: Path, dest: Path, mode: str = "cursor-build") -> None:
    proc = _run(
        [
            sys.executable,
            str(RENDER),
            str(src),
            f"--execute-via={mode}",
            "--workspace",
            ".",
        ],
        cwd=src.parent,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"render failed: {proc.stderr or proc.stdout}")
    dest.write_text(proc.stdout, encoding="utf-8")


def main() -> int:
    errors: list[str] = []
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if "l9-global-architect" not in skill:
        errors.append("SKILL.md does not invoke l9-global-architect upstream")
    if "generate_plan_section_receipt.py" not in skill:
        errors.append("SKILL.md missing generate_plan_section_receipt.py")
    if "validate_plan_section_receipt.py" not in skill:
        errors.append("SKILL.md missing validate_plan_section_receipt.py")
    if "run_plan_pipeline.py" not in skill:
        errors.append("SKILL.md does not name run_plan_pipeline.py")
    workflow = (ROOT / "references" / "plan-workflow-simple.md").read_text(encoding="utf-8")
    if "hand-copy" in skill or "hand-copy" in workflow:
        errors.append("hand-copy bypass is still documented")

    listed = _skill_validation_scripts()
    if not listed:
        errors.append("SKILL.md ## Validation bash block missing or has no scripts")
    for name in INVOKED:
        if name != "skills/l9-plan-simple/scripts/self_test.py" and name not in listed:
            errors.append(f"SKILL.md Validation missing invoked script: {name}")

    if not PLAN_PASS.is_file():
        errors.append(f"missing fixture {PLAN_PASS}")
        print("\n".join(errors), file=sys.stderr)
        return 1

    with _working_folder() as hold:
        live_json = hold / "plan_pass.json"
        live_md = hold / "pass.plan.md"
        live_receipt = hold / "pass.receipt.json"
        fail_md = hold / "fail.plan.md"
        fail_receipt = hold / "fail.receipt.json"
        gar_run = hold / "gar-run.json"
        bound = json.loads(PLAN_PASS.read_text(encoding="utf-8"))
        bound["success_criteria"] = ["self_test.py PASS"]
        live_json.write_text(json.dumps(bound, indent=2) + "\n", encoding="utf-8")
        _render(live_json, live_md)
        write_run(
            gar_run,
            governing_cause="self-test proves the receipt names a real GAR run file",
            intervention="one pipeline writer",
            evidence_paths=[EVIDENCE],
            run_id="self-test",
        )
        receipt = build_receipt(
            live_json, live_md, gar_invoked=True, gar_run_id="self-test", gar_run=gar_run
        )
        live_receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        pass_errors = check_receipt(live_receipt)
        if pass_errors:
            errors.append("expected PASS receipt failed:\n  " + "\n  ".join(pass_errors))

        stripped = live_md.read_text(encoding="utf-8").replace("## Rollback\n", "## Removed\n")
        fail_md.write_text(stripped, encoding="utf-8")
        fail_built = build_receipt(
            live_json, fail_md, gar_invoked=True, gar_run_id="self-test", gar_run=gar_run
        )
        fail_receipt.write_text(json.dumps(fail_built, indent=2) + "\n", encoding="utf-8")
        fail_errors = check_receipt(fail_receipt)
        if not any("Rollback" in err for err in fail_errors):
            errors.append(
                "missing-Rollback fixture did not emit G_MD_SECTION for Rollback: "
                + repr(fail_errors)
            )

        no_gar = build_receipt(live_json, live_md, gar_invoked=False, gar_run_id=None)
        if no_gar["status"] != "fail":
            errors.append("receipt with gar_upstream.invoked=false must status=fail")
        bare = build_receipt(live_json, live_md, gar_invoked=True, gar_run_id="self-test")
        if bare["status"] != "fail" or bare["gar_upstream"]["run_path"] is not None:
            errors.append("bare --gar-invoked must not pass without a run file")

        if receipt.get("handoff_mode") != "cursor-build":
            errors.append(f"cursor-build receipt handoff_mode: {receipt.get('handoff_mode')!r}")
        build_text = live_md.read_text(encoding="utf-8")
        if not re.search(r"(?m)^status:\s*current\s*$", build_text):
            errors.append("cursor-build projection missing status: current")
        if re.search(r"(?m)^status:\s*harvested\s*$", build_text):
            errors.append("harvested must not be a status")

        # Embedded handoff: same receipt shape, judged against its own mode.
        emb_md = hold / "embedded.plan.md"
        emb_receipt = hold / "embedded.receipt.json"
        _render(live_json, emb_md, mode="embedded")
        emb_built = build_receipt(
            live_json, emb_md, gar_invoked=True, gar_run_id="self-test", gar_run=gar_run
        )
        emb_receipt.write_text(json.dumps(emb_built, indent=2) + "\n", encoding="utf-8")
        if emb_built.get("handoff_mode") != "embedded":
            errors.append(f"embedded receipt handoff_mode: {emb_built.get('handoff_mode')!r}")
        emb_errors = check_receipt(emb_receipt)
        if emb_errors:
            errors.append("expected PASS embedded receipt failed:\n  " + "\n  ".join(emb_errors))
        emb_text = emb_md.read_text(encoding="utf-8")
        if not re.search(r"(?m)^status:\s*current\s*$", emb_text):
            errors.append("embedded projection missing status: current")
        pe_md = hold / "pe.plan.md"
        _render(live_json, pe_md, mode="pe-campaign")
        pe_text = pe_md.read_text(encoding="utf-8")
        if not re.search(r"(?m)^status:\s*current\s*$", pe_text):
            errors.append("pe-campaign projection missing status: current")
        if re.search(r"(?m)^status:\s*harvested\s*$", pe_text):
            errors.append("pe-campaign must not use harvested as a status")

    if errors:
        print("FAIL: l9-plan-simple self_test", file=sys.stderr)
        for err in errors:
            print(f"  {err}", file=sys.stderr)
        return 1
    print("PASS: l9-plan-simple self_test")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

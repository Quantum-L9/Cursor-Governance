#!/usr/bin/env python3
"""Edit-time scanner feedback on the files Claude just edited.

    run.py --file PATH...      the fast lanes (ruff, shellcheck, actionlint,
                               zizmor, yamllint, biome) on the edited files, in
                               the workspace; findings on lines changed vs HEAD
                               only (the whole edited file for a lane declared
                               `scope: changed-files`)

This is the one mode left. CI-parity no longer runs on the PR path
(docs/decisions/ADR-0057-ci-parity-retired-from-pr-path.md, 2026-12-03): `make pr` runs no CI-parity
job, and the commit-time background scan, its snapshot clone, lock and
receipts, and the whole-tree lanes (semgrep-l9, semgrep-pro, osv-scanner) are
retired. The Claude PostToolUse observer `ci_parity_posttool.py` is the caller;
its output is advisory context and never blocks. L9_CI_PARITY=0 disables it.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import defense_pack  # noqa: E402
import findings as fnd  # noqa: E402
import fixtures as fixture_contract  # noqa: E402
import lsp_plugin  # noqa: E402
import manifest  # noqa: E402

YAMLLINT_CONFIG = HERE / "lanes" / "yamllint.yaml"
FILE_MODE_TIMEOUT = 8
#: A lane may declare its own budget (`timeout:` in tools.yaml) when its tool
#: cannot answer inside FILE_MODE_TIMEOUT; it must stay below the hook's own.
#: Findings printed per edit; the hook's context stays short.
PRINT_CAP = 20


def _git(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=check
    )
    return proc.stdout.strip()


def toplevel(path: Path) -> Path:
    start = path if path.is_dir() else path.parent
    return Path(_git(start, "rev-parse", "--show-toplevel"))


def repo_slug(repo: Path) -> str:
    url = _git(repo, "remote", "get-url", "origin", check=False).rstrip("/")
    url = url.removesuffix(".git")
    parts = url.replace(":", "/").split("/")
    if len(parts) >= 2 and parts[-1]:
        return f"{parts[-2]}/{parts[-1]}"
    return f"local/{repo.name}"


@dataclass
class Context:
    loaded: manifest.Manifest
    #: The repository the edited files belong to; lanes run here, read-only.
    scan_dir: Path
    slug: str
    #: Edited files, repository-relative.
    changed: list[str]
    #: Lines changed vs HEAD per edited file (``fnd.WHOLE_FILE`` without a HEAD).
    ranges: dict[str, list[tuple[int, int]]]
    timeout: int = FILE_MODE_TIMEOUT
    notices: list[str] = field(default_factory=list)


def _run(
    argv: Sequence[str], cwd: Path, ctx: Context, extra_env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    child_env = {**os.environ, **(extra_env or {})}
    child_env.pop("SEMGREP_APP_TOKEN", None)
    return subprocess.run(
        list(argv),
        cwd=cwd,
        env=child_env,
        capture_output=True,
        text=True,
        timeout=ctx.timeout,
        check=False,
    )


def lane_timeout(lane: manifest.Lane, default: int) -> int:
    """The lane's declared budget in seconds, else ``default``."""
    value = lane.extra.get("timeout")
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"lane {lane.name}: timeout must be a positive integer")
    return value


class WeightedSemaphore:
    """nproc slots shared by concurrently running lanes."""

    def __init__(self, capacity: int) -> None:
        self.capacity = max(1, capacity)
        self.used = 0
        self._cond = threading.Condition()

    def acquire(self, weight: int) -> int:
        weight = min(max(1, weight), self.capacity)
        with self._cond:
            while self.used + weight > self.capacity:
                self._cond.wait()
            self.used += weight
        return weight

    def release(self, weight: int) -> None:
        with self._cond:
            self.used -= weight
            self._cond.notify_all()


# --- lanes -------------------------------------------------------------------

LaneFn = Callable[[Context, manifest.Lane, Path, list[str]], list[fnd.Finding]]


def _lane_ruff(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run(
        [str(binary), "check", "--output-format=json", "--no-fix", *files], ctx.scan_dir, ctx
    )
    return fnd.parse_ruff(proc.stdout, ctx.scan_dir, files)


def _lane_shellcheck(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "--format=json1", "-x", *files], ctx.scan_dir, ctx)
    return fnd.parse_shellcheck(proc.stdout or "{}", ctx.scan_dir, files)


def _lane_actionlint(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "-format", "{{json .}}", *files], ctx.scan_dir, ctx)
    return fnd.parse_actionlint(proc.stdout or "[]", ctx.scan_dir, files)


def _lane_zizmor(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "--offline", "--format", "sarif", *files], ctx.scan_dir, ctx)
    return fnd.parse_sarif(json.loads(proc.stdout or "{}"), "zizmor", ctx.scan_dir, files)


def _lane_yamllint(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run(
        [str(binary), "-f", "parsable", "-c", str(YAMLLINT_CONFIG), *files], ctx.scan_dir, ctx
    )
    return fnd.parse_yamllint(proc.stdout, ctx.scan_dir, files)


def _lane_biome(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    proc = _run([str(binary), "ci", "--reporter=sarif", "--colors=off", *files], ctx.scan_dir, ctx)
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return []
    return fnd.parse_sarif(data, "biome", ctx.scan_dir, files)


def _lane_l9_debt_lsp(
    ctx: Context, lane: manifest.Lane, binary: Path, files: list[str]
) -> list[fnd.Finding]:
    # The headless client of the real L9 CI Debt language server: same engine,
    # pack and diagnostics as the editor. Its own per-file wait stays inside
    # this lane's subprocess budget so a slow analysis reports `timeout`
    # (incomplete) rather than being killed silently.
    # The defense pack comes from the state root defense_pack.py provisions; a
    # stale check is refreshed detached, so it serves the next edit, not this one.
    if defense_pack.stale(defense_pack.read_record(ctx.loaded)):
        defense_pack.start(ctx.loaded)
    wait = max(1, ctx.timeout - 2)
    # Only findings on the changed lines reach the agent (`_scope`), so only
    # those may be counted as shown. An LSP before 1.5.0 ignores this.
    visible = {str((ctx.scan_dir / f).resolve()): ctx.ranges.get(f) or [] for f in files}
    proc = _run(
        [str(binary), "--root", str(ctx.scan_dir), "--timeout", str(wait), *files],
        ctx.scan_dir,
        ctx,
        {**defense_pack.lsp_env(ctx.loaded), "L9_DEBT_LSP_VISIBLE_LINES": json.dumps(visible)},
    )
    # The server spooled what it just showed; a detached worker sends it.
    defense_pack.start_delivery(ctx.loaded)
    found, notices = fnd.parse_l9_debt_lsp(proc.stdout, ctx.scan_dir, files)
    ctx.notices.extend(f"{lane.name}: {notice}" for notice in notices)
    return found


LANES: dict[str, LaneFn] = {
    "ruff": _lane_ruff,
    "shellcheck": _lane_shellcheck,
    "actionlint": _lane_actionlint,
    "zizmor": _lane_zizmor,
    "yamllint": _lane_yamllint,
    "biome": _lane_biome,
    "l9-debt-lsp": _lane_l9_debt_lsp,
}


def apply_fixtures(
    ctx: Context,
    lane: manifest.Lane,
    files: Sequence[str],
    found: Sequence[fnd.Finding],
    fresh: Sequence[fnd.Finding],
) -> tuple[list[fnd.Finding], list[fnd.Finding], list[fnd.Finding]]:
    """Apply the declared expect-fail fixture contract (``fixtures.py``).

    Returns (findings to report, expected fixture findings, missing
    expectations as blocking findings). A malformed manifest is reported as a
    finding: it is never read as "no fixtures".
    """
    try:
        repo = fixture_contract.load().for_repo(ctx.slug)
    except fixture_contract.FixtureManifestError as exc:
        broken = fnd.Finding(
            lane.name,
            "ci-parity/fixture-manifest-invalid",
            "error",
            "ops/ci_parity/expect_fail_fixtures.json",
            1,
            str(exc)[:300],
        )
        return [*fresh, broken], [], []
    if repo is None:
        return list(fresh), [], []
    verdict = fixture_contract.evaluate(repo, lane.name, fresh, list(files), observed=found)
    missing = [
        fnd.Finding(
            lane.name,
            fixture_contract.MISSING_RULE,
            "error",
            path,
            1,
            f"declared expect-fail rule {rule} did not fire on this fixture",
        )
        for path, rule in verdict.missing
    ]
    return list(verdict.kept), list(verdict.expected), missing


def _scope(
    ctx: Context, lane: manifest.Lane, files: list[str], found: list[fnd.Finding]
) -> list[fnd.Finding]:
    """The findings worth showing at edit time: the edited lines, or the edited file."""
    if lane.extra.get("scope") == "changed-files":
        return [f for f in found if f.path in files]
    return fnd.new_findings(found, ctx.ranges)


def run_lane(ctx: Context, lane: manifest.Lane, sem: WeightedSemaphore) -> dict[str, Any]:
    tool = ctx.loaded.tools[lane.tool]
    files = [f for f in ctx.changed if lane.matches(f)]
    record: dict[str, Any] = {
        "lane": lane.name,
        "tool": lane.tool,
        "version": tool.version,
        "status": "pass",
        "blocking": [],
        "advisory": [],
        "expected": [],
        "notice": "",
    }
    binary = ctx.loaded.resolve(lane.tool)
    if binary is None:
        record.update(
            status="skip",
            notice=f"{lane.tool} {tool.version} not installed (ops/ci_parity/install.py)",
        )
        return record
    # Same predicate as Org CI: no root config means the check is not applicable
    # and must not run Biome's defaults against the edited files.
    required = [str(name) for name in (lane.extra.get("requires_any_file") or [])]
    if required and not any((ctx.scan_dir / name).is_file() for name in required):
        listed = " or ".join(required)
        record.update(
            status="skip",
            notice=f"{lane.name}: not applicable — no {listed} at the repository root",
        )
        return record
    # A lane that only applies on some hosts (the LSP lane: only where the
    # native language-server plugin cannot run) declares the environment that
    # marks those hosts; elsewhere it is not applicable and stays silent.
    wanted = lane.extra.get("requires_env") or {}
    unmet = [
        name
        for name, value in wanted.items()
        if (os.environ.get(str(name)) or "").strip().lower() != str(value).lower()
    ]
    if unmet:
        record.update(
            status="skip",
            notice=f"{lane.name}: not applicable on this host ({', '.join(unmet)})",
        )
        return record
    # A lane that duplicates a native language server is silent wherever that
    # server is delivered natively (lsp_plugin.py records it), so the same
    # document is never evaluated twice.
    native = lane.extra.get("skip_when_native")
    if native and lsp_plugin.native_active(str(native)):
        record.update(
            status="skip",
            notice=f"{lane.name}: delivered natively by the {native} plugin",
        )
        return record
    # per lane: lanes run concurrently, each inside its own budget
    ctx = replace(ctx, notices=[], timeout=lane_timeout(lane, ctx.timeout))
    weight = sem.acquire(lane.weight)
    try:
        found = LANES[lane.name](ctx, lane, binary, files)
    except subprocess.TimeoutExpired:
        found = []
        ctx.notices.append(f"{lane.name}: timed out after {ctx.timeout}s")
    except (OSError, ValueError) as exc:
        found = []
        ctx.notices.append(f"{lane.name}: {type(exc).__name__}")
    finally:
        sem.release(weight)
    scoped = _scope(ctx, lane, files, found)
    shown, expected, missing = apply_fixtures(ctx, lane, files, found, scoped)
    for finding in shown:
        bucket = "blocking" if fnd.blocks(finding, lane.block) else "advisory"
        record[bucket].append(finding.as_dict())
    record["expected"] = [finding.as_dict() for finding in expected]
    record["blocking"].extend(finding.as_dict() for finding in missing)
    if ctx.notices:
        record.update(status="error", notice="; ".join(ctx.notices))
    elif record["blocking"]:
        record["status"] = "fail"
    return record


def applicable(ctx: Context) -> list[manifest.Lane]:
    return [
        lane
        for lane in ctx.loaded.lanes.values()
        if lane.name in LANES and any(lane.matches(f) for f in ctx.changed)
    ]


def run_lanes(ctx: Context, lanes: Sequence[manifest.Lane]) -> list[dict[str, Any]]:
    if not lanes:
        return []
    sem = WeightedSemaphore(os.cpu_count() or 2)
    with ThreadPoolExecutor(max_workers=len(lanes)) as pool:
        return list(pool.map(lambda lane: run_lane(ctx, lane, sem), lanes))


def mode_file(loaded: manifest.Manifest, paths: Sequence[str]) -> int:
    by_repo: dict[Path, list[str]] = {}
    for raw in paths:
        path = Path(raw).resolve()
        if not path.is_file():
            continue
        try:
            repo = toplevel(path)
        except subprocess.CalledProcessError:
            continue
        by_repo.setdefault(repo, []).append(path.relative_to(repo).as_posix())
    output: list[str] = []
    for repo, rels in by_repo.items():
        ranges = (
            fnd.changed_ranges(repo, "HEAD", None)
            if _git(repo, "rev-parse", "--verify", "-q", "HEAD", check=False)
            else {r: [fnd.WHOLE_FILE] for r in rels}
        )
        ctx = Context(
            loaded=loaded,
            scan_dir=repo,
            slug=repo_slug(repo),
            changed=rels,
            ranges={r: ranges.get(r, []) for r in rels},
        )
        records = run_lanes(ctx, applicable(ctx))
        found = [f for r in records for f in r.get("blocking", []) + r.get("advisory", [])]
        for item in found[:PRINT_CAP]:
            output.append(fnd.Finding.from_dict(item).render())
        if len(found) > PRINT_CAP:
            output.append(f"... {len(found) - PRINT_CAP} more not shown")
        output.extend(f"note {r['notice']}" for r in records if r.get("status") == "error")
    if output:
        print("ci-parity (edited lines):\n  " + "\n  ".join(output))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", nargs="+", required=True, metavar="PATH")
    args = parser.parse_args(argv)
    if manifest.disabled():
        print("ci-parity: disabled (L9_CI_PARITY=0)")
        return 0
    return mode_file(manifest.load(), args.file)


if __name__ == "__main__":
    raise SystemExit(main())

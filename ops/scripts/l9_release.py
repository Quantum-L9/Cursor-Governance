#!/usr/bin/env python3
"""``make release`` — the Cursor-Governance front door to Core's release engine.

The release engine (``tools.l9_release``: plan / build / publish / verify, schema
``l9.release/v1``) and the release runner live in Quantum-L9/l9-ci-core. This
front door holds no engine code. It runs the engine's read-only stages at the
revision real releases run, asks Core's release runner to release this repository,
or reads back what the deploy of a release did on its host::

    l9 release                          # plan (read-only): what would be released
    l9 release DRY_RUN=1                # plan + reproducible build, locally; publishes nothing
    l9 release DISPATCH=1 [WAIT=1]      # dispatch the factory's release schedule for this repo
    l9 release DEPLOY_RESULT=v1.2.3 [WAIT=1]  # is that release running on its host?
    make -C "$GOV" release WS="$PWD" [...]

It never tags, pushes a tag, or creates a Release: publication is Core's runner.
``DISPATCH=1`` dispatches the release schedule hosted by the pin's
``runner_repository`` (Quantum-L9/l9-repo-template, the holder of the repo-birth
App credential), which calls Core's reusable ``release-runner.yml``; Core's
runner is never dispatched directly (it is ``workflow_call`` only).
``DEPLOY_RESULT`` only reads: the deploy is Quantum-L9/l9-deploy's.

Exit codes: 0 done; 1 refused (engine precondition, or this front door's own
input checks); 2 engine tool/transport/contract failure; 3 transport failure of
this front door (Core fetch, dispatch, a GitHub read); 4 the followed run failed,
or the release is not proven to run on its host; 5 not finished yet.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PIN_PATH = ROOT / "ops" / "config" / "release-core.json"
PIN_SCHEMA = "l9.release-core-pin/v1"

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_TRANSPORT = 3
EXIT_RUN_FAILED = 4
EXIT_RUN_PENDING = 5

#: The factory's release schedule names each run ``release: <target>``
#: (l9-repo-template release-schedule.yml ``run-name``). A run so named for a
#: different target is never this dispatch's run.
_RUN_NAME_PREFIX = "release: "

#: The runner call in the factory's schedule names the Core commit releases run at.
_RUNNER_CALL = re.compile(
    r"^\s*uses:\s*(?P<core>[\w.-]+/[\w.-]+)/\.github/workflows/release-runner\.yml@"
    r"(?P<revision>[0-9a-f]{40})\b",
    re.MULTILINE,
)

#: Where every released product is deployed from, and the workflows there that change
#: what a host runs. Each does its work on the host in one job.
DEPLOY_REPOSITORY = "Quantum-L9/l9-deploy"
DEPLOY_WORKFLOW = "deploy-dispatch.yml"
ROLLBACK_WORKFLOW = "rollback.yml"
_HOST_JOBS = frozenset({"deploy", "rollback"})
#: Since Quantum-L9/l9-deploy#195 a rollback's title names the deploy run it undoes.
_ROLLBACK_TITLE = re.compile(r"^rollback: deploy run (?P<run>\d+)\b")
DEPLOY_CONTRACT = ".l9/deployment.yaml"
DEPLOY_ENVIRONMENTS = ("production", "staging")
#: A tag whose own workflows finished this long ago without a deploy run asked for none.
DEPLOY_REQUEST_GRACE = timedelta(minutes=10)
_TAG = re.compile(r"^v(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)$")

_SHA = re.compile(r"^[0-9a-f]{40}$")
_SLUG = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_GITHUB_URL = re.compile(
    r"^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
    r"(?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)

#: Governance invocation state that must not reach the engine or the released
#: repository's own Make/build: command-line overrides travel in MAKEFLAGS,
#: Repo.mk exports PYTHON as the governance interpreter, and the governance
#: toolchain exports UV_PROJECT / UV_PROJECT_ENVIRONMENT, which would point the
#: released repository's `uv` at Cursor-Governance.
_ENGINE_ENV_DROP = frozenset(
    {
        "MAKEFLAGS",
        "MFLAGS",
        "MAKELEVEL",
        "MAKEOVERRIDES",
        "MAKE_TERMOUT",
        "MAKE_TERMERR",
        "PYTHON",
        "PYTHONPATH",
        "VIRTUAL_ENV",
        "UV_PROJECT",
        "UV_PROJECT_ENVIRONMENT",
        "UV_WORKING_DIRECTORY",
        "UV_PYTHON",
        "WS",
        "DRY_RUN",
        "DISPATCH",
        "GOV_ROOT",
    }
)


#: Repositories that release only through their own merged receipt, and the workflow
#: that checks it. Core's runner reads no receipt, so it would tag without one.
RECEIPT_GATED = {
    "quantum-l9/l9-graphiti-memory": ".github/workflows/release.yml",
}


def receipt_gate(slug: str) -> str:
    """Why Core's runner must not release ``slug``; empty when it may."""
    workflow = RECEIPT_GATED.get(slug.lower())
    if workflow is None:
        return ""
    return (
        f"{slug} releases through its own {workflow}, which its merged release receipt "
        "starts; Core's runner would tag it without that receipt"
    )


class Refused(Exception):
    def __init__(self, code: int, message: str, *, final: bool = False) -> None:
        super().__init__(message)
        self.code = code
        #: Asking again gets the same answer.
        self.final = final


def _said_no(said: str) -> bool:
    """Whether GitHub refused a read for good. A rate limit is a 403 that passes."""
    return bool(re.search(r"HTTP 40[134]\b", said)) and "rate limit" not in said.lower()


def load_pin(path: Path = PIN_PATH) -> dict[str, str]:
    try:
        pin = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused(EXIT_REFUSED, f"{path}: unreadable Core pin: {exc}") from exc
    problems = []
    if pin.get("schema") != PIN_SCHEMA:
        problems.append(f"schema is not {PIN_SCHEMA}")
    if not _SLUG.match(str(pin.get("repository", ""))):
        problems.append("repository is not owner/name")
    if not _SLUG.match(str(pin.get("runner_repository", ""))):
        problems.append("runner_repository is not owner/name")
    if not _SHA.match(str(pin.get("revision", ""))):
        problems.append("revision is not a 40-hex commit")
    for key in ("engine_module", "runner_workflow", "runner_ref", "runner_input"):
        if not str(pin.get(key, "")).strip():
            problems.append(f"{key} is empty")
    if problems:
        raise Refused(EXIT_REFUSED, f"{path}: " + "; ".join(problems))
    return {key: str(value) for key, value in pin.items()}


def engine_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in _ENGINE_ENV_DROP}


#: Upper bound, in seconds, on one git command. A ``git fetch`` of Core or of
#: a merged head over a stalled network used to hang without limit (in CI it
#: ran past pytest-timeout). ``L9_RELEASE_GIT_TIMEOUT_S`` overrides it.
GIT_TIMEOUT_S = 120.0
#: Exit code reported for a git command stopped by the timeout (timeout(1)'s).
EXIT_GIT_TIMEOUT = 124


def git_timeout() -> float:
    raw = os.environ.get("L9_RELEASE_GIT_TIMEOUT_S", "").strip()
    try:
        value = float(raw) if raw else GIT_TIMEOUT_S
    except ValueError:
        return GIT_TIMEOUT_S
    return value if value > 0 else GIT_TIMEOUT_S


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run one git command, bounded by :func:`git_timeout`.

    A timeout is returned as a failed result (exit ``EXIT_GIT_TIMEOUT``) whose
    stderr names the command and the limit, so every caller's existing
    ``returncode`` check classifies it as a failure instead of hanging. A missing
    credential fails the same way: git never asks for one at the terminal.
    """
    argv = ["git", *args]
    limit = git_timeout()
    try:
        return subprocess.run(  # noqa: S603 - argv only
            argv,
            cwd=cwd,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            text=True,
            capture_output=True,
            check=False,
            timeout=limit,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(
            argv,
            EXIT_GIT_TIMEOUT,
            stdout="",
            stderr=f"{' '.join(argv)} timed out after {limit:g}s (L9_RELEASE_GIT_TIMEOUT_S)",
        )


def released_pin(pin: dict[str, str]) -> dict[str, str]:
    """``pin`` at the Core revision real releases run.

    The factory's release schedule calls Core's runner at one commit, and the
    binding engine moves that commit. A plan made at any other commit can answer
    differently from the release itself, so the schedule is read over the transport
    Core is fetched with. The recorded ``revision`` is only the fallback for a
    schedule that cannot be read, and using it is announced.
    """
    workflow = f".github/workflows/{pin['runner_workflow']}"
    url = f"https://github.com/{pin['runner_repository']}"
    with tempfile.TemporaryDirectory(prefix="l9-release-runner-") as scratch:
        for step in (
            ("init", "--quiet"),
            ("fetch", "--quiet", "--depth", "1", url, pin["runner_ref"]),
            ("show", f"FETCH_HEAD:{workflow}"),
        ):
            proc = _git(Path(scratch), *step)
            if proc.returncode != 0:
                break
    revisions = {
        match.group("revision")
        for match in _RUNNER_CALL.finditer(proc.stdout if proc.returncode == 0 else "")
        if match.group("core").lower() == pin["repository"].lower()
    }
    if len(revisions) == 1:
        return {**pin, "revision": revisions.pop()}
    why = proc.stderr.strip() or f"{len(revisions)} runner revisions found"
    print(
        f"l9 release: cannot read the revision releases run at from "
        f"{pin['runner_repository']} {workflow} ({why}); using the recorded fallback "
        f"{pin['revision'][:12]}, which may plan differently",
        file=sys.stderr,
    )
    return pin


def origin_slug(workspace: Path) -> str:
    url = _git(workspace, "config", "--get", "remote.origin.url").stdout.strip()
    match = _GITHUB_URL.match(url)
    if match is None:
        raise Refused(EXIT_REFUSED, f"origin {url!r} of {workspace} is not a GitHub repository")
    return match.group("slug")


def require_current_main(workspace: Path, slug: str) -> None:
    """Refuse a trial whose checkout does not hold GitHub's ``main``, or is not based on it.

    The trial tests a clone of the checkout, and in that clone ``origin/main`` is the
    checkout's own local ``main``. Tests that compare with main then measure against
    whatever that branch holds. Nothing is changed here: the refusal names the repair.
    """
    ref = "refs/heads/main"
    url = f"https://github.com/{slug}"
    read = _git(workspace, "ls-remote", url, ref)
    tips = {
        name: commit
        for commit, _, name in (line.partition("\t") for line in read.stdout.splitlines())
    }
    github = tips.get(ref, "") if read.returncode == 0 else ""
    if not _SHA.match(github):
        why = read.stderr.strip() or "GitHub names no such branch"
        raise Refused(
            EXIT_TRANSPORT, f"cannot read main of {slug} ({why}); the trial did not start"
        )
    local = _git(workspace, "rev-parse", "--verify", "--quiet", ref).stdout.strip()
    if local and local != github:
        # Only the commits are read, to compare the two: no branch and no ref moves.
        got = _git(workspace, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", url, ref)
        if got.returncode != 0:
            raise Refused(
                EXIT_TRANSPORT,
                f"cannot read main of {slug} ({got.stderr.strip()}); the trial did not start",
            )
        if _git(workspace, "merge-base", "--is-ancestor", local, github).returncode != 0:
            raise Refused(
                EXIT_REFUSED,
                f"the local main of {workspace}, {local}, has commits of its own that main on "
                f"GitHub, {github}, does not have: run the trial in a fresh clone of {slug}",
            )
    if local != github:
        holder = _git(workspace, "for-each-ref", "--format=%(worktreepath)", ref).stdout.strip()
        # git does not fetch into a branch that is checked out.
        repair = (
            ["git", "-C", holder, "pull", "--ff-only", "origin", "main"]
            if holder
            else ["git", "-C", str(workspace), "fetch", "origin", "main:main"]
        )
        raise Refused(
            EXIT_REFUSED,
            f"the trial compares with the local main of {workspace}, which is "
            f"{local or 'missing'}; main on GitHub is {github}. Repair it, then start the "
            f"trial again: {shlex.join(repair)}",
        )
    head = _git(workspace, "rev-parse", "HEAD").stdout.strip()
    if _git(workspace, "merge-base", "--is-ancestor", github, "HEAD").returncode != 0:
        raise Refused(
            EXIT_REFUSED,
            f"the head under trial {head} does not contain main {github}: take main in "
            "first, then start the trial again",
        )


def cache_root() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "l9-release"


def materialize_core(pin: dict[str, str]) -> Path:
    """Return a checkout of Core at exactly the pinned revision (cached, verified)."""
    revision = pin["revision"]
    target = cache_root() / "core" / revision
    module = Path(*pin["engine_module"].split("."))
    if (target / module / "__main__.py").is_file() and _git(
        target, "rev-parse", "HEAD"
    ).stdout.strip() == revision:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f"{revision[:12]}-", dir=target.parent))
    url = f"https://github.com/{pin['repository']}"
    steps = (
        ("init", "--quiet"),
        ("fetch", "--quiet", "--depth", "1", url, revision),
        ("checkout", "--quiet", "--detach", "FETCH_HEAD"),
    )
    for step in steps:
        proc = _git(staging, *step)
        if proc.returncode != 0:
            shutil.rmtree(staging, ignore_errors=True)
            raise Refused(
                EXIT_TRANSPORT,
                f"cannot fetch {pin['repository']}@{revision}: {proc.stderr.strip()}",
            )
    head = _git(staging, "rev-parse", "HEAD").stdout.strip()
    if head != revision or not (staging / module / "__main__.py").is_file():
        shutil.rmtree(staging, ignore_errors=True)
        raise Refused(
            EXIT_REFUSED,
            f"{pin['repository']}@{revision} does not carry {pin['engine_module']}",
        )
    if target.exists():
        shutil.rmtree(target)
    staging.rename(target)
    return target


def run_engine(
    core: Path,
    pin: dict[str, str],
    workspace: Path,
    slug: str,
    *stage: str,
    commit: str = "HEAD",
    outputs: Path | None = None,
) -> int:
    argv = [
        sys.executable,
        "-m",
        pin["engine_module"],
        "--workspace",
        str(workspace),
        "--commit",
        commit,
        "--repository",
        slug,
        *stage,
    ]
    print(f"l9 release: {pin['repository']}@{pin['revision'][:12]} {' '.join(stage)}", flush=True)
    engine = engine_env()
    if outputs is not None:
        engine["GITHUB_OUTPUT"] = str(outputs)
    # cwd=Core puts the engine package on sys.path without exporting PYTHONPATH
    # into the released repository's own phases.
    return subprocess.run(argv, cwd=core, env=engine, check=False).returncode  # noqa: S603


def plan_release(core: Path, pin: dict[str, str], workspace: Path, slug: str) -> tuple[int, str]:
    """Run the engine's plan: its exit code, and the commit the release is made from.

    That is not always the checkout's commit. A publication that stopped after its
    tag is finished at the tagged commit, whatever the default branch holds by now.
    """
    with tempfile.TemporaryDirectory(prefix="l9-release-plan-") as folder:
        outputs = Path(folder) / "outputs"
        outputs.touch()
        code = run_engine(core, pin, workspace, slug, "plan", outputs=outputs)
        decided = dict(line.split("=", 1) for line in outputs.read_text("utf-8").splitlines())
    return code, decided.get("commit") or _git(workspace, "rev-parse", "HEAD").stdout.strip()


def _gh(*args: str) -> subprocess.CompletedProcess[str]:
    argv = ["gh", *args]
    try:
        return subprocess.run(argv, text=True, capture_output=True, check=False)  # noqa: S603
    except OSError as exc:
        return subprocess.CompletedProcess(argv, 127, stdout="", stderr=str(exc))


def _run_names_other_target(run: dict[str, Any], slug: str) -> bool:
    """True when the run's name says it releases a repository other than ``slug``."""
    title = str(run.get("display_title") or "").strip().lower()
    if not title.startswith(_RUN_NAME_PREFIX):
        return False
    target = title[len(_RUN_NAME_PREFIX) :].strip()
    return target not in {slug.lower(), slug.lower().split("/", 1)[1]}


def dispatch(
    pin: dict[str, str], slug: str, *, attempts: int = 10, wait: float = 3.0
) -> dict[str, Any]:
    """workflow_dispatch the factory's release schedule for ``slug``; return its run.

    The run is ``{"html_url": ..., "id": ...}``. ``id`` is absent when GitHub has
    not listed the run yet; ``html_url`` is then the workflow's run listing.
    """
    if gate := receipt_gate(slug):
        raise Refused(EXIT_REFUSED, gate)
    core, workflow, ref = pin["runner_repository"], pin["runner_workflow"], pin["runner_ref"]
    started = datetime.now(UTC) - timedelta(seconds=30)
    proc = _gh(
        "api",
        "--method",
        "POST",
        f"repos/{core}/actions/workflows/{workflow}/dispatches",
        "-f",
        f"ref={ref}",
        "-f",
        f"inputs[{pin['runner_input']}]={slug}",
    )
    if proc.returncode != 0:
        raise Refused(
            EXIT_TRANSPORT,
            f"dispatch of {core} {workflow} refused: {(proc.stderr or proc.stdout).strip()}",
        )
    listing = f"https://github.com/{core}/actions/workflows/{workflow}"
    for attempt in range(attempts):
        runs = _gh(
            "api",
            "--method",
            "GET",
            f"repos/{core}/actions/workflows/{workflow}/runs",
            "-f",
            "event=workflow_dispatch",
            "-f",
            "per_page=10",
        )
        if runs.returncode == 0:
            for run in _runs(runs.stdout):
                created = _timestamp(str(run.get("created_at", "")))
                if created is None or created < started or run.get("head_branch") != ref:
                    continue
                if _run_names_other_target(run, slug):
                    continue
                return {"html_url": str(run.get("html_url")), "id": run.get("id")}
        if attempt + 1 < attempts:
            time.sleep(wait)
    print(f"l9 release: dispatched; the run is not listed yet: {listing}", file=sys.stderr)
    return {"html_url": listing}


def wait_timeout() -> float:
    """Seconds ``--wait`` follows a dispatched run (``L9_RELEASE_WAIT_S``, default 9000)."""
    try:
        value = float(os.environ.get("L9_RELEASE_WAIT_S", "9000"))
    except ValueError:
        return 9000.0
    return value if value >= 0 else 9000.0


def wait_for_run(pin: dict[str, str], run: dict[str, Any], *, poll: float = 30.0) -> int:
    """Follow the dispatched run to its conclusion; a green exit means the run succeeded."""
    core, run_id = pin["runner_repository"], run.get("id")
    if run_id is None:
        raise Refused(
            EXIT_TRANSPORT,
            f"the dispatched run was never listed, so its result cannot be read: {run['html_url']}",
        )
    deadline = time.monotonic() + wait_timeout()
    while True:
        proc = _gh("api", "--method", "GET", f"repos/{core}/actions/runs/{run_id}")
        if proc.returncode == 0:
            try:
                state = json.loads(proc.stdout or "{}")
            except ValueError:
                state = {}
            if isinstance(state, dict) and state.get("status") == "completed":
                conclusion = str(state.get("conclusion"))
                if conclusion == "success":
                    print(f"l9 release: run succeeded: {run['html_url']}")
                    return EXIT_OK
                print(f"l9 release: run concluded {conclusion}: {run['html_url']}", file=sys.stderr)
                return EXIT_RUN_FAILED
        elif _said_no(said := (proc.stderr or proc.stdout).strip()):
            raise Refused(EXIT_TRANSPORT, f"cannot follow the run {run['html_url']}: {said}")
        if time.monotonic() >= deadline:
            print(
                f"l9 release: run still in progress after {wait_timeout():.0f}s; "
                f"not a success: {run['html_url']}",
                file=sys.stderr,
            )
            return EXIT_RUN_PENDING
        time.sleep(poll)


def _api(path: str, *, absent: str = "", **query: str) -> dict[str, Any]:
    """GET one GitHub document. ``absent`` is the refusal a 404 means, when it means one."""
    fields = [part for key, value in query.items() for part in ("-f", f"{key}={value}")]
    proc = _gh("api", "--method", "GET", path, *fields)
    if proc.returncode != 0:
        said = (proc.stderr or proc.stdout).strip()
        if absent and "HTTP 404" in said:
            raise Refused(EXIT_REFUSED, absent)
        raise Refused(EXIT_TRANSPORT, f"cannot read {path}: {said}", final=_said_no(said))
    try:
        document = json.loads(proc.stdout)
    except ValueError as exc:
        raise Refused(EXIT_TRANSPORT, f"{path} is not JSON: {exc}") from exc
    if not isinstance(document, dict):
        raise Refused(EXIT_TRANSPORT, f"{path} is not one document")
    return document


def _items(document: dict[str, Any], key: str) -> list[dict[str, Any]]:
    return [item for item in document.get(key) or [] if isinstance(item, dict)]


def tag_commit(slug: str, tag: str) -> str:
    """The commit the release tag ``tag`` names."""
    if not _TAG.match(tag):
        raise Refused(EXIT_REFUSED, f"{tag!r} is not a release tag (vMAJOR.MINOR.PATCH)")
    target = _api(f"repos/{slug}/git/ref/tags/{tag}", absent=f"{slug} has no tag {tag}")["object"]
    if target["type"] != "commit":
        target = _api(f"repos/{slug}/git/tags/{target['sha']}")["object"]
    return str(target["sha"])


def deploy_title(slug: str, tag: str, environment: str) -> str:
    """The title l9-deploy gives the run that deploys ``tag`` (its ``run-name``)."""
    return f"deploy: {slug} refs/tags/{tag} to {environment}"


def _title(run: dict[str, Any]) -> str:
    return str(run.get("display_title") or "").strip().lower()


def _at(document: dict[str, Any], key: str) -> datetime:
    at = _timestamp(str(document.get(key) or ""))
    if at is None:
        raise Refused(EXIT_TRANSPORT, f"{document.get('html_url') or 'a receipt'} has no {key}")
    return at


def _listed(path: str, key: str, **query: str) -> list[dict[str, Any]]:
    """Everything GitHub lists at ``path``, at most a thousand items."""
    found: list[dict[str, Any]] = []
    for page in range(1, 11):
        items = _items(_api(path, per_page="100", page=str(page), **query), key)
        found += items
        if len(items) < 100:
            break
    return found


def _host_runs(workflow: str) -> list[dict[str, Any]]:
    """The runs of one l9-deploy workflow, the last requested first.

    All of them are read because an old run that is started again keeps its old place.
    """
    path = f"repos/{DEPLOY_REPOSITORY}/actions/workflows/{workflow}/runs"
    return _listed(path, "workflow_runs")


def _not_requested(
    slug: str, tag: str, environment: str, deploys: list[dict[str, Any]]
) -> tuple[int, str]:
    """What came before the deploy of ``tag`` while l9-deploy has no run for it."""
    staging = deploy_title(slug, tag, "staging").lower()
    staged = next((run for run in deploys if _title(run) == staging), None)
    if staged is not None and environment != "staging":
        # A contract that starts in staging is promoted from there.
        url, conclusion = staged["html_url"], staged.get("conclusion")
        if staged.get("status") != "completed":
            return EXIT_RUN_PENDING, f"its staging deploy is still running: {url}"
        if conclusion != "success":
            return EXIT_RUN_FAILED, f"its staging run ended in {conclusion}: {url}"
        if datetime.now(UTC) - _at(staged, "updated_at") <= DEPLOY_REQUEST_GRACE:
            return EXIT_RUN_PENDING, f"its staging deploy passed, no promotion yet: {url}"
        return EXIT_RUN_FAILED, f"its staging deploy passed, but nothing promoted it: {url}"
    latest: dict[Any, dict[str, Any]] = {}
    listed = _api(f"repos/{slug}/actions/runs", branch=tag, per_page="50")
    for run in _items(listed, "workflow_runs"):
        if run.get("head_branch") == tag:
            latest.setdefault(run.get("workflow_id"), run)
    for run in latest.values():
        if run.get("status") != "completed":
            return EXIT_RUN_PENDING, f"no deploy requested yet, still running: {run['html_url']}"
    for run in latest.values():
        if run.get("conclusion") not in {"success", "skipped", "neutral"}:
            return (
                EXIT_RUN_FAILED,
                f"no deploy was requested, and {run.get('name')} on the tag ended in "
                f"{run.get('conclusion')}: {run['html_url']}",
            )
    ended = [_at(run, "updated_at") for run in latest.values()]
    if ended and datetime.now(UTC) - max(ended) > DEPLOY_REQUEST_GRACE:
        return (
            EXIT_RUN_FAILED,
            f"the tag's workflows are finished, and no {DEPLOY_REPOSITORY} run names it "
            f"(runs from before {DEPLOY_REPOSITORY}#190 name no release)",
        )
    return EXIT_RUN_PENDING, "no deploy requested yet"


def deploy_receipt(run_id: Any) -> dict[str, Any] | None:
    """The newest receipt a deploy run left, or None.

    A re-run leaves a second artifact under the same name. The receipt is addressed
    by its own digest, which is recomputed here.
    """
    name = f"deployment-receipts-{run_id}"
    listed = _api(f"repos/{DEPLOY_REPOSITORY}/actions/runs/{run_id}/artifacts", per_page="100")
    left = [a for a in _items(listed, "artifacts") if a.get("name") == name]
    if not left:
        return None
    newest = max(left, key=lambda artifact: str(artifact.get("created_at") or ""))
    if newest.get("expired"):
        raise Refused(
            EXIT_RUN_FAILED,
            f"GitHub no longer keeps the receipt of run {run_id}, so nothing shows what its host "
            f"runs: https://github.com/{DEPLOY_REPOSITORY}/actions/runs/{run_id}",
        )
    path = f"repos/{DEPLOY_REPOSITORY}/actions/artifacts/{newest['id']}/zip"
    proc = subprocess.run(["gh", "api", "--method", "GET", path], capture_output=True, check=False)  # noqa: S603, S607
    if proc.returncode != 0:
        said = proc.stderr.decode(errors="replace").strip()
        raise Refused(EXIT_TRANSPORT, f"cannot download {path}: {said}", final=_said_no(said))
    try:
        with zipfile.ZipFile(io.BytesIO(proc.stdout)) as archive:
            pointer = json.loads(archive.read("latest/deployment.json"))
            receipt = json.loads(
                archive.read(str(pointer["canonical_path"]).removeprefix("receipts/"))
            )
        body = {key: value for key, value in receipt.items() if key != "receipt_digest"}
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
        if not digest == receipt["receipt_digest"] == pointer["receipt_digest"]:
            raise ValueError("its digest does not match its content")
    except (zipfile.BadZipFile, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Refused(EXIT_RUN_FAILED, f"the receipt of run {run_id} is unusable: {exc}") from exc
    return dict(receipt)


def host_visit(run: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
    """Whether a finished run worked on a host, and the receipt its last visit left.

    Every attempt counts: a run that is started again and stops before its host job has
    not undone what an earlier attempt did. The receipt of an earlier visit says nothing
    about the last one, so it is not returned.
    """
    path = f"repos/{DEPLOY_REPOSITORY}/actions/runs/{run['id']}/jobs"
    jobs = _listed(path, "jobs", filter="all")
    host_jobs = [job for job in jobs if job.get("name") in _HOST_JOBS]
    visits = [
        job
        for job in host_jobs
        if job.get("conclusion") != "skipped"
        # Cancelled before a runner took it.
        and (job.get("conclusion") != "cancelled" or job.get("steps"))
    ]
    if not visits:
        # GitHub lists no job at all only for a run that never started one. Jobs of other
        # names prove nothing: one of them may have worked on a host.
        unstarted = not jobs and run["conclusion"] in ("startup_failure", "cancelled")
        return not host_jobs and not unstarted, None
    receipt = deploy_receipt(run["id"])
    last = max(_at(job, "started_at") for job in visits)
    if receipt is not None and _at(receipt, "completed_at") < last:
        return True, None
    return True, receipt


def _changed_since(
    run: dict[str, Any], receipt: dict[str, Any], slug: str, deploys: list[dict[str, Any]]
) -> tuple[int, str] | None:
    """The run that may have changed the host after ``run`` deployed to it, or None.

    A run counts unless something proves it does not: its title names another product,
    environment or deploy, it ended before, it never reached a host, or its receipt says so.
    """
    environment, ended = receipt.get("environment"), _at(receipt, "completed_at")
    product, target = f"deploy: {slug} ".lower(), f" to {environment}"
    for other in [*deploys, *_host_runs(ROLLBACK_WORKFLOW)]:
        title, url = _title(other), other.get("html_url")
        if undone := _ROLLBACK_TITLE.match(title):
            names_another = undone["run"] != str(run["id"])
        else:
            names_another = title.startswith("deploy: ") and not (
                title.startswith(product) and title.endswith(target)
            )
        if other is run or names_another:
            continue
        if other.get("status") != "completed":
            return EXIT_RUN_PENDING, f"a run that may change its host is not finished: {url}"
        if _at(other, "updated_at") <= ended:
            continue
        reached, theirs = host_visit(other)
        if not reached or (
            theirs is not None
            and (
                theirs.get("project_id") != receipt.get("project_id")
                or theirs.get("environment") != environment
                or _at(theirs, "completed_at") <= ended
            )
        ):
            continue
        said = f"a later run may have changed its host ({other.get('display_title')})"
        return EXIT_RUN_FAILED, f"{said}: {url}"
    return None


def _receipt_verdict(
    receipt: dict[str, Any], commit: str, environment: str
) -> tuple[list[str], list[str]]:
    """What keeps a receipt from proving the release runs on its host, and what it says."""
    steps = {step.get("step_id"): step.get("details") or {} for step in _items(receipt, "steps")}
    health = steps.get("health", {})
    container, compared = health.get("container") or {}, health.get("version_check") or {}
    image = receipt.get("image_ref")
    problems = []
    if receipt.get("source_commit_sha") != commit:
        problems.append(f"the receipt is for commit {receipt.get('source_commit_sha')}")
    if receipt.get("environment") != environment:
        problems.append(f"the receipt is for {receipt.get('environment')}")
    failure = steps.get("transaction-failure", {})
    if receipt.get("status") != "PASS":
        problems.append(str(failure.get("error") or f"the receipt says {receipt.get('status')}"))
    elif not image or container.get("state") != "running" or container.get("image") != image:
        problems.append("the receipt does not show the released image running")
    elif compared.get("status") not in {"PASS", "NOT_COMPARED"}:
        problems.append("the receipt does not show the version check")
    # A repeated deploy checks the release its host already runs and configures nothing.
    configured = steps.get("configure") or steps.get("already-promoted") or {}
    sites = _items(configured.get("variables") or {}, "l9_caddy_sites")
    names = ", ".join(str(site.get("hostname")) for site in sites)
    version = str(health.get("version") or "not reported")
    if compared.get("status") == "NOT_COMPARED":
        version += f" (not compared: {compared.get('reason')})"
    facts = [
        f"host     {configured.get('target') or 'not reached'}" + (f" ({names})" if names else ""),
        f"version  {version}",
        f"image    {image}",
        f"checked  {receipt.get('completed_at')}",
    ]
    # What a failed deploy left behind. Anything but PASS can mean the product is down.
    for label, key in (("rollback", "rollback"), ("cleanup ", "candidate_container")):
        if outcome := failure.get(key):
            why = outcome.get("error") or outcome.get("reason")
            facts.append(f"{label} {outcome.get('status')}" + (f" ({why})" if why else ""))
    return problems, facts


def deploy_state(slug: str, tag: str, commit: str, environment: str) -> tuple[int, str]:
    """One look at the deploy of ``tag``: an exit code and what it rests on."""
    deploys = _host_runs(DEPLOY_WORKFLOW)
    wanted = deploy_title(slug, tag, environment).lower()
    own = [run for run in deploys if _title(run) == wanted]
    if not own:
        return _not_requested(slug, tag, environment, deploys)
    for run in own:
        if run.get("status") != "completed":
            return EXIT_RUN_PENDING, f"still running: {run['html_url']}"
    own.sort(key=lambda run: _at(run, "updated_at"), reverse=True)
    for run in own:
        reached, receipt = host_visit(run)
        if reached:
            break
    else:
        run = own[0]
    url, conclusion = run["html_url"], run.get("conclusion")
    if receipt is None:
        unknown = "has no receipt to judge it by, so what its host runs is unknown"
        what = unknown if reached else "never reached the host"
        return EXIT_RUN_FAILED, f"it ended in {conclusion} and {what}: {url}"
    problems, facts = _receipt_verdict(receipt, commit, environment)
    if conclusion != "success":
        passed = "" if problems else ", although its receipt passed"
        problems.append(f"the deploy run ended in {conclusion}{passed}")
    code = EXIT_RUN_FAILED if problems else EXIT_OK
    if not problems and (since := _changed_since(run, receipt, slug, deploys)):
        code, change = since
        problems.append(change)
    return code, "\n  ".join([*problems, *facts, f"run      {url}"])


def deploy_result(
    slug: str, tag: str, environment: str, *, wait_run: bool, poll: float = 30.0
) -> int:
    """Report whether ``tag`` runs on its host; 0 only when its deploy receipt proves it."""
    if environment not in DEPLOY_ENVIRONMENTS:
        raise Refused(EXIT_REFUSED, f"DEPLOY_ENV is one of {', '.join(DEPLOY_ENVIRONMENTS)}")
    commit = tag_commit(slug, tag)
    absent = f"{slug} {tag} declares no host ({DEPLOY_CONTRACT} is absent): nothing deploys it"
    _api(f"repos/{slug}/contents/{DEPLOY_CONTRACT}", absent=absent, ref=tag)
    deadline, lost = time.monotonic() + wait_timeout(), False
    while True:
        try:
            code, detail = deploy_state(slug, tag, commit, environment)
            lost = False
        except Refused as exc:
            # A read that got lost says nothing about the deploy: look again while waiting.
            again = wait_run and exc.code == EXIT_TRANSPORT and not exc.final
            if not again or time.monotonic() >= deadline:
                raise
            code, detail = EXIT_RUN_PENDING, str(exc)
            if not lost:
                print(f"l9 release: {detail}; looking again", file=sys.stderr)
            lost = True
        if code != EXIT_RUN_PENDING or not wait_run or time.monotonic() >= deadline:
            break
        time.sleep(poll)
    said = {EXIT_OK: "DEPLOYED", EXIT_RUN_PENDING: "DEPLOY PENDING"}.get(
        code, "DEPLOY NOT VERIFIED"
    )
    print(
        f"l9 release: {said}: {slug} {tag} to {environment}\n  {detail}",
        file=sys.stdout if code == EXIT_OK else sys.stderr,
    )
    return code


def _runs(text: str) -> list[dict[str, Any]]:
    try:
        document = json.loads(text or "{}")
    except ValueError:
        return []
    runs = document.get("workflow_runs", []) if isinstance(document, dict) else []
    return [run for run in runs if isinstance(run, dict)]


def _timestamp(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def execute(
    workspace: Path,
    *,
    dry_run: bool,
    dispatch_run: bool,
    wait_run: bool = False,
    deploy_tag: str | None = None,
    environment: str = DEPLOY_ENVIRONMENTS[0],
    pin_path: Path = PIN_PATH,
) -> int:
    if sum((dry_run, dispatch_run, deploy_tag is not None)) > 1:
        raise Refused(
            EXIT_REFUSED, "DRY_RUN=1, DISPATCH=1 and DEPLOY_RESULT are exclusive; choose one"
        )
    if wait_run and not dispatch_run and deploy_tag is None:
        raise Refused(EXIT_REFUSED, "WAIT=1 follows a run; use it with DISPATCH=1 or DEPLOY_RESULT")
    if deploy_tag is not None:
        return deploy_result(origin_slug(workspace), deploy_tag, environment, wait_run=wait_run)
    pin = load_pin(pin_path)
    slug = origin_slug(workspace)
    if dispatch_run:
        run = dispatch(pin, slug)
        print(f"l9 release: dispatched {pin['runner_workflow']} for {slug}: {run['html_url']}")
        return wait_for_run(pin, run) if wait_run else EXIT_OK
    if dry_run:
        require_current_main(workspace, slug)
    pin = released_pin(pin)
    core = materialize_core(pin)
    code, commit = plan_release(core, pin, workspace, slug)
    if code != EXIT_OK or not dry_run:
        return code
    stage_root = cache_root() / "build" / slug.replace("/", "__") / commit
    if stage_root.exists():
        shutil.rmtree(stage_root)
    out, scratch = stage_root / "dist", stage_root / "scratch"
    scratch.mkdir(parents=True)
    code = run_engine(
        core,
        pin,
        workspace,
        slug,
        "build",
        "--out",
        str(out),
        "--scratch",
        str(scratch),
        "--phases",
        "run",
        commit=commit,
    )
    if code == EXIT_OK:
        print(f"l9 release: DRY_RUN artifacts in {out} (nothing tagged or published)")
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Front door to Core's release engine.")
    parser.add_argument("--workspace", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--dispatch", action="store_true")
    parser.add_argument(
        "--deploy-result",
        metavar="TAG",
        help="report whether TAG's deploy ran it on its host, unchanged since",
    )
    parser.add_argument("--environment", default=DEPLOY_ENVIRONMENTS[0])
    parser.add_argument(
        "--wait",
        action="store_true",
        help="with --dispatch or --deploy-result: follow the run to its conclusion",
    )
    parser.add_argument(
        "--core-revision",
        action="store_true",
        help="print the Core revision releases run at, and nothing else",
    )
    parser.add_argument("--pin", type=Path, default=PIN_PATH, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not args.workspace and not args.core_revision:
        parser.error("--workspace is required")
    try:
        if args.core_revision:
            print(released_pin(load_pin(args.pin))["revision"])
            return EXIT_OK
        return execute(
            Path(args.workspace).resolve(),
            dry_run=args.dry_run,
            dispatch_run=args.dispatch,
            wait_run=args.wait,
            deploy_tag=args.deploy_result,
            environment=args.environment,
            pin_path=args.pin,
        )
    except Refused as exc:
        print(f"l9 release: {exc}", file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())

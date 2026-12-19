#!/usr/bin/env python3
"""Deterministic remediator protocol tables. Stdlib only.

Owns path edit-axis, reviewer class, plan/gate schemas, and scanner
normalization. Never invents HUMAN / FALSE_POSITIVE / disposition / board.
Those stay model judgment in the reference files.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

CRA_LOGINS = frozenset(
    {
        "github-code-quality",
        "copilot",
        "copilot-pull-request-reviewer",
    }
)
CI_LOGINS = frozenset({"github-actions"})
OTHER_BOT_LOGINS = frozenset(
    {
        "gemini-code-assist",
        "coderabbitai",
        "github-advanced-security",
        "sonarcloud",
        "codecov",
        "dependabot",
    }
)

#: Path prefixes that are CI_PIPELINE / secret-plane. Match start of a
#: normalized relative path. Keep aligned with pr_fleet.FORBIDDEN_PATHS.
CI_PIPELINE_PREFIXES = (
    ".github/workflows/",
    ".github/actions/",
    ".github/codeowners",
    "ops/secrets/",
)
CI_PIPELINE_NAMES = frozenset(
    {
        ".github/codeowners",
        ".env",
        "codeowners",
    }
)
CI_PIPELINE_SUFFIXES = (".pem", ".key")
CI_PIPELINE_ENV_RE = re.compile(r"^\.env(?:\.|$)")

EDIT_CODEBASE = "CODEBASE"
EDIT_CI_PIPELINE = "CI_PIPELINE"
EDIT_UNKNOWN = "UNKNOWN"
EDIT_CLASSES = frozenset(
    {
        EDIT_CODEBASE,
        EDIT_CI_PIPELINE,
        EDIT_UNKNOWN,
        "ENVIRONMENT",
        "HUMAN",
        "FALSE_POSITIVE",
    }
)

REVIEWER_CRA = "code_review_agent"
REVIEWER_BOT = "bot"
REVIEWER_HUMAN = "human"
REVIEWER_CI = "ci"

SOURCES = frozenset(
    {
        "ci",
        "review_inline",
        "review_general",
        "github-code-quality",
        "copilot",
        "human",
        "bot",
        "sonar",
        "sonarcloud",
        "codeql",
        "semgrep",
        "debt",
    }
)
DISPOSITIONS = frozenset(
    {
        "fix",
        "reply_ack",
        "reply_disagree",
        "defer",
        "already_fixed",
        "note_pipeline",
        "note_environment",
    }
)
CONFIDENCES = frozenset({"high", "medium", "low", "Unknown"})
BOARD_VALUES = frozenset({"merge", "fix", "wait", "leftover"})
SEVERITIES = frozenset({"blocking", "actionable", "discussion", "deferred"})
HANDOFF_CLASSES = frozenset({"HUMAN", "CI_PIPELINE", "ENVIRONMENT"})

FINDING_REQUIRED = (
    "id",
    "source",
    "ownership",
    "disposition",
    "evidence",
    "root_cause",
)
PLAN_FINDING_REQUIRED = FINDING_REQUIRED
#: Local verify is the gate `make pr` runs before it pushes (hooks, ruff, the
#: changed-file checks). There is no separate pre-publish verify run: running
#: `make precommit-repo` and then `make pr` paid for the same gate twice.
VERIFY_COMMAND = "make pr"
VERIFY_TARGET = "pr"
# CANONICAL_LAW §6.2.10 (2026-10-04) / ADR-0052 File-Scope Invariant: two sanctioned routes,
# both through `make pr`. An update to an open PR is admitted by the footprint check in
# ops/scripts/open_pr_after_gate.sh (first_publication_gate.open_pr_update_decision);
# a fix outside the PR's footprint publishes as a stacked child PR.
PUBLISH_IN_SCOPE = "make pr"
PUBLISH_SCOPE_EXPANSION = "PR_STACK=auto PR_REMEDIATE=0 make pr"
PUBLISH_COMMANDS = (PUBLISH_IN_SCOPE, PUBLISH_SCOPE_EXPANSION)
IMPROVE_COMMAND = "make improve"
#: The one remediation commit of a cycle carries this trailer; publish_cycle.py writes it.
CYCLE_TRAILER_KEY = "Remediation-Cycle"
#: Receipt publish_cycle.py writes, and Gate E / reply_threads.py read.
CYCLE_RECEIPT_SCHEMA = "l9.pr-remediation.cycle.v1"
#: Receipt the `make pr` gate writes on PASS (ops/scripts/run_pr_gate.sh `_gate_write_receipt`).
GATE_RECEIPT_SCHEMA = "l9.pr_gate_receipt.v2"
#: Subject of the one commit `make pr` may add after ours: hook/writer rewrites it
#: commits so the run finishes once (ops/scripts/run_pr_gate.sh `_gate_commit_writer_dirt`).
GATE_WRITER_SUBJECT = "style: commit gate writer rewrites so make pr finishes once"
FORBIDDEN_VERIFY = (
    "OPEN_PR=0 make pr",
    "make precommit-repo",
    "make precommit",
    "make pr-full",
    "pre-commit --all-files",
    "pre-commit run --all-files",
)

GATE_TYPE_MARKERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("lint", ("ruff", "eslint", "biome", "lint")),
    ("format", ("prettier", "ruff format", "format")),
    ("type-check", ("tsc", "mypy", "pyright", "type")),
    ("test", ("jest", "pytest", "vitest", "test")),
    ("build", ("vite build", "tsc --noemit", "compile", "build")),
    ("security", ("semgrep", "npm audit", "snyk", "trivy", "gitleaks", "bandit")),
)

#: Environment contract for GitHub transport selection, mirroring
#: `_gh_graphql_surface_rest_only` in ops/scripts/lib/gh_graphql.sh. That
#: library guards `gh api graphql` with a *bash function*, so it never covers a
#: script that execs the `gh` binary through subprocess — every such caller has
#: to classify the surface itself. This lives here so the skill has ONE
#: definition: duplicating it per script is how the shell and Python copies
#: drift apart.
REST_ONLY_ENV: tuple[tuple[str, str], ...] = (
    ("L9_GITHUB_GRAPHQL_MODE", "rest-only"),
    ("CLAUDE_CODE_REMOTE", "true"),
    ("GH_GRAPHQL_UNSUPPORTED", "1"),
)


def rest_only() -> bool:
    """True when this surface refuses GitHub GraphQL and REST routes must be used."""
    return any(os.environ.get(name) == value for name, value in REST_ONLY_ENV)


_BOT_SUFFIX = re.compile(r"\[bot\]$", re.I)


def strip_bot_suffix(login: str) -> str:
    return _BOT_SUFFIX.sub("", (login or "").strip()).lower()


def reviewer_class(login: str) -> str:
    raw = (login or "").strip()
    key = strip_bot_suffix(raw)
    if not key:
        return REVIEWER_HUMAN
    if key in CRA_LOGINS:
        return REVIEWER_CRA
    if key in CI_LOGINS:
        return REVIEWER_CI
    if key in OTHER_BOT_LOGINS or _BOT_SUFFIX.search(raw):
        return REVIEWER_BOT
    return REVIEWER_HUMAN


def ledger_source(*, author: str = "", kind: str = "review") -> str:
    """Map an ingest event onto the remediation-plan source vocabulary."""
    if kind == "ci":
        return "ci"
    if kind in {"sonar", "sonarcloud"}:
        return "sonar"
    if kind in {"semgrep", "codeql", "debt", "audit"}:
        return kind
    cls = reviewer_class(author)
    if cls == REVIEWER_CRA:
        key = strip_bot_suffix(author)
        return "github-code-quality" if "code-quality" in key else "copilot"
    if cls == REVIEWER_CI:
        return "ci"
    if cls == REVIEWER_BOT:
        return "bot"
    return "human"


def is_code_review_agent(login: str) -> bool:
    return reviewer_class(login) == REVIEWER_CRA


def _normalize_path(path: str | None) -> str:
    text = (path or "").strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text.lstrip("/")


def edit_axis(path: str | None) -> str:
    """Path-only edit axis. Never returns HUMAN or FALSE_POSITIVE.

    A missing or unknown path stays UNKNOWN and does not grant a codebase edit.
    """
    rel = _normalize_path(path)
    if not rel:
        return EDIT_UNKNOWN
    lowered = rel.lower()
    name = Path(lowered).name
    if name in CI_PIPELINE_NAMES or CI_PIPELINE_ENV_RE.match(name):
        return EDIT_CI_PIPELINE
    if any(lowered.startswith(prefix) for prefix in CI_PIPELINE_PREFIXES):
        return EDIT_CI_PIPELINE
    if lowered.endswith(CI_PIPELINE_SUFFIXES):
        return EDIT_CI_PIPELINE
    return EDIT_CODEBASE


def gate_type(text: str | None) -> str | None:
    blob = (text or "").lower()
    if not blob:
        return None
    for kind, markers in GATE_TYPE_MARKERS:
        if any(marker in blob for marker in markers):
            return kind
    return None


def ownership_hint(finding: dict[str, Any]) -> str:
    return edit_axis(finding.get("file") or finding.get("path"))


def severity_hint(finding: dict[str, Any], required_checks: set[str] | None = None) -> str | None:
    """Deterministic severity only. Review 'actionable vs discussion' stays prose."""
    required = {item.lower() for item in (required_checks or set())}
    source = str(finding.get("source") or "")
    gate = str(finding.get("gate") or finding.get("check") or "")
    if source == "ci":
        if gate and gate.lower() in required:
            return "blocking"
        return "actionable"
    login = str(finding.get("author") or "")
    if is_code_review_agent(login):
        label = str(finding.get("severity_label") or finding.get("severity") or "").lower()
        if label in {"error", "warning"}:
            return "actionable"
        if label == "note":
            return "discussion"
        return "actionable"
    return None


def discover_gate_registry(cwd: Path | None = None) -> dict[str, Any]:
    root = Path(cwd or Path.cwd())
    makefile = (root / "Makefile").is_file() or (root / "Makefile.am").is_file()
    leftover: list[str] = []
    if not makefile:
        workflows = root / ".github" / "workflows"
        if workflows.is_dir():
            leftover = sorted(
                str(path.relative_to(root))
                for path in (*workflows.glob("*.yml"), *workflows.glob("*.yaml"))
            )
    return {
        "makefile": makefile,
        "public": {
            "verify": VERIFY_COMMAND,
            "publish": PUBLISH_IN_SCOPE,
            "publish_scope_expansion": PUBLISH_SCOPE_EXPANSION,
            "improve": IMPROVE_COMMAND,
        },
        "leftover_workflow_run": leftover if not makefile else [],
    }


def validated_output(value: str, cwd: Path | None = None) -> Path:
    base = (cwd or Path.cwd()).resolve()
    resolved = (base / value).resolve()
    if resolved != base and base not in resolved.parents:
        raise SystemExit("BLOCKED: --output must stay within the working directory")
    return resolved


def validate_gate_registry(registry: dict[str, Any] | None) -> list[str]:
    errors: list[str] = []
    if not isinstance(registry, dict):
        return ["gate_registry missing"]
    public = registry.get("public") or {}
    if public.get("verify") != VERIFY_COMMAND:
        errors.append(f"verify must be {VERIFY_COMMAND!r}")
    if public.get("publish") not in PUBLISH_COMMANDS:
        errors.append(f"publish must be one of {list(PUBLISH_COMMANDS)!r}")
    if "publish_scope_expansion" in public and (
        public["publish_scope_expansion"] != PUBLISH_SCOPE_EXPANSION
    ):
        errors.append(f"publish_scope_expansion must be {PUBLISH_SCOPE_EXPANSION!r}")
    leftover = registry.get("leftover_workflow_run") or []
    if registry.get("makefile") and leftover:
        errors.append("leftover_workflow_run must be empty when Makefile exists")
    return errors


def validate_plan(plan: dict[str, Any], findings: list[dict[str, Any]] | None = None) -> list[str]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        return ["plan is not an object"]
    body = plan.get("remediation_plan") if isinstance(plan.get("remediation_plan"), dict) else plan
    board = body.get("board")
    if board not in BOARD_VALUES:
        errors.append(f"board must be one of {sorted(BOARD_VALUES)}")
    if not str(body.get("board_reason") or "").strip():
        errors.append("board_reason missing")
    if board == "leftover" and not str(body.get("board_declaration") or "").strip():
        errors.append("leftover requires board_declaration")
    head = str(body.get("head_sha") or "")
    if head and not re.fullmatch(r"[0-9a-f]{40}", head):
        errors.append("head_sha must be 40-char hex when present")

    planned = body.get("findings")
    if not isinstance(planned, list):
        errors.append("findings must be a list")
        planned = []
    seen: set[str] = set()
    for item in planned:
        if not isinstance(item, dict):
            errors.append("finding is not an object")
            continue
        fid = str(item.get("id") or "")
        if not fid:
            errors.append("finding missing id")
        elif fid in seen:
            errors.append(f"duplicate finding id {fid}")
        seen.add(fid)
        if "board" in item:
            errors.append(f"{fid or '?'} must not carry a board field")
        for field in PLAN_FINDING_REQUIRED:
            if not str(item.get(field) or "").strip():
                errors.append(f"{fid or '?'} missing {field}")
        ownership = item.get("ownership")
        if ownership and ownership not in EDIT_CLASSES:
            errors.append(f"{fid} invalid ownership {ownership!r}")
        disposition = item.get("disposition")
        if disposition and disposition not in DISPOSITIONS:
            errors.append(f"{fid} invalid disposition {disposition!r}")
        if disposition == "fix":
            confidence = item.get("confidence")
            if confidence not in {"high", "medium"}:
                errors.append(f"{fid} disposition=fix requires confidence high|medium")
            if str(item.get("root_cause") or "") in {"", "Unknown"}:
                errors.append(f"{fid} disposition=fix requires a verified root_cause")

    clusters = body.get("clusters") or []
    if not isinstance(clusters, list):
        errors.append("clusters must be a list")
        clusters = []
    clustered: set[str] = set()
    for cluster in clusters:
        if not isinstance(cluster, dict):
            errors.append("cluster is not an object")
            continue
        ids = cluster.get("finding_ids") or []
        clustered.update(str(x) for x in ids)
        if any(str(x) for x in ids) and not (cluster.get("files") and cluster.get("action")):
            errors.append(f"cluster {cluster.get('id')!r} needs files + action")
    for item in planned:
        if isinstance(item, dict) and item.get("disposition") == "fix":
            fid = str(item.get("id") or "")
            if fid and fid not in clustered:
                errors.append(f"{fid} disposition=fix is not in a cluster")

    verify = body.get("verify") or {}
    targets = verify.get("makefile_targets") or []
    if VERIFY_TARGET not in targets:
        errors.append(f"verify.makefile_targets must include {VERIFY_TARGET}")
    policy = body.get("commit_policy") or {}
    if policy.get("commits") != 1:
        errors.append("commit_policy.commits must be 1")
    if policy.get("publish") not in PUBLISH_COMMANDS:
        errors.append(f"commit_policy.publish must be one of {list(PUBLISH_COMMANDS)!r}")
    if policy.get("no_verify") is True:
        errors.append("commit_policy.no_verify must be false")

    if findings is not None:
        ingested = {
            str(item.get("id")) for item in findings if isinstance(item, dict) and item.get("id")
        }
        missing = ingested - seen
        extra = seen - ingested
        if missing:
            errors.append(f"plan missing ingested ids: {sorted(missing)}")
        if extra:
            errors.append(f"plan has ids not in ingest: {sorted(extra)}")
        cycle = int(body.get("cycle") or 1)
        prior_ids = {str(x) for x in (body.get("cycle1_ingest_ids") or []) if x}
        if not prior_ids:
            prior_ids = {
                str(item.get("id"))
                for item in (body.get("cycle1_ingest") or [])
                if isinstance(item, dict) and item.get("id")
            }
        # A later cycle may rediagnose a recurring id at a new verified head
        # when the evidence changed. A blind duplicate against unchanged
        # evidence stays rejected.
        stale: set[str] = set()
        if cycle >= 2:
            prior_head = str(body.get("cycle1_head_sha") or body.get("prior_head_sha") or "")
            current_head = str(body.get("head_sha") or "")
            prior_evidence = body.get("cycle1_evidence") or {}
            planned_by_id = {
                str(item.get("id")): item for item in planned if isinstance(item, dict)
            }
            for fid in ingested & prior_ids:
                evidence_now = str((planned_by_id.get(fid) or {}).get("evidence") or "")
                prior_ev = ""
                if isinstance(prior_evidence, dict):
                    prior_ev = str(prior_evidence.get(fid) or "")
                new_head = bool(prior_head and current_head and prior_head != current_head)
                fresh = bool(evidence_now) and evidence_now != prior_ev
                if new_head and fresh:
                    continue
                stale.add(fid)
        if stale:
            errors.append(f"cycle 2 rejected: finding ids existed at plan time: {sorted(stale)}")
    return errors


#: Commit-message markers that make GitHub run no workflow for a push or for the
#: pull request whose head carries them. A remediation commit must never carry one:
#: quoting a direct-delivery subject in a message once left a PR's head with no CI
#: at all (l9-ci-core #680, 2026-12-18).
CI_SKIP_MARKERS = re.compile(
    r"\[(?:skip ci|ci skip|no ci|skip actions|actions skip)\]|\*\*\*NO_CI\*\*\*",
    re.IGNORECASE,
)


def defuse_ci_skip(text: str) -> str:
    """``text`` with every CI skip marker made inert (``[skip ci]`` -> ``(skip ci)``)."""
    return CI_SKIP_MARKERS.sub(lambda m: "(" + m.group(0).strip("[]*").strip() + ")", text)


#: Paths a remediation never patches, whatever their edit axis: the secret plane
#: and review ownership. ``CI_PIPELINE`` paths (workflows, actions) are remediable
#: code (CANONICAL_LAW §6.2.24, ADR-0060); ``edit_axis`` still names them, so a
#: plan can say what kind of file it touches. Keep aligned with
#: ``pr_fleet.FORBIDDEN_PATHS``.
NEVER_PATCH_PREFIXES = (".github/codeowners", "ops/secrets/")


def may_patch(path: str | None) -> bool:
    """Whether a remediation may change ``path`` (CANONICAL_LAW §6.2.24)."""
    rel = _normalize_path(path)
    if not rel:
        return False
    lowered = rel.lower()
    name = Path(lowered).name
    if name in CI_PIPELINE_NAMES or CI_PIPELINE_ENV_RE.match(name):
        return False
    if lowered.endswith(CI_PIPELINE_SUFFIXES):
        return False
    return not any(lowered.startswith(prefix) for prefix in NEVER_PATCH_PREFIXES)


def cycle_trailer(repo: str, pr: int | str, cycle: int | str) -> str:
    """The trailer line the one remediation commit of ``repo#pr`` cycle N carries."""
    return f"{CYCLE_TRAILER_KEY}: {repo}#{int(pr)}/cycle-{int(cycle)}"


def _commit_fields(item: Any) -> tuple[str, str, list[str]]:
    """(sha, message, parent shas) from a REST pulls/{n}/commits item or a flat record."""
    if not isinstance(item, dict):
        return "", "", []
    sha = str(item.get("sha") or "")
    commit = item.get("commit") if isinstance(item.get("commit"), dict) else {}
    message = str(item.get("message") or commit.get("message") or "")
    parents: list[str] = []
    for parent in item.get("parents") or []:
        value = parent.get("sha") if isinstance(parent, dict) else parent
        if value:
            parents.append(str(value))
    return sha, message, parents


def cycle_carriers(commits: list[Any], trailer: str) -> list[str]:
    """Shas of the commits whose message carries ``trailer`` as a whole line."""
    out: list[str] = []
    for item in commits:
        sha, message, _ = _commit_fields(item)
        if any(line.strip() == trailer for line in message.splitlines()):
            out.append(sha)
    return out


def _writer_on(item: tuple[str, list[str]] | None, commit_sha: str) -> bool:
    if item is None:
        return False
    message, parents = item
    subject = message.splitlines()[0].strip() if message else ""
    return subject == GATE_WRITER_SUBJECT and parents == [commit_sha]


def _commit_index(commits: list[Any]) -> dict[str, tuple[str, list[str]]]:
    index: dict[str, tuple[str, list[str]]] = {}
    for item in commits:
        sha, message, parents = _commit_fields(item)
        if sha:
            index[sha] = (message, parents)
    return index


def _base_line(
    sha: str, head_before: str, index: dict[str, tuple[str, list[str]]]
) -> list[str] | None:
    """Merges from the base stacked on ``head_before`` that end at ``sha``, newest first.

    ``[]`` when ``sha`` is ``head_before`` itself; ``None`` when any commit on the way
    is not a two-parent merge whose second parent is outside the PR (the shape GitHub's
    update-branch writes onto the pre-cycle head)."""
    merges: list[str] = []
    current = sha
    for _ in range(len(index) + 1):
        if current == head_before:
            return merges
        item = index.get(current)
        if item is None:
            return None
        _, parents = item
        if len(parents) != 2 or parents[1] in index:
            return None
        merges.append(current)
        current = parents[0]
    return None


def base_merge_plan(
    commit_sha: str, live_head: str, commits: list[Any], head_before: str = ""
) -> list[dict[str, Any]] | None:
    """The merges that sit between the cycle commit and the live head, as a plan.

    Walks first parents from ``live_head`` down to the cycle commit (or the one gate
    writer-rewrite commit on top of it). ``commits`` is GitHub's ``pulls/{n}/commits``
    list, which holds exactly the commits reachable from the head and not from the
    base, so a parent absent from it is reachable from the base. Each commit passed
    must be a two-parent merge of one of two kinds:

    - ``base``: its second parent is outside the PR, so it brought the base in
      (update-branch, or ``git merge origin/<base>``);
    - ``join``: its second parent is a line of ``base`` merges stacked on the
      receipt's ``head_before`` (an update-branch pushed while the lane worked, joined
      by ``make pr``'s push recovery). That line's merges are listed too, as ``base``.

    Returns one entry per merge, ``{"sha", "kind", "side"}`` (``side`` lists a join's
    line merges), or ``None`` for any other shape. ``[]`` when the head is the cycle
    commit or the writer commit. Structural only: :func:`published_head_matches` also
    requires each merge's file evidence."""
    index = _commit_index(commits)
    plan: list[dict[str, Any]] = []
    current = live_head
    for _ in range(len(index) + 1):
        if current == commit_sha or _writer_on(index.get(current), commit_sha):
            return plan
        item = index.get(current)
        if item is None:
            return None
        _, parents = item
        if len(parents) != 2:
            return None
        if parents[1] not in index:
            plan.append({"sha": current, "kind": "base", "side": []})
        else:
            side = _base_line(parents[1], head_before, index) if head_before else None
            if side is None:
                return None
            plan.append({"sha": current, "kind": "join", "side": side})
            plan.extend({"sha": sha, "kind": "base", "side": []} for sha in side)
        current = parents[0]
    return None


def base_merge_chain(
    commit_sha: str, live_head: str, commits: list[Any], head_before: str = ""
) -> list[str] | None:
    """The shas of :func:`base_merge_plan`, or ``None`` for any other shape."""
    plan = base_merge_plan(commit_sha, live_head, commits, head_before)
    return None if plan is None else [entry["sha"] for entry in plan]


def _paths(evidence: Any, key: str) -> set[str] | None:
    value = evidence.get(key) if isinstance(evidence, dict) else None
    return {str(p) for p in value} if isinstance(value, list) else None


def published_head_matches(
    commit_sha: str,
    live_head: str,
    commits: list[Any],
    merge_files: dict[str, dict[str, Any]] | None = None,
    head_before: str = "",
) -> bool:
    """True when the live head is the cycle commit, the one gate writer-rewrite commit
    `make pr` may add directly on top of it, or either of those followed only by the
    merges :func:`base_merge_plan` admits (a catch-up after the push).

    Each merge needs file evidence in ``merge_files``: ``{sha: {"changed": [...],
    "base_changed": [...]}}``. ``changed`` is what the merge changed against its first
    parent. For a ``base`` merge, ``base_changed`` is what the base changed since the
    merge base (``compare/{first}...{second}``) and ``changed`` must sit inside it. A
    ``join`` merge may change only files its side line's ``base`` merges brought in
    (the union of their ``base_changed``). So no merge carries the PR's own edits.
    Without that evidence a merge is refused, as before. Nothing else is accepted."""
    plan = base_merge_plan(commit_sha, live_head, commits, head_before)
    if plan is None:
        return False
    files = merge_files or {}
    for entry in plan:
        changed = _paths(files.get(entry["sha"]), "changed")
        if changed is None:
            return False
        if entry["kind"] == "base":
            allowed = _paths(files.get(entry["sha"]), "base_changed")
            if allowed is None:
                return False
        else:
            allowed = set()
            for sha in entry["side"]:
                side = _paths(files.get(sha), "base_changed")
                if side is None:
                    return False
                allowed |= side
        if not changed <= allowed:
            return False
    return True


def validate_cycle_receipt(cycle_receipt: Any) -> list[str]:
    """Shape of the receipt publish_cycle.py writes. Observational."""
    if not isinstance(cycle_receipt, dict):
        return ["cycle receipt missing (.l9/pr/cycle-{pr}.json from publish_cycle.py)"]
    errors: list[str] = []
    if cycle_receipt.get("schema") != CYCLE_RECEIPT_SCHEMA:
        errors.append(f"cycle receipt schema must be {CYCLE_RECEIPT_SCHEMA!r}")
    if not re.fullmatch(r"[^/\s]+/[^/\s]+", str(cycle_receipt.get("repo") or "")):
        errors.append("cycle receipt repo must be owner/name")
    for key in ("pr", "cycle"):
        try:
            if int(cycle_receipt.get(key)) < 1:
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f"cycle receipt {key} must be a positive integer")
    for key in ("commit_sha", "head_before"):
        if not re.fullmatch(r"[0-9a-f]{40}", str(cycle_receipt.get(key) or "")):
            errors.append(f"cycle receipt {key} must be 40-char hex")
    if cycle_receipt.get("publish") not in PUBLISH_COMMANDS:
        errors.append(f"cycle receipt publish must be one of {list(PUBLISH_COMMANDS)!r}")
    if not isinstance(cycle_receipt.get("fix_ids"), list):
        errors.append("cycle receipt fix_ids must be a list")
    return errors


def validate_cycle_publish(
    cycle_receipt: Any,
    *,
    live_head: str,
    pr_commits: Any,
    merge_files: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """Gate E: one remediation commit, one publish, judged on the PR as GitHub serves it.

    ``pr_commits`` is the PR's commit list (REST ``pulls/{n}/commits``). Exactly one
    commit carries this cycle's trailer, it is the receipt's ``commit_sha``, and the live
    head is that commit or the gate writer-rewrite commit on top of it, optionally
    followed by merges from the base proven by ``merge_files`` (see
    :func:`published_head_matches`). Merge and regen
    commits elsewhere on the branch are not this gate's business. Observational: reads,
    never repairs (L9-VALIDATION-001).
    """
    errors = validate_cycle_receipt(cycle_receipt)
    if errors:
        return errors
    assert isinstance(cycle_receipt, dict)
    if not re.fullmatch(r"[0-9a-f]{40}", live_head):
        return ["Gate E requires the live head (40-char hex)"]
    if not isinstance(pr_commits, list) or not pr_commits:
        return ["Gate E requires the PR's commit list (REST pulls/{n}/commits)"]
    commit_sha = str(cycle_receipt["commit_sha"])
    trailer = cycle_trailer(cycle_receipt["repo"], cycle_receipt["pr"], cycle_receipt["cycle"])
    carriers = cycle_carriers(pr_commits, trailer)
    if len(carriers) != 1:
        errors.append(
            f"Gate E requires exactly one commit carrying {trailer!r}; got {len(carriers)}"
        )
    elif carriers[0] != commit_sha:
        errors.append(
            "Gate E: the commit carrying this cycle's trailer is not the receipt's commit_sha"
        )
    head_before = str(cycle_receipt["head_before"])
    if not published_head_matches(commit_sha, live_head, pr_commits, merge_files, head_before):
        errors.append(
            "Gate E: live head is neither the cycle commit nor the gate writer-rewrite "
            "commit on top of it, nor either followed only by merges from the base "
            "(directly, or joined from update-branch merges on head_before) "
            "(not pushed yet, or another commit followed)"
        )
    return errors


def _classified_counts(receipt: dict[str, Any]) -> dict[str, int]:
    classified = receipt.get("classified_findings") or {}
    if all(isinstance(classified.get(key), list) for key in SEVERITIES):
        return {key: len(classified.get(key) or []) for key in SEVERITIES} | {
            "total": sum(len(classified.get(key) or []) for key in SEVERITIES)
        }
    return {key: int(classified.get(key) or 0) for key in (*SEVERITIES, "total")}


def validate_gate(
    gate: str,
    receipt: dict[str, Any],
    *,
    plan: dict[str, Any] | None = None,
    findings: list[dict[str, Any]] | None = None,
) -> list[str]:
    letter = gate.strip().upper()
    if letter not in {"A", "B", "C", "D", "E", "F"}:
        return [f"unknown gate {gate!r}"]
    if not isinstance(receipt, dict):
        return ["gate receipt is not an object"]
    errors: list[str] = []
    if letter == "A":
        errors.extend(validate_gate_registry(receipt.get("gate_registry")))
        blob = str(receipt.get("cached_verbs") or "")
        for verb in FORBIDDEN_VERIFY:
            if re.search(r"(?:^|[\s;|&])" + re.escape(verb) + r"(?:\s|$)", blob):
                errors.append(f"cached ceremony verb {verb!r}")
    elif letter == "B":
        if plan is None:
            errors.append("Gate B requires a plan")
        else:
            errors.extend(validate_plan(plan, findings))
        counts = _classified_counts(receipt)
        if "total" not in (receipt.get("classified_findings") or {}) and counts["total"] == 0:
            if findings:
                errors.append("classified_findings.total missing")
        execution = receipt.get("execution_plan") or {}
        if not isinstance(execution, dict):
            errors.append("execution_plan missing")
        else:
            cycle = [str(item) for item in (execution.get("cycle_scope") or [])]
            plan_findings = []
            if isinstance(plan, dict):
                plan_findings = list(plan.get("findings") or [])
            fix_ids = [
                str(item.get("id") or "")
                for item in plan_findings
                if str(item.get("disposition") or "").lower() == "fix"
            ]
            if any(fix_ids) and not cycle:
                errors.append("Gate B cycle_scope empty while disposition:fix findings exist")
            missing = [item for item in fix_ids if item and item not in cycle]
            if missing:
                errors.append("Gate B cycle_scope omits fix ids: " + ",".join(missing))
        if receipt.get("worktree_dirty") is not False:
            errors.append("Gate B requires worktree_dirty: false")
    elif letter == "C":
        cycle = list((receipt.get("execution_plan") or {}).get("cycle_scope") or [])
        has_fix = bool(receipt.get("has_fix") or cycle)
        diff = str(receipt.get("diff_stat") or "")
        if has_fix and not diff.strip():
            errors.append("Gate C: empty diff while fix items remain")
    elif letter == "D":
        # Local verify is the `make pr` gate. Its PASS receipt binds the head it judged;
        # nothing the agent reports about its own run counts here.
        gate = receipt.get("gate_receipt")
        candidate = str(receipt.get("candidate_sha") or receipt.get("head_sha") or "")
        if not isinstance(gate, dict):
            errors.append("Gate D requires the make pr gate receipt (.l9/pr/gate-receipt.json)")
        else:
            if gate.get("schema") != GATE_RECEIPT_SCHEMA:
                errors.append(f"Gate D gate receipt schema must be {GATE_RECEIPT_SCHEMA!r}")
            judged = str(gate.get("head_sha") or "")
            if not re.fullmatch(r"[0-9a-f]{40}", judged):
                errors.append("Gate D gate receipt names no head_sha it judged")
            elif not re.fullmatch(r"[0-9a-f]{40}", candidate):
                errors.append("Gate D requires candidate_sha bound to the published head")
            elif judged != candidate:
                errors.append("Gate D gate receipt head_sha does not match candidate_sha")
    elif letter == "E":
        errors.extend(
            validate_cycle_publish(
                receipt.get("cycle_receipt"),
                live_head=str(receipt.get("live_head") or ""),
                pr_commits=receipt.get("pr_commits"),
            )
        )
    elif letter == "F":
        record = receipt.get("reply_record") or {}

        def _thread_count(key: str, missing: int) -> int:
            if key not in record or record.get(key) is None or record.get(key) == "":
                return missing
            return int(record.get(key))

        if (
            "threads_total" not in record
            or record.get("threads_total") is None
            or record.get("threads_total") == ""
        ):
            errors.append("threads_total is required")
            total = None
        else:
            total = int(record.get("threads_total"))
        replied = _thread_count("threads_replied", -1)
        resolved = _thread_count("threads_resolved", -1)
        if total is not None and replied != total:
            errors.append("threads_replied must equal threads_total")
        if total is not None and resolved != total:
            errors.append("threads_resolved must equal threads_total")
        if total is not None and total > 0 and record.get("batch_summary_posted") is not True:
            errors.append("batch_summary_posted must be true")
    return errors


def render_issue_body(
    *,
    klass: str,
    repo: str,
    pr: int,
    head: str,
    best_effort: str,
    why: str,
) -> str:
    return (
        "## Handoff from l9-pr-remediation\n\n"
        f"- **class:** {klass}\n"
        f"- **repo:** {repo}\n"
        f"- **pr:** #{pr}\n"
        f"- **head:** {head}\n"
        f"- **best-effort:** {best_effort}\n"
        f"- **why above paygrade:** {why}\n"
        "- **downstream:** l9-issue-remediation\n\n"
        "The issue pack may return PRs it created to the PR remediator; "
        "HUMAN, EXTERNAL, and CI_PIPELINE leftovers stay open and reported.\n"
    )


def _scanner_items(source: str, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    if source in {"sonar", "sonarcloud"}:
        return list(snapshot.get("issues") or [])
    if source == "semgrep":
        return list(snapshot.get("findings") or [])
    if source == "codeql":
        return list(snapshot.get("open_alerts") or snapshot.get("alerts") or [])
    if source == "debt":
        return [
            gate
            for gate in (snapshot.get("gates") or [])
            if isinstance(gate, dict) and gate.get("status") in {"FAIL", "FALSE_PASS", "ERROR"}
        ]
    return []


def normalize_scanner_findings(source: str, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    items = _scanner_items(source, snapshot)
    out: list[dict[str, Any]] = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        path = (
            item.get("path")
            or item.get("file")
            or item.get("component")
            or (item.get("textRange") or {}).get("path")
        )
        if source in {"sonar", "sonarcloud"} and isinstance(path, str) and ":" in path:
            path = path.split(":", 1)[-1]
        line = (
            item.get("line")
            or item.get("start_line")
            or (item.get("textRange") or {}).get("startLine")
        )
        message = str(item.get("message") or item.get("rule_name") or item.get("id") or source)
        native = (
            item.get("key")
            or item.get("alert_number")
            or item.get("number")
            or item.get("id")
            or item.get("fingerprint")
            or item.get("rule_id")
        )
        finding = {
            "id": (
                f"{source}-{native}"
                if native not in (None, "")
                else f"{source}-{path}-{line}-{message}"
            ),
            "source": ledger_source(author=str(source), kind=source),
            "author": source,
            "reviewer_class": REVIEWER_BOT,
            "file": path,
            "line": line,
            "message": message,
            "gate": None,
            "surface": "scanner",
            "local_verify_command": VERIFY_COMMAND,
            "raw": message,
            "ownership_hint": edit_axis(path if isinstance(path, str) else None),
            "severity_hint": None,
        }
        out.append(finding)
    return out


def normalize_audit_findings(
    handoff: dict[str, Any], pr: int, head_sha: str | None = None
) -> list[dict[str, Any]]:
    """Same-head mutation_eligible work units for one PR. No disposition."""
    if head_sha:
        bound = ""
        for binding in handoff.get("pr_bindings") or []:
            if not isinstance(binding, dict):
                continue
            raw = binding.get("pr_number")
            if raw is None:
                raw = binding.get("number", binding.get("pr"))
            try:
                if int(raw) != pr:
                    continue
            except (TypeError, ValueError):
                continue
            bound = str(binding.get("head_sha") or binding.get("source_head_sha") or "")
            break
        if not bound or bound != head_sha:
            return []
    out: list[dict[str, Any]] = []
    for index, unit in enumerate(handoff.get("work_units") or [], start=1):
        if not isinstance(unit, dict) or not unit.get("mutation_eligible"):
            continue
        affected: list[int] = []
        for raw in unit.get("affected_prs") or []:
            try:
                affected.append(int(raw))
            except (TypeError, ValueError):
                continue
        if pr not in affected:
            continue
        surfaces = [str(p) for p in (unit.get("write_surfaces") or []) if p]
        path = surfaces[0] if surfaces else None
        finding_id = str(unit.get("finding_id") or f"audit-{index}")
        message = str(
            unit.get("observed_behavior")
            or unit.get("proof_of_mismatch")
            or unit.get("expected_behavior")
            or finding_id
        )
        out.append(
            {
                "id": finding_id,
                "source": ledger_source(author="l9-pr-audit", kind="audit"),
                "author": "l9-pr-audit",
                "reviewer_class": REVIEWER_BOT,
                "file": path,
                "line": None,
                "message": message,
                "gate": None,
                "surface": "audit",
                "local_verify_command": VERIFY_COMMAND,
                "raw": message,
                "ownership_hint": edit_axis(path),
                "severity_hint": unit.get("severity"),
                "write_surfaces": surfaces,
            }
        )
    return out


def _carry_review_identity(winner: dict[str, Any], loser: dict[str, Any]) -> dict[str, Any]:
    if not winner.get("thread_id") and loser.get("thread_id"):
        winner["thread_id"] = loser["thread_id"]
    extras = list(winner.get("also_authors") or [])
    other = loser.get("author")
    if other and other != winner.get("author") and other not in extras:
        extras.append(other)
    if extras:
        winner["also_authors"] = extras
    return winner


def merge_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep distinct findings, including those that share a file and line.

    Collapse only an exact duplicate identity. Carry every thread and comment
    identity on the surviving record.
    """
    merged: list[dict[str, Any]] = []
    index: dict[str, int] = {}
    for finding in findings:
        fid = str(finding.get("id") or "")
        if fid and fid in index:
            existing = merged[index[fid]]
            _carry_review_identity(existing, finding)
            if not existing.get("comment_id") and finding.get("comment_id"):
                existing["comment_id"] = finding["comment_id"]
            continue
        if fid:
            index[fid] = len(merged)
        merged.append(finding)
    return merged

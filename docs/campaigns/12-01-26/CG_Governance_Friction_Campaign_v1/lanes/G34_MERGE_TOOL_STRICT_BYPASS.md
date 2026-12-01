# Lane G34: `stack_safe_merge.py --run` must honour the base branch's rules when the credential can bypass them

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G34` (MERGE_TOOL_STRICT_BYPASS), red-first
  (CTO ASSIGN G34-SPEC, 2026-12-01).
- Spec and failing test by the auditor (lane-g). The builder (per CTO) writes the fix; the auditor
  does not. The builder does not edit the test.
- Base: `main` @ `78cc3748d25bda2a8ce17b1c018e36844660ab08`. Write: `Quantum-L9/Cursor-Governance` only, the
  paths under BUILDER WRITE PATHS.

## FINDING

- Ruleset `main-protection` (id 20855699, enforcement `active`) on `main` requires strict
  up-to-date status checks for `Lint and Type Check`, `Test Suite`, `Root-file append-only gate`,
  `governance-self-check` and `repo-hygiene`, and `required_review_thread_resolution: true`.
  Organization ruleset 21895545 requires `Analyze (central Core)` without the strict policy, and a
  `workflows` rule (`.github/workflows/org-ci.yml`). There is no classic branch protection
  (`GET repos/Quantum-L9/Cursor-Governance/branches/main/protection` → `404 Branch not protected`).
  Read over REST on 2026-12-01 (`GET repos/Quantum-L9/Cursor-Governance/rules/branches/main`,
  `GET …/rulesets/20855699`).
- `GET …/rulesets/20855699` reports `current_user_can_bypass: "always"` for this environment's
  credential (bypass actor `EnterpriseOwner`, mode `always`).
- Per the master: `ops/autonomy/stack_safe_merge.py --run` merged #1281 and #1278 while each was
  `mergeable_state=behind`, and GitHub accepted both through the bypass. The auditor did not
  re-verify the historical `mergeable_state` (GitHub does not keep it); the rules and bypass right
  above are verified.
- Cause in code (`main` @ `78cc3748`): `main()` checks dead base, authorization, live head and merge
  queue, then calls `_execute()`, which issues `PUT …/pulls/{n}/merge` with `sha`. Nothing reads
  `required_status_checks`, the strict policy or `required_review_thread_resolution`. The module
  docstring says "Failing required checks stay GitHub's refusal", which is false for a credential
  that can bypass: GitHub does not refuse.

## OBJECTIVE

Before any merge transport, `--run` refuses a PR that a **non-bypassing** actor could not merge under
the base branch's rules. At minimum:

- (a) **strict up-to-date:** `mergeable_state` is `behind` and any applicable rule requires strict
  up-to-date status checks (ruleset `strict_required_status_checks_policy: true`, or classic
  `required_status_checks.strict: true`);
- (b) **required contexts:** any required status context (union over every applicable ruleset rule
  and classic protection, strict or not) is absent, pending, or not `success` at the exact bound
  head (`--head-sha`), reading check runs and commit statuses;
- (c) **thread resolution:** the rules require review-thread resolution (ruleset
  `required_review_thread_resolution`, or classic `required_conversation_resolution.enabled`) and
  the PR has an unresolved review thread.

Further rules:

- The refusal prints a `MERGE_PENDING` record naming the unmet rule (the word `behind`, the context
  name, `thread`, or `rules` for unreadable) and exits `MERGE_PENDING_EXIT`. It does not call any
  merge transport (REST `PUT …/merge`, `gh pr merge`, auto-merge, a GraphQL merge mutation).
- The refusal is identical whatever bypass right the credential holds. The check must not read or
  branch on `current_user_can_bypass` or bypass actors.
- No override flag, no environment opt-out.
- Read the rules from `GET repos/{o}/{r}/rules/branches/{base}`, and classic protection from
  `GET repos/{o}/{r}/branches/{base}/protection`. A `404 Branch not protected` means no classic
  protection. Any other failure on either read, or on the status, check-run or thread reads that a
  rule makes necessary, refuses (fail closed) and says the rules could not be read.
- Placement: after authorization and the live-head recheck, before the merge-queue hand-off and
  before `_execute()`. Whether the queue path also runs the check is the builder's choice; state it
  in the PR.
- GitHub reads go through the module's existing REST helper (`_gh_rest_json`, i.e. the `gh`
  executable). Review threads may be read with `GET …/pulls/{n}/ccr/review_threads` (`resolved`
  field) or the GraphQL `reviewThreads { nodes { isResolved } }` query; the test serves both.

### Offline probe mode (binding, from the auditor's prototype)

`tests/ops/autonomy/test_stack_safe_merge.py` and `test_stack_safe_merge_queue.py` drive `--run`
offline through `L9_STACK_PROBE_FILE`, with no `gh` reads. A check that always reads live rules
breaks 17 of their tests (prototype, below). Those files are read-only for this lane and must stay
green. So: when `L9_STACK_PROBE_FILE` supplies an entry for the PR, the rules check reads its inputs
from that entry (for example `branch_rules`, `mergeable_state`, `required_statuses`, `threads`), and
an entry that declares no branch rules is treated as a branch with no rules. With no probe file the
check reads GitHub, as the new test requires. Name the probe fields in the PR.

## TEST (verbatim: create `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py`)

As in G31 and G33, the red test is carried verbatim in this spec (a red test cannot pass the
`make pr` gate on its own). The builder creates the file byte-for-byte from the block below and
never edits it; the auditor diffs it against this block at the builder's head. Seam: a fake `gh` executable on
`PATH` that serves every REST GET and the GraphQL thread query from a fixture modelled on the live
rules above, and logs every invocation; authorization, the stack probe and `long_lived_head` are
patched at their existing module seams. No probe file is set.

| Case | Expectation |
|---|---|
| `test_behind_pr_under_a_strict_rule_is_refused` | `behind` + strict rule → MERGE_PENDING naming `behind`; no merge transport |
| `test_refusal_is_identical_whatever_bypass_right_the_credential_holds` | `current_user_can_bypass` `always` vs `never` → both refused, identical exit and output |
| `test_required_context_pending_is_refused` | `Test Suite` `in_progress` → refused naming it |
| `test_required_context_absent_is_refused` | `Test Suite` has no run or status → refused naming it |
| `test_required_non_strict_context_failed_is_refused` | `Analyze (central Core)` (non-strict rule) `failure` → refused naming it |
| `test_unresolved_threads_under_the_thread_rule_are_refused` | 2 unresolved threads → refused naming `thread` |
| `test_unreadable_rules_are_refused[branch-rules-endpoint-fails]` | rules endpoint HTTP 502 → refused naming `rules` |
| `test_unreadable_rules_are_refused[classic-protection-endpoint-forbidden]` | classic protection HTTP 403 (not 404) → refused naming `rules` |
| `test_clean_pr_merges` | every rule met → exactly one merge transport carrying the head sha; `MERGED` |
| `test_repository_with_no_strict_rule_is_unaffected` | non-strict rule only, head behind base, an unresolved thread (no thread rule), required context green → merges as today |

The file, verbatim:

```python
"""G34: ``stack_safe_merge.py --run`` honours base-branch rules a bypassing credential could skip.

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G34): ruleset ``main-protection``
on Cursor-Governance requires strict up-to-date status checks and review-thread
resolution, and the environment credential holds ``current_user_can_bypass=always``.
``stack_safe_merge.py --run`` merged #1281 and #1278 while each was
``mergeable_state=behind``; GitHub accepted both through the bypass.

Contract (lane spec ``lanes/G34_MERGE_TOOL_STRICT_BYPASS.md``): before any merge
transport is called, ``--run`` refuses a PR that a non-bypassing actor could not
merge under the base branch's rules, names the unmet rule, refuses the same way
whatever bypass right the credential holds, has no override flag, and refuses
when the rules cannot be read.

Seam: the ``gh`` executable itself. A fake ``gh`` on ``PATH`` answers every REST
GET and GraphQL read from a fixture, and records every invocation, so a merge
transport (REST ``PUT .../merge``, ``gh pr merge``, auto-merge, a GraphQL merge
mutation) is observable whichever helper issues it. Authorization and the stack
probe are patched at the module's existing seams (``authorization_status``,
``_stacked_children``, ``long_lived_head``); they are not under test here.
"""

from __future__ import annotations

import copy
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import stack_safe_merge  # noqa: E402

SLUG = "Quantum-L9/Fixture-Repo"
PR = "53"
SHA = "a" * 40
BASE_SHA = "b" * 40
MERGE_COMMIT = "e" * 40

STRICT_CONTEXTS = ["Lint and Type Check", "Test Suite"]
NON_STRICT_CONTEXTS = ["Analyze (central Core)"]

# The rule shapes GitHub returns from GET repos/{o}/{r}/rules/branches/{branch},
# modelled on Cursor-Governance main as read on 2026-12-01 (two rulesets: an
# organization one with a non-strict context, the repository one strict).
STRICT_RULES: list[dict[str, Any]] = [
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Organization",
        "ruleset_id": 2,
        "parameters": {
            "strict_required_status_checks_policy": False,
            "do_not_enforce_on_create": True,
            "required_status_checks": [{"context": c} for c in NON_STRICT_CONTEXTS],
        },
    },
    {"type": "deletion", "ruleset_source_type": "Repository", "ruleset_id": 1},
    {"type": "non_fast_forward", "ruleset_source_type": "Repository", "ruleset_id": 1},
    {
        "type": "pull_request",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "required_approving_review_count": 0,
            "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": False,
            "require_last_push_approval": False,
            "required_review_thread_resolution": True,
            "allowed_merge_methods": ["merge", "squash", "rebase"],
        },
    },
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "strict_required_status_checks_policy": True,
            "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": c} for c in STRICT_CONTEXTS],
        },
    },
]

#: A repository with a required check but no strict policy and no thread rule.
NON_STRICT_RULES: list[dict[str, Any]] = [
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "strict_required_status_checks_policy": False,
            "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": c} for c in NON_STRICT_CONTEXTS],
        },
    },
]

NOT_PROTECTED = {
    "__error__": {
        "stdout": json.dumps(
            {
                "message": "Branch not protected",
                "documentation_url": (
                    "https://docs.github.com/rest/branches/branch-protection#get-branch-protection"
                ),
                "status": "404",
            }
        ),
        "stderr": "gh: Branch not protected (HTTP 404)",
    }
}

FAKE_GH = r'''#!__PYTHON__
"""Fake gh for test_stack_safe_merge_strict_rules.py: fixture reads, recorded writes."""
import json
import os
import sys
import urllib.parse

ROUTES = os.environ["G34_FAKE_GH_ROUTES"]
LOG = os.environ["G34_FAKE_GH_LOG"]
STATE = os.environ["G34_FAKE_GH_STATE"]
VALUE_FLAGS = {"--method", "-X", "-f", "-F", "--field", "--raw-field", "-H", "--header",
               "--jq", "-q", "--input", "--template", "-t", "--hostname", "--cache",
               "--repo", "-R"}

args = sys.argv[1:]
with open(LOG, "a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\n")
with open(ROUTES, encoding="utf-8") as fh:
    routes = json.load(fh)
merged = os.path.exists(STATE)


def emit(value):
    sys.stdout.write(json.dumps(value))
    sys.exit(0)


def fail(stderr, stdout="", code=1):
    sys.stdout.write(stdout)
    sys.stderr.write(stderr + "\n")
    sys.exit(code)


def mark_merged():
    with open(STATE, "w", encoding="utf-8") as fh:
        fh.write("merged")


if args[:2] == ["pr", "merge"]:
    mark_merged()
    sys.exit(0)
if not args or args[0] != "api":
    fail("fake gh: unsupported command " + " ".join(args))

method = None
path = None
fields = []
has_jq = False
i = 1
while i < len(args):
    a = args[i]
    if a in VALUE_FLAGS:
        value = args[i + 1] if i + 1 < len(args) else ""
        if a in ("--method", "-X"):
            method = value.upper()
        elif a in ("-f", "-F", "--field", "--raw-field"):
            fields.append(value)
        elif a in ("--jq", "-q", "--template", "-t"):
            has_jq = True
        i += 2
        continue
    if a.startswith("-"):
        i += 1
        continue
    if path is None:
        path = a
    i += 1

if path is None:
    fail("fake gh: no path")
if method is None:
    method = "POST" if fields else "GET"
if has_jq:
    fail("fake gh: --jq/--template is not served by this fixture")

if path == "graphql":
    query = " ".join(f for f in fields if f.startswith("query="))
    if "mutation" in query:
        if "merge" in query.lower():
            mark_merged()
        emit({"data": {}})
    if "reviewThreads" in query:
        nodes = routes.get("__graphql_threads__", [])
        emit({"data": {"repository": {"pullRequest": {"reviewThreads": {
            "nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None},
            "totalCount": len(nodes)}}}}})
    emit({"data": {}})

if method != "GET":
    if method == "PUT" and path.rstrip("/").endswith("/merge"):
        mark_merged()
        emit({"merged": True, "sha": "__MERGE__", "message": "Pull Request successfully merged"})
    emit({})

parsed = urllib.parse.urlsplit(path.lstrip("/"))
bare = parsed.path.rstrip("/")
page = int((urllib.parse.parse_qs(parsed.query).get("page") or ["1"])[0])

if merged and bare in routes.get("__merged_overrides__", {}):
    value = routes["__merged_overrides__"][bare]
elif bare in routes:
    value = routes[bare]
else:
    prefixes = [k for k in routes if not k.startswith("__") and bare.startswith(k + "/")]
    if not prefixes:
        fail("gh: Not Found (HTTP 404)", json.dumps({"message": "Not Found", "status": "404"}))
    value = routes[max(prefixes, key=len)]

if isinstance(value, dict) and "__error__" in value:
    err = value["__error__"]
    fail(err.get("stderr", "gh: error"), err.get("stdout", ""))
if page > 1:
    if isinstance(value, list):
        value = []
    elif isinstance(value, dict):
        value = {k: ([] if isinstance(v, list) else v) for k, v in value.items()}
emit(value)
'''

MERGE_MARKERS = ("/merge", "auto_merge")


def _is_merge_transport(argv: list[str]) -> bool:
    """True for any call that merges or arms a merge, on any transport."""
    if argv[:2] == ["pr", "merge"]:
        return True
    if not argv or argv[0] != "api":
        return False
    joined = " ".join(argv)
    if "graphql" in argv:
        lowered = joined.lower()
        return "mutation" in lowered and "merge" in lowered
    methods = {argv[i + 1].upper() for i, a in enumerate(argv[:-1]) if a in ("--method", "-X")}
    writes = methods - {"GET"}
    return bool(writes) and any(marker in joined for marker in MERGE_MARKERS)


def _check_run(name: str, status: str = "completed", conclusion: str | None = "success") -> dict:
    return {
        "name": name,
        "head_sha": SHA,
        "status": status,
        "conclusion": conclusion if status == "completed" else None,
        "app": {"slug": "github-actions"},
    }


def _scenario(
    *,
    rules: Any = None,
    mergeable_state: str = "clean",
    behind_by: int = 0,
    runs: list[dict[str, Any]] | None = None,
    unresolved_threads: int = 0,
    protection: Any = None,
    can_bypass: str = "always",
) -> dict[str, Any]:
    """Every GitHub read the merge path may make, for one pull request on ``main``."""
    if rules is None:
        rules = STRICT_RULES
    if runs is None:
        runs = [_check_run(c) for c in [*NON_STRICT_CONTEXTS, *STRICT_CONTEXTS]]
    pull = {
        "number": int(PR),
        "state": "open",
        "draft": False,
        "merged": False,
        "merge_commit_sha": None,
        "mergeable": True,
        "mergeable_state": mergeable_state,
        "head": {"ref": "fix/leaf", "sha": SHA, "repo": {"full_name": SLUG}},
        "base": {"ref": "main", "sha": BASE_SHA, "repo": {"full_name": SLUG}},
    }
    merged_pull = {
        **copy.deepcopy(pull),
        "state": "closed",
        "merged": True,
        "merge_commit_sha": MERGE_COMMIT,
    }
    threads_rest = [
        {"path": "x.py", "line": n + 1, "resolved": False, "comment_ids": [1000 + n]}
        for n in range(unresolved_threads)
    ] + [{"path": "y.py", "line": 1, "resolved": True, "comment_ids": [999]}]
    threads_gql = [
        {
            "isResolved": False,
            "isOutdated": False,
            "path": "x.py",
            "line": n + 1,
            "comments": {"nodes": [{"databaseId": 1000 + n, "body": "fix this"}]},
        }
        for n in range(unresolved_threads)
    ] + [
        {
            "isResolved": True,
            "isOutdated": False,
            "path": "y.py",
            "line": 1,
            "comments": {"nodes": [{"databaseId": 999, "body": "done"}]},
        }
    ]
    comments = [
        {"id": 1000 + n, "body": "fix this", "path": "x.py", "user": {"login": "reviewer"}}
        for n in range(unresolved_threads)
    ] + [{"id": 999, "body": "done", "path": "y.py", "user": {"login": "reviewer"}}]
    ruleset = {
        "id": 1,
        "name": "main-protection",
        "enforcement": "active",
        "current_user_can_bypass": can_bypass,
        "bypass_actors": [{"actor_type": "EnterpriseOwner", "bypass_mode": "always"}],
    }
    return {
        f"repos/{SLUG}": {
            "full_name": SLUG,
            "default_branch": "main",
            "allow_merge_commit": True,
            "allow_squash_merge": True,
        },
        f"repos/{SLUG}/pulls": [
            {"number": int(PR), "head": {"sha": SHA, "ref": "fix/leaf"}, "base": {"ref": "main"}}
        ],
        f"repos/{SLUG}/pulls/{PR}": pull,
        f"repos/{SLUG}/pulls/{PR}/reviews": [],
        f"repos/{SLUG}/pulls/{PR}/comments": comments,
        f"repos/{SLUG}/pulls/{PR}/ccr/review_threads": threads_rest,
        "__graphql_threads__": threads_gql,
        f"repos/{SLUG}/rules/branches/main": rules,
        f"repos/{SLUG}/rulesets": [ruleset],
        f"repos/{SLUG}/rulesets/1": ruleset,
        f"repos/{SLUG}/rulesets/2": {**ruleset, "id": 2, "name": "org-ci"},
        f"repos/{SLUG}/branches/main": {
            "name": "main",
            "protected": True,
            "commit": {"sha": BASE_SHA},
        },
        f"repos/{SLUG}/branches/main/protection": protection or NOT_PROTECTED,
        f"repos/{SLUG}/commits/{SHA}/check-runs": {"total_count": len(runs), "check_runs": runs},
        f"repos/{SLUG}/commits/{SHA}/status": {
            "state": "pending",
            "sha": SHA,
            "total_count": 0,
            "statuses": [],
        },
        f"repos/{SLUG}/commits/{SHA}/statuses": [],
        f"repos/{SLUG}/commits/{SHA}/check-suites": {"total_count": 0, "check_suites": []},
        f"repos/{SLUG}/compare": {
            "status": "diverged" if behind_by else "ahead",
            "ahead_by": 1,
            "behind_by": behind_by,
        },
        "__merged_overrides__": {f"repos/{SLUG}/pulls/{PR}": merged_pull},
    }


def _run_merge(
    tmp_path: Path, monkeypatch, routes: dict[str, Any], capsys
) -> tuple[int, list[list[str]], str]:
    """Run ``stack_safe_merge --run`` once against ``routes``; return (exit, gh calls, output)."""
    workdir = tmp_path / f"run-{len(list(tmp_path.glob('run-*')))}"
    bindir = workdir / "bin"
    bindir.mkdir(parents=True)
    fake = bindir / "gh"
    fake.write_text(FAKE_GH.replace("__PYTHON__", sys.executable), encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    routes_path = workdir / "routes.json"
    routes_path.write_text(json.dumps(routes), encoding="utf-8")
    log = workdir / "gh-calls.jsonl"
    log.touch()

    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("G34_FAKE_GH_ROUTES", str(routes_path))
    monkeypatch.setenv("G34_FAKE_GH_LOG", str(log))
    monkeypatch.setenv("G34_FAKE_GH_STATE", str(workdir / "merged"))
    for name in ("L9_STACK_PROBE_FILE", "L9_STACK_SAFE_MERGE_DRY_RUN", "L9_PR_BOARD_PROBE_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        stack_safe_merge,
        "authorization_status",
        lambda repo, pr, head_sha: {
            "status": "AUTHORIZED",
            "repo": repo,
            "pr": int(pr),
            "head_sha": SHA,
            "reason": "fixture: authorization is not under test",
        },
    )
    monkeypatch.setattr(stack_safe_merge, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        stack_safe_merge,
        "long_lived_head",
        lambda repo, pr, head: {"long_lived": False, "reasons": []},
    )
    capsys.readouterr()
    code = stack_safe_merge.main(["--repo", SLUG, "--pr", PR, "--run", "--head-sha", SHA])
    captured = capsys.readouterr()
    calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line]
    return code, calls, captured.out + captured.err


def _merges(calls: list[list[str]]) -> list[list[str]]:
    return [c for c in calls if _is_merge_transport(c)]


def _assert_refused(code: int, calls: list[list[str]], output: str, *names: str) -> None:
    assert _merges(calls) == [], f"a merge transport was called on a refusal: {_merges(calls)}"
    assert code == stack_safe_merge.MERGE_PENDING_EXIT, output
    assert "MERGE_PENDING" in output, output
    lowered = output.lower()
    for name in names:
        assert name.lower() in lowered, f"refusal does not name {name!r}:\n{output}"


# --- (a) strict up-to-date ------------------------------------------------------


def test_behind_pr_under_a_strict_rule_is_refused(tmp_path, monkeypatch, capsys) -> None:
    routes = _scenario(mergeable_state="behind", behind_by=3)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "behind")


def test_refusal_is_identical_whatever_bypass_right_the_credential_holds(
    tmp_path, monkeypatch, capsys
) -> None:
    outputs = []
    for right in ("always", "never"):
        routes = _scenario(mergeable_state="behind", behind_by=3, can_bypass=right)
        code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
        _assert_refused(code, calls, output, "behind")
        outputs.append((code, output))
    assert outputs[0] == outputs[1]


# --- (b) required status contexts at the exact head ------------------------------


def test_required_context_pending_is_refused(tmp_path, monkeypatch, capsys) -> None:
    runs = [
        _check_run("Analyze (central Core)"),
        _check_run("Lint and Type Check"),
        _check_run("Test Suite", status="in_progress"),
    ]
    routes = _scenario(mergeable_state="blocked", runs=runs)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "Test Suite")


def test_required_context_absent_is_refused(tmp_path, monkeypatch, capsys) -> None:
    runs = [_check_run("Analyze (central Core)"), _check_run("Lint and Type Check")]
    routes = _scenario(mergeable_state="blocked", runs=runs)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "Test Suite")


def test_required_non_strict_context_failed_is_refused(tmp_path, monkeypatch, capsys) -> None:
    runs = [
        _check_run("Analyze (central Core)", conclusion="failure"),
        *[_check_run(c) for c in STRICT_CONTEXTS],
    ]
    routes = _scenario(mergeable_state="blocked", runs=runs)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "Analyze (central Core)")


# --- (c) review-thread resolution -------------------------------------------------


def test_unresolved_threads_under_the_thread_rule_are_refused(
    tmp_path, monkeypatch, capsys
) -> None:
    routes = _scenario(mergeable_state="blocked", unresolved_threads=2)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "thread")


# --- rules that cannot be read: fail closed -------------------------------------


@pytest.mark.parametrize(
    "unreadable",
    ["rules", "classic_protection"],
    ids=["branch-rules-endpoint-fails", "classic-protection-endpoint-forbidden"],
)
def test_unreadable_rules_are_refused(tmp_path, monkeypatch, capsys, unreadable) -> None:
    if unreadable == "rules":
        routes = _scenario(
            rules={"__error__": {"stderr": "gh: Server Error (HTTP 502)", "stdout": ""}}
        )
    else:
        routes = _scenario(
            protection={
                "__error__": {
                    "stderr": "gh: Resource not accessible by integration (HTTP 403)",
                    "stdout": json.dumps(
                        {"message": "Resource not accessible by integration", "status": "403"}
                    ),
                }
            }
        )
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "rules")


# --- what keeps merging -----------------------------------------------------------


def test_clean_pr_merges(tmp_path, monkeypatch, capsys) -> None:
    code, calls, output = _run_merge(tmp_path, monkeypatch, _scenario(), capsys)
    assert code == 0, output
    merges = _merges(calls)
    assert len(merges) == 1, calls
    assert any(f"sha={SHA}" in a for a in merges[0]) or "--match-head-commit" in merges[0]
    assert '"status": "MERGED"' in output


def test_repository_with_no_strict_rule_is_unaffected(tmp_path, monkeypatch, capsys) -> None:
    # Out of date with its base and carrying an unresolved thread, but nothing requires
    # up-to-date or thread resolution, and the one required context passed: a
    # non-bypassing actor can merge, so the tool merges as it does today.
    routes = _scenario(
        rules=NON_STRICT_RULES,
        behind_by=2,
        runs=[_check_run(c) for c in NON_STRICT_CONTEXTS],
        unresolved_threads=1,
    )
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    assert code == 0, output
    assert len(_merges(calls)) == 1, calls
```

## RED OUTPUT on `78cc3748d25bda2a8ce17b1c018e36844660ab08`

Command: `.venv/bin/python -m pytest tests/ops/autonomy/test_stack_safe_merge_strict_rules.py -q -p no:cacheprovider --tb=line`

```text
E   AssertionError: a merge transport was called on a refusal: [['api', '--method', 'PUT', 'repos/Quantum-L9/Fixture-Repo/pulls/53/merge', '-f', 'merge_method=squash', '-f', 'sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa']]
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_behind_pr_under_a_strict_rule_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_refusal_is_identical_whatever_bypass_right_the_credential_holds
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_required_context_pending_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_required_context_absent_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_required_non_strict_context_failed_is_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_unresolved_threads_under_the_thread_rule_are_refused
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_unreadable_rules_are_refused[branch-rules-endpoint-fails]
FAILED tests/ops/autonomy/test_stack_safe_merge_strict_rules.py::test_unreadable_rules_are_refused[classic-protection-endpoint-forbidden]
8 failed, 2 passed in 2.82s
```

Every red case fails the same way: today's code issues the REST merge. The two passing cases are the
positive controls (`clean`, `no strict rule`); they must stay green after the fix.

## PROTOTYPE (auditor scratch, not published)

A ~50-line `_branch_rules_refusal(repo, pr, head_sha)` called in `main()` right after
`bound_sha = str(auth["head_sha"])` (rules endpoint plus classic protection with 404 = none; strict
plus `mergeable_state == "behind"`; union of required contexts against check runs and the combined
status at the head; `ccr/review_threads` when the thread rule applies; every read failure refuses):

| Run (scratch copy) | Result |
|---|---|
| this test | 10 passed |
| `test_stack_safe_merge.py` + `test_stack_safe_merge_queue.py`, check always live | 17 failed (probe-mode tests now hit `gh`) |
| same, with the probe-mode branch above | no failure caused by the check; the 10 that remain fail identically with the unmodified module in the scratch copy (scratch has no git checkout) |

In the real worktree, unmodified, those two files give 72 passed. The builder proves them green at
the PR head.

## BUILDER WRITE PATHS

- `ops/autonomy/stack_safe_merge.py` (the fix)
- `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py` (the test above, verbatim; never edited)

Read-only: `tests/ops/autonomy/test_stack_safe_merge.py` (G02's), `test_stack_safe_merge_queue.py`,
`ops/autonomy/merge_gate.py`, `ops/autonomy/pr_board.py`.

## ACCEPTANCE

- `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py`: 10 passed, byte-identical to the block in this spec.
- `tests/ops/autonomy/test_stack_safe_merge.py` and `test_stack_safe_merge_queue.py` green and
  unchanged; `tests/ops/autonomy/test_merge_gate.py` green.
- The module docstring no longer claims failing required checks "stay GitHub's refusal"; it states
  the pre-merge rules check and that it is bypass-independent.
- No override flag or environment opt-out was added (auditor reviews `--help` and the diff).
- `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
- The auditor re-audits the builder PR at its exact head.

## RUNTIME IMPACT (grounded in `main`'s rules as read on 2026-12-01)

Merges on `Quantum-L9/Cursor-Governance` `main` that succeed today through the bypass and are refused
afterwards:

| Today | After G34 | Rule |
|---|---|---|
| head `behind` main, all checks green (#1281, #1278 per the master) | refused; merge `main` into the branch, wait for CI | strict policy on the five `main-protection` contexts |
| any of the six required contexts pending (CI still running), e.g. #1271 at `fc0cb6dc` during this audit | refused until it completes `success` | required contexts at the exact head |
| a required context absent (job not triggered, renamed, path-filtered out) | refused | same; a renamed job needs the ruleset updated, not a bypass |
| a required context `failure`/`cancelled`/`neutral`/`skipped` | refused | same. A `skipped` required job may be accepted by GitHub for a non-bypassing actor in some setups; G34 refuses it, and the builder states the choice in the PR |
| an unresolved review thread | refused until resolved | `required_review_thread_resolution` |
| rules or protection unreadable (gateway 403/5xx) | refused, "rules could not be read" | fail closed |

Unaffected: a repository or branch whose rules have no strict policy, no required contexts and no
thread rule (positive control); PRs already merge-clean; the merge-queue hand-off for a
queue-protected base, if the builder places the check after it (stated in the PR).

## NON-GOALS AND HOW G34 LEAVES OTHER LANES

- **G02** (declared method, repository merge settings, stacked-child stop, audit verdict): not folded
  in. G34 adds one pre-merge rules check inside `main()`'s `--run` path; G02 keeps it when it
  restructures the run path, and `test_stack_safe_merge_strict_rules.py` is the pin that it did.
  G34 does not touch `test_stack_safe_merge.py`.
- **G19** (single merge path, `merge_gate.py`): not folded in. `merge_gate.py` is untouched. Once
  G19 makes `stack_safe_merge.py --run` the only merge path, G34's check is what makes that one path
  honour the rules for a bypassing credential; G19 relies on it and adds nothing for it.
- Not evaluated by G34 (record, no lane): the `workflows` rule (org ruleset 21895545,
  `org-ci.yml`), `required_approving_review_count` (0 on `main` today), code-owner review,
  last-push approval, signed commits and deployments. With bypass these are skipped too; a later
  lane can extend the same check. The CTO decides.
- No change to the rulesets, their bypass list, or the credential.
- **Known follow-up (CTO directive, 2026-12-01):** if the operator re-enables a merge queue on
  `main`, the "behind under a strict rule" check changes meaning: under a queue a behind PR is
  enqueued, not refused. That case needs its own lane and is not part of G34. Its design input is a
  held merge-queue readiness audit (memory master; reported, not verified by this auditor), which
  goes into the pack separately.
- Residual risk, recorded only: `L9_STACK_PROBE_FILE` already replaces the live head and stack reads
  for anyone who sets it; under the probe-mode rule above it also supplies the branch rules. G34
  does not change who can set it.


## AMENDMENT 1 (2026-12-01): the Core check name comes from the Core contract; repositories without a strict rule keep merging

Supersedes the TEST section above (the test block only). Everything else stands: objective, builder
write paths, acceptance, runtime impact, non-goals and the probe-mode rule. The earlier text stays as
written.

**Finding (CTO ASSIGN G34-SPEC-AMEND1).** The builder PR #1302 (head `9c042e19`) is red on `Test Suite`
and `Analyze (central Core)` for one reason:
`tests/ops/scripts/test_core_contract.py::test_no_functional_file_carries_the_literal_name` flags the
literal organization required-check name in this spec's test at lines 47, 458, 468, 476 and 481
(verified on `9c042e19`). The repository rule (the pattern #1187 introduced) is that functional files
read that name through `ops/scripts/core_contract.py` and never spell it.

**Operator constraint (binding, verbatim, relayed by the CTO):** "it's important to NOT break merging
without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other
repo's stay as they are". G34's check refuses only what a repository's own rules require; a repository
without a strict rule merges exactly as before.

**Changes to the test block** (no existing assertion or case changes):

1. The Core check name is read once, `CORE_CHECK = core_contract.required_check_name()` (the import of
   `tests/ops/autonomy/test_pr_board.py`: `ops/scripts` on `sys.path`, `import core_contract`), and
   `CORE_CHECK` replaces the literal at the five sites. The strict contexts (`Lint and Type Check`,
   `Test Suite`) are not the Core check and stay as written.
2. `_scenario` and `_run_merge` take an optional `slug` (default the existing fixture repository), so one
   session can run a second repository.
3. Three cases are added:

| Case | Expectation | On `main` today |
|---|---|---|
| `test_non_strict_repo_behind_with_unstable_state_merges` | non-strict rule, head behind (`behind_by` 2), `mergeable_state` `unstable` (a non-required check failing), required context green → merges with exactly one merge call | passes (control) |
| `test_non_strict_repo_reported_behind_merges` | non-strict rule, `mergeable_state` `behind` → merges with exactly one merge call | passes (control) |
| `test_unreadable_rules_refuse_only_that_repository` | rules unreadable for one repository → refused, no merge transport; then, in the same session, another repository whose rules read fine and are met → merges, with exactly one merge call naming that repository | fails (today the first merge is not refused) |

The existing case `test_repository_with_no_strict_rule_is_unaffected` stays unchanged.

### TEST (verbatim: create `tests/ops/autonomy/test_stack_safe_merge_strict_rules.py`; supersedes the block above)

The builder replaces the file byte-for-byte with this block and never edits it.

```python
"""G34: ``stack_safe_merge.py --run`` honours base-branch rules a bypassing credential could skip.

Finding (campaign CG-GOV-FRICTION-2026-12-01-v1, lane G34): ruleset ``main-protection``
on Cursor-Governance requires strict up-to-date status checks and review-thread
resolution, and the environment credential holds ``current_user_can_bypass=always``.
``stack_safe_merge.py --run`` merged #1281 and #1278 while each was
``mergeable_state=behind``; GitHub accepted both through the bypass.

Contract (lane spec ``lanes/G34_MERGE_TOOL_STRICT_BYPASS.md``): before any merge
transport is called, ``--run`` refuses a PR that a non-bypassing actor could not
merge under the base branch's rules, names the unmet rule, refuses the same way
whatever bypass right the credential holds, has no override flag, and refuses
when the rules cannot be read.

Seam: the ``gh`` executable itself. A fake ``gh`` on ``PATH`` answers every REST
GET and GraphQL read from a fixture, and records every invocation, so a merge
transport (REST ``PUT .../merge``, ``gh pr merge``, auto-merge, a GraphQL merge
mutation) is observable whichever helper issues it. Authorization and the stack
probe are patched at the module's existing seams (``authorization_status``,
``_stacked_children``, ``long_lived_head``); they are not under test here.
"""

from __future__ import annotations

import copy
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_contract  # noqa: E402
import stack_safe_merge  # noqa: E402

#: The organization's required Core check, read from the Core contract, never spelled here.
CORE_CHECK = core_contract.required_check_name()

SLUG = "Quantum-L9/Fixture-Repo"
PR = "53"
SHA = "a" * 40
BASE_SHA = "b" * 40
MERGE_COMMIT = "e" * 40

STRICT_CONTEXTS = ["Lint and Type Check", "Test Suite"]
NON_STRICT_CONTEXTS = [CORE_CHECK]

# The rule shapes GitHub returns from GET repos/{o}/{r}/rules/branches/{branch},
# modelled on Cursor-Governance main as read on 2026-12-01 (two rulesets: an
# organization one with a non-strict context, the repository one strict).
STRICT_RULES: list[dict[str, Any]] = [
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Organization",
        "ruleset_id": 2,
        "parameters": {
            "strict_required_status_checks_policy": False,
            "do_not_enforce_on_create": True,
            "required_status_checks": [{"context": c} for c in NON_STRICT_CONTEXTS],
        },
    },
    {"type": "deletion", "ruleset_source_type": "Repository", "ruleset_id": 1},
    {"type": "non_fast_forward", "ruleset_source_type": "Repository", "ruleset_id": 1},
    {
        "type": "pull_request",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "required_approving_review_count": 0,
            "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": False,
            "require_last_push_approval": False,
            "required_review_thread_resolution": True,
            "allowed_merge_methods": ["merge", "squash", "rebase"],
        },
    },
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "strict_required_status_checks_policy": True,
            "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": c} for c in STRICT_CONTEXTS],
        },
    },
]

#: A repository with a required check but no strict policy and no thread rule.
NON_STRICT_RULES: list[dict[str, Any]] = [
    {
        "type": "required_status_checks",
        "ruleset_source_type": "Repository",
        "ruleset_id": 1,
        "parameters": {
            "strict_required_status_checks_policy": False,
            "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": c} for c in NON_STRICT_CONTEXTS],
        },
    },
]

NOT_PROTECTED = {
    "__error__": {
        "stdout": json.dumps(
            {
                "message": "Branch not protected",
                "documentation_url": (
                    "https://docs.github.com/rest/branches/branch-protection#get-branch-protection"
                ),
                "status": "404",
            }
        ),
        "stderr": "gh: Branch not protected (HTTP 404)",
    }
}

FAKE_GH = r'''#!__PYTHON__
"""Fake gh for test_stack_safe_merge_strict_rules.py: fixture reads, recorded writes."""
import json
import os
import sys
import urllib.parse

ROUTES = os.environ["G34_FAKE_GH_ROUTES"]
LOG = os.environ["G34_FAKE_GH_LOG"]
STATE = os.environ["G34_FAKE_GH_STATE"]
VALUE_FLAGS = {"--method", "-X", "-f", "-F", "--field", "--raw-field", "-H", "--header",
               "--jq", "-q", "--input", "--template", "-t", "--hostname", "--cache",
               "--repo", "-R"}

args = sys.argv[1:]
with open(LOG, "a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\n")
with open(ROUTES, encoding="utf-8") as fh:
    routes = json.load(fh)
merged = os.path.exists(STATE)


def emit(value):
    sys.stdout.write(json.dumps(value))
    sys.exit(0)


def fail(stderr, stdout="", code=1):
    sys.stdout.write(stdout)
    sys.stderr.write(stderr + "\n")
    sys.exit(code)


def mark_merged():
    with open(STATE, "w", encoding="utf-8") as fh:
        fh.write("merged")


if args[:2] == ["pr", "merge"]:
    mark_merged()
    sys.exit(0)
if not args or args[0] != "api":
    fail("fake gh: unsupported command " + " ".join(args))

method = None
path = None
fields = []
has_jq = False
i = 1
while i < len(args):
    a = args[i]
    if a in VALUE_FLAGS:
        value = args[i + 1] if i + 1 < len(args) else ""
        if a in ("--method", "-X"):
            method = value.upper()
        elif a in ("-f", "-F", "--field", "--raw-field"):
            fields.append(value)
        elif a in ("--jq", "-q", "--template", "-t"):
            has_jq = True
        i += 2
        continue
    if a.startswith("-"):
        i += 1
        continue
    if path is None:
        path = a
    i += 1

if path is None:
    fail("fake gh: no path")
if method is None:
    method = "POST" if fields else "GET"
if has_jq:
    fail("fake gh: --jq/--template is not served by this fixture")

if path == "graphql":
    query = " ".join(f for f in fields if f.startswith("query="))
    if "mutation" in query:
        if "merge" in query.lower():
            mark_merged()
        emit({"data": {}})
    if "reviewThreads" in query:
        nodes = routes.get("__graphql_threads__", [])
        emit({"data": {"repository": {"pullRequest": {"reviewThreads": {
            "nodes": nodes, "pageInfo": {"hasNextPage": False, "endCursor": None},
            "totalCount": len(nodes)}}}}})
    emit({"data": {}})

if method != "GET":
    if method == "PUT" and path.rstrip("/").endswith("/merge"):
        mark_merged()
        emit({"merged": True, "sha": "__MERGE__", "message": "Pull Request successfully merged"})
    emit({})

parsed = urllib.parse.urlsplit(path.lstrip("/"))
bare = parsed.path.rstrip("/")
page = int((urllib.parse.parse_qs(parsed.query).get("page") or ["1"])[0])

if merged and bare in routes.get("__merged_overrides__", {}):
    value = routes["__merged_overrides__"][bare]
elif bare in routes:
    value = routes[bare]
else:
    prefixes = [k for k in routes if not k.startswith("__") and bare.startswith(k + "/")]
    if not prefixes:
        fail("gh: Not Found (HTTP 404)", json.dumps({"message": "Not Found", "status": "404"}))
    value = routes[max(prefixes, key=len)]

if isinstance(value, dict) and "__error__" in value:
    err = value["__error__"]
    fail(err.get("stderr", "gh: error"), err.get("stdout", ""))
if page > 1:
    if isinstance(value, list):
        value = []
    elif isinstance(value, dict):
        value = {k: ([] if isinstance(v, list) else v) for k, v in value.items()}
emit(value)
'''

MERGE_MARKERS = ("/merge", "auto_merge")


def _is_merge_transport(argv: list[str]) -> bool:
    """True for any call that merges or arms a merge, on any transport."""
    if argv[:2] == ["pr", "merge"]:
        return True
    if not argv or argv[0] != "api":
        return False
    joined = " ".join(argv)
    if "graphql" in argv:
        lowered = joined.lower()
        return "mutation" in lowered and "merge" in lowered
    methods = {argv[i + 1].upper() for i, a in enumerate(argv[:-1]) if a in ("--method", "-X")}
    writes = methods - {"GET"}
    return bool(writes) and any(marker in joined for marker in MERGE_MARKERS)


def _check_run(name: str, status: str = "completed", conclusion: str | None = "success") -> dict:
    return {
        "name": name,
        "head_sha": SHA,
        "status": status,
        "conclusion": conclusion if status == "completed" else None,
        "app": {"slug": "github-actions"},
    }


def _scenario(
    *,
    rules: Any = None,
    mergeable_state: str = "clean",
    behind_by: int = 0,
    runs: list[dict[str, Any]] | None = None,
    unresolved_threads: int = 0,
    protection: Any = None,
    can_bypass: str = "always",
    slug: str = SLUG,
) -> dict[str, Any]:
    """Every GitHub read the merge path may make, for one pull request on ``main``."""
    if rules is None:
        rules = STRICT_RULES
    if runs is None:
        runs = [_check_run(c) for c in [*NON_STRICT_CONTEXTS, *STRICT_CONTEXTS]]
    pull = {
        "number": int(PR),
        "state": "open",
        "draft": False,
        "merged": False,
        "merge_commit_sha": None,
        "mergeable": True,
        "mergeable_state": mergeable_state,
        "head": {"ref": "fix/leaf", "sha": SHA, "repo": {"full_name": slug}},
        "base": {"ref": "main", "sha": BASE_SHA, "repo": {"full_name": slug}},
    }
    merged_pull = {
        **copy.deepcopy(pull),
        "state": "closed",
        "merged": True,
        "merge_commit_sha": MERGE_COMMIT,
    }
    threads_rest = [
        {"path": "x.py", "line": n + 1, "resolved": False, "comment_ids": [1000 + n]}
        for n in range(unresolved_threads)
    ] + [{"path": "y.py", "line": 1, "resolved": True, "comment_ids": [999]}]
    threads_gql = [
        {
            "isResolved": False,
            "isOutdated": False,
            "path": "x.py",
            "line": n + 1,
            "comments": {"nodes": [{"databaseId": 1000 + n, "body": "fix this"}]},
        }
        for n in range(unresolved_threads)
    ] + [
        {
            "isResolved": True,
            "isOutdated": False,
            "path": "y.py",
            "line": 1,
            "comments": {"nodes": [{"databaseId": 999, "body": "done"}]},
        }
    ]
    comments = [
        {"id": 1000 + n, "body": "fix this", "path": "x.py", "user": {"login": "reviewer"}}
        for n in range(unresolved_threads)
    ] + [{"id": 999, "body": "done", "path": "y.py", "user": {"login": "reviewer"}}]
    ruleset = {
        "id": 1,
        "name": "main-protection",
        "enforcement": "active",
        "current_user_can_bypass": can_bypass,
        "bypass_actors": [{"actor_type": "EnterpriseOwner", "bypass_mode": "always"}],
    }
    return {
        f"repos/{slug}": {
            "full_name": slug,
            "default_branch": "main",
            "allow_merge_commit": True,
            "allow_squash_merge": True,
        },
        f"repos/{slug}/pulls": [
            {"number": int(PR), "head": {"sha": SHA, "ref": "fix/leaf"}, "base": {"ref": "main"}}
        ],
        f"repos/{slug}/pulls/{PR}": pull,
        f"repos/{slug}/pulls/{PR}/reviews": [],
        f"repos/{slug}/pulls/{PR}/comments": comments,
        f"repos/{slug}/pulls/{PR}/ccr/review_threads": threads_rest,
        "__graphql_threads__": threads_gql,
        f"repos/{slug}/rules/branches/main": rules,
        f"repos/{slug}/rulesets": [ruleset],
        f"repos/{slug}/rulesets/1": ruleset,
        f"repos/{slug}/rulesets/2": {**ruleset, "id": 2, "name": "org-ci"},
        f"repos/{slug}/branches/main": {
            "name": "main",
            "protected": True,
            "commit": {"sha": BASE_SHA},
        },
        f"repos/{slug}/branches/main/protection": protection or NOT_PROTECTED,
        f"repos/{slug}/commits/{SHA}/check-runs": {"total_count": len(runs), "check_runs": runs},
        f"repos/{slug}/commits/{SHA}/status": {
            "state": "pending",
            "sha": SHA,
            "total_count": 0,
            "statuses": [],
        },
        f"repos/{slug}/commits/{SHA}/statuses": [],
        f"repos/{slug}/commits/{SHA}/check-suites": {"total_count": 0, "check_suites": []},
        f"repos/{slug}/compare": {
            "status": "diverged" if behind_by else "ahead",
            "ahead_by": 1,
            "behind_by": behind_by,
        },
        "__merged_overrides__": {f"repos/{slug}/pulls/{PR}": merged_pull},
    }


def _run_merge(
    tmp_path: Path, monkeypatch, routes: dict[str, Any], capsys, slug: str = SLUG
) -> tuple[int, list[list[str]], str]:
    """Run ``stack_safe_merge --run`` once against ``routes``; return (exit, gh calls, output)."""
    workdir = tmp_path / f"run-{len(list(tmp_path.glob('run-*')))}"
    bindir = workdir / "bin"
    bindir.mkdir(parents=True)
    fake = bindir / "gh"
    fake.write_text(FAKE_GH.replace("__PYTHON__", sys.executable), encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    routes_path = workdir / "routes.json"
    routes_path.write_text(json.dumps(routes), encoding="utf-8")
    log = workdir / "gh-calls.jsonl"
    log.touch()

    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("G34_FAKE_GH_ROUTES", str(routes_path))
    monkeypatch.setenv("G34_FAKE_GH_LOG", str(log))
    monkeypatch.setenv("G34_FAKE_GH_STATE", str(workdir / "merged"))
    for name in ("L9_STACK_PROBE_FILE", "L9_STACK_SAFE_MERGE_DRY_RUN", "L9_PR_BOARD_PROBE_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        stack_safe_merge,
        "authorization_status",
        lambda repo, pr, head_sha: {
            "status": "AUTHORIZED",
            "repo": repo,
            "pr": int(pr),
            "head_sha": SHA,
            "reason": "fixture: authorization is not under test",
        },
    )
    monkeypatch.setattr(stack_safe_merge, "_stacked_children", lambda repo, pr: ("fix/leaf", []))
    monkeypatch.setattr(
        stack_safe_merge,
        "long_lived_head",
        lambda repo, pr, head: {"long_lived": False, "reasons": []},
    )
    capsys.readouterr()
    code = stack_safe_merge.main(["--repo", slug, "--pr", PR, "--run", "--head-sha", SHA])
    captured = capsys.readouterr()
    calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line]
    return code, calls, captured.out + captured.err


def _merges(calls: list[list[str]]) -> list[list[str]]:
    return [c for c in calls if _is_merge_transport(c)]


def _assert_refused(code: int, calls: list[list[str]], output: str, *names: str) -> None:
    assert _merges(calls) == [], f"a merge transport was called on a refusal: {_merges(calls)}"
    assert code == stack_safe_merge.MERGE_PENDING_EXIT, output
    assert "MERGE_PENDING" in output, output
    lowered = output.lower()
    for name in names:
        assert name.lower() in lowered, f"refusal does not name {name!r}:\n{output}"


# --- (a) strict up-to-date ------------------------------------------------------


def test_behind_pr_under_a_strict_rule_is_refused(tmp_path, monkeypatch, capsys) -> None:
    routes = _scenario(mergeable_state="behind", behind_by=3)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "behind")


def test_refusal_is_identical_whatever_bypass_right_the_credential_holds(
    tmp_path, monkeypatch, capsys
) -> None:
    outputs = []
    for right in ("always", "never"):
        routes = _scenario(mergeable_state="behind", behind_by=3, can_bypass=right)
        code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
        _assert_refused(code, calls, output, "behind")
        outputs.append((code, output))
    assert outputs[0] == outputs[1]


# --- (b) required status contexts at the exact head ------------------------------


def test_required_context_pending_is_refused(tmp_path, monkeypatch, capsys) -> None:
    runs = [
        _check_run(CORE_CHECK),
        _check_run("Lint and Type Check"),
        _check_run("Test Suite", status="in_progress"),
    ]
    routes = _scenario(mergeable_state="blocked", runs=runs)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "Test Suite")


def test_required_context_absent_is_refused(tmp_path, monkeypatch, capsys) -> None:
    runs = [_check_run(CORE_CHECK), _check_run("Lint and Type Check")]
    routes = _scenario(mergeable_state="blocked", runs=runs)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "Test Suite")


def test_required_non_strict_context_failed_is_refused(tmp_path, monkeypatch, capsys) -> None:
    runs = [
        _check_run(CORE_CHECK, conclusion="failure"),
        *[_check_run(c) for c in STRICT_CONTEXTS],
    ]
    routes = _scenario(mergeable_state="blocked", runs=runs)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, CORE_CHECK)


# --- (c) review-thread resolution -------------------------------------------------


def test_unresolved_threads_under_the_thread_rule_are_refused(
    tmp_path, monkeypatch, capsys
) -> None:
    routes = _scenario(mergeable_state="blocked", unresolved_threads=2)
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "thread")


# --- rules that cannot be read: fail closed -------------------------------------


@pytest.mark.parametrize(
    "unreadable",
    ["rules", "classic_protection"],
    ids=["branch-rules-endpoint-fails", "classic-protection-endpoint-forbidden"],
)
def test_unreadable_rules_are_refused(tmp_path, monkeypatch, capsys, unreadable) -> None:
    if unreadable == "rules":
        routes = _scenario(
            rules={"__error__": {"stderr": "gh: Server Error (HTTP 502)", "stdout": ""}}
        )
    else:
        routes = _scenario(
            protection={
                "__error__": {
                    "stderr": "gh: Resource not accessible by integration (HTTP 403)",
                    "stdout": json.dumps(
                        {"message": "Resource not accessible by integration", "status": "403"}
                    ),
                }
            }
        )
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    _assert_refused(code, calls, output, "rules")


# --- what keeps merging -----------------------------------------------------------


def test_clean_pr_merges(tmp_path, monkeypatch, capsys) -> None:
    code, calls, output = _run_merge(tmp_path, monkeypatch, _scenario(), capsys)
    assert code == 0, output
    merges = _merges(calls)
    assert len(merges) == 1, calls
    assert any(f"sha={SHA}" in a for a in merges[0]) or "--match-head-commit" in merges[0]
    assert '"status": "MERGED"' in output


def test_repository_with_no_strict_rule_is_unaffected(tmp_path, monkeypatch, capsys) -> None:
    # Out of date with its base and carrying an unresolved thread, but nothing requires
    # up-to-date or thread resolution, and the one required context passed: a
    # non-bypassing actor can merge, so the tool merges as it does today.
    routes = _scenario(
        rules=NON_STRICT_RULES,
        behind_by=2,
        runs=[_check_run(c) for c in NON_STRICT_CONTEXTS],
        unresolved_threads=1,
    )
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    assert code == 0, output
    assert len(_merges(calls)) == 1, calls


# --- repositories without a strict rule keep merging (operator constraint, 2026-12-01) ----
# "it's important to NOT break merging without que since it's repo specific and i'll add it
# to Cursor-Governance ONLY to start and test - other repo's stay as they are"

OTHER_SLUG = "Quantum-L9/Other-Repo"


def test_non_strict_repo_behind_with_unstable_state_merges(tmp_path, monkeypatch, capsys) -> None:
    # Behind its base, a non-required check failing (GitHub reports "unstable"), the one
    # required context green, no strict rule: a non-bypassing actor can merge.
    routes = _scenario(
        rules=NON_STRICT_RULES,
        mergeable_state="unstable",
        behind_by=2,
        runs=[
            *[_check_run(c) for c in NON_STRICT_CONTEXTS],
            _check_run("optional-lint", conclusion="failure"),
        ],
    )
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    assert code == 0, output
    assert len(_merges(calls)) == 1, calls


def test_non_strict_repo_reported_behind_merges(tmp_path, monkeypatch, capsys) -> None:
    routes = _scenario(
        rules=NON_STRICT_RULES,
        mergeable_state="behind",
        behind_by=2,
        runs=[_check_run(c) for c in NON_STRICT_CONTEXTS],
    )
    code, calls, output = _run_merge(tmp_path, monkeypatch, routes, capsys)
    assert code == 0, output
    assert len(_merges(calls)) == 1, calls


def test_unreadable_rules_refuse_only_that_repository(tmp_path, monkeypatch, capsys) -> None:
    unreadable = _scenario(
        rules={"__error__": {"stderr": "gh: Server Error (HTTP 502)", "stdout": ""}}
    )
    code, calls, output = _run_merge(tmp_path, monkeypatch, unreadable, capsys)
    _assert_refused(code, calls, output, "rules")
    # Same process, another repository whose rules read fine and are met: it still merges.
    other = _scenario(
        rules=NON_STRICT_RULES, runs=[_check_run(c) for c in NON_STRICT_CONTEXTS], slug=OTHER_SLUG
    )
    code, calls, output = _run_merge(tmp_path, monkeypatch, other, capsys, slug=OTHER_SLUG)
    assert code == 0, output
    merges = _merges(calls)
    assert len(merges) == 1, calls
    assert any(OTHER_SLUG in a for a in merges[0]), merges
```

### RED and GREEN

| tree | command | result |
|---|---|---|
| `main` @ `95c1617df029b872327a2c0a14fb1e0217f87858`, this block added | `.venv/bin/python -m pytest tests/ops/autonomy/test_stack_safe_merge_strict_rules.py -q -p no:cacheprovider` | 9 failed, 4 passed: the original 8 refusal cases plus `test_unreadable_rules_refuse_only_that_repository`; passing are `test_clean_pr_merges`, `test_repository_with_no_strict_rule_is_unaffected` and the two new non-strict cases |
| same tree | `tests/ops/scripts/test_core_contract.py` | 7 passed (the literal guard included) |
| lane-d's #1302 @ `9c042e19e1a6ba9e842f8877e2951acbdc20967a`, its test file replaced by this block | this test + `test_stack_safe_merge.py` + `test_stack_safe_merge_queue.py` | 85 passed |
| same tree | `tests/ops/scripts/test_core_contract.py::test_no_functional_file_carries_the_literal_name` | 1 passed (it fails on `9c042e19` as published, at the five lines above) |

Ruff check and format: clean. `environment/agents/tools/test_validators.py` was not run.

## Amendment 2026-12-01: non-queue merging stays byte-identical

Operator constraint (2026-12-01, verbatim, binding on MQ-a/b/c/e/f and G34): "it's important to NOT break merging without que since it's repo specific and i'll add it to Cursor-Governance ONLY to start and test - other repo's stay as they are".

1. Queue detection is per repository and base branch, read live.
2. A non-queue base behaves byte-identically to today. `--queue` on a non-queue base refuses: no silent fallback, no auto-merge.
3. A detection failure fails closed for that one merge only.
4. MQ-c denies enqueue routes only.
5. Regression fixtures for every non-queue repository shape (organization rules only: CEG, Constellation.Gate, .github, Gate_SDK; l9-ci-core; EIE; l9-ci-sdk strict with two checks; Cursor-Governance strict with several checks and no queue) give identical decisions and merge calls before and after; the auditor generates the expected values from the pre-change tree.
6. G34: on a non-strict base, behind plus `mergeable`/`unstable` still merges (fixture).
7. Only the operator activates the queue, on Cursor-Governance `main` only ([runbook](../facts/merge-queue-activation-runbook.md)).

"""Offline witness replay, not a repository-native run.

The functions below are transcribed from the explicitly cited PR heads;
only external collaborators and surrounding class context are substituted.
Run with Python 3.10+. The assertions express desired properties, and should
fail against the inspected implementation. No GitHub/network/mutation calls.
"""

import re
from typing import Any

A = "a" * 40
B = "b" * 40
M = "c" * 40
REPO = "Quantum-L9/Cursor-Governance"


# #1332, 6d34bf2d8bb332f8baa929d6cb0e87c165f7a7bd,
# stack_safe_merge.py:666-677 and :1488-1518; collaborators stubbed.
def merged_state(repo, pr):
    return {"merged": True, "merge_commit_sha": M, "merged_by": "operator"}


def _merged_record(repo: str, pr: str, head: str) -> dict[str, Any]:
    record: dict[str, Any] = {"status": "MERGED", "repo": repo, "pr": int(pr), "granted_head": head}
    try:
        observed = merged_state(repo, pr)
    except RuntimeError as exc:
        record.update(merge_commit_sha=None, merged_by=None, readback_error=str(exc))
        return record
    record.update(
        merge_commit_sha=observed.get("merge_commit_sha"), merged_by=observed.get("merged_by")
    )
    return record


def queue_state(repo, pr):
    return {"merged": True, "head": B, "queued": False, "armed": False}


def watch_step(repo: str, pr: str, head: str) -> dict[str, Any] | None:
    try:
        state = queue_state(repo, pr)
    except RuntimeError:
        return None
    if state.get("merged"):
        return _merged_record(repo, pr, head)
    moved = state.get("head") or ""
    if state.get("queued") is not False and moved and moved != head:
        raise AssertionError("unreachable in witness: withdraw")
    if state.get("queued") is not False:
        raise AssertionError("unreachable in witness: authorization")
    if state.get("queued") is False:
        return {
            "status": "EJECTED",
            "repo": repo,
            "pr": int(pr),
            "granted_head": head,
            "reason": "removed from the queue without merging; remediate, then re-enqueue",
        }
    return None


# #1338, 68d22424f67074afe8f8782ef35bd55c980380ec, cto_land.py:129-143, 211-224.
def _merged_outcome(executor_record: dict[str, Any] | None, pr: str) -> dict[str, Any] | None:
    if not executor_record:
        return None
    if executor_record.get("status") == "MERGED":
        return executor_record
    for outcome in executor_record.get("queue") or []:
        if (
            isinstance(outcome, dict)
            and str(outcome.get("pr")) == str(pr)
            and outcome.get("status") == "MERGED"
        ):
            return outcome
    return None


def land_success_branch(executor_record, pr, head_sha):
    # Transcribed success branch, with report construction reduced to status/sha.
    merged = _merged_outcome(executor_record, pr)
    bound = str((merged or {}).get("head_sha") or head_sha)
    if merged is None or bound != head_sha:
        return 4, "MERGE_UNVERIFIED", None
    sha = str(merged.get("merge_commit_sha") or "").strip().lower() or None
    return 0, "MERGED", sha


# #1335, 49b1113713af3912517100abe3f6ac058d1a0071, cto_train.py:702-727;
# exact predicates, with Deferred represented as a string for the replay.
def train_status(result):
    record = result.get("record") or {}
    line = result.get("status_line")
    status = line[0] if line else record.get("status")
    if status == "QUEUED" and result.get("rc") == 0:
        return "QUEUED"
    if status in ("REFUSED", "DEQUEUE_UNSUPPORTED"):
        return "DEFERRED"
    if status == "MERGED" and result.get("rc") == 0 and not record.get("merge_commit_sha"):
        return "DEFERRED"
    if result.get("rc") != 0 or status != "MERGED":
        return "DEFERRED"
    return "MERGED"


# #1322, 26e45c0c5992c3b0dcf311a216cb9ff764bb54b9, open_pr_after_gate.sh:306-316;
# the inline Python queue classification predicate, applied to supplied data.
def publish_queue_kind(data, repo, base):
    queues = data["queues"]
    hit = any(q.get("repo") == repo and q.get("base") == base for q in queues)
    return "queue" if hit else "plain"


# #1324, cc2d62ebb963bb5e0289c81f846a4615d66fc342, cto_mode.py:50-106.
BRIEF_KINDS = ("builder", "auditor", "docs")
BRIEF_DEFAULT_KIND = "builder"
_KIND_LINE = re.compile(r"^Brief-Kind:[ \t]*(\S*)[ \t]*$", re.M)
_SECTION = re.compile(r"^##[ \t]+(.+?)[ \t]*$")
_PLACEHOLDERS = frozenset({"", "-", "tbd", "todo", "none", "n/a"})
_PUBLISH_STEP = re.compile(r"PR_REMEDIATE=0[ \t]+(?:make|l9)[ \t]+pr\b")


def _sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        heading = _SECTION.match(line)
        if heading:
            current = sections.setdefault(heading.group(1).strip().upper(), [])
        elif line.startswith("#"):
            current = None
        elif current is not None:
            current.append(line)
    return sections


def _items(lines: list[str]) -> list[str]:
    items = []
    for line in lines:
        stripped = line.strip()
        if stripped == "-" or stripped.startswith("- "):
            items.append(stripped[1:].strip().strip("`").strip())
    return items


def _is_documentation(path: str) -> bool:
    return path.startswith("docs/") or path.endswith(".md")


def judge_brief(text: str) -> tuple[str | None, str]:
    kinds = _KIND_LINE.findall(text)
    kind = kinds[0].strip().lower() if kinds else BRIEF_DEFAULT_KIND
    if kind not in BRIEF_KINDS:
        return "BRIEF_KIND_UNKNOWN", kind
    sections = _sections(text)
    if kind == "auditor":
        return None, kind
    if kind == "docs":
        paths = _items(sections.get("WRITE PATHS", []))
        if not paths or not all(_is_documentation(path) for path in paths):
            return "BRIEF_DOCS_KIND_WRITES_CODE", kind
        return None, kind
    acceptance = _items(sections.get("AUDITOR ACCEPTANCE", []))
    if not any(item.lower() not in _PLACEHOLDERS for item in acceptance):
        return "BRIEF_AUDITOR_ACCEPTANCE_MISSING", kind
    if not _PUBLISH_STEP.search("\n".join(sections.get("PUBLISH", []))):
        return "BRIEF_PUBLISH_STEP_MISSING", kind
    return None, kind


# #1341, 8fd7cdf8e2a12397ff2cf97e8d71724413fa7f26,
# lane_graph.py:39-48, 89-95, 143-148. This parser drops before edges;
# the loop assigns only returned dependencies, with no reverse insertion.
_LANE_SHAPE_RE = re.compile(r"\b(?:X?G\d+[a-z]?|MQ[a-z])\b")
_TOKEN = r"[A-Z][A-Za-z]*\d*[a-z]?"
_TOKEN_RE = re.compile(rf"\b{_TOKEN}\b")
_BEFORE_RE = re.compile(rf"\bbefore\s+{_TOKEN}(?:\s*(?:,|/|and)\s*{_TOKEN})*")


def _dependency_ids(cell: str, lane: str, known: set[str]) -> tuple[list[str], list[str]]:
    text = _BEFORE_RE.sub(" ", cell)
    internal = {token for token in _TOKEN_RE.findall(text) if token in known}
    external = {token for token in _LANE_SHAPE_RE.findall(text) if token not in known}
    internal.discard(lane)
    return sorted(internal), sorted(external)


def run():
    cases = [
        ("F01 wrong merged head", lambda: watch_step(REPO, "53", A)["status"] != "MERGED"),
        (
            "F02 queue outcome wrong granted head",
            lambda: (
                land_success_branch(
                    {
                        "repo": REPO,
                        "queue": [
                            {"status": "MERGED", "pr": 7, "granted_head": B, "merge_commit_sha": M}
                        ],
                    },
                    "7",
                    A,
                )[0]
                != 0
            ),
        ),
        (
            "F02 missing direct head",
            lambda: (
                land_success_branch(
                    {"status": "MERGED", "repo": REPO, "pr": 7, "merge_commit_sha": M}, "7", A
                )[0]
                != 0
            ),
        ),
        (
            "F02 wrong direct repo/PR",
            lambda: (
                land_success_branch(
                    {
                        "status": "MERGED",
                        "repo": "other/repo",
                        "pr": 8,
                        "head_sha": A,
                        "merge_commit_sha": M,
                    },
                    "7",
                    A,
                )[0]
                != 0
            ),
        ),
        (
            "F03 producer queue envelope",
            lambda: (
                train_status(
                    {
                        "rc": 0,
                        "record": {
                            "repo": REPO,
                            "queue": [
                                {
                                    "status": "MERGED",
                                    "pr": 1,
                                    "granted_head": A,
                                    "merge_commit_sha": M,
                                    "merged_by": "operator",
                                }
                            ],
                        },
                        "status_line": ("MERGED", ""),
                    }
                )
                == "MERGED"
            ),
        ),
        (
            "F03 pending queue code",
            lambda: (
                train_status(
                    {
                        "rc": 3,
                        "record": {
                            "repo": REPO,
                            "queue": [{"status": "QUEUED", "pr": 1, "granted_head": A}],
                        },
                        "status_line": ("QUEUED", ""),
                    }
                )
                == "QUEUED"
            ),
        ),
        (
            "F04 case-insensitive queue identity",
            lambda: (
                publish_queue_kind(
                    {"queues": [{"repo": REPO, "base": "main"}]}, REPO.lower(), "main"
                )
                == "queue"
            ),
        ),
        (
            "F05 contradictory kind",
            lambda: (
                judge_brief(
                    "Brief-Kind: auditor\nBrief-Kind: builder\n"
                    "## WRITE PATHS\n- ops/autonomy/example.py"
                )[0]
                is not None
            ),
        ),
        (
            "F05 docs path escape",
            lambda: (
                judge_brief("Brief-Kind: docs\n## WRITE PATHS\n- docs/../ops/autonomy/example.py")[
                    0
                ]
                is not None
            ),
        ),
        (
            "F06 reverse before edge",
            lambda: (
                "G28"
                in {
                    k: _dependency_ids(v, k, {"G28", "G26"})[0]
                    for k, v in {"G28": "before G26", "G26": "none"}.items()
                }["G26"]
            ),
        ),
    ]
    failed = 0
    for name, fn in cases:
        try:
            assert fn()
        except AssertionError:
            failed += 1
            print("RED:", name)
        else:
            print("GREEN:", name)
    print(f"{failed}/{len(cases)} desired assertions failed against transcribed source predicates.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(run())

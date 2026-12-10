"""Source-excerpt replay only; NOT a native checkout or test receipt.

Functions transcribed from immutable heads cited in FINDINGS.md. External
GitHub and train collaborators are deterministic in-process fakes. No network,
merge, push, publication or repository mutation. All desired-behavior checks
are printed, with positive controls separately labelled.
"""

import re
from typing import Any

REPO = "Quantum-L9/Cursor-Governance"
A, B, M = "a" * 40, "b" * 40, "c" * 40
_FULL_SHA = re.compile(r"^[0-9a-f]{40}$")

# #1332, stack_safe_merge.py:638-694. Only the API and probe are replaced.
REST = {}


def _probe_file_entry(repo, pr):
    return None


def _gh_rest_json(path):
    return REST


def merged_state(repo: str, pr: str) -> dict[str, Any]:
    entry = _probe_file_entry(repo, str(pr))
    if entry is not None:
        merged = bool(entry.get("merged"))
        sha = str(entry.get("merge_commit_sha") or "").strip().lower()
        return {
            "merged": merged,
            "merge_commit_sha": sha or None,
            "merged_by": str(entry.get("merged_by") or "") or None,
        }
    view = _gh_rest_json(f"repos/{repo}/pulls/{pr}")
    if not isinstance(view, dict):
        raise RuntimeError("pull request payload was not an object")
    sha = str(view.get("merge_commit_sha") or "").strip().lower()
    return {
        "merged": bool(view.get("merged")),
        "merge_commit_sha": sha if _FULL_SHA.match(sha) else None,
        "merged_by": str((view.get("merged_by") or {}).get("login") or "") or None,
        "state": view.get("state"),
    }


def _merged_record(repo: str, pr: str, head: str) -> dict[str, Any]:
    base: dict[str, Any] = {"repo": repo, "pr": int(pr), "granted_head": head}
    try:
        observed = merged_state(repo, pr)
    except RuntimeError as exc:
        return {
            **base,
            "status": "UNBOUND_QUEUE_ENTRY",
            "merge_commit_sha": None,
            "merged_by": None,
            "readback_error": str(exc),
            "reason": "merge readback failed; not certified",
        }
    sha = str(observed.get("merge_commit_sha") or "").strip().lower()
    if not observed.get("merged") or not _FULL_SHA.match(sha):
        return {
            **base,
            "status": "UNBOUND_QUEUE_ENTRY",
            "merge_commit_sha": None,
            "merged_by": observed.get("merged_by"),
            "reason": "merge readback did not confirm a merged commit for the granted head",
        }
    return {
        **base,
        "status": "MERGED",
        "merge_commit_sha": sha,
        "merged_by": observed.get("merged_by"),
    }


# #1338, cto_land.py:129-174.
def _observed_sha(value: Any) -> str | None:
    sha = str(value or "").strip().lower()
    return sha if _FULL_SHA.match(sha) else None


def _bound_row(
    outcome: dict[str, Any], repo: str, pr: str, head_sha: str, *, require_repo: bool
) -> str | None:
    if outcome.get("status") != "MERGED" or str(outcome.get("pr")) != str(pr):
        return None
    observed_repo = outcome.get("repo")
    if require_repo:
        if observed_repo is None or str(observed_repo) != repo:
            return None
    elif observed_repo is not None and str(observed_repo) != repo:
        return None
    observed_head = outcome.get("granted_head")
    if observed_head is None:
        observed_head = outcome.get("head_sha")
    if str(observed_head or "") != head_sha:
        return None
    return _observed_sha(outcome.get("merge_commit_sha"))


def _certified_merge(
    executor_record: dict[str, Any] | None, repo: str, pr: str, head_sha: str
) -> str | None:
    if not isinstance(executor_record, dict):
        return None
    queue = executor_record.get("queue")
    if isinstance(queue, list):
        outer = executor_record.get("repo")
        if outer is not None and str(outer) != repo:
            return None
        shas = [
            sha
            for outcome in queue
            if isinstance(outcome, dict)
            and (sha := _bound_row(outcome, repo, pr, head_sha, require_repo=False))
        ]
        return shas[0] if len(shas) == 1 else None
    if executor_record.get("status") == "MERGED":
        return _bound_row(executor_record, repo, pr, head_sha, require_repo=True)
    return None


# #1335 cto_train.py:697-777, methods transcribed into minimal class context.
class Deferred(Exception):
    pass


class FakeGitHub:
    def __init__(self, result, readback):
        self.result = result
        self.readback = readback

    def merge(self, *_args):
        return self.result

    def pull(self, _pr):
        return self.readback


class Train:
    def __init__(self, result, readback):
        self.train = {"repo": REPO}
        self.base = "main"
        self.dry_run = False
        self.summary = {"merged": [], "deferred": []}
        self.gh = FakeGitHub(result, readback)

    def _queue_evidence(self, record: dict[str, Any], pr: int, head: str) -> dict[str, Any]:
        if "queue" not in record:
            return record
        outer = record.get("repo")
        if outer is not None and str(outer) != self.train["repo"]:
            raise Deferred(f"queue record is for repo {outer}, not {self.train['repo']}")
        rows = [
            row
            for row in record.get("queue") or []
            if isinstance(row, dict) and str(row.get("pr")) == str(pr)
        ]
        if len(rows) != 1:
            raise Deferred(f"queue record does not bind #{pr} exactly once")
        row = rows[0]
        row_repo = row.get("repo")
        if row_repo is not None and str(row_repo) != self.train["repo"]:
            raise Deferred(f"queue row is for repo {row_repo}, not {self.train['repo']}")
        for key in ("granted_head", "head_sha"):
            granted = row.get(key)
            if granted is not None and str(granted) != head:
                raise Deferred(f"queue row head {granted} is not the granted head {head}")
        return row

    def _merge(self, ready: dict[str, Any]) -> None:
        pr, head = int(ready["pr"]), str(ready["head"])
        if self.dry_run:
            self.summary["would_merge"].append(ready)
            return
        result = self.gh.merge(pr, head, (self.base,))
        record = result.get("record") or {}
        if not isinstance(record, dict):
            record = {}
        line = result.get("status_line")
        evidence = self._queue_evidence(record, pr, head)
        status = line[0] if line else evidence.get("status")
        nested = "queue" in record
        if status == "QUEUED" and result.get("rc") in (0, 3):
            row_status = evidence.get("status")
            if nested and row_status not in (None, "QUEUED", "MERGE_PENDING"):
                raise Deferred("queue status line QUEUED contradicts the row")
            self.summary.setdefault("queued", []).append({**ready, "status": "QUEUED"})
            return
        if status in ("REFUSED", "DEQUEUE_UNSUPPORTED"):
            reason = (line[1] if line else "") or evidence.get("reason") or result.get("stderr")
            raise Deferred(
                f"executor {status} (exit {result.get('rc')}): {reason or 'no reason given'}"
            )
        sha = evidence.get("merge_commit_sha") if nested else record.get("merge_commit_sha")
        if status == "MERGED" and result.get("rc") == 0 and not sha:
            raise Deferred(
                "executor reported MERGED without merge_commit_sha; not counted as merged"
            )
        if result.get("rc") != 0 or status != "MERGED":
            reason = (
                evidence.get("reason")
                or record.get("reason")
                or result.get("stderr")
                or "no record"
            )
            raise Deferred(
                f"executor did not merge (exit {result.get('rc')}, "
                f"{evidence.get('status') or record.get('status') or 'no status'}): {reason}"
            )
        try:
            after = self.gh.pull(pr)
        except RuntimeError as exc:
            raise Deferred(f"merge reported but GitHub state unreadable ({exc})") from exc
        if not after.get("merged"):
            raise Deferred("executor reported MERGED but GitHub does not show it merged")
        observed = after.get("merge_commit_sha") or sha
        if nested and str(observed or "") != str(sha):
            raise Deferred("GitHub merge commit does not match the queue row merge_commit_sha")
        self.summary["merged"].append(
            {
                **ready,
                "merge_commit_sha": sha if nested else observed,
                "merged_by": evidence.get("merged_by"),
                "method": evidence.get("method"),
            }
        )

    def _queue_holds_the_rest(self) -> bool:
        if self.summary.get("queued"):
            return True
        return any(
            "DEQUEUE_UNSUPPORTED" in str(item.get("reason") or "")
            for item in self.summary["deferred"]
        )


# #1322 open_pr_after_gate.sh:306-330. Heredoc body transcribed as a function.
def publish_kind(data, repo, base):
    # nosemgrep: l9.baseline.python.broad-except -- faithful #1322 transcription
    try:
        queues = data["queues"]
        if not isinstance(queues, list):
            raise ValueError("queues is not a list")
        found = set()
        for entry in queues:
            if not isinstance(entry, dict):
                raise ValueError("queue entry is not an object")
            listed_repo = str(entry.get("repo") or "")
            listed_base = str(entry.get("base") or "")
            if "/" not in listed_repo or not listed_base or any(ch.isspace() for ch in listed_base):
                raise ValueError("queue entry is not owner/name and one branch")
            key = (listed_repo.lower(), listed_base)
            if key in found:
                raise ValueError(f"duplicate {listed_repo}@{listed_base}")
            found.add(key)
        hit = (repo.lower(), base) in found
    except Exception:
        return "error"
    return "queue" if hit else "plain"


# #1341 lane_graph.py:38-44, 89-96, 149-164. Exact extraction logic,
# applied to four verbatim dependency cells of the real campaign matrix.
_TOKEN = r"[A-Z][A-Za-z]*\d*[a-z]?"
_TOKEN_RE = re.compile(rf"\b{_TOKEN}\b")
_LANE_SHAPE_RE = re.compile(r"\b(?:X?G\d+[a-z]?|MQ[a-z])\b")
_BEFORE_RE = re.compile(rf"\bbefore\s+{_TOKEN}(?:\s*(?:,|/|and)\s*{_TOKEN})*")


class LaneGraphError(ValueError):
    pass


def _dependency_ids(cell: str, lane: str, known: set[str]) -> tuple[list[str], list[str]]:
    text = _BEFORE_RE.sub(" ", cell)
    internal = {token for token in _TOKEN_RE.findall(text) if token in known}
    external = {token for token in _LANE_SHAPE_RE.findall(text) if token not in known}
    internal.discard(lane)
    return sorted(internal), sorted(external)


def graph_subset(cells):
    known = set(cells)
    lanes = [
        {"id": k, "depends_on": _dependency_ids(v, k, known)[0], "depends_text": v}
        for k, v in cells.items()
    ]
    by_id = {lane["id"]: lane for lane in lanes}
    for lane in lanes:
        for match in _BEFORE_RE.finditer(lane["depends_text"]):
            for target in _TOKEN_RE.findall(match.group(0)):
                if target == lane["id"]:
                    raise LaneGraphError(f"{lane['id']} says before itself")
                other = by_id.get(target)
                if other is None:
                    raise LaneGraphError(
                        f"{lane['id']} says before {target}, which is not a lane in this matrix"
                    )
                if lane["id"] not in other["depends_on"]:
                    other["depends_on"] = sorted([*other["depends_on"], lane["id"]])
    return {lane["id"]: lane["depends_on"] for lane in lanes}


def cycles(graph):
    found = []

    def visit(node, path):
        if node in path:
            found.append(path[path.index(node) :] + [node])
            return
        for dep in graph[node]:
            visit(dep, path + [node])

    for node in graph:
        visit(node, [])
    return found


row = {"status": "MERGED", "repo": REPO, "pr": 7, "granted_head": A, "merge_commit_sha": M}


def envelope(rows, outer=REPO):
    return {"repo": outer, "queue": rows}


def run_train(record, readback, line=("MERGED", ""), rc=0):
    train = Train({"record": record, "status_line": line, "rc": rc}, readback)
    try:
        train._merge({"pr": 7, "head": A})
    except Deferred:
        return False
    return bool(train.summary["merged"])


def run():
    valid_readback = {"merged": True, "head": {"sha": A}, "merge_commit_sha": M}
    REST.update(valid_readback)
    checks = [("CONTROL #1332 valid readback", _merged_record(REPO, "7", A)["status"] == "MERGED")]
    REST["head"] = {"sha": B}
    checks.append(
        (
            "R01 #1332 contradictory final REST head rejected",
            _merged_record(REPO, "7", A)["status"] != "MERGED",
        )
    )
    REST["head"] = {"sha": A}
    REST["merge_commit_sha"] = "bad"
    checks.append(
        ("CONTROL #1332 invalid SHA refused", _merged_record(REPO, "7", A)["status"] != "MERGED")
    )
    checks.extend(
        [
            ("CONTROL #1338 valid envelope", _certified_merge(envelope([row]), REPO, "7", A) == M),
            (
                "R02 #1338 both repository identities missing",
                _certified_merge(
                    {"queue": [{k: v for k, v in row.items() if k != "repo"}]}, REPO, "7", A
                )
                is None,
            ),
            (
                "R03 #1338 contradictory aliases",
                _certified_merge(envelope([{**row, "head_sha": B}]), REPO, "7", A) is None,
            ),
            (
                "R04 #1338 matching row plus conflicting same-PR row",
                _certified_merge(envelope([row, {**row, "granted_head": B}]), REPO, "7", A) is None,
            ),
            ("CONTROL #1335 valid envelope", run_train(envelope([row]), valid_readback)),
            (
                "R05 #1335 missing head",
                not run_train(
                    envelope([{k: v for k, v in row.items() if k != "granted_head"}]),
                    valid_readback,
                ),
            ),
            (
                "R06 #1335 contradictory row status",
                not run_train(envelope([{**row, "status": "MERGE_PENDING"}]), valid_readback),
            ),
            (
                "R07 #1335 missing final readback SHA",
                not run_train(envelope([row]), {"merged": True, "head": {"sha": A}}),
            ),
            (
                "R08 #1335 wrong final head",
                not run_train(envelope([row]), {**valid_readback, "head": {"sha": B}}),
            ),
            (
                "R09 #1335 invalid merge SHA",
                not run_train(
                    envelope([{**row, "merge_commit_sha": "bad"}]),
                    {"merged": True, "merge_commit_sha": "bad"},
                ),
            ),
            (
                "CONTROL #1322 repo case folded",
                publish_kind({"queues": [{"repo": REPO.lower(), "base": "main"}]}, REPO, "main")
                == "queue",
            ),
            (
                "R10 #1322 wrong schema rejected",
                publish_kind({"schema": "wrong", "queues": []}, REPO, "main") == "error",
            ),
            (
                "R11 #1322 wildcard branch rejected",
                publish_kind({"queues": [{"repo": REPO, "base": "ma*"}]}, REPO, "main") == "error",
            ),
            (
                "R12 #1322 malformed repo rejected",
                publish_kind({"queues": [{"repo": "too/many/parts", "base": "main"}]}, REPO, "main")
                == "error",
            ),
        ]
    )
    matrix = {
        "G03a": "G26 for the auditor mode name (text can land first, marked BLOCKED)",
        "G28": "`.github` v3.46.0 admitted; before G26; sequenced with G03a/G03b",
        "G26": "XG1 admitted and released",
        "G03b": "after G03a (same file); after G04a (documents its commands)",
        "G04a": "none",  # placeholder node, irrelevant to the demonstrated cycle
    }
    g = graph_subset(matrix)
    checks.append(("CONTROL #1341 reverse edge added", "G28" in g["G26"]))
    checks.append(("R13 #1341 actual internal dependency subset is acyclic", not cycles(g)))
    for title, passed in checks:
        print(("PASS" if passed else "FAIL"), title)
    print("Cycle witness:", " -> ".join(cycles(g)[0]) if cycles(g) else "none")
    red = [p for t, p in checks if t.startswith("R")]
    controls = [p for t, p in checks if t.startswith("CONTROL")]
    print(
        f"Desired-behavior red checks: {red.count(False)}/{len(red)} failed; "
        f"positive controls: {controls.count(True)}/{len(controls)} passed"
    )
    return 1 if not all(red) or not all(controls) else 0


if __name__ == "__main__":
    raise SystemExit(run())

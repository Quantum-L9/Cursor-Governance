"""CU-HARVEST-12-17 L3: Assurance calibration in SHADOW (advisory only; posts nothing).

For each pull request merged in the window whose head has a Core analyze receipt
(``l9-core-analyze-receipt-*`` artifact, ``l9.core-analyze-receipt/v4``):

1. project the receipt with the released SDK (``l9-ci observation project-tests
   --mode shadow``), exactly as Core ``tools/nightly_shadow.py`` does;
2. admit and evaluate it through released Harness 2.0.4
   (``l9-harness assurance --executable <l9-assurance 2.2.0> admit|evaluate -- ...``),
   profile ``l9.pull-request``, policy ``l9.organization-default``;
3. record the decision verdict and the L9.CI.TESTS control's status and reason code;
4. join that with the merge outcome and any revert or fix within 72 h, read from
   the merged-PR list and the default-branch commits.

Usage:
  calibrate.py --tools <bin dir> --core <core clone> --evidence <calibration dir>
               --cache <scratch dir> --t0 <ISO> --out <results.jsonl> <repo> ...
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

PROFILE = "l9.pull-request"
POLICY = "l9.organization-default"
WINDOW_START = "2026-12-03T00:00:00Z"


def iso(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def gh_get(path: str) -> bytes:
    return subprocess.run(
        ["gh", "api", "--method", "GET", path], check=True, capture_output=True
    ).stdout


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def commits(repo: str, since: str) -> list[dict]:
    out: list[dict] = []
    for page in range(1, 31):
        batch = json.loads(
            gh_get(
                f"repos/Quantum-L9/{repo}/commits?sha=main&since={since}&per_page=100&page={page}"
            )
        )
        out.extend(
            {
                "sha": c["sha"],
                "date": c["commit"]["committer"]["date"],
                "message": c["commit"]["message"],
            }
            for c in batch
        )
        if len(batch) < 100:
            break
    return out


def follow_ups(pr: dict, prs: list[dict], log: list[dict], t0: dt.datetime) -> dict:
    merged = iso(pr["merged_at"])
    horizon = merged + dt.timedelta(hours=72)
    ref = re.compile(rf"(?:#|pull/){pr['number']}\b")
    hits = []
    for c in log:
        when = iso(c["date"])
        if not (merged < when <= horizon):
            continue
        msg = c["message"]
        first = msg.splitlines()[0] if msg else ""
        revert = re.search(r"\brevert", first, re.I) and (
            ref.search(msg) or pr["merge_commit_sha"] in msg or pr["title"] in msg
        )
        fix = re.match(r"\s*(fix|hotfix)\b", first, re.I) and ref.search(msg)
        if revert or fix:
            hits.append(
                {
                    "kind": "revert" if revert else "fix",
                    "sha": c["sha"],
                    "date": c["date"],
                    "subject": first[:160],
                }
            )
    return {"window_complete": horizon <= t0, "horizon": horizon.isoformat(), "follow_ups": hits}


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def evaluate_one(repo: str, pr: dict, receipt: dict, tools: Path, digest: str, cache: Path) -> dict:
    work = cache / repo / str(pr["number"])
    work.mkdir(parents=True, exist_ok=True)
    zpath = work / "receipt.zip"
    if not zpath.exists():
        zpath.write_bytes(gh_get(f"repos/Quantum-L9/{repo}/actions/artifacts/{receipt['id']}/zip"))
    rdir = work / "receipt"
    with zipfile.ZipFile(zpath) as z:
        z.extractall(rdir)
    rpath = rdir / "l9-core-analyze-receipt.json"
    record: dict = {
        "repo": f"Quantum-L9/{repo}",
        "pr": pr["number"],
        "head_sha": pr["head_sha"],
        "merged_at": pr["merged_at"],
        "receipt_artifact_id": receipt["id"],
        "receipt_run_id": receipt["run_id"],
    }
    if not rpath.is_file():
        record["status"] = "receipt-unreadable"
        return record
    body = json.loads(rpath.read_text())
    record["receipt_sha256"] = sha256(rpath)
    record["receipt_result"] = (body.get("verdict") or {}).get("result")
    record["receipt_tested_revision"] = body.get("tested_revision")
    # The subject is the revision Core tested (a pull_request run tests the PR's
    # merge-preview commit, refs/pull/<n>/merge), as nightly_shadow requires the
    # receipt's tested revision to be the subject. A receipt whose requested and
    # tested revisions differ binds no subject.
    revision = body.get("tested_revision")
    record["subject_revision"] = revision
    record["subject_is_pr_head"] = revision == pr["head_sha"]
    if not revision or revision != body.get("requested_revision"):
        record["status"] = "drift"
        return record
    obs = work / "obs"
    obs.mkdir(exist_ok=True)
    when = receipt["created_at"]
    proj = run(
        [
            str(tools / "l9-ci"),
            "observation",
            "project-tests",
            "--input",
            str(rpath),
            "--repository",
            f"Quantum-L9/{repo}",
            "--revision",
            revision,
            "--configuration-digest",
            digest,
            "--run-id",
            str(body.get("run_id")),
            "--attempt",
            str(body.get("run_attempt")),
            "--started-at",
            when,
            "--completed-at",
            when,
            "--mode",
            "shadow",
            "--output",
            str(obs / "tests.json"),
            "--format",
            "json",
        ],
        work,
    )
    record["project_exit"] = proj.returncode
    if proj.returncode != 0 or not (obs / "tests.json").is_file():
        record["status"] = "projection-refused"
        return record
    owner, name = "Quantum-L9", repo
    (work / "subject.json").write_text(
        json.dumps(
            {
                "kind": "git-revision",
                "repository": {"host": "github.com", "owner": owner, "name": name},
                "revision": {"commit": revision},
            },
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    harness = [str(tools / "l9-harness"), "assurance", "--executable", str(tools / "l9-assurance")]
    adm = run(
        harness
        + [
            "admit",
            "--",
            "--subject",
            "subject.json",
            "--input",
            "obs",
            "--received-at",
            when,
            "--output",
            "admitted",
        ],
        work,
    )
    report = work / "admitted" / "admission-report.json"
    if adm.returncode != 0 or not report.is_file():
        record["status"] = "admit-malfunction"
        return record
    rep = json.loads(report.read_text())
    record["admission"] = {
        "accepted": len(rep.get("accepted", [])),
        "rejected": rep.get("rejectedCount"),
        "quarantined": rep.get("quarantinedCount"),
    }
    ev = run(
        harness
        + [
            "evaluate",
            "--",
            "--subject",
            "subject.json",
            "--evidence",
            "admitted/accepted",
            "--profile",
            PROFILE,
            "--policy",
            POLICY,
            "--evaluation-time",
            when,
            "--output",
            "evaluation",
        ],
        work,
    )
    decision = work / "evaluation" / "decision.json"
    if not decision.is_file():
        record["status"] = "evaluate-malfunction"
        record["evaluate_exit"] = ev.returncode
        return record
    d = json.loads(decision.read_text())
    record["decision_sha256"] = sha256(decision)
    record["verdict"] = d.get("verdict")
    tests = next(
        (c for c in d.get("controlResults", []) if c.get("controlId") == "L9.CI.TESTS"), None
    )
    record["tests_status"] = tests.get("status") if tests else None
    record["tests_codes"] = [r.get("code") for r in (tests or {}).get("reasons", [])]
    record["status"] = "evaluated"
    return record


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tools", type=Path, required=True)
    ap.add_argument("--core", type=Path, required=True)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--t0", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("repos", nargs="+")
    args = ap.parse_args()
    t0 = iso(args.t0)
    digest = sha256(args.core / ".github" / "workflows" / "org-ci.yml")
    results = []
    for repo in args.repos:
        prs = [
            json.loads(line)
            for line in (args.evidence / f"{repo}.prs.jsonl").read_text().splitlines()
            if line
        ]
        receipts = [
            json.loads(line)
            for line in (args.evidence / f"{repo}.receipts.jsonl").read_text().splitlines()
            if line
        ]
        log = commits(repo, WINDOW_START)
        (args.cache / repo).mkdir(parents=True, exist_ok=True)
        for pr in sorted(prs, key=lambda p: p["number"]):
            mine = sorted(
                (r for r in receipts if r["head_sha"] == pr["head_sha"] and not r["expired"]),
                key=lambda r: r["created_at"],
            )
            if not mine:
                continue
            rec = evaluate_one(repo, pr, mine[-1], args.tools, digest, args.cache)
            rec.update(follow_ups(pr, prs, log, t0))
            results.append(rec)
    args.out.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in results))
    print(len(results), "records; configuration digest", digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

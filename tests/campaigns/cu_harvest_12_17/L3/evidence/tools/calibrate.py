# ruff: noqa: E501
# Long lines here are tool-provenance and definition strings copied verbatim into summary.json.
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


def commits(repo: str, since: str, until: str) -> list[dict]:
    """Default-branch commits in [since, until]. ``until`` is T0, so a re-run reads the
    same pinned sample however far main has moved since (CTO REMEDIATE CU-R8)."""
    out: list[dict] = []
    for page in range(1, 31):
        batch = json.loads(
            gh_get(
                f"repos/Quantum-L9/{repo}/commits?sha=main&since={since}&until={until}"
                f"&per_page=100&page={page}"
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
    full = merged + dt.timedelta(hours=72)
    # A follow-up counts only up to min(T0, merge + 72 h): nothing after T0 is evidence.
    horizon = min(t0, full)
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
    return {"window_complete": full <= t0, "horizon": horizon.isoformat(), "follow_ups": hits}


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
        log = commits(repo, WINDOW_START, args.t0)
        (args.cache / repo).mkdir(parents=True, exist_ok=True)
        for pr in sorted(prs, key=lambda p: p["number"]):
            # Pinned sample: the committed PR and receipt lists, and only receipts that
            # existed at T0 (CTO REMEDIATE CU-R8).
            mine = sorted(
                (
                    r
                    for r in receipts
                    if r["head_sha"] == pr["head_sha"]
                    and not r["expired"]
                    and iso(r["created_at"]) <= t0
                ),
                key=lambda r: r["created_at"],
            )
            if not mine:
                continue
            rec = evaluate_one(repo, pr, mine[-1], args.tools, digest, args.cache)
            rec.update(follow_ups(pr, prs, log, t0))
            results.append(rec)
    args.out.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in results))
    summary = summarize(results, digest)
    (args.out.parent / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(len(results), "records; configuration digest", digest, ";", summary["agreement"])
    return 0


TOOLS = {
    "assurance": "l9-assurance 2.2.0 (tag v2.2.0 @58d78b658f348e5d4b0850e499a822efdd87da62, installed from tag source; release asset digest not read: REST refused)",
    "harness": "l9-harness 2.0.4 (tag v2.0.4 @2849072d14ab772d9cdf7f02a2360d537994f6ed, same)",
    "sdk": "l9-ci-sdk 2.4.0 (tag v2.4.0 @8d866bc06cb70da23cb52f30c1da92cafdda0216, same) observation project-tests --mode shadow",
    "profile": PROFILE,
    "policy": POLICY,
}


def summarize(results: list[dict], digest: str) -> dict:
    """The SHADOW calibration figures, recomputed from the result records alone."""
    ev = [r for r in results if r.get("status") == "evaluated"]

    def counts(key) -> dict:
        out: dict[str, int] = {}
        for r in ev:
            out[key(r)] = out.get(key(r), 0) + 1
        return dict(sorted(out.items()))

    scored = [r for r in ev if r["tests_status"] != "indeterminate"]
    agree = [r for r in scored if r["tests_status"] == "pass" and not r["follow_ups"]]
    complete = [r for r in scored if r["window_complete"]]
    complete_agree = [r for r in complete if r["tests_status"] == "pass" and not r["follow_ups"]]
    rate = round(len(agree) / len(scored), 3) if scored else "UNKNOWN"
    abstention = round(sum(1 for r in ev if r["tests_status"] == "indeterminate") / len(ev), 3)
    detail = {
        "verdict_level": {
            "n_determinate": sum(1 for r in ev if r["verdict"] != "indeterminate"),
            "rate": "UNKNOWN (every decision verdict is indeterminate: only l9.tests evidence exists, the other six controls have no observation)",
        },
        "tests_control_all_windows": {"n": len(scored), "agree": len(agree), "rate": rate},
        "tests_control_complete_windows": {"n": len(complete), "agree": len(complete_agree)},
        "abstention_rate": abstention,
        "definition": "agree = L9.CI.TESTS pass and no fix/revert commit referencing the PR within min(T0, merge + 72 h), or fail and such a follow-up; indeterminate is an abstention, not scored",
    }
    return {
        "schema": "cu-harvest-12-17/L3-calibration-summary/v1",
        "shadow": True,
        "advisory": True,
        "tools": {
            **TOOLS,
            "configuration_digest": f"sha256 of l9-ci-core .github/workflows/org-ci.yml at 0005e7d2f361 = {digest}",
        },
        "population": {
            "merged_prs_in_window_with_receipt": len(results),
            "evaluated": len(ev),
            "projection_refused": sum(
                1 for r in results if r.get("status") == "projection-refused"
            ),
            "subject": "the revision Core tested (PR merge-preview commit); never the PR head",
        },
        "verdict_codes": counts(lambda r: r["verdict"]),
        "tests_control_codes": counts(lambda r: "+".join(r["tests_codes"])),
        "outcome_join": {
            "merged": len(ev),
            "follow_up_fix_or_revert_72h": sum(1 for r in ev if r["follow_ups"]),
            "window_complete": sum(1 for r in ev if r["window_complete"]),
        },
        "agreement": (
            f"tests-control {len(agree)}/{len(scored)} ({rate}); complete-window "
            f"{len(complete_agree)}/{len(complete)}; verdict-level UNKNOWN; abstention {abstention}"
        ),
        "n_evaluated": len(ev),
        "agreement_detail": detail,
    }


if __name__ == "__main__":
    raise SystemExit(main())

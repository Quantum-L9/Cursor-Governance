#!/usr/bin/env python3
"""Source-grounded check of the launchable orders against each repository at its pinned base.

Usage:
    python3 tools/verify_sources.py --repos /home/user            # check
    python3 tools/verify_sources.py --repos /home/user --self-test

Reads only: `git show <sha>:<path>` in the local checkout, else the REST contents API
(`gh api repos/Quantum-L9/<repo>/contents/<path>?ref=<sha>`). Writes nothing.

Checks, for every READY_LOCAL / READY_STACKED order that writes a repository:
  1. each write_scope path exists at the base, or its entry is marked `(new` / `new ...)`;
     an entry marked `(delete)` must exist;
  2. each `make <target>` validation command names a target defined at the base by the
     repository's Makefile or Repo.mk; when the order itself writes the Makefile (stamp),
     targets are resolved from Core's facade template at the Core pin instead.
A path or target that cannot be read at all is UNVERIFIABLE and fails the run: absence of
evidence is not a pass.
"""

from __future__ import annotations

import argparse
import base64
import copy
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAUNCHABLE = {"READY_LOCAL", "READY_STACKED"}
SHA = re.compile(r"\b[0-9a-f]{40}\b")
TARGET = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:(?!=)", re.M)
ORG = "Quantum-L9"


class Reader:
    def __init__(self, repos: pathlib.Path) -> None:
        self.repos = repos
        self.cache: dict[tuple[str, str, str], str | None] = {}

    def text(self, repo: str, sha: str, path: str) -> str | None:
        key = (repo, sha, path)
        if key not in self.cache:
            self.cache[key] = self._read(repo, sha, path)
        return self.cache[key]

    def _read(self, repo: str, sha: str, path: str) -> str | None:
        checkout = self.repos / repo
        if checkout.is_dir():
            r = subprocess.run(
                ["git", "-C", str(checkout), "show", f"{sha}:{path}"],
                capture_output=True,
                text=True,
            )
            if r.returncode == 0:
                return r.stdout
            known = subprocess.run(
                ["git", "-C", str(checkout), "cat-file", "-e", f"{sha}^{{commit}}"],
                capture_output=True,
            )
            if known.returncode == 0:
                return None  # commit present locally, path absent
        r = subprocess.run(
            ["gh", "api", "--method", "GET", f"repos/{ORG}/{repo}/contents/{path}?ref={sha}"],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            return None if "Not Found" in (r.stdout + r.stderr) else "\0UNVERIFIABLE"
        body = json.loads(r.stdout)
        if isinstance(body, list):
            return "\0DIR"
        return base64.b64decode(body.get("content", "")).decode("utf-8", "replace")


def scope_path(entry: str) -> tuple[str, str]:
    head, _, note = entry.partition(" (")
    head = head.strip()
    if head.startswith("none"):
        return "", ""
    return re.sub(r":\d+(-\d+)?$", "", head), note


def exists(reader: Reader, repo: str, sha: str, path: str) -> bool | None:
    got = reader.text(repo, sha, path.rstrip("/"))
    if got == "\0UNVERIFIABLE":
        return None
    return got is not None


def targets(reader: Reader, repo: str, sha: str) -> set[str] | None:
    found: set[str] = set()
    seen = False
    for name in ("Makefile", "Repo.mk"):
        t = reader.text(repo, sha, name)
        if t == "\0UNVERIFIABLE":
            return None
        if t:
            seen = True
            found |= set(TARGET.findall(t))
    return found if seen else set()


def facade_targets(reader: Reader, doc: dict, facade: str) -> set[str] | None:
    core = doc["source_heads"]["l9-ci-core"]
    t = reader.text("l9-ci-core", core, f"tools/l9_repo/facades/{facade}.mk")
    if t is None or t == "\0UNVERIFIABLE":
        return None
    return set(TARGET.findall(t))


def live_pr_head(repo: str, number: str) -> str | None:
    r = subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "GET",
            f"repos/{ORG}/{repo}/pulls/{number}",
            "--jq",
            '.state + " " + .head.sha',
        ],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        return None
    state, _, sha = r.stdout.strip().partition(" ")
    return sha if state == "open" else f"{state}:{sha}"


CLOSED_STATES = {"MERGED"}  # amendment A2: a merged lane is not launched, so not re-checked


def closed(o: dict) -> bool:
    return (o.get("lane_state") or {}).get("state") in CLOSED_STATES


def merged_heads(doc: dict) -> dict[str, set[str]]:
    """A2: the final head each merged lane PR was merged at, keyed `<repo>#<n>`."""
    out: dict[str, set[str]] = {}
    for o in doc["orders"]:
        st = o.get("lane_state") or {}
        if st.get("state") not in CLOSED_STATES:
            continue
        for p in st.get("prs", []):
            out.setdefault(p["pr"], set()).add(p["pr_head"])
    return out


def check_pr_heads(doc: dict, live=live_pr_head) -> list[str]:
    errs = []
    final = merged_heads(doc)
    for key, recorded in doc.get("pr_heads", {}).items():
        repo, number = key.split("#")
        got = live(repo, number)
        if got is None:
            errs.append(f"{key}: UNVERIFIABLE live head")
        elif got.startswith("closed:") and got[len("closed:") :] in final.get(key, set()):
            continue  # merged at the head its lane_state records
        elif got != recorded:
            errs.append(f"{key}: recorded head {recorded[:8]} but live is {got[:16]} (plan stale)")
    return errs


def check(doc: dict, reader: Reader) -> list[str]:
    errs: list[str] = check_pr_heads(doc)
    for o in doc["orders"]:
        if o["readiness"] not in LAUNCHABLE or o.get("receipt_only") or closed(o):
            continue
        shas = SHA.findall(o["base"])
        if not shas:
            errs.append(f"{o['id']}: no base SHA")
            continue
        repo, sha = o["repo"], shas[0]
        writes_facade = False
        for entry in o["write_scope"]:
            path, note = scope_path(entry)
            if not path:
                continue
            if path == "Makefile" and "stamp" in note:
                writes_facade = True
            state = exists(reader, repo, sha, path)
            is_new = note.startswith("new") or " new " in f" {note} " or "stamp" in note
            if state is None:
                errs.append(f"{o['id']}: UNVERIFIABLE {repo}@{sha[:8]}:{path}")
            elif not state and not is_new:
                errs.append(f"{o['id']}: {path} absent at {sha[:8]} and not marked new")
            elif state and note.startswith("new") and not path.endswith("/"):
                errs.append(f"{o['id']}: {path} marked new but already exists at {sha[:8]}")
            elif not state and "delete" in note:
                errs.append(f"{o['id']}: {path} marked delete but absent at {sha[:8]}")
        cmds = [v for v in o["validation"] if v.startswith("make ")]
        if not cmds:
            continue
        if writes_facade:
            m = re.search(r"--facade (make-v\d)", o["behavior"])
            known = facade_targets(reader, doc, m.group(1)) if m else None
            origin = f"Core facade {m.group(1) if m else '?'}"
        else:
            known = targets(reader, repo, sha)
            origin = f"{repo}@{sha[:8]} Makefile/Repo.mk"
        if known is None:
            errs.append(f"{o['id']}: UNVERIFIABLE targets ({origin})")
            continue
        for c in cmds:
            t = c.split()[1]
            if t not in known:
                errs.append(f"{o['id']}: `make {t}` not defined by {origin}")
    return errs


def self_test(doc: dict, reader: Reader) -> int:
    baseline = check(doc, reader)
    if baseline:
        print("SELF-TEST FAIL: baseline is not clean:", baseline[0])
        return 1

    def order(d: dict, oid: str) -> dict:
        return next(o for o in d["orders"] if o["id"] == oid)

    cases = [
        (
            "nonexistent make target",
            "INT-DEEP",
            lambda o: o["validation"].append("make no-such-target"),
            "not defined",
        ),
        (
            "nonexistent write path",
            "INT-DEEP",
            lambda o: o["write_scope"].append("tests/nope/missing.py"),
            "not marked new",
        ),
        (
            "new file that already exists",
            "RES-FEEDBACK",
            lambda o: o["write_scope"].append(".github/workflows/resolver-feedback.yml (new)"),
            "already exists",
        ),
        (
            "delete of an absent file",
            "RES-VALIDATE",
            lambda o: o["write_scope"].append("src/gone.py (delete)"),
            "not marked new",
        ),
        (
            "facade target missing from Core template",
            "PR-ACTIVATE",
            lambda o: o["validation"].append("make repo-fantasy"),
            "not defined",
        ),
        ("base at an unknown commit", "LSP-PKG", lambda o: o.update(base="f" * 40), "UNVERIFIABLE"),
    ]
    failed = 0
    moved = check_pr_heads(doc, live=lambda repo, n: "c" * 40)
    closed = check_pr_heads(doc, live=lambda repo, n: "closed:" + "d" * 40)
    for name, errs, expect in (
        ("PR head moved", moved, "plan stale"),
        ("PR closed", closed, "plan stale"),
    ):
        ok = any(expect in e for e in errs)
        failed += not ok
        print(
            ("REJECTED " if ok else "ACCEPTED (control failed) ")
            + name
            + (f": {errs[0]}" if ok else "")
        )
    for name, oid, fn, expect in cases:
        d = copy.deepcopy(doc)
        # A2: these controls name lanes that have since merged; reopen the one under test so
        # the control still exercises the launch check.
        order(d, oid).pop("lane_state", None)
        fn(order(d, oid))
        hits = [e for e in check(d, reader) if expect in e]
        failed += not hits
        print(
            ("REJECTED " if hits else "ACCEPTED (control failed) ")
            + name
            + (f": {hits[0]}" if hits else "")
        )
    print("SOURCE SELF-TEST " + ("PASS" if not failed else f"FAIL ({failed})"))
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", type=pathlib.Path, required=True)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    doc = json.loads((ROOT / "campaign.json").read_text())
    reader = Reader(a.repos)
    if a.self_test:
        return self_test(doc, reader)
    errs = check(doc, reader)
    for e in errs:
        print("FAIL", e)
    n = sum(1 for o in doc["orders"] if o["readiness"] in LAUNCHABLE and not o.get("receipt_only"))
    print(("SOURCE CHECK FAIL" if errs else "SOURCE CHECK PASS") + f" ({n} writing orders)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())

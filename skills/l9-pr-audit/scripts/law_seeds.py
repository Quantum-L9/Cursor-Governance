"""Law-conformance seeds: the repository's own normative lines that a PR's diff touches.

CI cannot check a diff against rules written in prose, so the census does the mechanical half:
for each PR it reads the law files the parent named at ``prepare --law-file`` (at the PR head),
splits them into rules (a paragraph, a list item or a table row: law is wrapped prose, so the
normative word and the path it governs are rarely on one line), keeps every normative rule
(must, must not, never, shall, do not, forbidden, "No <thing>", "is never", any case), and keeps
the ones that name a changed path or quote, in a code span, something a changed line contains.
Each kept rule is a seed a lane must rule ``HOLDS`` or ``VIOLATED`` (semantic-lane.md
§ law_conformance). The judgment half stays the lane's.

The law files are the caller's input, never a list in this script: everything
repository-specific comes from the run (judgment.schema.json). No law file named means no
manifest, and ``probe_facts`` then leaves ``law_conformance`` NOT_DONE rather than skipped.

  law_seeds.py --clone CLONE --run-dir RUN [--law-file PATH ...]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from build_change_ledger import oid

SCHEMA = "l9.pr-audit.law-seeds/v1"
MANIFEST_SCHEMA = "l9.pr-audit.law-manifest/v1"
SEEDS_NAME = "law-seeds.json"
MANIFEST_NAME = "law-manifest.json"
MAX_SEEDS = 40
MIN_BASENAME = 6
MAX_RULE_CHARS = 400

NORMATIVE = re.compile(
    r"\b(?:must|never|shall|forbidden|do not|don't)\b|\bis never\b", re.IGNORECASE
)
# "No job is skipped by ...": a sentence or item opening with a capital "No".
NO_RULE = re.compile(r"(?:^|[.:;>*|-]\s*|\n\s*)No\s+[a-z`]")
CODE_SPAN = re.compile(r"`([^`\n]+)`")
# A line that starts a new rule even without a blank line before it.
RULE_START = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#|\|)")


# A code span is evidence only when it is distinctive: punctuation (`if:`, `continue-on-error`,
# `a.b`, `x/y`) or a long identifier. A bare common word (`push`, `git`) seeds noise.
DISTINCT_PUNCT = frozenset("_-./:()=[]$@")
MIN_SPAN_WORD = 8
MIN_SPAN = 3  # `if:` is the shortest rule-worthy span; `=` and `-x` are not


def distinctive(span: str) -> bool:
    if len(span) < MIN_SPAN:
        return False
    return bool(set(span) & DISTINCT_PUNCT) or len(span) >= MIN_SPAN_WORD


def in_diff(span: str, diff_text: str) -> bool:
    """``span`` occurs in the diff with no identifier character glued to either end."""
    pattern = r"(?<![\w])" + re.escape(span) + r"(?![\w])"
    return re.search(pattern, diff_text) is not None


def normative(text: str) -> bool:
    return bool(NORMATIVE.search(text) or NO_RULE.search(text))


def rules(text: str) -> list[tuple[int, int, str]]:
    """(first line, last line, text) of each paragraph, list item, heading or table row."""
    out: list[tuple[int, int, str]] = []
    start, buf = 0, []

    def flush(end: int) -> None:
        if buf:
            out.append((start, end, " ".join(x.strip() for x in buf)))

    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            flush(i - 1)
            buf = []
            continue
        if buf and (RULE_START.match(line) or buf[-1].lstrip().startswith(("#", "|"))):
            flush(i - 1)
            buf = []
        if not buf:
            start = i
        buf.append(line)
    flush(len(text.splitlines()))
    return out


def changed_lines(snapshot: dict[str, Any]) -> list[str]:
    """The added and removed lines of every patch, without the diff marker."""
    out = []
    for f in snapshot.get("files", []):
        for line in (f.get("patch") or "").splitlines():
            if line[:1] in "+-" and not line.startswith(("+++", "---")):
                out.append(line[1:])
    return out


def _path_keys(paths: list[str]) -> dict[str, str]:
    keys = {p: p for p in paths}
    for p in paths:
        base = p.rsplit("/", 1)[-1]
        if len(base) >= MIN_BASENAME:
            keys.setdefault(base, p)
    return keys


def seeds_for(pr: int, snapshot: dict[str, Any], law_texts: dict[str, str]) -> dict[str, Any]:
    """The seeds of one PR: path matches first, then code-span matches, capped."""
    paths = [f["path"] for f in snapshot.get("files", [])]
    path_keys = _path_keys(paths)
    diff_text = "\n".join(changed_lines(snapshot))
    matched: list[tuple[int, str, int, dict[str, Any]]] = []
    for source, text in sorted(law_texts.items()):
        for first, last, line in rules(text):
            if not normative(line):
                continue
            on = sorted(k for k in path_keys if k in line)
            rank = 0
            if not on:
                spans = {s.strip() for s in CODE_SPAN.findall(line)}
                on = sorted(s for s in spans if distinctive(s) and in_diff(s, diff_text))
                rank = 1
            if not on:
                continue
            locator = f"{source}:{first}" + (f"-{last}" if last > first else "")
            matched.append(
                (
                    rank,
                    source,
                    first,
                    {
                        "seed_id": oid("LAW", pr, locator, line),
                        "source": locator,
                        "rule": line[:MAX_RULE_CHARS],
                        "matched_on": on,
                        "match_kind": "PATH" if rank == 0 else "CODE_SPAN",
                    },
                )
            )
    # Path matches first, then document order: line 272 before line 1551, not as text.
    matched.sort(key=lambda r: r[:3])
    seeds = [r[3] for r in matched[:MAX_SEEDS]]
    return {"seeds": seeds, "matched_total": len(matched), "truncated": len(matched) > MAX_SEEDS}


def read_at(clone: Path, sha: str, path: str) -> str | None:
    done = subprocess.run(
        ["git", "-C", str(clone), "show", f"{sha}:{path}"], capture_output=True, text=True
    )
    return done.stdout if done.returncode == 0 else None


def plan(law_files: list[str], snaps: dict[int, dict[str, Any]], clone: Path) -> dict[str, Any]:
    """law-seeds.json for every PR of the run, law read at each PR's own head."""
    prs: dict[str, Any] = {}
    for n, snap in sorted(snaps.items()):
        texts, unreadable = {}, []
        for path in law_files:
            text = read_at(clone, snap["head_sha"], path)
            if text is None:
                unreadable.append(path)
            else:
                texts[path] = text
        prs[str(n)] = {**seeds_for(n, snap, texts), "unreadable": unreadable}
    return {"schema": SCHEMA, "law_files": list(law_files), "prs": prs}


def load(run: Path | None) -> dict[str, Any] | None:
    """The run's law-seeds.json, or None when prepare was given no law file."""
    if run is None:
        return None
    path = run / SEEDS_NAME
    return json.loads(path.read_text()) if path.is_file() else None


def seeds_of(law: dict[str, Any] | None, pr: int) -> list[dict[str, Any]] | None:
    """The PR's seeds; None when the run has no law manifest."""
    if law is None:
        return None
    return (law["prs"].get(str(pr)) or {}).get("seeds", [])


def ruling_errors(
    pr: int, rec: dict[str, Any], law: dict[str, Any] | None, finding_ids: set[str]
) -> list[str]:
    """Every way a lane's law_rulings for one PR fail to discharge its seeds."""
    seeds = seeds_of(law, pr)
    rulings = rec.get("law_rulings") or []
    if seeds is None:
        if rulings:
            return [f"PR #{pr} has law_rulings but the run has no {SEEDS_NAME} (no --law-file)"]
        return []
    errors = []
    known = {s["seed_id"]: s for s in seeds}
    ruled: set[str] = set()
    for r in rulings:
        sid = r["seed_id"]
        if sid not in known:
            errors.append(f"PR #{pr} law ruling names unknown seed {sid}")
            continue
        if sid in ruled:
            errors.append(f"PR #{pr} rules seed {sid} twice")
        ruled.add(sid)
        if len(r["locator"].split()) == 0:
            errors.append(f"PR #{pr} seed {sid} is ruled {r['ruling']} with no locator")
        if r["ruling"] == "VIOLATED" and not set(r.get("finding_ids") or []) & finding_ids:
            errors.append(
                f"PR #{pr} seed {sid} ({known[sid]['source']}) is VIOLATED but names no finding "
                "of this PR"
            )
    unruled = [s for s in seeds if s["seed_id"] not in ruled]
    for s in unruled:
        errors.append(
            f"PR #{pr} law seed {s['seed_id']} ({s['source']}: {s['rule'][:80]!r}) is not ruled: "
            "rule it HOLDS or VIOLATED in law_rulings"
        )
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--clone", required=True, type=Path)
    ap.add_argument("--run-dir", required=True, type=Path)
    ap.add_argument("--law-file", action="append", default=[])
    args = ap.parse_args()
    run: Path = args.run_dir
    if not args.law_file:
        print("law seeds: no --law-file; law_conformance stays the lanes' own NOT_DONE")
        return 0
    frozen = json.loads((run / "frozen-pr-set.json").read_text())
    snaps = {
        p["pr"]: json.loads((run / "snapshots" / f"pr-{p['pr']}.json").read_text())
        for p in frozen["prs"]
    }
    (run / MANIFEST_NAME).write_text(
        json.dumps({"schema": MANIFEST_SCHEMA, "law_files": args.law_file}, indent=1)
    )
    doc = plan(args.law_file, snaps, args.clone)
    (run / SEEDS_NAME).write_text(json.dumps(doc, indent=1))
    for n, row in doc["prs"].items():
        cut = f" (capped from {row['matched_total']})" if row["truncated"] else ""
        bad = f"; unreadable at head: {row['unreadable']}" if row["unreadable"] else ""
        print(f"   law seeds #{n}: {len(row['seeds'])}{cut}{bad}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

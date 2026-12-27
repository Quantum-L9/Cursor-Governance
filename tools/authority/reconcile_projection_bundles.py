#!/usr/bin/env python3
"""Reconcile the committed projection bundles with a Quantum-L9/.github revision.

A driver over what already exists; it holds no selector, digest, compiler or verifier of
its own:

- inventory: ``produce_projection_bundle.BUNDLES`` / ``BINDINGS`` and the committed locks;
- target: the admitted head the shared verifier resolves (``resolve_authority_main``,
  ``resolve_admitted_head``, ``currency_basis``), or an explicit ``--target``;
- impact: ``verify_canonical_binding.selection_currency`` per lock component (ADR-0056), so a
  bundle is affected exactly when what its profile selects changed, never because an
  unselected part of a source file moved;
- regeneration: ``produce_projection_bundle.main``, one bundle at a time;
- activation: each mode contract's own binding verifier (``projection_mode.run_verifier``).

Three uses, kept apart (Quantum-L9/.github admission-lifecycle: candidate, admitted,
evidence-ready, activated):

``--plan`` (default)   read-only impact at the target. Writes nothing.
``--candidate``        the target is NOT admitted law. Impact is reported and, with
                       ``--compiler``, the affected bundles are produced under
                       ``--output-root`` only. Nothing under ``generated/`` is written and
                       nothing is reported admitted or activated.
``--apply``            regenerate only the affected bundles in place. Refused unless the
                       target is the admitted head this verifier resolves.

``--verify`` adds the activation report: every binding a mode contract names, judged by its
own verifier in admitted mode, and which modes can load.

Statuses: CURRENT, AFFECTED (regenerable: only the selection moved), REBIND_REQUIRED (the
profile or composition profile itself changed or is gone: an owner-decided rebind, never
automatic), UNRESOLVED (Unknown; never read as current).

Exit codes: 0 every bundle current (and, with --verify, every mode loadable); 4 something is
affected or a mode is not loadable; 3 REBIND_REQUIRED or UNRESOLVED; 1 refused; 2 usage.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
REPORT_SCHEMA = "l9.projection-reconcile-report/v1"
CURRENT, AFFECTED, REBIND, UNRESOLVED = "CURRENT", "AFFECTED", "REBIND_REQUIRED", "UNRESOLVED"
_RANK = {CURRENT: 0, AFFECTED: 1, REBIND: 2, UNRESOLVED: 3}
BUNDLE_LOCK = "bundle.lock.json"
BINDING_LOCK = "binding.lock.json"
ADMITTED = "ADMITTED_AND_CURRENT"
# Bundles consumed outside a mode contract; verified by the same binding-parameterized path.
EXTRA_BINDINGS = ("skills/l9-global-architect/integrations/ARCHITECTURE_INTELLIGENCE_BINDING.yaml",)


class Refused(Exception):
    pass


def _module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise Refused(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _producer() -> ModuleType:
    return _module(
        "produce_projection_bundle", REPO / "tools/authority/produce_projection_bundle.py"
    )


def _verifier() -> ModuleType:
    return _module(
        "verify_canonical_binding",
        REPO / "skills/l9-coding-agent/scripts/verify_canonical_binding.py",
    )


def _tracked(rel: Path) -> bool:
    """Whether HEAD carries *rel*: a bundle half-removed by an interrupted run is still owed."""
    done = subprocess.run(
        ["git", "-C", str(REPO), "cat-file", "-e", f"HEAD:{rel.as_posix()}"],
        capture_output=True,
        check=False,
    )
    return done.returncode == 0


def inventory(producer: ModuleType) -> list[dict[str, Any]]:
    """Every bundle this repository commits: one entry per profile bundle and per binding."""
    found: list[dict[str, Any]] = []
    for ref, spec in sorted(producer.BUNDLES.items()):
        out: Path = spec["output"]
        if (REPO / out / BUNDLE_LOCK).is_file() or _tracked(out / BUNDLE_LOCK):
            found.append({"kind": "profile", "ref": ref, "output": out, "locks": [out]})
    for ref, spec in sorted(producer.BINDINGS.items()):
        out = spec["output"]
        if not ((REPO / out / BINDING_LOCK).is_file() or _tracked(out / BINDING_LOCK)):
            continue
        subs = sorted(p.parent.relative_to(REPO) for p in (REPO / out).glob(f"*/{BUNDLE_LOCK}"))
        found.append({"kind": "binding", "ref": ref, "output": out, "locks": subs})
    return found


def resolve_target(vcb: ModuleType, root: Path, explicit: str | None) -> dict[str, Any]:
    """The revision impact is judged at, and whether it is the admitted head."""
    main_tip = vcb.resolve_authority_main(root)
    admitted = vcb.resolve_admitted_head(root, main_tip)
    basis = vcb.currency_basis(root, main_tip, admitted) if admitted is not None else main_tip
    target: dict[str, Any] = {
        "authority_main": main_tip,
        "admitted_head": basis,
        "admitted_release": admitted["release"] if admitted else None,
        "activation_pending": list((admitted or {}).get("activation_pending") or []),
    }
    if explicit is None:
        revision = basis
    else:
        code, out, _ = vcb._git_raw(
            root, "rev-parse", "--verify", "--quiet", f"{explicit}^{{commit}}"
        )
        revision = out.decode("ascii", "replace").strip()
        if code != 0 or not revision:
            raise Refused(f"target {explicit} is not a commit in the authority checkout")
    target["revision"] = revision
    target["is_admitted_head"] = revision == basis
    return target


def _profile_digest(
    producer: ModuleType, root: Path, revision: str, catalog: str, key: str, ref: str
) -> str | None:
    entries = [
        e
        for e in (producer._git_show(root, revision, catalog) or {}).get(key, [])
        if isinstance(e, dict) and e.get("id") == ref
    ]
    return producer._canonical_digest(entries[0]) if len(entries) == 1 else None


def lock_impact(
    vcb: ModuleType, producer: ModuleType, root: Path, lock_dir: Path, revision: str
) -> dict[str, Any]:
    """One committed bundle against *revision*: is what it was cut from still what is selected?"""
    record: dict[str, Any] = {"bundle": lock_dir.as_posix(), "status": CURRENT, "reasons": []}
    try:
        lock = json.loads((REPO / lock_dir / BUNDLE_LOCK).read_text(encoding="utf-8"))
        profile = lock["projection_profile"]
        lock_revision = lock["authority"]["revision"]
        components = lock["components"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # An unreadable lock is an interrupted or damaged bundle: regenerate it.
        return {**record, "status": AFFECTED, "reasons": [f"LOCK_UNREADABLE: {type(exc).__name__}"]}
    record.update(profile_ref=profile["ref"], lock_revision=lock_revision)
    pins = [(producer.PROFILE_CATALOG, "projection_profiles", profile)]
    if isinstance(lock.get("composition_profile"), dict):
        pins.append((producer.COMPOSITION_CATALOG, "profiles", lock["composition_profile"]))
    for catalog, key, pin in pins:
        try:
            now = _profile_digest(producer, root, revision, catalog, key, pin["ref"])
        except producer.ProductionError as exc:
            return {**record, "status": UNRESOLVED, "reasons": [f"CATALOG_UNREADABLE: {exc}"]}
        if now != pin["digest"]:
            record["status"] = REBIND
            record["reasons"].append(
                f"{pin['ref']} is {'absent' if now is None else 'changed'} at {revision[:12]}"
            )
    if record["status"] == REBIND:
        return record
    worst = CURRENT
    for component in components:
        try:
            vcb.selection_currency(
                root,
                lock_revision=lock_revision,
                pin_revision=revision,
                profile_ref=profile["ref"],
                source_class=component["source_class"],
                source_ref=component["source_ref"],
                pinned_source_digest=component["source_digest"],
            )
        except vcb.Outcome as outcome:
            regenerable = (
                outcome.reason == "SOURCE_DIGEST_NOT_CURRENT"
                and outcome.detail.get("basis") == "selection"
            )
            status = AFFECTED if regenerable else UNRESOLVED
            worst = max(worst, status, key=_RANK.__getitem__)
            changes = outcome.detail.get("changes") or [outcome.reason]
            record["reasons"] += [f"{component['source_class']}: {c}" for c in changes]
    record["status"] = worst
    return record


def impact(
    vcb: ModuleType, producer: ModuleType, root: Path, revision: str
) -> list[dict[str, Any]]:
    report = []
    for item in inventory(producer):
        locks = [lock_impact(vcb, producer, root, d, revision) for d in item["locks"]]
        status = max((r["status"] for r in locks), key=_RANK.__getitem__, default=AFFECTED)
        entry: dict[str, Any] = {
            "kind": item["kind"],
            "ref": item["ref"],
            "output": item["output"].as_posix(),
            "status": status,
        }
        if item["kind"] == "profile" and locks:
            entry.update({k: v for k, v in locks[0].items() if k not in ("bundle", "status")})
        else:
            entry["domains"] = locks
            if not locks:
                entry["reasons"] = ["LOCK_UNREADABLE: no domain bundle on disk"]
        report.append(entry)
    return report


def mode_contracts() -> dict[str, list[dict[str, Any]]]:
    """``mode -> [{ref, binding, required}]`` from every mode contract that selects projections."""
    modes: dict[str, list[dict[str, Any]]] = {}
    for path in sorted((REPO / "governance").glob("*-mode/MODE.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        entries = (doc.get("selection") or {}).get("projections")
        if isinstance(entries, list) and entries:
            modes[path.parent.name.removesuffix("-mode")] = [
                {"ref": e["ref"], "binding": e["binding"], "required": bool(e.get("required"))}
                for e in entries
                if isinstance(e, dict) and e.get("ref") and e.get("binding")
            ]
    return modes


def affected_modes(bundles: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Which mode contracts select a profile whose bundle is not current."""
    stale = {b["ref"] for b in bundles if b["kind"] == "profile" and b["status"] != CURRENT}
    hit = {
        mode: sorted(e["ref"] for e in entries if e["ref"] in stale)
        for mode, entries in mode_contracts().items()
    }
    return {mode: refs for mode, refs in hit.items() if refs}


def activation(root: Path) -> dict[str, Any]:
    """Every mode binding judged by its own verifier, admitted mode. Observational."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from ops.autonomy.projection_mode import run_verifier  # noqa: PLC0415

    modes = mode_contracts()
    bindings = sorted(
        {e["binding"] for entries in modes.values() for e in entries} | set(EXTRA_BINDINGS)
    )
    verdicts: dict[str, dict[str, Any]] = {}
    for binding in bindings:
        result = run_verifier(REPO / binding, root)
        detail = result.get("detail") if isinstance(result.get("detail"), dict) else {}
        verdicts[binding] = {
            "status": result.get("status"),
            "reason": result.get("reason"),
            **{k: detail[k] for k in ("admitted_release", "cause", "changes") if k in detail},
        }
    loadable = {}
    for mode, entries in modes.items():
        blockers = [
            e["ref"]
            for e in entries
            if e["required"] and verdicts[e["binding"]]["status"] != ADMITTED
        ]
        loadable[mode] = {"loadable": not blockers, "blockers": blockers}
    return {"bindings": verdicts, "modes": loadable}


def regenerate(
    producer: ModuleType,
    entry: dict[str, Any],
    *,
    root: Path,
    revision: str,
    compiler: str,
    compiler_revision: str,
    output: Path,
) -> int:
    """One bundle through the existing producer CLI (temp directory, then replace)."""
    return int(
        producer.main(
            [
                "--binding" if entry["kind"] == "binding" else "--profile",
                entry["ref"],
                "--authority-root",
                str(root),
                "--authority-revision",
                revision,
                "--compiler-revision",
                compiler_revision,
                "--compiler",
                compiler,
                "--output",
                str(output),
            ]
        )
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--authority-root", type=Path, required=True, help="Quantum-L9/.github checkout"
    )
    parser.add_argument(
        "--target", help="authority revision to judge at (default: the admitted head)"
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--plan", action="store_true", help="read-only impact (default)")
    action.add_argument(
        "--candidate", action="store_true", help="the target is unadmitted; scratch only"
    )
    action.add_argument("--apply", action="store_true", help="regenerate affected bundles in place")
    parser.add_argument("--verify", action="store_true", help="add the activation report")
    parser.add_argument("--compiler", help="compiler command line (needed to produce)")
    parser.add_argument("--compiler-revision", help="40-hex revision of that compiler")
    parser.add_argument("--output-root", type=Path, help="--candidate: where rehearsal bundles go")
    args = parser.parse_args(argv)
    root = args.authority_root.resolve()
    producer, vcb = _producer(), _verifier()
    report: dict[str, Any] = {"schema": REPORT_SCHEMA, "action": "plan"}
    try:
        if args.candidate and args.target is None:
            raise Refused("--candidate needs --target: the admitted head is not a candidate")
        target = resolve_target(vcb, root, args.target)
        report["target"] = target
        if args.apply and not target["is_admitted_head"]:
            raise Refused(
                f"--apply binds only to the admitted head {target['admitted_head'][:12]}; "
                f"{target['revision'][:12]} is not it (use --candidate to rehearse)"
            )
        if (args.apply or args.output_root) and not (args.compiler and args.compiler_revision):
            raise Refused("producing needs --compiler and --compiler-revision")
        if args.output_root and not args.candidate:
            raise Refused("--output-root applies to --candidate only")
        if args.candidate and args.output_root:
            scratch = args.output_root.resolve()
            if scratch == REPO or REPO in scratch.parents:
                raise Refused(
                    "--output-root must be outside this repository: a candidate is never committed"
                )
        bundles = impact(vcb, producer, root, target["revision"])
        report["bundles"] = bundles
        report["affected_modes"] = affected_modes(bundles)
        todo = [b for b in bundles if b["status"] == AFFECTED]
        if args.candidate:
            report["action"] = "candidate"
            report["authority"] = "none: the target is not admitted; this is a rehearsal"
            if args.output_root:
                produced = {}
                for entry in todo:
                    out = args.output_root.resolve() / Path(entry["output"]).name
                    code = regenerate(
                        producer,
                        entry,
                        root=root,
                        revision=target["revision"],
                        compiler=args.compiler,
                        compiler_revision=args.compiler_revision,
                        output=out,
                    )
                    produced[entry["ref"]] = {"output": str(out), "produced": code == 0}
                report["rehearsal"] = produced
        elif args.apply:
            report["action"] = "apply"
            applied = {}
            for entry in todo:
                code = regenerate(
                    producer,
                    entry,
                    root=root,
                    revision=target["revision"],
                    compiler=args.compiler,
                    compiler_revision=args.compiler_revision,
                    output=REPO / entry["output"],
                )
                applied[entry["ref"]] = code == 0
            report["applied"] = applied
            # The verdict is what the tree is now, re-read; never what the producer said.
            bundles = impact(vcb, producer, root, target["revision"])
            report["bundles"], report["affected_modes"] = bundles, affected_modes(bundles)
        if args.verify and not args.candidate:
            report["activation"] = activation(root)
    except Refused as exc:
        report.update(status="REFUSED", reason=str(exc))
        print(json.dumps(report, indent=2, sort_keys=True))
        return 1
    except vcb.Outcome as outcome:
        report.update(status=UNRESOLVED, reason=outcome.reason, detail=outcome.detail)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 3
    worst = max((b["status"] for b in report["bundles"]), key=_RANK.__getitem__, default=CURRENT)
    unloadable = [
        m for m, v in (report.get("activation") or {}).get("modes", {}).items() if not v["loadable"]
    ]
    if any(v is False for v in report.get("applied", {}).values()) or any(
        not v["produced"] for v in report.get("rehearsal", {}).values()
    ):
        worst = max(worst, UNRESOLVED, key=_RANK.__getitem__)
    report["status"] = worst if worst != CURRENT or not unloadable else "NOT_ACTIVATED"
    print(json.dumps(report, indent=2, sort_keys=True))
    if worst in (REBIND, UNRESOLVED):
        return 3
    return 4 if worst == AFFECTED or unloadable else 0


if __name__ == "__main__":
    sys.exit(main())

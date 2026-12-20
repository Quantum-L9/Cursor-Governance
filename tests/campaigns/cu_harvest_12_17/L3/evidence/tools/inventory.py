"""CU-HARVEST-12-17 L3 capability inventory (read-only over local clones).

Usage: inventory.py <out.json> <name>=<path> ...
"""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml

SKIP = {"node_modules", ".venv", "venv", ".git", "dist", "build", ".tox", "site-packages"}


def walk(root: Path, names):
    for p in root.rglob("*"):
        if any(part in SKIP for part in p.relative_to(root).parts):
            continue
        if p.is_file() and p.name in names:
            yield p


def subcommands(root: Path, module: str):
    """Best-effort static scan of argparse/click/typer subcommands in the entry's package."""
    pkg = module.split(":")[0].split(".")[0]
    cands = [root / pkg, root / "src" / pkg]
    base = next((c for c in cands if c.exists()), None)
    if base is None:
        f = root / (pkg + ".py")
        files = [f] if f.exists() else []
    else:
        files = [base] if base.is_file() else list(base.rglob("*.py"))
    out = set()
    for f in files:
        try:
            t = f.read_text(errors="ignore")
        except OSError:
            continue
        out.update(re.findall(r"add_parser\(\s*[\"']([\w.-]+)[\"']", t))
        out.update(re.findall(r"@\w+\.command\(\s*(?:name\s*=\s*)?[\"']([\w.-]+)[\"']", t))
    return sorted(out)


def main():
    out_path = Path(sys.argv[1])
    inv = []
    for arg in sys.argv[2:]:
        name, path = arg.split("=", 1)
        root = Path(path)
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout.strip()
        rec = {
            "repo": "Quantum-L9/" + name,
            "head": head,
            "python_scripts": [],
            "npm": [],
            "workflow_call": [],
            "actions": [],
        }
        for p in walk(root, {"pyproject.toml"}):
            try:
                d = tomllib.loads(p.read_text())
            except Exception as e:  # noqa: BLE001 - recorded as evidence
                rec["python_scripts"].append({"file": str(p.relative_to(root)), "error": str(e)})
                continue
            for cli, target in (d.get("project", {}).get("scripts") or {}).items():
                rec["python_scripts"].append(
                    {
                        "file": str(p.relative_to(root)),
                        "script": cli,
                        "target": target,
                        "subcommands": subcommands(p.parent, target),
                        "package": d.get("project", {}).get("name"),
                        "version": d.get("project", {}).get("version"),
                    }
                )
        for p in walk(root, {"package.json"}):
            try:
                d = json.loads(p.read_text())
            except Exception:  # noqa: BLE001
                continue
            b = d.get("bin")
            if isinstance(b, str):
                b = {d.get("name", "?"): b}
            ex = d.get("exports")
            if b or ex:
                rec["npm"].append(
                    {
                        "file": str(p.relative_to(root)),
                        "package": d.get("name"),
                        "version": d.get("version"),
                        "bin": b or {},
                        "exports": sorted(ex.keys())
                        if isinstance(ex, dict) and all(k.startswith(".") for k in ex)
                        else (["."] if ex else []),
                        "private": d.get("private", False),
                    }
                )
        wf = root / ".github" / "workflows"
        if wf.exists():
            for p in sorted(list(wf.glob("*.yml")) + list(wf.glob("*.yaml"))):
                try:
                    d = yaml.safe_load(p.read_text())
                except Exception:  # noqa: BLE001
                    continue
                on = (d or {}).get("on", (d or {}).get(True))
                if isinstance(on, dict) and "workflow_call" in on:
                    wc = on.get("workflow_call") or {}
                    rec["workflow_call"].append(
                        {
                            "file": str(p.relative_to(root)),
                            "name": d.get("name"),
                            "inputs": sorted((wc.get("inputs") or {}).keys()),
                        }
                    )
        for p in walk(root, {"action.yml", "action.yaml"}):
            try:
                d = yaml.safe_load(p.read_text()) or {}
            except Exception:  # noqa: BLE001
                d = {}
            rec["actions"].append(
                {
                    "file": str(p.relative_to(root)),
                    "name": d.get("name"),
                    "using": (d.get("runs") or {}).get("using"),
                }
            )
        inv.append(rec)
    out_path.write_text(json.dumps(inv, indent=1, sort_keys=True) + "\n")
    for r in inv:
        print(
            r["repo"],
            len(r["python_scripts"]),
            len(r["npm"]),
            len(r["workflow_call"]),
            len(r["actions"]),
        )


if __name__ == "__main__":
    main()

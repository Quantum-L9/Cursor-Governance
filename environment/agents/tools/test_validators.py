#!/usr/bin/env python3
# L9_META
#   l9_schema: 1
#   repo: Quantum-L9/Cursor-Governance
#   path: environment/agents/tools/test_validators.py
#   layer: test
#   owner: governance-control-plane
#   status: active
#   version: 2.0.0
#   updated: 2026-12-01
"""Self-test for validate_agents.py and render_principals.py (agent-bindings v2).

Positive: real pack passes; principals render for all 5 bindings with correct
role grants and binding_status semantics. Negative: mutated registries
(duplicate user_id, a redeclared canonical identity field, unknown role,
committed secret, shared signing key) must FAIL. Exit 0 = all pass; pytest
collects the whole suite as test_validators_self_test.

Every secret in the fixtures is a dummy built at runtime, never a literal.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
# A mutated pack lives outside the repository, so the validator cannot find the
# committed canonical identity projection two levels above it (R7). Every
# validator run on a mutated pack names the repository's projection explicitly,
# so a case fails only for the violation it introduces.
PROJECTION = ROOT.parent.parent / "generated" / "governance" / "canonical_identity.yaml"
AGENTS = ["cursor", "claude-code", "manus", "codex", "gemini", "chatgpt"]
PY = sys.executable
results: list[tuple[str, bool, str]] = []


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True)


def case(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail and not ok else ""))


PACK_PREFIX = "l9vtest_"


def mutated_pack(mutate) -> Path:
    """Copy the pack into its own fresh temp dir and return ``<tmpdir>/pack``."""
    tmp = Path(tempfile.mkdtemp(prefix=PACK_PREFIX))
    dst = tmp / "pack"
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("__pycache__", "test_validators.py"))
    reg = dst / "agent_registry.yaml"
    before = reg.read_text(encoding="utf-8")
    after = mutate(before)
    if after == before and mutate is not IDENTITY and not getattr(mutate, "states_result", False):
        # An anchor that no longer exists makes a negative case inert (the old
        # T6 mutated `source: codex`, which registry v2 removed). Fail loudly.
        shutil.rmtree(tmp)
        raise ValueError("mutated_pack: the mutation changed nothing (stale anchor)")
    reg.write_text(after, encoding="utf-8")
    return dst


def IDENTITY(text: str) -> str:  # noqa: N802 - sentinel for an intentional no-op
    return text


def validate_pack(pack: Path) -> subprocess.CompletedProcess:
    return run(
        [
            PY,
            str(TOOLS / "validate_agents.py"),
            "--root",
            str(pack),
            "--projection",
            str(PROJECTION),
        ]
    )


def door_fixture(signing_keys: dict[str, str] | None = None) -> dict:
    """ADR-0031 local secret map with obviously dummy values built at runtime."""
    return {
        "agents_door_secret": "dummy-agents-door-" + "a" * 24,
        "human_door_secret": "dummy-human-door-" + "h" * 24,
        "agent_signing_keys": signing_keys
        if signing_keys is not None
        else {a: f"dummy-signing-{a}-" + "k" * 24 for a in AGENTS},
    }


def render(root: Path, out_dir: Path, *extra: str) -> subprocess.CompletedProcess:
    return run(
        [
            PY,
            str(TOOLS / "render_principals.py"),
            "--root",
            str(root),
            "--out-dir",
            str(out_dir),
            "--registry",
            "agent_registry.yaml",
            "--tokens",
            "tok.json",
            "--out",
            "agent_grants.json",
            *extra,
        ]
    )


def cleanup_pack(pack: Path) -> None:
    """Delete exactly the temp dir mutated_pack created for ``pack``.

    The only target is ``pack.parent``, and only when it has the shape
    mutated_pack gives it: ``pack`` is named ``pack`` and its parent is an
    ``l9vtest_*`` directory strictly inside the temp root. Anything else is
    refused, so the cleanup can never reach $TMPDIR or one of its parents.
    """
    pack = Path(pack).resolve()
    owner = pack.parent
    temp_root = Path(tempfile.gettempdir()).resolve()
    if pack.name != "pack" or not owner.name.startswith(PACK_PREFIX) or owner.parent != temp_root:
        raise ValueError(f"cleanup_pack refuses {pack}: not a mutated_pack result")
    shutil.rmtree(owner)


# A4 fixtures. A hosted entry's OAuth redirect is the one loopback a carrier may
# name; everything else stays refused. Shapes follow #1283's carriers.
PROJECTION = ROOT.parent.parent / "generated" / "governance" / "canonical_identity.yaml"
REDIRECT_TOML = 'callback_url = "http://127.0.0.1:8788/callback"'
HOSTED_TOML = (
    "[mcp_servers.l9-graphite-memory]\n"
    'url = "https://memory.example.invalid/mcp"\n'
    'scopes = ["memory.read", "memory.write"]\n'
    "\n"
    "[mcp_servers.l9-graphite-memory.oauth]\n"
    'client_id = "REPLACE_WITH_CODEX_NATIVE_CLIENT_ID"\n'
    "callback_port = 8788\n"
    f"{REDIRECT_TOML}\n"
)


def gemini_json(entry: dict, meta_note: str = "hosted memory") -> str:
    return json.dumps(
        {"_l9_meta": {"note": meta_note}, "mcpServers": {"l9-graphite-memory": entry}}
    )


def gemini_redirect_block(**extra_fields: str) -> dict:
    """The gemini oauth mapping, carrying the loopback redirectUri."""
    block = {
        "enabled": True,
        "clientId": "REPLACE_WITH_GEMINI_NATIVE_CLIENT_ID",
        "redirectUri": "http://localhost:8789/oauth/callback",
        "scopes": ["memory.read", "memory.write"],
    }
    block.update(extra_fields)
    return block


def hosted_gemini(**extra_fields: str) -> dict:
    return {
        "httpUrl": "https://memory.example.invalid/mcp",
        "oauth": gemini_redirect_block(**extra_fields),
    }


A4_CASES: list[tuple[str, str, str, str, bool]] = [
    # (name, adapter, carrier, text, accepted)
    (
        "A4-J1 JSON hosted oauth.redirectUri loopback accepted",
        "gemini",
        "settings.template.json",
        gemini_json(hosted_gemini()),
        True,
    ),
    (
        "A4-J2 JSON loopback memory httpUrl refused",
        "gemini",
        "settings.template.json",
        gemini_json({**hosted_gemini(), "httpUrl": "http://localhost:8765/mcp"}),
        False,
    ),
    (
        "A4-J3 JSON stdio entry gets no redirect exception",
        "gemini",
        "settings.template.json",
        gemini_json({"command": "python", "args": ["-m", "srv"], "oauth": gemini_redirect_block()}),
        False,
    ),
    (
        "A4-J4 JSON url+command entry gets no redirect exception",
        "gemini",
        "settings.template.json",
        gemini_json({**hosted_gemini(), "command": "python"}),
        False,
    ),
    (
        "A4-J5 JSON loopback in another oauth field refused",
        "gemini",
        "settings.template.json",
        gemini_json(hosted_gemini(tokenUrl="http://127.0.0.1:9000/token")),
        False,
    ),
    (
        "A4-J6 JSON redirectUri outside oauth refused",
        "gemini",
        "settings.template.json",
        gemini_json({**hosted_gemini(), "redirectUri": "http://localhost:8789/oauth/callback"}),
        False,
    ),
    (
        "A4-J7 JSON loopback in metadata note refused",
        "gemini",
        "settings.template.json",
        gemini_json(hosted_gemini(), meta_note="run it on localhost"),
        False,
    ),
    (
        "A4-J8 JSON escaped loopback memory URL refused",
        "gemini",
        "settings.template.json",
        gemini_json(hosted_gemini()).replace(
            "https://memory.example.invalid/mcp", "http://\\u006cocalhost:8000/mcp"
        ),
        False,
    ),
    (
        "A4-K1 TOML hosted [..oauth] callback_url loopback accepted",
        "codex",
        "config.toml.example",
        HOSTED_TOML,
        True,
    ),
    (
        "A4-K2 TOML loopback memory url refused",
        "codex",
        "config.toml.example",
        HOSTED_TOML.replace("https://memory.example.invalid/mcp", "http://127.0.0.1:8000/mcp"),
        False,
    ),
    (
        "A4-K3 TOML stdio entry gets no redirect exception",
        "codex",
        "config.toml.example",
        HOSTED_TOML.replace(
            'url = "https://memory.example.invalid/mcp"', 'command = "python"\nargs = ["-m", "srv"]'
        ),
        False,
    ),
    (
        "A4-K4 TOML loopback in a comment refused",
        "codex",
        "config.toml.example",
        "# callback lands on http://127.0.0.1:8788/callback\n" + HOSTED_TOML,
        False,
    ),
    (
        "A4-K5 TOML inline oauth table refused",
        "codex",
        "config.toml.example",
        "[mcp_servers.l9-graphite-memory]\n"
        'url = "https://memory.example.invalid/mcp"\n'
        f"oauth = {{ {REDIRECT_TOML} }}\n",
        False,
    ),
    (
        "A4-K6 TOML escaped redirect in inline table refused",
        "codex",
        "config.toml.example",
        "[mcp_servers.l9-graphite-memory]\n"
        'url = "https://memory.example.invalid/mcp"\n'
        'oauth = { callback_url = "http://\\u0031\\u0032\\u0037.0.0.1:8788/callback" }\n',
        False,
    ),
    (
        "A4-K7 TOML loopback in another oauth field refused",
        "codex",
        "config.toml.example",
        HOSTED_TOML + 'authorization_url = "http://localhost:9000/authorize"\n',
        False,
    ),
    (
        "A4-K8 TOML trailing comment on redirect line refused",
        "codex",
        "config.toml.example",
        HOSTED_TOML.replace(REDIRECT_TOML, REDIRECT_TOML + "  # loopback"),
        False,
    ),
]


def check_a4_cases() -> None:
    for name, adapter, carrier, text, accepted in A4_CASES:
        p = mutated_pack(IDENTITY)
        try:
            (p / "adapters" / adapter / carrier).write_text(text, encoding="utf-8")
            r = run(
                [
                    PY,
                    str(TOOLS / "validate_agents.py"),
                    "--root",
                    str(p),
                    "--projection",
                    str(PROJECTION),
                ]
            )
            flagged = f"[A4] agents.{adapter}: {carrier}" in r.stderr
            ok = (r.returncode == 0 and "[A4]" not in r.stderr) if accepted else flagged
            case(name, ok, r.stderr.strip())
        finally:
            cleanup_pack(p)


def keyed_bindings(pack: Path) -> list[str]:
    """Agents whose binding declares a signing-key env field (they need a key, D23)."""
    agents = yaml.safe_load((pack / "agent_registry.yaml").read_text(encoding="utf-8"))["agents"]
    return sorted(
        k for k, b in agents.items() if any(f in b for f in ("signing_key_env", "token_env"))
    )


def with_key_envs(keyed: dict[str, str]):
    """Set exactly which bindings declare token_env, and to what (D23 fixtures).

    Built from the registry under test rather than edited in place, so a case
    means the same thing before and after #1294 drops codex/gemini token_env.
    The result is parsed and checked, which is stronger than "something changed":
    every binding in ``keyed`` declares that value and no other binding declares
    a key field.
    """

    def mutate(text: str) -> str:
        lines = [
            ln
            for ln in text.splitlines(keepends=True)
            if not re.match(r"^    (token_env|signing_key_env):", ln)
        ]
        out: list[str] = []
        current = None
        for ln in lines:
            m = re.match(r"^  ([a-z0-9-]+):\s*$", ln)
            if m:
                current = m.group(1)
            out.append(ln)
            if current in keyed and re.match(r"^    principal_id:", ln):
                out.append(f"    token_env: {keyed[current]}\n")
        result = "".join(out)
        agents = yaml.safe_load(result)["agents"]
        for name, binding in agents.items():
            declared = {f: binding[f] for f in ("token_env", "signing_key_env") if f in binding}
            want = {"token_env": yaml.safe_load(keyed[name])} if name in keyed else {}
            if declared != want:
                raise ValueError(f"with_key_envs: {name} declares {declared}, wanted {want}")
        return result

    mutate.states_result = True
    return mutate


def env_name(agent: str) -> str:
    return "L9_MEMORY_TOKEN__" + agent.upper().replace("-", "_")


KEYED_THREE = {a: env_name(a) for a in ("cursor", "claude-code", "manus")}


def check_keyless_bindings() -> None:
    """T8 (D23): keyless bindings render grants; a declared key still fails closed."""
    keyed_three = {a: f"dummy-signing-{a}-" + "k" * 24 for a in ("cursor", "claude-code", "manus")}
    cases = (
        # (name, mutation, signing keys in the map, expect_ok, expected stderr / keyed ids)
        (
            "T8a keyless codex renders grants, absent from signing_key_agent_ids",
            with_key_envs({**KEYED_THREE, "gemini": env_name("gemini")}),
            {**keyed_three, "gemini": "dummy-signing-gemini-" + "k" * 24},
            True,
            ["claude-code", "cursor", "gemini", "manus"],
        ),
        (
            "T8b #1294 shape: keyless codex + gemini render without their keys",
            with_key_envs(KEYED_THREE),
            keyed_three,
            True,
            ["claude-code", "cursor", "manus"],
        ),
        (
            "T8c declared token_env with no key in the map still fails",
            with_key_envs({**KEYED_THREE, "codex": env_name("codex")}),
            keyed_three,
            False,
            "agent codex: signing key missing",
        ),
        (
            "T8d declared empty token_env fails, never treated as keyless",
            with_key_envs({**KEYED_THREE, "codex": '""'}),
            keyed_three,
            False,
            "agent codex: token_env must be an environment-variable name",
        ),
        (
            "T8e declared non-env-var token_env fails",
            with_key_envs({**KEYED_THREE, "gemini": "not-an-env-var"}),
            keyed_three,
            False,
            "agent gemini: token_env must be an environment-variable name",
        ),
        (
            "T8f keyless binding cannot borrow a shared key: duplicate keys still fail",
            with_key_envs(KEYED_THREE),
            {a: "dummy-shared-signing-" + "s" * 24 for a in ("cursor", "claude-code", "manus")},
            False,
            "share a signing key",
        ),
    )
    for name, mutate, keys, expect_ok, expect in cases:
        p = mutated_pack(mutate)
        try:
            (p / "tok.json").write_text(json.dumps(door_fixture(keys)))
            r = render(p, p)
            if expect_ok:
                ok = r.returncode == 0
                if ok:
                    d = json.loads((p / "agent_grants.json").read_text())
                    ok = (
                        sorted(d["grants"]) == sorted(AGENTS)
                        and d["signing_key_agent_ids"] == expect
                        and d["grants"]["codex"]["write_namespaces"]
                        and "dummy-" not in (p / "agent_grants.json").read_text()
                    )
            else:
                ok = r.returncode != 0 and expect in r.stderr
            case(name, ok, r.stderr.strip())
        finally:
            cleanup_pack(p)


def check_binding_status() -> None:
    """T2b: binding_status drives rendering (v2); a non-canonical actor_ref fails."""

    def set_status(status: str):
        anchor = "    adapter: gemini\n    binding_status: active\n"
        return lambda t: t.replace(anchor, f"    adapter: gemini\n    binding_status: {status}\n")

    for label, mutate, flags, expect in (
        ("planned excluded by default", set_status("planned"), (), False),
        (
            "planned included with --include-planned",
            set_status("planned"),
            ("--include-planned",),
            True,
        ),
        ("retired never rendered", set_status("retired"), ("--include-planned",), False),
    ):
        p = mutated_pack(mutate)
        try:
            (p / "tok.json").write_text(json.dumps(door_fixture()))
            r = render(p, p, *flags)
            grants = {}
            if r.returncode == 0:
                grants = json.loads((p / "agent_grants.json").read_text())["grants"]
            ok = r.returncode == 0 and ("gemini" in grants) is expect and len(grants) >= 4
            case(f"T2b gemini {label}", ok, r.stderr.strip())
        finally:
            cleanup_pack(p)

    p = mutated_pack(
        lambda t: t.replace("actor_ref: l9.actor-registry/global@1#gemini", "actor_ref: gemini")
    )
    try:
        (p / "tok.json").write_text(json.dumps(door_fixture()))
        r = render(p, p, "--include-planned")
        case(
            "T2c non-canonical actor_ref rejected",
            r.returncode != 0 and "actor_ref must be l9.actor-registry/global@1#" in r.stderr,
            r.stderr.strip(),
        )
    finally:
        cleanup_pack(p)


def check_cleanup_scope() -> None:
    """T0 regression: cleanup touches only the test's own temp dir.

    The former T4 cleanup removed ``p.parent.parent`` -- the temp root itself
    ($TMPDIR, which wiped /tmp). Run the cleanup inside a sandbox temp root with
    a sentinel beside the pack and prove only the pack's own dir goes.
    """
    saved = tempfile.tempdir
    sandbox = Path(tempfile.mkdtemp(prefix="l9vtest_root_")).resolve()
    try:
        tempfile.tempdir = str(sandbox)
        sentinel = sandbox / "sentinel.txt"
        sentinel.write_text("keep", encoding="utf-8")
        p = mutated_pack(IDENTITY)
        own = p.parent
        cleanup_pack(p)
        removed_own = not own.exists()
        kept = sandbox.is_dir() and sentinel.is_file()
        refused = []
        for bad in (sandbox, sandbox / "pack", sentinel.parent / "x" / "pack"):
            try:
                cleanup_pack(bad)
                refused.append(False)
            except ValueError:
                refused.append(True)
        case(
            "T0 cleanup removes only the pack's own temp dir",
            removed_own and kept and all(refused) and sentinel.is_file(),
            f"removed_own={removed_own} kept={kept} refused={refused}",
        )
    finally:
        tempfile.tempdir = saved
        shutil.rmtree(sandbox, ignore_errors=True)


def main() -> int:
    check_cleanup_scope()

    # T1 positive: real pack validates
    r = run([PY, str(TOOLS / "validate_agents.py"), "--root", str(ROOT)])
    case("T1 real pack passes validator", r.returncode == 0, r.stderr.strip())

    # T2 positive: principals render for all v2 bindings with role-correct grants
    with tempfile.TemporaryDirectory() as td:
        out_dir = Path(td)
        tokmap = out_dir / "tok.json"
        tokmap.write_text(json.dumps(door_fixture()))
        out = out_dir / "agent_grants.json"
        r = render(ROOT, out_dir, "--include-planned")
        ok = r.returncode == 0
        detail = r.stderr.strip()
        if ok:
            d = json.loads(out.read_text())
            grants = d["grants"]
            ids = sorted(p["agent_id"] for p in grants.values())
            gem = next(p for p in grants.values() if p["agent_id"] == "gemini")
            man = next(p for p in grants.values() if p["agent_id"] == "manus")
            ok = (
                ids == sorted(AGENTS)
                and sorted(grants) == ids
                and gem["write_namespaces"]
                == ["cursor-governance.reviews", "l9-graphiti-memory.reviews"]
                and "igor-workspace" in man["write_namespaces"]
                and all(
                    len(p["user_id"]) and p["user_id"].endswith("_agent") for p in grants.values()
                )
                and d["signing_key_agent_ids"] == keyed_bindings(ROOT)
                and "dummy-" not in out.read_text()
            )
            detail = f"agents={ids}"
        case("T2 principals render with role-correct grants", ok, detail)

        # T3 negative: a signing key shared across agents must fail render
        shared = "dummy-shared-signing-" + "s" * 24
        tokmap.write_text(json.dumps(door_fixture({a: shared for a in AGENTS})))
        r = render(ROOT, out_dir, "--include-planned")
        case(
            "T3 shared signing key rejected",
            r.returncode != 0 and "share a signing key" in r.stderr,
            r.stderr.strip(),
        )

        # T3b negative: absolute --tokens path rejected
        r = run(
            [
                PY,
                str(TOOLS / "render_principals.py"),
                "--root",
                str(ROOT),
                "--out-dir",
                str(out_dir),
                "--tokens",
                str(tokmap),  # absolute — must fail
                "--include-planned",
            ]
        )
        case(
            "T3b absolute --tokens rejected",
            r.returncode != 0 and ("relative" in r.stderr or "basename" in r.stderr),
            r.stderr.strip(),
        )

        # T3c negative: .. escape in --out rejected
        r = run(
            [
                PY,
                str(TOOLS / "render_principals.py"),
                "--root",
                str(ROOT),
                "--out-dir",
                str(out_dir),
                "--tokens",
                "tok.json",
                "--out",
                "../escape.json",
                "--include-planned",
            ]
        )
        case(
            "T3c --out path escape rejected",
            r.returncode != 0
            and (".." in r.stderr or "escape" in r.stderr or "basename" in r.stderr),
            r.stderr.strip(),
        )

    check_binding_status()
    check_keyless_bindings()

    # T4 negative: duplicate user_id
    p = mutated_pack(lambda t: t.replace("user_id: manus_agent", "user_id: cursor_agent"))
    r = validate_pack(p)
    case(
        "T4 duplicate user_id rejected",
        r.returncode == 1 and ("duplicate" in r.stderr or "!=" in r.stderr),
        r.stderr.strip(),
    )
    cleanup_pack(p)

    # T5 negative: unknown role
    p = mutated_pack(lambda t: t.replace("role: researcher-builder", "role: superuser"))
    r = validate_pack(p)
    case(
        "T5 unknown role rejected",
        r.returncode == 1 and "unknown role" in r.stderr,
        r.stderr.strip(),
    )
    cleanup_pack(p)

    # T6 negative: a binding redeclares a canonical identity field (v2 R3).
    # Registry v2 derives agent_id / source from actor_ref; declaring one locally
    # is the naming-law violation ADR-0039 forbids.
    p = mutated_pack(
        lambda t: t.replace(
            "    actor_ref: l9.actor-registry/global@1#codex\n",
            "    actor_ref: l9.actor-registry/global@1#codex\n    source: codex-bot\n",
        )
    )
    r = validate_pack(p)
    case(
        "T6 redeclared canonical identity field rejected",
        r.returncode == 1 and "[R3] agents.codex redeclares canonical identity" in r.stderr,
        r.stderr.strip(),
    )
    cleanup_pack(p)

    # T7 negative: committed secret detected
    # Built at runtime so this file never contains a secret-like literal.
    fake = "AbCdEfGh" + "IjKlMnOp" + "QrStUvWxYz123456"
    p = mutated_pack(lambda t: t + f'\n# leaked\nleak_token: "{fake}"\n')
    r = validate_pack(p)
    case("T7 committed secret rejected", r.returncode == 1 and "S1" in r.stderr, r.stderr.strip())
    cleanup_pack(p)

    check_a4_cases()

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} tests passed")
    return 1 if failed else 0


def test_validators_self_test(tmp_path: Path) -> None:
    """Pytest entry: the whole self-test, with every temp dir under ``tmp_path``."""
    saved = tempfile.tempdir
    tempfile.tempdir = str(tmp_path)
    results.clear()
    try:
        assert main() == 0, [n for n, ok, _ in results if not ok]
    finally:
        tempfile.tempdir = saved


if __name__ == "__main__":
    raise SystemExit(main())

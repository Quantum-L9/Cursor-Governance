"""l9-pr-remediation 6.2.0: SKILL.md is a bootloader, runtime/MANIFEST.yaml the load contract.

What must hold: every manifest path resolves, every reference is listed, the
strict merge-authority reference is never always-loaded, the pack names no
merge route but ``stack_safe_merge.py`` except to forbid it, and SKILL.md keeps
the two headings other tooling anchors on.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills" / "l9-pr-remediation"
SCRIPTS = PACK / "scripts"
sys.path.insert(0, str(SCRIPTS))

import self_test  # noqa: E402

MANIFEST = PACK / "runtime" / "MANIFEST.yaml"
STRICT = "references/merge-authority-strict.md"
SKILL = (PACK / "SKILL.md").read_text(encoding="utf-8")


def _manifest() -> dict:
    return yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))


def _all_paths(manifest: dict) -> list[str]:
    paths = list(manifest["load_order"])
    for spec in manifest["optional_load"].values():
        paths += spec["artifacts"] + spec.get("tools", [])
    return paths


def test_every_manifest_path_resolves() -> None:
    manifest = _manifest()
    missing = [
        ref
        for ref in _all_paths(manifest)
        if not (PACK / ref).exists() and not (REPO / ref).exists()
    ]
    assert missing == []
    for ref in manifest["load_order"]:
        assert (PACK / ref).is_file(), ref
    for spec in manifest["optional_load"].values():
        for ref in spec["artifacts"]:
            assert (PACK / ref).is_file(), ref


def test_every_reference_is_listed() -> None:
    manifest = _manifest()
    listed = set(manifest["load_order"])
    for spec in manifest["optional_load"].values():
        listed.update(spec["artifacts"])
    on_disk = {f"references/{path.name}" for path in (PACK / "references").glob("*.md")}
    assert on_disk - listed == set()
    assert listed - on_disk == set()


def test_every_optional_entry_has_a_trigger() -> None:
    for name, spec in _manifest()["optional_load"].items():
        assert spec["when"], name
        assert all(isinstance(when, str) and when.strip() for when in spec["when"]), name


def test_plan_entries_and_always_load_set() -> None:
    manifest = _manifest()
    assert manifest["load_order"] == [
        "references/run-contract.md",
        "references/ownership-boundary.md",
    ]
    optional = manifest["optional_load"]
    for entry in (
        "strict_merge_authority",
        "diagnose",
        *(f"converge_step_{n}" for n in range(3, 10)),
        "sonar",
        "codeql",
        "semgrep",
        "debt",
        "generated_heal",
    ):
        assert entry in optional, entry
    assert optional["strict_merge_authority"]["artifacts"] == [STRICT]
    assert any("sonar-project.properties" in when for when in optional["sonar"]["when"])


def test_strict_reference_is_not_always_loaded_while_authority_is_disabled() -> None:
    switch = json.loads((REPO / "ops/config/merge-authority.json").read_text(encoding="utf-8"))
    manifest = _manifest()
    strict = manifest["optional_load"]["strict_merge_authority"]
    # Whatever the switch says, the strict reference is conditional, and its
    # condition is the strict switch value. With the shipped "disabled" value
    # that condition does not hold, so no run loads it.
    assert STRICT not in manifest["load_order"]
    assert all("strict" in when for when in strict["when"])
    if switch["enforcement"] == "disabled":
        # The trigger names the strict value, which the shipped switch does not carry.
        assert all('"strict"' in when for when in strict["when"])
    body = SKILL.split("\n---\n", 1)[1]
    always = [body] + [(PACK / ref).read_text(encoding="utf-8") for ref in manifest["load_order"]]
    strict_text = (PACK / STRICT).read_text(encoding="utf-8")
    for marker in self_test.STRICT_ONLY:
        assert marker in strict_text, marker
        for text in always:
            assert marker not in text, marker


def test_stdlib_reader_agrees_with_yaml() -> None:
    manifest = _manifest()
    load_order, optional = self_test.parse_manifest(MANIFEST.read_text(encoding="utf-8"))
    assert load_order == manifest["load_order"]
    assert set(optional) == set(manifest["optional_load"])
    for name, spec in manifest["optional_load"].items():
        assert optional[name]["when"] == spec["when"], name
        assert optional[name]["artifacts"] == spec["artifacts"], name
        assert optional[name].get("tools", []) == spec.get("tools", []), name


def test_manifest_check_passes_on_the_shipped_pack() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    assert self_test.manifest_errors(text, set(self_test.REFS)) == []
    self_test.test_runtime_manifest()


def test_manifest_check_catches_an_unresolved_path() -> None:
    text = MANIFEST.read_text(encoding="utf-8").replace(
        "- references/hot-path.md", "- references/no-such-file.md"
    )
    errors = self_test.manifest_errors(text, set(self_test.REFS))
    assert any("does not resolve" in error and "no-such-file.md" in error for error in errors)
    assert any("references/hot-path.md is not listed" in error for error in errors)


def test_manifest_check_catches_an_unlisted_reference() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    errors = self_test.manifest_errors(text, {*self_test.REFS, "orphan.md"})
    assert errors == ["references/orphan.md is not listed in runtime/MANIFEST.yaml"]


def test_manifest_check_catches_strict_in_load_order() -> None:
    text = MANIFEST.read_text(encoding="utf-8").replace(
        "  - references/ownership-boundary.md\n",
        f"  - references/ownership-boundary.md\n  - {STRICT}\n",
    )
    errors = self_test.manifest_errors(text, set(self_test.REFS))
    assert any("never always-loaded" in error for error in errors)


def test_manifest_check_catches_an_entry_without_a_trigger() -> None:
    text = MANIFEST.read_text(encoding="utf-8").replace(
        "    when:\n      - the toolchain is red (lint, type, test or build baseline failing)\n", ""
    )
    errors = self_test.manifest_errors(text, set(self_test.REFS))
    assert "optional_load entry has no `when` trigger: debt" in errors


@pytest.mark.parametrize(
    "line",
    [
        "then run `gh pr merge 12 --squash`",
        "gh pr merge",
        "PUT /repos/{owner}/{repo}/pulls/{n}/merge",
        "on the REST-only gateway `PUT pulls/{n}/ccr/auto_merge`",
        "call mcp__github__merge_pull_request for the PR",
        "GraphQL `enqueuePullRequest` with `expectedHeadOid`",
        "pass `--admin` when protection blocks",
        "| `--admin`, hand-typed `--squash` |",
    ],
)
def test_merge_only_check_fails_on_a_seeded_route(line: str) -> None:
    assert self_test.merge_route_violations({"seed.md": f"intro\n{line}\noutro"}) != []


@pytest.mark.parametrize(
    "line",
    [
        "never `gh pr merge`",
        "Do not run `gh pr merge` from Diagnose",
        "Hand-typed `gh pr merge --squash` of a stack parent is denied by the gate",
        "**Forbidden in Diagnose:** commit, push, `gh pr merge`.",
        "Never `--admin`.",
        "never an MCP merge tool such as merge_pull_request",
        "stack_safe_merge.py --repo o/r --pr 1 --head-sha abc --run",
        "a base whose rules carry `merge_queue`",
        "GET /repos/{owner}/{repo}/pulls/{n}/merge_queue_position",
    ],
)
def test_merge_only_check_passes_a_prohibition_or_the_one_route(line: str) -> None:
    assert self_test.merge_route_violations({"seed.md": line}) == []


def test_a_prohibition_on_another_line_does_not_exempt_a_route() -> None:
    text = "## Forbidden\n\n- `gh pr merge`\n"
    assert self_test.merge_route_violations({"seed.md": text}) == [
        "seed.md:3 names `gh pr merge` outside a prohibition"
    ]


def test_merge_only_check_passes_on_the_shipped_pack() -> None:
    self_test.test_merge_only()


def test_one_merge_rule_is_stated_where_the_plan_says() -> None:
    advise = (PACK / "references" / "merge-advise.md").read_text(encoding="utf-8")
    for text in (SKILL, advise):
        [rule] = [line for line in text.splitlines() if self_test.MERGE_RULE_TAIL in line]
        assert "Every merge or enqueue is" in rule
        assert "stack_safe_merge.py" in rule
        assert "--head-sha {live} --run" in rule


def test_skill_is_a_bootloader_that_keeps_its_anchors() -> None:
    assert "\n## Diagnose\n" in SKILL
    assert "\n## Converge — Inputs → Actions\n" in SKILL
    diagnose = SKILL.index("## Diagnose")
    converge = SKILL.index("## Converge — Inputs → Actions")
    assert SKILL.find("require_audit.py", diagnose) != -1
    assert SKILL.find("hold_merge", converge) != -1
    assert "version: 6.2.0" in SKILL
    assert "runtime/MANIFEST.yaml" in SKILL
    assert "### Intent precedence (hard)" in SKILL
    assert "## Deterministic owners (this host)" in SKILL
    assert len(SKILL.splitlines()) <= 120
    assert _manifest()["manifest"]["version"] == "6.2.0"

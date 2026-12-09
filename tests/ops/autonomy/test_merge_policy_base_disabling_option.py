"""A base-declared disabling option applied by PR code is refused (MP2-FIX).

Lane MP2-FIX (campaign FACTORY-RELIABILITY-01), spec
docs/campaigns/FACTORY-RELIABILITY-01/lanes/MP2-FIX.md. Auditor finding F1 on #1718: the
CG-MP2 scoped node:test scan reads only the top-level chunks the PR adds or changes, so a
chunk already on the base that declares a disabling options value
(``const off = () => ({ skip: "NOT_RUN" })``) and a changed chunk that applies it
(``test("AUDIT-1", off(), ...)``) escaped: node:test still skips the audit test. Decision
(1)'s "errs toward refusing" contract requires the refusal. A base todo witness that the
PR's code never references stays out of scope.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "ops" / "autonomy"))

import merge_policy as mp  # noqa: E402

REPO = "Quantum-L9/Website-Bot"
PATH = "tests/unit/x.test.ts"
BASE = "b" * 40

HEADER = b'import { test } from "node:test";\nimport assert from "node:assert";\n'
WITNESS = (
    b'\nvoid test("F04: open finding already on the base branch", { todo: "F04" }, () => {});\n'
)


class Tree:
    def __init__(self, base: bytes | None):
        self.base = base

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        assert (repo, sha, path) == (REPO, BASE, PATH)
        return self.base


def _disabled(head: bytes, base: bytes) -> str | None:
    return mp._node_disabled(REPO, PATH, head, Tree(base), BASE)


@pytest.mark.parametrize(
    "declaration",
    [
        b'\nconst offWhenMissing = () => ({ skip: "NOT_RUN" });\n',
        b'\nconst pending = { todo: "later" };\n',
        b'\nfunction needsSchema(): { skip?: string } {\n  return { skip: "NOT_RUN" };\n}\n',
        b"\nexport let gate = { skip: process.env.CI };\n",
    ],
)
def test_a_base_disabling_declaration_applied_by_pr_code_is_refused(declaration: bytes) -> None:
    name = declaration.split(b"(")[0].split(b"=")[0].split()[-1].rstrip(b":").decode()
    name = name.split("(")[0]
    base = HEADER + declaration + WITNESS
    call = f"{name}()" if b"=> (" in declaration or b"function" in declaration else name
    head = base + f'\nvoid test("AUDIT-1", {call}, () => {{}});\n'.encode()
    reason = _disabled(head, base)
    assert reason is not None and name in reason, reason


def test_a_transitive_base_reference_is_refused() -> None:
    base = HEADER + b'\nconst inner = { skip: "x" };\n' + b"\nconst outer = inner;\n"
    head = base + b'\nvoid test("AUDIT-1", outer, () => {});\n'
    reason = _disabled(head, base)
    assert reason is not None and "outer" in reason, reason


def test_the_pr_rebinding_an_enabled_audit_block_to_a_base_helper_is_refused() -> None:
    helper = b'\nconst off = () => ({ skip: "NOT_RUN" });\n'
    block = b'\nvoid test("AUDIT-1", () => {\n  assert.equal(1, 1);\n});\n'
    base = HEADER + helper + block
    head = HEADER + helper + block.replace(b'"AUDIT-1", () =>', b'"AUDIT-1", off(), () =>')
    assert _disabled(head, base) is not None


def test_a_base_witness_the_pr_never_references_holds() -> None:
    base = HEADER + b'\nconst pending = { todo: "later" };\n' + WITNESS
    head = base + b'\nvoid test("AUDIT-1", () => {\n  assert.equal(1, 1);\n});\n'
    assert _disabled(head, base) is None


def test_a_name_that_only_shares_a_prefix_is_not_a_reference() -> None:
    base = HEADER + b'\nconst off = { skip: "x" };\n'
    head = base + (
        b'\nconst offset = 3;\nvoid test("AUDIT-1", () => {\n  assert.equal(offset, 3);\n});\n'
    )
    assert _disabled(head, base) is None


# --- auditor finding F2 on #1732: a binding the chunk splitter or the first-name read missed ---


@pytest.mark.parametrize(
    ("declaration", "name"),
    [
        (b'\nconst off = () =>\n  ({ skip: "NOT_RUN" });\n', "off"),
        (
            b"\nconst needsPresentationSchema = (): { skip?: string } =>\n"
            b"  presentationPresent()\n    ? {}\n"
            b'    : { skip: "NOT_RUN: presentation schema absent" };\n',
            "needsPresentationSchema",
        ),
        (b'\nconst ready = true, off = { skip: "NOT_RUN" };\n', "off"),
        (b'\nconst { off } = { off: { skip: "NOT_RUN" } };\n', "off"),
    ],
)
def test_f2_a_disabling_binding_in_any_declaration_form_is_refused(
    declaration: bytes, name: str
) -> None:
    base = HEADER + declaration + WITNESS
    call = f"{name}()" if b"=>" in declaration else name
    head = base + f'\nvoid test("AUDIT-1", {call}, () => {{}});\n'.encode()
    assert _disabled(head, base) is not None


def test_f2_an_unreadable_base_disabling_statement_falls_back_to_the_whole_file() -> None:
    base = HEADER + b'\nObject.assign(globalThis.opts, { skip: "NOT_RUN" });\n'
    head = base + b'\nvoid test("AUDIT-1", globalThis.opts, () => {});\n'
    reason = _disabled(head, base)
    assert reason is not None and "whole file" in reason, reason


def test_f2_a_witness_loop_or_test_call_on_the_base_still_holds() -> None:
    base = (
        HEADER
        + WITNESS
        + b'\nfor (const id of ["F06", "F07"]) {\n  test(id, { todo: id }, () => {});\n}\n'
        + b'\ndescribe("open findings", () => {\n  it("F08", { todo: "F08" }, () => {});\n});\n'
    )
    head = base + b'\nvoid test("AUDIT-1", () => {\n  assert.equal(1, 1);\n});\n'
    assert _disabled(head, base) is None


# --- auditor finding F3 on #1732: a spread of a base disabling object --------------------------


@pytest.mark.parametrize(
    "spread",
    [
        b"\nconst offWhenMissing = { ...pending, timeout: 5000 };\n",
        b"\nconst offWhenMissing = [...pending];\n",
        b"\nconst offWhenMissing = Object.assign({}, ...[pending]);\n",
    ],
)
def test_f3_a_spread_of_a_base_disabling_object_is_refused(spread: bytes) -> None:
    base = HEADER + b'\nconst pending = { skip: "NOT_RUN" };\n' + spread
    head = base + b'\nvoid test("AUDIT-1", offWhenMissing, () => {});\n'
    reason = _disabled(head, base)
    assert reason is not None and "offWhenMissing" in reason, reason


def test_f3_a_property_named_like_a_tainted_binding_is_still_not_a_reference() -> None:
    base = HEADER + b'\nconst pending = { skip: "x" };\nconst cfg = { a: 1 };\n'
    head = base + b'\nvoid test("AUDIT-1", () => {\n  assert.equal(cfg.pending, undefined);\n});\n'
    assert _disabled(head, base) is None

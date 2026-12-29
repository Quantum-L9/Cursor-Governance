"""When a base branch really requires an up-to-date head: one rule for every reader.

GitHub's rules API documents ``strict_required_status_checks_policy`` as "Whether pull
requests targeting a matching branch must be tested with the latest code. This setting will
not take effect unless at least one status check is enabled." The policy is a property of one
ruleset, so only that ruleset's own checks count: a strict ruleset that names none does not
bind because another ruleset names some.

Reading the flag alone made every merge force an update-branch on the pull requests behind
it, and each update-branch a CI run GitHub never asked for (founder rule 2026-12-24: do not
duplicate CI runs). Classic branch protection is not judged here.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def rule_requires(rule: Any) -> bool:
    """Whether this one ``required_status_checks`` rule makes a behind head unmergeable."""
    if not isinstance(rule, dict) or rule.get("type") != "required_status_checks":
        return False
    params = rule.get("parameters") or {}
    if not params.get("strict_required_status_checks_policy"):
        return False
    return any(
        str((check or {}).get("context") or "").strip()
        for check in params.get("required_status_checks") or []
    )


def rules_require(rules: Iterable[Any] | None) -> bool:
    """Whether any applicable rule (``GET rules/branches/{base}``) requires it."""
    return any(rule_requires(rule) for rule in rules or [])


# Qualification run; removed before this merges (see #2410).

"""Extensible rule registry and execution engine."""

from __future__ import annotations

from app.engines.rules.base import RuleContext, RuleDefinition, RuleHit
from app.engines.rules.definitions import DEFAULT_RULES


class RuleRegistry:
    """Manages registered FWA rules and executes enabled rules against a RuleContext."""

    def __init__(self, rules: list[RuleDefinition] | None = None) -> None:
        self._rules: dict[str, RuleDefinition] = {}
        for rule in rules if rules is not None else DEFAULT_RULES:
            self.register(rule)

    def register(self, rule: RuleDefinition) -> None:
        self._rules[rule.rule_id] = rule

    def list_rules(self) -> list[RuleDefinition]:
        return list(self._rules.values())

    def enabled_rules(self) -> list[RuleDefinition]:
        return [r for r in self._rules.values() if r.enabled]

    def evaluate_all(self, ctx: RuleContext) -> list[RuleHit]:
        hits: list[RuleHit] = []
        for rule in self.enabled_rules():
            hit = rule.evaluator(ctx, rule.thresholds)
            if hit is not None:
                hits.append(hit)
        return hits


default_rule_registry = RuleRegistry()

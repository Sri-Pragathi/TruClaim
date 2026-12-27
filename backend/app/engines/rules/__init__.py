"""Rule-based FWA detection engine package."""

from app.engines.rules.base import RuleContext, RuleDefinition, RuleHit
from app.engines.rules.registry import RuleRegistry, default_rule_registry

__all__ = [
    "RuleContext",
    "RuleDefinition",
    "RuleHit",
    "RuleRegistry",
    "default_rule_registry",
]

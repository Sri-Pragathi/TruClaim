"""Rule-based FWA detection engine base types and contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable

from app.models import HospitalizationClaim


@dataclass(frozen=True)
class RuleContext:
    """Validated context passed to each rule evaluator."""

    claim: HospitalizationClaim
    items_sum: Decimal | None
    overlapping_patient_claims: int
    patient_admissions_30d: int
    provider_claims_30d: int
    provider_total_claims: int
    provider_high_value_ratio: float
    shared_contact_patient_count: int


@dataclass(frozen=True)
class RuleHit:
    """Structured result emitted when a detection rule triggers."""

    rule_id: str
    rule_name: str
    description: str
    category: str
    severity: str
    version: str
    score: Decimal
    explanation: str
    observed_value: str
    expected_value: str | None
    evidence_references: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RuleDefinition:
    """Extensible rule specification separated from execution logic."""

    rule_id: str
    name: str
    description: str
    category: str
    severity: str
    version: str
    thresholds: dict[str, Any]
    evaluator: Callable[[RuleContext, dict[str, Any]], RuleHit | None]
    enabled: bool = True

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "severity": self.severity,
            "version": self.version,
            "enabled": self.enabled,
            "thresholds": self.thresholds,
        }

"""Typed graph schema, thresholds, and result structures for TruClaim."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

NODE_TYPES = ("patient", "provider", "hospital", "policy", "claim")

EDGE_TYPES = (
    "PATIENT_SUBMITTED_CLAIM",
    "CLAIM_AT_HOSPITAL",
    "CLAIM_BILLED_PROVIDER",
    "PROVIDER_AFFILIATED_HOSPITAL",
    "CLAIM_UNDER_POLICY",
    "PATIENT_HOLDS_POLICY",
    "SHARED_CONTACT_LINK",
)

GRAPH_LIMITATIONS_NOTE = (
    "Graph network findings identify structural relationships and statistical "
    "concentrations across claims, providers, patients, hospitals, and policies. "
    "A shared hospital, provider, or cluster is an investigative lead only and "
    "must never be treated as proof of fraud."
)


@dataclass(frozen=True)
class GraphThresholds:
    """Configurable thresholds for NetworkX suspicious-pattern detection."""

    provider_patient_threshold: int = 3
    provider_claim_threshold: int = 4
    multi_provider_threshold: int = 3
    multi_claim_threshold: int = 4
    dense_cluster_min_nodes: int = 4
    dense_cluster_min_density: float = 0.35
    repeated_pair_threshold: int = 3
    betweenness_threshold: float = 0.15
    max_exact_betweenness_nodes: int = 400

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_patient_threshold": self.provider_patient_threshold,
            "provider_claim_threshold": self.provider_claim_threshold,
            "multi_provider_threshold": self.multi_provider_threshold,
            "multi_claim_threshold": self.multi_claim_threshold,
            "dense_cluster_min_nodes": self.dense_cluster_min_nodes,
            "dense_cluster_min_density": self.dense_cluster_min_density,
            "repeated_pair_threshold": self.repeated_pair_threshold,
            "betweenness_threshold": self.betweenness_threshold,
            "max_exact_betweenness_nodes": self.max_exact_betweenness_nodes,
        }


@dataclass(frozen=True)
class GraphNode:
    """Typed entity node with privacy-safe metadata."""

    node_id: str
    entity_type: str
    entity_id: int
    label: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphEdge:
    """Typed relationship edge with database provenance."""

    edge_id: str
    source: str
    target: str
    relationship_type: str
    provenance_table: str
    provenance_id: str
    weight: float = 1.0
    claim_id: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NetworkFindingCandidate:
    """Explainable graph finding produced by NetworkX analysis."""

    finding_fingerprint: str
    pattern_type: str
    title: str
    risk_category: str
    network_score: float
    cluster_id: str | None
    involved_entities: list[dict[str, Any]]
    related_claim_ids: list[int]
    supporting_evidence: list[dict[str, Any]]
    observed_value: float
    threshold_value: float
    explanation: str


def classify_network_score(score: float) -> str:
    """Map a 0-100 network risk score to TruClaim's 4 risk categories."""
    if score >= 85.0:
        return "Critical"
    if score >= 65.0:
        return "High"
    if score >= 40.0:
        return "Medium"
    return "Low"

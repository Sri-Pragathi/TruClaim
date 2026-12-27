"""Pydantic schemas for evidence-grounded AI Investigation Copilot responses."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

COPILOT_SOURCE_TYPES = (
    "claim",
    "document",
    "extracted_field",
    "detection_signal",
    "risk_assessment",
    "graph_finding",
    "document_inconsistency",
    "evidence_record",
    "investigation_activity",
)

INTEGRITY_RULE_TEXT = (
    "The AI must never invent facts, fabricate evidence, or present unverified "
    "assumptions as confirmed findings. Human investigators retain final decision-making authority."
)


class CopilotCitation(BaseModel):
    """Traceable reference to a retrieved TruClaim database record."""

    source_type: Literal[
        "claim",
        "document",
        "extracted_field",
        "detection_signal",
        "risk_assessment",
        "graph_finding",
        "document_inconsistency",
        "evidence_record",
        "investigation_activity",
    ]
    source_id: str = Field(description="Exact ID of the retrieved record.")
    label: str = Field(description="Short human-readable reference label.")
    section_anchor: Optional[str] = Field(
        default=None,
        description="Frontend section anchor for navigation (e.g. 'risk', 'documents', 'ml', 'network').",
    )


class VerifiedFactItem(BaseModel):
    """Fact directly supported by retrieved records and validated citations."""

    statement: str
    citations: list[CopilotCitation] = Field(default_factory=list)


class AIHypothesisItem(BaseModel):
    """AI-generated hypothesis clearly separated from verified facts."""

    hypothesis: str
    rationale: str
    uncertainty_note: str
    alternative_explanations: list[str] = Field(default_factory=list)
    citations: list[CopilotCitation] = Field(default_factory=list)


class CopilotRecommendationItem(BaseModel):
    """Advisory investigation step requiring human investigator judgment."""

    action: str
    addresses_gap: str
    priority: Literal["low", "medium", "high"] = "medium"
    citations: list[CopilotCitation] = Field(default_factory=list)


class CopilotStructuredResponse(BaseModel):
    """Mandatory 3-part classified response from the TruClaim AI Copilot."""

    summary_headline: str
    verified_facts: list[VerifiedFactItem] = Field(default_factory=list)
    hypotheses: list[AIHypothesisItem] = Field(default_factory=list)
    recommendations: list[CopilotRecommendationItem] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)
    insufficient_evidence: bool = False
    integrity_notice: str = INTEGRITY_RULE_TEXT

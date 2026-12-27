"""Pydantic schemas for Gemini structured hospitalization document extraction."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ExtractedFieldValue(BaseModel):
    """Single extracted field with source page and confidence (null if unavailable)."""

    value: Optional[str] = Field(
        default=None,
        description="Extracted value as string, or null if not explicitly present in the document.",
    )
    source_page: Optional[int] = Field(
        default=None,
        description="1-indexed page number where the value was observed, or null.",
    )
    confidence: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Model extraction confidence between 0.0 and 1.0, or null.",
    )


class BillingLineItemExtraction(BaseModel):
    """Itemized charge line from an inpatient hospital bill."""

    description: str
    amount: Optional[str] = None
    source_page: Optional[int] = None


class PatientExtractionSection(BaseModel):
    patient_reference: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    age: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    admission_date: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    discharge_date: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)


class HospitalizationExtractionSection(BaseModel):
    hospital_name: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    admission_date: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    discharge_date: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    diagnosis: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    procedures: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    length_of_stay_days: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)


class BillingExtractionSection(BaseModel):
    bill_number: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    billing_date: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    total_amount: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    room_charges: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    medication_charges: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    procedure_charges: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    other_charges: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    line_items: list[BillingLineItemExtraction] = Field(default_factory=list)


class ProviderExtractionSection(BaseModel):
    provider_name: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    hospital_association: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    provider_identifier: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)


class PolicyExtractionSection(BaseModel):
    policy_number: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    coverage_information: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)
    hospitalization_limit: ExtractedFieldValue = Field(default_factory=ExtractedFieldValue)


class StructuredDocumentExtraction(BaseModel):
    """Complete structured extraction returned by Gemini for a hospitalization document."""

    detected_document_type: Optional[str] = Field(
        default=None,
        description="Classified document type such as discharge_summary, itemized_bill, admission_record, diagnostic_report, prescription, insurance_policy, or other.",
    )
    patient: PatientExtractionSection = Field(default_factory=PatientExtractionSection)
    hospitalization: HospitalizationExtractionSection = Field(
        default_factory=HospitalizationExtractionSection
    )
    billing: BillingExtractionSection = Field(default_factory=BillingExtractionSection)
    provider: ProviderExtractionSection = Field(default_factory=ProviderExtractionSection)
    policy: PolicyExtractionSection = Field(default_factory=PolicyExtractionSection)
    extraction_notes: Optional[str] = Field(
        default=None,
        description="Short factual note on missing or ambiguous fields.",
    )

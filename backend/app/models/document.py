"""Claim document, page-level OCR, structured field extraction, and inconsistency models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import (
    DOCUMENT_PROCESSING_STATUSES,
    RISK_CATEGORIES,
    TimestampMixin,
    sql_in_list,
)

DOCUMENT_TYPES = (
    "discharge_summary",
    "itemized_bill",
    "admission_record",
    "diagnostic_report",
    "prescription",
    "insurance_policy",
    "other",
)

FIELD_VERIFICATION_STATUSES = ("pending", "verified", "corrected", "rejected")
INCONSISTENCY_RESOLUTION_STATUSES = ("open", "resolved", "dismissed")


class ClaimDocument(TimestampMixin, db.Model):
    """Immutable metadata for an uploaded hospitalization claim document."""

    __tablename__ = "claim_documents"
    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="ck_claim_docs_size_positive"),
        CheckConstraint(
            f"processing_status IN ({sql_in_list(DOCUMENT_PROCESSING_STATUSES)})",
            name="ck_claim_docs_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    document_type = db.Column(db.String(64), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    storage_path = db.Column(db.String(512), nullable=False)
    mime_type = db.Column(db.String(128), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    sha256_hash = db.Column(db.String(64), nullable=False, index=True)
    page_count = db.Column(db.Integer, nullable=True)
    processing_status = db.Column(
        db.String(32), nullable=False, default="uploaded", index=True
    )
    reviewed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)

    claim = db.relationship("HospitalizationClaim", back_populates="documents")
    extractions = db.relationship(
        "DocumentExtraction",
        back_populates="document",
        cascade="all, delete-orphan",
    )
    pages = db.relationship(
        "DocumentPage",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentPage.page_number.asc()",
    )
    extracted_fields = db.relationship(
        "ExtractedField",
        back_populates="document",
        cascade="all, delete-orphan",
    )


class DocumentPage(TimestampMixin, db.Model):
    """Page-level OCR text, normalized text, and table output."""

    __tablename__ = "document_pages"
    __table_args__ = (
        CheckConstraint("page_number >= 1", name="ck_doc_pages_number_positive"),
        CheckConstraint(
            "ocr_confidence IS NULL OR (ocr_confidence >= 0 AND ocr_confidence <= 1)",
            name="ck_doc_pages_conf_range",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("claim_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number = db.Column(db.Integer, nullable=False)
    ocr_engine = db.Column(db.String(64), nullable=False)
    raw_text = db.Column(db.Text, nullable=True)
    normalized_text = db.Column(db.Text, nullable=True)
    tables_json = db.Column(db.Text, nullable=True)
    ocr_confidence = db.Column(db.Numeric(5, 4), nullable=True)

    document = db.relationship("ClaimDocument", back_populates="pages")


class DocumentExtraction(TimestampMixin, db.Model):
    """OCR output, structured extraction, discrepancies, and manual verification."""

    __tablename__ = "document_extractions"
    __table_args__ = (
        CheckConstraint(
            "ocr_confidence IS NULL OR (ocr_confidence >= 0 AND ocr_confidence <= 1)",
            name="ck_doc_extractions_conf_range",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("claim_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ocr_engine = db.Column(db.String(64), nullable=False)
    raw_text = db.Column(db.Text, nullable=True)
    structured_json = db.Column(db.Text, nullable=True)
    ocr_confidence = db.Column(db.Numeric(5, 4), nullable=True)
    discrepancies_json = db.Column(db.Text, nullable=True)
    verification_status = db.Column(db.String(32), nullable=False, default="pending")
    verified_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)

    document = db.relationship("ClaimDocument", back_populates="extractions")
    fields = db.relationship(
        "ExtractedField",
        back_populates="extraction",
        cascade="all, delete-orphan",
    )


class ExtractedField(TimestampMixin, db.Model):
    """Individual structured field with source page provenance and investigator verification."""

    __tablename__ = "extracted_fields"
    __table_args__ = (
        CheckConstraint(
            f"verification_status IN ({sql_in_list(FIELD_VERIFICATION_STATUSES)})",
            name="ck_extracted_fields_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer,
        db.ForeignKey("claim_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extraction_id = db.Column(
        db.Integer,
        db.ForeignKey("document_extractions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_category = db.Column(db.String(32), nullable=False, index=True)
    field_name = db.Column(db.String(80), nullable=False, index=True)
    extracted_value = db.Column(db.Text, nullable=True)
    original_value = db.Column(db.Text, nullable=True)
    source_page = db.Column(db.Integer, nullable=True)
    ocr_confidence = db.Column(db.Numeric(5, 4), nullable=True)
    extraction_confidence = db.Column(db.Numeric(5, 4), nullable=True)
    verification_status = db.Column(
        db.String(24), nullable=False, default="pending", index=True
    )
    verified_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    correction_reason = db.Column(db.Text, nullable=True)

    document = db.relationship("ClaimDocument", back_populates="extracted_fields")
    extraction = db.relationship("DocumentExtraction", back_populates="fields")


class DocumentInconsistency(TimestampMixin, db.Model):
    """Cross-document inconsistency finding linked to involved documents and pages."""

    __tablename__ = "document_inconsistencies"
    __table_args__ = (
        CheckConstraint(
            f"severity IN ({sql_in_list(RISK_CATEGORIES)})",
            name="ck_doc_inconsistencies_severity_valid",
        ),
        CheckConstraint(
            f"resolution_status IN ({sql_in_list(INCONSISTENCY_RESOLUTION_STATUSES)})",
            name="ck_doc_inconsistencies_resolution_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    finding_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_category = db.Column(db.String(64), nullable=False, index=True)
    severity = db.Column(db.String(16), nullable=False, index=True)
    documents_involved_json = db.Column(db.Text, nullable=False)
    page_references_json = db.Column(db.Text, nullable=False)
    conflicting_values_json = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text, nullable=False)
    supporting_evidence_json = db.Column(db.Text, nullable=False)
    resolution_status = db.Column(
        db.String(24), nullable=False, default="open", index=True
    )
    resolved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    resolution_note = db.Column(db.Text, nullable=True)

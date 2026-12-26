"""Claim document and OCR extraction models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import (
    DOCUMENT_PROCESSING_STATUSES,
    TimestampMixin,
    sql_in_list,
)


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
    processing_status = db.Column(
        db.String(32), nullable=False, default="uploaded", index=True
    )
    is_deleted = db.Column(db.Boolean, nullable=False, default=False)

    claim = db.relationship("HospitalizationClaim", back_populates="documents")
    extractions = db.relationship(
        "DocumentExtraction",
        back_populates="document",
        cascade="all, delete-orphan",
    )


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

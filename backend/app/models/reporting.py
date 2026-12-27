"""Saved report templates and generated report history models (Phase 17)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import TimestampMixin, sql_in_list, utc_now

REPORT_CATEGORIES = (
    "claim_reports",
    "investigation_reports",
    "evidence_reports",
    "provider_intelligence",
    "risk_assessment",
    "fraud_indicators",
    "network_analysis",
    "document_intelligence",
    "executive_analytics",
    "investigator_performance",
)

REPORT_FORMATS = ("pdf", "csv", "xlsx")
REPORT_GENERATION_STATUSES = ("completed", "failed")


class ReportTemplate(TimestampMixin, db.Model):
    """Reusable, user-saved report configuration template."""

    __tablename__ = "report_templates"
    __table_args__ = (
        CheckConstraint(
            f"category IN ({sql_in_list(REPORT_CATEGORIES)})",
            name="ck_report_templates_category_valid",
        ),
        CheckConstraint(
            f"output_format IN ({sql_in_list(REPORT_FORMATS)})",
            name="ck_report_templates_format_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    template_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(64), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    filters_json = db.Column(db.Text, nullable=False, default="{}")
    sections_json = db.Column(db.Text, nullable=False, default="[]")
    output_format = db.Column(db.String(16), nullable=False, default="pdf")
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_shared = db.Column(db.Boolean, nullable=False, default=False)


class GeneratedReport(db.Model):
    """Persisted metadata and secure file reference for a generated report export."""

    __tablename__ = "generated_reports"
    __table_args__ = (
        CheckConstraint(
            f"category IN ({sql_in_list(REPORT_CATEGORIES)})",
            name="ck_generated_reports_category_valid",
        ),
        CheckConstraint(
            f"output_format IN ({sql_in_list(REPORT_FORMATS)})",
            name="ck_generated_reports_format_valid",
        ),
        CheckConstraint(
            f"status IN ({sql_in_list(REPORT_GENERATION_STATUSES)})",
            name="ck_generated_reports_status_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    report_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    category = db.Column(db.String(64), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    output_format = db.Column(db.String(16), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="completed", index=True)
    filters_json = db.Column(db.Text, nullable=False, default="{}")
    sections_json = db.Column(db.Text, nullable=False, default="[]")
    row_count = db.Column(db.Integer, nullable=False, default=0)
    file_path = db.Column(db.String(512), nullable=True)
    file_size_bytes = db.Column(db.Integer, nullable=True)
    sha256_hash = db.Column(db.String(64), nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    generated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    template_id = db.Column(
        db.Integer,
        db.ForeignKey("report_templates.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

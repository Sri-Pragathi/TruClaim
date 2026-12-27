"""AI Investigation Copilot conversation and message persistence models."""

from __future__ import annotations

from sqlalchemy import CheckConstraint

from app.extensions import db
from app.models.base import TimestampMixin, sql_in_list, utc_now

COPILOT_MESSAGE_ROLES = ("user", "assistant")


class CopilotConversation(TimestampMixin, db.Model):
    """User- and claim-scoped AI Investigation Copilot conversation."""

    __tablename__ = "copilot_conversations"

    id = db.Column(db.Integer, primary_key=True)
    conversation_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    claim_id = db.Column(
        db.Integer,
        db.ForeignKey("claims.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    investigation_id = db.Column(
        db.Integer,
        db.ForeignKey("investigations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False, default="Claim Investigation Copilot")
    is_archived = db.Column(db.Boolean, nullable=False, default=False)

    messages = db.relationship(
        "CopilotMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="CopilotMessage.created_at.asc(), CopilotMessage.id.asc()",
    )


class CopilotMessage(db.Model):
    """Individual user question or structured, citation-validated assistant response."""

    __tablename__ = "copilot_messages"
    __table_args__ = (
        CheckConstraint(
            f"role IN ({sql_in_list(COPILOT_MESSAGE_ROLES)})",
            name="ck_copilot_messages_role_valid",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer,
        db.ForeignKey("copilot_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = db.Column(db.String(16), nullable=False)
    content = db.Column(db.Text, nullable=False)
    structured_response_json = db.Column(db.Text, nullable=True)
    citations_validated = db.Column(db.Boolean, nullable=False, default=True)
    model_name = db.Column(db.String(80), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    conversation = db.relationship("CopilotConversation", back_populates="messages")

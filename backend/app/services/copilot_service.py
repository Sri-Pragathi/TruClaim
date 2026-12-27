"""Service layer for AI Investigation Copilot conversations, summaries, and audit logs."""

from __future__ import annotations

from collections import deque
import json
import time
from typing import Any
import uuid

from app.extensions import db
from app.models import (
    CopilotConversation,
    CopilotMessage,
    HospitalizationClaim,
    User,
)
from app.services.ai import AIProviderError, GeminiProvider
from app.services.audit_service import record_audit_event
from app.services.claims_service import ClaimServiceError, _ensure_claim_access
from app.services.copilot_grounding import (
    detect_prompt_injection,
    retrieve_claim_evidence_context,
    sanitize_user_question,
    validate_and_ground_response,
)

# Simple in-memory per-user sliding window rate limit (20 requests / 60s)
_RATE_LIMIT_WINDOW_SEC = 60.0
_RATE_LIMIT_MAX_CALLS = 20
_USER_CALL_TIMESTAMPS: dict[int, deque[float]] = {}


class CopilotServiceError(Exception):
    """Domain error for AI Copilot operations."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _check_rate_limit(user_id: int) -> None:
    now = time.monotonic()
    bucket = _USER_CALL_TIMESTAMPS.setdefault(user_id, deque())
    while bucket and (now - bucket[0]) > _RATE_LIMIT_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= _RATE_LIMIT_MAX_CALLS:
        raise CopilotServiceError(
            "Copilot rate limit exceeded. Please wait before sending more messages.",
            429,
        )
    bucket.append(now)


def _get_authorized_claim(user: User, claim_id: int) -> HospitalizationClaim:
    claim = db.session.get(HospitalizationClaim, claim_id)
    if claim is None:
        raise CopilotServiceError("Claim not found.", 404)
    try:
        _ensure_claim_access(claim, user)
        return claim
    except ClaimServiceError as exc:
        raise CopilotServiceError(exc.message, exc.status_code) from exc


def _get_owned_conversation(
    user: User, claim_id: int, conversation_id: int
) -> CopilotConversation:
    _get_authorized_claim(user, claim_id)
    conv = CopilotConversation.query.filter_by(
        id=conversation_id, claim_id=claim_id, is_archived=False
    ).first()
    if conv is None:
        raise CopilotServiceError("Copilot conversation not found.", 404)
    if conv.user_id != user.id:
        raise CopilotServiceError(
            "You are not authorized to access another user's Copilot conversation.",
            403,
        )
    return conv


def _serialize_message(msg: CopilotMessage) -> dict[str, Any]:
    structured = None
    if msg.structured_response_json:
        try:
            structured = json.loads(msg.structured_response_json)
        except json.JSONDecodeError:
            structured = None
    return {
        "id": msg.id,
        "conversation_id": msg.conversation_id,
        "role": msg.role,
        "content": msg.content,
        "structured_response": structured,
        "citations_validated": msg.citations_validated,
        "model_name": msg.model_name,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def _serialize_conversation(
    conv: CopilotConversation, *, include_messages: bool = False
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": conv.id,
        "conversation_uid": conv.conversation_uid,
        "claim_id": conv.claim_id,
        "investigation_id": conv.investigation_id,
        "user_id": conv.user_id,
        "title": conv.title,
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }
    if include_messages:
        payload["messages"] = [_serialize_message(m) for m in conv.messages]
    return payload


def list_conversations(user: User, claim_id: int) -> dict[str, Any]:
    _get_authorized_claim(user, claim_id)
    convs = (
        CopilotConversation.query.filter_by(
            claim_id=claim_id, user_id=user.id, is_archived=False
        )
        .order_by(CopilotConversation.updated_at.desc(), CopilotConversation.id.desc())
        .all()
    )
    return {"items": [_serialize_conversation(c) for c in convs]}


def create_conversation(
    user: User, claim_id: int, *, title: str | None = None
) -> dict[str, Any]:
    claim = _get_authorized_claim(user, claim_id)
    inv_id = claim.investigation.id if claim.investigation else None
    clean_title = (title or f"Copilot — {claim.claim_number}").strip()[:200]
    conv = CopilotConversation(
        conversation_uid=f"COP-{uuid.uuid4().hex[:10].upper()}",
        claim_id=claim.id,
        investigation_id=inv_id,
        user_id=user.id,
        title=clean_title,
    )
    db.session.add(conv)
    db.session.commit()

    record_audit_event(
        action="copilot.conversation_created",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="copilot_conversation",
        resource_id=str(conv.id),
        details={"claim_id": claim.id, "conversation_uid": conv.conversation_uid},
    )
    return _serialize_conversation(conv, include_messages=True)


def get_conversation_detail(
    user: User, claim_id: int, conversation_id: int
) -> dict[str, Any]:
    conv = _get_owned_conversation(user, claim_id, conversation_id)
    return _serialize_conversation(conv, include_messages=True)


def archive_conversation(
    user: User, claim_id: int, conversation_id: int
) -> dict[str, Any]:
    conv = _get_owned_conversation(user, claim_id, conversation_id)
    conv.is_archived = True
    db.session.commit()
    return {"archived": True, "id": conv.id}


def get_suggested_questions(user: User, claim_id: int) -> dict[str, Any]:
    claim = _get_authorized_claim(user, claim_id)
    ctx = retrieve_claim_evidence_context(claim)
    suggestions = [
        f"Why was claim {claim.claim_number} flagged or scored at its current risk level?",
        "Summarize all verified evidence, pending extractions, and missing evidence gaps.",
    ]
    if ctx.evidence_bundle.get("ml_anomaly_signals"):
        suggestions.append(
            "Explain the ML Isolation Forest anomaly score and top contributing features."
        )
    if ctx.evidence_bundle.get("graph_findings"):
        suggestions.append(
            "Explain the graph-based network relationships and alternative clinical explanations."
        )
    if ctx.evidence_bundle.get("document_inconsistencies"):
        suggestions.append(
            "What cross-document inconsistencies exist and what verification steps are recommended?"
        )
    return {"claim_id": claim.id, "questions": suggestions}


def send_copilot_message(
    user: User,
    claim_id: int,
    conversation_id: int,
    raw_message: str,
    *,
    provider: GeminiProvider | None = None,
) -> dict[str, Any]:
    claim = _get_authorized_claim(user, claim_id)
    conv = _get_owned_conversation(user, claim_id, conversation_id)
    _check_rate_limit(user.id)

    cleaned_question = sanitize_user_question(raw_message)
    if not cleaned_question:
        raise CopilotServiceError("Message cannot be empty.", 400)
    if detect_prompt_injection(cleaned_question):
        record_audit_event(
            action="copilot.prompt_injection_blocked",
            actor_id=user.id,
            actor_role=user.role,
            resource_type="copilot_conversation",
            resource_id=str(conv.id),
            details={"claim_id": claim.id},
        )
        raise CopilotServiceError(
            "Message blocked by AI safety policy: prompt-injection or autonomous-decision instruction detected.",
            400,
        )

    ctx = retrieve_claim_evidence_context(claim)
    if ctx.privacy_blocked_reason:
        raise CopilotServiceError(ctx.privacy_blocked_reason, 403)

    history = [
        {"role": m.role, "content": m.content}
        for m in conv.messages[-6:]
    ]

    gemini = provider or GeminiProvider()
    try:
        raw_response = gemini.generate_copilot_response(
            claim_evidence_json=json.dumps(ctx.evidence_bundle, ensure_ascii=True),
            conversation_history=history,
            user_question=cleaned_question,
        )
    except AIProviderError as exc:
        raise CopilotServiceError(exc.message, exc.status_code) from exc

    grounded, all_valid = validate_and_ground_response(raw_response, ctx)

    user_msg = CopilotMessage(
        conversation_id=conv.id,
        role="user",
        content=cleaned_question,
    )
    assistant_msg = CopilotMessage(
        conversation_id=conv.id,
        role="assistant",
        content=grounded.summary_headline,
        structured_response_json=grounded.model_dump_json(),
        citations_validated=all_valid,
        model_name=gemini.model_name,
    )
    db.session.add_all([user_msg, assistant_msg])
    db.session.commit()

    record_audit_event(
        action="copilot.message_sent",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="copilot_conversation",
        resource_id=str(conv.id),
        details={
            "claim_id": claim.id,
            "model": gemini.model_name,
            "citations_validated": all_valid,
            "verified_fact_count": len(grounded.verified_facts),
        },
    )

    return {
        "conversation_id": conv.id,
        "user_message": _serialize_message(user_msg),
        "assistant_message": _serialize_message(assistant_msg),
    }


def generate_investigation_summary(
    user: User,
    claim_id: int,
    *,
    provider: GeminiProvider | None = None,
) -> dict[str, Any]:
    claim = _get_authorized_claim(user, claim_id)
    _check_rate_limit(user.id)
    ctx = retrieve_claim_evidence_context(claim)
    if ctx.privacy_blocked_reason:
        raise CopilotServiceError(ctx.privacy_blocked_reason, 403)

    gemini = provider or GeminiProvider()
    summary_prompt = (
        f"Generate a structured investigation summary for hospitalization claim {claim.claim_number}, "
        "covering verified facts, AI-generated hypotheses across rules/ML/graph/documents, "
        "evidence gaps, and recommended next steps."
    )
    try:
        raw_response = gemini.generate_copilot_response(
            claim_evidence_json=json.dumps(ctx.evidence_bundle, ensure_ascii=True),
            conversation_history=[],
            user_question=summary_prompt,
        )
    except AIProviderError as exc:
        raise CopilotServiceError(exc.message, exc.status_code) from exc

    grounded, all_valid = validate_and_ground_response(raw_response, ctx)

    record_audit_event(
        action="copilot.summary_generated",
        actor_id=user.id,
        actor_role=user.role,
        resource_type="claim",
        resource_id=str(claim.id),
        details={"model": gemini.model_name, "citations_validated": all_valid},
    )

    return {
        "claim_id": claim.id,
        "claim_number": claim.claim_number,
        "citations_validated": all_valid,
        "model_name": gemini.model_name,
        "summary": grounded.model_dump(),
    }

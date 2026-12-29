"""AI Investigation Copilot REST API endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth.rbac import require_auth
from app.utils.rate_limiter import rate_limit
from app.services.copilot_service import (
    CopilotServiceError,
    archive_conversation,
    create_conversation,
    generate_investigation_summary,
    get_conversation_detail,
    get_suggested_questions,
    list_conversations,
    send_copilot_message,
)

copilot_bp = Blueprint("copilot", __name__)


def _require_copilot_role():
    user = g.current_user
    if user.role not in ("admin", "investigator"):
        return None, (jsonify({"error": "Insufficient permissions."}), 403)
    return user, None


@copilot_bp.get("/claims/<int:claim_id>/copilot/conversations")
@require_auth
def copilot_conversations_list(claim_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    try:
        return jsonify(list_conversations(user, claim_id)), 200
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@copilot_bp.post("/claims/<int:claim_id>/copilot/conversations")
@require_auth
def copilot_conversation_create(claim_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    title = payload.get("title")
    try:
        return jsonify(create_conversation(user, claim_id, title=title)), 201
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@copilot_bp.get("/claims/<int:claim_id>/copilot/conversations/<int:conv_id>")
@require_auth
def copilot_conversation_detail(claim_id: int, conv_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    try:
        return jsonify(get_conversation_detail(user, claim_id, conv_id)), 200
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@copilot_bp.delete("/claims/<int:claim_id>/copilot/conversations/<int:conv_id>")
@require_auth
def copilot_conversation_delete(claim_id: int, conv_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    try:
        return jsonify(archive_conversation(user, claim_id, conv_id)), 200
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@copilot_bp.post("/claims/<int:claim_id>/copilot/conversations/<int:conv_id>/messages")
@require_auth
@rate_limit(limit=20, window_seconds=60, scope="copilot_message")
def copilot_message_send(claim_id: int, conv_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message") or "")
    try:
        return jsonify(send_copilot_message(user, claim_id, conv_id, message)), 201
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@copilot_bp.get("/claims/<int:claim_id>/copilot/suggestions")
@require_auth
def copilot_suggestions(claim_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    try:
        return jsonify(get_suggested_questions(user, claim_id)), 200
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@copilot_bp.post("/claims/<int:claim_id>/copilot/summary")
@require_auth
@rate_limit(limit=15, window_seconds=60, scope="copilot_summary")
def copilot_summary(claim_id: int):
    user, err = _require_copilot_role()
    if err:
        return err
    try:
        return jsonify(generate_investigation_summary(user, claim_id)), 200
    except CopilotServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code

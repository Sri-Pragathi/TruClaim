"""In-app Notification Centre & SSE stream REST API endpoints (Phase 19)."""

from __future__ import annotations

import json
from flask import Blueprint, Response, g, jsonify, request

from app.auth.rbac import require_auth
from app.services.notification_service import (
    dismiss_notification,
    list_user_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.get("")
@require_auth
def notifications_list():
    user = g.current_user
    unread_only = request.args.get("unread_only") == "true"
    status_filter = request.args.get("status", "all").strip().lower()
    severity = request.args.get("severity") or None
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = max(1, min(100, int(request.args.get("per_page", 20))))
    except ValueError:
        return jsonify({"error": "Pagination parameters must be integers."}), 400
    return (
        jsonify(
            list_user_notifications(
                user,
                unread_only=unread_only,
                status_filter=status_filter,
                severity=severity,
                page=page,
                per_page=per_page,
            )
        ),
        200,
    )


@notifications_bp.post("/<int:notif_id>/read")
@require_auth
def notifications_mark_read(notif_id: int):
    user = g.current_user
    updated = mark_notification_read(user, notif_id)
    if updated is None:
        return jsonify({"error": "Notification not found."}), 404
    return jsonify(updated), 200


@notifications_bp.post("/read-all")
@require_auth
def notifications_mark_all_read():
    count = mark_all_notifications_read(g.current_user)
    return jsonify({"marked_read": count}), 200


@notifications_bp.post("/<int:notif_id>/dismiss")
@require_auth
def notifications_dismiss(notif_id: int):
    ok = dismiss_notification(g.current_user, notif_id)
    if not ok:
        return jsonify({"error": "Notification not found."}), 404
    return jsonify({"dismissed": True, "id": notif_id}), 200


@notifications_bp.get("/stream")
@require_auth
def notifications_sse_stream():
    """Authenticated user-specific SSE snapshot stream with graceful polling fallback."""
    payload = list_user_notifications(g.current_user, per_page=10)
    sse_body = f"event: notifications\ndata: {json.dumps(payload)}\n\n"
    return Response(
        sse_body,
        status=200,
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )

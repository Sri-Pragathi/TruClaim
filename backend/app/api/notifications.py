"""In-app notification REST API endpoints."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth.rbac import require_auth
from app.services.notification_service import list_user_notifications, mark_notification_read

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.get("")
@require_auth
def notifications_list():
    user = g.current_user
    unread_only = request.args.get("unread_only") == "true"
    return jsonify(list_user_notifications(user, unread_only=unread_only)), 200


@notifications_bp.post("/<int:notif_id>/read")
@require_auth
def notifications_mark_read(notif_id: int):
    user = g.current_user
    updated = mark_notification_read(user, notif_id)
    if updated is None:
        return jsonify({"error": "Notification not found."}), 404
    return jsonify(updated), 200

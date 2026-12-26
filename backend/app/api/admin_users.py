"""Controlled administrative user management and RBAC verification endpoints."""

from __future__ import annotations

import re

from flask import Blueprint, Response, g, jsonify, request

from app.auth.permissions import Permission
from app.auth.rbac import error_json, require_permissions
from app.auth.security import hash_password
from app.extensions import db
from app.models import AuditLog, User, VALID_ROLES
from app.services.audit_service import record_audit_event

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
investigator_bp = Blueprint("investigator", __name__, url_prefix="/investigator")

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _active_admin_count() -> int:
    return User.query.filter_by(role="admin", is_active=True).count()


@admin_bp.get("/access")
@require_permissions(Permission.ADMIN_AREA_ACCESS)
def admin_access_check() -> tuple[Response, int]:
    """Verify administrative area access."""
    return jsonify({"status": "ok", "area": "admin", "role": g.current_user.role}), 200


@investigator_bp.get("/access")
@require_permissions(Permission.INVESTIGATION_AREA_ACCESS)
def investigator_access_check() -> tuple[Response, int]:
    """Verify investigator area access."""
    return (
        jsonify({"status": "ok", "area": "investigator", "role": g.current_user.role}),
        200,
    )


@admin_bp.get("/users")
@require_permissions(Permission.ADMIN_USERS_MANAGE)
def list_users() -> tuple[Response, int]:
    """List all users with safe profile fields only."""
    users = User.query.order_by(User.id.asc()).all()
    return jsonify({"status": "ok", "users": [u.to_dict() for u in users]}), 200


@admin_bp.post("/users")
@require_permissions(Permission.ADMIN_USERS_MANAGE)
def create_user_by_admin() -> tuple[Response, int]:
    """Controlled administrative provisioning of Admin or Investigator accounts."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_json(400, "bad_request", "Valid JSON request body is required.")

    full_name = str(data.get("full_name") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")
    role = str(data.get("role") or "investigator").strip().lower()

    if len(full_name) < 2 or len(full_name) > 120:
        return error_json(400, "validation_error", "Full name must be between 2 and 120 characters.")
    if not email or len(email) > 255 or not EMAIL_PATTERN.match(email):
        return error_json(400, "validation_error", "Please provide a valid email address.")
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        return error_json(400, "validation_error", "Password must be between 8 and 128 characters.")
    if role not in VALID_ROLES:
        return error_json(400, "validation_error", f"Role must be one of: {', '.join(VALID_ROLES)}.")

    if User.query.filter_by(email=email).first() is not None:
        return error_json(409, "email_exists", "An account with this email address already exists.")

    new_user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
    )
    db.session.add(new_user)
    db.session.flush()

    record_audit_event(
        action="user.created_by_admin",
        resource_type="user",
        resource_id=new_user.id,
        actor_id=g.current_user.id,
        actor_role=g.current_user.role,
        details={"email": new_user.email, "assigned_role": new_user.role},
        commit=False,
    )
    db.session.commit()

    return jsonify({"status": "ok", "user": new_user.to_dict()}), 201


@admin_bp.patch("/users/<int:user_id>/status")
@require_permissions(Permission.ADMIN_USERS_MANAGE)
def update_user_status(user_id: int) -> tuple[Response, int]:
    """Activate or deactivate a user account with final-admin protection."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("is_active"), bool):
        return error_json(400, "validation_error", "Boolean field 'is_active' is required.")

    target = db.session.get(User, user_id)
    if target is None:
        return error_json(404, "not_found", "User not found.")

    new_status: bool = data["is_active"]
    if target.id == g.current_user.id and not new_status:
        return error_json(400, "self_deactivation_forbidden", "Administrators cannot deactivate their own account.")

    if target.role == "admin" and target.is_active and not new_status:
        if _active_admin_count() <= 1:
            return error_json(
                409,
                "final_admin_protected",
                "Cannot deactivate the final active administrator.",
            )

    previous_status = target.is_active
    target.is_active = new_status
    record_audit_event(
        action="user.status_updated",
        resource_type="user",
        resource_id=target.id,
        actor_id=g.current_user.id,
        actor_role=g.current_user.role,
        details={"previous_is_active": previous_status, "new_is_active": new_status},
        commit=False,
    )
    db.session.commit()

    return jsonify({"status": "ok", "user": target.to_dict()}), 200


@admin_bp.patch("/users/<int:user_id>/role")
@require_permissions(Permission.ADMIN_USERS_MANAGE)
def update_user_role(user_id: int) -> tuple[Response, int]:
    """Change a user's role with self-modification and final-admin protections."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("role"), str):
        return error_json(400, "validation_error", "String field 'role' is required.")

    new_role = data["role"].strip().lower()
    if new_role not in VALID_ROLES:
        return error_json(400, "validation_error", f"Role must be one of: {', '.join(VALID_ROLES)}.")

    target = db.session.get(User, user_id)
    if target is None:
        return error_json(404, "not_found", "User not found.")

    if target.id == g.current_user.id:
        return error_json(
            403,
            "self_role_change_forbidden",
            "Administrators cannot modify their own role.",
        )

    if target.role == "admin" and target.is_active and new_role != "admin":
        if _active_admin_count() <= 1:
            return error_json(
                409,
                "final_admin_protected",
                "Cannot demote the final active administrator.",
            )

    previous_role = target.role
    target.role = new_role
    record_audit_event(
        action="user.role_updated",
        resource_type="user",
        resource_id=target.id,
        actor_id=g.current_user.id,
        actor_role=g.current_user.role,
        details={"previous_role": previous_role, "new_role": new_role},
        commit=False,
    )
    db.session.commit()

    return jsonify({"status": "ok", "user": target.to_dict()}), 200


@admin_bp.get("/audit-logs")
@require_permissions(Permission.ADMIN_AUDIT_VIEW)
def list_audit_logs() -> tuple[Response, int]:
    """Return recent immutable audit log entries."""
    logs = AuditLog.query.order_by(AuditLog.id.desc()).limit(100).all()
    return jsonify({"status": "ok", "audit_logs": [log.to_dict() for log in logs]}), 200

"""Centralized extensible permission matrix for TruClaim RBAC."""

from __future__ import annotations

from typing import Iterable


class Permission:
    """Canonical permission identifiers across TruClaim phases."""

    # Administrative permissions
    ADMIN_AREA_ACCESS = "admin:area:access"
    ADMIN_SYSTEM_VIEW = "admin:system:view"
    ADMIN_USERS_MANAGE = "admin:users:manage"
    ADMIN_AUDIT_VIEW = "admin:audit:view"
    ADMIN_ANALYTICS_VIEW = "admin:analytics:view"
    ADMIN_CONFIG_MANAGE = "admin:config:manage"

    # Claims Management permissions
    CLAIMS_ALL_VIEW = "claims:all:view"
    CLAIMS_ASSIGNED_VIEW = "claims:assigned:view"
    CLAIMS_CREATE = "claims:create"
    CLAIMS_EDIT = "claims:edit"
    CLAIMS_STATUS_UPDATE = "claims:status:update"
    CLAIMS_ASSIGN = "claims:assign"

    # Investigation permissions
    INVESTIGATION_AREA_ACCESS = "investigation:area:access"
    INVESTIGATION_RECORDS_VIEW = "investigation:records:view"
    INVESTIGATION_TOOLS_USE = "investigation:tools:use"
    INVESTIGATION_REPORTS_ACCESS = "investigation:reports:access"


ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset(
        {
            Permission.ADMIN_AREA_ACCESS,
            Permission.ADMIN_SYSTEM_VIEW,
            Permission.ADMIN_USERS_MANAGE,
            Permission.ADMIN_AUDIT_VIEW,
            Permission.ADMIN_ANALYTICS_VIEW,
            Permission.ADMIN_CONFIG_MANAGE,
            Permission.CLAIMS_ALL_VIEW,
            Permission.CLAIMS_CREATE,
            Permission.CLAIMS_EDIT,
            Permission.CLAIMS_STATUS_UPDATE,
            Permission.CLAIMS_ASSIGN,
        }
    ),
    "investigator": frozenset(
        {
            Permission.INVESTIGATION_AREA_ACCESS,
            Permission.CLAIMS_ASSIGNED_VIEW,
            Permission.CLAIMS_STATUS_UPDATE,
            Permission.INVESTIGATION_RECORDS_VIEW,
            Permission.INVESTIGATION_TOOLS_USE,
            Permission.INVESTIGATION_REPORTS_ACCESS,
        }
    ),
}


def get_permissions_for_role(role: str) -> list[str]:
    """Return sorted permissions granted to a given role."""
    return sorted(ROLE_PERMISSIONS.get(role, frozenset()))


def role_has_permission(role: str, permission: str) -> bool:
    """Check whether a role grants the specified permission."""
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def role_has_all_permissions(role: str, permissions: Iterable[str]) -> bool:
    """Check whether a role grants every specified permission."""
    granted = ROLE_PERMISSIONS.get(role, frozenset())
    return all(perm in granted for perm in permissions)

import type { AuthUser, UserRole } from "../types/auth";

export const Permission = {
  ADMIN_AREA_ACCESS: "admin:area:access",
  ADMIN_SYSTEM_VIEW: "admin:system:view",
  ADMIN_USERS_MANAGE: "admin:users:manage",
  ADMIN_AUDIT_VIEW: "admin:audit:view",
  ADMIN_ANALYTICS_VIEW: "admin:analytics:view",
  ADMIN_CONFIG_MANAGE: "admin:config:manage",
  CLAIMS_ALL_VIEW: "claims:all:view",
  CLAIMS_ASSIGNED_VIEW: "claims:assigned:view",
  CLAIMS_CREATE: "claims:create",
  CLAIMS_EDIT: "claims:edit",
  CLAIMS_STATUS_UPDATE: "claims:status:update",
  CLAIMS_ASSIGN: "claims:assign",
  INVESTIGATION_AREA_ACCESS: "investigation:area:access",
  INVESTIGATION_RECORDS_VIEW: "investigation:records:view",
  INVESTIGATION_TOOLS_USE: "investigation:tools:use",
  INVESTIGATION_REPORTS_ACCESS: "investigation:reports:access"
} as const;

export type PermissionKey = (typeof Permission)[keyof typeof Permission];

const FALLBACK_ROLE_PERMISSIONS: Record<UserRole, readonly string[]> = {
  admin: [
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
    Permission.CLAIMS_ASSIGN
  ],
  investigator: [
    Permission.INVESTIGATION_AREA_ACCESS,
    Permission.CLAIMS_ASSIGNED_VIEW,
    Permission.CLAIMS_STATUS_UPDATE,
    Permission.INVESTIGATION_RECORDS_VIEW,
    Permission.INVESTIGATION_TOOLS_USE,
    Permission.INVESTIGATION_REPORTS_ACCESS
  ]
};

export function getUserPermissions(user: AuthUser | null): string[] {
  if (!user) return [];
  if (Array.isArray(user.permissions) && user.permissions.length > 0) {
    return user.permissions;
  }
  return [...(FALLBACK_ROLE_PERMISSIONS[user.role] ?? [])];
}

export function hasRole(
  user: AuthUser | null,
  allowedRoles: readonly UserRole[]
): boolean {
  if (!user) return false;
  return allowedRoles.includes(user.role);
}

export function hasPermission(
  user: AuthUser | null,
  permission: string
): boolean {
  if (!user) return false;
  return getUserPermissions(user).includes(permission);
}

export function hasAllPermissions(
  user: AuthUser | null,
  requiredPermissions: readonly string[]
): boolean {
  if (!user) return false;
  const granted = getUserPermissions(user);
  return requiredPermissions.every((perm) => granted.includes(perm));
}

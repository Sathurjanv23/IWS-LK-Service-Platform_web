/**
 * Pure frontend permission helpers synchronized with backend /auth/me/permissions.
 */

export const PERMISSIONS = Object.freeze({
  PROFILE_READ: "profile:read",
  PROFILE_UPDATE: "profile:update",
  PROFILE_MANAGE: "profile:manage",
  WORKER_PROFILE_READ: "worker_profile:read",
  WORKER_PROFILE_UPDATE: "worker_profile:update",
  WORKER_PROFILE_VERIFY: "worker_profile:verify",
  WORKER_DASHBOARD_READ: "worker_dashboard:read",
  CLIENT_DASHBOARD_READ: "client_dashboard:read",
  TASK_LIST: "task:list",
  TASK_READ: "task:read",
  TASK_CREATE: "task:create",
  TASK_UPDATE: "task:update",
  TASK_DELETE: "task:delete",
  TASK_CANCEL: "task:cancel",
  TASK_MANAGE: "task:manage",
  TASK_COMPLETE: "task:complete",
  TASK_ACCEPT: "task:accept",
  TASK_OTP_CREATE: "task_otp:create",
  TASK_OTP_VERIFY: "task_otp:verify",
  DISPUTE_CREATE: "dispute:create",
  DISPUTE_READ: "dispute:read",
  DISPUTE_MANAGE: "dispute:manage",
  APPLICATION_LIST: "application:list",
  APPLICATION_APPLY: "application:apply",
  APPLICATION_ACCEPT: "application:accept",
  APPLICATION_REJECT: "application:reject",
  REVIEW_CREATE: "review:create",
  REVIEW_READ: "review:read",
  REVIEW_LIST: "review:list",
  INVOICE_READ: "invoice:read",
  CHAT_READ: "chat:read",
  CHAT_CREATE: "chat:create",
  CHAT_MANAGE: "chat:manage",
  NOTIFICATION_READ: "notification:read",
  NOTIFICATION_UPDATE: "notification:update",
  FILE_READ: "file:read",
  FILE_UPLOAD: "file:upload",
  FILE_DELETE: "file:delete",
  AI_INSIGHT_READ: "ai_insight:read",
  AI_INSIGHT_CREATE: "ai_insight:create",
  RECOMMENDATION_READ: "recommendation:read",
  USER_ACCOUNT_LIST: "user_account:list",
  USER_ACCOUNT_READ: "user_account:read",
  USER_ACCOUNT_SUSPEND: "user_account:suspend",
  USER_ACCOUNT_ACTIVATE: "user_account:activate",
  ADMIN_DASHBOARD_READ: "admin_dashboard:read",
  ADMIN_ACCOUNT_LIST: "admin_account:list",
  ADMIN_ACCOUNT_CREATE: "admin_account:create",
  ADMIN_ACCOUNT_UPDATE: "admin_account:update",
  ADMIN_ACCOUNT_SUSPEND: "admin_account:suspend",
  ADMIN_ACCOUNT_ACTIVATE: "admin_account:activate",
  AUTHZ_POLICY_READ: "authz_policy:read",
  AUTHZ_POLICY_GRANT: "authz_policy:grant",
  AUTHZ_POLICY_REVOKE: "authz_policy:revoke",
  AUTHZ_POLICY_MANAGE: "authz_policy:manage",
  AUDIT_LOG_READ: "audit_log:read",
  SECURITY_AUDIT_READ: "security_audit:read",
  SYSTEM_DIAGNOSTIC_READ: "system_diagnostic:read",
  ORGANIZATION_CREATE: "organization:create",
  ORGANIZATION_LIST: "organization:list",
  ORGANIZATION_READ: "organization:read",
  ORGANIZATION_SUSPEND: "organization:suspend",
  ORGANIZATION_ACTIVATE: "organization:activate",
});

export const ADMIN_ROLE_IDS = Object.freeze([
  "VERIFICATION_ADMIN",
  "SUPPORT_ADMIN",
  "ADMIN",
  "SUPER_ADMIN",
]);

export const CLIENT_EQUIVALENT_ROLES = Object.freeze(["CLIENT", "BUSINESS"]);

export const EMPTY_PERMISSION_SNAPSHOT = Object.freeze({
  userId: null,
  roles: Object.freeze([]),
  permissions: Object.freeze([]),
  isAdmin: false,
  catalogVersion: null,
  policyVersion: 0,
  scopedGrants: Object.freeze([]),
});

function normalizeUniqueStrings(values, transform = (v) => v) {
  if (!Array.isArray(values)) return Object.freeze([]);
  const seen = new Set();
  const out = [];
  for (const item of values) {
    const normalized = transform(String(item || "").trim());
    if (normalized && !seen.has(normalized)) {
      seen.add(normalized);
      out.push(normalized);
    }
  }
  return Object.freeze(out);
}

export function normalizePermissionSnapshot(payload) {
  if (!payload || typeof payload !== "object") {
    return EMPTY_PERMISSION_SNAPSHOT;
  }
  const userId = payload.user_id ?? payload.userId ?? null;
  const roles = normalizeUniqueStrings(payload.roles, (v) => v.toUpperCase());
  const permissions = normalizeUniqueStrings(payload.permissions, (v) => v.toLowerCase());
  const isAdmin = Boolean(payload.is_admin ?? payload.isAdmin ?? roles.some(isAdminRole));
  const catalogVersion = payload.catalog_version ?? payload.catalogVersion ?? null;
  const rawVersion = Number(payload.policy_version ?? payload.policyVersion ?? 0);
  const policyVersion = Number.isFinite(rawVersion) && rawVersion >= 0 ? rawVersion : 0;
  const rawGrants = payload.scoped_grants ?? payload.scopedGrants;
  const scopedGrants = Array.isArray(rawGrants) ? Object.freeze([...rawGrants]) : Object.freeze([]);

  return Object.freeze({
    userId: userId ? String(userId) : null,
    roles,
    permissions,
    isAdmin,
    catalogVersion: catalogVersion ? String(catalogVersion) : null,
    policyVersion,
    scopedGrants,
  });
}

export function isAdminRole(role) {
  if (!role) return false;
  return ADMIN_ROLE_IDS.includes(String(role).trim().toUpperCase());
}

export function isClientEquivalentRole(role) {
  if (!role) return false;
  return CLIENT_EQUIVALENT_ROLES.includes(String(role).trim().toUpperCase());
}

export function resolveEffectiveRoles(snapshot, user) {
  if (snapshot?.roles?.length > 0) {
    return snapshot.roles;
  }
  const roles = [];
  if (user?.role) {
    roles.push(String(user.role).trim().toUpperCase());
  }
  if (user?.admin_role) {
    const adminSubrole = String(user.admin_role).trim().toUpperCase();
    if (adminSubrole && !roles.includes(adminSubrole)) {
      roles.push(adminSubrole);
    }
  }
  return Object.freeze(roles);
}

export function hasPermission(snapshot, permission) {
  if (!permission) return true;
  const normalized = String(permission).trim().toLowerCase();
  if (!normalized || !Array.isArray(snapshot?.permissions)) return false;
  return snapshot.permissions.includes(normalized);
}

export function hasAnyPermission(snapshot, requiredPermissions) {
  if (!Array.isArray(requiredPermissions) || requiredPermissions.length === 0) {
    return true;
  }
  return requiredPermissions.some((perm) => hasPermission(snapshot, perm));
}

export function hasAllPermissions(snapshot, requiredPermissions) {
  if (!Array.isArray(requiredPermissions) || requiredPermissions.length === 0) {
    return true;
  }
  return requiredPermissions.every((perm) => hasPermission(snapshot, perm));
}

export function hasAllowedRole(snapshot, allowedRoles, user) {
  if (!Array.isArray(allowedRoles) || allowedRoles.length === 0) {
    return true;
  }
  const normalizedAllowed = new Set(allowedRoles.map((r) => String(r).trim().toUpperCase()));
  if (normalizedAllowed.has("CLIENT")) {
    normalizedAllowed.add("BUSINESS");
  }
  if (normalizedAllowed.has("ADMIN")) {
    for (const adm of ADMIN_ROLE_IDS) {
      normalizedAllowed.add(adm);
    }
  }
  const effectiveRoles = resolveEffectiveRoles(snapshot, user);
  return effectiveRoles.some((r) => normalizedAllowed.has(r));
}

export function resolveDashboardPathFromAuth({ user = null, permissionSnapshot = null } = {}) {
  const effectiveRoles = resolveEffectiveRoles(permissionSnapshot, user);
  if (
    permissionSnapshot?.isAdmin ||
    hasPermission(permissionSnapshot, PERMISSIONS.ADMIN_DASHBOARD_READ) ||
    effectiveRoles.some(isAdminRole)
  ) {
    return "/admin-dashboard";
  }
  if (
    hasPermission(permissionSnapshot, PERMISSIONS.CLIENT_DASHBOARD_READ) ||
    effectiveRoles.some(isClientEquivalentRole)
  ) {
    return "/client-dashboard";
  }
  if (
    hasPermission(permissionSnapshot, PERMISSIONS.WORKER_DASHBOARD_READ) ||
    effectiveRoles.includes("WORKER")
  ) {
    return "/worker-dashboard";
  }
  return "/tasks";
}

export function isValidPermissionSnapshotPayload(payload) {
  return Boolean(
    payload &&
      typeof payload === "object" &&
      Array.isArray(payload.permissions) &&
      Array.isArray(payload.roles)
  );
}

export function isStepUpReauthError(error) {
  const status = Number(error?.status || 0);
  const message = String(error?.message || error?.detail || "").toLowerCase();
  return (
    status === 403 &&
    (message.includes("recent authentication") ||
      message.includes("step-up") ||
      message.includes("re-authenticate") ||
      message.includes("reauthenticate") ||
      message.includes("fresh mfa"))
  );
}

export function evaluatePermissionGate({
  permissionSnapshot = EMPTY_PERMISSION_SNAPSHOT,
  permissionsLoaded = false,
  user = null,
  permission = null,
  anyPermissions = null,
  allPermissions = null,
  allowedRoles = null,
} = {}) {
  const requiredLabel =
    permission ||
    (Array.isArray(anyPermissions) && anyPermissions.length > 0
      ? anyPermissions.join(" | ")
      : Array.isArray(allPermissions) && allPermissions.length > 0
      ? allPermissions.join(" + ")
      : null);

  if (Array.isArray(allowedRoles) && allowedRoles.length > 0) {
    if (!hasAllowedRole(permissionSnapshot, allowedRoles, user)) {
      return {
        allowed: false,
        reason: "role_mismatch",
        requiredPermission: requiredLabel,
      };
    }
  }

  if (permissionsLoaded) {
    if (permission && !hasPermission(permissionSnapshot, permission)) {
      return {
        allowed: false,
        reason: "missing_permission",
        requiredPermission: permission,
      };
    }
    if (
      Array.isArray(anyPermissions) &&
      anyPermissions.length > 0 &&
      !hasAnyPermission(permissionSnapshot, anyPermissions)
    ) {
      return {
        allowed: false,
        reason: "missing_permission",
        requiredPermission: anyPermissions.join(" | "),
      };
    }
    if (
      Array.isArray(allPermissions) &&
      allPermissions.length > 0 &&
      !hasAllPermissions(permissionSnapshot, allPermissions)
    ) {
      return {
        allowed: false,
        reason: "missing_permission",
        requiredPermission: allPermissions.join(" + "),
      };
    }
  }

  return { allowed: true, reason: null, requiredPermission: requiredLabel };
}

export function getAuthorizedNavItems({
  permissionSnapshot = EMPTY_PERMISSION_SNAPSHOT,
  permissionsLoaded = false,
  user = null,
} = {}) {
  const effectiveRoles = resolveEffectiveRoles(permissionSnapshot, user);
  const isAdmin =
    Boolean(permissionSnapshot?.isAdmin) || effectiveRoles.some(isAdminRole);
  const isClient =
    effectiveRoles.some(isClientEquivalentRole) ||
    (!isAdmin &&
      hasPermission(permissionSnapshot, PERMISSIONS.CLIENT_DASHBOARD_READ));
  const isWorker =
    effectiveRoles.includes("WORKER") ||
    (!isAdmin &&
      hasPermission(permissionSnapshot, PERMISSIONS.WORKER_DASHBOARD_READ));

  let candidates;
  if (isAdmin) {
    candidates = [
      {
        to: "/admin-dashboard",
        labelKey: "adminDashboard",
        icon: "dashboard",
        permission: PERMISSIONS.ADMIN_DASHBOARD_READ,
      },
      {
        to: "/tasks",
        labelKey: "tasks",
        icon: "briefcase",
        permission: PERMISSIONS.TASK_LIST,
      },
      {
        to: "/profile",
        labelKey: "profile",
        icon: "user",
        permission: PERMISSIONS.PROFILE_READ,
      },
    ];
  } else if (isClient) {
    candidates = [
      {
        to: "/client-dashboard",
        labelKey: "dashboard",
        icon: "dashboard",
        permission: PERMISSIONS.CLIENT_DASHBOARD_READ,
      },
      {
        to: "/post-task",
        labelKey: "postTask",
        icon: "plus",
        permission: PERMISSIONS.TASK_CREATE,
      },
      {
        to: "/my-jobs",
        labelKey: "myJobs",
        icon: "briefcase",
        permission: PERMISSIONS.CLIENT_DASHBOARD_READ,
      },
      {
        to: "/profile",
        labelKey: "profile",
        icon: "user",
        permission: PERMISSIONS.PROFILE_READ,
      },
    ];
  } else if (isWorker) {
    candidates = [
      {
        to: "/worker-dashboard",
        labelKey: "dashboard",
        icon: "dashboard",
        permission: PERMISSIONS.WORKER_DASHBOARD_READ,
      },
      {
        to: "/tasks",
        labelKey: "tasks",
        icon: "briefcase",
        permission: PERMISSIONS.TASK_LIST,
      },
      {
        to: "/my-jobs",
        labelKey: "myJobs",
        icon: "briefcase",
        permission: PERMISSIONS.WORKER_DASHBOARD_READ,
      },
      {
        to: "/profile",
        labelKey: "profile",
        icon: "user",
        permission: PERMISSIONS.PROFILE_READ,
      },
    ];
  } else {
    candidates = [
      {
        to: "/tasks",
        labelKey: "tasks",
        icon: "briefcase",
        permission: PERMISSIONS.TASK_LIST,
      },
    ];
  }

  return candidates.filter((item) => {
    if (!permissionsLoaded) return true;
    return hasPermission(permissionSnapshot, item.permission);
  });
}

export const GOVERNANCE_PANEL_PERMISSIONS = Object.freeze([
  PERMISSIONS.AUTHZ_POLICY_READ,
  PERMISSIONS.AUTHZ_POLICY_GRANT,
  PERMISSIONS.AUTHZ_POLICY_REVOKE,
  PERMISSIONS.AUTHZ_POLICY_MANAGE,
  PERMISSIONS.SECURITY_AUDIT_READ,
]);

export function canAccessAuthzGovernancePanel(snapshot) {
  return hasAnyPermission(snapshot, GOVERNANCE_PANEL_PERMISSIONS);
}

export function canMutateTargetAccount({
  actorUserId = null,
  targetUserId = null,
  allowedByPermission = true,
} = {}) {
  if (!allowedByPermission) {
    return { allowed: false, disabledReason: "permission_denied" };
  }
  const actor = String(actorUserId || "").trim();
  const target = String(targetUserId || "").trim();
  if (actor && target && actor === target) {
    return { allowed: false, disabledReason: "self_modification_blocked" };
  }
  return { allowed: true, disabledReason: null };
}

const _SENSITIVE_METADATA_KEY_RE =
  /(token|secret|password|authorization|cookie|credential|pepper|private_key)/i;

export function sanitizeAuthzAuditRow(entry) {
  if (!entry || typeof entry !== "object") {
    return {
      eventId: "",
      eventType: "unknown",
      outcome: "unknown",
      permission: "-",
      actorUserId: "-",
      targetUserId: "-",
      scope: "PLATFORM:*",
      reason: "-",
      occurredAt: "",
      redactedMetadata: {},
    };
  }
  const rawMeta =
    entry.metadata && typeof entry.metadata === "object" ? entry.metadata : {};
  const redactedMetadata = {};
  for (const [k, v] of Object.entries(rawMeta)) {
    if (_SENSITIVE_METADATA_KEY_RE.test(k)) {
      redactedMetadata[k] = "[REDACTED]";
    } else if (typeof v === "string" && /^eyJ[A-Za-z0-9_-]+\./.test(v)) {
      redactedMetadata[k] = "[REDACTED]";
    } else {
      redactedMetadata[k] = v;
    }
  }
  const scopeType = entry.scope_type || "PLATFORM";
  const scopeId = entry.scope_id || "*";
  return {
    eventId: String(entry.event_id || entry.id || ""),
    eventType: String(entry.event_type || "unknown"),
    outcome: String(entry.decision_outcome || entry.outcome || "unknown"),
    permission: String(entry.permission || entry.matched_role || "-"),
    actorUserId: String(entry.actor_user_id || "-"),
    targetUserId: String(entry.target_user_id || "-"),
    scope: `${scopeType}:${scopeId}`,
    reason: String(
      redactedMetadata.reason || entry.decision_reason || entry.matched_grant_id || "-"
    ),
    occurredAt: String(entry.occurred_at || entry.created_at || ""),
    redactedMetadata,
  };
}

export function buildGrantCreatePayload({
  userId,
  effect = "allow",
  roleId = "",
  permissions = [],
  reason = "",
  scopeType = "platform",
  scopeId = "*",
  expiresAt = "",
} = {}) {
  const cleanedUserId = String(userId || "").trim();
  if (!cleanedUserId) {
    throw new Error("Target user ID is required");
  }
  const cleanedReason = String(reason || "").trim();
  if (cleanedReason.length < 3) {
    throw new Error("Audit reason must be at least 3 characters");
  }
  const cleanedRole = String(roleId || "").trim().toUpperCase() || null;
  const cleanedPermissions = Array.isArray(permissions)
    ? Array.from(
        new Set(
          permissions.map((p) => String(p || "").trim().toLowerCase()).filter(Boolean)
        )
      )
    : [];
  if (!cleanedRole && cleanedPermissions.length === 0) {
    throw new Error("Select a role or at least one permission");
  }
  const payload = {
    user_id: cleanedUserId,
    effect: String(effect || "allow").trim().toLowerCase(),
    role_id: cleanedRole,
    permissions: cleanedPermissions,
    scope_type: String(scopeType || "platform").trim().toLowerCase(),
    scope_id: String(scopeId || "*").trim() || "*",
    reason: cleanedReason,
  };
  if (String(expiresAt || "").trim()) {
    payload.expires_at = new Date(String(expiresAt).trim()).toISOString();
  }
  return payload;
}

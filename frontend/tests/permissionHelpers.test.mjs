import test from "node:test";
import assert from "node:assert/strict";
import {
  EMPTY_PERMISSION_SNAPSHOT,
  PERMISSIONS,
  buildGrantCreatePayload,
  GOVERNANCE_PANEL_PERMISSIONS,
  canAccessAuthzGovernancePanel,
  canMutateTargetAccount,
  evaluatePermissionGate,
  getAuthorizedNavItems,
  hasAllPermissions,
  hasAllowedRole,
  hasAnyPermission,
  hasPermission,
  isAdminRole,
  isClientEquivalentRole,
  isStepUpReauthError,
  isValidPermissionSnapshotPayload,
  normalizePermissionSnapshot,
  resolveDashboardPathFromAuth,
  resolveEffectiveRoles,
  sanitizeAuthzAuditRow,
} from "../src/utils/permissionHelpers.js";

test("normalizePermissionSnapshot normalizes backend /auth/me/permissions responses safely", () => {
  assert.deepEqual(normalizePermissionSnapshot(null), EMPTY_PERMISSION_SNAPSHOT);

  const snapshot = normalizePermissionSnapshot({
    user_id: "u-biz-1",
    roles: [" business ", "BUSINESS"],
    permissions: ["TASK:CREATE", "client_dashboard:read", "task:create"],
    is_admin: false,
    catalog_version: "2026.1",
    policy_version: 7,
    scoped_grants: [{ grant_id: "g1" }],
  });

  assert.equal(snapshot.userId, "u-biz-1");
  assert.deepEqual(snapshot.roles, ["BUSINESS"]);
  assert.deepEqual(snapshot.permissions, ["task:create", "client_dashboard:read"]);
  assert.equal(snapshot.isAdmin, false);
  assert.equal(snapshot.catalogVersion, "2026.1");
  assert.equal(snapshot.policyVersion, 7);
  assert.equal(snapshot.scopedGrants.length, 1);
});

test("permission predicates evaluate single, any, all, and fail closed", () => {
  const snapshot = normalizePermissionSnapshot({
    user_id: "u-sup-1",
    roles: ["SUPPORT_ADMIN"],
    permissions: [PERMISSIONS.ADMIN_DASHBOARD_READ, PERMISSIONS.DISPUTE_MANAGE],
    is_admin: true,
    policy_version: 3,
  });

  assert.equal(hasPermission(snapshot, PERMISSIONS.ADMIN_DASHBOARD_READ), true);
  assert.equal(hasPermission(snapshot, PERMISSIONS.AUTHZ_POLICY_GRANT), false);
  assert.equal(hasPermission(EMPTY_PERMISSION_SNAPSHOT, PERMISSIONS.TASK_CREATE), false);
  assert.equal(
    hasAnyPermission(snapshot, [PERMISSIONS.AUTHZ_POLICY_GRANT, PERMISSIONS.DISPUTE_MANAGE]),
    true
  );
  assert.equal(
    hasAnyPermission(snapshot, [PERMISSIONS.AUTHZ_POLICY_GRANT, PERMISSIONS.ADMIN_ACCOUNT_CREATE]),
    false
  );
  assert.equal(
    hasAllPermissions(snapshot, [PERMISSIONS.ADMIN_DASHBOARD_READ, PERMISSIONS.DISPUTE_MANAGE]),
    true
  );
  assert.equal(
    hasAllPermissions(snapshot, [PERMISSIONS.ADMIN_DASHBOARD_READ, PERMISSIONS.AUTHZ_POLICY_GRANT]),
    false
  );
});

test("role normalization supports BUSINESS client parity and admin sub-roles", () => {
  assert.equal(isClientEquivalentRole("BUSINESS"), true);
  assert.equal(isClientEquivalentRole("WORKER"), false);
  assert.equal(isAdminRole("VERIFICATION_ADMIN"), true);
  assert.equal(isAdminRole("SUPER_ADMIN"), true);
  assert.equal(isAdminRole("BUSINESS"), false);

  const bizUser = { role: "BUSINESS" };
  assert.equal(hasAllowedRole(EMPTY_PERMISSION_SNAPSHOT, ["CLIENT"], bizUser), true);
  assert.equal(hasAllowedRole(EMPTY_PERMISSION_SNAPSHOT, ["WORKER"], bizUser), false);

  const verAdmin = { role: "ADMIN", admin_role: "VERIFICATION_ADMIN" };
  assert.deepEqual(resolveEffectiveRoles(EMPTY_PERMISSION_SNAPSHOT, verAdmin), [
    "ADMIN",
    "VERIFICATION_ADMIN",
  ]);
  assert.equal(hasAllowedRole(EMPTY_PERMISSION_SNAPSHOT, ["ADMIN"], verAdmin), true);
});

test("dashboard path and step-up reauth detection handle BUSINESS and admin governance errors", () => {
  const bizSnapshot = normalizePermissionSnapshot({
    user_id: "b1",
    roles: ["BUSINESS"],
    permissions: [PERMISSIONS.CLIENT_DASHBOARD_READ],
  });
  const superSnapshot = normalizePermissionSnapshot({
    user_id: "a1",
    roles: ["SUPER_ADMIN"],
    permissions: [PERMISSIONS.ADMIN_DASHBOARD_READ],
    is_admin: true,
  });

  assert.equal(resolveDashboardPathFromAuth({ permissionSnapshot: bizSnapshot }), "/client-dashboard");
  assert.equal(resolveDashboardPathFromAuth({ permissionSnapshot: superSnapshot }), "/admin-dashboard");
  assert.equal(resolveDashboardPathFromAuth({ user: { role: "WORKER" } }), "/worker-dashboard");

  assert.equal(
    isStepUpReauthError({ status: 403, detail: "Recent authentication required for grant changes" }),
    true
  );
  assert.equal(isStepUpReauthError({ status: 401, detail: "Unauthorized" }), false);
});

test("route guard and navbar link filtering respect BUSINESS parity, admin sub-roles, and explicit denies", () => {
  assert.equal(isValidPermissionSnapshotPayload({}), false);
  assert.equal(
    isValidPermissionSnapshotPayload({ roles: ["CLIENT"], permissions: [] }),
    true
  );

  // BUSINESS receives full client route & nav access
  const bizSnap = normalizePermissionSnapshot({
    user_id: "b1",
    roles: ["BUSINESS"],
    permissions: [
      PERMISSIONS.CLIENT_DASHBOARD_READ,
      PERMISSIONS.TASK_CREATE,
      PERMISSIONS.TASK_LIST,
      PERMISSIONS.PROFILE_READ,
    ],
  });
  const bizPostVerdict = evaluatePermissionGate({
    permissionSnapshot: bizSnap,
    permissionsLoaded: true,
    user: { role: "BUSINESS" },
    allowedRoles: ["CLIENT", "ADMIN"],
    permission: PERMISSIONS.TASK_CREATE,
  });
  assert.equal(bizPostVerdict.allowed, true);
  assert.deepEqual(
    getAuthorizedNavItems({
      permissionSnapshot: bizSnap,
      permissionsLoaded: true,
      user: { role: "BUSINESS" },
    }).map((i) => i.to),
    ["/client-dashboard", "/post-task", "/my-jobs", "/profile"]
  );

  // Worker denied /post-task cleanly
  const workerSnap = normalizePermissionSnapshot({
    user_id: "w1",
    roles: ["WORKER"],
    permissions: [PERMISSIONS.WORKER_DASHBOARD_READ, PERMISSIONS.TASK_LIST, PERMISSIONS.PROFILE_READ],
  });
  const workerPostVerdict = evaluatePermissionGate({
    permissionSnapshot: workerSnap,
    permissionsLoaded: true,
    user: { role: "WORKER" },
    allowedRoles: ["CLIENT", "ADMIN"],
    permission: PERMISSIONS.TASK_CREATE,
  });
  assert.equal(workerPostVerdict.allowed, false);
  assert.equal(workerPostVerdict.reason, "role_mismatch");

  // VERIFICATION_ADMIN denied /post-task when permissionsLoaded is true (lacks task:create)
  const verAdminSnap = normalizePermissionSnapshot({
    user_id: "va1",
    roles: ["VERIFICATION_ADMIN"],
    permissions: [PERMISSIONS.ADMIN_DASHBOARD_READ, PERMISSIONS.TASK_LIST, PERMISSIONS.PROFILE_READ],
    is_admin: true,
  });
  const verPostVerdict = evaluatePermissionGate({
    permissionSnapshot: verAdminSnap,
    permissionsLoaded: true,
    user: { role: "ADMIN", admin_role: "VERIFICATION_ADMIN" },
    allowedRoles: ["CLIENT", "ADMIN"],
    permission: PERMISSIONS.TASK_CREATE,
  });
  assert.equal(verPostVerdict.allowed, false);
  assert.equal(verPostVerdict.reason, "missing_permission");
  assert.deepEqual(
    getAuthorizedNavItems({
      permissionSnapshot: verAdminSnap,
      permissionsLoaded: true,
      user: { role: "ADMIN", admin_role: "VERIFICATION_ADMIN" },
    }).map((i) => i.to),
    ["/admin-dashboard", "/tasks", "/profile"]
  );
});

test("admin governance helpers enforce self-modification lock, payload validation, and audit redaction", () => {
  assert.deepEqual(
    canMutateTargetAccount({ actorUserId: "a1", targetUserId: "a1", allowedByPermission: true }),
    { allowed: false, disabledReason: "self_modification_blocked" }
  );
  assert.deepEqual(
    canMutateTargetAccount({ actorUserId: "a1", targetUserId: "a2", allowedByPermission: true }),
    { allowed: true, disabledReason: null }
  );
  assert.deepEqual(
    canMutateTargetAccount({ actorUserId: "a1", targetUserId: "a2", allowedByPermission: false }),
    { allowed: false, disabledReason: "permission_denied" }
  );

  assert.throws(
    () => buildGrantCreatePayload({ userId: "u2", reason: "ok" }),
    /Audit reason must be at least 3 characters/
  );
  assert.throws(
    () => buildGrantCreatePayload({ userId: "u2", reason: "Valid reason" }),
    /Select a role or at least one permission/
  );
  const built = buildGrantCreatePayload({
    userId: "u2",
    effect: "ALLOW",
    roleId: "support_admin",
    permissions: ["TASK:CANCEL"],
    scopeType: "PLATFORM",
    reason: "Weekend dispute coverage",
  });
  assert.equal(built.user_id, "u2");
  assert.equal(built.effect, "allow");
  assert.equal(built.scope_type, "platform");
  assert.equal(built.role_id, "SUPPORT_ADMIN");
  assert.deepEqual(built.permissions, ["task:cancel"]);

  const sanitized = sanitizeAuthzAuditRow({
    event_id: "ev1",
    event_type: "access_denied",
    decision_outcome: "deny",
    permission: "admin_account:create",
    actor_user_id: "u1",
    target_user_id: "u2",
    metadata: {
      access_token: "super-secret-value",
      nested_jwt: "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig",
      path: "/admin/invite",
    },
  });
  assert.equal(sanitized.redactedMetadata.access_token, "[REDACTED]");
  assert.equal(sanitized.redactedMetadata.nested_jwt, "[REDACTED]");
  assert.equal(sanitized.redactedMetadata.path, "/admin/invite");
});

test("canAccessAuthzGovernancePanel excludes audit-only sub-roles and allows governance roles", () => {
  assert.ok(!GOVERNANCE_PANEL_PERMISSIONS.includes(PERMISSIONS.AUDIT_LOG_READ));
  assert.equal(
    canAccessAuthzGovernancePanel({
      permissions: [PERMISSIONS.AUDIT_LOG_READ, PERMISSIONS.VERIFICATION_REVIEW],
    }),
    false
  );
  assert.equal(
    canAccessAuthzGovernancePanel({
      permissions: [PERMISSIONS.AUDIT_LOG_READ],
    }),
    false
  );
  assert.equal(
    canAccessAuthzGovernancePanel({
      permissions: [PERMISSIONS.AUTHZ_POLICY_READ],
    }),
    true
  );
  assert.equal(
    canAccessAuthzGovernancePanel({
      permissions: [PERMISSIONS.SECURITY_AUDIT_READ],
    }),
    true
  );
  assert.equal(
    canAccessAuthzGovernancePanel({
      permissions: [PERMISSIONS.AUTHZ_POLICY_GRANT],
    }),
    true
  );
});

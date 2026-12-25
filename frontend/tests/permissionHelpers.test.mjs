import test from "node:test";
import assert from "node:assert/strict";
import {
  EMPTY_PERMISSION_SNAPSHOT,
  PERMISSIONS,
  hasAllPermissions,
  hasAllowedRole,
  hasAnyPermission,
  hasPermission,
  isAdminRole,
  isClientEquivalentRole,
  isStepUpReauthError,
  normalizePermissionSnapshot,
  resolveDashboardPathFromAuth,
  resolveEffectiveRoles,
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

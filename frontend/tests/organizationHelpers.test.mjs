import test from "node:test";
import assert from "node:assert/strict";
import {
  ACTIVE_ORG_STORAGE_KEY,
  EMPTY_WORKSPACE_STATE,
  ORG_STATUSES,
  TENANT_PERMISSIONS,
  TENANT_ROLES,
  buildAdminOrgSuspendReason,
  buildCreateOrganizationPayload,
  buildInviteIssuePayload,
  buildOrganizationLookupMap,
  buildOrganizationSettingsPayload,
  buildOrgQueryString,
  buildScrubbedInvitePath,
  canLeaveOrganization,
  canMutateWorkspaceOrganization,
  computeSeatUtilization,
  countActiveOwners,
  evaluateInvitationRowActions,
  evaluateMemberManagementActions,
  evaluateOrganizationLifecycleActions,
  extractInviteTokenFromLocation,
  filterOrganizationsForDirectory,
  getTenantPermissionsForWorkspace,
  hasTenantPermission,
  normalizeOrganizationList,
  normalizeWorkspaceSwitchPayload,
  persistStoredWorkspaceOrgId,
  resolveStoredWorkspaceOrgId,
  resolveTenantBadge,
  validateAdminSupportReason,
} from "../src/utils/organizationHelpers.js";

test("workspace normalization handles personal mode, active organization mode, and fail-closed tenant RBAC", () => {
  assert.equal(EMPTY_WORKSPACE_STATE.mode, "personal");
  assert.equal(hasTenantPermission(EMPTY_WORKSPACE_STATE, TENANT_PERMISSIONS.ORGANIZATION_READ), false);

  const list = normalizeOrganizationList([
    {
      organization: {
        organization_id: "org_1",
        slug: "colombo-grid",
        display_name: "Colombo Grid",
        legal_name: "Colombo Grid Ltd",
        org_type: "enterprise",
        status: ORG_STATUSES.ACTIVE,
      },
      membership: { member_id: "m_1", user_id: "u_1", role: TENANT_ROLES.ADMIN, status: "active" },
    },
  ]);
  assert.equal(list.length, 1);

  const switched = normalizeWorkspaceSwitchPayload(
    {
      mode: "organization",
      organization_id: "org_1",
      verified_by_server: true,
      organization: list[0].organization,
      membership: list[0].membership,
      effective_permissions: ["organization:read", "task:create"],
    },
    list
  );
  assert.equal(switched.mode, "organization");
  assert.equal(switched.verifiedByServer, true);
  assert.equal(canMutateWorkspaceOrganization(switched), true);
  assert.equal(hasTenantPermission(switched, TENANT_PERMISSIONS.TASK_CREATE), true);
  assert.equal(hasTenantPermission(switched, TENANT_PERMISSIONS.ORGANIZATION_SUSPEND), false);

  const suspended = {
    ...switched,
    organization: { ...switched.organization, status: ORG_STATUSES.SUSPENDED },
  };
  assert.equal(canMutateWorkspaceOrganization(suspended), false);

  // Fallback permissions when effective_permissions array is omitted
  const viewerState = normalizeWorkspaceSwitchPayload({
    mode: "organization",
    organization_id: "org_1",
    verified_by_server: true,
    organization: list[0].organization,
    membership: { member_id: "m_v", user_id: "u_2", role: TENANT_ROLES.VIEWER, status: "active" },
    effective_permissions: [],
  });
  assert.ok(getTenantPermissionsForWorkspace(viewerState).includes(TENANT_PERMISSIONS.ORGANIZATION_READ));
  assert.equal(hasTenantPermission(viewerState, TENANT_PERMISSIONS.TASK_CREATE), false);
});

test("storage persistence, query builder, invite URL fragment scrubbing, and tenant badges", () => {
  const store = new Map();
  const mockStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  };

  assert.equal(resolveStoredWorkspaceOrgId(mockStorage), null);
  persistStoredWorkspaceOrgId("org_colombo_1", mockStorage);
  assert.equal(store.get(ACTIVE_ORG_STORAGE_KEY), "org_colombo_1");
  assert.equal(resolveStoredWorkspaceOrgId(mockStorage), "org_colombo_1");
  persistStoredWorkspaceOrgId(null, mockStorage);
  assert.equal(resolveStoredWorkspaceOrgId(mockStorage), null);

  assert.equal(buildOrgQueryString({ page: 1, search: " kandy ", empty: "" }), "?page=1&search=kandy");
  assert.equal(buildOrgQueryString({}), "");

  assert.equal(
    extractInviteTokenFromLocation({ hash: "#token=secret_frag_123&src=mail", search: "?token=ignored" }),
    "secret_frag_123"
  );
  assert.equal(extractInviteTokenFromLocation({ search: "?token=legacy_query_tok" }), "legacy_query_tok");
  assert.equal(buildScrubbedInvitePath("/accept-org-invite#token=secret"), "/accept-org-invite");

  const orgMap = { org_1: { display_name: "Kandy Facilities" } };
  assert.deepEqual(resolveTenantBadge({ organizationId: null }, orgMap), {
    isOrganization: false,
    organizationId: null,
    label: "Personal Workspace",
    visibility: "marketplace_public",
  });
  assert.deepEqual(
    resolveTenantBadge({ organizationId: "org_1", visibility: "organization_only" }, orgMap),
    {
      isOrganization: true,
      organizationId: "org_1",
      label: "Kandy Facilities",
      visibility: "organization_only",
    }
  );
});

test("directory filtering and create organization payload validation enforce schema invariants", () => {
  const entries = [
    { organization: { organization_id: "o1", slug: "alpha-ops", display_name: "Alpha Ops", status: "active" } },
    { organization: { organization_id: "o2", slug: "beta-hold", display_name: "Beta Hold", status: "suspended" } },
  ];
  assert.equal(filterOrganizationsForDirectory(entries, { search: "alpha" }).length, 1);
  assert.equal(filterOrganizationsForDirectory(entries, { status: "suspended" }).length, 1);

  assert.throws(
    () => buildCreateOrganizationPayload({ displayName: "A" }),
    /between 2 and 120 characters/
  );
  assert.throws(
    () => buildCreateOrganizationPayload({ displayName: "Valid Name", orgType: "unknown_type" }),
    /Unsupported organization type/
  );

  const built = buildCreateOrganizationPayload({
    displayName: "  Colombo Power Group ",
    legalName: "Colombo Power (Pvt) Ltd",
    slug: "colombo-power",
    orgType: "ENTERPRISE",
    contactEmail: "Ops@Power.lk",
    countryCode: "lk",
    defaultLocale: "ta",
  });
  assert.equal(built.display_name, "Colombo Power Group");
  assert.equal(built.org_type, "enterprise");
  assert.equal(built.contact_email, "ops@power.lk");
  assert.equal(built.country_code, "LK");
  assert.equal(built.default_locale, "ta");
});

test("member management and last-owner guardrails enforce hierarchy and safe leave", () => {
  const ownerSelf = { member_id: "m1", user_id: "u1", role: TENANT_ROLES.OWNER, status: "active" };
  const adminOther = { member_id: "m2", user_id: "u2", role: TENANT_ROLES.ADMIN, status: "active" };
  const memberOther = { member_id: "m3", user_id: "u3", role: TENANT_ROLES.MEMBER, status: "active" };
  const rosterSingleOwner = [ownerSelf, adminOther, memberOther];

  assert.equal(countActiveOwners(rosterSingleOwner), 1);
  assert.deepEqual(canLeaveOrganization(rosterSingleOwner, ownerSelf), {
    allowed: false,
    reason: "last_owner_protected",
  });
  assert.deepEqual(canLeaveOrganization(rosterSingleOwner, adminOther), {
    allowed: true,
    reason: null,
  });

  // Owner cannot demote self when sole owner, but can transfer ownership or remove others
  assert.deepEqual(
    evaluateMemberManagementActions({
      organizationStatus: ORG_STATUSES.ACTIVE,
      actorMember: ownerSelf,
      targetMember: ownerSelf,
      members: rosterSingleOwner,
    }),
    { canEditRole: false, canRemove: false, canTransferOwnership: false }
  );
  assert.deepEqual(
    evaluateMemberManagementActions({
      organizationStatus: ORG_STATUSES.ACTIVE,
      actorMember: ownerSelf,
      targetMember: adminOther,
      members: rosterSingleOwner,
    }),
    { canEditRole: true, canRemove: true, canTransferOwnership: true }
  );

  // Admin cannot edit/remove owner or transfer ownership, nor mutate when suspended
  assert.deepEqual(
    evaluateMemberManagementActions({
      organizationStatus: ORG_STATUSES.ACTIVE,
      actorMember: adminOther,
      targetMember: ownerSelf,
      members: rosterSingleOwner,
    }),
    { canEditRole: false, canRemove: false, canTransferOwnership: false }
  );
  assert.deepEqual(
    evaluateMemberManagementActions({
      organizationStatus: ORG_STATUSES.SUSPENDED,
      actorMember: ownerSelf,
      targetMember: memberOther,
      members: rosterSingleOwner,
    }),
    { canEditRole: false, canRemove: false, canTransferOwnership: false }
  );
});

test("invitation payload validation and invitation row actions enforce role and resend caps", () => {
  assert.throws(
    () => buildInviteIssuePayload({ invitedEmail: "invalid", role: "member" }),
    /valid email address/
  );
  assert.throws(
    () => buildInviteIssuePayload({ invitedEmail: "new@iws.lk", role: "owner" }),
    /admin, member, or viewer/
  );
  assert.throws(
    () => buildInviteIssuePayload({ invitedEmail: "new@iws.lk", role: "member", ttlHours: 999 }),
    /between 1 and 720/
  );

  const built = buildInviteIssuePayload({ invitedEmail: "Lead@Org.LK", role: "ADMIN", ttlHours: 48 });
  assert.deepEqual(built, { invited_email: "lead@org.lk", role: "admin", ttl_hours: 48 });

  const adminActor = { member_id: "m2", role: "admin", status: "active" };
  const viewerActor = { member_id: "m4", role: "viewer", status: "active" };
  const pendingInv = { status: "pending", resend_count: 1, max_resends: 5 };
  const maxedInv = { status: "pending", resend_count: 5, max_resends: 5 };

  assert.deepEqual(
    evaluateInvitationRowActions({ organizationStatus: ORG_STATUSES.ACTIVE, actorMember: adminActor, invitation: pendingInv }),
    { canIssue: true, canResend: true, canRevoke: true, resendsRemaining: 4 }
  );
  assert.deepEqual(
    evaluateInvitationRowActions({ organizationStatus: ORG_STATUSES.ACTIVE, actorMember: adminActor, invitation: maxedInv }),
    { canIssue: true, canResend: false, canRevoke: true, resendsRemaining: 0 }
  );
  assert.deepEqual(
    evaluateInvitationRowActions({ organizationStatus: ORG_STATUSES.ACTIVE, actorMember: viewerActor, invitation: pendingInv }),
    { canIssue: false, canResend: false, canRevoke: false, resendsRemaining: 4 }
  );
});

test("organization settings validation, lifecycle actions, and seat utilization enforce invariants", () => {
  assert.throws(
    () => buildOrganizationSettingsPayload({ default_task_visibility: "everyone" }),
    /marketplace_public or organization_only/
  );
  assert.throws(
    () => buildOrganizationSettingsPayload({ default_locale: "fr" }),
    /en, ta, or si/
  );
  assert.throws(
    () => buildOrganizationSettingsPayload({ audit_retention_days: 10 }),
    /30 and 3650/
  );

  const built = buildOrganizationSettingsPayload({
    default_task_visibility: "organization_only",
    default_locale: "ta",
    audit_retention_days: 180,
    allow_external_worker_applications: false,
  });
  assert.deepEqual(built, {
    default_task_visibility: "organization_only",
    allow_external_worker_applications: false,
    require_member_invite_approval: true,
    default_locale: "ta",
    audit_retention_days: 180,
    data_export_enabled: true,
  });

  const owner = { member_id: "m1", role: "owner", status: "active" };
  const admin = { member_id: "m2", role: "admin", status: "active" };
  assert.deepEqual(
    evaluateOrganizationLifecycleActions({ organizationStatus: ORG_STATUSES.ACTIVE, actorMember: owner }),
    {
      canEditSettings: true,
      canExportSummary: true,
      canViewAudit: true,
      canSuspend: true,
      canReactivate: false,
      canArchive: true,
      canRequestDeletion: true,
    }
  );
  assert.deepEqual(
    evaluateOrganizationLifecycleActions({ organizationStatus: ORG_STATUSES.SUSPENDED, actorMember: admin }),
    {
      canEditSettings: false,
      canExportSummary: true,
      canViewAudit: true,
      canSuspend: false,
      canReactivate: false,
      canArchive: false,
      canRequestDeletion: false,
    }
  );

  assert.deepEqual(
    computeSeatUtilization({ active_members: 3, pending_invites: 2, max_seats: 10 }),
    {
      activeMembers: 3,
      pendingInvites: 2,
      occupiedSeats: 5,
      maxSeats: 10,
      availableSeats: 5,
      percentage: 50,
    }
  );
});

test("admin oversight support reasons, suspend reasons, and org lookup maps enforce contracts", () => {
  assert.throws(() => validateAdminSupportReason("short"), /8 and 280/);
  assert.equal(validateAdminSupportReason("  Investigating ticket 44  "), "Investigating ticket 44");

  assert.throws(() => buildAdminOrgSuspendReason("bad"), /5 and 280/);
  assert.equal(buildAdminOrgSuspendReason("  Policy breach audit  "), "Policy breach audit");

  const lookup = buildOrganizationLookupMap([
    { organization: { organization_id: "org_a", display_name: "Alpha Corp" }, membership: { role: "owner" } },
    { organization_id: "org_b", display_name: "Beta Studio" },
  ]);
  assert.equal(lookup.org_a.display_name, "Alpha Corp");
  assert.equal(lookup.org_b.display_name, "Beta Studio");
  assert.deepEqual(buildOrganizationLookupMap(null), {});
});

/**
 * Pure multi-tenant organization helpers, workspace state normalization,
 * tenant RBAC predicates, safe fragment-token scrubbing, and UI formatters.
 */

export const ACTIVE_ORG_STORAGE_KEY = "iws_active_org_id";

export const TENANT_ROLES = Object.freeze({
  OWNER: "owner",
  ADMIN: "admin",
  MEMBER: "member",
  VIEWER: "viewer",
});

export const ORG_STATUSES = Object.freeze({
  ACTIVE: "active",
  SUSPENDED: "suspended",
  ARCHIVED: "archived",
  DELETION_PENDING: "deletion_pending",
});

export const ORG_TYPES = Object.freeze([
  "enterprise",
  "smb",
  "agency",
  "nonprofit",
  "cooperative",
  "sole_proprietorship",
]);

export const TENANT_PERMISSIONS = Object.freeze({
  ORGANIZATION_READ: "organization:read",
  ORGANIZATION_UPDATE: "organization:update",
  ORGANIZATION_SUSPEND: "organization:suspend",
  ORGANIZATION_ACTIVATE: "organization:activate",
  ORGANIZATION_ARCHIVE: "organization:archive",
  ORGANIZATION_DELETE: "organization:delete",
  ORGANIZATION_EXPORT: "organization:export",
  ORGANIZATION_AUDIT_READ: "organization:audit_read",
  ORGANIZATION_SETTINGS_READ: "organization_settings:read",
  ORGANIZATION_SETTINGS_UPDATE: "organization_settings:update",
  ORGANIZATION_MEMBER_LIST: "organization_member:list",
  ORGANIZATION_MEMBER_UPDATE: "organization_member:update",
  ORGANIZATION_MEMBER_DELETE: "organization_member:delete",
  ORGANIZATION_MEMBER_TRANSFER: "organization_member:transfer",
  ORGANIZATION_INVITE_CREATE: "organization_invite:create",
  ORGANIZATION_INVITE_LIST: "organization_invite:list",
  ORGANIZATION_INVITE_REVOKE: "organization_invite:revoke",
  TASK_CREATE: "task:create",
  TASK_READ: "task:read",
  TASK_LIST: "task:list",
  TASK_UPDATE: "task:update",
  FILE_READ: "file:read",
  FILE_UPLOAD: "file:upload",
});

const ROLE_PERMISSION_FALLBACK = Object.freeze({
  [TENANT_ROLES.VIEWER]: Object.freeze([
    TENANT_PERMISSIONS.ORGANIZATION_READ,
    TENANT_PERMISSIONS.ORGANIZATION_SETTINGS_READ,
    TENANT_PERMISSIONS.ORGANIZATION_MEMBER_LIST,
    TENANT_PERMISSIONS.ORGANIZATION_INVITE_LIST,
  ]),
  [TENANT_ROLES.MEMBER]: Object.freeze([
    TENANT_PERMISSIONS.ORGANIZATION_READ,
    TENANT_PERMISSIONS.ORGANIZATION_SETTINGS_READ,
    TENANT_PERMISSIONS.ORGANIZATION_MEMBER_LIST,
    TENANT_PERMISSIONS.ORGANIZATION_INVITE_LIST,
    TENANT_PERMISSIONS.TASK_CREATE,
    TENANT_PERMISSIONS.TASK_READ,
    TENANT_PERMISSIONS.TASK_LIST,
    TENANT_PERMISSIONS.TASK_UPDATE,
    TENANT_PERMISSIONS.FILE_READ,
    TENANT_PERMISSIONS.FILE_UPLOAD,
  ]),
  [TENANT_ROLES.ADMIN]: Object.freeze([
    TENANT_PERMISSIONS.ORGANIZATION_READ,
    TENANT_PERMISSIONS.ORGANIZATION_SETTINGS_READ,
    TENANT_PERMISSIONS.ORGANIZATION_MEMBER_LIST,
    TENANT_PERMISSIONS.ORGANIZATION_INVITE_LIST,
    TENANT_PERMISSIONS.TASK_CREATE,
    TENANT_PERMISSIONS.TASK_READ,
    TENANT_PERMISSIONS.TASK_LIST,
    TENANT_PERMISSIONS.TASK_UPDATE,
    TENANT_PERMISSIONS.FILE_READ,
    TENANT_PERMISSIONS.FILE_UPLOAD,
    TENANT_PERMISSIONS.ORGANIZATION_UPDATE,
    TENANT_PERMISSIONS.ORGANIZATION_EXPORT,
    TENANT_PERMISSIONS.ORGANIZATION_SETTINGS_UPDATE,
    TENANT_PERMISSIONS.ORGANIZATION_MEMBER_UPDATE,
    TENANT_PERMISSIONS.ORGANIZATION_MEMBER_DELETE,
    TENANT_PERMISSIONS.ORGANIZATION_INVITE_CREATE,
    TENANT_PERMISSIONS.ORGANIZATION_INVITE_REVOKE,
    TENANT_PERMISSIONS.ORGANIZATION_AUDIT_READ,
  ]),
  [TENANT_ROLES.OWNER]: Object.freeze(Object.values(TENANT_PERMISSIONS)),
});

export const EMPTY_WORKSPACE_STATE = Object.freeze({
  mode: "personal",
  activeOrganizationId: null,
  verifiedByServer: false,
  organization: null,
  membership: null,
  effectivePermissions: Object.freeze([]),
  organizations: Object.freeze([]),
  loaded: false,
});

export function normalizeOrganizationSummary(item) {
  if (!item || typeof item !== "object") return null;
  const org = item.organization && typeof item.organization === "object" ? item.organization : item;
  const membership = item.membership && typeof item.membership === "object" ? item.membership : null;
  const orgId = String(org.organization_id || "").trim();
  if (!orgId) return null;
  return {
    organization: {
      organization_id: orgId,
      slug: String(org.slug || ""),
      display_name: String(org.display_name || org.slug || orgId),
      legal_name: String(org.legal_name || org.display_name || ""),
      org_type: String(org.org_type || "smb").toLowerCase(),
      status: String(org.status || ORG_STATUSES.ACTIVE).toLowerCase(),
      owner_user_id: String(org.owner_user_id || ""),
      country_code: String(org.country_code || "LK"),
      contact_email: org.contact_email || null,
      suspension_reason: org.suspension_reason || null,
      retention_until: org.retention_until || null,
      created_at: org.created_at || "",
      updated_at: org.updated_at || "",
      version: Number(org.version || 1),
    },
    membership: membership
      ? {
          member_id: String(membership.member_id || ""),
          organization_id: String(membership.organization_id || orgId),
          user_id: String(membership.user_id || ""),
          role: String(membership.role || TENANT_ROLES.VIEWER).toLowerCase(),
          status: String(membership.status || "active").toLowerCase(),
          joined_at: membership.joined_at || "",
        }
      : null,
  };
}

export function normalizeOrganizationList(items = []) {
  if (!Array.isArray(items)) return Object.freeze([]);
  return Object.freeze(items.map(normalizeOrganizationSummary).filter(Boolean));
}

export function normalizeWorkspaceSwitchPayload(payload, organizations = []) {
  if (!payload || typeof payload !== "object" || payload.mode !== "organization" || !payload.organization_id) {
    return {
      ...EMPTY_WORKSPACE_STATE,
      organizations: normalizeOrganizationList(organizations),
      loaded: true,
    };
  }
  const normalized = normalizeOrganizationSummary({
    organization: payload.organization,
    membership: payload.membership,
  });
  const perms = Array.isArray(payload.effective_permissions)
    ? Object.freeze(payload.effective_permissions.map((p) => String(p).trim().toLowerCase()).filter(Boolean))
    : Object.freeze([]);

  return {
    mode: "organization",
    activeOrganizationId: String(payload.organization_id),
    verifiedByServer: Boolean(payload.verified_by_server),
    organization: normalized?.organization || null,
    membership: normalized?.membership || null,
    effectivePermissions: perms,
    organizations: normalizeOrganizationList(organizations),
    loaded: true,
  };
}

export function getTenantPermissionsForWorkspace(workspace) {
  if (!workspace || workspace.mode !== "organization") {
    return [];
  }
  if (Array.isArray(workspace.effectivePermissions) && workspace.effectivePermissions.length > 0) {
    return workspace.effectivePermissions;
  }
  const role = String(workspace.membership?.role || "").trim().toLowerCase();
  return ROLE_PERMISSION_FALLBACK[role] || [];
}

export function hasTenantPermission(workspace, permission) {
  const perm = String(permission || "").trim().toLowerCase();
  if (!perm || !workspace || workspace.mode !== "organization") {
    return false;
  }
  return getTenantPermissionsForWorkspace(workspace).includes(perm);
}

export function canMutateWorkspaceOrganization(workspace) {
  if (!workspace || workspace.mode !== "organization" || !workspace.organization) {
    return false;
  }
  return String(workspace.organization.status || "").toLowerCase() === ORG_STATUSES.ACTIVE;
}

export function resolveStoredWorkspaceOrgId(storage = typeof localStorage !== "undefined" ? localStorage : null) {
  if (!storage || typeof storage.getItem !== "function") return null;
  try {
    const raw = String(storage.getItem(ACTIVE_ORG_STORAGE_KEY) || "").trim();
    if (!raw || raw.length > 80 || /\s/.test(raw)) {
      return null;
    }
    return raw;
  } catch {
    return null;
  }
}

export function persistStoredWorkspaceOrgId(
  orgId,
  storage = typeof localStorage !== "undefined" ? localStorage : null
) {
  if (!storage) return;
  try {
    const cleaned = String(orgId || "").trim();
    if (!cleaned) {
      if (typeof storage.removeItem === "function") {
        storage.removeItem(ACTIVE_ORG_STORAGE_KEY);
      }
    } else if (typeof storage.setItem === "function") {
      storage.setItem(ACTIVE_ORG_STORAGE_KEY, cleaned);
    }
  } catch {
    // Ignore storage quota / privacy mode failures.
  }
}

export function buildOrgQueryString(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== undefined && value !== null && String(value).trim() !== "") {
      search.set(key, String(value).trim());
    }
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

export function extractInviteTokenFromLocation(locationLike) {
  if (!locationLike) return "";
  const hash = String(locationLike.hash || "");
  if (hash) {
    const cleanHash = hash.startsWith("#") ? hash.slice(1) : hash;
    const hashParams = new URLSearchParams(cleanHash);
    const fromHash = String(hashParams.get("token") || "").trim();
    if (fromHash) return fromHash;
    if (cleanHash.startsWith("token=")) {
      return cleanHash.slice("token=".length).trim();
    }
  }
  const search = String(locationLike.search || "");
  if (search) {
    const searchParams = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search);
    const fromQuery = String(searchParams.get("token") || "").trim();
    if (fromQuery) return fromQuery;
  }
  return "";
}

export function buildScrubbedInvitePath(pathname = "/accept-org-invite") {
  const cleaned = String(pathname || "/accept-org-invite").split("#")[0].split("?")[0];
  return cleaned || "/accept-org-invite";
}

export function resolveTenantBadge(record, orgByIdMap = {}, personalLabel = "Personal Workspace") {
  const orgId = String(record?.organizationId || record?.organization_id || "").trim();
  if (!orgId) {
    return {
      isOrganization: false,
      organizationId: null,
      label: personalLabel,
      visibility: "marketplace_public",
    };
  }
  const knownOrg = orgByIdMap && typeof orgByIdMap === "object" ? orgByIdMap[orgId] : null;
  return {
    isOrganization: true,
    organizationId: orgId,
    label: knownOrg?.display_name || record?.organizationName || orgId,
    visibility: String(record?.visibility || "marketplace_public").toLowerCase(),
  };
}

export function filterOrganizationsForDirectory(entries = [], { search = "", status = "" } = {}) {
  const normalizedSearch = String(search || "").trim().toLowerCase();
  const normalizedStatus = String(status || "").trim().toLowerCase();
  return (Array.isArray(entries) ? entries : []).filter((entry) => {
    const org = entry?.organization;
    if (!org) return false;
    if (normalizedStatus && org.status !== normalizedStatus) {
      return false;
    }
    if (normalizedSearch) {
      const hay = `${org.display_name || ""} ${org.legal_name || ""} ${org.slug || ""}`.toLowerCase();
      if (!hay.includes(normalizedSearch)) {
        return false;
      }
    }
    return true;
  });
}

export function buildCreateOrganizationPayload(form = {}) {
  const displayName = String(form.displayName || "").trim();
  if (displayName.length < 2 || displayName.length > 120) {
    throw new Error("Organization display name must be between 2 and 120 characters");
  }
  const legalName = String(form.legalName || "").trim();
  const slug = String(form.slug || "").trim().toLowerCase();
  const orgType = String(form.orgType || "smb").trim().toLowerCase();
  const contactEmail = String(form.contactEmail || "").trim().toLowerCase();
  const countryCode = String(form.countryCode || "LK").trim().toUpperCase() || "LK";
  const defaultLocale = String(form.defaultLocale || "en").trim().toLowerCase() || "en";

  if (!ORG_TYPES.includes(orgType)) {
    throw new Error("Unsupported organization type selected");
  }

  return {
    display_name: displayName,
    legal_name: legalName || null,
    slug: slug || null,
    org_type: orgType,
    contact_email: contactEmail || null,
    country_code: countryCode.slice(0, 2),
    default_locale: ["en", "ta", "si"].includes(defaultLocale) ? defaultLocale : "en",
  };
}

export function countActiveOwners(members = []) {
  return (Array.isArray(members) ? members : []).filter(
    (m) => String(m?.status || "").toLowerCase() === "active" && String(m?.role || "").toLowerCase() === TENANT_ROLES.OWNER
  ).length;
}

export function canLeaveOrganization(members = [], actorMember = null) {
  if (!actorMember || String(actorMember.status || "").toLowerCase() !== "active") {
    return { allowed: false, reason: "inactive_membership" };
  }
  const role = String(actorMember.role || "").toLowerCase();
  if (role === TENANT_ROLES.OWNER && countActiveOwners(members) <= 1) {
    return { allowed: false, reason: "last_owner_protected" };
  }
  return { allowed: true, reason: null };
}

export function evaluateMemberManagementActions({
  organizationStatus = ORG_STATUSES.ACTIVE,
  actorMember = null,
  targetMember = null,
  members = [],
} = {}) {
  const isActiveOrg = String(organizationStatus || "").toLowerCase() === ORG_STATUSES.ACTIVE;
  if (!isActiveOrg || !actorMember || !targetMember) {
    return {
      canEditRole: false,
      canRemove: false,
      canTransferOwnership: false,
    };
  }
  const actorRole = String(actorMember.role || "").toLowerCase();
  const targetRole = String(targetMember.role || "").toLowerCase();
  const targetActive = String(targetMember.status || "").toLowerCase() === "active";
  const isSelf = String(actorMember.member_id || "") === String(targetMember.member_id || "");
  const isAdminOrOwner = actorRole === TENANT_ROLES.OWNER || actorRole === TENANT_ROLES.ADMIN;
  const activeOwners = countActiveOwners(members);
  const targetIsSoleOwner = targetRole === TENANT_ROLES.OWNER && activeOwners <= 1;

  const canEditRole =
    isAdminOrOwner &&
    targetActive &&
    !targetIsSoleOwner &&
    (actorRole === TENANT_ROLES.OWNER || targetRole !== TENANT_ROLES.OWNER);

  const canRemove =
    isAdminOrOwner &&
    targetActive &&
    !isSelf &&
    !targetIsSoleOwner &&
    (actorRole === TENANT_ROLES.OWNER || targetRole !== TENANT_ROLES.OWNER);

  const canTransferOwnership =
    actorRole === TENANT_ROLES.OWNER &&
    targetActive &&
    !isSelf &&
    targetRole !== TENANT_ROLES.OWNER;

  return { canEditRole, canRemove, canTransferOwnership };
}

export function buildInviteIssuePayload(form = {}) {
  const email = String(form.invitedEmail || "").trim().toLowerCase();
  if (!email || !email.includes("@") || email.includes(" ")) {
    throw new Error("A valid email address is required");
  }
  const role = String(form.role || TENANT_ROLES.MEMBER).trim().toLowerCase();
  if (![TENANT_ROLES.ADMIN, TENANT_ROLES.MEMBER, TENANT_ROLES.VIEWER].includes(role)) {
    throw new Error("Invitations can only assign admin, member, or viewer roles");
  }
  const ttlHours = form.ttlHours !== undefined && form.ttlHours !== null && String(form.ttlHours).trim() !== ""
    ? Number(form.ttlHours)
    : null;
  if (ttlHours !== null && (!Number.isInteger(ttlHours) || ttlHours < 1 || ttlHours > 720)) {
    throw new Error("Invitation expiry hours must be an integer between 1 and 720");
  }
  return {
    invited_email: email,
    role,
    ttl_hours: ttlHours,
  };
}

export function evaluateInvitationRowActions({
  organizationStatus = ORG_STATUSES.ACTIVE,
  actorMember = null,
  invitation = null,
} = {}) {
  const actorRole = String(actorMember?.role || "").toLowerCase();
  const isAdminOrOwner = actorRole === TENANT_ROLES.OWNER || actorRole === TENANT_ROLES.ADMIN;
  const isActiveOrg = String(organizationStatus || "").toLowerCase() === ORG_STATUSES.ACTIVE;
  const isPending = String(invitation?.status || "").toLowerCase() === "pending";
  const resendsRemaining = Math.max(
    0,
    Number(invitation?.max_resends || 0) - Number(invitation?.resend_count || 0)
  );
  return {
    canIssue: isAdminOrOwner && isActiveOrg,
    canResend: isAdminOrOwner && isActiveOrg && isPending && resendsRemaining > 0,
    canRevoke: isAdminOrOwner && isPending,
    resendsRemaining,
  };
}

export const TASK_VISIBILITY_OPTIONS = ["marketplace_public", "organization_only"];
export const WORKSPACE_LOCALE_OPTIONS = ["en", "ta", "si"];

export function buildOrganizationSettingsPayload(form = {}) {
  const defaultTaskVisibility = String(
    form.default_task_visibility ?? form.defaultTaskVisibility ?? "marketplace_public"
  )
    .trim()
    .toLowerCase();
  if (!TASK_VISIBILITY_OPTIONS.includes(defaultTaskVisibility)) {
    throw new Error("Task visibility must be marketplace_public or organization_only");
  }

  const defaultLocale = String(form.default_locale ?? form.defaultLocale ?? "en")
    .trim()
    .toLowerCase();
  if (!WORKSPACE_LOCALE_OPTIONS.includes(defaultLocale)) {
    throw new Error("Default locale must be en, ta, or si");
  }

  const rawRetention = form.audit_retention_days ?? form.auditRetentionDays ?? 90;
  const retentionDays = Number(rawRetention);
  if (!Number.isInteger(retentionDays) || retentionDays < 30 || retentionDays > 3650) {
    throw new Error("Audit retention days must be an integer between 30 and 3650");
  }

  return {
    default_task_visibility: defaultTaskVisibility,
    allow_external_worker_applications: Boolean(
      form.allow_external_worker_applications ?? form.allowExternalWorkerApplications ?? true
    ),
    require_member_invite_approval: Boolean(
      form.require_member_invite_approval ?? form.requireMemberInviteApproval ?? true
    ),
    default_locale: defaultLocale,
    audit_retention_days: retentionDays,
    data_export_enabled: Boolean(
      form.data_export_enabled ?? form.dataExportEnabled ?? true
    ),
  };
}

export function evaluateOrganizationLifecycleActions({
  organizationStatus = ORG_STATUSES.ACTIVE,
  actorMember = null,
} = {}) {
  const actorRole = String(actorMember?.role || "").toLowerCase();
  const isOwner = actorRole === TENANT_ROLES.OWNER;
  const isAdminOrOwner = isOwner || actorRole === TENANT_ROLES.ADMIN;
  const status = String(organizationStatus || "").toLowerCase();

  return {
    canEditSettings: isAdminOrOwner && status === ORG_STATUSES.ACTIVE,
    canExportSummary: isAdminOrOwner && status !== ORG_STATUSES.ARCHIVED,
    canViewAudit: isAdminOrOwner,
    canSuspend: isOwner && status === ORG_STATUSES.ACTIVE,
    canReactivate:
      isOwner &&
      (status === ORG_STATUSES.SUSPENDED || status === ORG_STATUSES.DELETION_PENDING),
    canArchive:
      isOwner &&
      (status === ORG_STATUSES.ACTIVE || status === ORG_STATUSES.SUSPENDED),
    canRequestDeletion:
      isOwner &&
      status !== ORG_STATUSES.ARCHIVED &&
      status !== ORG_STATUSES.DELETION_PENDING,
  };
}

export function computeSeatUtilization(seats = null) {
  const activeMembers = Math.max(0, Number(seats?.active_members || 0));
  const pendingInvites = Math.max(0, Number(seats?.pending_invites || 0));
  const occupiedSeats = Math.max(
    activeMembers + pendingInvites,
    Number(seats?.occupied_seats || 0)
  );
  const maxSeats = Math.max(1, Number(seats?.max_seats || 10));
  const availableSeats = Math.max(0, maxSeats - occupiedSeats);
  const percentage = Math.min(100, Math.round((occupiedSeats / maxSeats) * 100));
  return {
    activeMembers,
    pendingInvites,
    occupiedSeats,
    maxSeats,
    availableSeats,
    percentage,
  };
}

export function buildOrganizationLookupMap(organizations = []) {
  const map = {};
  if (!Array.isArray(organizations)) return map;
  for (const item of organizations) {
    const org = item?.organization || item;
    const orgId = String(org?.organization_id || "").trim();
    if (orgId) {
      map[orgId] = org;
    }
  }
  return map;
}

export function validateAdminSupportReason(reason = "") {
  const cleaned = String(reason || "").trim();
  if (cleaned.length < 8 || cleaned.length > 280) {
    throw new Error("Audit support reason must be between 8 and 280 characters");
  }
  return cleaned;
}

export function buildAdminOrgSuspendReason(reason = "") {
  const cleaned = String(reason || "").trim();
  if (cleaned.length < 5 || cleaned.length > 280) {
    throw new Error("Suspension reason must be between 5 and 280 characters");
  }
  return cleaned;
}




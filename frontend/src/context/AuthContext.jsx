import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  clearActiveOrganizationHeader,
  clearAuth,
  getCurrentUser,
  getMyPermissions,
  listMyOrganizations,
  logoutSession,
  registerSessionTransportHandlers,
  setInMemoryAccessToken,
  switchWorkspace as switchWorkspaceApi,
} from "../services/api";
import {
  EMPTY_WORKSPACE_STATE,
  normalizeOrganizationList,
  normalizeWorkspaceSwitchPayload,
  persistStoredWorkspaceOrgId,
  resolveStoredWorkspaceOrgId,
} from "../utils/organizationHelpers";
import {
  EMPTY_PERMISSION_SNAPSHOT,
  hasAllPermissions,
  hasAnyPermission,
  hasPermission,
  isAdminRole,
  isValidPermissionSnapshotPayload,
  normalizePermissionSnapshot,
  resolveEffectiveRoles,
} from "../utils/permissionHelpers";
import {
  AUTH_STATES,
  deriveAuthOutcomeFromError,
  deriveStatusFromUser,
  getUserRole,
} from "./authStateHelpers";
import { AuthContext } from "./useAuth";

const AUTH_CHANNEL_NAME = "iws-auth-sync";

export function AuthProvider({ children }) {
  const [status, setStatus] = useState(AUTH_STATES.UNKNOWN);
  const [user, setUser] = useState(null);
  const [mfaChallenge, setMfaChallenge] = useState(null);
  const [pendingEmail, setPendingEmail] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [permissionSnapshot, setPermissionSnapshot] = useState(EMPTY_PERMISSION_SNAPSHOT);
  const [permissionsLoaded, setPermissionsLoaded] = useState(false);
  const [workspace, setWorkspace] = useState(EMPTY_WORKSPACE_STATE);

  const channelRef = useRef(null);

  const postCrossTab = useCallback((message) => {
    if (channelRef.current) {
      try {
        channelRef.current.postMessage(message);
      } catch {
        // Ignore closed channel errors.
      }
    }
  }, []);

  const clearSession = useCallback(
    (nextStatus = AUTH_STATES.EXPIRED, reason = "", broadcast = true) => {
      clearAuth();
      setUser(null);
      setMfaChallenge(null);
      setPermissionSnapshot(EMPTY_PERMISSION_SNAPSHOT);
      setPermissionsLoaded(false);
      setWorkspace(EMPTY_WORKSPACE_STATE);
      setStatusMessage(reason);
      setStatus(nextStatus);

      if (broadcast) {
        postCrossTab({ type: "session-cleared", nextStatus, reason });
      }
    },
    [postCrossTab]
  );

  const selectWorkspace = useCallback(
    async (organizationId = null, { organizationsOverride = null } = {}) => {
      const payload = await switchWorkspaceApi(organizationId || null);
      const nextOrgId = payload?.mode === "organization" ? payload.organization_id : null;
      persistStoredWorkspaceOrgId(nextOrgId);
      setWorkspace((prev) =>
        normalizeWorkspaceSwitchPayload(
          payload,
          organizationsOverride !== null ? organizationsOverride : prev.organizations
        )
      );
      return payload;
    },
    []
  );

  const refreshOrganizations = useCallback(async () => {
    try {
      const listRes = await listMyOrganizations({ page: 1, page_size: 50 });
      const normalizedList = normalizeOrganizationList(listRes?.items || []);
      const storedOrgId = resolveStoredWorkspaceOrgId();
      if (storedOrgId) {
        const match = normalizedList.find(
          (entry) =>
            entry.organization.organization_id === storedOrgId &&
            entry.organization.status !== "archived"
        );
        if (match) {
          try {
            const switched = await switchWorkspaceApi(storedOrgId);
            const nextState = normalizeWorkspaceSwitchPayload(switched, normalizedList);
            setWorkspace(nextState);
            return nextState;
          } catch {
            clearActiveOrganizationHeader();
            persistStoredWorkspaceOrgId(null);
          }
        } else {
          clearActiveOrganizationHeader();
          persistStoredWorkspaceOrgId(null);
        }
      }
      setWorkspace((prev) => {
        if (prev.mode === "organization" && prev.activeOrganizationId) {
          const activeEntry = normalizedList.find(
            (entry) =>
              entry.organization.organization_id === prev.activeOrganizationId &&
              entry.organization.status !== "archived"
          );
          if (activeEntry) {
            return {
              ...prev,
              organization: activeEntry.organization,
              membership: activeEntry.membership,
              organizations: normalizedList,
              loaded: true,
            };
          }
          clearActiveOrganizationHeader();
          persistStoredWorkspaceOrgId(null);
        }
        return {
          ...EMPTY_WORKSPACE_STATE,
          organizations: normalizedList,
          loaded: true,
        };
      });
      return normalizedList;
    } catch {
      return [];
    }
  }, []);

  const refreshPermissions = useCallback(
    async ({ broadcast = false } = {}) => {
      try {
        const payload = await getMyPermissions();
        if (!isValidPermissionSnapshotPayload(payload)) {
          return null;
        }
        const normalized = normalizePermissionSnapshot(payload);
        setPermissionSnapshot(normalized);
        setPermissionsLoaded(true);
        if (broadcast) {
          postCrossTab({
            type: "permissions-updated",
            policyVersion: normalized.policyVersion,
          });
        }
        return normalized;
      } catch (error) {
        const statusCode = Number(error?.status || 0);
        if (statusCode === 401 || statusCode === 403) {
          const outcome = deriveAuthOutcomeFromError(error);
          if (outcome.status === AUTH_STATES.SUSPENDED) {
            clearSession(AUTH_STATES.SUSPENDED, outcome.detail, false);
          } else {
            setPermissionSnapshot(EMPTY_PERMISSION_SNAPSHOT);
            setPermissionsLoaded(false);
          }
        }
        return null;
      }
    },
    [clearSession, postCrossTab]
  );

  const applyAuthPayload = useCallback(
    (payload, { broadcast = true } = {}) => {
      if (payload?.mfa_required) {
        setInMemoryAccessToken(null);
        setUser(null);
        setPermissionSnapshot(EMPTY_PERMISSION_SNAPSHOT);
        setPermissionsLoaded(false);
        setMfaChallenge({
          mfaToken: payload.mfa_token,
          methods: Array.isArray(payload.methods) ? payload.methods : [],
          expiresIn: Number(payload.expires_in || 300),
        });
        setStatusMessage("");
        setStatus(AUTH_STATES.MFA_REQUIRED);
        return AUTH_STATES.MFA_REQUIRED;
      }

      const nextUser = payload?.user;
      const nextToken = payload?.access_token || payload?.token || null;
      if (nextToken) {
        setInMemoryAccessToken(nextToken);
      }

      if (nextUser && getUserRole(nextUser)) {
        const derived = deriveStatusFromUser(nextUser);
        if (derived === AUTH_STATES.SUSPENDED) {
          clearSession(AUTH_STATES.SUSPENDED, "Account access is unavailable.", broadcast);
          return AUTH_STATES.SUSPENDED;
        }
        if (derived === AUTH_STATES.UNVERIFIED) {
          setPendingEmail(String(nextUser.email || ""));
          clearSession(AUTH_STATES.UNVERIFIED, "", broadcast);
          return AUTH_STATES.UNVERIFIED;
        }
        setUser(nextUser);
        setMfaChallenge(null);
        setPendingEmail("");
        setStatusMessage("");
        setStatus(AUTH_STATES.AUTHENTICATED);
        if (payload?.permissions_snapshot || payload?.permissions) {
          setPermissionSnapshot(
            normalizePermissionSnapshot(payload.permissions_snapshot || payload)
          );
          setPermissionsLoaded(true);
        } else {
          void refreshPermissions({ broadcast: false });
        }
        void refreshOrganizations();
        if (broadcast) {
          postCrossTab({ type: "session-updated" });
        }
        return AUTH_STATES.AUTHENTICATED;
      }

      clearSession(AUTH_STATES.EXPIRED, "", false);
      return AUTH_STATES.EXPIRED;
    },
    [clearSession, postCrossTab, refreshOrganizations, refreshPermissions]
  );

  const updateUser = useCallback((partialOrUpdater) => {
    setUser((prev) => {
      if (typeof partialOrUpdater === "function") {
        return partialOrUpdater(prev);
      }
      if (!partialOrUpdater) return prev;
      return { ...(prev || {}), ...partialOrUpdater };
    });
  }, []);

  const markUnverified = useCallback(
    (email = "", message = "") => {
      setPendingEmail(String(email || "").trim().toLowerCase());
      clearSession(AUTH_STATES.UNVERIFIED, message, false);
    },
    [clearSession]
  );

  const markSuspended = useCallback(
    (message = "Your account access has been suspended.") => {
      clearSession(AUTH_STATES.SUSPENDED, message, false);
    },
    [clearSession]
  );

  const bootstrapSession = useCallback(async () => {
    setStatus(AUTH_STATES.LOADING);
    try {
      const mePayload = await getCurrentUser();
      if (mePayload && getUserRole(mePayload)) {
        const nextState = applyAuthPayload({ user: mePayload }, { broadcast: false });
        if (nextState === AUTH_STATES.AUTHENTICATED) {
          await refreshPermissions({ broadcast: false });
        }
        return nextState;
      }
      clearSession(AUTH_STATES.EXPIRED, "", false);
      return AUTH_STATES.EXPIRED;
    } catch (error) {
      const outcome = deriveAuthOutcomeFromError(error);
      clearSession(outcome.status, outcome.detail, false);
      return outcome.status;
    }
  }, [applyAuthPayload, clearSession, refreshPermissions]);

  const logout = useCallback(async () => {
    try {
      await logoutSession();
    } catch {
      // Clear local session state even if server call fails.
    }
    clearSession(AUTH_STATES.EXPIRED, "", true);
  }, [clearSession]);

  useEffect(() => {
    const unregisterHandlers = registerSessionTransportHandlers({
      onSessionRefreshed: (payload) => {
        if (payload?.user && getUserRole(payload.user)) {
          applyAuthPayload(payload, { broadcast: false });
        }
      },
      onSessionExpired: () => {
        clearAuth();
        setUser(null);
        setMfaChallenge(null);
        setPermissionSnapshot(EMPTY_PERMISSION_SNAPSHOT);
        setPermissionsLoaded(false);
        setWorkspace(EMPTY_WORKSPACE_STATE);
        setStatus(AUTH_STATES.EXPIRED);
      },
    });

    const timer = setTimeout(() => {
      void bootstrapSession();
    }, 0);

    let channel = null;
    if (typeof BroadcastChannel !== "undefined") {
      channel = new BroadcastChannel(AUTH_CHANNEL_NAME);
      channelRef.current = channel;
      channel.onmessage = (event) => {
        const msg = event?.data;
        if (!msg || typeof msg !== "object") return;
        if (msg.type === "session-cleared") {
          clearSession(msg.nextStatus || AUTH_STATES.EXPIRED, msg.reason || "", false);
        } else if (msg.type === "session-updated") {
          void bootstrapSession();
        } else if (msg.type === "permissions-updated") {
          void refreshPermissions({ broadcast: false });
        }
      };
    }

    return () => {
      clearTimeout(timer);
      unregisterHandlers();
      if (channel) {
        channel.close();
        channelRef.current = null;
      }
    };
  }, [applyAuthPayload, bootstrapSession, clearSession, refreshPermissions]);

  const role = useMemo(() => getUserRole(user), [user]);
  const roles = useMemo(
    () => resolveEffectiveRoles(permissionSnapshot, user),
    [permissionSnapshot, user]
  );
  const isAdmin = useMemo(
    () => Boolean(permissionSnapshot.isAdmin || isAdminRole(role)),
    [permissionSnapshot.isAdmin, role]
  );
  const can = useCallback(
    (permission) => hasPermission(permissionSnapshot, permission),
    [permissionSnapshot]
  );
  const canAny = useCallback(
    (requiredPermissions) => hasAnyPermission(permissionSnapshot, requiredPermissions),
    [permissionSnapshot]
  );
  const canAll = useCallback(
    (requiredPermissions) => hasAllPermissions(permissionSnapshot, requiredPermissions),
    [permissionSnapshot]
  );
  const isAuthenticated = status === AUTH_STATES.AUTHENTICATED && Boolean(user && role);

  const value = useMemo(
    () => ({
      status,
      user,
      role,
      roles,
      isAdmin,
      permissions: permissionSnapshot.permissions,
      policyVersion: permissionSnapshot.policyVersion,
      scopedGrants: permissionSnapshot.scopedGrants,
      permissionSnapshot,
      permissionsLoaded,
      workspace,
      selectWorkspace,
      refreshOrganizations,
      isAuthenticated,
      isLoading: status === AUTH_STATES.UNKNOWN || status === AUTH_STATES.LOADING,
      mfaChallenge,
      pendingEmail,
      statusMessage,
      bootstrapSession,
      refreshPermissions,
      applyAuthPayload,
      updateUser,
      clearSession,
      markUnverified,
      markSuspended,
      logout,
      can,
      canAny,
      canAll,
    }),
    [
      status,
      user,
      role,
      roles,
      isAdmin,
      permissionSnapshot,
      permissionsLoaded,
      workspace,
      selectWorkspace,
      refreshOrganizations,
      isAuthenticated,
      mfaChallenge,
      pendingEmail,
      statusMessage,
      bootstrapSession,
      refreshPermissions,
      applyAuthPayload,
      updateUser,
      clearSession,
      markUnverified,
      markSuspended,
      logout,
      can,
      canAny,
      canAll,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

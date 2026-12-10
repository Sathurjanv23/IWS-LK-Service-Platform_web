import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  clearAuth,
  getCurrentUser,
  logoutSession,
  registerSessionTransportHandlers,
  setInMemoryAccessToken,
} from "../services/api";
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
      setStatusMessage(reason);
      setStatus(nextStatus);

      if (broadcast) {
        postCrossTab({ type: "session-cleared", nextStatus, reason });
      }
    },
    [postCrossTab]
  );

  const applyAuthPayload = useCallback(
    (payload, { broadcast = true } = {}) => {
      if (payload?.mfa_required) {
        setInMemoryAccessToken(null);
        setUser(null);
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
        if (broadcast) {
          postCrossTab({ type: "session-updated" });
        }
        return AUTH_STATES.AUTHENTICATED;
      }

      clearSession(AUTH_STATES.EXPIRED, "", false);
      return AUTH_STATES.EXPIRED;
    },
    [clearSession, postCrossTab]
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
        return applyAuthPayload({ user: mePayload }, { broadcast: false });
      }
      clearSession(AUTH_STATES.EXPIRED, "", false);
      return AUTH_STATES.EXPIRED;
    } catch (error) {
      const outcome = deriveAuthOutcomeFromError(error);
      clearSession(outcome.status, outcome.detail, false);
      return outcome.status;
    }
  }, [applyAuthPayload, clearSession]);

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
  }, [applyAuthPayload, bootstrapSession, clearSession]);

  const role = useMemo(() => getUserRole(user), [user]);
  const isAuthenticated = status === AUTH_STATES.AUTHENTICATED && Boolean(user && role);

  const value = useMemo(
    () => ({
      status,
      user,
      role,
      isAuthenticated,
      isLoading: status === AUTH_STATES.UNKNOWN || status === AUTH_STATES.LOADING,
      mfaChallenge,
      pendingEmail,
      statusMessage,
      bootstrapSession,
      applyAuthPayload,
      updateUser,
      clearSession,
      markUnverified,
      markSuspended,
      logout,
    }),
    [
      status,
      user,
      role,
      isAuthenticated,
      mfaChallenge,
      pendingEmail,
      statusMessage,
      bootstrapSession,
      applyAuthPayload,
      updateUser,
      clearSession,
      markUnverified,
      markSuspended,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

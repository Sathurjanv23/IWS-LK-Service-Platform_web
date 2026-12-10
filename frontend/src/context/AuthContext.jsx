import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { API_BASE_URL } from "../config/env";
import {
  AUTH_STATES,
  deriveAuthOutcomeFromError,
  deriveStatusFromUser,
  getUserRole,
  readCookieValue,
} from "./authStateHelpers";
import { AuthContext } from "./useAuth";

const AUTH_CHANNEL_NAME = "iws-auth-sync";
const CSRF_COOKIE_NAME = "iws_csrf_token";

function readLegacySnapshot() {
  if (typeof localStorage === "undefined") {
    return { token: null, user: null };
  }
  try {
    const token = localStorage.getItem("token");
    const rawUser = localStorage.getItem("user");
    const user = rawUser ? JSON.parse(rawUser) : null;
    return { token, user };
  } catch {
    return { token: null, user: null };
  }
}

export function AuthProvider({ children }) {
  const [status, setStatus] = useState(AUTH_STATES.UNKNOWN);
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [mfaChallenge, setMfaChallenge] = useState(null);
  const [pendingEmail, setPendingEmail] = useState("");
  const [statusMessage, setStatusMessage] = useState("");

  const accessTokenRef = useRef(null);
  const channelRef = useRef(null);

  const postCrossTab = useCallback((message) => {
    if (channelRef.current) {
      try {
        channelRef.current.postMessage(message);
      } catch {
        // Ignore disconnected channel errors.
      }
    }
  }, []);

  const clearSession = useCallback(
    (nextStatus = AUTH_STATES.EXPIRED, reason = "", broadcast = true) => {
      if (typeof localStorage !== "undefined") {
        localStorage.removeItem("token");
        localStorage.removeItem("user");
      }
      accessTokenRef.current = null;
      setAccessToken(null);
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
        accessTokenRef.current = null;
        setAccessToken(null);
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
      const nextToken = payload?.access_token || payload?.token || accessTokenRef.current || null;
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
        accessTokenRef.current = nextToken;
        setAccessToken(nextToken);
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
    const { token: legacyToken, user: legacyUser } = readLegacySnapshot();
    const candidateBearer = accessTokenRef.current || legacyToken;

    const buildAuthHeaders = (tok) => (tok ? { Authorization: `Bearer ${tok}` } : {});

    try {
      let meRes = await fetch(`${API_BASE_URL}/auth/me`, {
        method: "GET",
        credentials: "include",
        headers: buildAuthHeaders(candidateBearer),
      });

      if (meRes.status === 401) {
        const csrfToken = readCookieValue(CSRF_COOKIE_NAME);
        const refreshRes = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers: csrfToken ? { "X-CSRF-Token": csrfToken } : {},
        });
        if (refreshRes.ok) {
          const refreshPayload = await refreshRes.json().catch(() => ({}));
          const rotatedToken = refreshPayload?.access_token || refreshPayload?.token || null;
          if (rotatedToken) {
            accessTokenRef.current = rotatedToken;
            setAccessToken(rotatedToken);
          }
          meRes = await fetch(`${API_BASE_URL}/auth/me`, {
            method: "GET",
            credentials: "include",
            headers: buildAuthHeaders(rotatedToken || accessTokenRef.current),
          });
        }
      }

      if (meRes.ok) {
        const mePayload = await meRes.json().catch(() => ({}));
        if (mePayload && getUserRole(mePayload)) {
          return applyAuthPayload({ user: mePayload, access_token: accessTokenRef.current }, { broadcast: false });
        }
        if (legacyToken && legacyUser && getUserRole(legacyUser)) {
          return applyAuthPayload({ user: legacyUser, access_token: legacyToken }, { broadcast: false });
        }
      }

      if (meRes.status === 403) {
        const errBody = await meRes.json().catch(() => ({}));
        const outcome = deriveAuthOutcomeFromError({ status: 403, detail: errBody?.detail || errBody?.message });
        clearSession(outcome.status, outcome.detail, false);
        return outcome.status;
      }

      clearSession(AUTH_STATES.EXPIRED, "", false);
      return AUTH_STATES.EXPIRED;
    } catch {
      if (legacyToken && legacyUser && getUserRole(legacyUser)) {
        return applyAuthPayload({ user: legacyUser, access_token: legacyToken }, { broadcast: false });
      }
      clearSession(AUTH_STATES.EXPIRED, "", false);
      return AUTH_STATES.EXPIRED;
    }
  }, [applyAuthPayload, clearSession]);

  const logout = useCallback(async () => {
    const csrfToken = readCookieValue(CSRF_COOKIE_NAME);
    const bearer = accessTokenRef.current || readLegacySnapshot().token;
    try {
      await fetch(`${API_BASE_URL}/auth/logout`, {
        method: "POST",
        credentials: "include",
        headers: {
          ...(bearer ? { Authorization: `Bearer ${bearer}` } : {}),
          ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
        },
      });
    } catch {
      // Clear local state regardless of network availability.
    }
    clearSession(AUTH_STATES.EXPIRED, "", true);
  }, [clearSession]);

  useEffect(() => {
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

    const onLegacyChange = () => {
      const { token, user: nextUser } = readLegacySnapshot();
      if (token && nextUser && getUserRole(nextUser)) {
        applyAuthPayload({ user: nextUser, access_token: token }, { broadcast: false });
      } else {
        void bootstrapSession();
      }
    };

    if (typeof window !== "undefined") {
      window.addEventListener("auth-changed", onLegacyChange);
    }

    return () => {
      clearTimeout(timer);
      if (typeof window !== "undefined") {
        window.removeEventListener("auth-changed", onLegacyChange);
      }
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
      accessToken,
      isAuthenticated,
      isLoading: status === AUTH_STATES.UNKNOWN || status === AUTH_STATES.LOADING,
      mfaChallenge,
      pendingEmail,
      statusMessage,
      bootstrapSession,
      applyAuthPayload,
      clearSession,
      markUnverified,
      markSuspended,
      logout,
    }),
    [
      status,
      user,
      role,
      accessToken,
      isAuthenticated,
      mfaChallenge,
      pendingEmail,
      statusMessage,
      bootstrapSession,
      applyAuthPayload,
      clearSession,
      markUnverified,
      markSuspended,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

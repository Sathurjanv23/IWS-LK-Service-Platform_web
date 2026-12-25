export const AUTH_STATES = Object.freeze({
  UNKNOWN: "unknown",
  LOADING: "loading",
  AUTHENTICATED: "authenticated",
  MFA_REQUIRED: "mfa_required",
  UNVERIFIED: "unverified",
  EXPIRED: "expired",
  SUSPENDED: "suspended",
});

export function getUserRole(user) {
  if (!user || !user.role) return null;
  return String(user.role).trim().toUpperCase();
}

export function getDashboardPath(user) {
  const role = getUserRole(user);
  if (
    role === "ADMIN" ||
    role === "SUPER_ADMIN" ||
    role === "SUPPORT_ADMIN" ||
    role === "VERIFICATION_ADMIN"
  ) {
    return "/admin-dashboard";
  }
  if (role === "CLIENT" || role === "BUSINESS") return "/client-dashboard";
  if (role === "WORKER") return "/worker-dashboard";
  return "/tasks";
}

export function deriveStatusFromUser(user) {
  const role = getUserRole(user);
  if (!user || !role) {
    return AUTH_STATES.EXPIRED;
  }

  const lifecycle = String(user.status || "").trim().toLowerCase();
  if (lifecycle === "suspended" || lifecycle === "disabled") {
    return AUTH_STATES.SUSPENDED;
  }

  if (user.email_verified === false) {
    return AUTH_STATES.UNVERIFIED;
  }

  return AUTH_STATES.AUTHENTICATED;
}

export function deriveAuthOutcomeFromError(error) {
  const statusCode = Number(error?.status || 0);
  const message = String(error?.message || error?.detail || "").trim();
  const normalized = message.toLowerCase();

  if (
    normalized.includes("verify your email") ||
    normalized.includes("unverified") ||
    normalized.includes("email is not verified")
  ) {
    return { status: AUTH_STATES.UNVERIFIED, detail: message };
  }

  if (
    statusCode === 403 &&
    (normalized.includes("suspended") ||
      normalized.includes("disabled") ||
      normalized.includes("unavailable"))
  ) {
    return { status: AUTH_STATES.SUSPENDED, detail: message };
  }

  return { status: AUTH_STATES.EXPIRED, detail: message };
}

export function readCookieValue(cookieName, cookieSource) {
  const source =
    typeof cookieSource === "string"
      ? cookieSource
      : typeof document !== "undefined"
      ? document.cookie || ""
      : "";
  if (!source || !cookieName) return null;

  const prefix = `${encodeURIComponent(cookieName)}=`;
  const parts = source.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      try {
        return decodeURIComponent(trimmed.slice(prefix.length));
      } catch {
        return trimmed.slice(prefix.length);
      }
    }
  }
  return null;
}

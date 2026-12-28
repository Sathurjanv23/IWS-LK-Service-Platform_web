import { readCookieValue } from "../context/authStateHelpers.js";

export const CSRF_COOKIE_NAME = "iws_csrf";

let inMemoryAccessToken = null;
let inMemoryOrganizationId = null;
let inflightRefreshPromise = null;
let sessionHandlers = {
  onSessionRefreshed: null,
  onSessionExpired: null,
};

export function setInMemoryAccessToken(token) {
  inMemoryAccessToken = token ? String(token) : null;
}

export function getInMemoryAccessToken() {
  return inMemoryAccessToken;
}

export function clearInMemoryAccessToken() {
  inMemoryAccessToken = null;
}

export function setActiveOrganizationHeader(organizationId) {
  const cleaned = organizationId ? String(organizationId).trim() : "";
  inMemoryOrganizationId = cleaned || null;
}

export function getActiveOrganizationHeader() {
  return inMemoryOrganizationId;
}

export function clearActiveOrganizationHeader() {
  inMemoryOrganizationId = null;
}

export function registerSessionTransportHandlers(handlers = {}) {
  sessionHandlers = {
    onSessionRefreshed: typeof handlers.onSessionRefreshed === "function" ? handlers.onSessionRefreshed : null,
    onSessionExpired: typeof handlers.onSessionExpired === "function" ? handlers.onSessionExpired : null,
  };
  return () => {
    sessionHandlers = { onSessionRefreshed: null, onSessionExpired: null };
  };
}

export function notifySessionExpired(payload = null) {
  clearInMemoryAccessToken();
  clearActiveOrganizationHeader();
  if (sessionHandlers.onSessionExpired) {
    sessionHandlers.onSessionExpired(payload);
  }
}

export class ApiError extends Error {
  constructor(
    message,
    { status = 500, code = "api_error", traceId = null, details = null, retryAfter = null } = {}
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.traceId = traceId;
    this.details = details;
    this.retryAfter = retryAfter;
  }
}

export function normalizeApiErrorPayload(status, payload, fallbackMessage = "Request failed", retryAfter = null) {
  if (!payload || typeof payload !== "object") {
    return new ApiError(fallbackMessage, { status, retryAfter });
  }
  const message = payload.detail || payload.message || payload.title || fallbackMessage;
  return new ApiError(String(message), {
    status,
    code: payload.code || "api_error",
    traceId: payload.trace_id || null,
    details: payload.validation_errors || null,
    retryAfter,
  });
}

export async function fetchWithTimeout(url, options = {}, timeoutMs = 15000) {
  const controller = new AbortController();
  const externalSignal = options.signal;
  const onAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) controller.abort();
    else externalSignal.addEventListener("abort", onAbort, { once: true });
  }
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onAbort);
    }
  }
}

export function isMutatingHttpMethod(method = "GET") {
  const upper = String(method || "GET").trim().toUpperCase();
  return upper === "POST" || upper === "PUT" || upper === "PATCH" || upper === "DELETE";
}

export function shouldAttemptSessionRefresh(url = "") {
  const raw = String(url || "");
  const nonRefreshPaths = [
    "/auth/refresh",
    "/auth/login",
    "/auth/admin/login",
    "/auth/register",
    "/auth/verify-otp",
    "/auth/resend-otp",
    "/auth/send-magic-link",
    "/auth/verify-magic-link",
    "/auth/forgot-password",
    "/auth/reset-password",
    "/auth/oauth/exchange",
    "/auth/mfa/verify",
    "/auth/passkeys/login/",
    "/auth/admin/accept-invite",
    "/auth/logout",
  ];
  return !nonRefreshPaths.some((path) => raw.includes(path));
}

export function buildCredentialedHeaders({
  extraHeaders = {},
  method = "GET",
  isFormData = false,
  language = "en",
  cookieSource,
  organizationId = undefined,
} = {}) {
  const headers = {
    "Accept-Language": language || "en",
    ...(inMemoryAccessToken ? { Authorization: `Bearer ${inMemoryAccessToken}` } : {}),
  };

  const explicitOrg =
    organizationId !== undefined
      ? organizationId
      : Object.prototype.hasOwnProperty.call(extraHeaders, "X-Organization-Id")
      ? extraHeaders["X-Organization-Id"]
      : Object.prototype.hasOwnProperty.call(extraHeaders, "x-organization-id")
      ? extraHeaders["x-organization-id"]
      : inMemoryOrganizationId;

  for (const [key, val] of Object.entries(extraHeaders || {})) {
    if (key.toLowerCase() === "x-organization-id") continue;
    if (val !== undefined && val !== null) {
      headers[key] = val;
    }
  }

  if (explicitOrg !== null && explicitOrg !== undefined && String(explicitOrg).trim() !== "") {
    headers["X-Organization-Id"] = String(explicitOrg).trim();
  }

  if (isMutatingHttpMethod(method) && !headers["X-CSRF-Token"] && !headers["x-csrf-token"]) {
    const csrfToken =
      readCookieValue(CSRF_COOKIE_NAME, cookieSource) ||
      readCookieValue("iws_csrf_token", cookieSource);
    if (csrfToken) {
      headers["X-CSRF-Token"] = csrfToken;
    }
  }

  if (!isFormData && !headers["Content-Type"] && !headers["content-type"]) {
    headers["Content-Type"] = "application/json";
  }

  return headers;
}

export async function refreshAccessSession({
  apiBaseUrl,
  fetchImpl = fetchWithTimeout,
  cookieSource,
  language = "en",
  timeoutMs = 15000,
} = {}) {
  if (inflightRefreshPromise) {
    return inflightRefreshPromise;
  }

  inflightRefreshPromise = (async () => {
    try {
      const headers = buildCredentialedHeaders({
        method: "POST",
        language,
        cookieSource,
      });
      const res = await fetchImpl(
        `${apiBaseUrl}/auth/refresh`,
        {
          method: "POST",
          credentials: "include",
          headers,
        },
        timeoutMs
      );
      if (!res || !res.ok) {
        notifySessionExpired(null);
        return false;
      }
      const payload = await res.json().catch(() => ({}));
      const nextToken = payload?.access_token || payload?.token || null;
      if (nextToken) {
        setInMemoryAccessToken(nextToken);
      }
      if (sessionHandlers.onSessionRefreshed) {
        sessionHandlers.onSessionRefreshed(payload);
      }
      return true;
    } catch {
      notifySessionExpired(null);
      return false;
    } finally {
      inflightRefreshPromise = null;
    }
  })();

  return inflightRefreshPromise;
}

export async function executeCredentialedFetch({
  url,
  apiBaseUrl,
  options = {},
  language = "en",
  fetchImpl = fetchWithTimeout,
  timeoutMs = 15000,
  cookieSource,
} = {}) {
  const method = String(options.method || "GET").toUpperCase();
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;

  const attempt = () => {
    const headers = buildCredentialedHeaders({
      extraHeaders: options.headers || {},
      method,
      isFormData,
      language,
      cookieSource,
    });
    return fetchImpl(
      url,
      {
        method,
        ...options,
        credentials: "include",
        headers,
      },
      timeoutMs
    );
  };

  let response = await attempt();
  if (response.status === 401 && shouldAttemptSessionRefresh(url)) {
    const refreshed = await refreshAccessSession({
      apiBaseUrl,
      fetchImpl,
      cookieSource,
      language,
      timeoutMs,
    });
    if (refreshed) {
      response = await attempt();
    }
  }
  return response;
}

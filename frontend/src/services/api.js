import { API_BASE_URL } from "../config/env";
import {
  ACTIVE_ORG_STORAGE_KEY,
  buildOrgQueryString,
} from "../utils/organizationHelpers";
import {
  ApiError,
  buildCredentialedHeaders,
  clearActiveOrganizationHeader,
  clearInMemoryAccessToken,
  executeCredentialedFetch,
  notifySessionExpired,
  normalizeApiErrorPayload,
  refreshAccessSession,
  setActiveOrganizationHeader,
  shouldAttemptSessionRefresh,
} from "./httpClient";
export {
  ApiError,
  fetchWithTimeout,
  normalizeApiErrorPayload,
  registerSessionTransportHandlers,
  setInMemoryAccessToken,
  getInMemoryAccessToken,
  clearInMemoryAccessToken,
  setActiveOrganizationHeader,
  getActiveOrganizationHeader,
  clearActiveOrganizationHeader,
} from "./httpClient";

const API_BASE = API_BASE_URL;

// ---------------- LANGUAGE ----------------
export function getStoredLanguage() {
  return typeof localStorage !== "undefined" ? localStorage.getItem("lang") || "en" : "en";
}

// ---------------- AUTH HELPERS ----------------
export function clearAuth() {
  clearInMemoryAccessToken();
  clearActiveOrganizationHeader();
  if (typeof localStorage !== "undefined") {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    localStorage.removeItem(ACTIVE_ORG_STORAGE_KEY);
  }
}

export async function logoutUser() {
  try {
    await executeCredentialedFetch({
      url: `${API_BASE}/auth/logout`,
      apiBaseUrl: API_BASE,
      options: { method: "POST" },
      language: getStoredLanguage(),
    });
  } catch {
    // Clear client session state even if network request fails.
  }
  clearAuth();
  notifySessionExpired();
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
}

// ---------------- HEADERS ----------------
function getHeaders(extraHeaders = {}, isFormData = false, method = "GET") {
  return buildCredentialedHeaders({
    extraHeaders,
    method,
    isFormData,
    language: getStoredLanguage(),
  });
}

// ---------------- RESPONSE PARSER ----------------
async function parseResponseBody(response) {
  const contentType = response.headers.get("content-type") || "";

  try {
    if (contentType.includes("application/json")) {
      return await response.json();
    }

    const text = await response.text();
    return text ? { message: text } : {};
  } catch {
    return {};
  }
}

// ---------------- ERROR MESSAGE HELPER ----------------
function getErrorMessage(data, fallbackMessage) {
  if (!data) return fallbackMessage;
  if (typeof data === "string") return data;

  if (typeof data.detail === "string") return data.detail;
  if (typeof data.message === "string") return data.message;
  if (typeof data.error === "string") return data.error;

  if (Array.isArray(data.detail)) {
    return data.detail
      .map((item) => {
        if (typeof item?.msg === "string") return item.msg;
        if (typeof item === "string") return item;

        try {
          return JSON.stringify(item);
        } catch {
          return fallbackMessage;
        }
      })
      .join("\n");
  }

  try {
    return JSON.stringify(data);
  } catch {
    return fallbackMessage;
  }
}

// ---------------- RESPONSE HANDLER ----------------
async function handleResponse(response, fallbackMessage = "Request failed", isAuthEndpoint = false) {
  const data = await parseResponseBody(response);
  const rawRetryAfter = response.headers?.get?.("retry-after");
  const retryAfter = rawRetryAfter ? Number(rawRetryAfter) || null : null;

  if (response.status === 401 && !isAuthEndpoint) {
    clearAuth();
    notifySessionExpired(data);
    throw new ApiError("Session expired. Please login again.", {
      status: 401,
      code: data?.code || "session_expired",
      traceId: data?.trace_id || null,
    });
  }

  if (!response.ok) {
    console.error("Backend error:", data);
    const formattedMessage = getErrorMessage(data, fallbackMessage);
    const err = normalizeApiErrorPayload(response.status, data, formattedMessage, retryAfter);
    err.message = formattedMessage;
    throw err;
  }

  return data;
}

// ---------------- GENERIC REQUEST ----------------
async function request(url, options = {}, fallbackMessage = "Request failed") {
  const isAuthRoute = !shouldAttemptSessionRefresh(url);

  try {
    const res = await executeCredentialedFetch({
      url,
      apiBaseUrl: API_BASE,
      options,
      language: getStoredLanguage(),
    });
    return await handleResponse(res, fallbackMessage, isAuthRoute);
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        `Cannot reach the backend at ${API_BASE}. Make sure FastAPI is running.`,
        { cause: error }
      );
    }
    throw error;
  }
}

//////////////////////////// AUTH //////////////////////////////////////////////

export const registerUser = (data) =>
  request(
    `${API_BASE}/auth/register`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Register failed"
  );

export const loginUser = (data) =>
  request(
    `${API_BASE}/auth/login`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Login failed"
  );

export const getCurrentUser = () =>
  request(`${API_BASE}/auth/me`, {}, "Fetch user failed");

export const verifyOtp = (email, otp) =>
  request(
    `${API_BASE}/auth/verify-otp`,
    {
      method: "POST",
      body: JSON.stringify({ email, otp }),
    },
    "OTP verification failed"
  );

export const resendOtp = (email) =>
  request(
    `${API_BASE}/auth/resend-otp`,
    {
      method: "POST",
      body: JSON.stringify({ email }),
    },
    "Resend OTP failed"
  );

export const sendMagicLink = (email) =>
  request(
    `${API_BASE}/auth/send-magic-link`,
    {
      method: "POST",
      body: JSON.stringify({ email }),
    },
    "Magic link failed"
  );

export const verifyMagicLink = (token) =>
  request(
    `${API_BASE}/auth/verify-magic-link`,
    {
      method: "POST",
      body: JSON.stringify({ token }),
    },
    "Magic login failed"
  );

export const getGoogleAuthUrl = () =>
  request(`${API_BASE}/auth/google/url`, {}, "Fetch Google OAuth URL failed");

export const sendResetLink = (email) =>
  request(
    `${API_BASE}/auth/forgot-password`,
    {
      method: "POST",
      body: JSON.stringify({ email }),
    },
    "Failed to send reset link"
  );

export const resetPassword = (token, password, confirmPassword) =>
  request(
    `${API_BASE}/auth/reset-password`,
    {
      method: "POST",
      body: JSON.stringify({
        token,
        password,
        ...(confirmPassword !== undefined ? { confirm_password: confirmPassword } : {}),
      }),
    },
    "Password reset failed"
  );

//////////////////////////// CLIENT ////////////////////////////////////////////

export const getClientDashboard = () =>
  request(`${API_BASE}/client/dashboard`, {}, "Fetch client dashboard failed");

export const getClientTasks = () =>
  request(`${API_BASE}/client/tasks`, {}, "Fetch client tasks failed");

export const getMyTasks = () =>
  request(`${API_BASE}/tasks/my-tasks`, {}, "Fetch my tasks failed");

export const createTask = (data) =>
  request(
    `${API_BASE}/client/tasks`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Task creation failed"
  );

export const getApplicationsForTask = (taskId) =>
  request(
    `${API_BASE}/client/tasks/${taskId}/applications`,
    {},
    "Fetch task applications failed"
  );

export const acceptApplication = (applicationId) =>
  request(
    `${API_BASE}/client/applications/${applicationId}/accept`,
    {
      method: "PUT",
    },
    "Accept application failed"
  );

export const rejectApplication = (applicationId) =>
  request(
    `${API_BASE}/client/applications/${applicationId}/reject`,
    {
      method: "PUT",
    },
    "Reject application failed"
  );

export const getTopWorkers = () =>
  request(`${API_BASE}/client/top-workers`, {}, "Fetch top workers failed");

//////////////////////////// WORKER ////////////////////////////////////////////

export const getWorkerDashboard = () =>
  request(`${API_BASE}/worker/dashboard`, {}, "Fetch worker dashboard failed");

export const getAvailableTasks = (params = {}) => {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== "") {
      query.append(key, val);
    }
  });
  const queryString = query.toString();
  return request(
    `${API_BASE}/tasks/available${queryString ? `?${queryString}` : ""}`,
    {},
    "Fetch available tasks failed"
  );
};

export const getTasks = (params = {}) => getAvailableTasks(params);

export const applyForTask = (taskId, proposalData = {}) =>
  request(
    `${API_BASE}/worker/tasks/${taskId}/apply`,
    {
      method: "POST",
      body: JSON.stringify(proposalData),
    },
    "Apply for task failed"
  );

export const getWorkerApplications = () =>
  request(
    `${API_BASE}/worker/applications`,
    {},
    "Fetch worker applications failed"
  );

export const getMyApplications = () =>
  request(
    `${API_BASE}/tasks/my-applications`,
    {},
    "Fetch my applications failed"
  );

export const getWorkerProfile = () =>
  request(`${API_BASE}/worker/profile`, {}, "Fetch worker profile failed");

export const updateWorkerProfile = (data) =>
  request(
    `${API_BASE}/worker/profile`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "Update worker profile failed"
  );

export const addWorkerSkill = (data) =>
  request(
    `${API_BASE}/worker/skills`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Add skill failed"
  );

export const deleteWorkerSkill = (skillName) =>
  request(
    `${API_BASE}/worker/skills/${encodeURIComponent(skillName)}`,
    {
      method: "DELETE",
    },
    "Delete skill failed"
  );

export const addWorkerPortfolio = (data) =>
  request(
    `${API_BASE}/worker/portfolio`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Add portfolio failed"
  );

export const deleteWorkerPortfolio = (itemId) =>
  request(
    `${API_BASE}/worker/portfolio/${itemId}`,
    {
      method: "DELETE",
    },
    "Delete portfolio item failed"
  );

export const addWorkerCertificate = (data) =>
  request(
    `${API_BASE}/worker/certificates`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Submit certificate failed"
  );

export const updateWorkerAvailability = (data) =>
  request(
    `${API_BASE}/worker/availability`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "Update availability failed"
  );

export const getWorkerJobs = (status = null) => {
  const url = status && status !== "ALL"
    ? `${API_BASE}/worker/jobs?status=${encodeURIComponent(status)}`
    : `${API_BASE}/worker/jobs`;
  return request(url, {}, "Fetch worker jobs failed");
};

export const getAssignedJobs = () =>
  request(`${API_BASE}/worker/assigned-jobs`, {}, "Fetch assigned jobs failed");

export const markJobComplete = (taskId) =>
  request(
    `${API_BASE}/worker/jobs/${taskId}/request-completion`,
    {
      method: "POST",
    },
    "Mark job complete failed"
  );

export const addJobProgress = (taskId, data) =>
  request(
    `${API_BASE}/worker/jobs/${taskId}/progress`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Add progress failed"
  );

export const requestJobCompletion = (taskId, data = {}) =>
  request(
    `${API_BASE}/worker/jobs/${taskId}/request-completion`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Request completion failed"
  );

export const fileJobDispute = (taskId, data) =>
  request(
    `${API_BASE}/worker/jobs/${taskId}/dispute`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "File dispute failed"
  );

export const changePassword = (data) =>
  request(
    `${API_BASE}/user/change-password`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "Change password failed"
  );

//////////////////////////// ADMIN /////////////////////////////////////////////

export const adminLogin = (data) =>
  request(
    `${API_BASE}/auth/admin/login`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Admin login failed"
  );

export const getAdminsList = () =>
  request(`${API_BASE}/admin/admins`, {}, "Fetch administrators failed");

export const inviteAdmin = (data) =>
  request(
    `${API_BASE}/admin/invite`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Invite administrator failed"
  );

export const acceptAdminInvite = (data) =>
  request(
    `${API_BASE}/auth/admin/accept-invite`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Accept admin invite failed"
  );

export const updateAdminRole = (adminId, data) =>
  request(
    `${API_BASE}/admin/admins/${adminId}/role`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "Update admin role failed"
  );

export const updateAdminStatus = (adminId, data) =>
  request(
    `${API_BASE}/admin/admins/${adminId}/status`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "Update admin status failed"
  );

export const getAdminDashboard = () =>
  request(`${API_BASE}/admin/dashboard`, {}, "Fetch admin dashboard failed");

export const getAllUsers = () =>
  request(`${API_BASE}/admin/users`, {}, "Fetch users failed");

export const getAllTasks = () =>
  request(`${API_BASE}/admin/tasks`, {}, "Fetch all tasks failed");

export const getAllApplications = () =>
  request(
    `${API_BASE}/admin/applications`,
    {},
    "Fetch all applications failed"
  );

export const getAuditLog = () =>
  request(`${API_BASE}/admin/audit-log`, {}, "Fetch audit log failed");

//////////////////////////// PROFILE ///////////////////////////////////////////

export const getProfile = () =>
  request(`${API_BASE}/auth/me`, {}, "Fetch profile failed");

export const updateProfile = (data) =>
  request(
    `${API_BASE}/user/profile`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    "Update profile failed"
  );

export const uploadProfilePhoto = (file) => {
  const formData = new FormData();
  formData.append("file", file);
  return request(
    `${API_BASE}/user/profile-photo`,
    {
      method: "POST",
      body: formData,
    },
    "Upload profile photo failed"
  );
};

export const removeProfilePhoto = () =>
  request(
    `${API_BASE}/user/profile-photo`,
    {
      method: "DELETE",
    },
    "Remove profile photo failed"
  );

//////////////////////////// AI CHAT ///////////////////////////////////////////

export const getChatResponse = (message) =>
  request(
    `${API_BASE}/chat/`,
    {
      method: "POST",
      body: JSON.stringify({ message }),
    },
    "Chat failed"
  );

export const sendChatMessage = (message) => getChatResponse(message);

//////////////////////////// USER TO USER CHAT /////////////////////////////////

export const sendMessage = (data) =>
  request(
    `${API_BASE}/chat/send`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Send message failed"
  );

export const getMessages = (taskId) =>
  request(`${API_BASE}/chat/${taskId}`, {}, "Fetch messages failed");

//////////////////////////// NOTIFICATIONS /////////////////////////////////////

export const getNotifications = () =>
  request(`${API_BASE}/notifications`, {}, "Fetch notifications failed");

export const markNotificationRead = (id) =>
  request(
    `${API_BASE}/notifications/${id}/read`,
    {
      method: "PUT",
    },
    "Mark notification as read failed"
  );

//////////////////////////// AI & ML INTELLIGENCE //////////////////////////////

export const aiUnderstandTask = (text, language = null) =>
  request(
    `${API_BASE}/ai/task-understanding`,
    {
      method: "POST",
      body: JSON.stringify({ text, language }),
    },
    "AI task understanding failed"
  );

export const aiPredictPrice = (data) =>
  request(
    `${API_BASE}/ai/price-estimate`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "AI price estimation failed"
  );

export const aiGetWorkerRecommendations = (data) =>
  request(
    `${API_BASE}/ai/worker-recommendations`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "AI worker recommendation failed"
  );

export const aiGetTrustScore = (userId) =>
  request(
    `${API_BASE}/ai/trust-score/${userId}`,
    {},
    "Fetch AI trust score failed"
  );

export const aiGetDemandForecast = (district = "Colombo", category = null) => {
  const url = category
    ? `${API_BASE}/ai/demand-forecast?district=${encodeURIComponent(district)}&category=${encodeURIComponent(category)}`
    : `${API_BASE}/ai/demand-forecast?district=${encodeURIComponent(district)}`;
  return request(url, {}, "Fetch demand forecast failed");
};

export const aiGetSkillRecommendations = () =>
  request(
    `${API_BASE}/ai/skill-recommendations`,
    {},
    "Fetch skill recommendations failed"
  );

export const aiAnalyzeSentiment = (reviewText) =>
  request(
    `${API_BASE}/ai/sentiment-analysis`,
    {
      method: "POST",
      body: JSON.stringify({ review_text: reviewText }),
    },
    "Sentiment analysis failed"
  );

export const aiEmergencyMatch = (data) =>
  request(
    `${API_BASE}/ai/emergency-match`,
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    "Emergency match failed"
  );

//////////////////////////// JOB OTP & INVOICES ////////////////////////////////

export const generateJobOtp = (taskId, otpType = "START") =>
  request(
    `${API_BASE}/tasks/${taskId}/otp/generate?otp_type=${otpType}`,
    {
      method: "POST",
    },
    "Generate job OTP failed"
  );

export const verifyJobOtp = (taskId, otp, otpType = "START") =>
  request(
    `${API_BASE}/tasks/${taskId}/otp/verify`,
    {
      method: "POST",
      body: JSON.stringify({ otp, otp_type: otpType }),
    },
    "Verify job OTP failed"
  );

export const getTaskInvoice = (taskId) =>
  request(
    `${API_BASE}/tasks/${taskId}/invoice`,
    {},
    "Fetch invoice failed"
  );

//////////////////////////// ENTERPRISE SESSION, MFA & PASSKEYS ////////////////

export const refreshAuthSession = () =>
  refreshAccessSession({
    apiBaseUrl: API_BASE,
    language: getStoredLanguage(),
  });

export const logoutSession = () =>
  request(`${API_BASE}/auth/logout`, { method: "POST" }, "Logout failed");

export const logoutAllSessions = (keepCurrent = false) =>
  request(
    `${API_BASE}/auth/logout-all?keep_current=${keepCurrent ? "true" : "false"}`,
    { method: "POST" },
    "Sign out all devices failed"
  );

export const exchangeOAuthCode = (code) =>
  request(
    `${API_BASE}/auth/oauth/exchange`,
    { method: "POST", body: JSON.stringify({ code }) },
    "Google sign-in exchange failed"
  );

export const verifyMfaChallenge = (data) =>
  request(
    `${API_BASE}/auth/mfa/verify`,
    { method: "POST", body: JSON.stringify(data) },
    "MFA verification failed"
  );

export const getMfaStatus = () =>
  request(`${API_BASE}/auth/mfa/status`, {}, "Fetch MFA status failed");

export const setupTotpMfa = () =>
  request(`${API_BASE}/auth/mfa/totp/setup`, { method: "POST" }, "TOTP setup failed");

export const enableTotpMfa = (code) =>
  request(
    `${API_BASE}/auth/mfa/totp/enable`,
    { method: "POST", body: JSON.stringify({ code }) },
    "Enable MFA failed"
  );

export const disableMfa = (data) =>
  request(
    `${API_BASE}/auth/mfa/disable`,
    { method: "POST", body: JSON.stringify(data) },
    "Disable MFA failed"
  );

export const regenerateRecoveryCodes = (data) =>
  request(
    `${API_BASE}/auth/mfa/recovery-codes/regenerate`,
    { method: "POST", body: JSON.stringify(data) },
    "Regenerate recovery codes failed"
  );

export const listPasskeys = () =>
  request(`${API_BASE}/auth/passkeys`, {}, "Fetch passkeys failed");

export const beginPasskeyRegistration = (deviceName = "Passkey") =>
  request(
    `${API_BASE}/auth/passkeys/register/options`,
    { method: "POST", body: JSON.stringify({ device_name: deviceName }) },
    "Start passkey registration failed"
  );

export const completePasskeyRegistration = (data) =>
  request(
    `${API_BASE}/auth/passkeys/register/verify`,
    { method: "POST", body: JSON.stringify(data) },
    "Verify passkey registration failed"
  );

export const renamePasskey = (credentialId, deviceName) =>
  request(
    `${API_BASE}/auth/passkeys/${encodeURIComponent(credentialId)}`,
    { method: "PATCH", body: JSON.stringify({ device_name: deviceName }) },
    "Rename passkey failed"
  );

export const deletePasskey = (credentialId) =>
  request(
    `${API_BASE}/auth/passkeys/${encodeURIComponent(credentialId)}`,
    { method: "DELETE" },
    "Remove passkey failed"
  );

export const beginPasskeyLogin = (data = {}) =>
  request(
    `${API_BASE}/auth/passkeys/login/options`,
    { method: "POST", body: JSON.stringify(data) },
    "Start passkey sign-in failed"
  );

export const completePasskeyLogin = (data) =>
  request(
    `${API_BASE}/auth/passkeys/login/verify`,
    { method: "POST", body: JSON.stringify(data) },
    "Verify passkey sign-in failed"
  );

export const listActiveSessions = () =>
  request(`${API_BASE}/auth/sessions`, {}, "Fetch active sessions failed");

export const revokeSession = (sessionId) =>
  request(
    `${API_BASE}/auth/sessions/${encodeURIComponent(sessionId)}`,
    { method: "DELETE" },
    "Revoke session failed"
  );

export const getSecurityActivity = (limit = 20) =>
  request(`${API_BASE}/auth/security-activity?limit=${Number(limit) || 20}`, {}, "Fetch security activity failed");

export const listOAuthLinks = () =>
  request(`${API_BASE}/auth/oauth/links`, {}, "Fetch linked accounts failed");

export const beginOAuthLink = () =>
  request(`${API_BASE}/auth/oauth/google/link-url`, { method: "POST" }, "Start Google account link failed");

export const unlinkOAuthProvider = (provider = "google") =>
  request(
    `${API_BASE}/auth/oauth/links/${encodeURIComponent(provider)}`,
    { method: "DELETE" },
    "Unlink Google account failed"
  );

export const updateAccountPassword = (data) =>
  request(
    `${API_BASE}/auth/change-password`,
    { method: "POST", body: JSON.stringify(data) },
    "Change password failed"
  );

export const getMyPermissions = () =>
  request(`${API_BASE}/auth/me/permissions`, {}, "Fetch permissions failed");

function buildAuthzQueryString(params = {}) {
  const search = new URLSearchParams();
  for (const [key, val] of Object.entries(params)) {
    if (val !== undefined && val !== null && String(val).trim() !== "") {
      search.set(key, String(val));
    }
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

export const getAuthzCatalog = () =>
  request(`${API_BASE}/admin/authz/catalog`, {}, "Fetch authorization catalog failed");

export const listAuthzGrants = (params = {}) =>
  request(
    `${API_BASE}/admin/authz/grants${buildAuthzQueryString(params)}`,
    {},
    "Fetch authorization grants failed"
  );

export const getUserAuthzSummary = (targetUserId) =>
  request(
    `${API_BASE}/admin/authz/users/${encodeURIComponent(targetUserId)}`,
    {},
    "Fetch user authorization summary failed"
  );

export const createAuthzGrant = (payload) =>
  request(
    `${API_BASE}/admin/authz/grants`,
    { method: "POST", body: JSON.stringify(payload) },
    "Create authorization grant failed"
  );

export const revokeAuthzGrant = (grantId, reason = "Administrative revocation") =>
  request(
    `${API_BASE}/admin/authz/grants/${encodeURIComponent(grantId)}${buildAuthzQueryString({ reason })}`,
    { method: "DELETE" },
    "Revoke authorization grant failed"
  );

export const listAuthzAuditEvents = (params = {}) =>
  request(
    `${API_BASE}/admin/authz/audit${buildAuthzQueryString(params)}`,
    {},
    "Fetch authorization audit feed failed"
  );

export async function fetchAuthenticatedAssetUrl(assetUrl) {
  if (!assetUrl) return null;
  if (!assetUrl.includes("/uploads/profile-photos/") && !assetUrl.includes("/uploads/private/")) {
    return assetUrl;
  }
  const response = await executeCredentialedFetch({
    url: assetUrl,
    apiBaseUrl: API_BASE,
    options: { headers: getHeaders({}, true) },
    language: getStoredLanguage(),
  });
  if (!response.ok) {
    throw new Error("Failed to load protected file");
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}

//////////////////////////// MULTI-TENANT ORGANIZATIONS ////////////////////////

export const listMyOrganizations = (params = {}) =>
  request(
    `${API_BASE}/organizations${buildOrgQueryString(params)}`,
    { headers: { "X-Organization-Id": null } },
    "Fetch organizations failed"
  );

export const createOrganization = (payload) =>
  request(
    `${API_BASE}/organizations`,
    {
      method: "POST",
      headers: { "X-Organization-Id": null },
      body: JSON.stringify(payload),
    },
    "Create organization failed"
  );

export async function switchWorkspace(organizationId = null) {
  const result = await request(
    `${API_BASE}/organizations/switch`,
    {
      method: "POST",
      headers: { "X-Organization-Id": null },
      body: JSON.stringify({ organization_id: organizationId || null }),
    },
    "Workspace switch failed"
  );
  if (result?.mode === "organization" && result?.organization_id) {
    setActiveOrganizationHeader(result.organization_id);
  } else {
    clearActiveOrganizationHeader();
  }
  return result;
}

export const getOrganizationWorkspace = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}`,
    { headers: { "X-Organization-Id": orgId } },
    "Fetch organization workspace failed"
  );

export const updateOrganizationProfile = (orgId, payload) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}`,
    {
      method: "PATCH",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify(payload),
    },
    "Update organization failed"
  );

export const getOrganizationSettings = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/settings`,
    { headers: { "X-Organization-Id": orgId } },
    "Fetch organization settings failed"
  );

export const updateOrganizationSettings = (orgId, payload) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/settings`,
    {
      method: "PUT",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify(payload),
    },
    "Update organization settings failed"
  );

export const getOrganizationEntitlements = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/entitlements`,
    { headers: { "X-Organization-Id": orgId } },
    "Fetch organization entitlements failed"
  );

export const exportOrganizationSummary = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/export-summary`,
    { method: "POST", headers: { "X-Organization-Id": orgId } },
    "Export organization summary failed"
  );

export const listOrganizationAuditLogs = (orgId, params = {}) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/audit-logs${buildOrgQueryString(params)}`,
    { headers: { "X-Organization-Id": orgId } },
    "Fetch organization audit logs failed"
  );

export const suspendOrganization = (orgId, reason) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/suspend`,
    {
      method: "POST",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify({ reason }),
    },
    "Suspend organization failed"
  );

export const reactivateOrganization = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/reactivate`,
    { method: "POST", headers: { "X-Organization-Id": orgId } },
    "Reactivate organization failed"
  );

export const archiveOrganization = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/archive`,
    { method: "POST", headers: { "X-Organization-Id": orgId } },
    "Archive organization failed"
  );

export const requestOrganizationDeletion = (orgId, retentionDays = null) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/deletion-request`,
    {
      method: "POST",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify(retentionDays ? { retention_days: Number(retentionDays) } : {}),
    },
    "Request organization deletion failed"
  );

export const listOrganizationMembers = (orgId, params = {}) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/members${buildOrgQueryString(params)}`,
    { headers: { "X-Organization-Id": orgId } },
    "Fetch organization members failed"
  );

export const updateOrganizationMemberRole = (orgId, memberId, role) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/members/${encodeURIComponent(memberId)}/role`,
    {
      method: "PATCH",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify({ role }),
    },
    "Update member role failed"
  );

export const transferOrganizationOwnership = (orgId, target) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/transfer-ownership`,
    {
      method: "POST",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify(target),
    },
    "Transfer organization ownership failed"
  );

export const removeOrganizationMember = (orgId, memberId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/members/${encodeURIComponent(memberId)}`,
    { method: "DELETE", headers: { "X-Organization-Id": orgId } },
    "Remove organization member failed"
  );

export const leaveOrganization = (orgId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/leave`,
    { method: "POST", headers: { "X-Organization-Id": orgId } },
    "Leave organization failed"
  );

export const issueOrganizationInvitation = (orgId, payload) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/invitations`,
    {
      method: "POST",
      headers: { "X-Organization-Id": orgId },
      body: JSON.stringify(payload),
    },
    "Send organization invitation failed"
  );

export const listOrganizationInvitations = (orgId, params = {}) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/invitations${buildOrgQueryString(params)}`,
    { headers: { "X-Organization-Id": orgId } },
    "Fetch organization invitations failed"
  );

export const resendOrganizationInvitation = (orgId, inviteId, payload = null) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/invitations/${encodeURIComponent(inviteId)}/resend`,
    {
      method: "POST",
      headers: { "X-Organization-Id": orgId },
      body: payload ? JSON.stringify(payload) : undefined,
    },
    "Resend organization invitation failed"
  );

export const revokeOrganizationInvitation = (orgId, inviteId) =>
  request(
    `${API_BASE}/organizations/${encodeURIComponent(orgId)}/invitations/${encodeURIComponent(inviteId)}/revoke`,
    { method: "POST", headers: { "X-Organization-Id": orgId } },
    "Revoke organization invitation failed"
  );

export const listMyOrganizationInvitations = (params = {}) =>
  request(
    `${API_BASE}/organizations/invitations/mine${buildOrgQueryString(params)}`,
    { headers: { "X-Organization-Id": null } },
    "Fetch my pending invitations failed"
  );

export const acceptOrganizationInvitation = (token) =>
  request(
    `${API_BASE}/organizations/invitations/accept`,
    {
      method: "POST",
      headers: { "X-Organization-Id": null },
      body: JSON.stringify({ token }),
    },
    "Accept organization invitation failed"
  );

export const rejectOrganizationInvitation = (payload) =>
  request(
    `${API_BASE}/organizations/invitations/reject`,
    {
      method: "POST",
      headers: { "X-Organization-Id": null },
      body: JSON.stringify(payload),
    },
    "Reject organization invitation failed"
  );

export const listAdminOrganizations = (params = {}) =>
  request(
    `${API_BASE}/admin/organizations${buildOrgQueryString(params)}`,
    { headers: { "X-Organization-Id": null } },
    "Fetch platform organizations failed"
  );

export const inspectAdminOrganization = (orgId, supportReason) =>
  request(
    `${API_BASE}/admin/organizations/${encodeURIComponent(orgId)}`,
    {
      headers: {
        "X-Organization-Id": null,
        "X-Support-Reason": String(supportReason || "").trim(),
      },
    },
    "Inspect organization failed"
  );

export const adminSuspendOrganization = (orgId, reason) =>
  request(
    `${API_BASE}/admin/organizations/${encodeURIComponent(orgId)}/suspend`,
    {
      method: "POST",
      headers: { "X-Organization-Id": null },
      body: JSON.stringify({ reason }),
    },
    "Suspend organization failed"
  );

export const adminReactivateOrganization = (orgId) =>
  request(
    `${API_BASE}/admin/organizations/${encodeURIComponent(orgId)}/reactivate`,
    { method: "POST", headers: { "X-Organization-Id": null } },
    "Reactivate organization failed"
  );

export const listPrivateFiles = (params = {}) =>
  request(`${API_BASE}/uploads/private${buildOrgQueryString(params)}`, {}, "Fetch private files failed");

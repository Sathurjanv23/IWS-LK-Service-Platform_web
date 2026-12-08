const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim();

if (!configuredApiBase) {
  throw new Error(
    "VITE_API_BASE_URL is not configured. Add it to frontend/.env and restart Vite."
  );
}

const API_BASE = configuredApiBase.replace(/\/+$/, "");

// ---------------- LANGUAGE ----------------
export function getStoredLanguage() {
  return localStorage.getItem("lang") || "en";
}

// ---------------- TOKEN ----------------
function getToken() {
  return localStorage.getItem("token");
}

// ---------------- AUTH HELPERS ----------------
export function clearAuth() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
}

export function logoutUser() {
  clearAuth();
  window.location.href = "/login";
}

// ---------------- HEADERS ----------------
function getHeaders(extraHeaders = {}, isFormData = false) {
  const token = getToken();

  const headers = {
    "Accept-Language": getStoredLanguage(),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extraHeaders,
  };

  if (!isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  return headers;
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

  // For 401 on regular authenticated routes, session has expired
  if (response.status === 401 && !isAuthEndpoint) {
    clearAuth();
    window.location.href = "/login";
    throw new Error("Session expired. Please login again.");
  }

  if (!response.ok) {
    console.error("Backend error:", data);
    throw new Error(getErrorMessage(data, fallbackMessage));
  }

  return data;
}

// ---------------- GENERIC REQUEST ----------------
async function request(url, options = {}, fallbackMessage = "Request failed") {
  const token = getToken();

  const isAuthRoute =
    url.includes("/auth/login") ||
    url.includes("/auth/register") ||
    url.includes("/auth/send-magic-link") ||
    url.includes("/auth/verify-magic-link") ||
    url.includes("/auth/forgot-password") ||
    url.includes("/auth/reset-password") ||
    url.includes("/auth/verify-otp") ||
    url.includes("/auth/resend-otp");

  if (!token && !isAuthRoute) {
    throw new Error("Not authenticated. Please login first.");
  }

  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;

  const config = {
    method: "GET",
    ...options,
    headers: getHeaders(options.headers || {}, isFormData),
  };

  try {
    const res = await fetch(url, config);
    return handleResponse(res, fallbackMessage, isAuthRoute);
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(
        `Cannot reach the backend at ${API_BASE}. Make sure FastAPI is running.`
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

export const resetPassword = (token, password) =>
  request(
    `${API_BASE}/auth/reset-password`,
    {
      method: "POST",
      body: JSON.stringify({ token, password }),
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

export async function fetchAuthenticatedAssetUrl(assetUrl) {
  if (!assetUrl) return null;
  if (!assetUrl.includes("/uploads/profile-photos/") && !assetUrl.includes("/uploads/private/")) {
    return assetUrl;
  }
  const response = await fetch(assetUrl, {
    headers: getHeaders({}, true),
  });
  if (!response.ok) {
    throw new Error("Failed to load protected file");
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}

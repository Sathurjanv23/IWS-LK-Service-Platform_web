const API_BASE = "http://127.0.0.1:8000";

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
function getHeaders(extraHeaders = {}) {
  const token = getToken();

  return {
    "Content-Type": "application/json",
    "Accept-Language": getStoredLanguage(),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extraHeaders,
  };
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
async function handleResponse(response, fallbackMessage = "Request failed") {
  const data = await parseResponseBody(response);

  if (response.status === 401) {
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

  const config = {
    method: "GET",
    ...options,
    headers: getHeaders(options.headers || {}),
  };

  const res = await fetch(url, config);
  return handleResponse(res, fallbackMessage);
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

export const getAvailableTasks = () =>
  request(`${API_BASE}/worker/tasks`, {}, "Fetch available tasks failed");

export const getTasks = () =>
  request(`${API_BASE}/worker/tasks`, {}, "Fetch tasks failed");

export const applyForTask = (taskId) =>
  request(
    `${API_BASE}/worker/tasks/${taskId}/apply`,
    {
      method: "POST",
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

export const getAssignedJobs = () =>
  request(`${API_BASE}/worker/assigned-jobs`, {}, "Fetch assigned jobs failed");

export const markJobComplete = (taskId) =>
  request(
    `${API_BASE}/worker/jobs/${taskId}/complete`,
    {
      method: "PUT",
    },
    "Mark job complete failed"
  );

//////////////////////////// ADMIN /////////////////////////////////////////////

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

// React ChatBot component-ku easy name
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
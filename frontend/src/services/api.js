const API_BASE = "http://127.0.0.1:8000";

// ---------------- LANGUAGE SUPPORT ----------------
export const LANGUAGES = {
  en: "English",
  ta: "Tamil",
  si: "Sinhala",
};

export const translations = {
  en: {
    login: "Login",
    register: "Register",
    welcome: "Welcome",
    email: "Email",
    password: "Password",
    confirmPassword: "Confirm Password",
    name: "Name",
    logout: "Logout",
    postTask: "Post Task",
    myJobs: "My Jobs",
    profile: "Profile",
    magicLink: "Magic Link",
    send: "Send",
    tasks: "Tasks",
    chatbot: "Chatbot",
    failedFetchTasks: "Failed to fetch tasks",
    failedCreateTask: "Task creation failed",
    failedRegister: "Register failed",
    failedLogin: "Login failed",
    failedMagicLink: "Failed to send magic link",
    failedVerifyMagicLink: "Magic link verification failed",
    failedChat: "Chat request failed",
  },
  ta: {
    login: "உள்நுழை",
    register: "பதிவு செய்",
    welcome: "வரவேற்கிறோம்",
    email: "மின்னஞ்சல்",
    password: "கடவுச்சொல்",
    confirmPassword: "கடவுச்சொல்லை உறுதிப்படுத்து",
    name: "பெயர்",
    logout: "வெளியேறு",
    postTask: "வேலை பதிவிடு",
    myJobs: "என் வேலைகள்",
    profile: "சுயவிவரம்",
    magicLink: "மேஜிக் லிங்க்",
    send: "அனுப்பு",
    tasks: "வேலைகள்",
    chatbot: "சாட்பாட்",
    failedFetchTasks: "வேலைகளை பெற முடியவில்லை",
    failedCreateTask: "வேலை உருவாக்கம் தோல்வியடைந்தது",
    failedRegister: "பதிவு தோல்வியடைந்தது",
    failedLogin: "உள்நுழைவு தோல்வியடைந்தது",
    failedMagicLink: "மேஜிக் லிங்க் அனுப்ப முடியவில்லை",
    failedVerifyMagicLink: "மேஜிக் லிங்க் சரிபார்ப்பு தோல்வியடைந்தது",
    failedChat: "சாட் கோரிக்கை தோல்வியடைந்தது",
  },
  si: {
    login: "පිවිසෙන්න",
    register: "ලියාපදිංචි වන්න",
    welcome: "සාදරයෙන් පිළිගනිමු",
    email: "ඊමේල්",
    password: "මුරපදය",
    confirmPassword: "මුරපදය තහවුරු කරන්න",
    name: "නම",
    logout: "පිටවෙන්න",
    postTask: "කාර්යය පළ කරන්න",
    myJobs: "මගේ රැකියා",
    profile: "පැතිකඩ",
    magicLink: "මැජික් ලින්ක්",
    send: "යවන්න",
    tasks: "කාර්යයන්",
    chatbot: "චැට්බොට්",
    failedFetchTasks: "කාර්යයන් ලබාගැනීමට අසමත් විය",
    failedCreateTask: "කාර්යය සෑදීම අසාර්ථක විය",
    failedRegister: "ලියාපදිංචිය අසාර්ථක විය",
    failedLogin: "පිවිසුම අසාර්ථක විය",
    failedMagicLink: "මැජික් ලින්ක් යැවීමට අසමත් විය",
    failedVerifyMagicLink: "මැජික් ලින්ක් තහවුරු කිරීම අසාර්ථක විය",
    failedChat: "චැට් ඉල්ලීම අසාර්ථක විය",
  },
};

// ---------------- LANGUAGE HELPERS ----------------
export function setLanguage(lang) {
  localStorage.setItem("lang", lang);
}

export function getLanguage() {
  return localStorage.getItem("lang") || "en";
}

export function t(key) {
  const lang = getLanguage();
  return translations[lang]?.[key] || translations.en[key] || key;
}

// ---------------- COMMON HELPERS ----------------
function getHeaders(extraHeaders = {}) {
  return {
    "Content-Type": "application/json",
    "Accept-Language": getLanguage(),
    ...extraHeaders,
  };
}

async function handleResponse(response, fallbackMessage) {
  let data;

  try {
    data = await response.json();
  } catch (error) {
    throw new Error(fallbackMessage);
  }

  if (!response.ok) {
    throw new Error(data.detail || data.message || fallbackMessage);
  }

  return data;
}

// ---------------- AUTH ----------------
export async function registerUser(userData) {
  const response = await fetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify(userData),
  });

  return await handleResponse(response, t("failedRegister"));
}

export async function loginUser(loginData) {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify(loginData),
  });

  return await handleResponse(response, t("failedLogin"));
}

export async function sendMagicLink(email) {
  const response = await fetch(`${API_BASE}/auth/send-magic-link`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify({ email }),
  });

  return await handleResponse(response, t("failedMagicLink"));
}

export async function verifyMagicLink(token) {
  const response = await fetch(`${API_BASE}/auth/verify-magic-link`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify({ token }),
  });

  return await handleResponse(response, t("failedVerifyMagicLink"));
}

// ---------------- TASKS ----------------
export async function getTasks() {
  const response = await fetch(`${API_BASE}/tasks/`, {
    method: "GET",
    headers: getHeaders(),
  });

  return await handleResponse(response, t("failedFetchTasks"));
}

export async function createTask(taskData) {
  const response = await fetch(`${API_BASE}/tasks/`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify(taskData),
  });

  return await handleResponse(response, t("failedCreateTask"));
}

// ---------------- CHATBOT ----------------
export async function getChatResponse(message) {
  const response = await fetch(`${API_BASE}/chat/`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify({ message }),
  });

  return await handleResponse(response, t("failedChat"));
}
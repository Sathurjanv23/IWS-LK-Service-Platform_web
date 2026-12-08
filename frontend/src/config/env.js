const rawBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

if (!rawBaseUrl) {
  throw new Error(
    "VITE_API_BASE_URL is not configured. Add it to frontend/.env and restart Vite."
  );
}

export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, "");
export const SUPPORTED_LANGUAGES = ["en", "ta", "si"];
export const DEFAULT_LANGUAGE = "en";

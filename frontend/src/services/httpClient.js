export class ApiError extends Error {
  constructor(message, { status = 500, code = "api_error", traceId = null, details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.traceId = traceId;
    this.details = details;
  }
}

export function normalizeApiErrorPayload(status, payload, fallbackMessage = "Request failed") {
  if (!payload || typeof payload !== "object") {
    return new ApiError(fallbackMessage, { status });
  }
  const message =
    payload.detail ||
    payload.message ||
    payload.title ||
    fallbackMessage;
  return new ApiError(String(message), {
    status,
    code: payload.code || "api_error",
    traceId: payload.trace_id || null,
    details: payload.validation_errors || null,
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

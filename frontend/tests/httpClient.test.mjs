import test from "node:test";
import assert from "node:assert/strict";
import { ApiError, fetchWithTimeout, normalizeApiErrorPayload } from "../src/services/httpClient.js";

test("normalizeApiErrorPayload parses RFC-9457 problem details and legacy errors", () => {
  const err = normalizeApiErrorPayload(409, {
    code: "invalid_state_transition",
    detail: "Cannot reopen task",
    trace_id: "cid-123",
  });
  assert.ok(err instanceof ApiError);
  assert.equal(err.status, 409);
  assert.equal(err.code, "invalid_state_transition");
  assert.equal(err.message, "Cannot reopen task");
  assert.equal(err.traceId, "cid-123");
});

test("normalizeApiErrorPayload handles null/non-object and title-only payloads", () => {
  const nullErr = normalizeApiErrorPayload(503, null, "Upstream unavailable");
  assert.equal(nullErr.status, 503);
  assert.equal(nullErr.message, "Upstream unavailable");
  assert.equal(nullErr.code, "api_error");

  const titleErr = normalizeApiErrorPayload(400, { title: "Bad Request Title" });
  assert.equal(titleErr.message, "Bad Request Title");
});

test("fetchWithTimeout respects already-aborted and deferred external AbortSignal", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (_url, opts) =>
    new Promise((_resolve, reject) => {
      if (opts?.signal?.aborted) {
        const err = new Error("Aborted");
        err.name = "AbortError";
        reject(err);
        return;
      }
      opts?.signal?.addEventListener("abort", () => {
        const err = new Error("Aborted");
        err.name = "AbortError";
        reject(err);
      });
    });

  try {
    const preAborted = new AbortController();
    preAborted.abort();
    await assert.rejects(
      () => fetchWithTimeout("https://example.test/never", { signal: preAborted.signal }, 5000),
      (err) => err.name === "AbortError"
    );

    const deferred = new AbortController();
    const promise = fetchWithTimeout("https://example.test/never", { signal: deferred.signal }, 5000);
    setTimeout(() => deferred.abort(), 5);
    await assert.rejects(() => promise, (err) => err.name === "AbortError");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

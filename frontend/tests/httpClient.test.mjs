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

test("fetchWithTimeout respects external AbortSignal cancellation", async () => {
  const ac = new AbortController();
  ac.abort();
  await assert.rejects(
    () => fetchWithTimeout("http://127.0.0.1:9/never", { signal: ac.signal }, 5000),
    (err) => err.name === "AbortError"
  );
});

import test from "node:test";
import assert from "node:assert/strict";
import {
  ApiError,
  buildCredentialedHeaders,
  clearActiveOrganizationHeader,
  clearInMemoryAccessToken,
  CSRF_COOKIE_NAME,
  executeCredentialedFetch,
  fetchWithTimeout,
  getActiveOrganizationHeader,
  getInMemoryAccessToken,
  normalizeApiErrorPayload,
  registerSessionTransportHandlers,
  setActiveOrganizationHeader,
  setInMemoryAccessToken,
  shouldAttemptSessionRefresh,
} from "../src/services/httpClient.js";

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

test("buildCredentialedHeaders attaches X-CSRF-Token on mutating requests and holds tokens in memory only", () => {
  assert.equal(CSRF_COOKIE_NAME, "iws_csrf");
  clearInMemoryAccessToken();
  setInMemoryAccessToken("mem-token-abc");
  assert.equal(getInMemoryAccessToken(), "mem-token-abc");

  const getHeaders = buildCredentialedHeaders({
    method: "GET",
    cookieSource: "iws_csrf=csrf-xyz",
  });
  assert.equal(getHeaders.Authorization, "Bearer mem-token-abc");
  assert.equal(getHeaders["X-CSRF-Token"], undefined);

  const postHeaders = buildCredentialedHeaders({
    method: "POST",
    cookieSource: "iws_csrf=csrf-xyz",
  });
  assert.equal(postHeaders["X-CSRF-Token"], "csrf-xyz");
  clearInMemoryAccessToken();
});

test("shouldAttemptSessionRefresh skips pre-auth and logout endpoints", () => {
  assert.equal(shouldAttemptSessionRefresh("http://127.0.0.1:8000/auth/refresh"), false);
  assert.equal(shouldAttemptSessionRefresh("http://127.0.0.1:8000/auth/login"), false);
  assert.equal(shouldAttemptSessionRefresh("http://127.0.0.1:8000/auth/mfa/verify"), false);
  assert.equal(shouldAttemptSessionRefresh("http://127.0.0.1:8000/auth/passkeys/login/verify"), false);
  assert.equal(shouldAttemptSessionRefresh("http://127.0.0.1:8000/client/dashboard"), true);
});

test("executeCredentialedFetch deduplicates concurrent 401 refreshes into a single /auth/refresh flight", async () => {
  clearInMemoryAccessToken();
  setInMemoryAccessToken("stale-token");

  let refreshCount = 0;
  let protectedCallCount = 0;
  let refreshedNotifications = 0;

  const unregister = registerSessionTransportHandlers({
    onSessionRefreshed: () => {
      refreshedNotifications += 1;
    },
  });

  const mockFetch = async (url, init) => {
    assert.equal(init.credentials, "include");
    if (url.endsWith("/auth/refresh")) {
      refreshCount += 1;
      assert.equal(init.method, "POST");
      assert.equal(init.headers["X-CSRF-Token"], "csrf-cookie-1");
      await new Promise((r) => setTimeout(r, 10));
      return new Response(JSON.stringify({ access_token: "fresh-token", token_type: "bearer" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }

    protectedCallCount += 1;
    if (init.headers.Authorization === "Bearer stale-token") {
      return new Response(JSON.stringify({ detail: "Expired" }), {
        status: 401,
        headers: { "content-type": "application/json" },
      });
    }

    assert.equal(init.headers.Authorization, "Bearer fresh-token");
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };

  try {
    const responses = await Promise.all([
      executeCredentialedFetch({
        url: "http://api.test/client/dashboard",
        apiBaseUrl: "http://api.test",
        fetchImpl: mockFetch,
        cookieSource: "iws_csrf=csrf-cookie-1",
      }),
      executeCredentialedFetch({
        url: "http://api.test/client/tasks",
        apiBaseUrl: "http://api.test",
        fetchImpl: mockFetch,
        cookieSource: "iws_csrf=csrf-cookie-1",
      }),
      executeCredentialedFetch({
        url: "http://api.test/notifications",
        apiBaseUrl: "http://api.test",
        fetchImpl: mockFetch,
        cookieSource: "iws_csrf=csrf-cookie-1",
      }),
    ]);

    assert.equal(refreshCount, 1);
    assert.equal(refreshedNotifications, 1);
    assert.equal(protectedCallCount, 6);
    for (const res of responses) {
      assert.equal(res.status, 200);
    }
    assert.equal(getInMemoryAccessToken(), "fresh-token");
  } finally {
    unregister();
    clearInMemoryAccessToken();
  }
});

test("executeCredentialedFetch clears session once when refresh fails", async () => {
  setInMemoryAccessToken("stale-token");
  let expiredEvents = 0;

  const unregister = registerSessionTransportHandlers({
    onSessionExpired: () => {
      expiredEvents += 1;
    },
  });

  const failingFetch = async (url) => {
    if (url.endsWith("/auth/refresh")) {
      return new Response(JSON.stringify({ detail: "Revoked" }), { status: 401 });
    }
    return new Response(JSON.stringify({ detail: "Expired" }), { status: 401 });
  };

  try {
    const res = await executeCredentialedFetch({
      url: "http://api.test/auth/me",
      apiBaseUrl: "http://api.test",
      fetchImpl: failingFetch,
    });
    assert.equal(res.status, 401);
    assert.equal(expiredEvents, 1);
    assert.equal(getInMemoryAccessToken(), null);
    assert.equal(getActiveOrganizationHeader(), null);
  } finally {
    unregister();
    clearInMemoryAccessToken();
    clearActiveOrganizationHeader();
  }
});

test("buildCredentialedHeaders attaches, overrides, omits, and clears X-Organization-Id", () => {
  clearActiveOrganizationHeader();
  const personalHeaders = buildCredentialedHeaders({ method: "GET" });
  assert.equal(personalHeaders["X-Organization-Id"], undefined);

  setActiveOrganizationHeader("org_alpha_123");
  assert.equal(getActiveOrganizationHeader(), "org_alpha_123");

  const activeHeaders = buildCredentialedHeaders({ method: "GET" });
  assert.equal(activeHeaders["X-Organization-Id"], "org_alpha_123");

  const overrideHeaders = buildCredentialedHeaders({
    method: "GET",
    extraHeaders: { "X-Organization-Id": "org_beta_456" },
  });
  assert.equal(overrideHeaders["X-Organization-Id"], "org_beta_456");

  const omittedHeaders = buildCredentialedHeaders({
    method: "POST",
    extraHeaders: { "X-Organization-Id": null },
  });
  assert.equal(omittedHeaders["X-Organization-Id"], undefined);

  clearActiveOrganizationHeader();
  assert.equal(getActiveOrganizationHeader(), null);
});

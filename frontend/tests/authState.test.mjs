import test from "node:test";
import assert from "node:assert/strict";
import {
  AUTH_STATES,
  deriveAuthOutcomeFromError,
  deriveStatusFromUser,
  getDashboardPath,
  getUserRole,
  readCookieValue,
} from "../src/context/authStateHelpers.js";

test("AUTH_STATES defines all required enterprise auth lifecycle states", () => {
  const expected = [
    "unknown",
    "loading",
    "authenticated",
    "mfa_required",
    "unverified",
    "expired",
    "suspended",
  ];
  for (const state of expected) {
    assert.ok(Object.values(AUTH_STATES).includes(state), `Missing state '${state}'`);
  }
});

test("deriveStatusFromUser maps active, suspended, disabled, and unverified accounts accurately", () => {
  assert.equal(deriveStatusFromUser(null), AUTH_STATES.EXPIRED);
  assert.equal(deriveStatusFromUser({ role: "CLIENT", status: "Active", email_verified: true }), AUTH_STATES.AUTHENTICATED);
  assert.equal(deriveStatusFromUser({ role: "WORKER", status: "Suspended", email_verified: true }), AUTH_STATES.SUSPENDED);
  assert.equal(deriveStatusFromUser({ role: "CLIENT", status: "Disabled", email_verified: true }), AUTH_STATES.SUSPENDED);
  assert.equal(deriveStatusFromUser({ role: "CLIENT", status: "Pending", email_verified: false }), AUTH_STATES.UNVERIFIED);
});

test("deriveAuthOutcomeFromError distinguishes unverified, suspended, and expired failures", () => {
  assert.equal(
    deriveAuthOutcomeFromError({ status: 403, detail: "Please verify your email before logging in." }).status,
    AUTH_STATES.UNVERIFIED
  );
  assert.equal(
    deriveAuthOutcomeFromError({ status: 403, detail: "Your account has been suspended." }).status,
    AUTH_STATES.SUSPENDED
  );
  assert.equal(
    deriveAuthOutcomeFromError({ status: 401, detail: "Session revoked." }).status,
    AUTH_STATES.EXPIRED
  );
});

test("role normalization, dashboard routing, and CSRF cookie extraction stay deterministic", () => {
  assert.equal(getUserRole({ role: " worker " }), "WORKER");
  assert.equal(getDashboardPath({ role: "ADMIN" }), "/admin-dashboard");
  assert.equal(getDashboardPath({ role: "SUPER_ADMIN" }), "/admin-dashboard");
  assert.equal(getDashboardPath({ role: "SUPPORT_ADMIN" }), "/admin-dashboard");
  assert.equal(getDashboardPath({ role: "CLIENT" }), "/client-dashboard");
  assert.equal(getDashboardPath({ role: "BUSINESS" }), "/client-dashboard");
  assert.equal(getDashboardPath({ role: "WORKER" }), "/worker-dashboard");
  assert.equal(
    readCookieValue("iws_csrf_token", "foo=bar; iws_csrf_token=csrf%2Dabc%2D123; baz=1"),
    "csrf-abc-123"
  );
  assert.equal(readCookieValue("iws_csrf_token", "foo=bar"), null);
});

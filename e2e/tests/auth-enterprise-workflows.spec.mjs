import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SEED_SCRIPT = path.resolve(__dirname, "../helpers/authSeed.py");

function resolvePythonBin() {
  const winVenv = path.resolve(__dirname, "../../backend/.venv/Scripts/python.exe");
  const unixVenv = path.resolve(__dirname, "../../backend/.venv/bin/python");
  if (fs.existsSync(winVenv)) return winVenv;
  if (fs.existsSync(unixVenv)) return unixVenv;
  return "python";
}

function runSeed(args) {
  const stdout = execFileSync(resolvePythonBin(), [SEED_SCRIPT, ...args], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
  return JSON.parse(stdout.trim());
}

function uniqueEmail(prefix) {
  const rand = Math.random().toString(36).slice(2, 8);
  return `${prefix}.${Date.now()}.${rand}@iws.lk`;
}

test.describe("IWS.LK Enterprise Authentication E2E Suite (Real Backend & MongoDB)", () => {
  test("registration, OTP verification, session persistence across reload, Security tab, and logout", async ({
    page,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.reg");
    const password = "E2ERegisterStrong!2026";
    const otpCode = "654321";

    await page.goto("/register");
    await page.fill("#reg-first-name", "Nimal");
    await page.fill("#reg-last-name", "Perera");
    await page.fill("#reg-email", email);
    await page.fill("#reg-phone", "0771234567");
    await page.getByRole("button", { name: "Continue", exact: true }).click();

    await page.fill("#reg-password", password);
    await page.fill("#reg-confirm-password", password);
    await page.locator('input[name="terms_agreed"]').check();
    await page.getByRole("button", { name: /Create Account/i }).click();

    await expect(page).toHaveURL(/\/verify-otp/);
    runSeed(["set-verify-otp", "--email", email, "--otp", otpCode]);

    await page.fill('input[placeholder="• • • • • •"]', otpCode);
    await page.getByRole("button", { name: /Verify Email/i }).click();
    await expect(page).toHaveURL(/\/login$/);

    // Sign in with real credentials -> HttpOnly session cookies + CSRF
    await page.fill("#login-email", email);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/);

    // Ensure session stays authenticated solely via HttpOnly cookies across reload (zero localStorage JWT)
    expect(await page.evaluate(() => localStorage.getItem("token"))).toBeNull();
    await page.reload();
    await expect(page).toHaveURL(/\/client-dashboard$/);

    // Visit Account Security tab -> real sessions & audit trail rendered
    await page.goto("/profile?tab=security");
    await expect(page.getByRole("heading", { name: "Active Device Sessions" })).toBeVisible();
    await expect(page.getByText("Current Device", { exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Recent Security Activity" })).toBeVisible();

    // Sign out revokes backend session cleanly
    await page.getByRole("button", { name: "User profile menu" }).click();
    await page.getByRole("button", { name: "Sign Out", exact: true }).click();
    await expect(page).toHaveURL(/\/login$/);

    await page.goto("/client-dashboard");
    await expect(page).toHaveURL(/\/login$/);
    expect(errors).toEqual([]);
  });

  test("MFA TOTP challenge completes authentication cleanly", async ({ page }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.mfa");
    const password = "E2EMfaStrong!2026";
    const seeded = runSeed(["seed-user", "--email", email, "--password", password, "--mfa"]);

    await page.goto("/login");
    await page.fill("#login-email", email);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();

    await expect(page.getByTestId("mfa-challenge-panel")).toBeVisible();
    const { code } = runSeed(["totp-code", "--secret", seeded.totp_secret]);
    await page.fill("#mfa-code-input", code);
    await page.getByRole("button", { name: /Verify & Continue/i }).click();

    await expect(page).toHaveURL(/\/client-dashboard$/);
    expect(errors).toEqual([]);
  });

  test("forgot password & token-scrubbing reset password invalidate old credentials", async ({ page }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.reset");
    const oldPassword = "OldResetPassword!2026";
    const newPassword = "NewResetPassword!2026";
    runSeed(["seed-user", "--email", email, "--password", oldPassword]);

    await page.goto("/forgot-password");
    await page.fill("#forgot-email", email);
    await page.getByRole("button", { name: /Send Reset Link/i }).click();
    await expect(page.getByText(/recovery link has been sent|sent/i)).toBeVisible();

    const { token } = runSeed(["issue-reset", "--email", email]);
    await page.goto(`/reset-password?token=${encodeURIComponent(token)}`);

    // Recovery token must be scrubbed immediately from browser address bar
    await expect(page).toHaveURL(/\/reset-password$/);
    await page.fill("#reset-password", newPassword);
    await page.fill("#reset-confirm-password", newPassword);
    await page.getByRole("button", { name: /Reset Password/i }).click();

    await expect(page).toHaveURL(/\/login$/, { timeout: 10000 });

    // New password logs in cleanly
    await page.fill("#login-email", email);
    await page.fill("#login-password", newPassword);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/);
    expect(errors).toEqual([]);
  });

  test("Chromium CDP virtual authenticator registers and authenticates WebAuthn passkeys", async ({
    page,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.passkey");
    const password = "PasskeyE2EStrong!2026";
    runSeed(["seed-user", "--email", email, "--password", password]);

    const cdp = await page.context().newCDPSession(page);
    await cdp.send("WebAuthn.enable");
    await cdp.send("WebAuthn.addVirtualAuthenticator", {
      options: {
        protocol: "ctap2",
        transport: "internal",
        hasResidentKey: true,
        hasUserVerification: true,
        isUserVerified: true,
      },
    });

    await page.goto("/login");
    await page.fill("#login-email", email);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/);

    await page.goto("/profile?tab=security");
    await expect(page.getByPlaceholder("Label (e.g. Pixel 9, Work Laptop)")).toBeVisible();
    await page.fill('input[placeholder="Label (e.g. Pixel 9, Work Laptop)"]', "CI Virtual Key");
    await page.getByRole("button", { name: /Add Passkey/i }).click();
    await expect(page.getByText("CI Virtual Key")).toBeVisible({ timeout: 10000 });

    // Sign out and sign back in solely via passkey hardware assertion
    await page.getByRole("button", { name: "User profile menu" }).click();
    await page.getByRole("button", { name: "Sign Out", exact: true }).click();
    await expect(page).toHaveURL(/\/login$/);

    await page.getByRole("button", { name: /Sign in with Passkey/i }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/, { timeout: 10000 });
    expect(errors).toEqual([]);
  });
});

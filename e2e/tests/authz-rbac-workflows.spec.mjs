import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SEED_SCRIPT = path.resolve(__dirname, "../helpers/authSeed.py");
const API_BASE_URL = process.env.E2E_API_BASE_URL || "http://localhost:8000";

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

test.describe("IWS.LK Enterprise Authorization & RBAC Workflows (Real Backend & MongoDB)", () => {
  test("BUSINESS user retains client parity across dashboard/post-task and receives 403 on admin endpoints", async ({
    page,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.biz");
    const password = "E2EBizStrong!2026";
    runSeed(["seed-user", "--email", email, "--password", password, "--role", "BUSINESS"]);

    await page.goto("/login");
    await page.fill("#login-email", email);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/);

    // Navbar displays client-accessible routes cleanly
    await expect(page.locator('a[href="/post-task"]').first()).toBeVisible();

    await page.goto("/post-task");
    await expect(page).toHaveURL(/\/post-task$/);
    await expect(page.getByTestId("forbidden-page")).toHaveCount(0);

    await page.goto("/emergency-help");
    await expect(page).toHaveURL(/\/emergency-help$/);
    await expect(page.getByTestId("forbidden-page")).toHaveCount(0);

    // Role-mismatched dashboard redirects safely to home dashboard
    await page.goto("/admin-dashboard");
    await expect(page).toHaveURL(/\/client-dashboard$/);

    // Backend denies spoofed/direct privileged calls with 403
    const adminCatalogRes = await page.request.get(`${API_BASE_URL}/admin/authz/catalog`);
    expect(adminCatalogRes.status()).toBe(403);
    const v1CatalogRes = await page.request.get(`${API_BASE_URL}/api/v1/admin/authz/catalog`);
    expect(v1CatalogRes.status()).toBe(403);

    expect(errors).toEqual([]);
  });

  test("WORKER sees filtered navigation, receives 403 Forbidden UI on /post-task, and returns cleanly", async ({
    page,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.worker");
    const password = "E2EWorkerStrong!2026";
    runSeed(["seed-user", "--email", email, "--password", password, "--role", "WORKER"]);

    await page.goto("/login");
    await page.fill("#login-email", email);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/worker-dashboard$/);

    // Post Task link must be hidden from workers
    await expect(page.locator('a[href="/post-task"]')).toHaveCount(0);

    // Granular denied feature route renders dedicated 403 Forbidden page with required permission
    await page.goto("/post-task");
    await expect(page).toHaveURL(/\/post-task$/);
    await expect(page.getByTestId("forbidden-page")).toBeVisible();
    await expect(page.getByText("HTTP 403")).toBeVisible();
    await expect(page.getByText("task:create")).toBeVisible();

    await page.getByRole("link", { name: /Return to Dashboard/i }).click();
    await expect(page).toHaveURL(/\/worker-dashboard$/);

    // Direct API call to client dashboard enforces server-side 403 fail closed
    const clientDashRes = await page.request.get(`${API_BASE_URL}/client/dashboard`);
    expect(clientDashRes.status()).toBe(403);

    expect(errors).toEqual([]);
  });

  test("VERIFICATION_ADMIN sub-role is isolated from governance tabs, recommendations UI, and support/security APIs", async ({
    page,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const email = uniqueEmail("e2e.veradmin");
    const password = "E2EVerAdminStrong!2026";
    runSeed([
      "seed-user",
      "--email",
      email,
      "--password",
      password,
      "--role",
      "ADMIN",
      "--admin-role",
      "VERIFICATION_ADMIN",
    ]);

    await page.goto("/admin/login");
    await page.fill("#admin-email", email);
    await page.fill("#admin-password", password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/admin-dashboard$/);

    // Sub-role UI isolation: VERIFICATION_ADMIN does not see Access Governance tab
    await expect(page.getByRole("button", { name: /Access Governance/i })).toHaveCount(0);

    // Recommendation route lacks recommendation:read for VERIFICATION_ADMIN -> Forbidden page
    await page.goto("/emergency-help");
    await expect(page.getByTestId("forbidden-page")).toBeVisible();
    await expect(page.getByText("recommendation:read")).toBeVisible();

    // Backend enforces strict sub-role boundaries across APIs
    expect((await page.request.get(`${API_BASE_URL}/admin/applications`)).status()).toBe(403);
    expect((await page.request.get(`${API_BASE_URL}/admin/security-events`)).status()).toBe(403);
    expect((await page.request.get(`${API_BASE_URL}/admin/authz/catalog`)).status()).toBe(403);

    expect(errors).toEqual([]);
  });

  test("SUPER_ADMIN inspects access, observes self-modification guard, grants and revokes role override", async ({
    page,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const superEmail = uniqueEmail("e2e.superadmin");
    const supportEmail = uniqueEmail("e2e.supportadmin");
    const password = "E2ESuperAdminStrong!2026";

    const superSeed = runSeed([
      "seed-user",
      "--email",
      superEmail,
      "--password",
      password,
      "--role",
      "ADMIN",
      "--admin-role",
      "SUPER_ADMIN",
    ]);
    const supportSeed = runSeed([
      "seed-user",
      "--email",
      supportEmail,
      "--password",
      password,
      "--role",
      "ADMIN",
      "--admin-role",
      "SUPPORT_ADMIN",
    ]);

    await page.goto("/admin/login");
    await page.fill("#admin-email", superEmail);
    await page.fill("#admin-password", password);
    await page.locator('button[type="submit"]').click();
    await expect(page).toHaveURL(/\/admin-dashboard$/);

    const govTabBtn = page.getByRole("button", { name: /Access Governance/i });
    await expect(govTabBtn).toBeVisible();
    await govTabBtn.click();

    const panel = page.getByTestId("admin-authz-panel");
    await expect(panel).toBeVisible();

    // Switch to catalog and confirm canonical role metadata
    await panel.getByRole("button", { name: /Role & Permission Catalog/i }).click();
    await expect(panel.getByText("SUPER_ADMIN").first()).toBeVisible();
    await expect(panel.getByText("authz_policy:grant").first()).toBeVisible();

    // Switch back to Active Grants and inspect SUPPORT_ADMIN account
    await panel.getByRole("button", { name: /Active Grants/i }).click();
    const inspectSelect = panel.locator("select").first();
    await expect(inspectSelect.locator(`option[value="${supportSeed.user_id}"]`)).toBeAttached({
      timeout: 10000,
    });
    await inspectSelect.selectOption(supportSeed.user_id);
    await panel.getByRole("button", { name: /Inspect Access/i }).click();
    await expect(panel.getByText(supportEmail)).toBeVisible();
    await expect(panel.locator("span").filter({ hasText: /^SUPPORT_ADMIN$/ }).first()).toBeVisible();

    // Open grant modal & verify self-modification protection blocks Submit
    await page.getByTestId("open-grant-modal-btn").click();
    const modal = page.locator("form").filter({ hasText: "Apply Grant" });
    await expect(modal).toBeVisible();

    const targetSelect = modal.locator("select").nth(0);
    await expect(targetSelect.locator(`option[value="${superSeed.user_id}"]`)).toBeAttached();
    await targetSelect.selectOption(superSeed.user_id);
    await expect(
      modal.getByText(/cannot modify your own roles or authorization grants/i)
    ).toBeVisible();
    await expect(modal.getByRole("button", { name: "Apply Grant" })).toBeDisabled();

    // Select target SUPPORT_ADMIN & assign VERIFICATION_ADMIN role cleanly
    await targetSelect.selectOption(supportSeed.user_id);
    const roleSelect = modal.locator("select").nth(2);
    await roleSelect.selectOption("VERIFICATION_ADMIN");
    await modal.locator('input[placeholder="Temporary verification shift assignment"]').fill(
      "E2E governance shift grant"
    );
    await expect(modal.getByRole("button", { name: "Apply Grant" })).toBeEnabled();
    await modal.getByRole("button", { name: "Apply Grant" }).click();

    await expect(panel.getByText("Authorization grant created successfully.")).toBeVisible({
      timeout: 10000,
    });
    const grantRow = panel.locator("tbody tr").filter({ hasText: "E2E governance shift grant" }).first();
    await expect(grantRow).toBeVisible();
    await expect(grantRow.getByText("VERIFICATION_ADMIN")).toBeVisible();

    // Revoke the grant cleanly with audit prompt
    page.once("dialog", (dialog) => dialog.accept("E2E verification shift ended"));
    await grantRow.locator('button[title*="Revoke"]').click();
    await expect(panel.getByText("Authorization grant revoked.")).toBeVisible({ timeout: 10000 });

    // Confirm audit feed captures the governance mutation events
    await panel.getByRole("button", { name: /Authorization Audit Feed/i }).click();
    await expect(panel.getByText(/grant_created|grant_revoked/i).first()).toBeVisible({
      timeout: 10000,
    });

    expect(errors).toEqual([]);
  });
});

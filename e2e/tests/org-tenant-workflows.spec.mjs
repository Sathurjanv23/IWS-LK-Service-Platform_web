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
  return process.env.PYTHON || "python3";
}

function runSeed(args) {
  const stdout = execFileSync(resolvePythonBin(), [SEED_SCRIPT, ...args], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
  return JSON.parse(stdout.trim());
}

function uniqueSuffix() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

function uniqueEmail(prefix) {
  return `${prefix}.${uniqueSuffix()}@iws.lk`;
}

test.describe("FEAT-006 multi-tenant organization E2E workflows", () => {
  test("Owner creates organization, switches workspace, invites member, manages roles/settings/audit, and switches back to personal mode", async ({
    page,
    browser,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const suffix = uniqueSuffix();
    const orgSlug = `lanka-e2e-${suffix}`;
    const orgName = `Lanka Service E2E ${suffix}`;
    const ownerEmail = uniqueEmail("org.owner");
    const colleagueEmail = uniqueEmail("org.colleague");
    const uiInviteeEmail = uniqueEmail("org.uiinvite");
    const password = "E2EOrgStrongPassword!2026";

    runSeed(["seed-user", "--email", ownerEmail, "--password", password, "--role", "CLIENT"]);
    const colleagueSeed = runSeed([
      "seed-user",
      "--email",
      colleagueEmail,
      "--password",
      password,
      "--role",
      "CLIENT",
    ]);

    await page.goto("/login");
    await page.fill("#login-email", ownerEmail);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/);

    await page.goto("/organizations");
    await expect(page.getByTestId("create-organization-form")).toBeVisible();
    await page.fill("#org-display-name", orgName);
    await page.fill("#org-legal-name", `${orgName} (Pvt) Ltd`);
    await page.fill("#org-slug", orgSlug);
    await page.selectOption("#org-type", "smb");
    await page.fill("#org-contact-email", ownerEmail);
    await page.getByTestId("create-organization-submit").click();

    await expect(page.getByTestId(`org-card-${orgSlug}`)).toBeVisible({ timeout: 10000 });
    await page.getByTestId(`open-org-workspace-${orgSlug}`).click();
    await expect(page).toHaveURL(/\/organizations\/org_/);
    const orgId = page.url().split("/organizations/")[1].split("?")[0];

    await page.getByRole("button", { name: /Use Active Workspace/i }).click();
    await expect(page.getByTestId("workspace-switcher-trigger")).toContainText(orgName, {
      timeout: 10000,
    });

    // Issue UI invitation via modal (SMTP sink captures delivery cleanly in CI)
    await page.getByTestId("org-tab-invitations").click();
    await page.getByTestId("open-invite-modal-btn").click();
    await page.fill("#invite-email", uiInviteeEmail);
    await page.selectOption("#invite-role", "viewer");
    await page.getByTestId("submit-org-invite-btn").click();
    await expect(page.getByTestId(`invite-row-${uiInviteeEmail}`)).toBeVisible({ timeout: 10000 });

    // Seed single-use invite token via domain service and accept in isolated colleague session
    const issuedInvite = runSeed([
      "issue-org-invite",
      "--slug",
      orgSlug,
      "--actor-email",
      ownerEmail,
      "--invited-email",
      colleagueEmail,
      "--role",
      "member",
    ]);
    expect(issuedInvite.organization_id).toBe(orgId);

    const colleagueCtx = await browser.newContext();
    const colleaguePage = await colleagueCtx.newPage();
    const colleagueErrors = [];
    colleaguePage.on("pageerror", (err) => colleagueErrors.push(err.message));

    await colleaguePage.goto("/login");
    await colleaguePage.fill("#login-email", colleagueEmail);
    await colleaguePage.fill("#login-password", password);
    await colleaguePage.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(colleaguePage).toHaveURL(/\/client-dashboard$/);

    await colleaguePage.goto(`/accept-org-invite#${issuedInvite.token}`);
    await expect(colleaguePage).toHaveURL(/\/accept-org-invite$/);
    await expect(colleaguePage.getByTestId("accept-captured-invite-btn")).toBeVisible({
      timeout: 10000,
    });
    await colleaguePage.getByTestId("accept-captured-invite-btn").click();
    await expect(colleaguePage).toHaveURL(new RegExp(`/organizations/${orgId}$`), {
      timeout: 10000,
    });
    await expect(colleaguePage.getByTestId("workspace-switcher-trigger")).toContainText(orgName, {
      timeout: 10000,
    });
    expect(colleagueErrors).toEqual([]);
    await colleagueCtx.close();

    // Owner sees accepted member, promotes role, saves settings, checks audit log, and returns to Personal Mode
    await page.reload();
    await expect(page.getByTestId(`member-row-${colleagueSeed.user_id}`)).toBeVisible({
      timeout: 10000,
    });
    await page.selectOption(`[data-testid="member-role-select-${colleagueSeed.user_id}"]`, "admin");
    await expect(page.getByText(/Role updated to admin/i)).toBeVisible({ timeout: 10000 });

    await page.getByTestId("org-tab-settings").click();
    await expect(page.getByText("Entitlements & Seat Usage")).toBeVisible();
    await page.selectOption("#settings-visibility", "organization_only");
    await page.getByRole("button", { name: "Save Settings" }).click();
    await expect(page.getByText("Workspace policy settings saved.")).toBeVisible({ timeout: 10000 });

    await page.getByTestId("org-tab-audit").click();
    await expect(page.getByText(/settings_updated|role_updated/i).first()).toBeVisible({
      timeout: 10000,
    });

    await page.getByTestId("workspace-switcher-trigger").click();
    await page.getByTestId("workspace-switch-personal").click();
    await expect(page.getByTestId("workspace-switcher-trigger")).toContainText(
      /Personal Workspace/i,
      { timeout: 10000 }
    );

    expect(errors).toEqual([]);
  });

  test("Outsider cross-tenant access fails closed with 403 while SUPPORT_ADMIN lists organizations", async ({
    page,
    browser,
  }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const suffix = uniqueSuffix();
    const orgSlug = `iso-e2e-${suffix}`;
    const ownerEmail = uniqueEmail("org.iso.owner");
    const outsiderEmail = uniqueEmail("org.iso.outsider");
    const adminEmail = uniqueEmail("org.iso.support");
    const password = "E2EOrgIsolation!2026";

    runSeed(["seed-user", "--email", ownerEmail, "--password", password, "--role", "CLIENT"]);
    runSeed(["seed-user", "--email", outsiderEmail, "--password", password, "--role", "CLIENT"]);
    runSeed([
      "seed-user",
      "--email",
      adminEmail,
      "--password",
      password,
      "--role",
      "ADMIN",
      "--admin-role",
      "SUPPORT_ADMIN",
    ]);

    await page.goto("/login");
    await page.fill("#login-email", ownerEmail);
    await page.fill("#login-password", password);
    await page.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(page).toHaveURL(/\/client-dashboard$/);

    await page.goto("/organizations");
    await page.fill("#org-display-name", `Isolation Org ${suffix}`);
    await page.fill("#org-slug", orgSlug);
    await page.getByTestId("create-organization-submit").click();
    await page.getByTestId(`open-org-workspace-${orgSlug}`).click();
    await expect(page).toHaveURL(/\/organizations\/org_/);
    const orgId = page.url().split("/organizations/")[1].split("?")[0];

    const outsiderCtx = await browser.newContext();
    const outsiderPage = await outsiderCtx.newPage();
    await outsiderPage.goto("/login");
    await outsiderPage.fill("#login-email", outsiderEmail);
    await outsiderPage.fill("#login-password", password);
    await outsiderPage.getByRole("button", { name: "Sign In", exact: true }).click();
    await expect(outsiderPage).toHaveURL(/\/client-dashboard$/);

    const directOrgRes = await outsiderPage.request.get(`${API_BASE_URL}/organizations/${orgId}`);
    expect(directOrgRes.status()).toBe(403);

    const spoofedHeaderRes = await outsiderPage.request.get(`${API_BASE_URL}/client/tasks`, {
      headers: { "X-Organization-Id": orgId },
    });
    expect(spoofedHeaderRes.status()).toBe(403);
    await outsiderCtx.close();

    const adminCtx = await browser.newContext();
    const adminPage = await adminCtx.newPage();
    await adminPage.goto("/admin/login");
    await adminPage.fill("#admin-email", adminEmail);
    await adminPage.fill("#admin-password", password);
    await adminPage.locator('button[type="submit"]').click();
    await expect(adminPage).toHaveURL(/\/admin-dashboard$/);

    const orgsTab = adminPage.getByRole("button", { name: /^Organizations$/i });
    await expect(orgsTab).toBeVisible();
    await orgsTab.click();
    await adminPage.locator('input[placeholder="Search name, slug, id..."]').fill(orgSlug);
    await expect(adminPage.getByText(orgSlug)).toBeVisible({ timeout: 10000 });
    await adminCtx.close();

    expect(errors).toEqual([]);
  });
});

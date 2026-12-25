import { test, expect } from "@playwright/test";

test.describe("IWS.LK Critical Browser Workflows", () => {
  test("unauthenticated visitors visiting protected routes redirect cleanly to /login", async ({ page }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/client-dashboard");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.locator("#login-email")).toBeVisible();
    await expect(page.locator("#login-password")).toBeVisible();

    await page.goto("/admin-dashboard");
    await expect(page).toHaveURL(/\/login$/);

    await page.goto("/profile");
    await expect(page).toHaveURL(/\/login$/);

    expect(errors).toEqual([]);
  });

  test("trilingual language switcher updates login page across English, Tamil, and Sinhala", async ({ page }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/login");
    const langBtn = page.getByRole("button", { name: /English/i });
    await expect(langBtn).toBeVisible();

    await langBtn.click();
    await page.getByRole("button", { name: "தமிழ்" }).click();
    await expect(page.getByRole("button", { name: /தமிழ்/i })).toBeVisible();

    await page.getByRole("button", { name: /தமிழ்/i }).click();
    await page.getByRole("button", { name: "සිංහල" }).click();
    await expect(page.getByRole("button", { name: /සිංහල/i })).toBeVisible();

    await page.getByRole("button", { name: /සිංහල/i }).click();
    await page.getByRole("button", { name: "English" }).click();
    await expect(page.getByRole("button", { name: /English/i })).toBeVisible();

    expect(errors).toEqual([]);
  });

  test("client login workflow authenticates and enforces RBAC route boundaries", async ({ page }) => {
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));

    const clientUser = {
      id: "65f000000000000000000001",
      first_name: "Nimal",
      last_name: "Perera",
      email: "nimal@example.com",
      role: "CLIENT",
      status: "Active",
      email_verified: true,
      district: "Colombo",
    };
    let sessionActive = false;

    await page.route(/^http:\/\/(127\.0\.0\.1|localhost):8000\//, async (route) => {
      const url = route.request().url();
      if (url.endsWith("/auth/login")) {
        sessionActive = true;
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            access_token: "e2e-mock-jwt-token",
            token_type: "bearer",
            user: clientUser,
          }),
        });
      }
      if (url.endsWith("/auth/me")) {
        if (!sessionActive) {
          return route.fulfill({
            status: 401,
            contentType: "application/json",
            body: JSON.stringify({ detail: "Not authenticated" }),
          });
        }
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(clientUser),
        });
      }
      if (url.includes("/client/dashboard")) {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            stats: {
              tasksPosted: 2,
              openTasks: 1,
              assignedTasks: 1,
              pendingApplications: 3,
              completedTasks: 0,
            },
          }),
        });
      }
      if (url.includes("/client/tasks") || url.includes("/worker/top-workers") || url.includes("/notifications")) {
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify([]),
        });
      }
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({}),
      });
    });

    await page.goto("/login");
    await page.fill("#login-email", "nimal@example.com");
    await page.fill("#login-password", "Strong1!Password");
    await page.getByRole("button", { name: "Sign In", exact: true }).click();

    await expect(page).toHaveURL(/\/client-dashboard$/);
    expect(await page.evaluate(() => localStorage.getItem("token"))).toBeNull();

    // Client attempting to visit admin-only route must be redirected back to /client-dashboard
    await page.goto("/admin-dashboard");
    await expect(page).toHaveURL(/\/client-dashboard$/);

    expect(errors).toEqual([]);
  });
});

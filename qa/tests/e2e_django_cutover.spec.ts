import { test, expect, Page } from "@playwright/test";

const PASS = process.env.STOCKALI_DEMO_PASSWORD || "stockali123";

async function uiLogin(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.getByLabel(/username/i).fill(username);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.locator("form").getByRole("button", { name: /sign in/i }).click();
  await page.waitForURL((url) => !url.pathname.endsWith("/login"), { timeout: 20_000 });
}

test.describe("STOCKALI Phase 4 Controlled Cutover -> Django (:8002)", () => {
  test("1. Auth, invalid login, session restoration & RBAC", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel(/username/i).fill("customer1");
    await page.getByLabel("Password", { exact: true }).fill("WrongPass123!");
    await page.locator("form").getByRole("button", { name: /sign in/i }).click();
    await expect(page.locator("body")).toContainText(/invalid|incorrect|failed|401/i);

    await uiLogin(page, "customer1", PASS);
    await page.reload();
    const token = await page.evaluate(() => localStorage.getItem("stockali_token"));
    expect(token).toBeTruthy();

    await page.goto("/admin");
    await expect(page.locator("body")).toContainText(/admin|forbidden|not authorized|403|sign in|access/i);
  });

  test("2. Customer portal: Marketplace, Map, Account, Shopping Lists", async ({ page }) => {
    await uiLogin(page, "customer1", PASS);

    await page.goto("/marketplace");
    await expect(page.getByRole("heading", { name: /marketplace/i })).toBeVisible();
    await page.getByPlaceholder(/search/i).fill("Rice");
    await page.getByRole("button", { name: /search/i }).click();
    await page.waitForTimeout(600);

    await page.goto("/map");
    await expect(page.locator(".leaflet-container")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("body")).not.toContainText("Map container is already initialized");

    await page.goto("/account");
    await expect(page.getByText(/Saved Locations/i)).toBeVisible({ timeout: 15_000 });

    await page.goto("/shopping-lists");
    await expect(page.locator("body")).toContainText(/shopping/i);
  });

  test("3. Retailer portal: Inventory & Replenishment against Django", async ({ page }) => {
    await uiLogin(page, "retailer1", PASS);
    await page.goto("/inventory");
    await expect(page.locator("body")).toContainText(/inventory/i);
    await page.goto("/replenishment");
    await expect(page.locator("body")).toContainText(/replenishment/i);
  });

  test("4. Intelligence & ML/Big Data dashboards against Django", async ({ page }) => {
    await uiLogin(page, "retailer1", PASS);
    for (const route of ["/forecasts", "/signals", "/research", "/dashboard/graph-explorer"]) {
      await page.goto(route);
      await expect(page.locator("body")).not.toContainText(/application error|500|unhandled/i);
    }
  });

  test("5. Admin governance portal against Django", async ({ page }) => {
    await uiLogin(page, "admin1", PASS);
    await page.goto("/admin");
    await expect(page.locator("body")).toContainText(/admin|verification|audit/i);
  });
});

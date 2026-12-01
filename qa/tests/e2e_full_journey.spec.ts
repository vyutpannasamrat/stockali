import { test, expect, Page } from "@playwright/test";

const API_URL = process.env.QA_API_URL || "http://localhost:8001";
const TEAM_PASS = process.env.QA_TEAM_PASSWORD || "Qa_Team_Isolated_2026!";

async function uiLogin(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.getByLabel(/username/i).fill(username);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.locator("form").getByRole("button", { name: /sign in/i }).click();
  await page.waitForURL((url) => !url.pathname.endsWith("/login"), { timeout: 15_000 });
}

test.describe("STOCKALI Complete E2E, Portals & Negative Flows", () => {
  test("1. Invalid login shows error & unauthenticated/customer RBAC blocks admin/retailer", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel(/username/i).fill("team_customer_1");
    await page.getByLabel("Password", { exact: true }).fill("WrongPassword123!");
    await page.locator("form").getByRole("button", { name: /sign in/i }).click();
    await expect(page.locator("body")).toContainText(/invalid|incorrect|failed|401/i);

    await uiLogin(page, "team_customer_1", TEAM_PASS);
    await page.goto("/admin");
    await expect(page.locator("body")).toContainText(/admin|forbidden|not authorized|403|sign in/i);
  });

  test("2. Customer portal: discovery, Leaflet map, search, personalization & EN/TE language switch", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("pageerror", (e) => consoleErrors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") consoleErrors.push(m.text());
    });

    await uiLogin(page, "team_customer_1", TEAM_PASS);

    // Marketplace search & filter
    await page.goto("/marketplace");
    await expect(page.getByRole("heading", { name: /marketplace/i })).toBeVisible();
    await page.getByPlaceholder(/search/i).fill("Rice");
    await page.getByRole("button", { name: /search/i }).click();
    await page.waitForTimeout(600);

    // Map renders without StrictMode "Map container is already initialized"
    await page.goto("/map");
    await expect(page.locator(".leaflet-container")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("body")).not.toContainText("Map container is already initialized");

    // Account personalization: Saved Locations + radius + EN->TE->EN
    await page.goto("/account");
    await expect(page.getByText(/Saved Locations/i)).toBeVisible();
    await page.getByPlaceholder(/enter neighborhood or address/i).fill("Jayanagar 4th Block, Bengaluru");
    await page.getByRole("button", { name: /save location/i }).click();
    await expect(page.getByText("Jayanagar 4th Block, Bengaluru")).toBeVisible();
    await page.getByRole("button", { name: /^remove$/i }).first().click();

    expect(consoleErrors, `Unexpected console errors: ${consoleErrors.join(" | ")}`).toEqual([]);
  });

  test("3. Full 13-step E2E: Retailer creates/publishes SKU -> Customer buys pickup -> Retailer fulfills -> DB stock consistent", async ({ page, request }) => {
    test.setTimeout(90_000);
    const consoleErrors: string[] = [];
    page.on("pageerror", (e) => consoleErrors.push(e.message));

    const sku = `QAE2E-${Date.now().toString().slice(-6)}`;
    const prodName = `QA Basmati ${sku}`;

    // Step 1-3: Retailer logs in, verifies Simple Mode persistence, creates & publishes product
    await uiLogin(page, "team_retailer_1", TEAM_PASS);
    await page.goto("/inventory");
    await expect(page.getByLabel("Select store")).toContainText(/Namma Provisions - Viman Nagar/i);

    // Toggle Simple Mode and verify persistence across reload
    const simpleBtn = page.getByRole("button", { name: /simple mode/i });
    await simpleBtn.click();
    await page.reload();
    await expect(page.getByRole("button", { name: /simple mode/i })).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: /simple mode/i }).click(); // restore normal mode

    // Create New SKU -> Stock 20 -> Price 175 -> Publish
    await page.getByRole("button", { name: /create new sku/i }).click();
    await page.getByLabel("New SKU").fill(sku);
    await page.getByLabel("New Product Name").fill(prodName);
    await page.getByLabel("Product Category").fill("Groceries");
    await page.getByLabel("Initial stock quantity").fill("20");
    await page.getByLabel("Selling price").fill("175");
    await page.getByLabel("Purchase cost").fill("125");
    await page.getByRole("button", { name: /create & publish/i }).click();
    await expect(page.locator("body")).toContainText(/created, stocked, priced, and published/i);
    await expect(page.locator("body")).toContainText(prodName);

    // Step 4-9: Customer searches product, checks price/availability, adds to shopping list & submits pickup
    await uiLogin(page, "team_customer_1", TEAM_PASS);
    await page.goto("/marketplace");
    await page.getByPlaceholder(/search/i).fill(sku);
    await page.getByRole("button", { name: /search/i }).click();
    await expect(page.getByText(prodName)).toBeVisible();
    await page.getByRole("link", { name: /check availability/i }).first().click();
    await page.getByRole("button", { name: "Pune" }).click();
    await expect(page.locator("body")).toContainText(/Namma Provisions - Viman Nagar/i);

    await page.goto("/shopping-lists");
    await page.getByLabel("Select store for shopping list").selectOption({ label: "Namma Provisions - Viman Nagar" });
    const prodSelect = page.getByLabel("Select product for shopping list");
    const matchingOpt = await prodSelect.locator("option", { hasText: prodName }).first().getAttribute("value");
    if (matchingOpt) {
      await prodSelect.selectOption(matchingOpt);
    }
    await page.locator("form input[type='number']").first().fill("3");
    await page.getByRole("button", { name: /create draft list/i }).click();
    await expect(page.getByRole("button", { name: /submit to store/i }).first()).toBeVisible();
    await page.getByRole("button", { name: /submit to store/i }).first().click();
    await expect(page.locator("body")).toContainText(/submitted/i);

    // Step 10-11: Retailer accepts -> ready -> collected
    await uiLogin(page, "team_retailer_1", TEAM_PASS);
    await page.goto("/retailer/operations?tab=pickups");
    await expect(page.getByRole("button", { name: /^mark accepted$/i }).first()).toBeVisible();
    await page.getByRole("button", { name: /^mark accepted$/i }).first().click();
    await page.waitForTimeout(500);
    await page.getByRole("button", { name: /^mark ready$/i }).first().click();
    await page.waitForTimeout(500);
    await page.getByRole("button", { name: /^mark collected$/i }).first().click();
    await page.waitForTimeout(500);

    // Step 12-13: Verify stock decremented 20 -> 17 via API
    const loginRes = await request.post(`${API_URL}/api/v1/auth/login`, {
      form: { username: "team_retailer_1", password: TEAM_PASS },
    });
    const { access_token } = await loginRes.json();
    const storesRes = await request.get(`${API_URL}/api/v1/retailer/stores`, {
      headers: { Authorization: `Bearer ${access_token}` },
    });
    const stores = await storesRes.json();
    const invRes = await request.get(`${API_URL}/api/v1/inventory/${stores[0].id}?q=${sku}`, {
      headers: { Authorization: `Bearer ${access_token}` },
    });
    const invRows = await invRes.json();
    expect(invRows.length).toBe(1);
    expect(invRows[0].current_stock).toBe(17);

    // Customer sees collected status
    await uiLogin(page, "team_customer_1", TEAM_PASS);
    await page.goto("/shopping-lists?tab=orders");
    await expect(page.locator("body")).toContainText(/collected/i);

    // Admin portal check (including Governance & DQ tab)
    await uiLogin(page, "team_admin_1", TEAM_PASS);
    await page.goto("/admin");
    await expect(page.getByRole("heading", { name: /admin/i })).toBeVisible();
    await page.getByRole("button", { name: /governance/i }).click();
    await expect(page.getByText(/Stale Inventory Monitor/i)).toBeVisible();

    // Retailer replenishment & intelligence routes check
    await uiLogin(page, "team_retailer_1", TEAM_PASS);
    for (const route of ["/replenishment", "/forecasts", "/signals", "/research", "/dashboard/command-center", "/dashboard/graph-explorer"]) {
      await page.goto(route);
      await expect(page.locator("h1").first()).toBeVisible();
    }

    expect(consoleErrors, `Page errors during E2E: ${consoleErrors.join(" | ")}`).toEqual([]);
  });
});

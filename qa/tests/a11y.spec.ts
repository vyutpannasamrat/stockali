import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import * as fs from "fs";
import * as path from "path";

const ROUTES = [
  "/login",
  "/marketplace",
  "/map",
  "/shopping-lists",
  "/account",
  "/dashboard",
  "/inventory",
  "/retailer/operations",
  "/forecasts",
  "/admin",
];

const VIEWPORTS = [
  { name: "desktop", width: 1280, height: 800 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "mobile", width: 375, height: 812 },
];

const summary: any[] = [];

test.describe("STOCKALI Accessibility (axe-core) & Responsive Audit", () => {
  test.setTimeout(90_000);
  for (const vp of VIEWPORTS) {
    test(`WCAG 2.1 AA + overflow audit on ${vp.name} (${vp.width}x${vp.height})`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });

      for (const route of ROUTES) {
        await page.goto(route, { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(500);

        const overflow = await page.evaluate(() => {
          return document.documentElement.scrollWidth > document.documentElement.clientWidth + 2;
        });

        const axeResults = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa"])
          .analyze();

        const criticalOrSerious = axeResults.violations.filter(
          (v) => v.impact === "critical" || v.impact === "serious"
        );

        summary.push({
          viewport: vp.name,
          route,
          overflow,
          totalViolations: axeResults.violations.length,
          criticalOrSeriousCount: criticalOrSerious.length,
          violations: axeResults.violations.map((v) => ({
            id: v.id,
            impact: v.impact,
            description: v.description,
            nodes: v.nodes.length,
          })),
        });

        expect(overflow, `Horizontal overflow on ${route} at ${vp.name}`).toBe(false);
      }

      const outDir = path.resolve(__dirname, "../artifacts");
      fs.mkdirSync(outDir, { recursive: true });
      fs.writeFileSync(path.join(outDir, "a11y-summary.json"), JSON.stringify(summary, null, 2));
    });
  }
});

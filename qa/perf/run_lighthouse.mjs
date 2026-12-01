import lighthouse from "lighthouse";
import { chromium } from "@playwright/test";
import * as fs from "fs";
import * as path from "path";

const BASE = process.env.QA_FRONTEND_URL || "http://localhost:3001";
const ROUTES = ["/login", "/marketplace", "/map", "/forecasts"];

async function main() {
  const executablePath = chromium.executablePath();
  const browser = await chromium.launch({
    headless: true,
    executablePath,
    args: ["--remote-debugging-port=9222", "--no-sandbox", "--disable-dev-shm-usage"],
  });

  const results = [];
  for (const route of ROUTES) {
    const runnerResult = await lighthouse(`${BASE}${route}`, {
      port: 9222,
      output: "json",
      logLevel: "error",
      onlyCategories: ["performance", "accessibility", "best-practices"],
    });
    const lhr = runnerResult.lhr;
    results.push({
      route,
      performanceScore: Math.round((lhr.categories.performance?.score || 0) * 100),
      accessibilityScore: Math.round((lhr.categories.accessibility?.score || 0) * 100),
      bestPracticesScore: Math.round((lhr.categories["best-practices"]?.score || 0) * 100),
      lcpMs: Math.round(lhr.audits["largest-contentful-paint"]?.numericValue || 0),
      cls: Number((lhr.audits["cumulative-layout-shift"]?.numericValue || 0).toFixed(3)),
      tbtMs: Math.round(lhr.audits["total-blocking-time"]?.numericValue || 0),
    });
  }

  await browser.close();
  const outDir = path.resolve("artifacts");
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, "lighthouse-summary.json"), JSON.stringify(results, null, 2));
  console.log(JSON.stringify(results, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

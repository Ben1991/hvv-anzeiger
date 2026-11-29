// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

import { chromium } from "playwright";

const baseURL = process.env.HVV_BROWSER_BASE_URL || "http://127.0.0.1:18080";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({
  colorScheme: "dark",
  viewport: { width: 1440, height: 1000 },
});

await page.goto(baseURL + "/");
await page.screenshot({ path: "docs/web-dashboard.png", fullPage: true });

await page.goto(baseURL + "/settings");
await page.screenshot({ path: "docs/web-settings.png", fullPage: true });
await page
  .locator("section.card", { hasText: "Haltestellen und Linien" })
  .screenshot({ path: "docs/web-stations.png" });

await browser.close();

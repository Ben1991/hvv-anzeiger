// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

import { mkdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const pageSource = readFileSync(
  new URL("../esphome/components/hvv_cyd/page.h", import.meta.url), "utf8",
).split('R"HVVPAGE(')[1].split(')HVVPAGE"')[0];

const altona = { name: "Altona", city: "Hamburg", id: "example:altona" };
const nearby = { name: "Altona", city: "Beispielort", id: "example:nearby" };
const mitte = { name: "Mitte", city: "Hamburg", id: "example:mitte" };
const lines = [
  { line: "21", line_id: "example:21", value: "Nord", stop_ids: ["example:nord"] },
  { line: "22", line_id: "example:22", value: "Süd", stop_ids: ["example:sued"] },
];

test.use({ viewport: { width: 375, height: 780 }, hasTouch: true });

const screenshots = fileURLToPath(new URL("../docs/screenshots/", import.meta.url));
mkdirSync(screenshots, { recursive: true });

test("CYD editor handles stale search, validation and a retryable save", async ({ page }) => {
  let oldSearchArrived;
  const oldSearch = new Promise(resolve => { oldSearchArrived = resolve; });
  let finishOldSearch;
  const oldResponse = new Promise(resolve => { finishOldSearch = resolve; });
  let saved, attempts = 0, calls = 0;
  await page.route("http://cyd.test/**", async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path === "/") return route.fulfill({ contentType: "text/html", body: pageSource });
    expect(request.headers()["x-hvv-config"]).toBe("1");
    if (path === "/config" && request.method() === "GET")
      return route.fulfill({ json: {
        revision: 7, stations: saved || [], password_is_default: true,
      } });
    if (path === "/search") {
      const { query } = request.postDataJSON();
      if (query === "Alt") {
        oldSearchArrived();
        await oldResponse;
        return route.fulfill({ json: [{ name: "Veralteter Treffer", city: "Hamburg" }] });
      }
      return route.fulfill({ json: query === "Altona" ? [altona, nearby] : [mitte] });
    }
    if (path === "/lines") {
      if (++calls === 1) {
        return route.fulfill({
          status: 429, headers: { "Retry-After": "1" },
          json: { error: "Geofox-Anfragen sind vorübergehend pausiert." },
        });
      }
      return route.fulfill({ json: lines });
    }
    expect(path).toBe("/config");
    if (++attempts === 1)
      return route.fulfill({ status: 500, json: { error: "Speichern im Gerät fehlgeschlagen." } });
    const input = request.postDataJSON();
    expect(input.revision).toBe(7);
    saved = input.stations;
    return route.fulfill({ json: { revision: 8 } });
  });

  await page.goto("http://cyd.test/");
  await expect(page.getByRole("alert")).toContainText("Standardpasswort aktiv");
  await expect(page.getByRole("alert")).toContainText("!secret cyd_web_password");
  await page.getByRole("button", { name: "Haltestelle hinzufügen" }).click();
  const search = page.getByLabel("Haltestelle suchen", { exact: true });
  await search.fill("Alt");
  await oldSearch;
  await search.fill("Altona");
  finishOldSearch();
  await expect(page.getByRole("button", { name: "Altona · Hamburg" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Altona · Beispielort" })).toBeVisible();
  await expect(page.getByText("Veralteter Treffer")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Speichern", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Altona · Hamburg" }).click();

  await page.getByRole("button", { name: "Verfügbare Linien laden" }).click();
  const lookupRetry = page.getByRole("button", { name: "Wiederholen" });
  await expect(lookupRetry).toBeDisabled();
  await expect(lookupRetry).toBeEnabled();
  await lookupRetry.click();
  await page.getByLabel("Linie", { exact: true }).selectOption({ label: "21" });
  await page.getByLabel("Richtung", { exact: true }).selectOption({ label: "Nord" });
  const label = page.getByLabel("Anzeige-Kürzel (optional)");
  await label.fill("ABCD");
  await expect(label).toHaveAttribute("aria-invalid", "true");
  await label.fill("");

  await page.getByRole("button", { name: "Route hinzufügen" }).click();
  await page.getByLabel("Linie", { exact: true }).nth(1).selectOption({ label: "21" });
  await expect(page.getByText("Diese Linie ist für die Haltestelle bereits gewählt.")).toBeVisible();
  await page.getByLabel("Linie", { exact: true }).nth(1).selectOption({ label: "22" });
  await page.getByLabel("Filter", { exact: true }).nth(1).selectOption({ label: "Zielstation" });
  await page.getByLabel("Zielstation suchen").fill("Mitte");
  await page.getByRole("button", { name: "Mitte · Hamburg" }).click();

  const save = page.getByRole("button", { name: "Speichern", exact: true });
  await save.click();
  await expect(page.getByText("Speichern im Gerät fehlgeschlagen.")).toBeVisible();
  await expect(label).toHaveValue("");
  await expect(page.getByText("Gewähltes Ziel · Mitte")).toBeVisible();
  await page.screenshot({
    path: `${screenshots}/cyd-config-unhappy.png`, fullPage: true,
  });
  await save.click();
  await expect(page.getByText("Gespeichert.", { exact: true })).toBeVisible();
  expect(saved).toMatchObject([{
    ...altona, label: "", routes: [
      { line: "21", kind: "direction", stop_ids: ["example:nord"] },
      { line: "22", kind: "target", stop_ids: [mitte.id] },
    ],
  }]);
  await page.screenshot({
    path: `${screenshots}/cyd-config-happy.png`, fullPage: true,
  });
  await page.reload();
  await expect(page.getByRole("heading", { name: "Altona" })).toBeVisible();
  await expect(page.getByText("Gewähltes Ziel · Mitte")).toBeVisible();
  await expect(page.getByText("example:altona")).toHaveCount(0);
});

test("CYD editor hides the default-password warning for a custom password", async ({ page }) => {
  await page.route("http://cyd.test/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/") return route.fulfill({ contentType: "text/html", body: pageSource });
    expect(route.request().headers()["x-hvv-config"]).toBe("1");
    return route.fulfill({
      json: { revision: 1, stations: [], password_is_default: false },
    });
  });

  await page.goto("http://cyd.test/");
  await expect(page.locator("#password-warning")).toBeHidden();
  await page.screenshot({
    path: `${screenshots}/cyd-config-custom-password.png`, fullPage: true,
  });
});

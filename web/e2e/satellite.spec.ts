import { readFileSync } from "node:fs";
import path from "node:path";
import { parse } from "csv-parse/sync";
import { test, expect } from "@playwright/test";

const data = path.join(__dirname, "..", "public", "data");
const projects = parse(readFileSync(path.join(data, "projects.csv"), "utf-8"), { columns: true, skip_empty_lines: true, bom: true }) as Record<string, string>[];

/** The weekly regrouping can renumber projects. The page then drops the section, and this pilot must not block the export. */
function measured(id: number): boolean {
  const { boe } = JSON.parse(readFileSync(path.join(data, "satellite", `${id}.json`), "utf-8")) as { boe: string };
  return !!projects.find((p) => p["id"] === String(id))?.["document_urls"]?.includes(boe);
}

test.use({ javaScriptEnabled: false, viewport: { width: 375, height: 800 } });

for (const id of [1, 4, 7]) {
  test(`project ${id} has a keyboard-accessible comparison without scripts`, async ({ page }) => {
    test.skip(!measured(id), `project ${id} no longer holds the measured decision`);
    await page.goto(`/proyecto/${id}#satelite`);
    const section = page.getByRole("region", { name: "Antes y después desde satélite" });
    await expect(section.getByRole("table", { name: "NDVI de primavera, mediana de varios años" })).toBeVisible();
    // An add-on: the gazette documents come first, and the working stays closed.
    const documents = page.locator("#documentos");
    expect((await documents.boundingBox())!.y).toBeLessThan((await section.boundingBox())!.y);
    const pair = section.getByRole("table", { name: "Mediana de NDVI de marzo a mayo" });
    await expect(pair).toBeHidden();
    await section.locator("summary", { hasText: "Ver detalles del cálculo" }).press("Enter");
    await expect(pair).toBeVisible();
    await expect(section.getByText("500 m", { exact: true })).toHaveCount(2);
    const chart = section.getByRole("figure", { name: /Cuánto cambia la comparación/ });
    await expect(chart.getByRole("term")).toHaveText(["Por mes", "Por toma", "Sin el borde"]);
    await expect(chart.getByText("La diferencia cambia de signo.")).toHaveCount(0);
    if (id === 4) {
      await expect(chart.getByRole("definition")).toHaveText(["+0,240", "+0,030", "+0,243"]);
      await expect(chart.getByRole("row", { name: /mayo/i })).toContainText("0,341, 3 tomas");
    }
    // The multi-year result leads, and says so when it is within earlier variation.
    await expect(section.getByText("No se aprecia un cambio claro.")).toHaveCount(id === 1 ? 0 : 1);
    await expect(section.getByRole("table", { name: /Cambio en la planta menos cambio en la zona/ })).toBeVisible();
    const images = section.getByRole("img");
    await expect(images).toHaveCount(2);
    await expect.poll(() => images.evaluateAll((els) => els.every((el) => (el as HTMLImageElement).naturalWidth > 0))).toBe(true);
    const left = await images.first().boundingBox();
    const right = await images.last().boundingBox();
    expect(left!.y).toEqual(right!.y);
    expect(left!.x + left!.width).toBeLessThan(right!.x);
    const toggle = section.getByRole("checkbox", { name: /Mostrar el contorno/ });
    await expect(section.locator("svg:visible")).toHaveCount(0);
    await toggle.press("Space");
    await expect(section.locator("svg:visible")).toHaveCount(2);
    await section.locator("summary", { hasText: "Ver las primaveras" }).press("Enter");
    await expect(section.getByRole("table", { name: "Verdor y tiempo por primavera" })).toBeVisible();
    await section.locator("summary", { hasText: "Ver la serie mensual" }).press("Enter");
    await expect(section.getByRole("row", { name: /abril de 2021 Sin dato/ })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  });
}

test("no satellite section outside the pilot", async ({ page }) => {
  await page.goto("/proyecto/12");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator("#satelite")).toHaveCount(0);
});

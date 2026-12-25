import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const oeffne = async (page, adresse = "/") => {
  const fehler = [];
  page.on("pageerror", e => fehler.push(e.message));
  page.on("console", m => m.type() === "error" && fehler.push(m.text()));
  await page.goto(adresse);
  await page.waitForSelector("html[data-bereit]");
  return fehler;
};

for (const colorScheme of ["light", "dark"])
  test(`barrierefrei: ${colorScheme}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    const fehler = await oeffne(page, "/#beruf=26112&ort=05");
    await page.locator(".methodik summary").click();
    await page.locator("#liste summary").first().click();
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(violations.map(v => [v.id, v.nodes.map(n => n.target)])).toEqual([]);
    expect(fehler).toEqual([]);
  });

test("nur mit der Tastatur bis zum Ergebnis", async ({ page }) => {
  await oeffne(page);
  await page.locator("#beruf").focus();
  await page.keyboard.type("Krankenschw");
  await expect(page.locator("#treffer li").first()).toBeVisible();
  await page.keyboard.press("ArrowDown");
  await expect(page.locator('#treffer [aria-selected="true"]')).toHaveCount(1);
  await page.keyboard.press("Enter");
  await expect(page.locator("#titel")).toBeFocused();
  await expect(page.locator("#wegweiser article")).toHaveCount(3);
});

test("Region ändert die Nachfrage, Link stellt alles wieder her", async ({ page }) => {
  await oeffne(page);
  await page.getByRole("button", { name: "Mechatroniker/in" }).click();
  await expect(page.locator("#eigen")).toContainText("Gefragt in Deutschland");
  await page.locator("#land").selectOption("09");
  await page.locator("#kreis").selectOption("09162");
  await expect(page.locator("#eigen")).toContainText("Gefragt in Bayern");
  await expect(page.locator("#eigen-feld")).toContainText("München");
  const adresse = page.url();
  await page.goto("about:blank");
  await oeffne(page, adresse);
  await expect(page.locator("#titel")).toHaveText("Mechatroniker/in");
  await expect(page.locator("#kreis")).toHaveValue("09162");
});

test("Liste sortiert und filtert, Punkt öffnet den Beruf", async ({ page }) => {
  await oeffne(page, "/#beruf=26112");
  await page.locator("#mehr").click();
  await page.locator('[value="gehalt"]').check();
  const loehne = (await page.locator("#liste summary > strong").allTextContents()).map(
    t => +t.replace(/\D/g, ""),
  );
  expect(loehne.length).toBeGreaterThan(6);
  expect(loehne).toEqual([...loehne].sort((a, b) => b - a));
  await page.locator("#niveau").check();
  for (const t of await page.locator("#liste summary > small").allTextContents())
    expect(t).toMatch(/^Fachkraft/);
  await page.locator("#bild [data-k]").last().click();
  await expect(page.locator("#liste details[open]")).toHaveCount(1);
});

test("Tippfehler und fremde Titel im Link", async ({ page }) => {
  await oeffne(page, "/#beruf=26112&titel=Gefälscht");
  await expect(page.locator("#titel")).not.toContainText("Gefälscht");
  await page.locator("#beruf").fill("xqzy");
  await expect(page.locator("#suche-status")).toContainText("Kein Beruf gefunden");
});

test("320 Pixel ohne seitliches Rollen", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await oeffne(page, "/#beruf=81302&ort=07");
  await page.locator(".methodik summary").click();
  await page.locator("#mehr").click();
  // Die Fehlermeldung nennt gleich die Elemente, die überstehen.
  const zuBreit = await page.evaluate(() =>
    document.documentElement.scrollWidth <= 320
      ? []
      : [...document.querySelectorAll("main *")]
          .filter(e => e.getBoundingClientRect().right > 320)
          .map(e => `${e.tagName} ${e.id} ${e.textContent.slice(0, 40)}`),
  );
  expect(zuBreit).toEqual([]);
});

test("warnt selbst vor veralteten Zahlen", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2031-01-01"));
  await oeffne(page);
  await expect(page.locator("#warnung")).toContainText("älter als vorgesehen");
});

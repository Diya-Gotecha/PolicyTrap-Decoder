const { test } = require("node:test");
const assert = require("node:assert/strict");
const { chromium } = require("playwright");

test("family comparison separates results and keeps health details in the tab", { timeout: 120000 }, async () => {
  const base = process.env.POLICYTRAP_BASE_URL || "http://127.0.0.1:8000/";
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  try {
    const page = await browser.newPage({ viewport: { width: 360, height: 800 } });
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(base);
    await page.getByRole("link", { name: "Compare family members", exact: true }).click();
    await page.waitForURL(new URL("family.html", base).href);
    const rows = page.locator("#people .row");
    await rows.last().getByRole("button", { name: "Remove member" }).click();
    const requests = [];
    page.on("request", request => requests.push(request.url()));
    for (const [index, age] of ["63", "67", "16"].entries()) {
      await rows.nth(index).getByLabel("Age at last birthday").fill(age);
    }
    const mother = rows.first();
    const condition = mother.getByLabel("Condition name (optional)");
    await mother.getByLabel("Pre-existing condition?").selectOption("yes");
    await condition.fill("Type 2 diabetes (fictional)");
    await rows.nth(1).getByLabel("Pre-existing condition?").selectOption("none");
    await page.locator("#cover").selectOption("15");
    await page.locator("#room-preference").selectOption("private");
    const compare = page.getByRole("button", { name: "Compare features" });
    await compare.click();
    const results = page.locator("#comparison article");
    assert.equal(await results.count(), 3);
    assert.equal(await page.getByRole("heading", { name: "Results for each person separately" }).count(), 1);
    assert.equal(await results.first().getByText("matches the selected filters", { exact: false }).count(), 2);
    assert.match(await results.first().innerText(), /Type 2 diabetes \(fictional\)/);
    for (const number of [31, 5]) {
      const link = results.first().getByRole("link", { name: "Prospectus PDF page " + number }).first();
      assert.ok((await link.getAttribute("href")).endsWith("#page=" + number));
    }
    assert.doesNotMatch(await results.nth(1).innerText(), /diabetes|continuous coverage/);
    assert.match(await results.last().innerText(), /Dependent-child eligibility/);
    assert.equal(await results.last().locator("li").count(), 0);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await rows.nth(1).getByLabel("Pre-existing condition?").selectOption("unknown");
    assert.equal(await results.count(), 0);
    await compare.click();
    assert.match(await results.nth(1).innerText(), /check required/);
    await page.getByRole("button", { name: "Clear health details" }).click();
    assert.equal(await condition.inputValue(), "");
    assert.equal(await results.count(), 0);
    await mother.getByLabel("Pre-existing condition?").selectOption("yes");
    await condition.fill("Fictional condition before reload");
    await compare.click();
    assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length, document.cookie]), [0, 0, ""]);
    assert.deepEqual(requests, []);
    await page.reload();
    assert.equal(await condition.inputValue(), "");
    assert.equal(await mother.getByLabel("Pre-existing condition?").inputValue(), "skip");
    assert.equal(await results.count(), 0);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});

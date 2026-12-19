// Headless check of the demo page. node demo/qa.cjs <page url> <folder for screenshots> [model url]
// Needs playwright-core (PLAYWRIGHT=path to it) and a Chromium (CHROME=path to the executable).
const { chromium } = require(process.env.PLAYWRIGHT || "playwright-core");
const [url, out, model] = process.argv.slice(2);
const fs = require("fs"); fs.mkdirSync(out, { recursive: true });

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME, headless: true });
  const report = { url, errors: [] };
  const page = async (viewport) => {
    const ctx = await browser.newContext({ viewport });
    const p = await ctx.newPage();
    p.on("console", (m) => { if (m.type() === "error") report.errors.push(m.text()); });
    p.on("pageerror", (e) => report.errors.push(String(e)));
    return p;
  };
  const settled = (p) => p.waitForFunction(() => !document.querySelector("[data-check]").classList.contains("wait") && document.querySelector("[data-check]").className !== "check", null, { timeout: 120000 });

  // desktop, first screen
  let p = await page({ width: 1280, height: 800 });
  let t = Date.now();
  await p.goto(url, { waitUntil: "domcontentloaded" });
  await p.waitForSelector(".reading .part");
  report.first_reading_ms = Date.now() - t;
  await p.screenshot({ path: `${out}/desktop-first.png` });
  await settled(p);
  report.python_ms = Date.now() - t;
  report.first_check = await p.$eval("[data-check]", (e) => e.className + " | " + e.textContent.trim().slice(0, 160));
  report.first_screen = await p.evaluate(() => {
    const vis = (s) => { const r = document.querySelector(s)?.getBoundingClientRect(); return r ? Math.round(r.top) : null; };
    return { honest_top: vis(".honest"), reading_top: vis(".reading"), letter_top: vis(".letter") };
  });
  await p.screenshot({ path: `${out}/desktop-full.png`, fullPage: true });

  // every one of the 100 letters, run again by Python in the browser
  const ids = await p.$$eval("[data-all] option", (os) => os.map((o) => o.value));
  report.letters = { same: 0, differs_from_blind_test: [], failed: [] };
  for (const id of ids) {
    await p.selectOption("[data-all]", id);
    await p.waitForFunction((i) => document.querySelector(".reading h2")?.textContent.includes(i), id);
    await settled(p);
    const c = await p.$eval("[data-check]", (e) => [e.className, e.textContent]);
    if (c[0].includes("same")) report.letters.same++;
    else if (c[1].includes("not the same as the blind test")) report.letters.differs_from_blind_test.push(id);
    else report.letters.failed.push([id, c[1].slice(0, 200)]);
  }
  // a source button scrolls to its line
  await p.selectOption("[data-all]", ids[0]); await settled(p);
  await p.click(".src");
  report.source_button_flashes = await p.$$eval(".letter li.flash", (x) => x.length);
  await p.check("[data-masked]");
  report.masked_tokens = await p.$$eval(".letter .token", (x) => x.length);
  await p.click(".calls summary");
  await p.screenshot({ path: `${out}/desktop-proof.png`, fullPage: true });

  // own letter, no model
  await p.click("#tab-own");
  await p.click("[data-example]");
  await p.click("[data-run]");
  await p.waitForSelector("[data-own] .facts", { timeout: 120000 });
  report.own = await p.$eval("[data-own] .facts", (e) => e.textContent.replace(/\s+/g, " ").slice(0, 300));
  await p.screenshot({ path: `${out}/desktop-own.png`, fullPage: true });
  if (model) {
    await p.click("[data-local] summary");
    await p.fill("#local-url", model);
    await p.click("[data-live]");
    await p.waitForSelector("[data-own] .reading, [data-own] .error", { timeout: 300000 });
    report.live = await p.$eval("[data-own]", (e) => e.textContent.replace(/\s+/g, " ").slice(0, 400));
    await p.screenshot({ path: `${out}/desktop-live.png`, fullPage: true });
  }

  // phone
  for (const w of [375, 320]) {
    p = await page({ width: w, height: 812 });
    await p.goto(url, { waitUntil: "domcontentloaded" });
    await p.waitForSelector(".reading .part");
    await settled(p);
    report[`overflow_${w}`] = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    await p.click("#tab-own");
    report[`overflow_${w}_own`] = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    await p.click("#tab-test");
    if (w === 375) await p.screenshot({ path: `${out}/phone-full.png`, fullPage: true });
  }
  await browser.close();
  console.log(JSON.stringify(report, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });

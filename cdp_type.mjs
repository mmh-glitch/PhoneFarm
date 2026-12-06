// cdp_type.mjs - تایپ متن یونیکد (فارسی و ...) در کادر جستجوی Chrome گوشی از طریق DevTools (CDP)
// استفاده: node cdp_type.mjs <port> "<عبارت>" [انتخابگر-css-کادر-جستجو]
// پیش‌نیاز: adb forward tcp:<port> localabstract:chrome_devtools_remote (apply_profiles.py انجام می‌دهد)
// خروجی: یک خط JSON  {found, typed, url, results}
import { chromium } from 'playwright';

const [port, term, customSel] = process.argv.slice(2);
const SELECTORS = customSel ? [customSel] : [
  'input[type=search]', '[role=searchbox]', 'input[name=s]', 'input[name=q]', 'input[name=search]', 'input[name=query]',
  "input[placeholder*='جست']", 'input[placeholder*=search i]', "input[aria-label*='جست']",
  'input[aria-label*=search i]', "input[type=text][class*=search i]", "input[id*=search i]",
];

process.env.NO_PROXY = 'localhost,127.0.0.1,::1';
process.env.no_proxy = 'localhost,127.0.0.1,::1';

const out = { found: false, typed: false, url: '', results: 0 };
let browser;
try {
  browser = await chromium.connectOverCDP(`http://localhost:${port}`, { timeout: 15000 });
  const pages = browser.contexts().flatMap(c => c.pages()).filter(p => /^https?:/.test(p.url()));
  const page = pages[pages.length - 1] ?? browser.contexts()[0]?.pages()[0];
  if (!page) throw new Error('هیچ تبی در Chrome پیدا نشد');
  await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});

  let box = null;
  for (const sel of SELECTORS) {
    const loc = page.locator(sel);
    const n = await loc.count();
    for (let i = 0; i < n; i++) {
      const cand = loc.nth(i);
      const vis = await cand.evaluate((el) => {
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        return r.width > 10 && r.height > 10 && r.right > 0 && r.left < window.innerWidth + 50 && s.visibility !== 'hidden' && s.display !== 'none';
      }).catch(() => false);
      if (vis) { box = cand; break; }
    }
    if (box) break;
  }
  if (!box) {
    // بعضی سایت‌ها کادر را پشت آیکن ذره‌بین پنهان می‌کنند
    const icon = page.locator("[class*=search i] button, button[aria-label*=search i], button[aria-label*='جست'], a[href*='search' i]").first();
    if (await icon.isVisible().catch(() => false)) {
      await icon.click().catch(() => {});
      await page.waitForTimeout(800);
      for (const sel of SELECTORS) {
        const loc = page.locator(sel).first();
        if (await loc.isVisible().catch(() => false)) { box = loc; break; }
      }
    }
  }
  if (box) {
    out.found = true;
    await box.click({ timeout: 5000 }).catch(() => {});
    await box.fill(term);
    await box.press('Enter');
    out.typed = true;
    await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});
    await page.waitForTimeout(2500);
  }
  out.url = page.url();
  out.results = await page.locator('article, .product, .post, .search-result, li.item').count().catch(() => 0);
} catch (e) {
  out.error = String(e.message || e);
}
// CDP متصل را قطع می‌کنیم بدون بستن Chrome گوشی
try { await browser?.close(); } catch {}
console.log(JSON.stringify(out));
process.exit(0);

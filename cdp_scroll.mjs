// cdp_scroll.mjs - اسکرول صفحه Chrome گوشی از طریق DevTools (وقتی swipe لمسی روی سایت اثر ندارد)
// استفاده: node cdp_scroll.mjs <port> <درصد-ارتفاع-صفحه>
// خروجی: JSON {y, h, vh, moved, at_end}
import { chromium } from 'playwright';

process.env.NO_PROXY = 'localhost,127.0.0.1,::1';
process.env.no_proxy = 'localhost,127.0.0.1,::1';

const [port, pct] = process.argv.slice(2);
const out = { moved: false, at_end: false };
let browser;
try {
  browser = await chromium.connectOverCDP(`http://localhost:${port}`, { timeout: 15000 });
  const page = browser.contexts().flatMap(c => c.pages()).filter(p => /^https?:/.test(p.url())).pop();
  if (!page) throw new Error('تبی پیدا نشد');
  const before = await page.evaluate(() => window.scrollY);
  const r = await page.evaluate((pc) => {
    if (pc === 'top') {
      window.scrollTo({ top: 0, behavior: 'instant' });
    } else {
      window.scrollBy({ top: Math.round(innerHeight * (Number(pc) || 70) / 100), behavior: 'instant' });
    }
    return { y: window.scrollY, h: document.documentElement.scrollHeight, vh: innerHeight };
  }, pct);
  await page.waitForTimeout(600);
  Object.assign(out, r, { moved: r.y > before, at_end: r.y + r.vh >= r.h - 2 });
} catch (e) {
  out.error = String(e.message || e);
}
try { await browser?.close(); } catch {}
console.log(JSON.stringify(out));
process.exit(0);

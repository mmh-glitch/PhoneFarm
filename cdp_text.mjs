// cdp_text.mjs - متن صفحه‌ی باز در Chrome گوشی را می‌خواند (برای خواندن آی‌پی از صفحه‌ی ipwho.is)
// استفاده: node cdp_text.mjs <port>      خروجی: JSON {url, text}
import { chromium } from 'playwright';

process.env.NO_PROXY = 'localhost,127.0.0.1,::1';
process.env.no_proxy = 'localhost,127.0.0.1,::1';

const [port] = process.argv.slice(2);
const out = { url: '', text: '' };
let browser;
try {
  browser = await chromium.connectOverCDP(`http://localhost:${port}`, { timeout: 15000 });
  const page = browser.contexts().flatMap(c => c.pages()).filter(p => /^https?:/.test(p.url())).pop();
  if (!page) throw new Error('تبی پیدا نشد');
  await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});
  out.url = page.url();
  out.text = (await page.evaluate(() => document.body?.innerText || '')).slice(0, 3000);
} catch (e) {
  out.error = String(e.message || e);
}
try { await browser?.close(); } catch {}
console.log(JSON.stringify(out));
process.exit(0);

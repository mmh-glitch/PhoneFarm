// cdp_ua.mjs - تنظیم استاندارد User-Agent موبایل در نشست تست CDP (و باز کردن اختیاری URL با همان User-Agent)
// استفاده: node cdp_ua.mjs <port> <modelCode> [url]
import { chromium } from 'playwright';

process.env.NO_PROXY = 'localhost,127.0.0.1,::1';
process.env.no_proxy = 'localhost,127.0.0.1,::1';

const [, , port, modelCode = 'SM-S938B', targetUrl = ''] = process.argv;
if (!port) process.exit(1);

const ua = `Mozilla/5.0 (Linux; Android 14; ${modelCode}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36`;

let browser;
try {
  browser = await chromium.connectOverCDP(`http://localhost:${port}`, { timeout: 15000 });
  const pages = browser.contexts().flatMap((c) => c.pages());
  const page = pages.filter((p) => /^https?:/.test(p.url())).pop() ?? pages[0];
  if (!page) throw new Error('تبی در Chrome پیدا نشد');

  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setUserAgentOverride', {
    userAgent: ua,
    platform: 'Linux armv8l',
    userAgentMetadata: {
      brands: [
        { brand: 'Google Chrome', version: '131' },
        { brand: 'Chromium', version: '131' },
        { brand: 'Not_A Brand', version: '24' },
      ],
      fullVersionList: [
        { brand: 'Google Chrome', version: '131.0.6778.200' },
        { brand: 'Chromium', version: '131.0.6778.200' },
        { brand: 'Not_A Brand', version: '24.0.0.0' },
      ],
      platform: 'Android',
      platformVersion: '14.0.0',
      architecture: '',
      model: modelCode,
      mobile: true,
    },
  });

  if (targetUrl) {
    await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 35000 });
    await page.waitForTimeout(2000);
  }
  const seenUa = await page.evaluate(() => navigator.userAgent).catch(() => ua);
  await browser.close();
  console.log(JSON.stringify({ ok: true, model: modelCode, url: page.url(), userAgent: seenUa }));
} catch (e) {
  try { await browser?.close(); } catch {}
  console.log(JSON.stringify({ ok: false, error: String(e.message || e) }));
  process.exit(1);
}

// cdp_ads.mjs - شناسایی تبلیغات (Sponsored / آگهی) در صفحه نتایج گوگل روی Chrome گوشی (فقط خواندن)
// استفاده: node cdp_ads.mjs <port>
// خروجی: JSON {url, blocked, ads:[{pos,title,link,label}], organic}
import { chromium } from 'playwright';

process.env.NO_PROXY = 'localhost,127.0.0.1,::1';
process.env.no_proxy = 'localhost,127.0.0.1,::1';

const [port] = process.argv.slice(2);
const out = { url: '', blocked: false, ads: [], organic: 0 };
let browser;
try {
  browser = await chromium.connectOverCDP(`http://localhost:${port}`, { timeout: 15000 });
  const page = browser.contexts().flatMap(c => c.pages()).filter(p => /^https?:/.test(p.url())).pop();
  if (!page) throw new Error('تبی پیدا نشد');
  out.url = page.url();
  const r = await page.evaluate(() => {
    const txt = document.body?.innerText || '';
    const blocked = /\/sorry\/|unusual traffic|ترافیک غیرعادی|recaptcha/i.test(location.href + ' ' + txt.slice(0, 2000));
    const LABELS = /^(sponsored|ad|ads|advertisement|حمایت\s?شده|آگهی|تبلیغ(ات)?|اعلان|patrocinado|anuncio)$/i;
    const found = [];
    const seen = new Set();
    const add = (el, label, pos) => {
      const a = el.matches?.('a[href]') ? el : el.querySelector('a[href]');
      const h = el.querySelector('[role=heading], h3');
      const title = (h?.innerText || a?.innerText || '').trim().split('\n')[0];
      const link = a?.getAttribute('data-pcu') || a?.href || '';
      const key = title + link;
      if (!title || seen.has(key)) return;
      seen.add(key);
      found.push({ pos, title: title.slice(0, 120), link: link.slice(0, 160), label });
    };
    // 1) کانتینرهای شناخته‌شده تبلیغات
    document.querySelectorAll('#tads [data-text-ad], #tads .uEierd, #tads > div > div, [data-text-ad]').forEach(el => add(el, 'top-ad', 'top'));
    document.querySelectorAll('#tadsb [data-text-ad], #tadsb .uEierd, #tadsb > div > div').forEach(el => add(el, 'bottom-ad', 'bottom'));
    // 2) برچسب متنی «Sponsored/آگهی/…» کنار هر نتیجه
    document.querySelectorAll('span, div').forEach(el => {
      if (el.children.length === 0 && LABELS.test((el.textContent || '').trim())) {
        const block = el.closest('[data-text-ad], .uEierd, [data-hveid], .MjjYud, li, div.g') || el.parentElement?.parentElement;
        if (block) add(block, (el.textContent || '').trim(), 'labelled');
      }
    });
    const organic = document.querySelectorAll('#search .g, #rso .MjjYud, #rso div[data-hveid] h3').length;
    return { blocked, found, organic };
  });
  out.blocked = r.blocked;
  out.ads = r.found;
  out.organic = r.organic;
} catch (e) {
  out.error = String(e.message || e);
}
try { await browser?.close(); } catch {}
console.log(JSON.stringify(out));
process.exit(0);

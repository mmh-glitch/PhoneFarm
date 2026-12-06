// PhoneFarm - بررسی هم‌زمان سایت روی چند گوشی مجازی
// استفاده:
//   node check.mjs https://example.com [https://other.com ...] [--search "باتری"] [--devices "iPhone 12,Pixel 7"] [--senior]
import { chromium, webkit, devices } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const flag = (n) => { const i = args.indexOf(n); if (i < 0) return null; const v = args[i + 1]; args.splice(i, 2); return v; };
const search = flag('--search');
const devArg = flag('--devices');
const senior = args.includes('--senior'); if (senior) args.splice(args.indexOf('--senior'), 1);
const urls = args.filter((a) => /^https?:\/\//.test(a));
if (!urls.length) { console.log('لینک بدهید: node check.mjs https://site.com --search "کلمه"'); process.exit(1); }

const DEFAULT = ['iPhone 12', 'iPhone SE', 'Pixel 7', 'Galaxy S9+', 'Galaxy Tab S4', 'iPad Mini'];
const names = devArg ? devArg.split(',').map((s) => s.trim()) : DEFAULT;
const profiles = names.map((n) => ({ name: n, p: devices[n] })).filter((d) => d.p || console.warn('دستگاه ناشناس:', n));

const outDir = path.join('reports', new Date().toISOString().replace(/[:.]/g, '-'));
fs.mkdirSync(outDir, { recursive: true });
const slug = (s) => s.replace(/[^a-z0-9]+/gi, '_');

async function audit(page) {
  return page.evaluate((senior) => {
    const vw = innerWidth;
    const vh = innerHeight;
    const hasViewportMeta = !!document.querySelector('meta[name=viewport]');
    const overflowX = document.documentElement.scrollWidth > vw + 2;
    const clickable = [...document.querySelectorAll('a,button,input:not([type=hidden]),select,textarea,[role=button]')]
      .filter((e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && r.right > 0 && r.left < vw && s.visibility !== 'hidden' && s.display !== 'none'; });
    const min = senior ? 48 : 44;
    const smallTargets = clickable.filter((e) => { const r = e.getBoundingClientRect(); return r.width < min || r.height < min; }).length;
    const texts = [...document.querySelectorAll('p,li,a,span,td,label,button')].filter((e) => e.childNodes.length && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
    const minFont = senior ? 18 : 14;
    const smallText = texts.filter((e) => parseFloat(getComputedStyle(e).fontSize) < minFont).length;
    const noAlt = [...document.images].filter((i) => !i.hasAttribute('alt')).length;
    const noLazy = [...document.images].filter((i) => (i.getBoundingClientRect().top + scrollY) > vh * 1.2 && i.getAttribute('loading') !== 'lazy' && !i.dataset.src && !i.dataset.lazySrc).length;
    return { hasViewportMeta, overflowX, clickable: clickable.length, smallTargets, smallText, noAlt, noLazy, title: document.title,
      h1: document.querySelectorAll('h1').length, metaDesc: !!document.querySelector('meta[name=description]') };
  }, senior);
}

async function runOne(browsers, url, d) {
  const engine = d.p.defaultBrowserType === 'webkit' ? 'webkit' : 'chromium';
  let ctx = await browsers[engine].newContext({ ...d.p, locale: 'fa-IR' });
  let page = await ctx.newPage();
  const errors = [], failed = [];
  const attachListeners = (pg) => {
    pg.on('console', (m) => m.type() === 'error' && errors.push(m.text().slice(0, 160)));
    pg.on('pageerror', (e) => errors.push('JS: ' + e.message.slice(0, 160)));
    pg.on('requestfailed', (r) => failed.push(r.url().slice(0, 120)));
    pg.on('response', (r) => r.status() >= 400 && failed.push(`${r.status()} ${r.url().slice(0, 110)}`));
  };
  attachListeners(page);
  const res = { device: d.name, engine, url, ok: false, sslWarn: false };
  try {
    const t0 = Date.now();
    let resp;
    try {
      resp = await page.goto(url, { waitUntil: 'load', timeout: 45000 });
    } catch (navErr) {
      if (/SSL peer certificate/i.test(navErr.message)) {
        res.sslWarn = true;
        await ctx.close();
        errors.length = 0; failed.length = 0;
        ctx = await browsers[engine].newContext({ ...d.p, locale: 'fa-IR', ignoreHTTPSErrors: true });
        page = await ctx.newPage();
        attachListeners(page);
        resp = await page.goto(url, { waitUntil: 'load', timeout: 45000 });
      } else {
        throw navErr;
      }
    }
    res.status = resp?.status(); res.loadMs = Date.now() - t0; res.ok = true;
    res.audit = await audit(page);
    const uObj = new URL(url);
    const urlKey = slug(uObj.host + (uObj.pathname === '/' ? '_home' : uObj.pathname));
    res.shot = `${urlKey}_${slug(d.name)}.png`;
    await page.screenshot({ path: path.join(outDir, res.shot), fullPage: false });
    if (search) {
      const box = page.locator('input[type=search], input[name=s], input[name=q], input[name=search], input[placeholder*="جست"], input[placeholder*="search" i]').first();
      if (await box.count()) {
        try {
          await box.fill(search); await box.press('Enter');
          await page.waitForLoadState('load', { timeout: 20000 }).catch(() => {});
          res.search = { found: true, finalUrl: page.url(), results: await page.locator('article, .product, .post, li.product, .search-result').count() };
          res.searchShot = res.shot.replace('.png', '_search.png');
          await page.screenshot({ path: path.join(outDir, res.searchShot) });
        } catch (e) { res.search = { found: true, error: e.message.slice(0, 100) }; }
      } else res.search = { found: false };
    }
  } catch (e) { res.error = e.message.split('\n')[0]; }
  res.errors = [...new Set(errors)].slice(0, 5); res.failed = [...new Set(failed)].slice(0, 5);
  await ctx.close();
  return res;
}

const browsers = { chromium: await chromium.launch(), webkit: await webkit.launch() };
const jobs = urls.flatMap((u) => profiles.map((d) => ({ u, d })));
const results = [];
const CONC = 3;
await Promise.all(Array.from({ length: CONC }, async () => {
  while (jobs.length) { const j = jobs.shift(); const r = await runOne(browsers, j.u, j.d); results.push(r); console.log(r.ok ? '✔' : '✘', j.d.name, j.u, r.loadMs ? r.loadMs + 'ms' : r.error); }
}));
await browsers.chromium.close(); await browsers.webkit.close();

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const badge = (bad, txt) => `<span class="b ${bad ? 'bad' : 'good'}">${esc(txt)}</span>`;
const cards = results.sort((a, b) => a.url.localeCompare(b.url) || a.device.localeCompare(b.device)).map((r) => {
  if (!r.ok) return `<div class="c"><h3>${esc(r.device)}</h3><p>${esc(r.url)}</p>${badge(1, 'خطا: ' + r.error)}</div>`;
  const a = r.audit;
  return `<div class="c"><h3>${esc(r.device)} <small>${r.engine}</small></h3><p>${esc(r.url)}</p>
  <img src="${r.shot}">${r.searchShot ? `<img src="${r.searchShot}">` : ''}
  <div>${badge(r.status >= 400, 'HTTP ' + r.status)} ${r.sslWarn ? badge(true, 'هشدار زنجیره SSL در WebKit') : ''} ${badge(r.loadMs > 4000, r.loadMs + 'ms')} ${badge(!a.hasViewportMeta, 'viewport')}
  ${badge(a.overflowX, a.overflowX ? 'اسکرول افقی' : 'بدون اسکرول افقی')} ${badge(a.smallTargets > 0, a.smallTargets + ' دکمه کوچک')}
  ${badge(a.smallText > 0, a.smallText + ' متن ریز')} ${badge(a.noAlt > 0, a.noAlt + ' تصویر بدون alt')} ${badge(a.noLazy > 0, a.noLazy + ' تصویر بدون lazy')} ${badge(a.h1 !== 1, 'h1×' + a.h1)} ${badge(!a.metaDesc, 'meta desc')}
  ${r.search ? badge(!r.search.found || r.search.error, r.search.found ? `جست‌وجو: ${r.search.results ?? '?'} نتیجه` : 'کادر جست‌وجو پیدا نشد') : ''}</div>
  ${r.errors.length ? `<details><summary>${r.errors.length} خطای کنسول</summary><pre>${esc(r.errors.join('\n'))}</pre></details>` : ''}
  ${r.failed.length ? `<details><summary>${r.failed.length} درخواست ناموفق</summary><pre>${esc(r.failed.join('\n'))}</pre></details>` : ''}</div>`;
}).join('');
fs.writeFileSync(path.join(outDir, 'index.html'), `<!doctype html><meta charset=utf-8><title>PhoneFarm</title><body dir=rtl><style>
body{font-family:Tahoma,sans-serif;background:#f4f5f7;margin:20px}.g{display:flex;flex-wrap:wrap;gap:14px}.c{background:#fff;border-radius:10px;padding:12px;width:300px;box-shadow:0 1px 4px #0002}
img{width:100%;border:1px solid #ddd;margin:4px 0}.b{display:inline-block;padding:2px 8px;border-radius:10px;font-size:12px;margin:2px;color:#fff}.good{background:#2a9d4a}.bad{background:#d33}
p{font-size:11px;direction:ltr;word-break:break-all}pre{direction:ltr;font-size:11px;white-space:pre-wrap}</style>
<h1>گزارش PhoneFarm ${senior ? '(حالت سالمندان)' : ''}</h1><div class=g>${cards}</div>`);
console.log('\nگزارش:', path.resolve(outDir, 'index.html'));

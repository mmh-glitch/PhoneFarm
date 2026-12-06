// cdp_form.mjs - پر کردن فرم فارسی/یونیکد و ممیزی ریسپانسیو/Lazy-load در Chrome امولاتور از طریق CDP
// بدون ارسال فرم (مگر submit=true صراحتاً داده شود) و با نادیده‌گرفتن فیلدهای مخفی/Honeypot خارج از صفحه.
// استفاده: node cdp_form.mjs <port> <jsonPayload>
import { chromium } from 'playwright';

process.env.NO_PROXY = 'localhost,127.0.0.1,::1';
process.env.no_proxy = 'localhost,127.0.0.1,::1';

const [, , port, rawPayload = '{}'] = process.argv;
if (!port) process.exit(1);
const cfg = JSON.parse(rawPayload);

const NAME_SELECTORS = cfg.nameSel ? [cfg.nameSel] : [
  'input[name*=name i]', 'input[id*=name i]', 'input[autocomplete=name]',
  "input[placeholder*='نام']", 'input[placeholder*=name i]',
];
const DOB_SELECTORS = cfg.dobSel ? [cfg.dobSel] : [
  'input[type=date]', 'input[name*=birth i]', 'input[id*=birth i]',
  'input[name*=dob i]', 'input[autocomplete=bday]', "input[placeholder*='تولد']",
];

let browser;
const out = { ok: false, form: {}, audit: null };
try {
  browser = await chromium.connectOverCDP(`http://localhost:${port}`, { timeout: 15000 });
  const pages = browser.contexts().flatMap((c) => c.pages());
  const page = pages.filter((p) => /^https?:/.test(p.url())).pop() ?? pages[0];
  if (!page) throw new Error('هیچ تبی در Chrome پیدا نشد');

  if (cfg.modelCode) {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Emulation.setUserAgentOverride', {
      userAgent: `Mozilla/5.0 (Linux; Android 14; ${cfg.modelCode}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36`,
      platform: 'Linux armv8l',
    }).catch(() => {});
  }

  await page.waitForLoadState('domcontentloaded', { timeout: 15000 }).catch(() => {});

  async function findOnScreen(selectors) {
    for (const sel of selectors) {
      const loc = page.locator(sel);
      const count = await loc.count().catch(() => 0);
      for (let i = 0; i < count; i++) {
        const el = loc.nth(i);
        const ok = await el.evaluate((node) => {
          const r = node.getBoundingClientRect();
          const s = getComputedStyle(node);
          // حذف فیلدهای مخفی یا Honeypot خارج از کادر دید افقی
          return r.width > 10 && r.height > 10 && s.visibility !== 'hidden' && s.display !== 'none' && r.right > 0 && r.left < window.innerWidth + 50;
        }).catch(() => false);
        if (ok) return el;
      }
    }
    return null;
  }

  // ۱) نام کامل (پشتیبانی کامل فارسی/یونیکد)
  if (cfg.fullName) {
    const nameEl = await findOnScreen(NAME_SELECTORS);
    if (nameEl) {
      await nameEl.scrollIntoViewIfNeeded().catch(() => {});
      await nameEl.fill(cfg.fullName);
      out.form.name = 'ok (CDP)';
    } else {
      out.form.name = 'فیلد پیدا نشد';
    }
  }

  // ۲) تاریخ تولد
  if (cfg.birthDate) {
    const dobEl = await findOnScreen(DOB_SELECTORS);
    if (dobEl) {
      await dobEl.scrollIntoViewIfNeeded().catch(() => {});
      await dobEl.fill(cfg.birthDate).catch(async () => {
        await dobEl.evaluate((el, v) => {
          el.value = v;
          el.dispatchEvent(new Event('input', { bubbles: true }));
          el.dispatchEvent(new Event('change', { bubbles: true }));
        }, cfg.birthDate);
      });
      out.form.dob = 'ok (CDP)';
    } else {
      out.form.dob = 'فیلد پیدا نشد';
    }
  }

  // ۳) جنسیت
  if (cfg.gender) {
    const g = String(cfg.gender).toLowerCase();
    const gWords = g === 'female' ? ['female', 'woman', 'زن', 'خانم'] : ['male', 'man', 'مرد', 'آقا'];
    const gSel = cfg.genderSel ? [cfg.genderSel] : [
      `input[type=radio][value='${g}' i]`, 'select[name*=gender i]', 'select[id*=gender i]', 'select[name*=sex i]',
    ];
    const gEl = await findOnScreen(gSel);
    if (gEl) {
      const tag = await gEl.evaluate((n) => n.tagName.toLowerCase());
      if (tag === 'select') {
        await gEl.evaluate((selNode, words) => {
          for (const opt of selNode.options) {
            const t = (opt.value + ' ' + opt.text).toLowerCase();
            if (words.some((w) => t.includes(w))) {
              selNode.value = opt.value;
              selNode.dispatchEvent(new Event('change', { bubbles: true }));
              break;
            }
          }
        }, gWords);
      } else {
        await gEl.click().catch(() => {});
      }
      out.form.gender = 'ok (CDP)';
    } else {
      out.form.gender = 'گزینه پیدا نشد';
    }
  }

  // ۴) ارسال اختیاری فرم (فقط اگر صراحتاً درخواست شده باشد)
  if (cfg.submit && cfg.submitSel) {
    const subEl = await findOnScreen([cfg.submitSel]);
    if (subEl) {
      await subEl.click();
      out.form.submit = 'ok (CDP)';
    } else {
      out.form.submit = 'دکمه پیدا نشد';
    }
  }

  // ۵) ممیزی QA صفحه موبایل (اسکرول افقی، دکمه‌های کوچک درون صفحه، تصاویر بدون lazy-load در پایین صفحه)
  out.audit = await page.evaluate(() => {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const inViewX = (r) => r.width > 0 && r.height > 0 && r.right > 0 && r.left < vw;
    const clickable = [...document.querySelectorAll('a,button,input:not([type=hidden]),select,textarea,[role=button]')]
      .filter((e) => {
        const r = e.getBoundingClientRect();
        const s = getComputedStyle(e);
        return inViewX(r) && s.visibility !== 'hidden' && s.display !== 'none';
      });
    const smallTargets = clickable.filter((e) => {
      const r = e.getBoundingClientRect();
      return r.width < 44 || r.height < 44;
    });
    const imgs = [...document.images];
    const belowFoldWithoutLazy = imgs.filter((i) => {
      const r = i.getBoundingClientRect();
      return (r.top + window.scrollY) > vh * 1.2 && i.getAttribute('loading') !== 'lazy' && !i.dataset.src && !i.dataset.lazySrc;
    }).length;
    const honeypots = [...document.querySelectorAll('input,textarea')].filter((e) => {
      const r = e.getBoundingClientRect();
      return r.right <= 0 && e.type !== 'hidden';
    }).length;
    return {
      url: location.href,
      title: document.title,
      viewport: `${vw}x${vh}`,
      scrollHeight: document.documentElement.scrollHeight,
      overflowX: document.documentElement.scrollWidth > vw + 2,
      clickableCount: clickable.length,
      smallTargetsCount: smallTargets.length,
      smallTargetsSample: smallTargets.slice(0, 5).map((e) => ({
        tag: e.tagName.toLowerCase(),
        name: e.getAttribute('name') || e.id || (e.innerText || '').trim().slice(0, 25),
        size: `${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`,
      })),
      totalImages: imgs.length,
      lazyAttrImages: imgs.filter((i) => i.getAttribute('loading') === 'lazy' || i.dataset.src || i.dataset.lazySrc).length,
      belowFoldNoLazy: belowFoldWithoutLazy,
      offscreenInputsIgnored: honeypots,
      userAgent: navigator.userAgent,
    };
  });

  out.ok = true;
} catch (e) {
  out.error = String(e.message || e);
}
try { await browser?.close(); } catch {}
console.log(JSON.stringify(out));
process.exit(0);

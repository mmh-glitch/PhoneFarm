#!/usr/bin/env python3
r"""
apply_profiles.py - اعمال پروفایل‌های JSON روی دستگاه‌های ADB و پر کردن فرم تست.

برای QA/تست محلی‌سازی سایت خودتان یا مشتری (با اجازه) ساخته شده است.
- هر دستگاه، به نوبت، یک پروفایل می‌گیرد (round-robin).
- timezone و locale با adb shell ست می‌شود.
- URL در Chrome دستگاه باز می‌شود و فیلدهای نام / تاریخ تولد / جنسیت پر می‌شوند.
- پیش‌فرض: فرم SUBMIT نمی‌شود (فقط پر می‌شود + اسکرین‌شات). برای ارسال: --submit
- فرم فقط با name / birth_date / gender / locale / timezone پر می‌شود.
- --scroll : اسکرول مرحله‌ای (--scroll-steps/--scroll-delay/--scroll-pct) و بررسی لود محتوا + اسکرین‌شات هر گام.
- بدون --url (فقط --keywords): جستجوی گوگل + اسکرول + شناسایی تبلیغات (Sponsored/آگهی) با cdp_ads.mjs.
- --keywords "عبارت۱,عبارت۲" : بدون پروفایل/فرم/locale؛ مستقیم روی --url جستجو + اسکرول (--no-scroll: بدون اسکرول).
  عبارت غیر ASCII (فارسی) از طریق DevTools Chrome + Playwright (cdp_type.mjs) تایپ می‌شود؛ نیاز به Node و npm i.
- --search-interests : جستجوی داخلی سایت با keywordهای interests پروفایل (--max-interests).
- لاگ JSON در reports\profiles\log_*.json ذخیره می‌شود.

مثال:
  python apply_profiles.py --profiles "profiles (1).json" --url https://x.com --scroll --scroll-delay 1-3 --search-interests
  python apply_profiles.py --profiles "profiles (1).json" --url https://staging.example.com/signup
  python apply_profiles.py --profiles profiles.json --url https://x.com/form --method appium --count 3
  python apply_profiles.py --profiles profiles.json --list          # فقط نمایش دستگاه‌ها
  python apply_profiles.py --profiles profiles.json --url ... --dry-run

روش‌ها:
  adb    : فقط adb (uiautomator + input). متن غیر ASCII (فارسی/ژاپنی) را نمی‌تواند تایپ کند.
  appium : نیاز به: pip install Appium-Python-Client  و سرور Appium (پیش‌فرض http://127.0.0.1:4723)
           با --allow-insecure chromedriver_autodownload. یونیکد کامل پشتیبانی می‌شود.
  auto   : اگر Appium نصب و سرور بالا بود appium، وگرنه adb.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

DEFAULT_ADB = Path(os.environ.get("LOCALAPPDATA", "")) / "PhoneFarmPro" / "scrcpy-win64-v3.3.4" / "adb.exe"
ADB = os.environ.get("ADB") or (str(DEFAULT_ADB) if DEFAULT_ADB.exists() else "adb")
SHOTS = Path(__file__).parent / "reports" / "profiles"

KW_NAME = ["name", "نام", "お名前", "氏名", "nombre", "nom", "naam", "isim", "ad soyad", "imię"]
KW_DOB = ["birth", "dob", "تولد", "生年月日", "nacimiento", "naissance", "geboorte", "doğum", "geburt", "urodz"]
GENDER_WORDS = {
    "male": ["male", "man", "مرد", "男", "hombre", "homme", "man", "erkek", "männlich", "mężczyzna", "masculino", "maschio", "uomo"],
    "female": ["female", "woman", "زن", "女", "mujer", "femme", "vrouw", "kadın", "weiblich", "kobieta", "feminino", "femmina", "donna"],
}


# ---------------------------------------------------------------- ADB helpers
def adb(*args, serial=None, check=False, timeout=30):
    cmd = [ADB] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} -> {r.stderr.strip() or r.stdout.strip()}")
    return (r.stdout or "").strip()


def shell(serial, cmd, **kw):
    return adb("shell", cmd, serial=serial, **kw)


def list_devices():
    out = adb("devices")
    devs = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            devs.append(parts[0])
    return devs


# ---------------------------------------------------------------- profiles
def load_profiles(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    need = {"full_name", "birth_date", "gender", "locale", "timezone"}
    ok = []
    for p in data:
        if need <= p.keys():
            ok.append(p)
        else:
            print(f"[warn] پروفایل ناقص نادیده گرفته شد: {p.get('id')}")
    return ok


def split_names(full):
    """ژاپنی در فایل «نام خانوادگی/نام» با فاصله است؛ فقط برای نمایش، فیلد کامل پر می‌شود."""
    return full.strip()


# ---------------------------------------------------------------- پروفایل‌های استفاده‌شده (--next)
USED_FILE = Path(__file__).parent / "used_profiles.json"


def load_used():
    try:
        return json.loads(USED_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def mark_used(p, ip_info=None, avd_name=None):
    used = load_used()
    d = p.get("device") or {}
    entry = {"name": p.get("full_name"), "phone": f"{d.get('brand', '')} {d.get('model', '')}".strip(),
             "ip": (ip_info or {}).get("ip"), "isp": (ip_info or {}).get("isp"),
             "at": datetime.now().isoformat(timespec="seconds")}
    if avd_name:
        entry["avd"] = avd_name
    used[p["id"]] = entry
    USED_FILE.write_text(json.dumps(used, ensure_ascii=False, indent=2), encoding="utf-8")


def fresh_phone(serial):
    """گوشی «تازه»: داده‌های Chrome (کوکی، تاریخچه، تب‌ها) پاک می‌شود تا هیچ اثری از پروفایل قبلی نماند."""
    shell(serial, "am force-stop com.android.chrome")
    shell(serial, "pm clear com.android.chrome >/dev/null 2>&1")
    # Chrome را باز کن و تا بسته‌شدن همه‌ی دیالوگ‌های اولین اجرا صبر کن (تا ۴۵ ثانیه)
    shell(serial, "am start -a android.intent.action.VIEW -d about:blank -p com.android.chrome")
    t0 = time.time()
    quiet = 0
    while time.time() - t0 < 45:
        time.sleep(2)
        try:
            nodes = dump_nodes(serial)
        except Exception:
            continue
        btn = next((n for n in nodes if not n["edit"] and (any(i in n["label"] for i in FIRST_RUN_IDS)
                                                           or any(n["label"].strip().startswith(b) for b in FIRST_RUN_BTNS))), None)
        if btn:
            tap(serial, btn)
            quiet = 0
            time.sleep(3)
        elif any("url_bar" in n["label"] or "toolbar" in n["label"] for n in nodes):
            quiet += 1
            if quiet >= 2:  # نوار آدرس دیده شد = Chrome آماده است
                return
        else:
            quiet = 0


# ---------------------------------------------------------------- تعویض آی‌پی با گوشی واقعی (حالت هواپیما)
def find_real_phone(preferred=None):
    if preferred:
        return preferred
    return next((d for d in list_devices() if not d.startswith("emulator-")), None)


def phone_net_state(phone):
    """آدرس‌های اینترفیس‌های شبکه‌ی گوشی (داده‌ی موبایل و USB tethering)؛ برای تشخیص قطع/وصل شدن."""
    out = shell(phone, "ip -4 addr")
    mobile = re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/\d+ .*scope global (?:seth_|rmnet|ccmni)\S*", out)
    usb = re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/\d+ .*scope global (?:usb|rndis)\S*", out)
    return {"mobile": mobile[0] if mobile else None, "usb": usb[0] if usb else None}


def rotate_ip(phone, method="airplane", off_seconds=8, wait_back=120):
    """گوشی واقعی را چند ثانیه روی حالت هواپیما می‌برد و برمی‌گرداند (یا داده‌ی موبایل را خاموش/روشن می‌کند)
    تا اپراتور آی‌پی جدید بدهد. برمی‌گرداند: (موفق؟, آدرس داخلی قبل, بعد)."""
    before = phone_net_state(phone)
    print(f"  🔄 تعویض آی‌پی: {method} ({off_seconds} ثانیه) — آدرس موبایل قبل: {before['mobile']}")
    used_method = method
    if method == "airplane":
        shell(phone, "cmd connectivity airplane-mode enable")
        time.sleep(1.5)
        if shell(phone, "settings get global airplane_mode_on").strip() != "1":
            print("  ⚠ حالت هواپیما با adb روشن نشد (در شیائومی «USB debugging (Security settings)» را روشن کنید)؛ "
                  "از قطع/وصل داده‌ی موبایل استفاده می‌شود.")
            used_method = "data"
            shell(phone, "svc data disable")
    else:
        shell(phone, "svc data disable")
    time.sleep(off_seconds)
    if used_method == "airplane":
        shell(phone, "cmd connectivity airplane-mode disable")
    else:
        shell(phone, "svc data enable")
    # صبر تا اتصال موبایل و USB tethering برگردد
    t0 = time.time()
    tried_usb = False
    while time.time() - t0 < wait_back:
        time.sleep(3)
        try:
            st = phone_net_state(phone)
        except Exception:
            continue  # adb لحظه‌ای قطع شده
        if st["mobile"] and st["usb"]:
            changed = st["mobile"] != before["mobile"]
            print(f"  ✔ اتصال برگشت؛ آدرس موبایل بعد: {st['mobile']} ({'تغییر کرد' if changed else 'همان قبلی'})")
            time.sleep(4)
            return True, before["mobile"], st["mobile"]
        if st["mobile"] and not st["usb"] and not tried_usb and time.time() - t0 > 25:
            tried_usb = True
            print("  ⚠ USB tethering قطع شده؛ تلاش برای روشن‌کردن دوباره (اگر نشد، در گوشی دستی روشن کنید)…")
            shell(phone, "svc usb setFunctions rndis,adb")
    print("  ✖ اتصال گوشی در مهلت مقرر برنگشت.")
    try:
        return False, before["mobile"], phone_net_state(phone)["mobile"]
    except Exception:
        return False, before["mobile"], None


def cdp_forward(serial):
    """فوروارد پورت آزاد ویندوز به سوکت DevTools کروم (بدون برخورد با بازه‌های رزروشده WinNAT/10013)."""
    for line in adb("forward", "--list", serial=serial).splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0] == serial and parts[2] == "localabstract:chrome_devtools_remote" and parts[1].startswith("tcp:"):
            return int(parts[1].split(":", 1)[1])
    out = adb("forward", "tcp:0", "localabstract:chrome_devtools_remote", serial=serial)
    if out.isdigit():
        return int(out)
    import zlib
    port = 19200 + zlib.crc32(serial.encode()) % 500
    adb("forward", f"tcp:{port}", "localabstract:chrome_devtools_remote", serial=serial, check=True)
    return port


def cdp_env():
    env = dict(os.environ)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(k, None)
    env["NO_PROXY"] = "localhost,127.0.0.1,::1"
    env["no_proxy"] = "localhost,127.0.0.1,::1"
    return env


def cdp_page_text(serial):
    port = cdp_forward(serial)
    r = subprocess.run([shutil.which("node") or "node", str(Path(__file__).parent / "cdp_text.mjs"), str(port)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                       cwd=str(Path(__file__).parent), env=cdp_env())
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]).get("text", "")
    except Exception:
        return ""


def emulator_ip(emu, tries=4):
    """آی‌پی بیرونی را از دید خود امولاتور (Chrome داخل آن) می‌خواند: {ip, country, isp}."""
    for _ in range(tries):
        try:
            open_url(emu, "https://ipwho.is/", clear=False)
            time.sleep(3)
            txt = cdp_page_text(emu)
            d = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
            if d.get("ip"):
                conn = d.get("connection") or {}
                return {"ip": d["ip"], "country": d.get("country_code"), "isp": conn.get("isp") or conn.get("org")}
        except Exception:
            pass
        time.sleep(5)
    return None


def acquire_ip(a, emu, phone, used_ips):
    """تا وقتی آی‌پیِ ایرانی و استفاده‌نشده بگیرد، گوشی را به حالت هواپیما می‌برد. None = ناموفق."""
    non_ir = 0
    for attempt in range(1, a.rotate_tries + 1):
        info = emulator_ip(emu)
        if info:
            print(f"  آی‌پی دیده‌شده توسط امولاتور: {info['ip']}  ({info['country']}, {info['isp']})")
            if a.require_iran and info["country"] != "IR":
                non_ir += 1
                print("  ⚠ این آی‌پی ایرانی نیست. احتمالاً ترافیک امولاتور از VPN می‌گذرد (FlClash: قانون "
                      "PROCESS-NAME,qemu-system-x86_64.exe,DIRECT را اضافه کنید و Wi-Fi کامپیوتر را قطع کنید).")
                if non_ir >= 2:
                    return None
            elif info["ip"] in used_ips:
                print("  ⚠ این آی‌پی قبلاً برای پروفایل دیگری استفاده شده؛ تعویض…")
            else:
                return info
        else:
            print("  ⚠ آی‌پی از امولاتور خوانده نشد (اینترنت امولاتور قطع است؟)")
        if attempt < a.rotate_tries:
            rotate_ip(phone, a.rotate_method, a.rotate_off)
    return None


# ---------------------------------------------------------------- مدل گوشی (اندازه صفحه + تراکم)
def set_device(serial, d):
    """اندازه و تراکم صفحه‌ی مدل گوشی را با wm روی امولاتور اعمال می‌کند (بدون نیاز به root)."""
    shell(serial, f"wm size {d['width']}x{d['height']}")
    shell(serial, f"wm density {d['density']}")
    time.sleep(2)
    cur = shell(serial, "wm size").splitlines()[-1]
    return f"{d['width']}x{d['height']}" in cur, cur


def reset_device(serial):
    shell(serial, "wm size reset")
    shell(serial, "wm density reset")


# ---------------------------------------------------------------- locale / timezone
def set_timezone(serial, tz):
    shell(serial, "settings put global auto_time_zone 0")
    shell(serial, f"cmd time_zone_detector suggest_manual_time_zone --zone_id {tz}")
    cur = shell(serial, "getprop persist.sys.timezone")
    if cur != tz:  # fallback برای نسخه‌های قدیمی‌تر
        shell(serial, f"service call alarm 3 s16 {tz}")
        cur = shell(serial, "getprop persist.sys.timezone")
    if cur != tz:
        # آخرین تلاش با root (امولاتور بدون Play Store)
        adb("root", serial=serial)
        time.sleep(1)
        shell(serial, f"setprop persist.sys.timezone {tz}")
        cur = shell(serial, "getprop persist.sys.timezone")
    return cur == tz, cur


def set_locale(serial, locale):
    tag = locale.replace("_", "-")  # tr_TR -> tr-TR
    lang, _, region = locale.partition("_")
    # 1) Android 13+ ؛ تنظیم زبان اختصاصی Chrome بدون نیاز به root یا ریستارت کل سیستم‌عامل
    shell(serial, f"cmd locale set-app-locales com.android.chrome --locales {tag}")
    app_loc = shell(serial, "cmd locale get-app-locales com.android.chrome")
    if f"[{tag}]" in app_loc or tag.lower() in app_loc.lower():
        return True, f"chrome:{tag}"
    # 2) fallback برای اندروید قدیمی‌تر (نیاز به root)
    adb("root", serial=serial)
    time.sleep(1)
    shell(serial, f"setprop persist.sys.locale {tag}")
    shell(serial, f"setprop persist.sys.language {lang}")
    shell(serial, f"setprop persist.sys.country {region}")
    shell(serial, "settings put system system_locales " + tag)
    shell(serial, "stop; start")
    wait_boot(serial)
    cur = shell(serial, "getprop persist.sys.locale")
    return cur == tag, cur


def wait_boot(serial, timeout=120):
    adb("wait-for-device", serial=serial, timeout=timeout)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if shell(serial, "getprop sys.boot_completed") == "1":
            time.sleep(3)
            return True
        time.sleep(2)
    return False


# ---------------------------------------------------------------- open URL
def open_url(serial, url, clear=True):
    shell(serial, "am force-stop com.android.chrome")
    if clear:
        shell(serial, "pm clear com.android.chrome >/dev/null 2>&1")  # شروع تمیز، بدون دیالوگ‌های قدیمی
    shell(serial, f'am start -a android.intent.action.VIEW -d "{url}" -p com.android.chrome')
    time.sleep(6)
    dismiss_first_run(serial)


FIRST_RUN_IDS = ["signin_fre_dismiss_button", "terms_accept", "negative_button", "button_secondary", "fre_dismiss"]
FIRST_RUN_BTNS = ["use without an account", "accept & continue", "accept and continue", "no thanks", "got it", "skip", "not now"]


def dismiss_first_run(serial, rounds=5):
    """بستن دیالوگ‌های اولین اجرای Chrome (ورود به حساب، حریم خصوصی، اعلان‌ها) تا صفحه هدف دیده شود."""
    for _ in range(rounds):
        try:
            nodes = dump_nodes(serial)
        except Exception:
            return
        btn = next((n for n in nodes if not n["edit"] and (any(n["label"].strip().startswith(b) for b in FIRST_RUN_BTNS) or any(i in n["label"] for i in FIRST_RUN_IDS))), None)
        if not btn:
            return
        tap(serial, btn)
        time.sleep(3)


# ---------------------------------------------------------------- fill via ADB (uiautomator)
def dump_nodes(serial):
    shell(serial, "uiautomator dump /sdcard/ui.xml")
    xml = adb("exec-out", "cat", "/sdcard/ui.xml", serial=serial)
    nodes = []
    for n in ET.fromstring(xml).iter("node"):
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds", ""))
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        label = " ".join(filter(None, [n.get("text"), n.get("content-desc"), n.get("hint"), n.get("resource-id")])).lower()
        nodes.append({"cls": n.get("class", ""), "label": label, "cx": (x1 + x2) // 2, "cy": (y1 + y2) // 2,
                      "edit": "EditText" in n.get("class", "")})
    return nodes


def tap(serial, node):
    shell(serial, f"input tap {node['cx']} {node['cy']}")
    time.sleep(0.6)


def type_ascii(serial, text):
    if not text.isascii():
        return False
    shell(serial, "input text '" + text.replace(" ", "%s").replace("'", "") + "'")
    return True


def fill_adb(serial, p):
    res = {}
    nodes = dump_nodes(serial)
    edits = [n for n in nodes if n["edit"]]

    def find_edit(kws):
        for n in edits:
            if any(k in n["label"] for k in kws):
                return n

    name_n = find_edit(KW_NAME)
    if name_n:
        tap(serial, name_n)
        res["name"] = "ok" if type_ascii(serial, split_names(p["full_name"])) else "skip: متن غیر ASCII (از --method appium استفاده کنید)"
    else:
        res["name"] = "فیلد پیدا نشد"

    dob_n = find_edit(KW_DOB)
    if dob_n:
        tap(serial, dob_n)
        res["dob"] = "ok" if type_ascii(serial, p["birth_date"]) else "skip"
    else:
        res["dob"] = "فیلد پیدا نشد"

    words = GENDER_WORDS.get(p["gender"], [p["gender"]])
    g_n = next((n for n in nodes if not n["edit"] and any(w == n["label"].strip() or w in n["label"].split() for w in words)), None)
    if g_n:
        tap(serial, g_n)
        res["gender"] = "ok"
    else:
        res["gender"] = "گزینه پیدا نشد"
    return res


# ---------------------------------------------------------------- fill via Appium
def appium_available(server):
    try:
        import appium  # noqa: F401
        import urllib.request
        urllib.request.urlopen(server + "/status", timeout=2)
        return True
    except Exception:
        return False


def fill_appium(serial, p, server, sel):
    from appium import webdriver
    from appium.options.android import UiAutomator2Options
    from selenium.webdriver.common.by import By

    opts = UiAutomator2Options()
    opts.udid = serial
    opts.set_capability("browserName", "Chrome")
    opts.set_capability("appium:chromedriverAutodownload", True)
    opts.set_capability("appium:noReset", True)
    drv = webdriver.Remote(server, options=opts)
    res = {}
    try:
        def first(selectors):
            for s in selectors:
                els = drv.find_elements(By.CSS_SELECTOR, s)
                if els:
                    return els[0]

        def set_value(el, val):
            # برای date و input های معمولی؛ رویدادها هم فایر می‌شوند
            drv.execute_script(
                "const e=arguments[0],v=arguments[1];"
                "const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;"
                "s.call(e,v);e.dispatchEvent(new Event('input',{bubbles:true}));"
                "e.dispatchEvent(new Event('change',{bubbles:true}));", el, val)

        name_el = first([sel["name"]] if sel["name"] else
                        ["input[name*=name i]", "input[id*=name i]", "input[autocomplete=name]", "input[placeholder*=name i]"])
        if name_el:
            name_el.clear()
            name_el.send_keys(p["full_name"])  # یونیکد کامل
            res["name"] = "ok"
        else:
            res["name"] = "فیلد پیدا نشد"

        dob_el = first([sel["dob"]] if sel["dob"] else
                       ["input[type=date]", "input[name*=birth i]", "input[id*=birth i]", "input[name*=dob i]", "input[autocomplete=bday]"])
        if dob_el:
            set_value(dob_el, p["birth_date"])
            res["dob"] = "ok"
        else:
            res["dob"] = "فیلد پیدا نشد"

        g = p["gender"]
        g_el = first([sel["gender"]] if sel["gender"] else [
            f"input[type=radio][value='{g}' i]",
            f"input[type=radio][value='{g[0]}' i]",
            f"select[name*=gender i]", f"select[id*=gender i]", f"select[name*=sex i]"])
        if g_el:
            if g_el.tag_name == "select":
                from selenium.webdriver.support.ui import Select
                s = Select(g_el)
                for o in s.options:
                    if o.get_attribute("value").lower() in (g, g[0]) or o.text.lower().strip() in GENDER_WORDS.get(g, []):
                        s.select_by_visible_text(o.text)
                        break
                res["gender"] = "ok"
            else:
                drv.execute_script("arguments[0].click()", g_el)
                res["gender"] = "ok"
        else:
            res["gender"] = "گزینه پیدا نشد"

        if sel["submit"]:
            btn = first([sel["submit"]])
            if btn:
                btn.click()
                res["submit"] = "ok"
            else:
                res["submit"] = "دکمه پیدا نشد"
    finally:
        png = SHOTS / f"{serial.replace(':', '_')}_{datetime.now():%H%M%S}.png"
        try:
            drv.get_screenshot_as_file(str(png))
        except Exception:
            pass
        drv.quit()
    return res


def screenshot(serial, tag):
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = SHOTS / f"{serial.replace(':', '_')}_{tag}.png"
    with open(out, "wb") as f:
        f.write(subprocess.run([ADB, "-s", serial, "exec-out", "screencap", "-p"], capture_output=True).stdout)
    return out


# ---------------------------------------------------------------- scroll test (مرحله ۳-الف)
def parse_delay(text):
    """'1.5' -> ثابت 1.5 ثانیه ؛ '1-3' -> تصادفی بین ۱ تا ۳ ثانیه."""
    try:
        if "-" in text:
            lo, hi = (float(x) for x in text.split("-", 1))
            return (min(lo, hi), max(lo, hi))
        v = float(text)
        return (v, v)
    except ValueError:
        raise argparse.ArgumentTypeError(f"مقدار تأخیر نامعتبر: {text} (نمونه: 1.5 یا 1-3)")


def screen_size(serial):
    m = re.search(r"(\d+)x(\d+)", shell(serial, "wm size").splitlines()[-1] if shell(serial, "wm size") else "")
    return (int(m.group(1)), int(m.group(2))) if m else (1080, 2400)


def page_signature(serial):
    """امضای محتوای قابل‌مشاهده: تعداد نودها + هش متن‌ها (برای تشخیص لود محتوای جدید / رسیدن به انتها)."""
    try:
        shell(serial, "uiautomator dump /sdcard/ui.xml")
        xml = adb("exec-out", "cat", "/sdcard/ui.xml", serial=serial)
        nodes = list(ET.fromstring(xml).iter("node"))
    except Exception:
        return 0, 0
    texts = "|".join((n.get("text") or n.get("content-desc") or "") for n in nodes)
    return len(nodes), hash(texts)


def cdp_scroll(serial, pct):
    """اسکرول از طریق DevTools؛ وقتی swipe لمسی روی سایت اثر ندارد."""
    port = cdp_forward(serial)
    r = subprocess.run([shutil.which("node") or "node", str(Path(__file__).parent / "cdp_scroll.mjs"), str(port), str(pct)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                       cwd=str(Path(__file__).parent), env=cdp_env())
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"moved": False, "at_end": False, "error": (r.stderr or r.stdout or "").strip()[:200]}


def scroll_test(serial, tag, steps, delay, pct):
    """اسکرول مرحله‌ای با swipe؛ در هر گام امضای محتوا و اسکرین‌شات ثبت می‌شود.
    خروجی: دیکشنری شامل گام‌ها، تعداد گام‌هایی که محتوای جدید داشتند و اینکه به انتها رسید یا نه."""
    import random
    w, h = screen_size(serial)
    dist = int(h * pct / 100)
    y1 = int(h * 0.5) + dist // 2
    y2 = y1 - dist
    import hashlib
    prev = page_signature(serial)
    prev_img = hashlib.md5(screenshot(serial, f"{tag}_scroll00").read_bytes()).hexdigest()
    log = {"steps": [], "new_content_steps": 0, "reached_end": False}
    for s in range(1, steps + 1):
        shell(serial, f"input swipe {w // 2} {y1} {w // 2} {y2} 400")
        time.sleep(random.uniform(*delay))
        sig = page_signature(serial)
        shot = screenshot(serial, f"{tag}_scroll{s:02}")
        img = hashlib.md5(shot.read_bytes()).hexdigest()
        scrolled = img != prev_img               # صفحه واقعاً حرکت کرد؟
        via = "swipe"
        cdp_end = False
        if not scrolled:  # swipe اثری نداشت؛ شاید سایت اسکرول لمسی را قفل کرده -> DevTools
            c = cdp_scroll(serial, pct)
            if c.get("moved"):
                via = "devtools"
                time.sleep(3)  # سایت‌های سنگین دیر رسم می‌شوند
                sig = page_signature(serial)
                shot = screenshot(serial, f"{tag}_scroll{s:02}")
                img = hashlib.md5(shot.read_bytes()).hexdigest()
                scrolled = True  # DevTools گزارش داد scrollY جلو رفته
                cdp_end = c.get("at_end", False)
        grew = sig[0] > prev[0]                  # نودهای بیشتر = محتوای تنبل (lazy) لود شده
        changed = sig != prev
        log["steps"].append({"step": s, "nodes": sig[0], "scrolled": scrolled, "content_changed": changed,
                             "lazy_loaded": grew, "shot": str(shot)})
        print(f"  scroll {s}/{steps}: نودها={sig[0]} {('حرکت کرد' + (' (DevTools)' if via == 'devtools' else '')) if scrolled else 'حرکت نکرد'}"
              f"{' | محتوای جدید' if changed else ''}{' (lazy-load)' if grew else ''}")
        if changed or grew:
            log["new_content_steps"] += 1
        if not scrolled:  # swipe اثری نداشت = انتهای صفحه
            log["reached_end"] = True
            print("  به انتهای صفحه رسید؛ پیمایش متوقف شد.")
            break
        if cdp_end:
            log["reached_end"] = True
            print("  به انتهای صفحه رسید؛ پیمایش متوقف شد.")
            break
        prev, prev_img = sig, img
    shell(serial, f"input swipe {w // 2} {int(h * 0.3)} {w // 2} {int(h * 0.8)} 200")  # بازگشت به بالا تا حدی
    return log


# ---------------------------------------------------------------- search by interests (مرحله ۳-ب)
KW_SEARCH = ["search", "جست", "q", "検索", "buscar", "recherch", "suche", "zoek", "ara", "szuk", "cerca", "pesquis"]


def interest_terms(p, limit):
    """keyword های interests به شکل عبارت جستجو (real-estate -> real estate)، بدون تکرار."""
    seen, out = set(), []
    for it in p.get("interests", []):
        kw = it.get("keyword", "").replace("-", " ").replace("_", " ").strip()
        if kw and kw not in seen:
            seen.add(kw)
            out.append(kw)
    return out[:limit]


def search_interests(serial, p, url, tag, limit, delay):
    return search_terms(serial, interest_terms(p, limit), url, tag, delay)


def safe_name(text):
    return re.sub(r'[\\/:*?"<>|\s]+', "_", text)[:40]


def cdp_type(serial, term, sel=None):
    """تایپ + Enter برای متن یونیکد (فارسی و ...) از طریق DevTools Chrome (Playwright) بدون نصب چیزی روی گوشی."""
    port = cdp_forward(serial)
    node = shutil.which("node") or "node"
    cmd = [node, str(Path(__file__).parent / "cdp_type.mjs"), str(port), term] + ([sel] if sel else [])
    term = term.replace("ي", "ی").replace("ك", "ک")  # یِ/کافِ عربی -> فارسی
    cmd[3] = term
    res = {}
    for attempt in range(4):  # Chrome ممکن است هنوز آماده نباشد
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                           cwd=str(Path(__file__).parent), env=cdp_env())
        try:
            res = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            res = {"found": False, "typed": False, "error": (r.stderr or r.stdout or "بدون خروجی").strip()[:300]}
        if not res.get("error"):
            break
        time.sleep(3)
        dismiss_first_run(serial)
    return res


def cdp_ads(serial):
    """شناسایی تبلیغات صفحه نتایج گوگل (فقط خواندن DOM)."""
    port = cdp_forward(serial)
    r = subprocess.run([shutil.which("node") or "node", str(Path(__file__).parent / "cdp_ads.mjs"), str(port)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                       cwd=str(Path(__file__).parent), env=cdp_env())
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"blocked": False, "ads": [], "error": (r.stderr or r.stdout or "").strip()[:200]}


def cdp_set_ua(serial, model_code, url=None):
    """تنظیم استاندارد User-Agent موبایل در نشست تست CDP و بارگذاری اختیاری URL با همان User-Agent."""
    if not model_code:
        return {}
    port = cdp_forward(serial)
    cmd = [shutil.which("node") or "node", str(Path(__file__).parent / "cdp_ua.mjs"), str(port), str(model_code)]
    if url:
        cmd.append(str(url))
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=60, cwd=str(Path(__file__).parent), env=cdp_env())
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"ok": False, "error": (r.stderr or r.stdout or "").strip()[:200]}


def cdp_form_audit(serial, p, sel, model_code=None, do_fill=True):
    """پر کردن فرم فارسی/یونیکد و ممیزی ریسپانسیو/Lazy-load از طریق CDP (بدون ارسال فرم مگر --submit)."""
    port = cdp_forward(serial)
    payload = {
        "modelCode": model_code or "",
        "fullName": split_names(p["full_name"]) if do_fill else "",
        "birthDate": p["birth_date"] if do_fill else "",
        "gender": p["gender"] if do_fill else "",
        "nameSel": sel.get("name"),
        "dobSel": sel.get("dob"),
        "genderSel": sel.get("gender"),
        "submit": bool(sel.get("submit")) if do_fill else False,
        "submitSel": sel.get("submit"),
    }
    r = subprocess.run(
        [shutil.which("node") or "node", str(Path(__file__).parent / "cdp_form.mjs"), str(port), json.dumps(payload, ensure_ascii=False)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=60, cwd=str(Path(__file__).parent), env=cdp_env(),
    )
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"ok": False, "form": {}, "audit": None, "error": (r.stderr or r.stdout or "").strip()[:200]}


def google_check(serial, term, tag, a):
    """کلیدواژه را در گوگل جستجو می‌کند، اسکرین‌شات + اسکرول می‌گیرد و تبلیغات (Sponsored/آگهی) را گزارش می‌کند."""
    from urllib.parse import quote_plus
    term_n = term.replace("ي", "ی").replace("ك", "ک")
    open_url(serial, f"https://www.google.com/search?q={quote_plus(term_n)}&hl=fa", clear=False)
    time.sleep(4)
    r = {"term": term, "engine": "google", "shot": str(screenshot(serial, f"{tag}_google_{safe_name(term)}"))}
    ads = cdp_ads(serial)
    if ads.get("blocked"):
        r.update(blocked=True, ads=[], note="گوگل صفحه تأیید «ربات نیستم/ترافیک غیرعادی» نشان داد؛ دور زده نمی‌شود.")
        print(f"  google «{term}»: ⚠ گوگل صفحه تأیید نشان داد (نتیجه‌ای خوانده نشد)")
        return r
    if a.scroll:
        r["scroll"] = scroll_test(serial, f"{tag}_google", a.scroll_steps, a.scroll_delay, a.scroll_pct)
        more = cdp_ads(serial)  # تبلیغات پایین صفحه بعد از اسکرول
        known = {(x["title"], x["link"]) for x in ads.get("ads", [])}
        ads["ads"] = ads.get("ads", []) + [x for x in more.get("ads", []) if (x["title"], x["link"]) not in known]
    r["ads"] = [x for x in ads.get("ads", []) if x.get("link")]  # عنوان بخش «حامی مالی» لینک ندارد
    r["organic_count"] = ads.get("organic", 0)
    r["url"] = ads.get("url", "")
    print(f"  google «{term}»: تبلیغ={len(r['ads'])}  نتیجه ارگانیک≈{r['organic_count']}")
    for x in r["ads"]:
        print(f"    [آگهی/{x['pos']}] {x['title']}  → {x['link'][:70]}")
    if not r["ads"]:
        print("    (تبلیغی در این نتایج پیدا نشد)")
    return r


def search_terms(serial, terms, url, tag, delay, sel=None):
    """برای هر عبارت: صفحه را باز می‌کند، کادر جستجو را می‌یابد، عبارت را تایپ + Enter می‌زند،
    تعداد نودهای نتیجه را ثبت و اسکرین‌شات می‌گیرد. (adb فقط ASCII؛ یونیکد/فارسی: appium_keyword_run)"""
    results = []
    for term in terms:
        r = {"term": term, "found_box": False, "typed": False, "nodes_after": 0, "shot": None}
        open_url(serial, url, clear=False)
        if not term.isascii():  # فارسی/یونیکد: از DevTools
            c = cdp_type(serial, term, sel)
            r["found_box"], r["typed"], r["method"] = c.get("found", False), c.get("typed", False), "cdp"
            if c.get("error"):
                r["error"] = c["error"]
                print(f"  [خطای CDP] {c['error']}")
            if not r["found_box"]:
                print(f"  search «{term}»: کادر جستجو پیدا نشد (--search-sel یا فیلد «انتخابگر» را بدهید)")
                results.append(r)
                continue
            time.sleep(max(delay[1], 2))
            r["nodes_after"] = page_signature(serial)[0]
            r["shot"] = str(screenshot(serial, f"{tag}_search_{safe_name(term)}"))
            print(f"  search «{term}»: ok (CDP)  نتایج={c.get('results', 0)}  نودها={r['nodes_after']}")
            results.append(r)
            continue
        box = next((n for n in dump_nodes(serial) if n["edit"] and any(k in n["label"] for k in KW_SEARCH)), None)
        if not box:
            print(f"  search «{term}»: کادر جستجو پیدا نشد")
            results.append(r)
            continue
        r["found_box"] = True
        tap(serial, box)
        r["typed"] = type_ascii(serial, term)
        if r["typed"]:
            shell(serial, "input keyevent 66")  # Enter
            time.sleep(max(delay[1], 3))
            r["nodes_after"] = page_signature(serial)[0]
        r["shot"] = str(screenshot(serial, f"{tag}_search_{safe_name(term)}"))
        print(f"  search «{term}»: {'ok' if r['typed'] else 'تایپ نشد'}  نودهای صفحه نتیجه={r['nodes_after']}")
        results.append(r)
    return results


# ---------------------------------------------------------------- حالت --keywords (بدون پروفایل)
def screenshot_path(serial, tag):
    SHOTS.mkdir(parents=True, exist_ok=True)
    return SHOTS / f"{serial.replace(':', '_')}_{tag}.png"


def appium_keyword_run(serial, term, url, server, sel, steps, delay, pct, tag):
    """جستجوی یونیکد (مثل فارسی) + اسکرول مرحله‌ای از طریق Appium (adb نمی‌تواند غیر ASCII تایپ کند)."""
    import random
    from appium import webdriver
    from appium.options.android import UiAutomator2Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys

    opts = UiAutomator2Options()
    opts.udid = serial
    opts.set_capability("browserName", "Chrome")
    opts.set_capability("appium:chromedriverAutodownload", True)
    opts.set_capability("appium:noReset", True)
    drv = webdriver.Remote(server, options=opts)
    r = {"term": term, "method": "appium", "found_box": False, "typed": False, "result_count": 0, "scroll": []}
    try:
        drv.get(url)
        time.sleep(3)
        selectors = [sel] if sel else ["input[type=search]", "input[name=s]", "input[name=q]", "input[name=search]",
                                       "input[placeholder*='جست']", "input[placeholder*=search i]"]
        box = next((e for c in selectors for e in drv.find_elements(By.CSS_SELECTOR, c) if e.is_displayed()), None)
        if box:
            r["found_box"] = True
            box.clear()
            box.send_keys(term)
            box.send_keys(Keys.ENTER)
            r["typed"] = True
            time.sleep(max(delay[1], 3))
            r["result_count"] = len(drv.find_elements(By.CSS_SELECTOR, "article, .product, .post, .search-result, li.item"))
            print(f"  «{term}»: ok  تعداد نتایج={r['result_count']}")
        else:
            print(f"  «{term}»: کادر جستجو پیدا نشد")
        drv.get_screenshot_as_file(str(screenshot_path(serial, f"{tag}_search")))
        prev_h = -1
        for st in range(1, steps + 1):
            drv.execute_script(f"window.scrollBy(0, Math.round(window.innerHeight*{pct}/100))")
            time.sleep(random.uniform(*delay))
            h, y, vh = drv.execute_script("return [document.documentElement.scrollHeight, window.scrollY, window.innerHeight]")
            drv.get_screenshot_as_file(str(screenshot_path(serial, f"{tag}_scroll{st:02}")))
            at_end = y + vh >= h - 2
            lazy = h > prev_h > 0
            r["scroll"].append({"step": st, "page_height": h, "lazy_loaded": lazy, "at_end": at_end})
            print(f"  scroll {st}/{steps}: ارتفاع صفحه={h}{' (lazy-load)' if lazy else ''}{' | انتها' if at_end else ''}")
            prev_h = h
            if at_end:
                break
    finally:
        drv.quit()
    return r


def keywords_mode(a, devices):
    """--keywords: بدون پروفایل/فرم/locale؛ مستقیم روی --url جستجو + اسکرول + اسکرین‌شات/لاگ."""
    terms = [t.strip() for t in re.split(r"[,،]", a.keywords) if t.strip()]
    if not terms:
        print("--keywords خالی است.")
        return 1
    appium_ok = appium_available(a.appium_server) if a.method != "adb" else False
    print(f"حالت کلیدواژه (بدون پروفایل): {terms}   |   Appium: {'بله' if appium_ok else 'خیر'}")
    log = []
    for dev in devices:
        print(f"\n=== {dev} ===")
        for idx, term in enumerate(terms):
            tag = f"kw{idx:02}_{safe_name(term)}"
            if not a.url:
                if a.dry_run:
                    print(f"  (dry-run) «{term}»: جستجو در گوگل + اسکرول + شناسایی تبلیغات")
                    continue
                try:
                    r = google_check(dev, term, tag, a)
                except Exception as e:
                    r = {"term": term, "error": str(e)}
                    print(f"  [خطا] «{term}»: {e}")
                r["device"] = dev
                log.append(r)
                continue
            if a.dry_run:
                print(f"  (dry-run) «{term}»: open URL, search, scroll تا {a.scroll_steps} گام")
                continue
            try:
                r = search_terms(dev, [term], a.url, tag, a.scroll_delay, a.search_sel)[0]
                r.setdefault("method", "adb")
                if r["typed"] and not a.no_scroll:
                    r["scroll"] = scroll_test(dev, tag, a.scroll_steps, a.scroll_delay, a.scroll_pct)
            except Exception as e:
                r = {"term": term, "error": str(e)}
                print(f"  [خطا] «{term}»: {e}")
            r["device"] = dev
            log.append(r)
    if log:
        SHOTS.mkdir(parents=True, exist_ok=True)
        lf = SHOTS / f"log_keywords_{datetime.now():%Y%m%d_%H%M%S}.json"
        lf.write_text(json.dumps({"url": a.url, "keywords": terms, "results": log}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nلاگ: {lf}")
    return 0


# ---------------------------------------------------------------- main
def main():
    for st in (sys.stdout, sys.stderr):
        try: st.reconfigure(encoding="utf-8")
        except Exception: pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", default="profiles.json")
    ap.add_argument("--url", help="آدرس صفحه/فرم تست (سایت خودتان یا مشتری)")
    ap.add_argument("--method", choices=["auto", "adb", "appium"], default="auto")
    ap.add_argument("--appium-server", default="http://127.0.0.1:4723")
    ap.add_argument("--count", type=int, help="حداکثر تعداد پروفایل برای اعمال (پیش‌فرض: به تعداد دستگاه‌ها)")
    ap.add_argument("--start", type=int, default=0, help="شاخص پروفایل شروع")
    ap.add_argument("--only-device", help="فقط روی این serial")
    ap.add_argument("--no-locale", action="store_true", help="locale را تغییر نده (restart framework ندارد)")
    ap.add_argument("--submit", action="store_true", help="دکمه ارسال را هم بزن (پیش‌فرض: نه)")
    ap.add_argument("--name-sel"); ap.add_argument("--dob-sel"); ap.add_argument("--gender-sel")
    ap.add_argument("--submit-sel", default="button[type=submit], input[type=submit]")
    ap.add_argument("--scroll", action="store_true", help="تست پیمایش مرحله‌ای صفحه (اسکرول + بررسی لود محتوا)")
    ap.add_argument("--scroll-steps", type=int, default=5, help="حداکثر تعداد گام‌های اسکرول (پیش‌فرض 5)")
    ap.add_argument("--scroll-delay", type=parse_delay, default=parse_delay("1.5"),
                    help="مکث بعد از هر گام: ثابت (1.5) یا بازه (1-3) ثانیه")
    ap.add_argument("--scroll-pct", type=int, default=70, help="طول هر اسکرول به درصد ارتفاع صفحه (پیش‌فرض 70)")
    ap.add_argument("--search-interests", action="store_true", help="جستجوی داخلی سایت با keywordهای interests هر پروفایل")
    ap.add_argument("--max-interests", type=int, default=3, help="حداکثر تعداد interest برای جستجو در هر پروفایل (پیش‌فرض 3)")
    ap.add_argument("--keywords", help='عبارت‌های جستجو با کاما جدا شده؛ اگر داده شود فایل پروفایل خوانده/پر نمی‌شود '
                    'و مستقیم روی --url جستجو + اسکرول می‌شود. نمونه: --keywords "باتری,شارژر"')
    ap.add_argument("--with-profiles", action="store_true",
                    help="همراه --keywords: پروفایل‌ها هم اعمال شوند (timezone/locale/فرم) و به‌جای interests، همین عبارت‌ها جستجو شوند")
    ap.add_argument("--next", action="store_true",
                    help="هر بار پروفایل‌های استفاده‌نشده‌ی بعدی (پیش‌فرض ۱ تا) را بردار؛ استفاده‌شده‌ها در used_profiles.json ثبت می‌شوند")
    ap.add_argument("--fresh", action="store_true", help="قبل از هر پروفایل داده‌های Chrome پاک شود (گوشی تازه)")
    ap.add_argument("--reset-used", action="store_true", help="فهرست پروفایل‌های استفاده‌شده را پاک کن")
    ap.add_argument("--rotate-ip", action="store_true",
                    help="قبل از هر پروفایل آی‌پیِ ایرانیِ جدید بگیر: گوشی واقعی چند ثانیه روی حالت هواپیما می‌رود و برمی‌گردد")
    ap.add_argument("--rotate-device", help="serial گوشی واقعی (پیش‌فرض: اولین دستگاه غیر امولاتور)")
    ap.add_argument("--rotate-method", choices=["airplane", "data"], default="airplane")
    ap.add_argument("--rotate-off", type=int, default=8, help="چند ثانیه حالت هواپیما بماند (پیش‌فرض 8)")
    ap.add_argument("--rotate-tries", type=int, default=5, help="حداکثر تلاش برای گرفتن آی‌پی جدید (پیش‌فرض 5)")
    ap.add_argument("--no-require-iran", dest="require_iran", action="store_false",
                    help="آی‌پی غیر ایرانی هم پذیرفته شود (پیش‌فرض: فقط ایران)")
    ap.add_argument("--ip-check", action="store_true", help="فقط آی‌پی بیرونی را از دید امولاتور نشان بده")
    ap.add_argument("--rotate-test", action="store_true", help="یک بار تعویض آی‌پی را آزمایش کن و آی‌پی قبل/بعد را نشان بده")
    ap.add_argument("--allow-real", action="store_true", help="گوشی‌های واقعی USB هم استفاده شوند (پیش‌فرض: فقط امولاتور)")
    ap.add_argument("--no-device", action="store_true", help="اندازه/تراکم صفحه‌ی مدل گوشی پروفایل اعمال نشود")
    ap.add_argument("--no-form", action="store_true", help="فرم (نام/تولد/جنسیت) پر نشود")
    ap.add_argument("--no-scroll", action="store_true", help="در حالت --keywords اسکرول نکن")
    ap.add_argument("--search-sel", help="انتخابگر CSS کادر جستجو (حالت Appium)")
    ap.add_argument("--ephemeral-avd", action="store_true",
                    help="برای هر پروفایل یک AVD کاملاً خام و یک‌بارمصرف روی درایو E بساز، بوت کن و قبلی را پاک کن")
    ap.add_argument("--infinite", action="store_true",
                    help="چرخه بی‌نهایت: تولید خودکار پروفایل و گوشی جدید پشت‌سرهم تا زمان توقف دستی")
    ap.add_argument("--cleanup-after", action="store_true",
                    help="در پایان اجرا، آخرین گوشی موقت هم بسته و از دیسک پاک شود")
    ap.add_argument("--list", action="store_true", help="فقط دستگاه‌ها و پروفایل‌ها را نشان بده")
    ap.add_argument("--dry-run", action="store_true", help="فقط نشان بده چه کاری انجام می‌شود")
    a = ap.parse_args()

    if a.reset_used:
        USED_FILE.unlink(missing_ok=True)
        print("فهرست پروفایل‌های استفاده‌شده پاک شد.")
        return 0
    devices = list_devices()
    real_phone = find_real_phone(a.rotate_device)
    if a.ip_check or a.rotate_test:
        emus = [d for d in devices if d.startswith("emulator-")]
        if a.rotate_test:
            if not real_phone:
                print("گوشی واقعی پیدا نشد (USB debugging را چک کنید).")
                return 1
            ok, b, af = rotate_ip(real_phone, a.rotate_method, a.rotate_off)
            print("نتیجه:", "موفق" if ok else "ناموفق", f"| قبل={b} بعد={af}")
        if emus:
            print("آی‌پی از دید امولاتور:", emulator_ip(emus[0]))
        return 0
    if not a.allow_real and not a.only_device:
        real = [d for d in devices if not d.startswith("emulator-")]
        if real:
            print(f"گوشی واقعی نادیده گرفته شد (برای محافظت از داده‌هایتان): {real}  — فقط با --allow-real یا --only-device استفاده می‌شود.")
        devices = [d for d in devices if d.startswith("emulator-")]
    if a.only_device:
        devices = [d for d in devices if d == a.only_device]
    if a.keywords and not a.with_profiles:  # حالت بدون پروفایل
        if a.ephemeral_avd and not a.dry_run:
            import random as _rnd
            from avd_factory import DEVICES as _DEVS, cleanup_ephemeral_avds, spawn_fresh_phone, stop_emulators
            idx = _rnd.randrange(len(_DEVS))
            b, m, _, w, h, dpi = _DEVS[idx]
            print(f"📱 در حال ساخت و بوت سرد گوشی یک‌بارمصرف جدید: {b} {m} ({w}x{h} @ {dpi}dpi)…")
            info = spawn_fresh_phone(index=idx, replace_running=True, wait_boot=True, boot_timeout=210)
            devices = [info["serial"]]
            print(f"✔ گوشی جدید آماده است: {info['avd_name']} روی {info['serial']}")
            fresh_phone(info["serial"])
        if not devices:
            print("هیچ دستگاهی نیست. اول گوشی مجازی را روشن کنید یا --ephemeral-avd بزنید.")
            return 1
        rc = keywords_mode(a, devices)  # بدون --url = جستجو در گوگل
        if a.ephemeral_avd and a.cleanup_after and not a.dry_run:
            from avd_factory import cleanup_ephemeral_avds, stop_emulators
            stop_emulators(only_ephemeral=True)
            cleanup_ephemeral_avds()
        return rc

    profiles = load_profiles(a.profiles) if Path(a.profiles).exists() else []
    print(f"دستگاه‌های متصل: {devices or ('ساخت خودکار AVD یک‌بارمصرف' if a.ephemeral_avd else 'هیچ')}   |   پروفایل‌های فایل: {len(profiles)}")
    if a.list:
        for i, p in enumerate(profiles):
            dv = p.get("device")
            print(f"  [{i:02}] {p['full_name']:<28} {p['locale']:<6} {p['timezone']}" + (f"  {dv['model']} ({dv['width']}x{dv['height']})" if dv else ""))
        return 0
    if not devices and not a.ephemeral_avd and not a.dry_run:
        print("هیچ دستگاهی نیست. اول گوشی مجازی را روشن کنید یا گزینه «گوشی یک‌بارمصرف» (--ephemeral-avd) را فعال کنید.")
        return 1
    if not a.url and not a.keywords:
        print("--url یا --keywords لازم است.")
        return 1

    method = a.method
    if method == "auto":
        method = "appium" if appium_available(a.appium_server) else "adb"
    print(f"روش پر کردن فرم: {method}")

    from generate_profiles import make_random_profile

    def profile_stream():
        """تولید دنباله پروفایل‌ها: در حالت --next یا --infinite اگر فایل تمام شود، پروفایل یکتای جدید پویا می‌سازد."""
        if a.infinite:
            used = load_used()
            seq = len(used)
            for p in profiles:
                if p["id"] not in used:
                    yield seq, p
                    seq += 1
            while True:
                yield seq, make_random_profile()
                seq += 1
        elif a.next:
            used = load_used()
            target = a.count if a.count is not None else 1
            pool = [(k, p) for k, p in enumerate(profiles) if p["id"] not in used]
            print(f"پروفایل‌های استفاده‌شده تاکنون: {len(used)}   |   آماده در فایل: {len(pool)} (+ تولید بی‌نهایت خودکار)")
            chosen = pool[:target]
            seq_base = len(used)
            for k, p in chosen:
                yield k, p
            for extra in range(target - len(chosen)):
                yield seq_base + len(chosen) + extra, make_random_profile()
        else:
            limit = a.count if a.count is not None else max(1, len(devices))
            sub = profiles[a.start:a.start + limit]
            for idx_off, p in enumerate(sub):
                yield a.start + idx_off, p

    sel = {"name": a.name_sel, "dob": a.dob_sel, "gender": a.gender_sel, "submit": a.submit_sel if a.submit else None}
    kw_list = [t.strip() for t in re.split(r"[,،]", a.keywords) if t.strip()] if a.keywords else []
    log = []

    try:
        for i, (n, p) in enumerate(profile_stream()):
            failed = False
            ip_info = None
            avd_name = None
            dv = p.get("device")

            if a.ephemeral_avd and not a.dry_run:
                from avd_factory import DEVICES as _DEVS, spawn_fresh_phone
                import random as _rnd
                if not dv:
                    b, m, c, w, h, dpi = _rnd.choice(_DEVS)
                    dv = {"brand": b, "model": m, "code": c, "width": w, "height": h, "density": dpi}
                    p["device"] = dv
                print(f"\n📱 [{n}] در حال ساخت و بوت سرد گوشی کاملاً نو: {dv['brand']} {dv['model']} ({dv['width']}x{dv['height']} @ {dv['density']}dpi)…", flush=True)
                info = spawn_fresh_phone(
                    brand=dv["brand"],
                    model_name=dv["model"],
                    model_code=dv.get("code", ""),
                    width=dv["width"],
                    height=dv["height"],
                    dpi=dv["density"],
                    replace_running=True,
                    wait_boot=True,
                    boot_timeout=210,
                )
                dev = info["serial"]
                avd_name = info["avd_name"]
                print(
                    f"  ✔ گوشی آکبند آماده شد: {avd_name} ({dev}) | "
                    f"پاک‌سازی قبلی: {info['cleaned_count']} مورد ({info['freed_mb']} MB آزاد شد)",
                    flush=True,
                )
            else:
                dev = devices[i % len(devices)] if devices else "dry-run-emu"

            print(f"\n=== [{n}] {p['full_name']} → {dev}{f' [{avd_name}]' if avd_name else ''} ({p['locale']}, {p['timezone']}) ===", flush=True)
            if a.dry_run:
                if dv:
                    print(f"  (dry-run) مدل گوشی: {dv['brand']} {dv['model']} {dv['width']}x{dv['height']} @{dv['density']}dpi"
                          f"{' [AVD یک‌بارمصرف جدید]' if a.ephemeral_avd else ''}")
                print("  (dry-run) timezone, locale, open URL, fill name/dob/gender")
                if a.scroll:
                    print(f"  (dry-run) scroll: تا {a.scroll_steps} گام، {a.scroll_pct}% صفحه، مکث {a.scroll_delay}")
                if a.search_interests:
                    print(f"  (dry-run) search: {kw_list or interest_terms(p, a.max_interests)}")
                continue
            try:
                if a.rotate_ip:
                    if not real_phone:
                        print("  ✖ گوشی واقعی برای تعویض آی‌پی پیدا نشد؛ این پروفایل اجرا نمی‌شود.")
                        failed = True
                        break
                    used_ips = {v.get("ip") for v in load_used().values() if v.get("ip")}
                    ip_info = acquire_ip(a, dev, real_phone, used_ips)
                    if not ip_info:
                        print("  ✖ آی‌پی ایرانیِ جدید به دست نیامد؛ این پروفایل اجرا نمی‌شود (ثبت هم نمی‌شود).")
                        failed = True
                        break
                    print(f"  ✔ آی‌پی این پروفایل: {ip_info['ip']} ({ip_info['isp']})")
                if a.fresh or a.ephemeral_avd:
                    fresh_phone(dev)
                    print("  گوشی تازه: مرورگر Chrome بدون هیچ سابقه و دیالوگ آماده شد.")
                ok, cur = set_timezone(dev, p["timezone"])
                print(f"  timezone: {'ok' if ok else 'ناموفق'} ({cur})")
                if dv and not a.no_device and not a.ephemeral_avd:
                    ok, cur = set_device(dev, dv)
                    print(f"  مدل گوشی: {dv['brand']} {dv['model']}  → صفحه {'ok' if ok else 'ناموفق'} ({cur}, {dv['density']}dpi)")
                elif dv and a.ephemeral_avd:
                    print(f"  مدل سخت‌افزاری AVD: {dv['brand']} {dv['model']} ({dv['width']}x{dv['height']} @ {dv['density']}dpi)")
                if not a.no_locale:
                    ok, cur = set_locale(dev, p["locale"])
                    print(f"  locale: {'ok' if ok else 'ناموفق (نیاز به root؟)'} ({cur})")
                if not a.url:  # بدون سایت: فقط جستجوی گوگل با کلیدواژه‌ها
                    tag = f"{n:02}"
                    entry = {"index": n, "id": p["id"], "device": dev, "avd": avd_name, "locale": p["locale"],
                             "timezone": p["timezone"], "phone": dv, "ip": ip_info,
                             "google": [google_check(dev, t, f"{tag}_k{ti}", a) for ti, t in enumerate(kw_list)]}
                    log.append(entry)
                    continue
                model_code = (dv or {}).get("code", "")
                if model_code:
                    open_url(dev, "about:blank", clear=not (a.fresh or a.ephemeral_avd))
                    ua_info = cdp_set_ua(dev, model_code, a.url)
                    if ua_info.get("ok"):
                        print(f"  User-Agent تست موبایل: {model_code} → بارگذاری {a.url}")
                    else:
                        open_url(dev, a.url, clear=False)
                else:
                    open_url(dev, a.url, clear=not (a.fresh or a.ephemeral_avd))

                qa_audit = None
                if a.no_form:
                    res = {}
                    cdp_res = cdp_form_audit(dev, p, sel, model_code=model_code, do_fill=False)
                    qa_audit = cdp_res.get("audit")
                elif method == "appium":
                    res = fill_appium(dev, p, a.appium_server, sel)
                else:
                    cdp_res = cdp_form_audit(dev, p, sel, model_code=model_code, do_fill=True)
                    qa_audit = cdp_res.get("audit")
                    if cdp_res.get("ok") and cdp_res.get("form"):
                        res = cdp_res["form"]
                    else:
                        res = fill_adb(dev, p)
                for k, v in res.items():
                    print(f"  {k}: {v}")
                if qa_audit:
                    print(f"  ممیزی موبایل: ابعاد={qa_audit.get('viewport')} | اسکرول افقی={'بله ⚠' if qa_audit.get('overflowX') else 'خیر ✔'} | "
                          f"دکمه کوچک(<44px)={qa_audit.get('smallTargetsCount')} | تصویر بدون lazy={qa_audit.get('belowFoldNoLazy')}/{qa_audit.get('totalImages')}")
                tag = f"{n:02}"
                print(f"  اسکرین‌شات: {screenshot(dev, f'{tag}_filled')}")
                if res and any("ok" in str(v) for v in res.values()) and a.scroll:
                    cdp_scroll(dev, "top")
                    time.sleep(0.8)
                entry = {"index": n, "id": p["id"], "device": dev, "avd": avd_name, "locale": p["locale"],
                         "timezone": p["timezone"], "phone": dv, "ip": ip_info, "form": res, "audit": qa_audit}
                if (a.search_interests or a.with_profiles) and kw_list:
                    entry["search"] = []
                    for ti, term in enumerate(kw_list):
                        r = search_terms(dev, [term], a.url, f"{tag}_k{ti}", a.scroll_delay, a.search_sel)[0]
                        if a.scroll and r["typed"]:
                            r["scroll"] = scroll_test(dev, f"{tag}_k{ti}", a.scroll_steps, a.scroll_delay, a.scroll_pct)
                        entry["search"].append(r)
                else:
                    if a.scroll:
                        entry["scroll"] = scroll_test(dev, tag, a.scroll_steps, a.scroll_delay, a.scroll_pct)
                    if a.search_interests:
                        entry["search"] = search_interests(dev, p, a.url, tag, a.max_interests, a.scroll_delay)
                log.append(entry)
            except Exception as e:  # یک دستگاه خراب، بقیه را متوقف نکند
                failed = True
                print(f"  [خطا] {e}")
                log.append({"index": n, "id": p.get("id"), "device": dev, "avd": avd_name, "error": str(e)})
            finally:
                if dv and not a.no_device and not a.ephemeral_avd and not a.dry_run:
                    reset_device(dev)
                if (a.next or a.infinite) and not a.dry_run and not failed:
                    mark_used(p, ip_info, avd_name=avd_name)
                    print("  ✔ این پروفایل و گوشی به‌عنوان استفاده‌شده ثبت شد.")
    except KeyboardInterrupt:
        print("\n⏹ عملیات توسط کاربر متوقف شد.")
    finally:
        if a.ephemeral_avd and a.cleanup_after and not a.dry_run:
            from avd_factory import cleanup_ephemeral_avds, stop_emulators
            stopped = stop_emulators(only_ephemeral=True)
            removed, freed = cleanup_ephemeral_avds()
            print(f"🧹 پاک‌سازی پایانی انجام شد: {stopped or 'هیچ'} بسته شد | {removed} فایل موقت ({freed} MB) حذف شد.")

    if log:
        SHOTS.mkdir(parents=True, exist_ok=True)
        lf = SHOTS / f"log_{datetime.now():%Y%m%d_%H%M%S}.json"
        lf.write_text(json.dumps({"url": a.url, "results": log}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nلاگ: {lf}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

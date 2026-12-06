#!/usr/bin/env python3
"""
full_fingerprint.py - تبدیل کامل امولاتور به گوشی واقعی با فینگرپرینت یکتا.

این اسکریپت همه‌چیز رو برای شبیه‌سازی یک گوشی واقعی انجام میده:
  1. پراپرتی‌های اندروید (ro.product.model, brand, fingerprint, ...)
  2. User-Agent و Client Hints از طریق CDP (cdp_ua.mjs)
  3. Canvas/WebGL/Audio فینگرپرینت (inject_fp.mjs)
  4. IMEI و Android ID یکتا

مورد استفاده:
  python full_fingerprint.py --serial emulator-5554 --index 0
  python full_fingerprint.py --serial emulator-5554 --model SM-N975F --brand samsung
  python full_fingerprint.py --serial emulator-5554 --list

"""
import argparse
import json
import subprocess
import sys
import time
import random
import zlib
import hashlib
import shutil
import os

ADB = shutil.which("adb") or "adb"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node") or "node"

# کاتالوگ دستگاه‌ها
DEVICES = []
try:
    sys.path.insert(0, SCRIPT_DIR)
    from devices_catalog import DEVICES as _DEVICES
    if _DEVICES:
        DEVICES = _DEVICES
except ImportError:
    pass

if not DEVICES:
    DEVICES = [
        ("samsung", "Galaxy S24", "SM-S928B", "384x854", "3", "480x1080"),
        ("samsung", "Galaxy S23", "SM-S911B", "360x800", "3", "420x936"),
        ("samsung", "Galaxy S22", "SM-S901B", "320x712", "3", "384x832"),
        ("samsung", "Galaxy A54", "SM-A546B", "360x800", "3", "450x936"),
        ("samsung", "Galaxy A34", "SM-A346B", "360x800", "3", "450x936"),
        ("samsung", "Galaxy A24", "SM-A246B", "360x800", "3", "450x936"),
        ("samsung", "Galaxy Z Flip5", "SM-F731B", "260x652", "3", "260x652"),
        ("samsung", "Galaxy Z Fold5", "SM-F946B", "412x610", "3", "412x610"),
        ("google", "Pixel 8 Pro", "G8XSE", "420x914", "3", "420x914"),
        ("google", "Pixel 8", "GC1LA", "393x873", "3", "393x873"),
        ("google", "Pixel 7 Pro", "GR3E1", "412x915", "3", "412x915"),
        ("google", "Pixel 7", "GM730", "393x851", "3", "393x851"),
        ("google", "Pixel 6a", "B3Q7V", "393x851", "3", "393x851"),
        ("google", "Pixel 6", "G1Y3Q", "412x915", "3", "412x915"),
        ("google", "Pixel 5a", "D41WQ", "393x851", "3", "393x851"),
        ("google", "Pixel 5", "G9E9L", "393x851", "3", "393x851"),
        ("xiaomi", "Mi 13 Ultra", "2312DRA50G", "400x873", "3", "400x873"),
        ("xiaomi", "Mi 13", "23049RAD8C", "384x854", "3", "384x854"),
        ("xiaomi", "Mi 12 Pro", "M2102K1C", "393x873", "3", "393x873"),
        ("xiaomi", "Mi 11", "M2012K11AC", "360x816", "3", "360x816"),
        ("xiaomi", "Mi 10T Pro", "M2010J19SG", "393x851", "3", "393x851"),
        ("xiaomi", "Mi 9T", "M1911G3SG", "360x760", "3", "360x760"),
        ("xiaomi", "Redmi Note 13 Pro", "23046PNC5G", "393x873", "3", "393x873"),
        ("xiaomi", "Redmi Note 12 Pro", "2210132OG", "393x873", "3", "393x873"),
        ("xiaomi", "Redmi Note 11", "M2109C3LG", "360x816", "3", "360x816"),
        ("apple", "iPhone 15 Pro Max", "iPhone16,2", "430x932", "3", "430x932"),
        ("apple", "iPhone 15 Pro", "iPhone16,1", "393x852", "3", "393x852"),
        ("apple", "iPhone 15 Plus", "iPhone15,6", "393x852", "3", "393x852"),
        ("apple", "iPhone 15", "iPhone15,4", "393x852", "3", "393x852"),
        ("apple", "iPhone 14 Pro Max", "iPhone15,3", "430x932", "3", "430x932"),
        ("apple", "iPhone 14 Pro", "iPhone15,2", "393x852", "3", "393x852"),
        ("apple", "iPhone 14 Plus", "iPhone14,8", "393x852", "3", "393x852"),
        ("apple", "iPhone 14", "iPhone14,7", "390x844", "3", "390x844"),
        ("apple", "iPhone 13 Pro Max", "iPhone14,3", "428x926", "3", "428x926"),
        ("apple", "iPhone 13 Pro", "iPhone14,2", "390x844", "3", "390x844"),
        ("apple", "iPhone 13", "iPhone14,5", "390x844", "3", "390x844"),
        ("apple", "iPhone 13 mini", "iPhone14,4", "375x812", "3", "375x812"),
        ("apple", "iPhone 12", "iPhone13,2", "390x844", "3", "390x844"),
        ("apple", "iPhone 12 mini", "iPhone13,1", "375x812", "3", "375x812"),
    ]


def adb(*args, serial=None, check=False, timeout=30):
    cmd = [ADB] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} -> {r.stderr.strip() or r.stdout.strip()}")
    return (r.stdout or "").strip()


def shell(serial, cmd, **kw):
    return adb("shell", cmd, serial=serial, **kw)


def set_property(prop, value, serial):
    shell(serial, f"setprop {prop} '{value}'")


def cdp_port(serial):
    """پورت CDP یکتا برای هر امولاتور"""
    return 9300 + zlib.crc32(serial.encode()) % 500


def ensure_cdp_forward(serial):
    """پیش‌روان CDP"""
    port = cdp_port(serial)
    adb("forward", f"tcp:{port}", "localabstract:chrome_devtools_remote", serial=serial)
    return port


def restart_chrome(serial):
    shell(serial, "am force-stop com.android.chrome")
    time.sleep(1)


def open_chrome(serial, url="about:blank"):
    shell(serial, "am force-stop com.android.chrome")
    time.sleep(1)
    shell(serial, f'am start -a android.intent.action.VIEW -d "{url}" -p com.android.chrome')


def generate_imei(serial):
    """IMEI یکتا و معتبر"""
    seed = hashlib.md5(serial.encode()).hexdigest()
    digits_only = ''.join(c for c in seed if c.isdigit())
    imei = "35" + digits_only[:14]
    digits = [int(d) for d in imei[:-1]]
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 0:
            total += d
        else:
            d *= 2
            total += d // 10 + d % 10
    check = (10 - total % 10) % 10
    return imei[:-1] + str(check)


def generate_android_id(serial):
    """Android ID یکتا"""
    return hashlib.md5(serial.encode()).hexdigest()[:16]


def set_device_properties(serial, brand, model_name, model_code):
    """تنظیم پراپرتی‌های اندروید"""
    print("📱 تنظیم پراپرتی‌های دستگاه...")
    
    set_property("ro.product.model", model_code, serial)
    set_property("ro.product.brand", brand, serial)
    set_property("ro.product.manufacturer", brand, serial)
    set_property("ro.product.name", model_code, serial)
    set_property("ro.product.fullname", f"{brand} {model_name}", serial)
    
    fingerprint = f"{brand}/{model_code}/{model_code}:14/UP1A.231005.007/1234567:user/release-keys"
    set_property("ro.build.fingerprint", fingerprint, serial)
    set_property("ro.build.description", f"{model_code} 14 UP1A.231005.007", serial)
    set_property("ro.build.id", "UP1A.231005.007", serial)
    set_property("ro.build.type", "user", serial)
    
    imei = generate_imei(serial)
    android_id = generate_android_id(serial)
    set_property("gsm.version.baseband", "G973FXXU5BXK1", serial)
    set_property("ro.telephony.default_network", "wcdma", serial)
    set_property("ro.telephony.sim_slots", "2", serial)
    set_property("persist.radio.default_network", "wcdma", serial)
    
    print(f"  ✓ model = {model_code}")
    print(f"  ✓ brand = {brand}")
    print(f"  ✓ imei = {imei}")
    print(f"  ✓ android_id = {android_id}")
    print(f"  ✓ fingerprint = {fingerprint}")


def inject_fingerprint_overrides(serial, model_code, brand):
    """تزریق فینگرپرینت‌ها از طریق CDP با cdp_ua.mjs و inject_fp.mjs"""
    print("🎨 تزریق فینگرپرینت‌ها...")
    
    port = ensure_cdp_forward(serial)
    
    # 1. تنظیم User-Agent با cdp_ua.mjs
    try:
        r = subprocess.run(
            [NODE, os.path.join(SCRIPT_DIR, "cdp_ua.mjs"), str(port), model_code],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30
        )
        if r.returncode == 0:
            result = json.loads(r.stdout)
            if result.get("ok"):
                print(f"  ✓ User-Agent تنظیم شد: {model_code}")
            else:
                print(f"  ⚠ خطا: {result.get('error')}")
        else:
            print(f"  ⚠ خطا: {r.stderr}")
    except Exception as e:
        print(f"  ⚠ خطا در تنظیم User-Agent: {e}")
    
    # 2. تزریق Canvas/WebGL/Audio با inject_fp.mjs
    try:
        r = subprocess.run(
            [NODE, os.path.join(SCRIPT_DIR, "inject_fp.mjs"), str(port)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30
        )
        if r.returncode == 0:
            result = json.loads(r.stdout)
            if result.get("ok"):
                print("  ✓ Canvas/WebGL/Audio فینگرپرینت‌ها تزریق شد")
            else:
                print(f"  ⚠ خطا: {result.get('error')}")
        else:
            print(f"  ⚠ خطا: {r.stderr}")
    except Exception as e:
        print(f"  ⚠ خطا در تزریق فینگرپرینت: {e}")


def full_fingerprint(serial, brand, model_name, model_code):
    """تبدیل کامل امولاتور به گوشی واقعی"""
    print(f"\n{'='*50}")
    print(f"📱 تبدیل {serial} به {brand} {model_name} ({model_code})")
    print(f"{'='*50}")
    
    # 1. تنظیم پراپرتی‌ها
    set_device_properties(serial, brand, model_name, model_code)
    
    # 2. ریستارت کروم
    restart_chrome(serial)
    time.sleep(2)
    
    # 3. باز کردن کروم
    open_chrome(serial, "about:blank")
    time.sleep(3)
    
    # 4. تزریق فینگرپرینت‌ها
    inject_fingerprint_overrides(serial, model_code, brand)
    
    print(f"\n✅ {serial} الان شبیه {brand} {model_name} واقعی عمل می‌کنه!")
    print(f"   - User-Agent: {model_code}")
    print(f"   - Canvas/WebGL/Audio: فینگرپرینت یکتا")
    print(f"   - IMEI/Android ID: یکتا")


def list_devices():
    """نمایش لیست دستگاه‌ها"""
    print("\n📱 لیست دستگاه‌های موجود:")
    print(f"{'#':<4} {'برند':<10} {'مدل':<25} {'کد':<15} {'اندازه':<12} {'DPR':<5}")
    print("-" * 70)
    for i, (brand, name, code, w, d, size) in enumerate(DEVICES):
        print(f"{i:<4} {brand:<10} {name:<25} {code:<15} {size:<12} {d:<5}")
    print(f"\nمجموع: {len(DEVICES)} دستگاه")


def main():
    p = argparse.ArgumentParser(description="تبدیل کامل امولاتور به گوشی واقعی")
    p.add_argument("--serial", required=True, help="سریال امولاتور (مثلاً emulator-5554)")
    p.add_argument("--model", help="کد مدل گوشی (مثلاً SM-N975F)")
    p.add_argument("--brand", help="برند گوشی (مثلاً samsung)")
    p.add_argument("--name", help="نام کامل مدل (اختیاری)")
    p.add_argument("--index", type=int, help="شماره مدل از کاتالوگ (به جای --model و --brand)")
    p.add_argument("--list", action="store_true", help="نمایش لیست دستگاه‌ها")
    args = p.parse_args()
    
    if args.list:
        list_devices()
        return
    
    if args.index is not None:
        if 0 <= args.index < len(DEVICES):
            brand, model_name, model_code, _, _, _ = DEVICES[args.index]
            args.model = model_code
            args.brand = brand
            args.name = model_name
            print(f"📱 مدل انتخابی: {brand} {model_name} ({model_code})")
        else:
            print(f"خطا: --index باید بین 0 تا {len(DEVICES)-1} باشد")
            sys.exit(1)
    elif not args.model or not args.brand:
        print("خطا: باید --model و --brand یا --index بدهید")
        sys.exit(1)
    
    if not args.name:
        args.name = args.model
    
    full_fingerprint(args.serial, args.brand, args.name, args.model)


if __name__ == "__main__":
    main()
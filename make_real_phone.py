#!/usr/bin/env python3
"""
make_real_phone.py - تبدیل امولاتور به گوشی واقعی از نظر User-Agent و فینگرپرینت.

وقتی امولاتور بالا میاد، User-Agent کروم "Android SDK" نمایش میده.
این اسکریپت پراپرتی‌های دستگاه رو عوض می‌کنه تا کروم فکر کنه یه گوشی واقعیه.

مورد استفاده:
  python make_real_phone.py --serial emulator-5554 --model SM-N975F --brand samsung
  python make_real_phone.py --serial emulator-5554 --index 0  # از کاتالوگ

"""
import argparse
import subprocess
import sys

DEFAULT_ADB = "adb"
ADB = DEFAULT_ADB

def adb(*args, serial=None, check=False, timeout=30):
    cmd = [ADB] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} -> {r.stderr.strip() or r.stdout.strip()}")
    return (r.stdout or "").strip()

def shell(serial, cmd, **kw):
    return adb("shell", cmd, serial=serial, **kw)

def set_property(prop, value, serial):
    """تنظیم پراپرتی اندروید"""
    shell(serial, f"setprop {prop} {value}")
    print(f"  ✓ {prop} = {value}")

def make_real_phone(serial, model_code, brand, model_name=None):
    """تبدیل امولاتور به گوشی واقعی از نظر User-Agent"""
    print(f"\n📱 در حال تبدیل {serial} به گوشی واقعی...")
    
    # پراپرتی‌های مهم برای User-Agent
    set_property("ro.product.model", model_code, serial)
    set_property("ro.product.brand", brand, serial)
    set_property("ro.product.manufacturer", brand, serial)
    set_property("ro.product.name", model_code, serial)
    
    # اگر نام کامل مدل داریم
    if model_name:
        set_property("ro.product.fullname", f"{brand} {model_name}", serial)
    
    # فینگرپرینت (مهم برای تشخیص)
    fingerprint = f"{brand}/{model_code}/{model_code}:14/UP1A.231005.007/1234567:user/release-keys"
    set_property("ro.build.fingerprint", fingerprint, serial)
    set_property("ro.build.description", f"{model_code} 14 UP1A.231005.007", serial)
    
    # ریستارت کروم تا User-Agent جدید اعمال بشه
    shell(serial, "am force-stop com.android.chrome")
    print("\n✅ کروم ریستارت شد. حالا User-Agent واقعی رو نشون میده!")
    
    # نمایش User-Agent جدید
    import time
    time.sleep(2)
    ua = shell(serial, "dumpsys activity top | grep 'User-Agent' | head -1")
    if ua:
        print(f"🔍 User-Agent جدید: {ua}")

def main():
    p = argparse.ArgumentParser(description="تبدیل امولاتور به گوشی واقعی")
    p.add_argument("--serial", required=True, help="سریال امولاتور (مثلاً emulator-5554)")
    p.add_argument("--model", help="کد مدل گوشی (مثلاً SM-N975F)")
    p.add_argument("--brand", help="برند گوشی (مثلاً samsung)")
    p.add_argument("--name", help="نام کامل مدل (اختیاری)")
    p.add_argument("--index", type=int, help="شماره مدل از کاتالوگ (به جای --model و --brand)")
    args = p.parse_args()
    
    if args.index is not None:
        sys.path.insert(0, ".")
        from devices_catalog import DEVICES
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
    
    make_real_phone(args.serial, args.model, args.brand, args.name)

if __name__ == "__main__":
    main()
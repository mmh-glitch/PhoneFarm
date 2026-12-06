#!/usr/bin/env python3
"""
avd_factory.py - ساخت، اجرا و پاک‌سازی خودکار گوشی‌های مجازی یک‌بارمصرف (Ephemeral AVD).

ویژگی‌ها:
- ذخیره پوشه‌های حجیم .avd روی درایو E (E:\\PhoneFarmAVDs) تا درایو C پر نشود.
- حذف خودکار گوشی‌های موقت قبلی (PF_*) از دیسک (چه در C و چه در E) پیش از ساخت گوشی جدید.
- بوت سرد (Cold Boot) با پارتیشن userdata کاملاً خام، بدون اسنپ‌شات و با ابعاد/تراکم دقیق مدل انتخابی.
"""
import argparse
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
import time
from pathlib import Path

from devices_catalog import DEVICES

AVD_INI_DIR = Path.home() / ".android" / "avd"
EPHEMERAL_STORAGE_DIR = Path("E:/PhoneFarmAVDs") if Path("E:/").exists() else AVD_INI_DIR
SDK_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"
EMULATOR_EXE = SDK_DIR / "emulator" / "emulator.exe"
DEFAULT_ADB = Path(os.environ.get("LOCALAPPDATA", "")) / "PhoneFarmPro" / "scrcpy-win64-v3.3.4" / "adb.exe"
ADB_EXE = str(DEFAULT_ADB) if DEFAULT_ADB.exists() else str(SDK_DIR / "platform-tools" / "adb.exe")
BASE_AVD_CONFIG = AVD_INI_DIR / "Medium_Phone.avd" / "config.ini"
DEFAULT_SYSDIR = "system-images\\android-36.1\\google_apis\\x86_64\\"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _adb(*args: str, serial: str | None = None, timeout: int = 20) -> str:
    cmd = [ADB_EXE] + (["-s", serial] if serial else []) + list(args)
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, creationflags=NOWIN,
        )
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _parse_ini(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip()
    return data


def _write_ini(path: Path, data: dict[str, str]) -> None:
    lines = [f"{k}={v}" for k, v in data.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _safe_slug(text: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", text.strip()).strip("_")
    return slug[:24] or "Phone"


def full_model_name(brand: str, model: str) -> str:
    return model if model.lower().startswith(brand.lower()) else f"{brand} {model}"


def running_emulators() -> list[tuple[str, str]]:
    """لیست امولاتورهای در حال اجرا به صورت [(serial, avd_name), ...]."""
    out = _adb("devices")
    result: list[tuple[str, str]] = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[0].startswith("emulator-") and parts[1] in ("device", "offline", "bootloader"):
            serial = parts[0]
            name_out = _adb("emu", "avd", "name", serial=serial, timeout=5)
            avd_name = name_out.splitlines()[0].strip() if name_out else ""
            result.append((serial, avd_name))
    return result


def stop_emulators(only_ephemeral: bool = False, wait_sec: int = 20) -> list[str]:
    """بستن تمیز امولاتورهای در حال اجرا و صبر تا آزاد شدن قفل فایل‌ها."""
    emos = running_emulators()
    targets = [
        (serial, name) for serial, name in emos
        if not only_ephemeral or name.startswith("PF_")
    ]
    if not targets:
        return []

    stopped = []
    for serial, name in targets:
        _adb("emu", "kill", serial=serial, timeout=10)
        stopped.append(f"{serial} ({name or 'unknown'})")

    t0 = time.time()
    target_serials = {s for s, _ in targets}
    while time.time() - t0 < wait_sec:
        active = {s for s, _ in running_emulators()}
        if not (active & target_serials):
            time.sleep(1.5)
            break
        time.sleep(1.0)
    return stopped


def cleanup_ephemeral_avds(exclude_names: set[str] | None = None) -> tuple[int, float]:
    """حذف تمام فایل‌ها و پوشه‌های موقت PF_* که در حال اجرا نیستند (از C و E).
    خروجی: (تعداد AVD حذف‌شده, حجم آزادشده به مگابایت)."""
    exclude = set(exclude_names or set())
    for _, active_name in running_emulators():
        if active_name:
            exclude.add(active_name)

    removed_count = 0
    freed_bytes = 0

    def _dir_size(p: Path) -> int:
        total = 0
        for f in p.rglob("*"):
            try:
                if f.is_file():
                    total += f.stat().st_size
            except OSError:
                pass
        return total

    # ۱) بررسی فایل‌های PF_*.ini در ~/.android/avd
    if AVD_INI_DIR.exists():
        for ini in list(AVD_INI_DIR.glob("PF_*.ini")):
            avd_name = ini.stem
            if avd_name in exclude:
                continue
            cfg = _parse_ini(ini)
            target_dir = Path(cfg["path"]) if cfg.get("path") else (AVD_INI_DIR / f"{avd_name}.avd")
            if target_dir.exists():
                sz = _dir_size(target_dir)
                shutil.rmtree(target_dir, ignore_errors=True)
                if not target_dir.exists():
                    freed_bytes += sz
            try:
                ini.unlink()
                removed_count += 1
            except OSError:
                pass

    # ۲) پاک‌سازی پوشه‌های یتیم PF_*.avd در هر دو مسیر C و E
    for root in {AVD_INI_DIR, EPHEMERAL_STORAGE_DIR}:
        if not root.exists():
            continue
        for folder in list(root.glob("PF_*.avd")):
            avd_name = folder.stem
            if avd_name in exclude:
                continue
            sz = _dir_size(folder)
            shutil.rmtree(folder, ignore_errors=True)
            if not folder.exists():
                freed_bytes += sz
                removed_count += 1

    return removed_count, round(freed_bytes / (1024 * 1024), 1)


def find_model_index(brand: str = "", model: str = "", code: str = "") -> int | None:
    """یافتن شماره مدل در DEVICES بر اساس کد یا نام مدل."""
    for idx, (b, m, c, _, _, _) in enumerate(DEVICES):
        if code and c and c.lower() == code.lower():
            return idx
        if model and m.lower() == model.lower() and (not brand or b.lower() == brand.lower()):
            return idx
    return None


def create_avd(
    brand: str,
    model_name: str,
    model_code: str,
    width: int,
    height: int,
    dpi: int,
    storage_root: Path | None = None,
) -> tuple[str, Path]:
    """ساخت یک AVD کاملاً خام و نو با پوشه اختصاصی روی درایو E و بدون هیچ داده قبلی."""
    AVD_INI_DIR.mkdir(parents=True, exist_ok=True)
    root = storage_root or EPHEMERAL_STORAGE_DIR
    root.mkdir(parents=True, exist_ok=True)

    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    ident = _safe_slug(model_code if model_code else model_name)
    avd_name = f"PF_{ident}_{suffix}"
    avd_folder = root / f"{avd_name}.avd"
    avd_folder.mkdir(parents=True, exist_ok=True)

    cfg = _parse_ini(BASE_AVD_CONFIG)
    # حذف کلیدهای وابسته به پوسته‌ی ثابت قبلی تا رزولوشن واقعی مدل اعمال شود
    for stale_key in ("hw.device.hash2", "fastboot.chosenSnapshotFile"):
        cfg.pop(stale_key, None)

    cfg["image.sysdir.1"] = DEFAULT_SYSDIR
    cfg["tag.id"] = "google_apis"
    cfg["tag.ids"] = "google_apis"
    cfg["tag.display"] = "Google APIs"
    cfg["tag.displaynames"] = "Google APIs"

    cfg["AvdId"] = avd_name
    cfg["avd.ini.displayname"] = f"{full_model_name(brand, model_name)} ({suffix})"
    cfg["hw.device.manufacturer"] = brand
    cfg["hw.device.name"] = model_code if model_code else _safe_slug(model_name)
    cfg["hw.lcd.width"] = str(width)
    cfg["hw.lcd.height"] = str(height)
    cfg["hw.lcd.density"] = str(dpi)
    cfg["skin.dynamic"] = "yes"
    cfg["skin.name"] = f"{width}x{height}"
    cfg["skin.path"] = "_no_skin"
    cfg["showDeviceFrame"] = "no"
    cfg["hw.keyboard"] = "yes"
    cfg["PlayStore.enabled"] = "false"
    cfg["fastboot.forceColdBoot"] = "yes"
    cfg["fastboot.forceFastBoot"] = "no"
    cfg["fastboot.forceChosenSnapshotBoot"] = "no"
    cfg["disk.dataPartition.size"] = "2G"
    cfg["sdcard.size"] = "256M"
    cfg.setdefault("abi.type", "x86_64")
    cfg.setdefault("hw.cpu.arch", "x86_64")
    cfg.setdefault("hw.cpu.ncore", "4")
    cfg.setdefault("hw.gpu.enabled", "yes")
    cfg.setdefault("hw.gpu.mode", "auto")
    cfg.setdefault("hw.ramSize", "2048")

    _write_ini(avd_folder / "config.ini", cfg)

    # نکته مهم: وقتی پوشه روی درایو E است، کلید path.rel نباید نوشته شود تا emulator مسیر دقیق path را بخواند
    ini_data = {
        "avd.ini.encoding": "UTF-8",
        "path": str(avd_folder),
        "target": "android-36.1",
    }
    if avd_folder.parent.resolve() == AVD_INI_DIR.resolve():
        ini_data["path.rel"] = f"avd\\{avd_name}.avd"
    _write_ini(AVD_INI_DIR / f"{avd_name}.ini", ini_data)

    return avd_name, avd_folder


def launch_avd(avd_name: str) -> None:
    """اجرای امولاتور با بوت سرد و بدون بارگذاری یا ذخیره اسنپ‌شات."""
    if not EMULATOR_EXE.exists():
        raise FileNotFoundError(f"فایل emulator.exe پیدا نشد: {EMULATOR_EXE}")
    cmd = [
        str(EMULATOR_EXE),
        "-avd", avd_name,
        "-no-snapshot-load",
        "-no-snapshot-save",
        "-wipe-data",
        "-gpu", "host",
    ]
    base_flags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    )
    CREATE_BREAKAWAY_FROM_JOB = 0x01000000
    try:
        subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=base_flags | CREATE_BREAKAWAY_FROM_JOB,
        )
    except OSError:
        subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=base_flags,
        )


def wait_for_avd_boot(avd_name: str, timeout: int = 180) -> str:
    """صبر تا بالا آمدن کامل اندروید امولاتور مشخص‌شده و بازگرداندن serial آن (مثلاً emulator-5554)."""
    t0 = time.time()
    target_serial: str | None = None
    while time.time() - t0 < timeout:
        for serial, name in running_emulators():
            if name == avd_name:
                target_serial = serial
                break
        if target_serial:
            booted = _adb("shell", "getprop", "sys.boot_completed", serial=target_serial, timeout=10)
            if booted.strip() == "1":
                pm_ready = _adb("shell", "pm", "path", "android", serial=target_serial, timeout=10)
                if "package:" in pm_ready:
                    time.sleep(3)
                    return target_serial
        time.sleep(2.5)
    raise TimeoutError(f"امولاتور {avd_name} در مهلت {timeout} ثانیه کامل بوت نشد.")


def spawn_fresh_phone(
    index: int | None = None,
    brand: str = "",
    model_name: str = "",
    model_code: str = "",
    width: int = 1080,
    height: int = 2400,
    dpi: int = 420,
    replace_running: bool = True,
    wait_boot: bool = False,
    boot_timeout: int = 180,
) -> dict:
    """چرخه کامل: بستن گوشی قبلی -> پاک‌سازی دیسک -> ساخت AVD آکبند روی E -> اجرا (و صبر برای بوت)."""
    if index is not None:
        brand, model_name, model_code, width, height, dpi = DEVICES[index]

    stopped = stop_emulators(only_ephemeral=False) if replace_running else []
    removed, freed_mb = cleanup_ephemeral_avds()

    avd_name, avd_folder = create_avd(brand, model_name, model_code, width, height, dpi)
    launch_avd(avd_name)

    serial = None
    if wait_boot:
        serial = wait_for_avd_boot(avd_name, timeout=boot_timeout)

    return {
        "avd_name": avd_name,
        "avd_path": str(avd_folder),
        "serial": serial,
        "brand": brand,
        "model": model_name,
        "code": model_code,
        "width": width,
        "height": height,
        "dpi": dpi,
        "stopped_previous": stopped,
        "cleaned_count": removed,
        "freed_mb": freed_mb,
    }


def main() -> None:
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8")
        except Exception:
            pass

    p = argparse.ArgumentParser(description="ساخت، اجرا و پاک‌سازی گوشی مجازی یک‌بارمصرف (Ephemeral AVD)")
    p.add_argument("--index", type=int, help="شماره ردیف مدل در devices_catalog.py")
    p.add_argument("--random", action="store_true", help="انتخاب تصادفی یک مدل از کاتالوگ")
    p.add_argument("--launch", action="store_true", help="بلافاصله بعد از ساخت، امولاتور را اجرا کن")
    p.add_argument("--wait", action="store_true", help="صبر کن تا اندروید کامل بوت شود و serial را برگردان")
    p.add_argument("--keep-running", action="store_true", help="امولاتورهای قبلی بسته نشوند")
    p.add_argument("--cleanup", action="store_true", help="فقط امولاتورها را ببند و همه AVDهای موقت PF_* را پاک کن")
    p.add_argument("--only-pf", action="store_true", help="در حالت --cleanup فقط امولاتورهای PF_* بسته شوند")
    p.add_argument("--json", action="store_true", help="چاپ خروجی نهایی به صورت JSON در آخرین خط")
    args = p.parse_args()

    if args.cleanup:
        stopped = stop_emulators(only_ephemeral=args.only_pf)
        removed, freed_mb = cleanup_ephemeral_avds()
        msg = (
            f"امولاتورهای بسته‌شده: {stopped or 'هیچ'} | "
            f"گوشی‌های موقت پاک‌شده: {removed} ({freed_mb} MB آزاد شد)"
        )
        print(msg)
        if args.json:
            print(json.dumps({"ok": True, "stopped": stopped, "removed": removed, "freed_mb": freed_mb}, ensure_ascii=False))
        return

    if args.random:
        idx = random.randrange(len(DEVICES))
    elif args.index is not None and 0 <= args.index < len(DEVICES):
        idx = args.index
    else:
        print(f"لطفاً --index (بین 0 تا {len(DEVICES) - 1}) یا --random یا --cleanup بدهید.", file=sys.stderr)
        sys.exit(1)

    brand, model_name, model_code, width, height, dpi = DEVICES[idx]

    if not args.launch:
        removed, freed_mb = cleanup_ephemeral_avds()
        avd_name, avd_folder = create_avd(brand, model_name, model_code, width, height, dpi)
        print(f"پاک‌سازی قبلی: {removed} مورد ({freed_mb} MB) | AVD ساخته شد: {avd_name} -> {avd_folder}")
        if args.json:
            print(json.dumps({"ok": True, "avd_name": avd_name, "path": str(avd_folder)}, ensure_ascii=False))
        return

    print(f"🧹 در حال بستن امولاتور قبلی و پاک‌سازی فایل‌های موقت…", flush=True)
    stopped = stop_emulators(only_ephemeral=False) if not args.keep_running else []
    removed, freed_mb = cleanup_ephemeral_avds()
    if stopped or removed:
        print(f"  ✔ بسته شد: {stopped or 'هیچ'} | پاک‌سازی دیسک: {removed} مورد ({freed_mb} MB آزاد شد)", flush=True)

    avd_name, avd_folder = create_avd(brand, model_name, model_code, width, height, dpi)
    print(
        f"📱 گوشی کاملاً نو ساخته شد: {brand} {model_name} "
        f"({width}x{height} @ {dpi}dpi)\n   مسیر موقت: {avd_folder}",
        flush=True,
    )
    launch_avd(avd_name)
    print(f"🚀 در حال بوت سرد {avd_name} (گوشی خام و بدون هیچ داده قبلی)…", flush=True)

    serial = None
    if args.wait:
        serial = wait_for_avd_boot(avd_name)
        print(f"✔ گوشی جدید آماده کار است! ({serial} -> {brand} {model_name})", flush=True)

    if args.json:
        print(json.dumps({
            "ok": True,
            "avd_name": avd_name,
            "path": str(avd_folder),
            "serial": serial,
            "brand": brand,
            "model": model_name,
            "width": width,
            "height": height,
            "dpi": dpi,
        }, ensure_ascii=False))


if __name__ == "__main__":
    main()

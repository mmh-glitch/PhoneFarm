#!/usr/bin/env python3
"""
generate_profiles.py - تولید پروفایل‌های آزمایشی ایرانی (بدون هیچ تکراری) با مدل گوشی یکتا برای هر پروفایل.

- timezone: Asia/Tehran ، locale: fa_IR
- full_name، id، birth_date و ترکیب interests هرکدام یکتا هستند.
- هر پروفایل یک مدل گوشی (سامسونگ/شیائومی/ردمی/پوکو) از devices_catalog.py می‌گیرد؛ تا وقتی تعداد پروفایل ≤ تعداد
  مدل‌هاست هیچ مدلی تکرار نمی‌شود.

مثال:
  python generate_profiles.py                      # به تعداد همه مدل‌ها پروفایل می‌سازد -> profiles_iran.json
  python generate_profiles.py --count 40 --seed 7 --out profiles_iran.json
"""
import argparse
import json
import random
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

from devices_catalog import catalog

HERE = Path(__file__).parent

MALE = ["محمد", "علی", "رضا", "حسین", "مهدی", "امیر", "امیرحسین", "امیرعلی", "سجاد", "پوریا", "آرش", "بهزاد", "کامران", "فرهاد",
        "حمید", "مجتبی", "مسعود", "سعید", "ایمان", "نیما", "پیمان", "بابک", "کیان", "آریا", "شاهین", "میلاد", "یاسین", "ماهان",
        "فرزاد", "کاوه", "سینا", "مرتضی", "وحید", "احسان", "ابوالفضل", "صادق", "علیرضا", "محسن", "داریوش", "هومن"]
FEMALE = ["فاطمه", "زهرا", "مریم", "سارا", "نگار", "الهام", "نرگس", "مهسا", "نازنین", "ریحانه", "پریسا", "شیدا", "سمیرا", "آزاده",
          "الناز", "هانیه", "ستایش", "یاسمن", "ندا", "لیلا", "مینا", "شبنم", "پگاه", "کیمیا", "روژین", "غزل", "آیدا", "باران",
          "رها", "سحر", "فرزانه", "مژگان", "نسترن", "پرستو", "ترانه", "نیلوفر", "ژاله", "بهار", "آتنا", "دنیا"]
LAST = ["احمدی", "محمدی", "حسینی", "رضایی", "موسوی", "کریمی", "جعفری", "صادقی", "هاشمی", "قاسمی", "اکبری", "نوری", "رحیمی",
        "عباسی", "کاظمی", "حیدری", "یوسفی", "مرادی", "طاهری", "فرهادی", "نجفی", "سلطانی", "باقری", "خلیلی", "امینی", "شریفی",
        "زارعی", "رستمی", "اسدی", "رشیدی", "فتحی", "مهدوی", "پورمحمدی", "ایزدی", "دهقان", "کیانی", "شهابی", "سعیدی", "ملکی",
        "بهرامی", "منصوری", "قنبری", "ابراهیمی", "غفاری", "تقوی", "عزیزی", "نعمتی", "حسن‌زاده", "علیزاده", "کاشانی"]

# مجموعه علاقه‌مندی‌ها (category -> keywordها)
INTERESTS = {
    "technology": ["ai", "gadgets", "smart-home", "mobile", "gaming", "programming"],
    "finance": ["real-estate", "stocks", "crypto", "banking"],
    "food": ["baking", "coffee", "cooking", "street-food", "restaurants"],
    "media": ["movies", "tv-series", "music", "podcasts"],
    "sports": ["football", "fitness", "running", "volleyball"],
    "travel": ["flights", "hotels", "tours", "camping"],
    "home": ["appliances", "furniture", "repair", "decor"],
    "fashion": ["clothing", "shoes", "accessories"],
    "health": ["nutrition", "yoga", "wellness"],
    "auto": ["cars", "motorcycles", "car-care"],
}
AGE_BUCKETS = [(18, 24), (25, 34), (35, 44), (45, 54)]


def age_group(birth, today):
    age = (today - birth).days // 365
    for lo, hi in AGE_BUCKETS:
        if lo <= age <= hi:
            return f"{lo}-{hi}"
    return "55+" if age > 54 else "<18"


def make_random_profile(rng: random.Random | None = None, model_index: int | None = None) -> dict:
    """تولید پویا و لحظه‌ای یک پروفایل ایرانی کاملاً جدید به همراه یک مدل گوشی از کاتالوگ (بدون سقف تعداد)."""
    r = rng or random.SystemRandom()
    devices = catalog()
    dev = devices[model_index] if (model_index is not None and 0 <= model_index < len(devices)) else r.choice(devices)
    today = date.today()
    gender = r.choice(["male", "female"])
    name = f"{r.choice(MALE if gender == 'male' else FEMALE)} {r.choice(LAST)}"
    birth = date(1975, 1, 1) + timedelta(days=r.randrange(0, (date(2006, 12, 31) - date(1975, 1, 1)).days))
    cats = r.sample(sorted(INTERESTS), r.randint(1, 3))
    ints = sorted({(c, k) for c in cats for k in r.sample(INTERESTS[c], r.randint(1, min(3, len(INTERESTS[c]))))})
    return {
        "id": str(uuid.uuid4()),
        "full_name": name,
        "gender": gender,
        "birth_date": birth.isoformat(),
        "age_group": age_group(birth, today),
        "interests": [{"category": c, "keyword": k} for c, k in ints],
        "locale": "fa_IR",
        "timezone": "Asia/Tehran",
        "device": dev,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, help="تعداد پروفایل (پیش‌فرض: تعداد همه مدل‌های فهرست)")
    ap.add_argument("--seed", type=int, default=2026, help="برای تولید دوباره‌ی همان فایل")
    ap.add_argument("--out", default=str(HERE / "profiles_iran.json"))
    a = ap.parse_args()

    devices = catalog()
    count = a.count if a.count is not None else len(devices)
    if count > len(devices):
        print(f"خطا: فقط {len(devices)} مدل در فهرست است؛ برای {count} پروفایل مدل تکراری لازم می‌شود. "
              f"مدل‌های بیشتر به devices_catalog.py اضافه کنید یا --count را کم کنید.")
        return 1
    rng = random.Random(a.seed)
    rng.shuffle(devices)  # هر پروفایل مدل متفاوتی می‌گیرد
    today = date(2026, 11, 20)

    profiles, names, births, interest_sets = [], set(), set(), set()
    guard = 0
    while len(profiles) < count:
        guard += 1
        if guard > count * 200:
            print("خطا: تولید پروفایل یکتا ممکن نشد.")
            return 1
        gender = rng.choice(["male", "female"])
        name = f"{rng.choice(MALE if gender == 'male' else FEMALE)} {rng.choice(LAST)}"
        birth = date(1975, 1, 1) + timedelta(days=rng.randrange(0, (date(2006, 12, 31) - date(1975, 1, 1)).days))
        cats = rng.sample(sorted(INTERESTS), rng.randint(1, 3))
        ints = sorted({(c, k) for c in cats for k in rng.sample(INTERESTS[c], rng.randint(1, min(3, len(INTERESTS[c]))))})
        key = tuple(ints)
        if name in names or birth in births or key in interest_sets:
            continue
        names.add(name); births.add(birth); interest_sets.add(key)
        dev = devices[len(profiles)]
        profiles.append({
            "id": str(uuid.UUID(int=rng.getrandbits(128), version=4)),
            "full_name": name,
            "gender": gender,
            "birth_date": birth.isoformat(),
            "age_group": age_group(birth, today),
            "interests": [{"category": c, "keyword": k} for c, k in ints],
            "locale": "fa_IR",
            "timezone": "Asia/Tehran",
            "device": dev,
        })

    Path(a.out).write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    brands = {}
    for p in profiles:
        brands[p["device"]["brand"]] = brands.get(p["device"]["brand"], 0) + 1
    print(f"{len(profiles)} پروفایل یکتا ساخته شد -> {a.out}")
    print(f"برندها: {brands}   |   منطقه زمانی: Asia/Tehran   |   مدل‌های تکراری: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())

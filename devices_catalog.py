"""
devices_catalog.py - فهرست مدل‌های گوشی سامسونگ و شیائومی (شامل Redmi و POCO).

⚠ مشخصات (رزولوشن/تراکم) تقریبی و بر اساس تنظیمات پیش‌فرض نمایشگر هر مدل است؛ برای شبیه‌سازی اندازه صفحه کافی است
ولی دقیق ۱۰۰٪ نیست. «همه مدل‌های موجود در جهان» عملاً ممکن نیست؛ این فهرست پرتعدادترین مدل‌های ۲۰۱۹ تا ۲۰۲۵ را دارد
و با افزودن یک خط به DEVICES قابل گسترش است.
هر ردیف: (برند, نام مدل, کد مدل, عرض px, ارتفاع px, تراکم dpi)
"""

S = "Samsung"
X = "Xiaomi"

DEVICES = [
    # ---------------- Samsung Galaxy S / Note
    (S, "Galaxy S10e", "SM-G970F", 1080, 2280, 438), (S, "Galaxy S10", "SM-G973F", 1080, 2280, 420),
    (S, "Galaxy S10+", "SM-G975F", 1080, 2280, 420), (S, "Galaxy S20", "SM-G980F", 1080, 2400, 420),
    (S, "Galaxy S20+", "SM-G985F", 1080, 2400, 420), (S, "Galaxy S20 Ultra", "SM-G988B", 1080, 2400, 420),
    (S, "Galaxy S20 FE", "SM-G780F", 1080, 2400, 420), (S, "Galaxy S21", "SM-G991B", 1080, 2400, 421),
    (S, "Galaxy S21+", "SM-G996B", 1080, 2400, 394), (S, "Galaxy S21 Ultra", "SM-G998B", 1080, 2400, 421),
    (S, "Galaxy S21 FE", "SM-G990B", 1080, 2340, 411), (S, "Galaxy S22", "SM-S901B", 1080, 2340, 420),
    (S, "Galaxy S22+", "SM-S906B", 1080, 2340, 390), (S, "Galaxy S22 Ultra", "SM-S908B", 1080, 2316, 450),
    (S, "Galaxy S23", "SM-S911B", 1080, 2340, 420), (S, "Galaxy S23+", "SM-S916B", 1080, 2340, 390),
    (S, "Galaxy S23 Ultra", "SM-S918B", 1080, 2316, 450), (S, "Galaxy S23 FE", "SM-S711B", 1080, 2340, 390),
    (S, "Galaxy S24", "SM-S921B", 1080, 2340, 420), (S, "Galaxy S24+", "SM-S926B", 1080, 2340, 390),
    (S, "Galaxy S24 Ultra", "SM-S928B", 1080, 2340, 450), (S, "Galaxy S24 FE", "SM-S721B", 1080, 2340, 390),
    (S, "Galaxy S25", "SM-S931B", 1080, 2340, 420), (S, "Galaxy S25+", "SM-S936B", 1080, 2340, 390),
    (S, "Galaxy S25 Ultra", "SM-S938B", 1080, 2340, 450),
    (S, "Galaxy Note10", "SM-N970F", 1080, 2280, 420), (S, "Galaxy Note10+", "SM-N975F", 1080, 2280, 420),
    (S, "Galaxy Note20", "SM-N980F", 1080, 2400, 420), (S, "Galaxy Note20 Ultra", "SM-N985F", 1080, 2400, 420),
    # ---------------- Samsung Galaxy A
    (S, "Galaxy A03", "SM-A035F", 720, 1600, 280), (S, "Galaxy A04", "SM-A045F", 720, 1600, 280),
    (S, "Galaxy A05", "SM-A055F", 720, 1600, 280), (S, "Galaxy A05s", "SM-A057F", 1080, 2400, 400),
    (S, "Galaxy A06", "SM-A065F", 720, 1600, 280), (S, "Galaxy A10", "SM-A105F", 720, 1520, 280),
    (S, "Galaxy A12", "SM-A125F", 720, 1600, 280), (S, "Galaxy A13", "SM-A135F", 1080, 2408, 400),
    (S, "Galaxy A14", "SM-A145F", 1080, 2408, 400), (S, "Galaxy A15", "SM-A155F", 1080, 2340, 400),
    (S, "Galaxy A16", "SM-A165F", 1080, 2340, 400), (S, "Galaxy A20", "SM-A205F", 720, 1560, 280),
    (S, "Galaxy A21s", "SM-A217F", 720, 1600, 280), (S, "Galaxy A22", "SM-A225F", 720, 1600, 280),
    (S, "Galaxy A23", "SM-A235F", 1080, 2408, 400), (S, "Galaxy A24", "SM-A245F", 1080, 2340, 400),
    (S, "Galaxy A25", "SM-A256B", 1080, 2340, 400), (S, "Galaxy A30", "SM-A305F", 1080, 2340, 420),
    (S, "Galaxy A30s", "SM-A307F", 720, 1560, 280), (S, "Galaxy A31", "SM-A315F", 1080, 2400, 400),
    (S, "Galaxy A32", "SM-A325F", 1080, 2400, 400), (S, "Galaxy A33 5G", "SM-A336B", 1080, 2400, 400),
    (S, "Galaxy A34 5G", "SM-A346B", 1080, 2340, 400), (S, "Galaxy A35 5G", "SM-A356B", 1080, 2340, 400),
    (S, "Galaxy A36 5G", "SM-A366B", 1080, 2340, 400), (S, "Galaxy A42 5G", "SM-A426B", 720, 1560, 280),
    (S, "Galaxy A50", "SM-A505F", 1080, 2340, 420), (S, "Galaxy A51", "SM-A515F", 1080, 2400, 420),
    (S, "Galaxy A52", "SM-A525F", 1080, 2400, 400), (S, "Galaxy A53 5G", "SM-A536B", 1080, 2400, 400),
    (S, "Galaxy A54 5G", "SM-A546B", 1080, 2340, 400), (S, "Galaxy A55 5G", "SM-A556B", 1080, 2340, 400),
    (S, "Galaxy A56 5G", "SM-A566B", 1080, 2340, 400), (S, "Galaxy A70", "SM-A705F", 1080, 2400, 400),
    (S, "Galaxy A71", "SM-A715F", 1080, 2400, 420), (S, "Galaxy A72", "SM-A725F", 1080, 2400, 400),
    (S, "Galaxy A73 5G", "SM-A736B", 1080, 2400, 400),
    # ---------------- Samsung Galaxy M / F
    (S, "Galaxy M12", "SM-M127F", 720, 1600, 280), (S, "Galaxy M13", "SM-M135F", 1080, 2408, 400),
    (S, "Galaxy M14 5G", "SM-M146B", 1080, 2408, 400), (S, "Galaxy M15 5G", "SM-M156B", 1080, 2340, 400),
    (S, "Galaxy M23 5G", "SM-M236B", 1080, 2408, 400), (S, "Galaxy M32", "SM-M325F", 1080, 2400, 400),
    (S, "Galaxy M33 5G", "SM-M336B", 1080, 2408, 400), (S, "Galaxy M34 5G", "SM-M346B", 1080, 2340, 400),
    (S, "Galaxy M35 5G", "SM-M356B", 1080, 2340, 400), (S, "Galaxy M51", "SM-M515F", 1080, 2400, 400),
    (S, "Galaxy M52 5G", "SM-M526B", 1080, 2400, 400), (S, "Galaxy M53 5G", "SM-M536B", 1080, 2400, 400),
    (S, "Galaxy M54 5G", "SM-M546B", 1080, 2400, 400), (S, "Galaxy F13", "SM-E135F", 1080, 2408, 400),
    (S, "Galaxy F23 5G", "SM-E236B", 1080, 2408, 400), (S, "Galaxy F54 5G", "SM-E546B", 1080, 2400, 400),
    # ---------------- Samsung foldables
    (S, "Galaxy Z Flip3 5G", "SM-F711B", 1080, 2640, 420), (S, "Galaxy Z Flip4", "SM-F721B", 1080, 2640, 420),
    (S, "Galaxy Z Flip5", "SM-F731B", 1080, 2640, 420), (S, "Galaxy Z Flip6", "SM-F741B", 1080, 2640, 420),
    (S, "Galaxy Z Fold3 5G", "SM-F926B", 1768, 2208, 420), (S, "Galaxy Z Fold4", "SM-F936B", 1812, 2176, 420),
    (S, "Galaxy Z Fold5", "SM-F946B", 1812, 2176, 420), (S, "Galaxy Z Fold6", "SM-F956B", 1856, 2160, 420),
    # ---------------- Xiaomi Mi / Xiaomi numbered
    (X, "Xiaomi Mi 9", "", 1080, 2340, 440), (X, "Xiaomi Mi 9T", "", 1080, 2340, 440),
    (X, "Xiaomi Mi 10", "", 1080, 2340, 440), (X, "Xiaomi Mi 10T Pro", "", 1080, 2400, 440),
    (X, "Xiaomi Mi 11", "", 1080, 2400, 440), (X, "Xiaomi Mi 11 Lite", "", 1080, 2400, 440),
    (X, "Xiaomi Mi 11 Ultra", "", 1080, 2400, 440), (X, "Xiaomi 11T", "", 1080, 2400, 440),
    (X, "Xiaomi 11T Pro", "", 1080, 2400, 440), (X, "Xiaomi 12", "", 1080, 2400, 440),
    (X, "Xiaomi 12 Pro", "", 1080, 2400, 440), (X, "Xiaomi 12T", "", 1080, 2400, 440),
    (X, "Xiaomi 12T Pro", "", 1080, 2400, 440), (X, "Xiaomi 12 Lite", "", 1080, 2400, 440),
    (X, "Xiaomi 13", "", 1080, 2400, 440), (X, "Xiaomi 13 Pro", "", 1080, 2400, 480),
    (X, "Xiaomi 13 Lite", "", 1080, 2400, 440), (X, "Xiaomi 13T", "", 1080, 2400, 440),
    (X, "Xiaomi 13T Pro", "", 1080, 2400, 440), (X, "Xiaomi 14", "", 1080, 2670, 460),
    (X, "Xiaomi 14 Ultra", "", 1080, 2670, 480), (X, "Xiaomi 14T", "", 1080, 2400, 440),
    (X, "Xiaomi 14T Pro", "", 1080, 2400, 440), (X, "Xiaomi 15", "", 1080, 2670, 460),
    (X, "Xiaomi 15 Ultra", "", 1080, 2670, 480), (X, "Xiaomi Mix Fold 3", "", 1080, 2400, 420),
    # ---------------- Redmi
    (X, "Redmi 9", "", 1080, 2340, 400), (X, "Redmi 9A", "", 720, 1600, 270), (X, "Redmi 9C", "", 720, 1600, 270),
    (X, "Redmi 9T", "", 1080, 2340, 400), (X, "Redmi 10", "", 1080, 2400, 400), (X, "Redmi 10A", "", 720, 1600, 270),
    (X, "Redmi 10C", "", 720, 1650, 270), (X, "Redmi 12", "", 1080, 2460, 400), (X, "Redmi 12C", "", 720, 1650, 270),
    (X, "Redmi 13", "", 1080, 2460, 400), (X, "Redmi 13C", "", 720, 1600, 270), (X, "Redmi 14C", "", 720, 1640, 270),
    (X, "Redmi A1", "", 720, 1600, 270), (X, "Redmi A2", "", 720, 1600, 270), (X, "Redmi A3", "", 720, 1600, 270),
    (X, "Redmi Note 8", "", 1080, 2340, 400), (X, "Redmi Note 8 Pro", "", 1080, 2340, 400),
    (X, "Redmi Note 9", "", 1080, 2340, 400), (X, "Redmi Note 9 Pro", "", 1080, 2400, 400),
    (X, "Redmi Note 9S", "", 1080, 2400, 400), (X, "Redmi Note 10", "", 1080, 2400, 400),
    (X, "Redmi Note 10 Pro", "", 1080, 2400, 400), (X, "Redmi Note 10S", "", 1080, 2400, 400),
    (X, "Redmi Note 10 5G", "", 1080, 2400, 400), (X, "Redmi Note 11", "", 1080, 2400, 400),
    (X, "Redmi Note 11 Pro", "", 1080, 2400, 400), (X, "Redmi Note 11S", "", 1080, 2400, 400),
    (X, "Redmi Note 11 Pro+ 5G", "", 1080, 2400, 400), (X, "Redmi Note 12", "", 1080, 2400, 400),
    (X, "Redmi Note 12 Pro", "", 1080, 2400, 440), (X, "Redmi Note 12 Pro+", "", 1080, 2400, 440),
    (X, "Redmi Note 12S", "", 1080, 2400, 400), (X, "Redmi Note 13", "", 1080, 2400, 400),
    (X, "Redmi Note 13 Pro", "", 1220, 2712, 440), (X, "Redmi Note 13 Pro+", "", 1220, 2712, 440),
    (X, "Redmi Note 14", "", 1080, 2400, 400), (X, "Redmi Note 14 Pro", "", 1220, 2712, 440),
    (X, "Redmi Note 14 Pro+", "", 1220, 2712, 440), (X, "Redmi K40", "", 1080, 2400, 440),
    (X, "Redmi K50", "", 1080, 2400, 440), (X, "Redmi K60", "", 1080, 2400, 440),
    # ---------------- POCO
    (X, "POCO X3 NFC", "", 1080, 2400, 400), (X, "POCO X3 Pro", "", 1080, 2400, 400),
    (X, "POCO X4 Pro 5G", "", 1080, 2400, 400), (X, "POCO X5", "", 1080, 2400, 400),
    (X, "POCO X5 Pro", "", 1080, 2400, 400), (X, "POCO X6", "", 1220, 2712, 440),
    (X, "POCO X6 Pro", "", 1220, 2712, 440), (X, "POCO X7", "", 1220, 2712, 440),
    (X, "POCO X7 Pro", "", 1220, 2712, 440), (X, "POCO F3", "", 1080, 2400, 440),
    (X, "POCO F4", "", 1080, 2400, 440), (X, "POCO F4 GT", "", 1080, 2400, 440),
    (X, "POCO F5", "", 1080, 2400, 440), (X, "POCO F5 Pro", "", 1440, 3200, 560),
    (X, "POCO F6", "", 1220, 2712, 440), (X, "POCO F6 Pro", "", 1440, 3200, 560),
    (X, "POCO F7", "", 1220, 2772, 460), (X, "POCO M3", "", 1080, 2340, 400),
    (X, "POCO M4 Pro", "", 1080, 2400, 400), (X, "POCO M5", "", 1080, 2408, 400),
    (X, "POCO M5s", "", 1080, 2400, 400), (X, "POCO M6", "", 720, 1600, 270),
    (X, "POCO M6 Pro", "", 1080, 2460, 400), (X, "POCO C40", "", 720, 1600, 270),
    (X, "POCO C55", "", 720, 1600, 270), (X, "POCO C65", "", 720, 1600, 270), (X, "POCO C75", "", 720, 1640, 270),
]


def catalog():
    """فهرست دیکشنری‌ها؛ نام کامل = برند + نام مدل (برای Samsung بدون تکرار)."""
    out = []
    for brand, name, code, w, h, dpi in DEVICES:
        out.append({"brand": brand, "model": name, "code": code, "width": w, "height": h, "density": dpi})
    keys = [(d["brand"], d["model"]) for d in out]
    assert len(keys) == len(set(keys)), "مدل تکراری در فهرست!"
    return out


if __name__ == "__main__":
    c = catalog()
    print(f"{len(c)} مدل  (Samsung: {sum(d['brand'] == S for d in c)}, Xiaomi/Redmi/POCO: {sum(d['brand'] == X for d in c)})")

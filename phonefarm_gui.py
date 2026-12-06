#!/usr/bin/env python3
"""
phonefarm_gui.py - پنل یکپارچه مزرعه گوشی با پشتیبانی از بی‌نهایت گوشی یک‌بارمصرف (Ephemeral AVD).
- لیست قابل‌جستجو و قابل‌کلیک از مدل‌های گوشی: هر بار کلیک/دوبار-کلیک = بستن و پاک‌سازی قبلی + ساخت و بوت سرد یک AVD کاملاً نو روی درایو E.
- دکمه «گوشی جدید تصادفی» و «بستن و پاک‌سازی گوشی موقت».
- حالت اجرای خودکار با ساخت گوشی یک‌بارمصرف به ازای هر پروفایل + چرخه بی‌نهایت بدون سقف تعداد.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from devices_catalog import DEVICES

HERE = Path(__file__).parent
SHOTS = HERE / "reports" / "profiles"
SETTINGS = HERE / "gui_settings.json"
RUNLOG = HERE / "reports" / "gui_last_run.log"
DEFAULT_ADB = Path(os.environ.get("LOCALAPPDATA", "")) / "PhoneFarmPro" / "scrcpy-win64-v3.3.4" / "adb.exe"
ADB = str(DEFAULT_ADB) if DEFAULT_ADB.exists() else "adb"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

BG = "#F4F6F9"
CARD_BG = "#FFFFFF"
ACCENT = "#2563EB"
PURPLE = "#7C3AED"
SUCCESS = "#16A34A"
DANGER = "#DC2626"
TEXT = "#1E293B"
MUTED = "#64748B"
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_TITLE = ("Segoe UI", 11, "bold")


def python_exe():
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe) if exe.name.lower().startswith("python") else (shutil.which("python") or "python")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("مزرعه گوشی — پنل گوشی‌های جدید و یک‌بارمصرف")
        self.geometry("940x860")
        self.configure(bg=BG)
        self.proc = None
        self.avd_busy = False
        self.q = queue.Queue()
        self.filtered_indices: list[int] = []

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD_BG, relief="solid", borderwidth=1)
        style.configure("TLabel", background=CARD_BG, foreground=TEXT, font=FONT)
        style.configure("Header.TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 13, "bold"))
        style.configure("Status.TLabel", background=BG, foreground=MUTED, font=FONT_BOLD)
        style.configure("TCheckbutton", background=CARD_BG, foreground=TEXT, font=FONT)
        style.configure("TButton", font=FONT, padding=(10, 5))

        self.vars = {
            "url": tk.StringVar(),
            "keywords": tk.StringVar(),
            "sel": tk.StringVar(),
            "profiles": tk.StringVar(value=str(HERE / ("profiles_iran.json" if (HERE / "profiles_iran.json").exists() else "profiles (1).json"))),
            "ephemeral_avd": tk.BooleanVar(value=True),
            "infinite": tk.BooleanVar(value=False),
            "cleanup_after": tk.BooleanVar(value=False),
            "device": tk.BooleanVar(value=True),
            "next": tk.BooleanVar(value=True),
            "rotate": tk.BooleanVar(value=True),
            "rotate_off": tk.StringVar(value="8"),
            "count": tk.StringVar(value="1"),
            "steps": tk.StringVar(value="5"),
            "delay": tk.StringVar(value="1-3"),
            "use_profiles": tk.BooleanVar(value=True),
            "locale": tk.BooleanVar(value=False),
            "form": tk.BooleanVar(value=False),
            "scroll": tk.BooleanVar(value=True),
        }
        self.search_var = tk.StringVar()
        self.load_settings()
        try:
            RUNLOG.parent.mkdir(parents=True, exist_ok=True)
            RUNLOG.write_text("", encoding="utf-8")
        except Exception:
            pass

        self.build()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(150, self.pump)
        self.refresh_devices()
        self.update_used()

    def _card(self, title: str) -> ttk.Frame:
        outer = tk.Frame(self, bg=BG)
        outer.pack(fill="x", padx=14, pady=5)
        tk.Label(outer, text=title, bg=BG, fg=TEXT, font=FONT_TITLE, anchor="e").pack(fill="x", pady=(0, 2))
        card = ttk.Frame(outer, style="Card.TFrame", padding=10)
        card.pack(fill="x")
        return card

    # ------------------------------------------------------------ UI
    def build(self):
        # نوار بالا: عنوان و وضعیت دستگاه
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=14, pady=(8, 2))
        ttk.Label(hdr, text="📱 پنل مزرعه گوشی (گوشی‌های یک‌بارمصرف و بی‌نهایت)", style="Header.TLabel").pack(side="right")
        self.dev_lbl = ttk.Label(hdr, text="در حال بررسی دستگاه…", style="Status.TLabel")
        self.dev_lbl.pack(side="left")

        # کارت ۱: کاتالوگ قابل‌کلیک گوشی‌های جدید (درایو E + پاک‌سازی خودکار)
        c1 = self._card("۱) انتخاب و اجرای گوشی کاملاً نو (هر بار کلیک یا دوبار-کلیک = ساخت یک AVD خام جدید روی درایو E)")
        filter_row = ttk.Frame(c1, style="Card.TFrame")
        filter_row.pack(fill="x", pady=(0, 6))
        ttk.Label(filter_row, text="🔍 جستجوی مدل:").pack(side="right", padx=(4, 6))
        search_entry = ttk.Entry(filter_row, textvariable=self.search_var, width=32, font=FONT)
        search_entry.pack(side="right", padx=4)
        self.search_var.trace_add("write", lambda *_: self.populate_models())

        tk.Button(
            filter_row, text="🎲 اجرای گوشی جدید تصادفی", bg=PURPLE, fg="white", font=FONT_BOLD,
            relief="flat", padx=12, pady=4, cursor="hand2", command=self.launch_random_avd,
        ).pack(side="left", padx=4)
        tk.Button(
            filter_row, text="🚀 اجرای مدل انتخابی (گوشی نو)", bg=ACCENT, fg="white", font=FONT_BOLD,
            relief="flat", padx=12, pady=4, cursor="hand2", command=self.create_and_launch_avd,
        ).pack(side="left", padx=4)

        list_frame = tk.Frame(c1, bg=CARD_BG)
        list_frame.pack(fill="x", pady=2)
        sb = ttk.Scrollbar(list_frame, orient="vertical")
        self.model_list = tk.Listbox(
            list_frame, height=6, font=("Consolas", 10), bg="#F8FAFC", fg=TEXT,
            selectbackground=ACCENT, selectforeground="white", activestyle="none",
            yscrollcommand=sb.set, relief="solid", borderwidth=1, cursor="hand2",
        )
        sb.config(command=self.model_list.yview)
        sb.pack(side="left", fill="y")
        self.model_list.pack(side="right", fill="x", expand=True)
        self.model_list.bind("<Double-Button-1>", lambda _e: self.create_and_launch_avd())
        self.populate_models()

        row1b = ttk.Frame(c1, style="Card.TFrame")
        row1b.pack(fill="x", pady=(6, 0))
        ttk.Button(row1b, text="🧹 بستن و پاک‌سازی گوشی موقت", command=self.cleanup_avds).pack(side="left", padx=4)
        ttk.Button(row1b, text="📱 گوشی ثابت قبلی", command=self.start_emulator).pack(side="right", padx=4)
        ttk.Button(row1b, text="🔄 بررسی اتصال", command=self.refresh_devices).pack(side="right", padx=4)
        ttk.Button(row1b, text="🌐 بررسی آی‌پی گوشی", command=self.check_ip).pack(side="right", padx=4)

        # کارت ۲: جستجو و عملیات خودکار
        c2 = self._card("۲) اجرای خودکار سناریو (جستجوی گوگل / بررسی سایت)")
        grid = ttk.Frame(c2, style="Card.TFrame")
        grid.pack(fill="x")
        ttk.Label(grid, text="آدرس سایت (خالی = گوگل):").grid(row=0, column=1, sticky="e", padx=6, pady=3)
        ttk.Entry(grid, textvariable=self.vars["url"], width=55, justify="left", font=FONT).grid(row=0, column=0, sticky="we", padx=6, pady=3)
        ttk.Label(grid, text="عبارت جستجو (با کاما):").grid(row=1, column=1, sticky="e", padx=6, pady=3)
        ttk.Entry(grid, textvariable=self.vars["keywords"], width=55, justify="right", font=FONT).grid(row=1, column=0, sticky="we", padx=6, pady=3)
        grid.columnconfigure(0, weight=1)

        opts1 = ttk.Frame(c2, style="Card.TFrame")
        opts1.pack(fill="x", pady=(6, 2))
        ttk.Checkbutton(opts1, text="ساخت خودکار گوشی خام یک‌بارمصرف برای هر پروفایل", variable=self.vars["ephemeral_avd"]).pack(side="right", padx=8)
        ttk.Checkbutton(opts1, text="چرخه بی‌نهایت (تولید مداوم گوشی و پروفایل تا توقف)", variable=self.vars["infinite"]).pack(side="right", padx=8)

        opts2 = ttk.Frame(c2, style="Card.TFrame")
        opts2.pack(fill="x", pady=(2, 2))
        ttk.Checkbutton(opts2, text="تعویض آی‌پی ایرانی (حالت هواپیمای گوشی واقعی)", variable=self.vars["rotate"]).pack(side="right", padx=8)
        ttk.Checkbutton(opts2, text="هر بار پروفایل جدید", variable=self.vars["next"]).pack(side="right", padx=8)
        ttk.Checkbutton(opts2, text="اسکرول صفحه", variable=self.vars["scroll"]).pack(side="right", padx=8)
        ttk.Checkbutton(opts2, text="پاک‌سازی گوشی در پایان", variable=self.vars["cleanup_after"]).pack(side="right", padx=8)

        actions = ttk.Frame(c2, style="Card.TFrame")
        actions.pack(fill="x", pady=(6, 2))
        self.start_btn = tk.Button(
            actions, text="▶ شروع عملیات", bg=SUCCESS, fg="white", font=("Segoe UI", 11, "bold"),
            relief="flat", padx=20, pady=6, cursor="hand2", command=self.start,
        )
        self.start_btn.pack(side="right", padx=4)
        self.stop_btn = tk.Button(
            actions, text="■ توقف", bg=DANGER, fg="white", font=FONT_BOLD,
            relief="flat", padx=14, pady=6, state="disabled", command=self.stop,
        )
        self.stop_btn.pack(side="right", padx=4)
        ttk.Button(actions, text="🖼 اسکرین‌شات‌ها", command=self.show_shots).pack(side="left", padx=4)
        ttk.Button(actions, text="📂 پوشه گزارش", command=self.open_reports).pack(side="left", padx=4)

        # کارت ۳: تنظیمات تکمیلی
        c3 = self._card("۳) تنظیمات تکمیلی")
        adv = ttk.Frame(c3, style="Card.TFrame")
        adv.pack(fill="x")
        ttk.Label(adv, text="تعداد پروفایل (در حالت غیردائمی):").grid(row=0, column=5, sticky="e", padx=4, pady=2)
        ttk.Entry(adv, textvariable=self.vars["count"], width=6).grid(row=0, column=4, sticky="w", padx=4, pady=2)
        ttk.Label(adv, text="ثانیه هواپیما:").grid(row=0, column=3, sticky="e", padx=4, pady=2)
        ttk.Entry(adv, textvariable=self.vars["rotate_off"], width=5).grid(row=0, column=2, sticky="w", padx=4, pady=2)
        ttk.Label(adv, text="گام اسکرول:").grid(row=0, column=1, sticky="e", padx=4, pady=2)
        ttk.Entry(adv, textvariable=self.vars["steps"], width=5).grid(row=0, column=0, sticky="w", padx=4, pady=2)

        adv2 = ttk.Frame(c3, style="Card.TFrame")
        adv2.pack(fill="x", pady=(4, 0))
        self.used_lbl = ttk.Label(adv2, text="")
        self.used_lbl.pack(side="right", padx=6)
        ttk.Button(adv2, text="شروع شمارنده از اول", command=self.reset_used).pack(side="left", padx=4)
        ttk.Button(adv2, text="بازسازی فایل پروفایل‌ها", command=self.make_profiles).pack(side="left", padx=4)

        # لاگ زنده
        log_frame = tk.Frame(self, bg=BG)
        log_frame.pack(fill="both", expand=True, padx=14, pady=(4, 10))
        self.log = tk.Text(
            log_frame, height=11, wrap="word", state="disabled", bg="#0F172A", fg="#E2E8F0",
            font=("Consolas", 10), relief="flat", padx=8, pady=8,
        )
        self.log.pack(fill="both", expand=True)

    # ------------------------------------------------------------ helpers
    def populate_models(self):
        q = self.search_var.get().strip().lower()
        self.model_list.delete(0, "end")
        self.filtered_indices.clear()
        for idx, (b, m, c, w, h, dpi) in enumerate(DEVICES):
            code_txt = f" [{c}]" if c else ""
            disp = m if m.lower().startswith(b.lower()) else f"{b} {m}"
            label = f"{idx + 1:03d}. {disp}{code_txt}  —  {w}x{h} @ {dpi}dpi"
            if not q or q in label.lower():
                self.filtered_indices.append(idx)
                self.model_list.insert("end", label)
        if self.filtered_indices:
            self.model_list.selection_set(0)

    def load_settings(self):
        try:
            data = json.loads(SETTINGS.read_text(encoding="utf-8"))
            for k, v in data.items():
                if k in self.vars:
                    self.vars[k].set(v)
        except Exception:
            pass

    def save_settings(self):
        try:
            SETTINGS.write_text(
                json.dumps({k: v.get() for k, v in self.vars.items()}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def say(self, text):
        try:
            RUNLOG.parent.mkdir(parents=True, exist_ok=True)
            with open(RUNLOG, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception:
            pass
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def update_used(self):
        try:
            used = len(json.loads((HERE / "used_profiles.json").read_text(encoding="utf-8")))
        except Exception:
            used = 0
        self.used_lbl.config(text=f"گوشی‌ها/پروفایل‌های اجراشده تاکنون: {used}  (سقف: بی‌نهایت ∞)")

    def reset_used(self):
        subprocess.run([python_exe(), str(HERE / "apply_profiles.py"), "--reset-used"], cwd=str(HERE), creationflags=NOWIN)
        self.say("شمارنده و فهرست پروفایل‌های استفاده‌شده صفر شد.")
        self.update_used()

    def check_ip(self):
        self.say("در حال خواندن آی‌پی از دید امولاتور…")

        def work():
            r = subprocess.run(
                [python_exe(), "-u", str(HERE / "apply_profiles.py"), "--ip-check"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                cwd=str(HERE), creationflags=NOWIN, env=dict(os.environ, PYTHONIOENCODING="utf-8"),
            )
            self.q.put((r.stdout or r.stderr).strip())

        threading.Thread(target=work, daemon=True).start()

    def make_profiles(self):
        r = subprocess.run(
            [python_exe(), str(HERE / "generate_profiles.py")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=str(HERE), creationflags=NOWIN, env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        self.say(r.stdout.strip() or r.stderr.strip())
        if r.returncode == 0:
            self.vars["profiles"].set(str(HERE / "profiles_iran.json"))
            self.update_used()

    def devices(self):
        try:
            out = subprocess.run([ADB, "devices"], capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout
            return [l.split()[0] for l in out.splitlines()[1:] if "\tdevice" in l or l.endswith(" device")]
        except Exception:
            return []

    def _avd_name_of(self, serial: str) -> str:
        try:
            out = subprocess.run(
                [ADB, "-s", serial, "emu", "avd", "name"],
                capture_output=True, text=True, timeout=5, creationflags=NOWIN,
            ).stdout
            return out.splitlines()[0].strip() if out else ""
        except Exception:
            return ""

    def refresh_devices(self):
        d = self.devices()
        emu = [x for x in d if x.startswith("emulator-")]
        real = [x for x in d if not x.startswith("emulator-")]
        if emu:
            emu_labels = []
            for s in emu:
                nm = self._avd_name_of(s)
                emu_labels.append(f"{s} [{nm}]" if nm else s)
            parts = ["✔ گوشی فعال: " + ", ".join(emu_labels)]
        else:
            parts = ["✖ گوشی مجازی خاموش است"]
        if real:
            parts.append(f"گوشی واقعی ({len(real)})")
        self.dev_lbl.config(text="  |  ".join(parts))

    def start_emulator(self):
        bat = HERE / "اجرای گوشی.bat"
        if bat.exists():
            os.startfile(str(bat))
            self.say("گوشی ثابت قبلی در حال روشن شدن است؛ پس از بوت «بررسی اتصال» را بزنید.")
        else:
            messagebox.showerror("خطا", "فایل «اجرای گوشی.bat» پیدا نشد.")

    def _run_avd_factory(self, extra_args: list[str]):
        if self.avd_busy or self.proc:
            messagebox.showinfo("در حال اجرا", "یک عملیات در حال اجراست؛ لطفاً تا پایان آن صبر کنید.")
            return
        self.avd_busy = True

        def work():
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            try:
                p = subprocess.Popen(
                    [python_exe(), "-u", str(HERE / "avd_factory.py")] + extra_args,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace", cwd=str(HERE), env=env, creationflags=NOWIN,
                )
                for line in p.stdout:
                    self.q.put(line.rstrip())
                p.wait()
            except Exception as e:
                self.q.put(f"خطا: {e}")
            finally:
                self.q.put(("AVD_DONE", 0))

        threading.Thread(target=work, daemon=True).start()

    def create_and_launch_avd(self):
        sel = self.model_list.curselection()
        if not sel or sel[0] >= len(self.filtered_indices):
            messagebox.showwarning("هشدار", "لطفاً یک مدل گوشی از لیست انتخاب کنید.")
            return
        real_idx = self.filtered_indices[sel[0]]
        b, m, _, w, h, dpi = DEVICES[real_idx]
        self.say(f"▶ درخواست ساخت و بوت گوشی کاملاً نو: {b} {m} ({w}x{h} @ {dpi}dpi)…")
        self._run_avd_factory(["--index", str(real_idx), "--launch", "--wait"])

    def launch_random_avd(self):
        self.say("🎲 انتخاب تصادفی مدل و ساخت یک گوشی کاملاً نو…")
        self._run_avd_factory(["--random", "--launch", "--wait"])

    def cleanup_avds(self):
        self.say("🧹 در حال بستن گوشی موقت و پاک‌سازی فضای دیسک…")
        self._run_avd_factory(["--cleanup"])

    def open_reports(self):
        SHOTS.mkdir(parents=True, exist_ok=True)
        os.startfile(str(SHOTS))

    # ------------------------------------------------------------ run
    def build_cmd(self):
        v = {k: x.get() for k, x in self.vars.items()}
        url = v["url"].strip()
        kw = v["keywords"].strip()
        if not url:
            if not kw:
                raise ValueError("یا آدرس سایت یا عبارت جستجو بنویسید. (آدرس خالی = جستجو در گوگل)")
            cmd = [python_exe(), "-u", str(HERE / "apply_profiles.py"), "--keywords", kw]
            return self.finish_cmd(cmd, v, kw, google=True)
        host = url.split("://", 1)[-1].split("/", 1)[0]
        if " " in url or not ("." in host or host.startswith("localhost")):
            raise ValueError(
                "در کادر «آدرس سایت» باید آدرس واقعی سایت باشد (مثل example.com).\n"
                "عبارت جستجو را در کادر «عبارت جستجو» بنویسید."
            )
        if not url.startswith("http"):
            url = "https://" + url
        cmd = [python_exe(), "-u", str(HERE / "apply_profiles.py"), "--url", url]
        return self.finish_cmd(cmd, v, kw, google=False)

    def finish_cmd(self, cmd, v, kw, google):
        if kw and not google:
            cmd += ["--keywords", kw]
        if v["sel"].strip():
            cmd += ["--search-sel", v["sel"].strip()]
        if v["ephemeral_avd"]:
            cmd.append("--ephemeral-avd")
        if v["cleanup_after"]:
            cmd.append("--cleanup-after")
        if v["use_profiles"]:
            cmd += ["--profiles", v["profiles"], "--count", str(max(1, int(v["count"] or 1)))]
            if v["infinite"]:
                cmd.append("--infinite")
            if kw:
                cmd.append("--with-profiles")
            if not v["locale"]:
                cmd.append("--no-locale")
            if not v["form"]:
                cmd.append("--no-form")
            if not v["device"]:
                cmd.append("--no-device")
            if v["next"]:
                cmd += ["--next", "--fresh"]
            if v["rotate"]:
                cmd += ["--rotate-ip", "--rotate-off", str(max(1, int(v["rotate_off"] or 8)))]
        if v["scroll"]:
            cmd += ["--scroll", "--scroll-steps", str(max(1, int(v["steps"] or 5))), "--scroll-delay", v["delay"].strip() or "1-3"]
        else:
            cmd.append("--no-scroll")
        return cmd

    def start(self):
        if self.proc or self.avd_busy:
            return
        try:
            cmd = self.build_cmd()
        except Exception as e:
            messagebox.showwarning("خطا", str(e))
            return
        self.save_settings()
        if not self.vars["ephemeral_avd"].get() and not [x for x in self.devices() if x.startswith("emulator-")]:
            if messagebox.askyesno("گوشی خاموش است", "گوشی مجازی روشن نیست. آیا یک گوشی جدید تصادفی ساخته و روشن شود؟"):
                self.launch_random_avd()
            return
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.say("▶ شروع عملیات خودکار…")
        threading.Thread(target=self.worker, args=(cmd,), daemon=True).start()

    def worker(self, cmd):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        try:
            self.proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                encoding="utf-8", errors="replace", cwd=str(HERE), env=env, creationflags=NOWIN,
            )
            for line in self.proc.stdout:
                self.q.put(line.rstrip())
            rc = self.proc.wait()
            self.q.put(("DONE", rc))
        except Exception as e:
            self.q.put(f"خطا: {e}")
            self.q.put(("DONE", 1))

    def stop(self):
        if self.proc:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                    capture_output=True, creationflags=NOWIN,
                )
            except Exception:
                self.proc.terminate()
            self.say("■ عملیات متوقف شد.")

    def on_close(self):
        if self.proc:
            self.stop()
        self.destroy()

    def pump(self):
        while True:
            try:
                msg = self.q.get_nowait()
            except queue.Empty:
                break
            if isinstance(msg, tuple) and msg[0] == "DONE":
                self.proc = None
                self.start_btn.config(state="normal")
                self.stop_btn.config(state="disabled")
                self.say("✔ تمام شد." if msg[1] == 0 else f"⏹ پایان یافت (کد {msg[1]}).")
                self.update_used()
                self.refresh_devices()
            elif isinstance(msg, tuple) and msg[0] == "AVD_DONE":
                self.avd_busy = False
                self.refresh_devices()
            else:
                self.say(msg)
        self.after(150, self.pump)

    # ------------------------------------------------------------ screenshots viewer
    def show_shots(self):
        SHOTS.mkdir(parents=True, exist_ok=True)
        files = sorted(SHOTS.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]
        if not files:
            messagebox.showinfo("اسکرین‌شات", "هنوز اسکرین‌شاتی گرفته نشده.")
            return
        win = tk.Toplevel(self)
        win.title("اسکرین‌شات‌های اخیر")
        win.geometry("760x700")
        lb = tk.Listbox(win, width=42)
        lb.pack(side="left", fill="y", padx=6, pady=6)
        for f in files:
            lb.insert("end", f.name)
        lbl = ttk.Label(win)
        lbl.pack(side="right", expand=True, fill="both", padx=6, pady=6)

        def on_pick(_=None):
            sel = lb.curselection()
            if not sel:
                return
            img = tk.PhotoImage(file=str(files[sel[0]]))
            step = max(1, img.width() // 420, img.height() // 640)
            if step > 1:
                img = img.subsample(step, step)
            lbl.img = img
            lbl.config(image=img)

        lb.bind("<<ListboxSelect>>", on_pick)
        lb.selection_set(0)
        on_pick()


if __name__ == "__main__":
    App().mainloop()

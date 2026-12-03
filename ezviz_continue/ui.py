"""Medium-size, dark-themed window. Plain tkinter (ships with Python), no extra packages."""
import os, sys, threading, time
import tkinter as tk
from .ui_logic import classify, summary_line, blend, lighten, darken

BG, CARD, CARD2 = "#0f172a", "#1e293b", "#273449"
TXT, MUTED = "#f1f5f9", "#94a3b8"
BLUE, GREEN, AMBER, RED, GREY = "#3b82f6", "#22c55e", "#f59e0b", "#ef4444", "#64748b"
LEVEL_COLOR = {"ok": GREEN, "busy": BLUE, "warn": AMBER, "bad": RED, "idle": GREY}
FONT = "Segoe UI"
W, H = 520, 640


def asset(name):
    """Works from source (assets/ folder) and from the PyInstaller exe (files bundled at the root)."""
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, name)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", name)


def round_rect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class Button(tk.Canvas):
    """Rounded button with smooth hover fade, glowing outline and a pressed state."""
    OFF = "#334155"

    def __init__(self, master, text, command, color=BLUE, width=150, height=40):
        super().__init__(master, width=width + 6, height=height + 6, bg=BG, highlightthickness=0, cursor="hand2")
        self.command, self.base, self.enabled = command, color, True
        self.cur, self._job, self.pressed = color, None, False
        self.shape = round_rect(self, 3, 3, width + 3, height + 3, 12, fill=color, outline=color, width=2)
        self.label = self.create_text((width + 6) // 2, (height + 6) // 2, text=text, fill="white", font=(FONT, 10, "bold"))
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)

    def _paint(self, fill, ring=None):
        self.itemconfig(self.shape, fill=fill, outline=ring or fill)

    def _fade(self, target, ring, steps=7):
        if self._job: self.after_cancel(self._job)
        start = self.cur
        def step(i=1):
            self.cur = blend(start, target, i / steps)
            self._paint(self.cur, ring)
            self._job = self.after(14, lambda: step(i + 1)) if i < steps else None
        step()

    def _enter(self, _):
        if self.enabled: self._fade(lighten(self.base, 0.16), lighten(self.base, 0.55))

    def _leave(self, _):
        self.pressed = False
        self.coords(self.label, int(self["width"]) // 2, int(self["height"]) // 2)
        if self.enabled: self._fade(self.base, self.base)

    def _press(self, _):
        if not self.enabled: return
        if self._job: self.after_cancel(self._job); self._job = None
        self.pressed = True
        self.cur = darken(self.base, 0.18); self._paint(self.cur, lighten(self.base, 0.3))
        self.coords(self.label, (int(self["width"])) // 2, int(self["height"]) // 2 + 1)

    def _release(self, e):
        if not self.enabled: return
        self.coords(self.label, int(self["width"]) // 2, int(self["height"]) // 2)
        was = self.pressed; self.pressed = False
        inside = 0 <= e.x <= int(self["width"]) and 0 <= e.y <= int(self["height"])
        self._fade(lighten(self.base, 0.16), lighten(self.base, 0.55))
        if was and inside: self.command()

    def set_enabled(self, on):
        self.enabled = on
        if self._job: self.after_cancel(self._job); self._job = None
        self.cur = self.base if on else self.OFF
        self._paint(self.cur)
        self.itemconfig(self.label, fill="white" if on else "#64748b")
        self.config(cursor="hand2" if on else "arrow")


class App:
    def __init__(self, engine_factory, diagnose, relaunch_admin, is_admin, log_path):
        self.engine_factory, self.diagnose = engine_factory, diagnose
        self.relaunch_admin, self.is_admin, self.log_path = relaunch_admin, is_admin, log_path
        self.engine = None; self.thread = None
        self.events = []

        r = self.root = tk.Tk()
        r.title("EZVIZ Auto Continue")
        r.configure(bg=BG)
        r.resizable(False, False)
        try: r.iconbitmap(asset("icon.ico"))
        except Exception: pass

        # header
        head = tk.Frame(r, bg=BG); head.pack(fill="x", padx=24, pady=(22, 6))
        try:
            self.logo = tk.PhotoImage(file=asset("icon.png")).subsample(4, 4)   # 256 -> 64
            tk.Label(head, image=self.logo, bg=BG).pack(side="left")
        except Exception:
            pass
        t = tk.Frame(head, bg=BG); t.pack(side="left", padx=14)
        tk.Label(t, text="EZVIZ Auto Continue", bg=BG, fg=TXT, font=(FONT, 18, "bold")).pack(anchor="w")
        tk.Label(t, text="Keeps your live view running", bg=BG, fg=MUTED, font=(FONT, 10)).pack(anchor="w")

        # status card
        self.card = tk.Canvas(r, width=W - 48, height=120, bg=BG, highlightthickness=0)
        self.card.pack(padx=24, pady=(14, 8))
        round_rect(self.card, 0, 0, W - 48, 120, 18, fill=CARD, outline="")
        self.dot = self.card.create_oval(22, 24, 38, 40, fill=GREY, outline="")
        self.headline = self.card.create_text(50, 32, text="Ready", fill=TXT, anchor="w", font=(FONT, 14, "bold"))
        self.detail = self.card.create_text(24, 76, text="Press Start monitoring.", fill=MUTED, anchor="w",
                                            width=W - 100, font=(FONT, 10))

        # stat tiles
        grid = tk.Frame(r, bg=BG); grid.pack(padx=24, pady=4, fill="x")
        self.tiles = {}
        for i, (key, label, col) in enumerate((("detected", "Popups seen", BLUE), ("verified", "Verified dismissals", GREEN),
                                              ("stream", "Stream confirmed", GREEN), ("failed", "Failures", RED))):
            c = tk.Canvas(grid, width=(W - 48 - 12) // 2, height=74, bg=BG, highlightthickness=0)
            c.grid(row=i // 2, column=i % 2, padx=(0, 12) if i % 2 == 0 else 0, pady=(0, 10))
            round_rect(c, 0, 0, (W - 48 - 12) // 2, 74, 14, fill=CARD, outline="")
            c.create_text(16, 20, text=label, fill=MUTED, anchor="w", font=(FONT, 9))
            self.tiles[key] = (c, c.create_text(16, 48, text="0", fill=col, anchor="w", font=(FONT, 20, "bold")))

        # method + activity
        self.method = tk.Label(r, text="Click method that worked: none yet", bg=BG, fg=MUTED, font=(FONT, 9), anchor="w")
        self.method.pack(fill="x", padx=26, pady=(0, 4))
        tk.Label(r, text="Recent activity", bg=BG, fg=TXT, font=(FONT, 10, "bold"), anchor="w").pack(fill="x", padx=26)
        box = tk.Frame(r, bg=CARD2); box.pack(fill="x", padx=24, pady=(4, 10))
        self.activity = tk.Text(box, height=5, bg=CARD2, fg=MUTED, bd=0, relief="flat", font=("Consolas", 9),
                                wrap="word", padx=10, pady=8, state="disabled", highlightthickness=0)
        self.activity.pack(fill="x")

        # buttons
        bar = tk.Frame(r, bg=BG); bar.pack(pady=(4, 4))
        self.b_start = Button(bar, "Start monitoring", self.start, GREEN, 170)
        self.b_stop = Button(bar, "Stop", self.stop, "#475569", 90)
        self.b_start.grid(row=0, column=0, padx=5); self.b_stop.grid(row=0, column=1, padx=5)
        self.b_stop.set_enabled(False)
        bar2 = tk.Frame(r, bg=BG); bar2.pack(pady=(0, 2))
        Button(bar2, "Diagnostics", self.run_diag, "#334155", 120, 34).grid(row=0, column=0, padx=4)
        Button(bar2, "Open log", self.open_log, "#334155", 100, 34).grid(row=0, column=1, padx=4)
        if not self.is_admin:
            Button(bar2, "Run as admin", self.admin, "#334155", 120, 34).grid(row=0, column=2, padx=4)
        tk.Label(r, text=("Running as administrator" if self.is_admin else "Running as normal user") +
                 "  |  keep EZVIZ visible", bg=BG, fg=GREY, font=(FONT, 8)).pack(pady=(12, 22))
        # size the window to its content (+ breathing room) so no button is ever cut off
        r.update_idletasks()
        w, h = max(W, r.winfo_reqwidth()), r.winfo_reqheight() + 16
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        r.geometry(f"{w}x{h}+{max(10, sw - w - 30)}+{max(10, (sh - h) // 2 - 20)}")

        r.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    # ---- engine plumbing ----
    def on_status(self, text):
        self.root.after(0, lambda: self._status(text))

    def _status(self, text):
        level, head = classify(text)
        self.card.itemconfig(self.dot, fill=LEVEL_COLOR[level])
        self.card.itemconfig(self.headline, text=head)
        self.card.itemconfig(self.detail, text=text)
        if not self.events or self.events[-1][1] != text:
            self.events.append((time.strftime("%H:%M:%S"), text)); self.events = self.events[-40:]
            self.activity.config(state="normal"); self.activity.delete("1.0", "end")
            self.activity.insert("end", "\n".join(f"{t}  {m}" for t, m in self.events[-5:]))
            self.activity.config(state="disabled")

    def tick(self):
        e = self.engine
        if e:
            s = e.stats
            for key, val in (("detected", s.detected), ("verified", s.verified_dismissals),
                             ("stream", s.stream_confirmed), ("failed", s.failures)):
                c, item = self.tiles[key]; c.itemconfig(item, text=str(val))
            self.method.config(text="Click method that worked: " + summary_line(s))
        self.root.after(1000, self.tick)

    def start(self):
        if self.thread and self.thread.is_alive(): return
        self.engine = self.engine_factory(self.on_status)
        self.thread = threading.Thread(target=self.engine.run_in_thread, daemon=True); self.thread.start()
        self.b_start.set_enabled(False); self.b_stop.set_enabled(True)

    def stop(self):
        if self.engine: self.engine.stop()
        self._status("Stopped.")
        self.b_start.set_enabled(True); self.b_stop.set_enabled(False)

    def run_diag(self):
        self._status("Writing diagnostics...")
        def go():
            try: p = self.diagnose(); self.on_status(f"Diagnostics saved: {p}")
            except Exception as e: self.on_status(f"Diagnostics failed: {e}")
        threading.Thread(target=go, daemon=True).start()

    def open_log(self):
        try: os.startfile(self.log_path)
        except Exception: pass

    def admin(self):
        if self.relaunch_admin(): self.close()

    def close(self):
        if self.engine: self.engine.stop()
        self.root.destroy()

    def autostart(self): self.root.after(500, self.start)
    def run(self): self.root.mainloop()

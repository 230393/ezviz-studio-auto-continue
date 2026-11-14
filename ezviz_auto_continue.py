"""EZVIZ Auto Continue V4 - entry point (GUI). Run with a normal double-click."""
import sys, os, logging, threading
from pathlib import Path

HOME = Path.home()
LOG = HOME / "EZVIZ_Auto_Continue_V4.log"
STATE = HOME / "EZVIZ_Auto_Continue_V4_state.json"
DIAG = HOME / "EZVIZ_V4_diagnostics.txt"

def main():
    logging.basicConfig(filename=str(LOG), level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s | %(levelname)s | %(message)s")
    from ezviz_continue import winapi as W
    W.set_dpi_aware()
    import tkinter as tk
    from tkinter import ttk
    from ezviz_continue.engine import Engine
    from ezviz_continue.env_win import WinEnv
    from ezviz_continue import diagnostics

    root = tk.Tk(); root.title("EZVIZ Auto Continue V4"); root.geometry("500x380+20+520")
    v = {k: tk.StringVar(value="-") for k in ("status", "stats", "strat", "priv")}
    f = ttk.Frame(root, padding=14); f.pack(fill="both", expand=True)
    ttk.Label(f, text="EZVIZ Auto Continue V4", font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(f, textvariable=v["priv"], foreground="#555").pack(anchor="w", pady=(2, 8))
    ttk.Label(f, textvariable=v["status"], wraplength=470, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=4)
    ttk.Label(f, textvariable=v["stats"], wraplength=470).pack(anchor="w", pady=2)
    ttk.Label(f, textvariable=v["strat"], wraplength=470, foreground="#444").pack(anchor="w", pady=2)
    bar = ttk.Frame(f); bar.pack(anchor="w", pady=10)

    state = {"engine": None, "thread": None}

    def status(s): root.after(0, lambda: v["status"].set(s))
    def refresh():
        e = state["engine"]
        if e:
            s = e.stats
            v["stats"].set(f"Popups seen: {s.detected}   Attempts: {s.attempts}   VERIFIED dismissals: {s.verified_dismissals}   "
                           f"Stream confirmed: {s.stream_confirmed}   Failures: {s.failures}")
            v["strat"].set("Verified per method: " + (", ".join(f"{k}={n}/{s.per_strategy_try.get(k,0)}" for k, n in s.per_strategy_ok.items()) or "none yet"))
        root.after(1000, refresh)

    def worker():
        try:
            import uiautomation as auto
            ctx = auto.UIAutomationInitializerInThread()
            ctx.__enter__()
        except Exception:
            ctx = None
        state["engine"].run()
        if ctx:
            try: ctx.__exit__(None, None, None)
            except Exception: pass

    def start():
        if state["thread"] and state["thread"].is_alive(): return
        state["engine"] = Engine(WinEnv(), status, str(STATE))
        t = threading.Thread(target=worker, daemon=True); t.start(); state["thread"] = t
        b_start.state(["disabled"]); b_stop.state(["!disabled"])
    def stop():
        if state["engine"]: state["engine"].stop()
        v["status"].set("Stopped."); b_start.state(["!disabled"]); b_stop.state(["disabled"])
    def diag():
        v["status"].set("Writing diagnostics...")
        def go():
            p = diagnostics.run(str(DIAG)); status(f"Diagnostics saved: {p}")
        threading.Thread(target=go, daemon=True).start()
    def admin():
        if W.relaunch_elevated("--autostart"): root.destroy()

    b_start = ttk.Button(bar, text="Start monitoring", command=start); b_start.pack(side="left")
    b_stop = ttk.Button(bar, text="Stop", command=stop); b_stop.pack(side="left", padx=6); b_stop.state(["disabled"])
    ttk.Button(bar, text="Diagnostics", command=diag).pack(side="left")
    ttk.Button(bar, text="Restart as administrator", command=admin).pack(side="left", padx=6)
    ttk.Label(f, text=f"Log: {LOG}", wraplength=470, foreground="#777").pack(anchor="w")
    v["priv"].set("Running as administrator" if W.self_is_admin() else "Running as normal user (recommended unless EZVIZ is elevated)")
    root.protocol("WM_DELETE_WINDOW", lambda: (stop(), root.destroy()))
    refresh()
    if "--autostart" in sys.argv: root.after(500, start)
    root.mainloop()

if __name__ == "__main__":
    main()

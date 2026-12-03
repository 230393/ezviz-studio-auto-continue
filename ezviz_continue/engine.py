"""Monitoring + strategy ladder + verification. Platform-independent: all
Windows access goes through an injected `Env`, so the logic is unit-testable."""
import json, logging, os, time, threading
from dataclasses import dataclass, field
import cv2
from .detector import find_popup, stream_motion

log = logging.getLogger("ezviz")

@dataclass
class Stats:
    detected: int = 0
    attempts: int = 0
    verified_dismissals: int = 0
    stream_confirmed: int = 0
    failures: int = 0
    per_strategy_ok: dict = field(default_factory=dict)
    per_strategy_try: dict = field(default_factory=dict)

class Env:
    """Interface implemented by WinEnv (real) and FakeEnv (tests)."""
    def capture(self): ...              # -> (bgr image of EZVIZ window area, origin_x, origin_y) or None
    def ezviz_state(self): ...          # -> dict(running, hwnd, minimized, elevated_mismatch, note)
    def strategies(self): ...           # -> list[(name, callable(popup_abs_center, popup)->(ok, detail))]
    def sleep(self, s): time.sleep(s)

class Engine:
    POLL = 0.5
    CONFIRM_POLLS = 3          # long-time popup: seen on 3 polls (~1.5s) before acting
    PROMPT_CONFIRM_POLLS = 1   # '5 minutes' prompt has a countdown on its button: act at once
    VERIFY_TIMEOUT = 2.5
    COOLDOWN = 8.0
    MAX_CONSEC_FAIL_BACKOFF = 30.0

    def __init__(self, env, status_cb=None, state_path=None):
        self.env, self.stats = env, Stats()
        self.status_cb = status_cb or (lambda s: None)
        self.running = False
        self.seen = 0
        self.last_action = 0.0
        self.consec_fail = 0
        self.state_path = state_path
        self.prefer = {}
        self._load()

    # ---- persistence of what works on THIS machine ----
    def _load(self):
        try:
            if self.state_path and os.path.exists(self.state_path):
                self.prefer = json.load(open(self.state_path)).get("ok", {})
        except Exception: self.prefer = {}
    def _save(self):
        try:
            if self.state_path: json.dump({"ok": self.prefer}, open(self.state_path, "w"))
        except Exception: pass

    def say(self, s):
        log.info(s); self.status_cb(s)

    # ---- helpers ----
    def look(self):
        cap = self.env.capture()
        if cap is None: return None, None
        img, ox, oy = cap
        return find_popup(img), (img, ox, oy)

    def wait_gone(self):
        """Popup must be absent on 2 consecutive looks to count as dismissed."""
        t0 = time.time(); absent = 0
        while time.time() - t0 < self.VERIFY_TIMEOUT:
            self.env.sleep(0.3)
            p, cap = self.look()
            if cap is None: continue           # can't see -> not proof
            absent = absent + 1 if p is None else 0
            if absent >= 2: return True
        return False

    def check_stream(self, box):
        """Grab 5 frames of the video area; frozen frame == no changed pixels."""
        frames = []
        for _ in range(5):
            cap = self.env.capture()
            if cap is not None:
                frames.append(cv2.cvtColor(cap[0], cv2.COLOR_BGR2GRAY))
            self.env.sleep(0.5)
        if len(frames) < 2: return None, 0
        m = stream_motion(frames, exclude_rect=box)
        return m >= 40, m

    def ordered(self):
        strat = self.env.strategies()
        return sorted(strat, key=lambda s: -self.prefer.get(s[0], 0))

    # ---- one popup event ----
    def handle(self, popup, origin):
        ox, oy = origin
        cx, cy = popup.continue_center
        abs_center = (cx + ox, cy + oy)
        self.stats.detected += 1
        tried = []
        for name, fn in self.ordered():
            self.stats.attempts += 1
            self.stats.per_strategy_try[name] = self.stats.per_strategy_try.get(name, 0) + 1
            self.say(f"Popup found. Trying: {name}")
            try:
                ok, detail = fn(abs_center, popup)
            except Exception as e:
                ok, detail = False, f"exception: {e}"
            log.info("strategy=%s sent=%s detail=%s", name, ok, detail)
            if not ok:
                tried.append(f"{name}: not sent ({detail})"); continue
            if self.wait_gone():
                self.stats.verified_dismissals += 1
                self.stats.per_strategy_ok[name] = self.stats.per_strategy_ok.get(name, 0) + 1
                self.prefer[name] = self.prefer.get(name, 0) + 1; self._save()
                live, m = self.check_stream(popup.box_rect)
                if live:
                    self.stats.stream_confirmed += 1
                    self.say(f"OK via {name}: popup gone, stream live ({m} px changed).")
                elif live is None:
                    self.say(f"Popup gone via {name}; could not check stream.")
                else:
                    self.say(f"Popup gone via {name} but stream looks FROZEN ({m} px). Check EZVIZ!")
                    log.warning("stream not confirmed after dismissal (motion=%s)", m)
                self.consec_fail = 0
                return True
            tried.append(f"{name}: sent but popup stayed")
            log.warning("strategy %s sent but popup remained", name)
        self.stats.failures += 1; self.consec_fail += 1
        self.say("FAILED: no method made EZVIZ accept Continue. " + " | ".join(tried))
        log.error("all strategies failed: %s", tried)
        return False

    # ---- main loop ----
    def run(self):
        self.running = True
        self.say("Monitoring started.")
        while self.running:
            try:
                st = self.env.ezviz_state()
                if not st["running"]:
                    self.seen = 0; self.say("Waiting for EZVIZ to be running..."); 
                elif st.get("note"):
                    self.say(st["note"])
                p, cap = self.look()
                if cap is None:
                    self.seen = 0
                elif p is None:
                    self.seen = 0
                    if st["running"] and not st.get("note"): self.say("Monitoring - no popup.")
                else:
                    self.seen += 1
                    wait = self.COOLDOWN * (1 + min(self.consec_fail, 6)) if self.consec_fail else self.COOLDOWN
                    need = self.PROMPT_CONFIRM_POLLS if p.kind == "prompt" else self.CONFIRM_POLLS
                    if self.seen >= need and time.time() - self.last_action >= wait:
                        self.last_action = time.time(); self.seen = 0
                        self.handle(p, (cap[1], cap[2]))
            except Exception:
                log.exception("monitor loop error"); self.say("Internal error - see log.")
            self.env.sleep(self.POLL)

    def run_in_thread(self):
        """Entry for the worker thread: UI Automation needs COM initialised per thread."""
        ctx = None
        try:
            import uiautomation as auto
            ctx = auto.UIAutomationInitializerInThread(); ctx.__enter__()
        except Exception:
            ctx = None
        try:
            self.run()
        finally:
            if ctx:
                try: ctx.__exit__(None, None, None)
                except Exception: pass

    def stop(self): self.running = False

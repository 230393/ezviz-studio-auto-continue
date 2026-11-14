"""Real Windows environment for the engine."""
import time, numpy as np, cv2
from PIL import ImageGrab
from . import winapi as W

class WinEnv:
    def __init__(self):
        self._hwnd = None

    def _main(self):
        pids = W.ezviz_pids()
        w = W.main_window(pids) if pids else None
        self._hwnd = w[0] if w else None
        return pids, w

    def ezviz_state(self):
        pids, w = self._main()
        if not pids:
            return {"running": False}
        st = {"running": True, "note": None}
        if w is None:
            st["note"] = "EZVIZ is running but has no visible window."
            return st
        if W.is_minimized(w[0]):
            st["note"] = "EZVIZ window is minimized - popup cannot be seen (EZVIZ is never restored by this tool)."
            return st
        el = W.process_elevation(W.window_pid(w[0]))
        if not W.self_is_admin() and el is not False:
            st["note"] = ("EZVIZ runs at a higher privilege level than this tool. Windows blocks synthetic "
                          "input into it. Use 'Restart as administrator'.")
            st["mismatch"] = True
        return st

    def capture(self):
        pids, w = self._main()
        if not w or W.is_minimized(w[0]): return None
        l, t, r, b = w[3]
        try:
            im = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
        except Exception:
            return None
        return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR), l, t

    def sleep(self, s): time.sleep(s)

    def strategies(self):
        pids = set(W.ezviz_pids()); hwnd = self._hwnd

        def s_uia(center, popup):
            from . import uia
            c = uia.find_continue(hwnd)
            if c is None: return False, "EZVIZ does not expose a 'Continue' control via UI Automation"
            r = c.BoundingRectangle
            cx, cy = center
            if not (r.left - 6 <= cx <= r.right + 6 and r.top - 6 <= cy <= r.bottom + 6):
                return False, f"UIA 'Continue' at {r} does not match visual button at {center}"
            return uia.invoke(c)

        def s_msg(center, popup):
            return W.post_click(*center)

        def s_input(center, popup):
            return W.physical_click(center[0], center[1], pids, hwnd)

        return [("UIA-invoke", s_uia), ("window-message", s_msg), ("physical-input", s_input)]

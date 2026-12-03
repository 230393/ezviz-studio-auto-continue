import os, sys, logging
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ezviz_continue.detector import find_popup, stream_motion
from ezviz_continue.engine import Engine, Env

def make_popup(seed):
    """Synthetic EZVIZ popup on noisy 'video' (no real camera footage in the repo)."""
    rng = np.random.default_rng(seed)
    img = rng.integers(20, 235, (500, 900, 3), dtype=np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 3)
    img[180:340, 280:645] = (img[180:340, 280:645] * 0.25).astype(np.uint8)   # dark dialog
    cv2.rectangle(img, (329, 270), (329 + 88, 270 + 33), (153, 153, 153), 1)   # Continue outline
    cv2.putText(img, "Continue", (343, 292), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    cv2.rectangle(img, (458, 270), (458 + 139, 270 + 33), (244, 166, 42), -1)  # blue VIP button
    cv2.putText(img, "Activate Video VIP", (463, 292), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    return img

POPUPS = [make_popup(i) for i in (1, 2, 3)]

def make_prompt(seed):
    """Synthetic 'Prompt Information - viewed the video for 5 minutes' dialog (light, 'Continue 4')."""
    rng = np.random.default_rng(seed)
    img = cv2.GaussianBlur(rng.integers(20, 235, (500, 900, 3), dtype=np.uint8), (0, 0), 3)
    img[100:300, 200:630] = 255                                   # white dialog 430x200
    img[250:300, 200:630] = 238                                   # grey footer
    x, y = 337, 255                                               # Continue box (89x34)
    img[y:y + 34, x:x + 89] = 252
    cv2.rectangle(img, (x, y), (x + 88, y + 33), (219, 219, 219), 1)
    cv2.putText(img, "Continue 4", (x + 7, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (60, 60, 60), 1)
    cv2.rectangle(img, (x + 97, y), (x + 97 + 179, y + 33), (244, 166, 42), -1)   # blue 180x34
    cv2.putText(img, "Activate Video VIP", (x + 112, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    return img

def test_prompt_dialog_first_popup_detected():
    for seed in (4, 5):
        im = make_prompt(seed)
        p = find_popup(im)
        assert p is not None and p.kind == "prompt" and p.score > 0.95
        assert p.continue_rect == (337, 255, 89, 34) and p.continue_center == (337 + 44, 255 + 17)
        assert p.continue_center[0] < p.vip_rect[0]
        im2 = im.copy(); im2[90:310, 190:640] = im[0:220, 0:450]          # cover dialog with video
        assert find_popup(im2) is None

def test_colour_blend_helpers():
    from ezviz_continue.ui_logic import blend, lighten, darken
    assert blend("#000000", "#ffffff", 0.5) == "#808080" and blend("#102030", "#102030", 0.7) == "#102030"
    assert lighten("#3b82f6") > "#3b82f6" and darken("#3b82f6") < "#3b82f6"

def test_ui_status_classification():
    from ezviz_continue.ui_logic import classify
    assert classify("OK via physical-input: popup gone, stream live (900 px changed).")[0] == "ok"
    assert classify("FAILED: no method made EZVIZ accept Continue.")[0] == "bad"
    assert classify("Popup found. Trying: UIA-invoke")[0] == "busy"
    assert classify("Popup gone via x but stream looks FROZEN (0 px). Check EZVIZ!")[0] == "warn"
    assert classify("Monitoring - no popup.")[0] == "ok"

def no_popup(img):
    out = img.copy(); out[150:340, 250:700] = img[0:190, 250:700]   # cover dialog with other video content
    return out

def test_detector_positive_negative_and_coordinates():
    for im in POPUPS:
        p = find_popup(im)
        assert p is not None and p.score > 0.95
        # real screenshot: Continue box at (929,570) in full frame; crop origin (600,300)
        assert p.continue_rect[:2] == (329, 270)
        assert p.continue_center == (329 + 44, 270 + 17)
        assert find_popup(no_popup(im)) is None

def test_vip_button_never_targeted():
    p = find_popup(POPUPS[0])
    assert p.continue_center[0] < p.vip_rect[0]          # Continue is left of VIP

class FakeEnv(Env):
    """Simulates EZVIZ: popup stays until strategy `works` is used."""
    def __init__(self, works, live=True):
        self.works, self.live, self.dismissed, self.t = works, live, False, 0
        self.calls = []
    def capture(self):
        self.t += 1
        base = POPUPS[self.t % 3] if (self.live or not self.dismissed) else POPUPS[0]
        if not self.dismissed: return base, 600, 300
        vid = no_popup(base)
        if self.live:                       # moving pixels => live stream
            vid = vid.copy(); vid[100:200, 100:100 + (self.t * 7) % 200] = (self.t * 37) % 255
        return vid, 600, 300
    def ezviz_state(self): return {"running": True, "note": None}
    def sleep(self, s): pass
    def strategies(self):
        def mk(name):
            def fn(center, popup):
                self.calls.append((name, center))
                if name == "UIA-invoke": return False, "not exposed"
                if name == self.works: self.dismissed = True
                return True, "sent"
            return fn
        return [(n, mk(n)) for n in ("UIA-invoke", "window-message", "physical-input")]

def run_event(works, live=True):
    env = FakeEnv(works, live)
    e = Engine(env); e.VERIFY_TIMEOUT = 0.05
    # make wait_gone loop iterate a few times despite no real sleeping
    import ezviz_continue.engine as eng, time
    real = time.time; tick = [0.0]
    eng.time = type("T", (), {"time": staticmethod(lambda: (tick.__setitem__(0, tick[0] + 0.01), tick[0])[1]), "sleep": time.sleep})
    e.VERIFY_TIMEOUT = 1.0
    try:
        p, cap = e.look()
        r = e.handle(p, (cap[1], cap[2]))
    finally:
        eng.time = time
    return e, env, r

def test_falls_through_to_working_strategy_and_counts_honestly():
    e, env, r = run_event("physical-input")
    assert r and e.stats.attempts == 3
    assert e.stats.verified_dismissals == 1 and e.stats.stream_confirmed == 1
    assert e.stats.per_strategy_ok == {"physical-input": 1}
    assert env.calls[-1][1] == (929 + 44, 570 + 17)        # absolute click point = Continue centre

def test_no_false_success_when_nothing_works():
    e, env, r = run_event("none")
    assert r is False and e.stats.verified_dismissals == 0 and e.stats.failures == 1

def test_frozen_stream_is_not_reported_as_live():
    e, env, r = run_event("window-message", live=False)
    assert e.stats.verified_dismissals == 1 and e.stats.stream_confirmed == 0

def test_motion_metric():
    a = np.zeros((50, 50), np.uint8); b = a.copy(); b[:10, :10] = 200
    assert stream_motion([a, a]) == 0 and stream_motion([a, b]) == 100

if __name__ == "__main__":
    import traceback
    bad = 0
    for n in sorted(k for k in dir() if k.startswith("test_")):
        try: globals()[n](); print("PASS", n)
        except Exception: bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)

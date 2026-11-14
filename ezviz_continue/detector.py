"""Pure image logic (no Windows calls): popup detection + stream-motion check.

Works on BGR numpy arrays. Detection does NOT depend on the video behind the
popup: it keys on the fixed-colour blue "Activate Video VIP" button
(RGB 42,166,244), then derives the neighbouring "Continue" button from its
geometry and validates Continue's thin grey outline (value ~153).
"""
from dataclasses import dataclass
import cv2
import numpy as np

# Geometry measured from real EZVIZ screenshots at 100% scaling (1920x1080).
REF_BLUE_W, REF_BLUE_H = 140, 34
CONT_DX, CONT_W = -129, 89          # Continue.x = blue.x + CONT_DX, width CONT_W
BLUE_LO = np.array([232, 154, 30], np.uint8)   # BGR tolerance around (244,166,42)
BLUE_HI = np.array([255, 178, 54], np.uint8)


@dataclass
class Popup:
    continue_rect: tuple   # x, y, w, h (in the analysed image's coordinates)
    vip_rect: tuple
    score: float           # 0..1 outline-match quality

    @property
    def continue_center(self):
        x, y, w, h = self.continue_rect
        return x + w // 2, y + h // 2

    @property
    def box_rect(self):    # approximate dark dialog box around both buttons
        x, y, w, h = self.continue_rect
        vx, _, vw, _ = self.vip_rect
        return x - 16, y - 90, (vx + vw) - x + 32, h + 122


def _outline_score(gray, rect):
    x, y, w, h = rect
    H, W = gray.shape
    if x < 1 or y < 1 or x + w >= W - 1 or y + h >= H - 1:
        return 0.0
    def line_ok(vals):
        return float(np.mean(np.abs(vals.astype(np.int16) - 153) <= 28))
    # allow +-1px jitter by taking the best of neighbouring lines
    def best(get, rng):
        return max(line_ok(get(i)) for i in rng)
    top = best(lambda i: gray[i, x + 4:x + w - 4], (y - 1, y, y + 1))
    bot = best(lambda i: gray[i, x + 4:x + w - 4], (y + h - 2, y + h - 1, y + h))
    lef = best(lambda i: gray[y + 4:y + h - 4, i], (x - 1, x, x + 1))
    rig = best(lambda i: gray[y + 4:y + h - 4, i], (x + w - 2, x + w - 1, x + w))
    return (top + bot + lef + rig) / 4.0


def find_popup(img_bgr, min_score=0.80):
    """Return Popup or None. Never confuses Continue with the VIP button:
    the click target is derived from geometry LEFT of the blue button and is
    only accepted if it carries Continue's grey outline."""
    mask = cv2.inRange(img_bgr, BLUE_LO, BLUE_HI)
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    best = None
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if not (100 <= w <= 420 and 20 <= h <= 110):
            continue
        if abs(w / h - REF_BLUE_W / REF_BLUE_H) > 0.45 * REF_BLUE_W / REF_BLUE_H:
            continue
        if area < 0.45 * w * h:          # button text is white, fill still >45%
            continue
        s = w / REF_BLUE_W
        cx = int(round(x + CONT_DX * s)); cw = int(round(CONT_W * s))
        rect = (cx, int(y), cw, int(h))
        sc = _outline_score(gray, rect)
        if sc >= min_score and (best is None or sc > best.score):
            best = Popup(rect, (int(x), int(y), int(w), int(h)), sc)
    return best


def stream_motion(frames_gray, exclude_rect=None, pix_delta=12):
    """Number of pixels that changed between consecutive frames (max over pairs).
    A frozen stream gives ~0; a live one (even night-vision noise or the
    on-screen clock) gives clearly more. exclude_rect masks the popup box."""
    best = 0
    for a, b in zip(frames_gray, frames_gray[1:]):
        d = cv2.absdiff(a, b)
        if exclude_rect:
            x, y, w, h = exclude_rect
            d[max(0, y):max(0, y + h), max(0, x):max(0, x + w)] = 0
        best = max(best, int(np.count_nonzero(d > pix_delta)))
    return best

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
# Two popup variants exist; both are anchored on the fixed-colour blue
# "Activate Video VIP" button (RGB 42,166,244, height 34 px at 100%).
#   "long"   : dark overlay  "Streaming media has been playing for a long time..."
#              blue 140x34, Continue 89x34 sitting 40 px to its left, outline grey ~153.
#   "prompt" : light dialog  "Prompt Information - You've viewed the video for 5 minutes."
#              blue 180x34, Continue 89x34 ("Continue 4" countdown) 8 px to its left,
#              outline ~219, white interior.
REF_H = 34
CONT_W = 89
BLUE_LO = np.array([232, 154, 30], np.uint8)   # BGR tolerance around (244,166,42)
BLUE_HI = np.array([255, 178, 54], np.uint8)

VARIANTS = {
    # name: (blue_w, continue dx from blue.x, outline value, tol, min interior, box rel. to continue (dx,dy,w,h))
    "long":   (140, -129, 153, 28, 0,   (-48, -82, 364, 140)),
    "prompt": (180,  -97, 219, 14, 236, (-137, -160, 430, 200)),
}


@dataclass
class Popup:
    continue_rect: tuple   # x, y, w, h (in the analysed image's coordinates)
    vip_rect: tuple
    score: float           # 0..1 outline-match quality
    kind: str = "long"
    box: tuple = None      # approximate dialog box (x, y, w, h)

    @property
    def continue_center(self):
        x, y, w, h = self.continue_rect
        return x + w // 2, y + h // 2

    @property
    def box_rect(self):
        if self.box: return self.box
        x, y, w, h = self.continue_rect
        return x - 48, y - 82, 364, 140


def _outline_score(gray, rect, value, tol, min_interior):
    x, y, w, h = rect
    H, W = gray.shape
    if x < 2 or y < 2 or x + w >= W - 2 or y + h >= H - 2 or w < 20 or h < 12:
        return 0.0
    def line_ok(vals):
        return float(np.mean(np.abs(vals.astype(np.int16) - value) <= tol))
    def best(get, rng):
        return max(line_ok(get(i)) for i in rng)
    top = best(lambda i: gray[i, x + 4:x + w - 4], (y - 1, y, y + 1))
    bot = best(lambda i: gray[i, x + 4:x + w - 4], (y + h - 2, y + h - 1, y + h))
    lef = best(lambda i: gray[y + 4:y + h - 4, i], (x - 1, x, x + 1))
    rig = best(lambda i: gray[y + 4:y + h - 4, i], (x + w - 2, x + w - 1, x + w))
    sc = (top + bot + lef + rig) / 4.0
    if min_interior:
        inner = gray[y + 5:y + h - 5, x + 5:x + w - 5]
        if float(np.mean(inner >= min_interior)) < 0.55:   # white-ish interior; text is a minority
            return 0.0
    return sc


def find_popup(img_bgr, min_score=0.80):
    """Return Popup or None. The click target is always derived LEFT of the blue
    button and is only accepted if it carries Continue's own outline, so the
    VIP button can never be selected."""
    mask = cv2.inRange(img_bgr, BLUE_LO, BLUE_HI)
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    best = None
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if not (100 <= w <= 480 and 20 <= h <= 110):
            continue
        if area < 0.45 * w * h:
            continue
        s = h / REF_H
        for kind, (ref_w, dx, val, tol, interior, box) in VARIANTS.items():
            if abs(w / s - ref_w) > 0.12 * ref_w:
                continue
            cx = int(round(x + dx * s)); cw = int(round(CONT_W * s))
            rect = (cx, int(y), cw, int(h))
            sc = _outline_score(gray, rect, val, tol, interior)
            if sc >= min_score and (best is None or sc > best.score):
                bx = (int(round(cx + box[0] * s)), int(round(y + box[1] * s)),
                      int(round(box[2] * s)), int(round(box[3] * s)))
                best = Popup(rect, (int(x), int(y), int(w), int(h)), sc, kind, bx)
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

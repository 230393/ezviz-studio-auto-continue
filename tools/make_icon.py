"""Generates assets/icon.ico and assets/icon.png (run once; needs Pillow)."""
from PIL import Image, ImageDraw, ImageFilter
import os
S = 1024
def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def make():
    # diagonal gradient background
    bg = Image.new("RGB", (S, S))
    px = bg.load()
    c1, c2 = (11, 18, 32), (37, 99, 235)
    for y in range(S):
        for x in range(S):
            px[x, y] = lerp(c1, c2, (x * 0.35 + y * 0.65) / S)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, S - 24, S - 24), radius=210, fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0)); img.paste(bg, (0, 0), mask)
    d = ImageDraw.Draw(img)
    cx, cy = 500, 480
    # camera lens: outer ring, dark glass, inner ring, highlight
    d.ellipse((cx - 300, cy - 300, cx + 300, cy + 300), fill=(241, 245, 249))
    d.ellipse((cx - 250, cy - 250, cx + 250, cy + 250), fill=(15, 23, 42))
    d.ellipse((cx - 170, cy - 170, cx + 170, cy + 170), fill=(30, 64, 175))
    d.ellipse((cx - 95, cy - 95, cx + 95, cy + 95), fill=(14, 28, 70))
    d.ellipse((cx - 150, cy - 160, cx - 70, cy - 80), fill=(147, 197, 253))
    # play triangle in the lens (live stream keeps playing)
    d.polygon([(cx - 28, cy - 50), (cx - 28, cy + 50), (cx + 55, cy)], fill=(255, 255, 255))
    # green check badge
    bx, by, r = 735, 745, 215
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((bx - r, by - r + 18, bx + r, by + r + 18), fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(img)
    d.ellipse((bx - r, by - r, bx + r, by + r), fill=(241, 245, 249))
    d.ellipse((bx - r + 22, by - r + 22, bx + r - 22, by + r - 22), fill=(34, 197, 94))
    d.line([(bx - 95, by + 5), (bx - 25, by + 80), (bx + 100, by - 70)], fill=(255, 255, 255), width=60, joint="curve")
    for p in [(bx - 95, by + 5), (bx - 25, by + 80), (bx + 100, by - 70)]:
        d.ellipse((p[0] - 30, p[1] - 30, p[0] + 30, p[1] + 30), fill=(255, 255, 255))
    return img
if __name__ == "__main__":
    here = os.path.join(os.path.dirname(__file__), "..", "assets"); os.makedirs(here, exist_ok=True)
    big = make()
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(here, "icon.png"))
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    big.save(os.path.join(here, "icon.ico"), sizes=sizes)
    print("saved")

"""Render a static preview.png for the watch face.

Android shows this image in the watch face picker. It is a mock-up of the
real dial: same layout and colors, with fixed sample values instead of live
data sources. Re-run after changing the layout:

    python tools/make_preview.py
"""
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFont

SIZE = 480
OUT = Path(__file__).resolve().parent.parent / "watchface" / "src" / "main" / "res" / "drawable" / "preview.png"

BG = (5, 10, 21, 255)       # deep-space blue
RING = (42, 47, 51, 255)
TIME = (255, 255, 255, 255)
DIM = (154, 160, 166, 255)
ACCENT = (74, 158, 255, 255)
GREEN = (52, 211, 153, 255)
YELLOW = (234, 179, 8, 255)
RED = (255, 90, 95, 255)


def font(size, bold=False):
    """Pick a bundled TrueType font, preferring one with bold variants."""
    names = [
        "arialbd.ttf" if bold else "arial.ttf",
        "segoeui.ttf",
        "calibri.ttf",
    ]
    roots = [Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts"),
             Path("/System/Library/Fonts")]
    for root in roots:
        for name in names:
            p = root / name
            if p.exists():
                return ImageFont.truetype(str(p), size)
    for root in roots:
        if root.exists():
            for cand in sorted(root.glob("*.tt*")):
                try:
                    return ImageFont.truetype(str(cand), size)
                except OSError:
                    continue
    return ImageFont.load_default()


def main():
    img = Image.new("RGBA", (SIZE, SIZE), BG)
    d = ImageDraw.Draw(img)

    # ---- stars (hard-coded so preview is reproducible) ---------------
    random.seed(42)
    for _ in range(60):
        x = random.randint(5, SIZE - 5)
        y = random.randint(5, SIZE - 5)
        alpha = random.randint(30, 80)
        sz = random.choice([1, 1, 1, 2, 2])
        c = (128, 128, 255, alpha)
        d.ellipse((x, y, x + sz - 1, y + sz - 1), fill=c)
    # a few brighter accent stars
    for x, y in [(100, 95), (355, 55), (150, 440), (330, 460)]:
        d.ellipse((x, y, x + 2, y + 2), fill=(128, 128, 255, 90))
    for x, y in [(440, 120), (420, 300)]:
        d.ellipse((x, y, x + 3, y + 3), fill=(255, 255, 255, 70))

    # circular clip + outer ring
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, SIZE - 1, SIZE - 1), fill=255)
    d.ellipse((6, 6, 473, 473), outline=RING, width=2)

    # date line: DD:MM:YYYY, full day name
    date = "04:12:2026, пятница"
    f_date = font(27)
    d.text(((SIZE - d.textlength(date, font=f_date)) / 2, 80), date,
           font=f_date, fill=DIM)

    # time: HH:MM:SS on one line
    clock = "10:08:32"
    f_time = font(88, bold=True)
    d.text(((SIZE - d.textlength(clock, font=f_time)) / 2, 118), clock,
           font=f_time, fill=TIME)

    # weather line (no city: the Watch Face Format has no location source)
    weather = "Переменная облачность  -1°"
    f_w = font(27)
    d.text(((SIZE - d.textlength(weather, font=f_w)) / 2, 232), weather,
           font=f_w, fill=ACCENT)

    # ---- metrics row: steps, heart rate, battery ----------------------
    centers = [105, 240, 375]
    f_val = font(32)
    values = ["8421", "127", "78%"]

    # footprints: sole + three toe dots per foot, tilted like the dial
    def foot(cx, cy, tilt):
        f = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        fd = ImageDraw.Draw(f)
        fd.ellipse((32, 33, 46, 54), fill=GREEN)
        fd.ellipse((30, 23, 38, 31), fill=GREEN)
        fd.ellipse((39, 21, 46, 28), fill=GREEN)
        fd.ellipse((48, 23, 54, 29), fill=GREEN)
        f = f.rotate(tilt, resample=Image.BICUBIC)
        img.alpha_composite(f, (cx - 40, cy - 40))

    foot(84, 314, -12)
    foot(126, 318, 12)

    # heart icon: two lobes + diamond tip
    d.ellipse((223, 310, 240, 327), fill=RED)
    d.ellipse((240, 310, 257, 327), fill=RED)
    d.polygon([(240, 318), (249, 327), (240, 336), (231, 327)], fill=RED)

    # battery icon: outline, terminal and a proportional bar (78 % → 30 px)
    d.rounded_rectangle((349, 312, 395, 334), radius=4, outline=DIM, width=2)
    d.rectangle((396, 317, 401, 325), fill=DIM)
    bar_w = int(38 * 0.78)  # 78 % → 30 px
    d.rectangle((352, 315, 352 + bar_w - 1, 331), fill=GREEN)

    for cx, val in zip(centers, values):
        d.text((cx - d.textlength(val, font=f_val) / 2, 338), val,
               font=f_val, fill=TIME)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.putalpha(mask)
    img.save(OUT)
    print(f"wrote {OUT} ({SIZE}x{SIZE})")


if __name__ == "__main__":
    main()

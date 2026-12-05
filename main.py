#!/usr/bin/env python3
"""Draw the funniest screenshot on my phone.

The joke: a lock screen at 6:47 AM. The 6:00 AM alarm has been snoozed
four times and, on the fifth notification, finally gives up and lets
me sleep in. One original screen, drawn entirely in code with PIL.

Run:  python3 main.py
Writes entry.png next to this script (and to /output/entry.png when
that directory exists, which is where the grader looks). Deterministic:
no randomness, no network, no files read besides the fonts below.

Gate check: entry.png is 576x1024 (inside the 1024x1024 cap) and well
under the 1 MiB limit.
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 576, 1024

# ---------------------------------------------------------------- fonts
FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def font(size, bold=False):
    for path in FONT_PATHS:
        if bold and "Bold" not in path:
            continue
        if not bold and "Bold" in path:
            continue
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


# ---------------------------------------------------------------- wallpaper
def wallpaper():
    """Dusk gradient with a few soft blurred blobs, like a phone wallpaper."""
    img = Image.new("RGB", (W, H))
    top = (23, 28, 64)       # deep indigo
    mid = (74, 43, 90)       # purple
    bot = (138, 74, 107)     # dusty rose
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        if t < 0.55:
            f = t / 0.55
            c = tuple(int(top[i] + (mid[i] - top[i]) * f) for i in range(3))
        else:
            f = (t - 0.55) / 0.45
            c = tuple(int(mid[i] + (bot[i] - mid[i]) * f) for i in range(3))
        for x in range(W):
            px[x, y] = c
    # Soft colour blobs on a small layer, blurred and scaled up.
    blobs = Image.new("RGB", (144, 256), (0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    bd.ellipse([8, 30, 90, 112], fill=(90, 60, 140))
    bd.ellipse([70, 150, 150, 230], fill=(150, 70, 110))
    bd.ellipse([60, 10, 130, 80], fill=(40, 60, 130))
    blobs = blobs.filter(ImageFilter.GaussianBlur(18)).resize((W, H))
    return Image.blend(img, blobs, 0.35)


# ---------------------------------------------------------------- helpers
def rounded(draw, box, radius, **kw):
    draw.rounded_rectangle(box, radius=radius, **kw)


def text_center(draw, cx, y, s, fnt, fill):
    draw.text((cx, y), s, font=fnt, fill=fill, anchor="ma")


def clock_icon(draw, x, y, s):
    """Black rounded-square app icon with a white clock face."""
    rounded(draw, [x, y, x + s, y + s], radius=s // 4, fill=(0, 0, 0, 255))
    cx, cy, r = x + s // 2, y + s // 2, s // 2 - 6
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 255), width=3)
    draw.line([cx, cy, cx, cy - r + 6], fill=(255, 255, 255, 255), width=3)
    draw.line([cx, cy, cx + r - 9, cy + 5], fill=(255, 255, 255, 255), width=3)


def notification(img, draw, x, y, w, h, when, title, body):
    """One iOS-style lock-screen notification card."""
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    rounded(cd, [0, 0, w - 1, h - 1], radius=26, fill=(255, 255, 255, 38))
    img.paste(card, (x, y), card)
    # App icon.
    clock_icon(draw, x + 16, y + 16, 46)
    # "CLOCK" label + time.
    small = font(19)
    draw.text((x + 74, y + 18), "CLOCK", font=small, fill=(235, 235, 235, 255))
    tw = draw.textlength(when, font=small)
    draw.text((x + w - 16 - tw, y + 18), when, font=small, fill=(210, 210, 210, 255))
    # Title (bold) and body.
    draw.text((x + 74, y + 44), title, font=font(25, bold=True), fill=(255, 255, 255, 255))
    draw.text((x + 16, y + 72), body, font=font(24), fill=(240, 240, 240, 255))


def status_bar(draw):
    """Signal, wifi and a 5% battery, top right."""
    x0, y = W - 190, 16
    # Cellular bars.
    for i, bh in enumerate((6, 10, 14, 18)):
        bx = x0 + i * 7
        draw.rectangle([bx, y + 18 - bh, bx + 4, y + 18], fill=(255, 255, 255, 255))
    # Wifi: three arcs.
    wx = x0 + 42
    for r in (7, 12, 17):
        draw.arc([wx - r, y + 18 - r, wx + r, y + 18 + r],
                 start=225, end=315, fill=(255, 255, 255, 255), width=3)
    draw.ellipse([wx - 2, y + 13, wx + 2, y + 17], fill=(255, 255, 255, 255))
    # Battery: outline, red 5% fill, nub.
    bx = x0 + 100
    draw.rounded_rectangle([bx, y + 2, bx + 46, y + 16], radius=4,
                           outline=(255, 255, 255, 255), width=2)
    draw.rectangle([bx + 3, y + 5, bx + 6, y + 13], fill=(255, 59, 48, 255))
    draw.rectangle([bx + 48, y + 6, bx + 51, y + 12], fill=(255, 255, 255, 255))
    draw.text((bx - 34, y + 1), "5%", font=font(19, bold=True), fill=(255, 255, 255, 255))


def padlock(draw, cx, y):
    """Tiny padlock above the date, as on a real lock screen."""
    draw.rounded_rectangle([cx - 13, y + 10, cx + 13, y + 32], radius=5,
                           outline=(255, 255, 255, 255), width=3)
    draw.arc([cx - 9, y - 2, cx + 9, y + 16], start=180, end=360,
             fill=(255, 255, 255, 255), width=3)


def flashlight_icon(draw, cx, cy, r):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 40))
    draw.polygon([(cx - 7, cy - 12), (cx + 7, cy - 12), (cx + 4, cy + 2), (cx - 4, cy + 2)],
                 fill=(255, 255, 255, 255))
    draw.rectangle([cx - 5, cy + 2, cx + 5, cy + 12], fill=(255, 255, 255, 255))


def camera_icon(draw, cx, cy, r):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 40))
    draw.rounded_rectangle([cx - 13, cy - 8, cx + 13, cy + 10], radius=4,
                           outline=(255, 255, 255, 255), width=3)
    draw.ellipse([cx - 6, cy - 4, cx + 6, cy + 6], outline=(255, 255, 255, 255), width=3)
    draw.rectangle([cx - 4, cy - 12, cx + 4, cy - 8], fill=(255, 255, 255, 255))


# ---------------------------------------------------------------- build
def build():
    img = wallpaper()
    draw = ImageDraw.Draw(img, "RGBA")

    # Dynamic island.
    rounded(draw, [W // 2 - 62, 14, W // 2 + 62, 42], radius=14, fill=(0, 0, 0, 255))
    status_bar(draw)

    # Date + padlock + big clock.
    padlock(draw, W // 2, 66)
    text_center(draw, W // 2, 108, "Sunday, December 6", font(27), (255, 255, 255, 255))
    text_center(draw, W // 2, 132, "6:47", font(118), (255, 255, 255, 255))

    # The joke: five alarm notifications, escalating, then surrender.
    cards = [
        ("6:00 AM", "Alarm", "Time to wake up!"),
        ("6:09 AM", "Alarm snoozed", "9 more minutes. You earned it."),
        ("6:18 AM", "Alarm snoozed again", "That's 2 snoozes. No judgment."),
        ("6:27 AM", "Alarm snoozed again", "Snooze 3. I can do this all day."),
        ("6:36 AM", "Alarm", "Fine. Sleep in. I quit."),
    ]
    x, w, h, gap = 20, W - 40, 104, 12
    y = 268
    for when, title, body in cards:
        notification(img, draw, x, y, w, h, when, title, body)
        y += h + gap

    # Bottom lock-screen chrome.
    text_center(draw, W // 2, 872, "Swipe up to open", font(22), (230, 230, 230, 255))
    flashlight_icon(draw, 62, 936, 26)
    camera_icon(draw, W - 62, 936, 26)
    rounded(draw, [W // 2 - 70, 1000, W // 2 + 70, 1006], radius=3,
            fill=(255, 255, 255, 255))
    return img


def main():
    img = build()
    here = os.path.dirname(os.path.abspath(__file__))
    targets = [os.path.join(here, "entry.png")]
    outdir = "/output"
    try:
        os.makedirs(outdir, exist_ok=True)
        targets.append(os.path.join(outdir, "entry.png"))
    except OSError as exc:
        print(f"note: could not create /output: {exc}", file=sys.stderr)
    for path in targets:
        try:
            img.save(path, format="PNG", optimize=True)
            size = os.path.getsize(path)
            print(f"wrote {path} ({img.width}x{img.height}, {size} bytes)")
            assert size <= 1_048_576, "over the 1 MiB gate"
        except OSError as exc:
            print(f"note: could not write {path}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

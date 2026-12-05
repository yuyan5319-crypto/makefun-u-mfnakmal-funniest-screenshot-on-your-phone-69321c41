#!/usr/bin/env python3
"""Draw the funniest screenshot on my phone.

The joke: a lock screen at 6:47 AM. The 6:00 AM alarm has been snoozed
four times and, on the fifth notification, finally gives up and lets
me sleep in. One original screen, drawn entirely in code with the
Python standard library only -- no third-party packages.

Run:  python3 main.py
Writes entry.png next to this script (and to /output/entry.png when
that directory exists, which is where the grader looks). Deterministic:
no randomness, no network, no files read.

Gate check: entry.png is 576x1024 (inside the 1024x1024 cap) and well
under the 1 MiB limit.
"""

import math
import os
import struct
import sys
import zlib

W, H = 576, 1024
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


class Canvas:
    """A plain RGB raster canvas with scanline shape fills."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = self._off(x, y)
            self.px[o], self.px[o + 1], self.px[o + 2] = rgb

    def blend(self, x, y, rgb, alpha):
        """Blend rgb over the pixel with alpha 0..255."""
        if 0 <= x < self.w and 0 <= y < self.h and 0 < alpha:
            o = self._off(x, y)
            if alpha >= 255:
                self.px[o], self.px[o + 1], self.px[o + 2] = rgb
                return
            inv = 255 - alpha
            for i in range(3):
                self.px[o + i] = (rgb[i] * alpha + self.px[o + i] * inv) // 255

    def hline(self, x0, x1, y, rgb, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(x0, 0)
        x1 = min(x1, self.w - 1)
        if x1 < x0:
            return
        if alpha >= 255:
            o = self._off(x0, y)
            for x in range(x0, x1 + 1):
                self.px[o], self.px[o + 1], self.px[o + 2] = rgb
                o += 3
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, rgb, alpha)

    def rect(self, x0, y0, x1, y1, rgb, alpha=255):
        for y in range(max(y0, 0), min(y1, self.h - 1) + 1):
            self.hline(x0, x1, y, rgb, alpha)

    @staticmethod
    def _corner_dx(r, dy):
        """Half-width of a radius-r circle dy rows from its centre."""
        if dy >= r:
            return 0
        return int(math.sqrt(r * r - dy * dy))

    def _rounded_span(self, x0, x1, y0, y1, r, y):
        if y < y0 + r:
            dx = self._corner_dx(r, (y0 + r) - y)
            return x0 + r - dx, x1 - r + dx
        if y > y1 - r:
            dx = self._corner_dx(r, y - (y1 - r))
            return x0 + r - dx, x1 - r + dx
        return x0, x1

    def rounded_rect(self, x0, y0, x1, y1, r, rgb, alpha=255):
        for y in range(y0, y1 + 1):
            xa, xb = self._rounded_span(x0, x1, y0, y1, r, y)
            self.hline(xa, xb, y, rgb, alpha)

    def rounded_rect_outline(self, x0, y0, x1, y1, r, w, rgb, alpha=255):
        for y in range(y0, y1 + 1):
            xa, xb = self._rounded_span(x0, x1, y0, y1, r, y)
            if y < y0 + w or y > y1 - w:
                self.hline(xa, xb, y, rgb, alpha)
            else:
                self.hline(xa, xa + w - 1, y, rgb, alpha)
                self.hline(xb - w + 1, xb, y, rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=255):
        for y in range(cy - r, cy + r + 1):
            dy = abs(y - cy)
            dx = self._corner_dx(r, dy)
            self.hline(cx - dx, cx + dx, y, rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=255):
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            self.hline(cx - dx, cx + dx, y, rgb, alpha)

    def line(self, x0, y0, x1, y1, width, rgb, alpha=255):
        """Thick line: Bresenham steps stamped with discs."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        rad = max(0, width // 2)
        x, y = x0, y0
        while True:
            self.circle(x, y, rad, rgb, alpha)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def arc(self, cx, cy, r, a0, a1, width, rgb, alpha=255):
        """Arc outline, angles in degrees, 0 = east, going clockwise
        (positive angles go down, matching screen coordinates)."""
        steps = max(8, int(abs(a1 - a0) * r / 12) + 1)
        rad = max(0, width // 2)
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            x = int(round(cx + r * math.cos(a)))
            y = int(round(cy + r * math.sin(a)))
            self.circle(x, y, rad, rgb, alpha)

    def circle_outline(self, cx, cy, r, width, rgb, alpha=255):
        self.arc(cx, cy, r, 0, 360, width, rgb, alpha)

    def ellipse_outline(self, cx, cy, rx, ry, width, rgb, alpha=255):
        steps = max(16, int(math.pi * max(rx, ry)))
        rad = max(0, width // 2)
        for i in range(steps + 1):
            a = 2 * math.pi * i / steps
            x = int(round(cx + rx * math.cos(a)))
            y = int(round(cy + ry * math.sin(a)))
            self.circle(x, y, rad, rgb, alpha)


# ---------------------------------------------------------------- PNG encoder
def _chunk(tag, data):
    out = struct.pack(">I", len(data)) + tag + data
    out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return out


def encode_png(canvas):
    """Encode the canvas as a PNG (colour type 2, 8-bit) with zlib."""
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw += canvas.px[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )


# ---------------------------------------------------------------- bitmap fonts
# Hand-drawn 5x7 font ("#" = on). A font is (glyphs, width, height).
_FONT5_ROWS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "b": ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    "c": ("00000", "00000", "01110", "10001", "10000", "10001", "01110"),
    "d": ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "f": ("00110", "01001", "01000", "11110", "01000", "01000", "01000"),
    "g": ("00000", "01111", "10001", "10001", "01111", "00001", "01110"),
    "h": ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    "i": ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "j": ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    "k": ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "l": ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "n": ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "p": ("00000", "11110", "10001", "10001", "11110", "10000", "10000"),
    "q": ("00000", "01111", "10001", "10001", "01111", "00001", "00001"),
    "r": ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "s": ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    "t": ("01000", "01000", "11100", "01000", "01000", "01000", "00110"),
    "u": ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    "v": ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    "w": ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    "x": ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    "y": ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    "z": ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
}
FONT5 = (_FONT5_ROWS, 5, 7)

# Larger 7x11 digits for the big clock, same "#" convention.
_FONT_BIG_ROWS = {
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "10001",
          "10001", "10001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "00100",
          "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00001", "00010", "00100", "01000",
          "10000", "10000", "10000", "11111"),
    "3": ("11111", "00001", "00001", "00010", "00110", "00001", "00001",
          "00001", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "10001", "11111", "00001",
          "00001", "00001", "00001", "00001"),
    "5": ("11111", "10000", "10000", "11110", "00001", "00001", "00001",
          "00001", "10001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "10000", "11110", "10001", "10001",
          "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00010", "00100", "00100", "01000",
          "01000", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "10001", "01110", "10001", "10001",
          "10001", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "10001", "10001", "01111", "00001",
          "00001", "00010", "01100", "00100"),
    ":": ("00000", "01100", "01100", "00000", "00000", "00000", "00000",
          "01100", "01100", "00000", "00000"),
}
FONT_BIG = (_FONT_BIG_ROWS, 7, 11)


def text_width(s, font, scale):
    glyphs, gw, gh = font
    if not s:
        return 0
    return len(s) * (gw + 1) * scale - scale


def draw_text(c, x, y, s, font, scale, rgb, bold=False, alpha=255):
    glyphs, gw, gh = font
    blank = ("0" * gw,) * gh
    dx = x
    for ch in s:
        rows = glyphs.get(ch, blank)
        for gy, row in enumerate(rows):
            for gx, bit in enumerate(row):
                if bit == "1":
                    c.rect(dx + gx * scale, y + gy * scale,
                           dx + gx * scale + scale - 1,
                           y + gy * scale + scale - 1, rgb, alpha)
                    if bold:
                        c.rect(dx + gx * scale + 1, y + gy * scale,
                               dx + gx * scale + scale,
                               y + gy * scale + scale - 1, rgb, alpha)
        dx += (gw + 1) * scale


def draw_text_centered(c, cx, y, s, font, scale, rgb, bold=False, alpha=255):
    x = cx - text_width(s, font, scale) // 2
    draw_text(c, x, y, s, font, scale, rgb, bold=bold, alpha=alpha)


# ---------------------------------------------------------------- wallpaper
def wallpaper():
    """Dusk gradient with a few soft colour blobs, like a phone wallpaper."""
    c = Canvas(W, H)
    top = (23, 28, 64)       # deep indigo
    mid = (74, 43, 90)       # purple
    bot = (138, 74, 107)     # dusty rose
    for y in range(H):
        t = y / (H - 1)
        if t < 0.55:
            f = t / 0.55
            col = tuple(int(top[i] + (mid[i] - top[i]) * f) for i in range(3))
        else:
            f = (t - 0.55) / 0.45
            col = tuple(int(mid[i] + (bot[i] - mid[i]) * f) for i in range(3))
        c.hline(0, W - 1, y, col)
    # Soft blobs with a smooth radial falloff, standing in for a blur.
    blobs = [
        (196, 284, 164, (90, 60, 140)),
        (440, 760, 160, (150, 70, 110)),
        (380, 180, 140, (40, 60, 130)),
    ]
    for cx, cy, r, col in blobs:
        r2 = r * r
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            dy = y - cy
            for x in range(max(0, cx - r), min(W, cx + r + 1)):
                dx = x - cx
                d2 = dx * dx + dy * dy
                if d2 >= r2:
                    continue
                fall = 1.0 - d2 / r2
                a = int(0.35 * fall * fall * 255)
                if a:
                    c.blend(x, y, col, a)
    return c


# ---------------------------------------------------------------- lock-screen pieces
def clock_icon(c, x, y, s):
    """Black rounded-square app icon with a white clock face."""
    c.rounded_rect(x, y, x + s, y + s, s // 4, BLACK)
    cx, cy, r = x + s // 2, y + s // 2, s // 2 - 6
    c.circle_outline(cx, cy, r, 3, WHITE)
    c.line(cx, cy, cx, cy - r + 6, 3, WHITE)
    c.line(cx, cy, cx + r - 9, cy + 5, 3, WHITE)


def notification(c, x, y, w, h, when, title, body):
    """One iOS-style lock-screen notification card."""
    c.rounded_rect(x, y, x + w - 1, y + h - 1, 26, WHITE, alpha=38)
    clock_icon(c, x + 16, y + 16, 46)
    draw_text(c, x + 74, y + 18, "CLOCK", FONT5, 2, (235, 235, 235))
    tw = text_width(when, FONT5, 2)
    draw_text(c, x + w - 16 - tw, y + 18, when, FONT5, 2, (210, 210, 210))
    draw_text(c, x + 74, y + 44, title, FONT5, 3, WHITE, bold=True)
    draw_text(c, x + 16, y + 72, body, FONT5, 2, (240, 240, 240))


def status_bar(c):
    """Signal, wifi and a 5% battery, top right."""
    x0, y = W - 190, 16
    for i, bh in enumerate((6, 10, 14, 18)):
        bx = x0 + i * 7
        c.rect(bx, y + 18 - bh, bx + 4, y + 18, WHITE)
    wx = x0 + 42
    for r in (7, 12, 17):
        c.arc(wx, y + 18, r, 225, 315, 3, WHITE)
    c.circle(wx, y + 15, 2, WHITE)
    bx = x0 + 100
    c.rounded_rect_outline(bx, y + 2, bx + 46, y + 16, 4, 2, WHITE)
    c.rect(bx + 3, y + 5, bx + 6, y + 13, (255, 59, 48))
    c.rect(bx + 48, y + 6, bx + 51, y + 12, WHITE)
    draw_text(c, bx - 38, y + 1, "5%", FONT5, 2, WHITE, bold=True)


def padlock(c, cx, y):
    """Tiny padlock above the date, as on a real lock screen."""
    c.rounded_rect_outline(cx - 13, y + 10, cx + 13, y + 32, 5, 3, WHITE)
    c.arc(cx, y + 7, 9, 180, 360, 3, WHITE)


def flashlight_icon(c, cx, cy, r):
    c.circle(cx, cy, r, WHITE, alpha=40)
    for yy in range(cy - 12, cy + 3):
        f = (yy - (cy - 12)) / 14.0
        half = int(7 - 3 * f)
        c.hline(cx - half, cx + half, yy, WHITE)
    c.rect(cx - 5, cy + 2, cx + 5, cy + 12, WHITE)


def camera_icon(c, cx, cy, r):
    c.circle(cx, cy, r, WHITE, alpha=40)
    c.rounded_rect_outline(cx - 13, cy - 8, cx + 13, cy + 10, 4, 3, WHITE)
    c.ellipse_outline(cx, cy + 1, 6, 5, 3, WHITE)
    c.rect(cx - 4, cy - 12, cx + 4, cy - 8, WHITE)


# ---------------------------------------------------------------- build
def build():
    c = wallpaper()

    # Dynamic island.
    c.rounded_rect(W // 2 - 62, 14, W // 2 + 62, 42, 14, BLACK)
    status_bar(c)

    # Date + padlock + big clock.
    padlock(c, W // 2, 66)
    draw_text_centered(c, W // 2, 108, "Sunday, December 6", FONT5, 3, WHITE)
    draw_text_centered(c, W // 2, 132, "6:47", FONT_BIG, 9, WHITE)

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
        notification(c, x, y, w, h, when, title, body)
        y += h + gap

    # Bottom lock-screen chrome.
    draw_text_centered(c, W // 2, 872, "Swipe up to open", FONT5, 2,
                       (230, 230, 230))
    flashlight_icon(c, 62, 936, 26)
    camera_icon(c, W - 62, 936, 26)
    c.rounded_rect(W // 2 - 70, 1000, W // 2 + 70, 1006, 3, WHITE)
    return c


def main():
    try:
        data = encode_png(build())
    except Exception as exc:
        print(f"error: could not produce image: {exc}", file=sys.stderr)
        return 1
    if len(data) > 1_048_576:
        print("error: image over the 1 MiB gate", file=sys.stderr)
        return 1
    here = os.path.dirname(os.path.abspath(__file__))
    targets = [os.path.join(here, "entry.png")]
    try:
        os.makedirs("/output", exist_ok=True)
        targets.append(os.path.join("/output", "entry.png"))
    except OSError as exc:
        print(f"note: could not create /output: {exc}", file=sys.stderr)
    wrote = 0
    for path in targets:
        try:
            with open(path, "wb") as f:
                f.write(data)
            try:
                os.chmod(path, 0o644)
            except OSError:
                pass
            print(f"wrote {path} ({W}x{H}, {len(data)} bytes)")
            wrote += 1
        except OSError as exc:
            print(f"note: could not write {path}: {exc}", file=sys.stderr)
    if wrote == 0:
        print("error: no output file could be written", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

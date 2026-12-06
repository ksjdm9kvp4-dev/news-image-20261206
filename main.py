#!/usr/bin/env python3
"""Sum up 6 December 2026's world news in one image.

Draws a 1024x1024 newspaper front page (pure Python 3.13 standard library,
no network, no fonts on disk, no randomness) and writes it to
$MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png). Deterministic: the
same bytes on every run.

Stories (all reported on Sunday 6 December 2026, verified against multiple
news round-ups that day):
  LEAD  - Five oil tankers ablaze in the Strait of Hormuz; a US F-16 went
          down nearby and its pilot was rescued.
  HEAT  - Australia braces for 40C+ heat, up to 45C, with bushfire bans.
  TUNNEL- 26 killed in a truck fire in an expressway tunnel in China.
  MINE  - Gunmen attacked the Reko Diq mine camp in Pakistan and took
          miners hostage, among them two Australians.
  ATOM  - The Zaporizhzhia nuclear plant was reconnected to the grid
          (IAEA: Ferosplavna-1 line repaired during a local ceasefire).
  CIPHER- OpenAI and Anthropic sped up post-quantum encryption safeguards
          after finding weaknesses in internet cryptography.
  ALSO  - Bitcoin below $42,000; Nvidia delayed its quarterly filing;
          Trump named Mike Waltz White House press secretary.
"""

import os
import struct
import zlib
from binascii import crc32

W, H = 1024, 1024

PAPER = (246, 241, 230)   # newsprint
INK = (20, 20, 20)
NAVY = (14, 42, 71)
NAVY_LT = (28, 68, 110)
GOLD = (201, 162, 39)
RED = (178, 39, 30)
ORANGE = (224, 106, 24)
YELLOW = (240, 188, 40)
SKY = (168, 196, 214)
SEA = (24, 58, 92)
GREY = (120, 120, 116)
WHITE = (255, 255, 255)


class Canvas:
    """An RGB canvas backed by one bytearray; all drawing is deterministic."""

    def __init__(self, w=W, h=H, bg=PAPER):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err, x, y = dx - dy, x0, y0
        while True:
            self.rect(x - t // 2, y - t // 2, t, t, c)
            if x == x1 and y == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) ** 2) ** 0.5) if abs(yy - cy) <= r else 0
            self.rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def disc(self, cx, cy, r, c):
        self.circle(cx, cy, r, c)

    def ring(self, cx, cy, r, c, t=3):
        for yy in range(cy - r, cy + r + 1):
            d = abs(yy - cy)
            if d > r:
                continue
            outer = int((r * r - d * d) ** 0.5)
            inner = int(((r - t) ** 2 - d * d) ** 0.5) if d <= r - t else 0
            self.rect(cx - outer, yy, outer - inner, 1, c)
            self.rect(cx + inner + 1, yy, outer - inner, 1, c)

    def triangle(self, x0, y0, x1, y1, x2, y2, c):
        # Scanline fill of a triangle.
        pts = sorted(((x0, y0), (x1, y1), (x2, y2)), key=lambda p: p[1])
        (ax, ay), (bx, by), (cx, cy) = pts
        for y in range(ay, cy + 1):
            if y < by:
                xa = ax + (bx - ax) * (y - ay) / (by - ay) if by != ay else ax
                xb = ax + (cx - ax) * (y - ay) / (cy - ay) if cy != ay else ax
            else:
                xa = bx + (cx - bx) * (y - by) / (cy - by) if cy != by else bx
                xb = ax + (cx - ax) * (y - ay) / (cy - ay) if cy != ay else ax
            lo, hi = sorted((int(round(xa)), int(round(xb))))
            self.rect(lo, y, hi - lo + 1, 1, c)

    def poly(self, pts, c):
        # Fan fill; scenes only use convex polygons.
        for i in range(1, len(pts) - 1):
            self.triangle(pts[0][0], pts[0][1], pts[i][0], pts[i][1],
                          pts[i + 1][0], pts[i + 1][1], c)


def png_bytes(cv):
    """Encode the canvas as a PNG (filter 0 per scanline, zlib level 9)."""
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# --- 5x7 bitmap font (uppercase, digits, punctuation) ----------------------
# Each glyph is 7 rows of 5 cells; '1' is ink, '0' is blank.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    '*': ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
    # A bullet: a solid block, drawn as a filled square by the text code.
    '\u2022': ("00000", "00000", "01110", "01110", "01110", "00000", "00000"),
}


def text_width(s, scale):
    """Pixel width of s at the given scale (6 cells per char, minus 1 gap)."""
    if not s:
        return 0
    return len(s) * 6 * scale - scale


def draw_text(cv, x, y, s, scale, color):
    """Draw s (upper-cased; unknown glyphs become blanks) at scale."""
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' '])
        for r, row in enumerate(glyph):
            for c, cell in enumerate(row):
                if cell == '1':
                    cv.rect(cx + c * scale, y + r * scale, scale, scale, color)
        cx += 6 * scale
    return cx - x - scale if s else 0


def draw_text_centered(cv, cx, y, s, scale, color, max_w=None):
    """Draw s centred on cx; shrink the scale until it fits max_w."""
    sc = scale
    while max_w and text_width(s, sc) > max_w and sc > 1:
        sc -= 1
    draw_text(cv, cx - text_width(s, sc) // 2, y, s, sc, color)
    return sc


def wrap_text(s, max_w, scale):
    """Greedy word wrap of s into lines fitting max_w pixels at scale."""
    words = s.upper().split(' ')
    lines, cur = [], ''
    for word in words:
        trial = word if not cur else cur + ' ' + word
        if text_width(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_lines(cv, x, y, lines, scale, color, leading=None):
    """Draw wrapped lines; leading defaults to 9 cells."""
    lh = (leading if leading is not None else 9) * scale
    for i, line in enumerate(lines):
        draw_text(cv, x, y + i * lh, line, scale, color)
    return y + len(lines) * lh


def flame(cv, x, y, s):
    """A stylised flame of height ~s, base at (x, y)."""
    cv.triangle(x - s // 2, y, x + s // 2, y, x, y - s, ORANGE)
    cv.triangle(x - s // 4, y, x + s // 4, y, x, y - int(s * 0.62), YELLOW)
    cv.triangle(x - s // 8, y, x + s // 8, y, x, y - int(s * 0.35), WHITE)


def smoke(cv, x, y, r):
    """A rising smoke puff: three stacked grey discs."""
    puffs = [(0, 0, r, (96, 96, 96)),
             (-r // 2, -r, r * 3 // 4, (128, 128, 128)),
             (r // 3, -r * 2, r // 2, (160, 160, 160))]
    for dx, dy, rr, c in puffs:
        cv.disc(x + dx, y + dy, rr, c)


def tanker(cv, x, y, w, hull=(24, 24, 28)):
    """A tanker silhouette: hull, deck, bridge tower, funnel."""
    h = w // 5
    cv.rect(x, y, w, h, hull)
    cv.poly([(x, y), (x + w // 12, y - h // 2), (x + w, y - h // 2),
             (x + w, y)], hull)  # bow rake
    cv.rect(x + w * 3 // 4, y - h, w // 8, h, hull)      # bridge tower
    cv.rect(x + w // 6, y - h // 2, w // 14, h // 2, hull)  # funnel
    cv.rect(x + w * 3 // 4, y - h - 4, w // 8, 4, RED)   # bridge stripe


def scene_hormuz(cv, x, y, w, h):
    """Dusk sky, burning tankers on a dark strait, a jet overhead."""
    # Sky bands: dusk orange fading to dusk purple.
    bands = [(232, 126, 48), (214, 96, 52), (150, 70, 80), (90, 58, 96)]
    bh = h * 2 // 5 // len(bands)
    for i, c in enumerate(bands):
        cv.rect(x, y + i * bh, w, bh + 1, c)
    cv.disc(x + w * 5 // 6, y + h // 8, h // 10, (244, 214, 130))  # low sun
    # Jet silhouette with contrail.
    jx, jy = x + w * 3 // 5, y + h // 10
    cv.line(jx - 70, jy + 26, jx - 10, jy + 8, WHITE, 2)
    cv.poly([(jx, jy), (jx + 34, jy + 6), (jx + 8, jy + 12)], (30, 30, 34))
    cv.poly([(jx + 6, jy + 2), (jx + 16, jy - 12), (jx + 20, jy + 4)], (30, 30, 34))
    # Sea.
    sea_y = y + h * 2 // 5
    cv.rect(x, sea_y, w, h - h * 2 // 5, SEA)
    for i in range(5):
        cv.hline(x + (i * 53) % w, sea_y + 14 + i * 16, w // 3, (90, 140, 180), 2)
    # Three tankers, two burning.
    tanker(cv, x + 12, sea_y + h // 5, w // 3)
    flame(cv, x + w // 6, sea_y + h // 5 - 4, 46)
    flame(cv, x + w // 6 + 26, sea_y + h // 5 - 4, 34)
    smoke(cv, x + w // 6, sea_y + h // 5 - 52, 14)
    tanker(cv, x + w * 2 // 5, sea_y + h // 4, w // 4)
    flame(cv, x + w // 2, sea_y + h // 4 - 4, 40)
    smoke(cv, x + w // 2, sea_y + h // 4 - 46, 12)
    tanker(cv, x + w * 3 // 4, sea_y + h // 5 + 8, w // 5)


def scene_heat(cv, x, y, w, h):
    """Blazing sun, heat shimmer, a thermometer at 45C."""
    cv.rect(x, y, w, h, (238, 122, 40))
    cv.disc(x + w // 4, y + h // 3, h // 4, (250, 210, 60))
    cv.ring(x + w // 4, y + h // 3, h // 4 + 8, (250, 210, 60), 4)
    for i in range(4):  # heat shimmer waves
        xx = x + w // 2 + i * (w // 10)
        cv.line(xx, y + h - 12, xx + 10, y + h // 2, YELLOW, 3)
    # Thermometer.
    tx, ty = x + w * 3 // 4, y + h // 6
    cv.rect(tx - 8, ty, 16, h * 2 // 3, WHITE)
    cv.disc(tx, ty + h * 2 // 3, 22, RED)
    cv.rect(tx - 4, ty + h // 4, 8, h * 5 // 12, RED)
    cv.disc(tx, ty + h * 2 // 3, 12, (255, 90, 70))


def scene_tunnel(cv, x, y, w, h):
    """A road tunnel mouth at night with fire glowing inside.

    All sizes are proportions of h so nothing escapes the scene box.
    """
    cv.rect(x, y, w, h, (52, 52, 58))
    # Rock face around the mouth.
    cv.poly([(x, y), (x + w // 2, y + h // 4), (x, y + h)], (74, 74, 80))
    cv.poly([(x + w, y), (x + w // 2, y + h // 4), (x + w, y + h)], (74, 74, 80))
    # The mouth: a black portal with an orange glow, sized to fit.
    mx = x + w // 2
    top = y + h // 4
    r = h // 4
    cv.disc(mx, top + r, r, (10, 10, 12))
    cv.rect(mx - r, top + r, 2 * r, h - (top + r - y) - 4, (10, 10, 12))
    cv.disc(mx, top + r, r * 2 // 3, ORANGE)
    flame(cv, mx - r // 2, top + r + 6, r)
    flame(cv, mx + r // 2, top + r + 6, r * 3 // 4)
    # Road with one centre dash leading in.
    road_y = top + r + r // 2
    cv.rect(mx - 3, road_y, 6, 10, YELLOW)


def scene_mine(cv, x, y, w, h):
    """Desert mountains and a mine headframe."""
    cv.rect(x, y, w, h, (222, 196, 150))
    cv.poly([(x, y + h), (x + w // 4, y + h // 5), (x + w // 2, y + h)], (176, 132, 84))
    cv.poly([(x + w // 3, y + h), (x + w * 2 // 3, y + h // 8),
             (x + w, y + h)], (150, 108, 66))
    cv.disc(x + w * 5 // 6, y + h // 5, h // 8, (250, 220, 120))
    # Headframe: two legs, cross braces, hoist wheel.
    hx, hy = x + w // 5, y + h * 3 // 5
    cv.line(hx, hy, hx + 26, hy - 62, (40, 40, 44), 4)
    cv.line(hx + 52, hy, hx + 26, hy - 62, (40, 40, 44), 4)
    cv.line(hx + 8, hy - 20, hx + 44, hy - 20, (40, 40, 44), 3)
    cv.line(hx + 13, hy - 40, hx + 39, hy - 40, (40, 40, 44), 3)
    cv.disc(hx + 26, hy - 62, 10, (40, 40, 44))
    cv.rect(hx - 8, hy, 68, 8, (40, 40, 44))


def scene_atom(cv, x, y, w, h):
    """Cooling towers under a pale sky, power lines humming again."""
    cv.rect(x, y, w, h, (196, 216, 228))
    cv.disc(x + w * 4 // 5, y + h // 5, h // 9, (250, 230, 140))
    for tx in (x + w // 6, x + w // 2):
        # Cooling tower: waisted trapezoid with rim.
        cv.poly([(tx, y + h * 4 // 5), (tx + 14, y + h // 5),
                 (tx + 66, y + h // 5), (tx + 80, y + h * 4 // 5)],
                (226, 228, 230))
        cv.rect(tx + 10, y + h // 5 - 6, 60, 8, (200, 202, 204))
        cv.rect(tx + 22, y + h // 2, 36, 4, (170, 172, 174))
    # Power pylon and lines.
    px, py = x + w * 5 // 6, y + h * 3 // 5
    cv.line(px, py, px, py - 64, (60, 60, 64), 4)
    cv.line(px - 26, py - 52, px + 26, py - 52, (60, 60, 64), 3)
    cv.line(px - 20, py - 34, px + 20, py - 34, (60, 60, 64), 3)
    cv.line(0 + x, py - 52, px - 26, py - 40, (90, 90, 94), 2)


def scene_cipher(cv, x, y, w, h):
    """A shield over a circuit board: encryption under guard."""
    cv.rect(x, y, w, h, NAVY)
    # Circuit traces.
    for i in range(5):
        yy = y + 14 + i * (h // 6)
        cv.hline(x + 10, yy, w - 20, NAVY_LT, 2)
        cv.disc(x + 14 + (i * 37) % (w - 40), yy, 5, GOLD)
    # Shield.
    sx, sy = x + w // 2, y + h // 2
    cv.poly([(sx, sy - h // 3), (sx + w // 4, sy - h // 4),
             (sx + w // 4, sy + h // 12), (sx, sy + h // 3),
             (sx - w // 4, sy + h // 12), (sx - w // 4, sy - h // 4)],
            (240, 244, 248))
    cv.poly([(sx, sy - h // 3 + 12), (sx + w // 4 - 12, sy - h // 4 + 12),
             (sx + w // 4 - 12, sy + h // 12), (sx, sy + h // 3 - 14),
             (sx - w // 4 + 12, sy + h // 12),
             (sx - w // 4 + 12, sy - h // 4 + 12)], GOLD)
    # Keyhole.
    cv.disc(sx, sy - h // 14, 12, NAVY)
    cv.triangle(sx - 8, sy + 2, sx + 8, sy + 2, sx, sy + h // 6, NAVY)


def frame(cv, x, y, w, h, color=INK, t=2):
    cv.hline(x, y, w, color, t)
    cv.hline(x, y + h - t, w, color, t)
    cv.vline(x, y, h, color, t)
    cv.vline(x + w - t, y, h, color, t)


def panel(cv, x, y, w, h, scene, scene_h, kicker, headline, deck,
          head_scale=3, deck_scale=2):
    """One news panel: illustration, red kicker, headline, one-line deck."""
    frame(cv, x, y, w, h)
    scene(cv, x + 2, y + 2, w - 4, scene_h)
    ty = y + scene_h + 12
    draw_text(cv, x + 8, ty, kicker, 2, RED)
    ty += 24
    lines = wrap_text(headline, w - 16, head_scale)
    ty = draw_lines(cv, x + 8, ty, lines, head_scale, INK)
    ty += 4
    draw_lines(cv, x + 8, ty, wrap_text(deck, w - 16, deck_scale),
               deck_scale, (70, 70, 70))


def build():
    cv = Canvas()
    # Masthead.
    cv.rect(24, 24, 976, 104, NAVY)
    draw_text_centered(cv, 512, 38, "THE WORLD IN ONE PAGE", 2, GOLD)
    draw_text_centered(cv, 512, 62, "SUNDAY, 6 DECEMBER 2026", 5, WHITE)
    cv.rect(24, 128, 976, 4, GOLD)

    # Lead story: the Strait of Hormuz.
    panel(cv, 24, 148, 636, 412, scene_hormuz, 240, "LEAD - MIDDLE EAST",
          "FIRE IN THE STRAIT OF HORMUZ",
          "FIVE TANKERS ABLAZE OFF IRAN - F-16 DOWN, PILOT RESCUED",
          head_scale=4)

    # Right column: heat, then the tunnel fire. Decks are one line so
    # nothing is cut off at the panel's bottom edge.
    panel(cv, 676, 148, 324, 198, scene_heat, 84, "HEATWAVE",
          "AUSTRALIA BRACES FOR 40C+ HEAT",
          "BUSHFIRE BANS AT 45C")
    panel(cv, 676, 362, 324, 198, scene_tunnel, 84, "DISASTER",
          "26 KILLED IN CHINA TUNNEL FIRE",
          "EXPRESSWAY TUNNEL BLAZE")

    # Bottom row: Pakistan, Zaporizhzhia, AI encryption.
    panel(cv, 24, 576, 314, 344, scene_mine, 170, "SECURITY",
          "GUNMEN SEIZE MINERS IN PAKISTAN",
          "HOSTAGES TAKEN AT REKO DIQ MINE CAMP")
    panel(cv, 354, 576, 314, 344, scene_atom, 170, "ENERGY",
          "ZAPORIZHZHIA PLANT BACK ON GRID",
          "IAEA: POWER LINE REPAIRED IN CEASEFIRE")
    panel(cv, 684, 576, 316, 344, scene_cipher, 170, "TECHNOLOGY",
          "AI GIANTS RACE TO SHIELD ENCRYPTION",
          "OPENAI & ANTHROPIC SPEED POST-QUANTUM SHIFT")

    # Footer strip: the rest of the day in one line.
    cv.rect(24, 928, 976, 72, NAVY)
    draw_text_centered(cv, 512, 938,
                       "ALSO: BITCOIN BELOW $42,000 - NVIDIA DELAYS FILING",
                       2, WHITE)
    draw_text_centered(cv, 512, 960,
                       "TRUMP NAMES WALTZ PRESS SECRETARY",
                       2, WHITE)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(build())
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    w, h = W, H
    assert len(data) <= 1048576, f"entry.png is {len(data)} bytes, over 1 MiB"
    print(f"wrote {path}: {len(data)} bytes, {w}x{h} pixels")
    print("OK: 1024x1024, within 1 MiB, deterministic (no time, no random)")


if __name__ == "__main__":
    main()




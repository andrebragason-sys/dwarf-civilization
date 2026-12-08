"""Pictures of the fort's important moments (0.82.0; owner, 2026-12-07 23:01-23:22:
pictures of important events, with the parties in frame, shown on the blog beside
the story; approved style: low-resolution pixel scenes with flat colour, blocky
shading and black dwarf silhouettes; "be careful with colors and make sure they
are not too saturated, except for lava and special things like blood and magic").

Each scene is drawn from the game's data on a 120x68 canvas and written 16 times
larger (1920x1088) as a PNG in `<state>/pictures/`, with one line per picture in
`<state>/pictures.jsonl`: {file, year, tick, kind, caption, people, event}.
Every colour passes through `tone()`, which takes the saturation down to about
half; only colours marked special (lava, blood, magic, a beast's eyes) keep
their full strength.

Moments pictured (once each):
  beast       a great beast in sight (the cavern, or at the gate): the beast,
              the squads ready, how many on each side;
  siege       invaders seen: the host on the field, soldiers on the walls;
  followed    a dwarf newly followed for abnormal behaviour: the tavern, the
              onlookers on one side, the one they watch on the other (told
              through others' eyes);
  burial      the burial floor finished: its hall, coffins and mourners;
  library     the first bookcases standing: shelves, scholars at the table;
  portrait    the hold itself, once a year at the turn of the year.

Pure Python (no image library): the canvas is a list of rows, the PNG is
written with zlib.
"""
import colorsys
import json
import math
import random
import struct
import zlib

W, H, S = 120, 68, 16
SATURATION = 0.55


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def tone(c, special=False):
    """Take the saturation down (owner: not too saturated), unless special."""
    if special:
        return c
    r, g, b = (v / 255.0 for v in c)
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb(hh, ll, ss * SATURATION)
    return tuple(int(round(v * 255)) for v in (r, g, b))


def shade(c, d):
    return tuple(max(0, min(255, int(v + d))) for v in c)


class Canvas:
    def __init__(self, seed):
        self.seed = seed
        self.r = random.Random(seed)
        self.px = [[(0, 0, 0)] * W for _ in range(H)]

    # Colour in: every colour is toned unless special.
    def col(self, c, special=False):
        return tone(hexc(c) if isinstance(c, str) else c, special)

    def put(self, x, y, c, special=False):
        if 0 <= x < W and 0 <= y < H:
            self.px[y][x] = self.col(c, special)

    def tex(self, x, y, jit):
        v = random.Random(x // 3 + (y // 2) * 7919 + self.seed * 31).random()
        return -jit if v < 0.16 else (jit if v < 0.30 else 0)

    def bands(self, cols, ys, wave=False):
        for y in range(H):
            for x in range(W):
                i = 0
                for k, yy in enumerate(ys):
                    if y >= yy + (int(2 * math.sin((x + k * 13) / 9.0)) if wave else 0):
                        i = k + 1
                self.px[y][x] = self.col(cols[min(i, len(cols) - 1)])

    @staticmethod
    def in_poly(x, y, pts):
        inside, j = False, len(pts) - 1
        for i in range(len(pts)):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi:
                inside = not inside
            j = i
        return inside

    def poly(self, pts, c, jit=10, light=None, special=False):
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
            for x in range(max(0, int(min(xs))), min(W, int(max(xs)) + 1)):
                if self.in_poly(x + 0.5, y + 0.5, pts):
                    self._paint(x, y, c, jit, light, special)

    def ellipse(self, x0, y0, x1, y1, c, jit=10, light=None, special=False):
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, max(0.5, (x1 - x0) / 2), max(0.5, (y1 - y0) / 2)
        for y in range(max(0, int(y0)), min(H, int(y1) + 1)):
            for x in range(max(0, int(x0)), min(W, int(x1) + 1)):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                    self._paint(x, y, c, jit, light, special)

    def _paint(self, x, y, c, jit, light, special):
        cc = hexc(c)
        if light:
            cc = shade(cc, light(x, y))
        self.px[y][x] = self.col(shade(cc, self.tex(x, y, jit)), special)

    def rect(self, x, y, w, h, c, jit=0, special=False):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < W and 0 <= yy < H:
                    self._paint(xx, yy, c, jit, None, special)

    def glow(self, cx, cy, r, amount):
        for y in range(max(0, cy - r), min(H, cy + r + 1)):
            for x in range(max(0, cx - 2 * r), min(W, cx + 2 * r + 1)):
                d = math.hypot((x - cx) / 2.0, y - cy)
                if d < r:
                    self.px[y][x] = shade(self.px[y][x], amount * (1 - d / r))

    def mountain(self, peaks, base, floor, jit=10):
        for x in range(W):
            near = min(peaks, key=lambda p: p[1] + abs(x - p[0]) * p[2])
            top = int(near[1] + abs(x - near[0]) * near[2])
            for y in range(max(0, top), min(H, floor)):
                c = shade(hexc(base), 12 if x < near[0] else -6)
                c = shade(c, self.tex(x, y, jit))
                if (x * 2 + y * (1 if x < near[0] else -1)) % 11 == 0 and y > top + 2:
                    c = shade(c, -14)
                self.px[y][x] = self.col(c)

    def cloud(self, x, y, w, c='#f3ead0'):
        for i, (dx, ww) in enumerate(((2, w - 4), (0, w), (3, w - 8))):
            for xx in range(x + dx, x + dx + ww):
                self.put(xx, y + i, shade(hexc(c), 0 if i < 2 else -15))

    def dwarf(self, x, y, axe=False, shield=False, flip=False, c='#000000'):
        """A dwarf: two wide, four tall, a helmet point; feet at y."""
        for yy in range(y - 3, y + 1):
            self.put(x, yy, c)
            self.put(x + 1, yy, c)
        style = (x * 7 + y * 3) % 3  # Helmets and beards differ a little from dwarf to dwarf.
        if style == 0:
            self.put(x + (0 if flip else 1), y - 4, c)
        elif style == 1:
            self.put(x, y - 4, c)
            self.put(x + 1, y - 4, c)
        self.put(x + (-1 if flip else 2), y - 2, c) if style == 2 else None
        if axe:
            ax = x + (-1 if flip else 2)
            for yy in range(y - 5, y - 1):
                self.put(ax, yy, c)
            self.put(ax + (-1 if flip else 1), y - 5, c)
            self.put(ax + (-1 if flip else 1), y - 4, c)
        if shield:
            sx = x + (2 if flip else -1)
            for yy in range(y - 3, y - 1):
                self.put(sx, yy, c)

    def child(self, x, y, c='#000000'):
        for yy in range(y - 2, y + 1):
            self.put(x, yy, c)
            self.put(x + 1, yy, c)

    def png(self, path):
        raw = bytearray()
        for row in self.px:
            line = bytearray()
            for (r, g, b) in row:
                line += bytes((r, g, b)) * S
            line = b'\x00' + bytes(line)
            raw += line * S
        def chunk(kind, data):
            body = kind + data
            return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)
        out = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W * S, H * S, 8, 2, 0, 0, 0)) + \
            chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b'')
        path.write_bytes(out)


# --- The beasts' shapes and colours (from the creature's name; special eyes).
BEAST_COLOURS = {'forgotten beast': '#7a2a78', 'titan': '#8a8070', 'dragon': '#3a8a3a', 'hydra': '#4a7a5a',
                 'roc': '#8a6a4a', 'bronze colossus': '#a07a3a', 'cyclops': '#8a6a5a', 'ettin': '#7a6a5a',
                 'minotaur': '#6a4a3a', 'giant': '#8a7a6a', 'demon': '#7a2020', 'werebeast': '#5a4a3a'}


def beast_colour(name):
    n = (name or '').lower()
    if 'were' in n:
        return BEAST_COLOURS['werebeast']
    for k, v in BEAST_COLOURS.items():
        if k in n:
            return v
    return '#6a3a6a'


def draw_beast(c, x0, y0, x1, y1, colour, legs=7):
    c.ellipse(x0, y0, x1, y1, colour, 14, light=lambda x, y: 10 if x < (x0 + x1) / 2 else -8)
    dark = '#%02x%02x%02x' % shade(hexc(colour), -45)
    for k in range(legs):
        lx = int(x0 + 2 + k * (x1 - x0 - 4) / max(1, legs - 1))
        for t in range(10):
            c.put(lx + int(2 * math.sin(t / 2 + k)), int(y1) - 2 + t, dark)
            c.put(lx + 1 + int(2 * math.sin(t / 2 + k)), int(y1) - 2 + t, dark)
    for ex in (0.3, 0.5, 0.7):
        c.rect(int(x0 + (x1 - x0) * ex), int(y0 + (y1 - y0) * 0.3), 2, 2, '#ffe14a', special=True)


def _dark(colour, d=-45):
    return '#%02x%02x%02x' % shade(hexc(colour), d)


def draw_dragon(c, colour):
    # A long body, a neck rising to a horned head, a folded wing, a curling tail.
    c.poly([(70, 40), (78, 30), (100, 30), (108, 38), (104, 44), (74, 44)], colour, 12)
    c.poly([(78, 32), (72, 22), (68, 12), (72, 10), (76, 20), (82, 30)], colour, 12)
    c.poly([(64, 12), (74, 8), (76, 14), (66, 16)], colour, 10)
    c.put(67, 11, '#ffe14a', special=True)
    c.put(70, 7, '#d8d0b8')
    c.put(73, 6, '#d8d0b8')
    c.poly([(84, 32), (96, 16), (104, 28), (98, 32)], _dark(colour, 20), 8)
    for t in range(14):
        c.put(108 + t // 2, 40 - int(4 * math.sin(t / 3.0)), colour)
        c.put(108 + t // 2, 41 - int(4 * math.sin(t / 3.0)), colour)
    for lx in (76, 82, 96, 102):
        c.rect(lx, 44, 2, 8, _dark(colour))


def draw_giant(c, colour):
    # A towering figure: titans, giants, ettins, cyclopes, colossi.
    c.rect(86, 34, 5, 20, _dark(colour, -20), 8)
    c.rect(94, 34, 5, 20, _dark(colour, -20), 8)
    c.poly([(82, 12), (102, 12), (104, 36), (80, 36)], colour, 12)
    c.ellipse(86, 2, 98, 13, colour, 10)
    c.rect(76, 14, 5, 18, colour, 8)
    c.rect(103, 14, 5, 18, colour, 8)
    c.rect(89, 6, 2, 2, '#ffe14a', special=True)
    c.rect(94, 6, 2, 2, '#ffe14a', special=True)


def draw_werebeast(c, colour):
    # A hunched, furred shape on four legs, ears up.
    c.poly([(74, 34), (80, 26), (98, 24), (106, 30), (104, 40), (76, 42)], colour, 16)
    c.poly([(98, 24), (104, 16), (110, 18), (112, 26), (106, 30)], colour, 14)
    c.put(105, 14, colour)
    c.put(109, 15, colour)
    c.put(108, 20, '#d8f070', special=True)
    for lx in (78, 84, 96, 102):
        c.rect(lx, 40, 2, 10, _dark(colour))
    c.glow(92, 30, 10, 12)


def draw_undead(c, colour):
    # Pale, gaunt shapes in a ragged line.
    for i in range(6):
        x = 76 + i * 5
        c.rect(x, 30 + (i % 2), 2, 9, '#9aa29a')
        c.put(x + (i % 2), 29 + (i % 2), '#b8c0b0')
        c.put(x + 2, 33, '#9aa29a')
        c.put(x + 1, 31 + (i % 2), '#7aff9a', special=True)


def draw_creature(c, name, colour):
    n = (name or '').lower()
    if 'dragon' in n or 'hydra' in n:
        draw_dragon(c, colour)
    elif any(k in n for k in ('titan', 'giant', 'ettin', 'cyclops', 'colossus', 'minotaur')):
        draw_giant(c, colour)
    elif 'were' in n:
        draw_werebeast(c, colour)
    elif any(k in n for k in ('zombie', 'corpse', 'undead', 'mummy', 'necromancer', 'husk')):
        draw_undead(c, colour)
    else:
        draw_beast(c, 72, 20, 106, 44, colour)


# --- Scenes. Each takes the facts and returns a Canvas.
def scene_beast(facts):
    c = Canvas(facts.get('seed', 1))
    cavern = facts.get('where') == 'cavern'
    if cavern:
        c.bands(['#04180f', '#062316', '#0a2d1c'], [22, 40])
        c.poly([(0, 0), (30, 0), (18, 8), (10, 24), (6, 46), (0, 68)], '#0b2a1a', 8)
        c.poly([(120, 0), (88, 0), (102, 8), (110, 22), (114, 46), (120, 68)], '#0b2a1a', 8)
        for x, h, cap, colour in ((14, 26, 7, '#3fa2c6'), (26, 18, 5, '#b04a5a'), (90, 24, 6, '#3fa2c6')):
            c.rect(x, 50 - h, 1, h, '#20404a')
            c.ellipse(x - cap, 50 - h - 2, x + cap, 50 - h + 2, colour, 16)
        c.poly([(0, 50), (40, 47), (80, 48), (120, 46), (120, 68), (0, 68)], '#2f6a4a', 10)
        c.poly([(0, 56), (50, 53), (120, 55), (120, 68), (0, 68)], '#4a885a', 10)
        c.ellipse(44, 51, 66, 55, '#2a5f90', 10)
    else:
        c.bands(['#6a90b0', '#7aa0bc', '#8eb0c8'], [14, 26], wave=True)
        c.mountain([(20, 26, 0.9), (50, 24, 1.0)], '#7a7a90', 50)
        c.poly([(0, 46), (120, 44), (120, 68), (0, 68)], '#4a7a45', 12)
    draw_creature(c, facts.get('beast'), beast_colour(facts.get('beast')))
    soldiers = max(1, min(14, facts.get('soldiers') or 6))
    c.poly([(0, 44), (34, 42), (38, 46), (0, 48)], '#3b4a3a', 8)
    for i in range(soldiers):
        c.dwarf(4 + i * 2 + (i % 2), 45 if i % 2 else 44, axe=i % 3 != 1, shield=i % 3 == 1)
    return c


def scene_siege(facts):
    c = Canvas(facts.get('seed', 2))
    c.bands(['#d09070', '#b87860', '#905a54'], [16, 30], wave=True)
    c.cloud(8, 10, 20, '#e0b090')
    c.cloud(60, 6, 26, '#e0b090')
    c.mountain([(10, 30, 1.1), (34, 34, 1.0)], '#6a5a60', 48)
    c.poly([(60, 68), (70, 30), (84, 16), (96, 22), (108, 12), (120, 18), (120, 68)], '#5a5258', 10,
           light=lambda x, y: 8 if x < 90 else -6)
    c.rect(86, 34, 7, 8, '#1a1416')
    c.rect(80, 15, 26, 1, '#6a6066')
    for i in range(min(8, max(1, facts.get('soldiers') or 6))):
        c.dwarf(82 + i * 3, 15, axe=True)
    c.poly([(0, 48), (70, 44), (66, 68), (0, 68)], '#7a604a', 10)
    for i in range(min(24, max(3, facts.get('enemies') or 10))):
        x, y = 4 + i * 2 + (i % 3), 55 + (i % 4)
        c.dwarf(x, y, c='#1e2a22')
        for yy in range(y - 6, y - 2):
            c.put(x + 2, yy, '#1e2a22')
    return c


def scene_followed(facts):
    c = Canvas(facts.get('seed', 4))
    c.bands(['#2a1e16', '#36281c', '#443222'], [18, 36])
    for x in (14, 46, 78):
        c.rect(x, 14, 4, 3, '#e8c070')
    c.poly([(0, 44), (120, 40), (120, 68), (0, 68)], '#5a4230', 10)
    for x in (10, 40, 70):
        c.rect(x, 44, 14, 2, '#7a5a3a')
        c.rect(x + 1, 46, 1, 4, '#5a4430')
        c.rect(x + 12, 46, 1, 4, '#5a4430')
    c.rect(98, 26, 10, 18, '#d8b070')
    c.rect(99, 25, 8, 1, '#d8b070')
    for y in range(44, 56):
        for x in range(96 - (y - 44) // 2, 110 + (y - 44) // 2):
            if 0 <= x < W:
                c.px[y][x] = shade(c.px[y][x], 30)
    for i, x in enumerate((8, 11, 14, 18, 21, 25)):
        c.dwarf(x, 58 + i % 2)
    if facts.get('child'):
        c.child(102, 43)
    else:
        c.dwarf(102, 43)
    if facts.get('blood'):
        for x, y in ((96, 50), (97, 50), (98, 51), (95, 51), (97, 52)):
            c.put(x, y, '#7a0f14', special=True)
    if facts.get('were'):
        c.ellipse(100, 30, 108, 36, '#c0a0ff', 4, special=True)  # A pale, uncanny light: the curse.
    return c


def scene_burial(facts):
    c = Canvas(facts.get('seed', 3))
    c.bands(['#120e0c', '#1a1410', '#221a14'], [20, 40])
    c.poly([(0, 0), (120, 0), (120, 14), (100, 8), (60, 5), (20, 8), (0, 14)], '#2b2018', 8)
    c.ellipse(12, 34, 108, 66, '#5a4a3c', 10, light=lambda x, y: 14 - abs(x - 60) // 4)
    c.ellipse(40, 42, 80, 58, '#6a5a48', 8)
    c.glow(60, 22, 14, 30)
    c.rect(59, 20, 2, 3, '#ffb040', special=True)
    coffins = max(6, min(18, facts.get('coffins') or 14))
    for k in range(coffins):
        a = math.pi * (0.08 + 0.84 * k / max(1, coffins - 1))
        x, y = int(60 - 44 * math.cos(a)), int(50 - 14 * math.sin(a))
        c.rect(x - 1, y - 1, 3, 2, '#7a5a3a')
    for x, y in ((40, 48), (80, 48), (50, 44), (70, 44)):
        c.rect(x, y - 5, 1, 5, '#c0b8aa')
    for x in (48, 50, 58, 60):
        c.dwarf(x, 62)
    c.rect(48, 57, 14, 1, '#7a5a3a')
    c.dwarf(30, 60)
    c.dwarf(86, 60, flip=True)
    return c


def scene_library(facts):
    c = Canvas(facts.get('seed', 6))
    c.bands(['#1c1612', '#241c16', '#2e241c'], [16, 38])
    c.poly([(0, 46), (120, 44), (120, 68), (0, 68)], '#4a3c30', 10)
    spines = ['#8a3a3a', '#3a4a7a', '#b8a050', '#3a6a4a', '#6a4a7a', '#a0703a', '#d0c8b0']
    for bx in (6, 22, 38, 82, 98)[:max(1, min(5, facts.get('bookcases') or 5))]:
        c.rect(bx, 14, 13, 32, '#5a3e24', 6)
        for shelf in range(4):
            y = 17 + shelf * 7
            c.rect(bx + 1, y + 5, 11, 1, '#3a2818')
            x = bx + 1
            while x < bx + 12:
                h = 4 + c.r.choice((0, 1))
                c.rect(x, y + 5 - h, 1, h, c.r.choice(spines))
                x += 1 + (c.r.random() < 0.2)
    c.rect(58, 12, 2, 2, '#ffd27a', special=True)
    c.rect(52, 48, 24, 2, '#7a5434')
    c.rect(63, 45, 1, 1, '#ffcc55', special=True)
    for x in (54, 60):
        c.dwarf(x, 58)
    c.dwarf(70, 58, flip=True)
    return c


def scene_portrait(facts):
    c = Canvas(facts.get('seed', 2))
    season = facts.get('season', 0)
    sky = [['#7aa8c8', '#8ab4d0', '#9cc0d8'], ['#6aa0c8', '#7cb0d4', '#90bede'],
           ['#c0a080', '#c8ac8c', '#d4bc9c'], ['#a8b4c0', '#b4c0cc', '#c4ccd6']][season % 4]
    c.bands(sky, [14, 26], wave=True)
    c.cloud(10, 8, 22)
    c.cloud(70, 11, 18)
    c.mountain([(16, 26, 0.9), (42, 24, 1.0), (60, 28, 0.8)], '#8a8aa0', 50)
    land = ['#4a8a4a', '#4a8a45', '#8a7a4a', '#d8dce0'][season % 4]
    c.poly([(0, 44), (70, 42), (60, 68), (0, 68)], land, 12)
    stone = facts.get('stone_colour') or '#7a7a7a'
    c.poly([(52, 68), (62, 40), (72, 22), (82, 8), (92, 14), (100, 6), (112, 12), (120, 10), (120, 68)], stone, 12,
           light=lambda x, y: 10 if (x + y) < 120 else -10)
    c.rect(88, 26, 9, 9, '#2c2c2c')
    c.rect(86, 27, 1, 8, '#b8b8b8')
    c.rect(98, 27, 1, 8, '#b8b8b8')
    c.poly([(92, 35), (96, 35), (80, 50), (56, 64), (46, 68), (36, 68), (56, 58), (78, 46)], '#a0a0a0', 8)
    for x, y in ((60, 59), (66, 55), (72, 51)):
        c.dwarf(x, y)
    c.rect(74, 6, 1, 6, '#9a9aa8')
    c.rect(75, 6, 3, 2, '#9a3a3a')
    return c


SCENES = {'beast': scene_beast, 'siege': scene_siege, 'followed': scene_followed, 'burial': scene_burial,
          'library': scene_library, 'portrait': scene_portrait}


def make(directory, kind, facts, caption, event=None, people=None, year=None, tick=None):
    """Draw one picture; returns its index line."""
    folder = directory / 'pictures'
    folder.mkdir(exist_ok=True)
    name = '%s-%s-%s.png' % (year if year is not None else 'x', tick if tick is not None else 'x', kind)
    SCENES[kind](facts).png(folder / name)
    line = {'file': 'pictures/' + name, 'year': year, 'tick': tick, 'kind': kind, 'caption': caption,
            'people': people or [], 'event': event}
    with open(directory / 'pictures.jsonl', 'a', encoding='utf-8') as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + '\n')
    return line


def moments(skills, snapshot, memory):
    """What deserves a picture now and has none yet: [(key, kind, facts, caption, people)]."""
    out = []
    done = set(memory.get('done') or [])
    year, tick = snapshot.get('year'), snapshot.get('tick', 0)
    defence = skills.get('defence') or {}
    last = defence.get('last') or {}
    soldiers = (defence.get('squad') or {}).get('members') or 0
    threats = (last.get('threats') if isinstance(last.get('threats'), list) else []) or []
    shut = (last.get('shut_out') if isinstance(last.get('shut_out'), list) else []) or []
    for t in threats + shut:
        if t.get('kind') == 'great beast':
            key = 'beast:%s' % t.get('name')
            if key not in done:
                where = 'cavern' if t in shut else 'gate'
                out.append((key, 'beast', {'beast': t.get('name'), 'soldiers': soldiers, 'where': where, 'seed': len(done) + 1},
                            '%s, and the squads of the hold standing ready%s.' % (
                                t.get('name', 'A great beast').split(',')[0],
                                ' beyond the sealed stair' if where == 'cavern' else ' at the gate'), [t.get('name')]))
    invaders = [t for t in threats if t.get('kind') == 'invader']
    if len(invaders) >= 5:
        key = 'siege:%s:%s' % (year, tick // 33600)
        if key not in done and not any(k.startswith('siege:%s:' % year) and int(k.split(':')[2]) >= tick // 33600 - 1
                                       for k in done if k.startswith('siege:')):
            out.append((key, 'siege', {'enemies': last.get('threat_count') or len(invaders), 'soldiers': soldiers,
                                       'seed': len(done) + 2},
                        'The host at the gate: %d enemies in sight, the soldiers on the walls.' % (
                            last.get('threat_count') or len(invaders)), []))
    for pid, person in ((skills.get('follow') or {}).get('people') or {}).items():
        key = 'followed:%s' % pid
        if key not in done:
            reasons = '; '.join(person.get('reasons') or [])
            out.append((key, 'followed', {'child': person.get('child'), 'blood': 'kill' in reasons,
                                          'were': 'were-beast' in reasons, 'seed': int(pid) % 97},
                        'The others watch %s: %s.' % ((person.get('name') or '').split(',')[0], reasons),
                        [person.get('name')]))
    records = ((skills.get('rooms') or {}).get('rooms') or {})
    if (records.get('burial_hall') or {}).get('status') == 'done' and 'burial' not in done:
        out.append(('burial', 'burial', {'coffins': (records['burial_hall'].get('slots') or 28) // 2, 'seed': 3},
                    'The hall of the dead stands finished, alone on its own floor.', []))
    books = skills.get('books') or {}
    if (books.get('firsts') or {}).get('bookcases') and 'library' not in done:
        out.append(('library', 'library', {'bookcases': ((books.get('last') or {}).get('bookcases')) or 5, 'seed': 6},
                    'The first bookcases stand in the library; the scholars have somewhere to keep their works.', []))
    if year is not None and 'portrait:%s' % year not in done and tick < 100800:
        out.append(('portrait:%s' % year, 'portrait', {'season': tick // 100800, 'seed': year},
                    'The hold at the turn of the year %s.' % year, []))
    return out


def step(controller, snapshot):
    from fortress_rules import idle
    skills = controller.a.setdefault('skills', {})
    memory = skills.setdefault('pictures', {})
    if idle(controller):
        return None
    try:
        found = moments(skills, snapshot, memory)
    except Exception as exc:
        controller.loop.event('pictures_failed', error=str(exc))
        return None
    made = []
    for key, kind, facts, caption, people in found[:2]:  # At most two a cycle: drawing takes a moment.
        try:
            line = make(controller.loop.directory, kind, facts, caption, event=key, people=people,
                        year=snapshot.get('year'), tick=snapshot.get('tick'))
        except Exception as exc:
            controller.loop.event('picture_failed', kind=kind, error=str(exc))
            continue
        memory.setdefault('done', []).append(key)
        controller.loop.event('picture', **{('picture_kind' if k == 'kind' else k): v for k, v in line.items()})
        made.append(line)
    if made:
        controller.loop.save()
    return None

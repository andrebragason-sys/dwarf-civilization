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
  siege       invaders seen: the host on the field, the hold's real way in (hatch shut or open);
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
    if isinstance(h, (tuple, list)):
        return tuple(h)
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


# --- The land itself (owner, 2026-12-08: pictures must show the land the dwarves live on,
# not a stock mountain). <state>/land.json comes from land_observe.lua (read only, revealed
# tiles only; the live-page syncer refreshes it every half hour): the biome and climate, the
# surface (grass, soil, stone, trees, water, cliffs) and how much it rises and falls, the
# trees by kind, the stone the dwarves dig with the game's own colour for it, and whether
# caverns, magma or underground water have been found. With no land.json the old stock
# scenery is used.

DF_COLOURS = ['#1a1a1a', '#3a4a7a', '#4a6a3a', '#3a6a6a', '#7a3a32', '#6a3a6a', '#7a6a48', '#9a968c',
              '#6a6a66', '#5a6a9a', '#6a8a5a', '#6a9a9a', '#9a5a4a', '#8a5a8a', '#b0a060', '#c8c4b8']
CONIFERS = ('PINE', 'SPRUCE', 'LARCH', 'CEDAR', 'FIR', 'TAMARACK', 'JUNIPER', 'YEW', 'CYPRESS', 'HEMLOCK')
PALMS = ('PALM', 'COCONUT', 'DATE', 'BANANA')
FUNGUS_COLOURS = {'TOWER_CAP': '#a8acb4', 'FUNGIWOOD': '#b0a060', 'GOBLIN_CAP': '#a04a40', 'SPORE_TREE': '#7a5a8a',
                  'BLOOD_THORN': '#8a2a2a', 'TUNNEL_TUBE': '#8a6aa0', 'NETHER_CAP': '#5a6a8a', 'GLUMPRONG': '#6a6a8a',
                  'BLACK_CAP': '#3a3a3a'}


def read_land(directory):
    try:
        return json.loads((directory / 'land.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return None


def land_stone(land, default='#7a7a7a'):
    """The colour of the rock the dwarves dig, from the game's colour for the commonest stone."""
    stones = (land or {}).get('stone') or []
    if not stones:
        return default
    c = hexc(DF_COLOURS[int(stones[0].get('colour') or 8) % 16])
    grey = (122, 122, 118)
    return '#%02x%02x%02x' % tuple(int(a * 0.6 + b * 0.4) for a, b in zip(c, grey))  # Rock, not paint.


def land_look(land, season):
    """What the scene needs to know, in drawing terms."""
    land = land or {}
    surface = land.get('surface') or {}
    total = max(1, sum(v for v in surface.values() if isinstance(v, (int, float))))
    share = lambda *keys: sum(surface.get(k, 0) for k in keys) / total
    biome = str(land.get('biome') or '')
    region = land.get('region') or {}
    z = land.get('surface_z') or {}
    spread = (z.get('high') or 0) - (z.get('low') or 0)
    cold = (region.get('temperature') if region.get('temperature') is not None else 50) < 15 or \
        any(k in biome for k in ('TUNDRA', 'GLACIER', 'TAIGA'))
    look = {'biome': biome, 'season': season, 'weather': land.get('weather') or 'None',
            'relief': 'mountains' if 'MOUNTAIN' in biome or spread >= 12 else ('hills' if spread >= 4 else 'flat'),
            'trees': share('TREE'), 'shrubs': share('SHRUB'), 'water': share('WATER', 'BROOK', 'RIVER', 'POOL'),
            'stone_ground': share('STONE', 'MINERAL', 'LAVA_STONE') + sum(v for k, v in surface.items() if k.startswith('CLIFF')) / total,
            'snow': cold and season == 3 or 'GLACIER' in biome or share('FROZEN_LIQUID') > 0.2,
            'stone': land_stone(land), 'kinds': land.get('trees') or {}, 'fungus': land.get('fungus') or {},
            'caverns': bool((land.get('ever') or {}).get('caverns')), 'magma': bool((land.get('ever') or {}).get('magma'))}
    if 'DESERT' in biome:
        look['ground'] = ['#b8a070', '#a89060', '#c0a878', '#c8b488'][season % 4]
    elif 'TUNDRA' in biome or 'GLACIER' in biome:
        look['ground'] = ['#8a9a7a', '#7a8a6a', '#8a8a70', '#d8dce0'][season % 4]
    elif any(k in biome for k in ('SWAMP', 'MARSH')):
        look['ground'] = ['#4a6040', '#405a38', '#5a5a3a', '#6a6a5a'][season % 4]
    elif any(k in biome for k in ('SAVANNA', 'SHRUBLAND')) or (region.get('rainfall') or 50) < 30:
        look['ground'] = ['#7a8a4a', '#8a8a48', '#a08a50', '#8a8060'][season % 4]  # Dry grass, gold by autumn.
    else:
        look['ground'] = ['#4a8a4a', '#4a8045', '#7a7a42', '#7a7a6a'][season % 4]
    if look['snow']:
        look['ground'] = '#d8dce0'
    if look['weather'] == 'Rain':
        look['sky'] = ['#7a8490', '#86909a', '#929ca4']
    elif look['weather'] == 'Snow':
        look['sky'] = ['#a8aeb4', '#b6bcc2', '#c4c8cc']
    else:
        look['sky'] = [['#7aa8c8', '#8ab4d0', '#9cc0d8'], ['#6aa0c8', '#7cb0d4', '#90bede'],
                       ['#b8a488', '#c4b094', '#d0bca0'], ['#a8b4c0', '#b4c0cc', '#c4ccd6']][season % 4]
    return look


def tree_shape(c, x, base, kind, season, colour_seed):
    """One tree of the kind that grows here: conifer, palm or broadleaf, by season."""
    k = (kind or '').upper()
    trunk = '#5a4430'
    if any(w in k for w in PALMS):
        c.rect(x, base - 9, 1, 9, trunk)
        for dx, dy in ((-3, -9), (-2, -10), (2, -10), (3, -9), (-1, -11), (1, -11)):
            c.put(x + dx, base + dy + 1, '#4a7a3a')
        return
    if any(w in k for w in CONIFERS):
        green = '#2f5a3a' if season != 3 else '#3a5a4a'
        for row in range(9):
            half = row // 2
            c.rect(x - half, base - 10 + row, 2 * half + 1, 1, green, 6)
        c.rect(x, base - 1, 1, 1, trunk)
        return
    c.rect(x, base - 4, 1, 4, trunk)
    leaf = ['#4a7a3a', '#3f6e34', '#a07a3a' if colour_seed % 2 else '#9a5a32', None][season % 4]
    if leaf is None:  # Winter: bare branches.
        for dx, dy in ((-1, -5), (1, -5), (-2, -6), (2, -6), (0, -6)):
            c.put(x + dx, base + dy, trunk)
        return
    c.ellipse(x - 3, base - 10, x + 3, base - 4, leaf, 10)
    if season in (0, 1) and any(w in k for w in ('APPLE', 'PLUM', 'PEAR', 'CHERRY', 'ALMOND', 'PEACH', 'ORANGE', 'LEMON')):
        for dx, dy in ((-1, -7), (2, -8), (0, -6)):  # An orchard tree in blossom or fruit.
            c.put(x + dx, base + dy, '#e0c8d0' if season == 0 else '#b05a40')


def landscape(c, look, horizon=40, fort_side='right', clouds=None):
    """Sky, the lie of the land, its trees and water: the land the dwarves live on.
    Clouds only when the game's weather is rain or snow (owner, 2026-12-08: never draw
    something that doesn't exist)."""
    c.bands(look['sky'], [max(4, horizon - 26), max(8, horizon - 14)], wave=True)
    if clouds is None:
        clouds = look.get('weather') in ('Rain', 'Snow')
    for k in range(c.r.randint(1, 3) if clouds else 0):
        c.cloud(c.r.randint(0, 90), c.r.randint(3, max(4, horizon - 22)), c.r.randint(12, 26),
                '#e8e4dc' if look['weather'] == 'None' else '#b8bcc0')
    far = '#8a8aa0' if not look['snow'] else '#c8ccd4'
    if look['relief'] == 'mountains':
        peaks = [(c.r.randint(8, 30), horizon - c.r.randint(14, 20), 0.9), (c.r.randint(40, 70), horizon - c.r.randint(16, 24), 1.0)]
        c.mountain(peaks, far, horizon + 2)
    elif look['relief'] == 'hills':
        for k in range(3):
            cx = c.r.randint(0, 120)
            c.ellipse(cx - 30, horizon - 8, cx + 30, horizon + 10, shade(hexc(look['ground']), -18), 8)
    c.poly([(0, horizon), (120, horizon - 1), (120, 68), (0, 68)], look['ground'], 12)
    # A far line of trees on the horizon when trees are plenty.
    kinds = sorted((look.get('kinds') or {}).items(), key=lambda kv: -kv[1])
    names = [k for k, _ in kinds] or ['OAK']
    if look['trees'] > 0.15:
        for x in range(0, 120, 3):
            c.ellipse(x - 2, horizon - 4 + (x * 7) % 3, x + 3, horizon + 1, '#3f5a3a' if look['season'] != 2 else '#6a5a3a', 6)
    if look['water'] > 0.004:
        y = horizon + 8 + c.r.randint(0, 6)
        for x in range(120):
            yy = y + int(2 * math.sin(x / 7.0))
            c.put(x, yy, '#4a6a8a')
            c.put(x, yy + 1, '#5a7a9a' if not look['snow'] else '#b8c8d4')
    if look['stone_ground'] > 0.05:
        for k in range(int(look['stone_ground'] * 40) + 1):
            x, y = c.r.randint(0, 118), c.r.randint(horizon + 2, 66)
            c.rect(x, y, 2, 1, look['stone'], 6)
    # Trees in the foreground: as many as the land has, of the kinds it has.
    count = int(min(14, look['trees'] * 22 + (2 if look['trees'] > 0.02 else 0)))
    away = (70, 118) if fort_side == 'left' else (0, 50)
    for k in range(count):
        x = c.r.randint(*away) if k % 3 else c.r.randint(0, 118)
        base = c.r.randint(horizon + 4, 64)
        tree_shape(c, x, base, names[k % len(names)], look['season'], k)
    return horizon


def fort_entrance(c, look, horizon, x=84, marks=False):
    """How the hold meets the surface: a gate cut into the rock where the land rises, and a
    stone-framed stair down into the ground where it is flat."""
    stone = look['stone']
    if look['relief'] != 'mountains':  # Flat or rolling land: the hold goes down into the ground.
        c.poly([(x - 14, horizon + 10), (x + 14, horizon + 10), (x + 18, horizon + 22), (x - 18, horizon + 22)], stone, 10)
        c.rect(x - 8, horizon + 13, 16, 7, '#1e1c1a')
        for k in range(4):
            c.rect(x - 7 + k, horizon + 13 + k * 2, 14 - 2 * k, 1, shade(hexc(stone), -20 - 6 * k))
        return (x - 4, horizon + 12)
    c.poly([(x - 30, 68), (x - 20, horizon - 10), (x - 6, horizon - 24), (x + 8, horizon - 18), (x + 20, horizon - 26),
            (x + 36, horizon - 20), (x + 36, 68)], stone, 12, light=lambda xx, yy: 10 if (xx + yy) < x + horizon else -10)
    c.rect(x + 2, horizon - 12, 9, 9, '#2c2c2c')
    c.rect(x, horizon - 11, 1, 8, '#b8b8b8')
    c.rect(x + 12, horizon - 11, 1, 8, '#b8b8b8')
    return (x + 4, horizon - 3)


def cavern(c, look):
    """A cavern the dwarves have opened, with the fungus that actually grows there."""
    stone = look['stone']
    c.bands(['#0c0e10', '#121418', '#181a1e'], [22, 40])
    c.poly([(0, 0), (30, 0), (18, 8), (10, 24), (6, 46), (0, 68)], shade(hexc(stone), -50), 8)
    c.poly([(120, 0), (88, 0), (102, 8), (110, 22), (114, 46), (120, 68)], shade(hexc(stone), -50), 8)
    kinds = sorted((look.get('fungus') or {}).items(), key=lambda kv: -kv[1]) or [('TOWER_CAP', 1)]
    for i, x in enumerate((14, 26, 90, 104, 36)):
        name = kinds[i % len(kinds)][0]
        h = 16 + (i * 7) % 12
        c.rect(x, 50 - h, 1, h, '#3a3a40')
        c.ellipse(x - 5, 50 - h - 2, x + 5, 50 - h + 2, FUNGUS_COLOURS.get(name, '#7a7a8a'), 12)
    c.poly([(0, 50), (40, 47), (80, 48), (120, 46), (120, 68), (0, 68)], shade(hexc(stone), -30), 10)
    c.poly([(0, 56), (50, 53), (120, 55), (120, 68), (0, 68)], shade(hexc(stone), -18), 10)
    if look.get('magma'):
        c.ellipse(80, 60, 110, 66, '#e0601a', 6, special=True)
        c.glow(95, 62, 12, 26)


def tunnel(c, look):
    """No cavern found yet: a dark passage cut through the fort's own rock."""
    stone = look['stone']
    c.bands([shade(hexc(stone), -70), shade(hexc(stone), -60), shade(hexc(stone), -50)], [20, 44])
    c.poly([(0, 0), (120, 0), (120, 12), (0, 16)], shade(hexc(stone), -40), 10)
    c.poly([(0, 50), (120, 46), (120, 68), (0, 68)], shade(hexc(stone), -24), 10)
    c.glow(60, 30, 18, 14)


def interior(c, look, top=18, floor=40):
    """Walls and floor of smoothed rock: the stone the dwarves dug here."""
    stone = look['stone']
    c.bands([shade(hexc(stone), -64), shade(hexc(stone), -56), shade(hexc(stone), -48)], [top, floor - 4])
    c.poly([(0, floor + 4), (120, floor), (120, 68), (0, 68)], shade(hexc(stone), -20), 8)
    for x in range(0, 120, 12):  # The joins of smoothed, engraved stone.
        c.rect(x, top, 1, floor - top, shade(hexc(stone), -74))


# --- Scenes. Each takes the facts and returns a Canvas.
def scene_beast(facts):
    c = Canvas(facts.get('seed', 1))
    cavern_ = facts.get('where') == 'cavern'
    look = land_look(facts.get('land'), facts.get('season', 0)) if facts.get('land') else None
    if look and cavern_:
        (cavern if look['caverns'] else tunnel)(c, look)
    elif look:
        landscape(c, look, horizon=44, fort_side='left')
    elif cavern_:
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
    if facts.get('land'):
        look = land_look(facts['land'], facts.get('season', 0))
        horizon = landscape(c, look, horizon=36, fort_side='right')
        # No stock walls: the hold's real way in (fort_entrance: a stair down into flat ground, a gate in
        # the rock only where there are mountains), its hatch shut or open as the defence left it, and
        # the soldiers gathered at the head of the stair when it is open (owner, 2026-12-08: "do we have a wall?").
        gx, gy = fort_entrance(c, look, horizon, x=92)
        if facts.get('gate') == 'locked' and look['relief'] != 'mountains':
            c.rect(gx - 4, gy + 1, 16, 7, shade(hexc(look['stone']), -10), 6)  # The hatch, shut over the stair.
            c.rect(gx + 3, gy + 4, 2, 1, '#9a9aa0')
        else:
            for i in range(min(8, max(1, facts.get('soldiers') or 6))):
                c.dwarf(gx - 14 + (i % 4) * 4, gy - 2 + (i // 4) * 4, axe=True, flip=True)
        for i in range(min(24, max(3, facts.get('enemies') or 10))):
            x, y = 4 + i * 3 + (i % 3), horizon + 14 + (i % 5) * 2
            c.dwarf(x, y, c='#1e2a22')
            for yy in range(y - 6, y - 2):
                c.put(x + 2, yy, '#1e2a22')
        return c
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
    if facts.get('land'):
        interior(c, land_look(facts['land'], facts.get('season', 0)), top=0, floor=40)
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
    if facts.get('land'):
        interior(c, land_look(facts['land'], facts.get('season', 0)), top=0, floor=34)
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
    if facts.get('land'):
        interior(c, land_look(facts['land'], facts.get('season', 0)), top=0, floor=44)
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
    if facts.get('land'):
        look = land_look(facts['land'], season)
        side = 'left' if c.r.random() < 0.5 else 'right'
        horizon = landscape(c, look, horizon=c.r.randint(34, 44), fort_side=side)
        gate = fort_entrance(c, look, horizon, x=84 if side == 'right' else 30)
        for k in range(3):
            c.dwarf(gate[0] - 10 - k * 5, gate[1] + 6 + k * 2)
        return c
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
    land = read_land(directory)
    if land and 'land' not in facts:  # The land the dwarves live on (land.json), for every scene.
        facts = dict(facts, land=land, season=facts.get('season', (tick or 0) // 100800 if tick is not None else 0))
    name = '%s-%s-%s.png' % (year if year is not None else 'x', tick if tick is not None else 'x', kind)
    image_prompt = None
    if facts.get('scene'):  # Drawn only from what is really there (fortress_scene), with its image prompt.
        import fortress_scene
        import fortress_beastlook
        extra = {k: facts.get(k) for k in ('seed', 'gate', 'enemies_in_sight')}
        extra['looks'] = fortress_beastlook.known(directory)  # Each beast as the game describes it, none alike.
        image_prompt = fortress_scene.prompt(kind, facts['scene'], land, caption, extra)
        fortress_scene.draw(kind, facts['scene'], land, extra).png(folder / name)
    else:
        SCENES[kind](facts).png(folder / name)
    line = {'file': 'pictures/' + name, 'year': year, 'tick': tick, 'kind': kind, 'caption': caption,
            'people': people or [], 'event': event}
    if image_prompt:
        line['prompt'] = image_prompt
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
                            # Only what was seen: the beast and where (owner, 2026-12-08: never draw what isn't there).
                            '%s, seen %s.' % (t.get('name', 'A great beast').split(',')[0],
                                              'in the caverns below the hold' if where == 'cavern' else 'at the gate'),
                            [t.get('name')]))
    invaders = [t for t in threats if t.get('kind') == 'invader']
    if len(invaders) >= 5:
        key = 'siege:%s:%s' % (year, tick // 33600)
        if key not in done and not any(k.startswith('siege:%s:' % year) and int(k.split(':')[2]) >= tick // 33600 - 1
                                       for k in done if k.startswith('siege:')):
            enemies = last.get('threat_count') or len(invaders)
            shut = last.get('gate') == 'locked'
            # Say only what the defence saw: the hatch over the stair shut or open, where the soldiers were.
            caption = 'The host at the gate: %d enemies in sight; %s' % (enemies, (
                'the hatch over the stair is shut, and the soldiers wait below.' if shut else
                'the soldiers of the hold gather at the head of the stair.'))
            out.append((key, 'siege', {'enemies': enemies, 'enemies_in_sight': enemies, 'soldiers': soldiers,
                                       'gate': last.get('gate'), 'seed': len(done) + 2}, caption, []))
    for pid, person in ((skills.get('follow') or {}).get('people') or {}).items():
        key = 'followed:%s' % pid
        if key not in done:
            reasons = '; '.join(person.get('reasons') or [])
            out.append((key, 'followed', {'child': person.get('child'), 'blood': 'kill' in reasons,
                                          'were': 'were-beast' in reasons, 'seed': int(pid) % 97},
                        '%s: %s.' % ((person.get('name') or '').split(',')[0], reasons),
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


def scene_place(kind, key, facts, skills):
    """Where the picture looks: the real place of its moment."""
    rooms = (skills.get('rooms') or {})
    gate = rooms.get('gate') or {}
    if kind == 'followed':
        return {'unit': int(key.split(':', 1)[1]), 'radius': 8}
    if kind == 'beast':
        return {'name': str(facts.get('beast') or '').split(',')[0].strip(), 'radius': 14}
    if kind in ('burial', 'library'):
        room = (rooms.get('rooms') or {}).get('burial_hall' if kind == 'burial' else 'library') or {}
        if room.get('zone') is not None:
            return {'zone': room['zone'], 'radius': 9}
    if gate.get('x') is not None:
        return {'x': gate['x'], 'y': gate['y'], 'z': gate['z'], 'radius': 18 if kind == 'siege' else 22}
    raise ValueError('no place to look at for ' + kind)


def observe_scene(steward, snapshot, where, cast=None):
    """Read-only: scene_observe.lua at that place."""
    from fortress_autonomy import lua_string
    from fortress_ai import ROOT
    payload = dict(where, save=snapshot['save'], site=snapshot['site'])
    source = (ROOT / 'lua' / 'scene_observe.lua').read_text(encoding='utf-8')
    output = steward._run('lua', 'local p=require("json").decode(' + lua_string(json.dumps(payload)) + ');\n' + source)
    if 'SCENE_RESULT:' not in output:
        raise RuntimeError((output or 'no scene')[-200:])
    scene = json.JSONDecoder().raw_decode(output.split('SCENE_RESULT:', 1)[1].lstrip())[0]
    for k in ('buildings', 'workshops', 'floor', 'walls', 'liquids', 'plants', 'others', 'colours'):
        if scene.get(k) == []:
            scene[k] = {}
    if scene.get('status') != 'observed':
        raise RuntimeError('scene not observed')
    from fortress_scene import cast_names  # The stories' names for everyone: never a second name.
    return cast_names(scene, cast)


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
    tries = memory.setdefault('tries', {})
    for key, kind, facts, caption, people in found[:2]:  # At most two a cycle: drawing takes a moment.
        # Look at the real place first (owner, 2026-12-08: never draw something that doesn't exist).
        where = scene_place(kind, key, facts, skills)
        try:
            facts = dict(facts, scene=observe_scene(controller.steward, snapshot, where,
                                                         cast=(getattr(controller, 'saga', None) and controller.saga.data.get('cast'))))
        except Exception as exc:
            tries[key] = tries.get(key, 0) + 1
            if tries[key] < 30:  # Not in sight now (a beast in the dark): try again later, never invent it.
                continue
            memory.setdefault('done', []).append(key)  # Never seen again: no picture rather than a made-up one.
            controller.loop.event('picture_skipped', key=key, reason=str(exc)[:200])
            continue
        try:
            line = make(controller.loop.directory, kind, facts, caption, event=key, people=people,
                        year=snapshot.get('year'), tick=snapshot.get('tick'))
        except Exception as exc:
            controller.loop.event('picture_failed', picture_kind=kind, error=str(exc))  # 0.100.287: kind= clashed with event()'s own argument
            continue
        memory.setdefault('done', []).append(key)
        controller.loop.event('picture', **{('picture_kind' if k == 'kind' else k): v for k, v in line.items()})
        made.append(line)
    if made:
        controller.loop.save()
    return None

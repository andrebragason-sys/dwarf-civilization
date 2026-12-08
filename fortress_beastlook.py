"""How each great beast looks, from the game's own description of it (owner, 2026-12-08 20:16:
"Make sure that no forgotten beast looks alike, use the descriptions of them DF has available
to create the prompts for how they look").

Dwarf Fortress makes every forgotten beast (and titan) at world creation and describes it when it
comes: "A great scaly assassin bug. It has a knobby shell and it squirms and fidgets. Its dark green
scales are blocky and set far apart. Beware its deadly blood!" That text reaches us in the arrival
announcement (beasts.json `announced`) and, since 2026-12-08, as the creature's own description
(beasts.json `description`, from beasts_observe.lua).

`look(description)` reads the text into a body plan (blob, quadruped, insect, spider, mantis, serpent,
bird, biped, crab, octopus, slug, fish), its size, what it is made of or coloured, its parts (wings,
tail, trunk, shell, horns, eyes, heads...) and its danger (webs, dust, sting, blood, fire, gas).
`words(look)` is the image prompt for it; `draw(canvas, look)` draws it. Nothing is drawn that the
description does not say, except legs, head and body, which every plan has. Each beast keeps one
look in every picture (seeded by its name), and `unique(looks)` makes sure no two beasts are drawn
alike: if two descriptions read the same, the later one takes a pattern of its own.
"""
import json
import math
import random
import re
import zlib

from fortress_pictures import hexc, shade

PLANS = [  # First match wins: the more particular names come first.
    ('mantis', ('mantis',)),
    ('spider', ('spider', 'tick', 'scorpion', 'mite', 'harvestman')),
    ('crab', ('crab', 'lobster', 'crayfish', 'shrimp', 'crustacean')),
    ('octopus', ('octopus', 'squid', 'jellyfish', 'cuttlefish')),
    ('slug', ('slug', 'snail')),
    ('insect', ('bug', 'beetle', 'ant', 'moth', 'wasp', 'bee', 'fly', 'cockroach', 'roach', 'louse', 'locust',
                'grasshopper', 'cricket', 'firefly', 'dragonfly', 'flea', 'termite', 'butterfly', 'insect', 'weevil')),
    ('serpent', ('serpent', 'snake', 'worm', 'eel', 'leech', 'centipede', 'millipede', 'wyrm')),
    ('bird', ('bird', 'eagle', 'hawk', 'crow', 'raven', 'owl', 'bat', 'vulture', 'parrot', 'peacock', 'emu', 'ostrich')),
    ('fish', ('fish', 'shark', 'ray', 'carp', 'pike')),
    ('biped', ('biped', 'humanoid', 'human', 'ape', 'monkey', 'ogre', 'giant', 'creature resembling')),
    ('blob', ('blob', 'ooze', 'mass', 'heap', 'pile')),
    ('quadruped', ('quadruped', 'lizard', 'dog', 'wolf', 'cat', 'rodent', 'rat', 'bear', 'horse', 'deer', 'elephant',
                   'cow', 'ox', 'pig', 'hog', 'toad', 'frog', 'salamander', 'tortoise', 'turtle', 'beast')),
]
SIZES = {'large': 0.72, 'big': 0.72, 'great': 0.84, 'huge': 0.88, 'gigantic': 0.96, 'enormous': 1.0,
         'towering': 1.0, 'immense': 1.0, 'colossal': 1.0, 'massive': 0.96}
MATERIALS = {  # "composed of X": the colour of X, and whether it glows (kept bright, not toned down).
    'snow': ('#e8ecf0', False), 'ice': ('#c8e0ec', False), 'vomit': ('#a8a046', False), 'clear glass': ('#bfe4e4', False),
    'green glass': ('#6aa07a', False), 'crystal glass': ('#d8eef4', False), 'glass': ('#bfe4e4', False),
    'salt': ('#e0dcd2', False), 'fire': ('#f07020', True), 'flame': ('#f07020', True), 'lava': ('#e85a18', True),
    'magma': ('#e85a18', True), 'steel': ('#9aa0a8', False), 'iron': ('#7a7470', False), 'copper': ('#b06a3a', False),
    'silver': ('#c4c8cc', False), 'gold': ('#d0a838', False), 'bronze': ('#a07040', False), 'tin': ('#b4b4ac', False),
    'lead': ('#6a6e78', False), 'stone': ('#8a8478', False), 'rock': ('#8a8478', False), 'mud': ('#6a5030', False),
    'sand': ('#c8b080', False), 'ash': ('#77736e', False), 'smoke': ('#5e5e62', False), 'slime': ('#6a9a3a', False),
    'sludge': ('#5a6a2a', False), 'blood': ('#8a1414', True), 'bone': ('#d8d0b8', False), 'wax': ('#e4d490', False),
    'crystal': ('#d0e0f0', False), 'quartz': ('#e0e4e8', False), 'obsidian': ('#26242c', False), 'water': ('#4a7aa8', False),
    'ichor': ('#b8a020', False), 'pus': ('#c8c070', False), 'filth': ('#6a5a30', False), 'tar': ('#1c1a18', False),
    'amber': ('#c88a28', False), 'flesh': ('#b07a6a', False), 'dirt': ('#6e5638', False), 'clay': ('#9a6040', False),
    'coal': ('#202020', False), 'gem': ('#5ab0a0', False), 'jade': ('#5a9a6a', False), 'nether-cap': ('#5a6a8a', False)}
COLOURS = {
    'black': '#202020', 'white': '#e8e8e4', 'gray': '#8a8a8a', 'grey': '#8a8a8a', 'silver': '#c0c4c8', 'red': '#a03028',
    'crimson': '#9a1c30', 'scarlet': '#b02818', 'vermilion': '#c03a20', 'maroon': '#6a1c1c', 'pink': '#d8909a',
    'rose': '#c87080', 'orange': '#d07028', 'amber': '#c88a28', 'gold': '#c8a030', 'yellow': '#d0c040',
    'flax': '#d8c888', 'cream': '#e8dcb8', 'ivory': '#e8e0c8', 'beige': '#d0c0a0', 'tan': '#b8946a', 'brown': '#7a5030',
    'chestnut': '#8a4a2a', 'auburn': '#8a3a20', 'cinnamon': '#9a5a2a', 'umber': '#6a4a2a', 'sepia': '#6a5038',
    'ochre': '#b08030', 'rust': '#9a4a28', 'copper': '#b06a3a', 'bronze': '#a07040', 'olive': '#6a7030',
    'green': '#3a8a3a', 'emerald': '#2a8a5a', 'jade': '#5a9a6a', 'lime': '#8ac040', 'chartreuse': '#a0c030',
    'teal': '#2a7a7a', 'turquoise': '#3aa0a0', 'aqua': '#50b8c0', 'cyan': '#50b8c8', 'blue': '#3a5aa8',
    'cerulean': '#3a7ab8', 'azure': '#4a8ad0', 'navy': '#20305a', 'cobalt': '#2a4a9a', 'indigo': '#3a2a7a',
    'violet': '#7a4aa8', 'purple': '#6a3a8a', 'lavender': '#a890c8', 'mauve': '#9a7a9a', 'plum': '#6a3a5a',
    'lilac': '#b8a0c8', 'magenta': '#a83a8a', 'fuchsia': '#b84a9a', 'peach': '#e0a888', 'charcoal': '#363636',
    'slate': '#5a6670', 'ash': '#8a8682', 'taupe': '#8a7a6a', 'sienna': '#9a5030', 'mahogany': '#5a2a1a',
    'burgundy': '#6a1a2a', 'carmine': '#9a1a2a', 'russet': '#80462a', 'pumpkin': '#d0702a', 'saffron': '#d8a830',
    'buff': '#d0b080', 'wheat': '#d8c898', 'midnight': '#1e2440', 'dark': '#303030', 'pale': '#d0d0c8'}
COVERS = ('scales', 'feathers', 'fur', 'hair', 'skin', 'chitin', 'shell', 'plates', 'spines', 'bristles', 'wool')
NUMBERS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10}
PATTERNS = ('spots', 'stripes', 'bands', 'speckles', 'rings', 'patches')


def colour_word(text):
    """'dark green' -> a colour; light/pale/dark/deep shift it."""
    words = text.lower().replace('-', ' ').split()
    base = None
    for w in reversed(words):
        if w in COLOURS and w not in ('dark', 'pale'):
            base = hexc(COLOURS[w])
            break
    if base is None:
        return None
    if 'dark' in words or 'deep' in words:
        base = shade(base, -40)
    if 'light' in words or 'pale' in words:
        base = shade(base, 40)
    return base


def description_of(beast):
    """The game's words for how a beast looks: its own description, or the arrival announcement."""
    text = (beast or {}).get('description') or ''
    if not text:
        text = (beast or {}).get('announced') or ''
        text = re.sub(r'^.*? has come!\s*', '', text)
    return text.strip()


def look(description, name='', race=''):
    """The description read into a body: everything here comes from the words, or is a plain default."""
    d = ' ' + (description or '').lower() + ' '
    first = d.split('.')[0]
    out = {'name': name, 'description': (description or '').strip(), 'plan': 'quadruped', 'noun': '',
           'size': 0.86, 'colour': None, 'glow': False, 'material': None, 'cover': None, 'cover_note': '',
           'parts': [], 'eyes': None, 'heads': 1, 'thin': False, 'fat': False, 'beware': [], 'pattern': None,
           'seed': zlib.crc32((name or description or race or 'beast').encode('utf-8'))}
    for word, s in SIZES.items():
        if re.search(r'\b%s\b' % word, first):
            out['size'] = s
            break
    for plan, nouns in PLANS:
        hit = next((n for n in nouns if re.search(r'\b%ss?\b' % re.escape(n), first)), None)
        if hit:
            out['plan'], out['noun'] = plan, hit
            break
    else:
        if race and 'titan' in race.lower():
            out['plan'] = 'biped'
    m = re.search(r'composed of ([a-z\- ]+?)[.,]', d)
    if m:
        stuff = m.group(1).strip()
        key = next((k for k in sorted(MATERIALS, key=len, reverse=True) if k in stuff), None)
        out['material'] = stuff
        if key:
            out['colour'], out['glow'] = hexc(MATERIALS[key][0]), MATERIALS[key][1]
        if 'glass' in stuff or 'crystal' in stuff or 'ice' in stuff:
            out['parts'].append('clear')
    for cover in COVERS:
        m = re.search(r'its ([a-z\- ]+?) %s (?:are|is) ([^.!]+)' % cover, d)
        if m:
            out['cover'] = cover
            out['cover_note'] = m.group(2).strip()
            c = colour_word(m.group(1))
            if c and out['colour'] is None:
                out['colour'] = c
            break
    if out['cover'] is None:
        for adj, cover in (('scaly', 'scales'), ('feathered', 'feathers'), ('furry', 'fur'), ('hairy', 'hair'),
                           ('woolly', 'wool'), ('spiny', 'spines'), ('bristly', 'bristles')):
            if re.search(r'\b%s\b' % adj, first):
                out['cover'] = cover
                break
    if out['colour'] is None:
        m = re.search(r'\b(?:an?|the) ([a-z\- ]+?) (?:%s)\b' % '|'.join(n for _, ns in PLANS for n in ns), first)
        out['colour'] = (colour_word(m.group(1)) if m else None) or hexc('#6a5a6a')
    for part, keys in (('wings', ('wings', 'winged')), ('tail', ('tail',)), ('trunk', ('trunk',)),
                       ('horns', ('horn',)), ('tusks', ('tusk',)), ('antennae', ('antenna',)),
                       ('shell', ('shell',)), ('spikes', ('spike', 'spiny', 'spines')), ('pincers', ('pincer', 'claw')),
                       ('mandibles', ('mandible',)), ('tentacles', ('tentacle',)), ('beak', ('beak',)),
                       ('fangs', ('fang',)), ('mane', ('mane',))):
        if any(k in d for k in keys) and part not in out['parts']:
            out['parts'].append(part)
    m = re.search(r'it has an? ([a-z\- ]+?) tail', d) or re.search(r'it has a ([a-z\- ]+?) tail', d)
    if 'tail' in out['parts']:
        out['tail'] = 'curling' if 'curl' in d else ('long' if 'long' in (m.group(1) if m else '') else
                                                     ('short' if 'short' in (m.group(1) if m else '') else 'plain'))
    m = re.search(r'it has an? ([a-z\- ]+?) shell', d)
    if 'shell' in out['parts']:
        out['shell'] = (m.group(1) if m else '').strip()
    if 'eyeless' in d:
        out['eyes'] = 0
    else:
        m = re.search(r'\b(one|two|three|four|five|six|seven|eight|nine|ten)[- ]eyed\b', d)
        if m:
            out['eyes'] = NUMBERS[m.group(1)]
        elif 'many-eyed' in d or 'many eyes' in d:
            out['eyes'] = 9
        elif 'cyclop' in d or 'one eye' in d:
            out['eyes'] = 1
    m = re.search(r'\b(two|three|four|five|six|seven)[- ]head', d)
    if m:
        out['heads'] = NUMBERS[m.group(1)]
    out['thin'] = any(k in d for k in ('emaciated', 'gaunt', 'thin ', 'skeletal'))
    out['fat'] = any(k in d for k in ('bloated', 'fat ', 'corpulent', 'swollen'))
    m = re.search(r'beware its ([^!.]+)', d)
    if m:
        what = m.group(1)
        for kind, keys in (('webs', ('web',)), ('dust', ('dust',)), ('sting', ('sting',)), ('blood', ('blood',)),
                           ('fire', ('fire', 'flame')), ('gas', ('gas', 'vapor', 'vapour', 'breath', 'miasma')),
                           ('spit', ('spit', 'spittle')), ('bite', ('bite',)), ('secretion', ('secretion', 'sweat'))):
            if any(k in what for k in keys):
                out['beware'].append(kind)
        out['beware_words'] = what.strip()
    if 'sting' in out['beware'] and 'tail' not in out['parts'] and out['plan'] not in ('insect',):
        out['parts'].append('stinger')
    return out


def signature(lk):
    c = tuple(v // 24 for v in lk['colour'])
    return (lk['plan'], c, tuple(sorted(lk['parts'])), lk['heads'], lk['eyes'], lk['pattern'])


def unique(looks):
    """No two beasts drawn alike: a repeated look takes a pattern (and a shifted hue) of its own."""
    seen = set()
    for lk in looks:
        tries = 0
        while signature(lk) in seen and tries < 12:
            r = random.Random(lk['seed'] + tries)
            lk['pattern'] = PATTERNS[(lk['seed'] + tries) % len(PATTERNS)]
            if tries >= len(PATTERNS) - 1:
                lk['colour'] = shade(lk['colour'], r.choice((-30, -20, 20, 30)))
            tries += 1
        seen.add(signature(lk))
    return looks


def known(directory):
    """Every great beast the fort has heard of, with its look: {name: look}."""
    try:
        data = json.loads((directory / 'beasts.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return {}
    rows = sorted(((data.get('known') or {}).items()), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0)
    looks = []
    for _, b in rows:
        text = description_of(b)
        if not text or b.get('kind') not in ('forgotten beast', 'titan', 'demon', 'great beast', 'megabeast'):
            continue
        lk = look(text, b.get('name') or '', b.get('race') or '')
        lk['kind'] = b.get('kind')
        looks.append(lk)
    return {lk['name']: lk for lk in unique(looks)}


def find(looks, name):
    """The look for a name as it appears in a picture ("Oshgeth", 'Mukcausa Oshgeth "Knotcats..."')."""
    name = str(name or '').split(',')[0]
    plain = name.split(' "')[0].strip()
    if plain in looks:
        return looks[plain]
    for key, lk in looks.items():
        if key and (key in plain or plain in key or key.split(' ')[-1] == plain.split(' ')[-1]):
            return lk
    return None


def words(lk):
    """The image prompt for the beast: its own description, as the game gives it."""
    text = re.sub(r'\s+', ' ', lk['description']).strip()
    text = re.sub(r'\s*Beware its [^!.]+[!.]', '', text)  # The danger is drawn, but told separately.
    extra = ''
    if lk.get('beware_words'):
        extra = ' Its danger: %s.' % lk['beware_words']
    if lk.get('pattern'):
        extra += ' (Drawn with %s, to tell it from a beast described alike.)' % lk['pattern']
    return text + extra


# --- Drawing ---------------------------------------------------------------------------------

def _line(c, x0, y0, x1, y1, col, special=False, width=1):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(n):
        t = i / max(1, n - 1)
        x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
        for w in range(width):
            c.put(x + w, y, col, special)


def draw(c, lk, cx=86, ground=54, scale=1.3):
    """The beast, facing left (towards the dwarves), standing on `ground`."""
    r = random.Random(lk['seed'])
    s = lk['size'] * scale
    col = lk['colour']
    special = lk['glow']
    dark = shade(col, -48)
    light = shade(col, 28)
    jit = 6 if 'clear' in lk['parts'] else 12
    sx = 0.82 if lk['thin'] else (1.18 if lk['fat'] else 1.0)
    sy = 0.8 if lk['thin'] else (1.1 if lk['fat'] else 1.0)
    lightf = lambda x, y: 12 if y < ground - 14 * s else -6
    plan = lk['plan']
    head = None  # (x, y, radius) of the head, for eyes and parts.
    back = None  # (x, y) of the hind end, for the tail.
    top = None  # (x0, x1, y) of the back, for wings, spikes, shell.
    if plan == 'quadruped':
        rx, ry, leg = 15 * s * sx, 7 * s * sy, int(7 * s)
        y = ground - leg - ry
        for lx in (cx - rx * 0.7, cx - rx * 0.35, cx + rx * 0.4, cx + rx * 0.75):
            c.rect(int(lx), int(y + ry * 0.4), max(2, int(3 * s * sx)), leg + int(ry * 0.6), dark, 8, special=special)
        c.ellipse(cx - rx, y - ry, cx + rx, y + ry, col, jit, lightf, special)
        hr = 5.5 * s
        head = (cx - rx - hr * 0.5, y - ry * 0.6, hr)
        back, top = (cx + rx, y - ry * 0.2), (cx - rx * 0.7, cx + rx * 0.7, y - ry)
    elif plan == 'biped':
        h = 30 * s * sy
        w = 9 * s * sx
        y0 = ground - h
        c.rect(int(cx - w * 0.45), int(ground - h * 0.38), max(2, int(3 * s)), int(h * 0.38), dark, 8, special=special)
        c.rect(int(cx + w * 0.15), int(ground - h * 0.38), max(2, int(3 * s)), int(h * 0.38), dark, 8, special=special)
        c.ellipse(cx - w, y0 + h * 0.18, cx + w, ground - h * 0.3, col, jit, lightf, special)
        _line(c, cx - w, y0 + h * 0.3, cx - w * 1.7, y0 + h * 0.62, dark, special, max(2, int(2 * s)))
        _line(c, cx + w, y0 + h * 0.3, cx + w * 1.5, y0 + h * 0.62, dark, special, max(2, int(2 * s)))
        hr = 5 * s
        head = (cx - 1, y0 + hr * 0.6, hr)
        back, top = (cx + w * 0.8, ground - h * 0.35), (cx - w * 0.6, cx + w * 0.6, y0 + h * 0.2)
    elif plan == 'blob':
        rx, ry = 18 * s * sx, 11 * s * sy
        y = ground - ry
        pts = [(cx - rx, ground)]
        for k in range(28):
            a = math.pi - math.pi * k / 27
            wob = 1 + 0.12 * math.sin(a * (4 + lk['seed'] % 4) + lk['seed'] % 7)
            pts.append((cx + rx * math.cos(a) * wob, ground - ry * 2 * math.sin(a) * wob))
        pts.append((cx + rx, ground))
        c.poly(pts, col, jit, lightf, special)
        head = (cx - rx * 0.55, y - ry * 0.35, 4 * s)
        back, top = (cx + rx, ground - ry * 0.4), (cx - rx * 0.6, cx + rx * 0.6, y - ry)
    elif plan in ('insect', 'mantis'):
        L = 34 * s * sx
        leg = 7 * s
        y = ground - leg - 3 * s
        ab = (cx + L * 0.05, y - 6 * s * sy, cx + L * 0.5, y + 5 * s * sy)
        th = (cx - L * 0.2, y - (14 if plan == 'mantis' else 5) * s * sy, cx + L * 0.08, y + 3 * s * sy)
        for k in range(3):  # Six legs, three a side seen as one row.
            fx = cx - L * 0.12 + k * L * 0.12
            _line(c, fx, y, fx - 5 * s + k * 4 * s, y - 4 * s, dark, special)
            _line(c, fx - 5 * s + k * 4 * s, y - 4 * s, fx - 7 * s + k * 5 * s, ground, dark, special)
        c.ellipse(*ab, col, jit, lightf, special)
        c.ellipse(*th, col, jit, lightf, special)
        hr = 4 * s
        head = (th[0] - hr * 0.6, th[1] + hr * 0.3, hr)
        if plan == 'mantis':  # The folded hunting arms of a mantis.
            hx, hy = th[0] + 2, th[1] + 6 * s
            _line(c, hx, hy, hx - 8 * s, hy + 6 * s, dark, special, 2)
            _line(c, hx - 8 * s, hy + 6 * s, hx - 4 * s, hy - 2 * s, dark, special, 2)
        back, top = (ab[2], (ab[1] + ab[3]) / 2), (ab[0], ab[2], ab[1])
    elif plan == 'spider':
        rx = 11 * s * sx
        y = ground - 11 * s
        for k in range(4):  # Eight legs, four a side, bent at the knee.
            for side in (-1, 1):
                kx = cx + side * (rx * 0.4 + k * 3 * s)
                knee = (kx + side * 6 * s, y - 10 * s + k * 2)
                _line(c, cx + side * k * 2, y, knee[0], knee[1], dark, special)
                _line(c, knee[0], knee[1], knee[0] + side * 4 * s, ground, dark, special)
        c.ellipse(cx - rx * 0.2, y - 8 * s * sy, cx + rx * 1.2, y + 6 * s * sy, col, jit, lightf, special)
        c.ellipse(cx - rx * 0.9, y - 5 * s, cx - rx * 0.1, y + 4 * s, col, jit, lightf, special)
        head = (cx - rx * 0.6, y - 1, 4 * s)
        back, top = (cx + rx * 1.2, y), (cx, cx + rx, y - 8 * s)
    elif plan == 'serpent':
        n = 22
        pts = []
        for k in range(n):
            t = k / (n - 1)
            x = cx + 20 * s - t * 40 * s
            yy = ground - 3 * s - math.sin(t * math.pi * 1.6 + 0.4) * 4 * s - (t ** 3) * 14 * s
            pts.append((x, yy))
        for k, (x, yy) in enumerate(pts):
            rr = (3.2 - 1.2 * (k / n)) * s * sy
            c.ellipse(x - rr, yy - rr, x + rr, yy + rr, col, jit, lightf, special)
        hr = 4.5 * s
        head = (pts[-1][0] - 1, pts[-1][1] - 1, hr)
        c.ellipse(head[0] - hr, head[1] - hr * 0.8, head[0] + hr, head[1] + hr * 0.8, col, jit, lightf, special)
        back, top = pts[0], (pts[4][0], pts[12][0], pts[8][1] - 3 * s)
    elif plan == 'bird':
        rx, ry, leg = 9 * s * sx, 8 * s * sy, int(8 * s)
        y = ground - leg - ry
        _line(c, cx - 2, y + ry, cx - 3, ground, dark, special)
        _line(c, cx + 3, y + ry, cx + 4, ground, dark, special)
        c.ellipse(cx - rx, y - ry, cx + rx, y + ry, col, jit, lightf, special)
        hr = 4 * s
        head = (cx - rx * 0.8, y - ry - hr * 0.6, hr)
        if 'wings' not in lk['parts'] and lk['noun'] != 'emu' and lk['noun'] != 'ostrich':
            lk = dict(lk, parts=lk['parts'] + ['wings'])
        if 'beak' not in lk['parts'] and lk['noun'] != 'bat':
            lk = dict(lk, parts=lk['parts'] + ['beak'])
        back, top = (cx + rx, y), (cx - rx * 0.5, cx + rx * 0.5, y - ry)
    elif plan == 'crab':
        rx, ry = 14 * s * sx, 6 * s * sy
        y = ground - 7 * s - ry
        for k in range(3):
            for side in (-1, 1):
                bx = cx + side * (rx * 0.3 + k * 3 * s)
                _line(c, bx, y + ry * 0.5, bx + side * 6 * s, y + 1, dark, special)
                _line(c, bx + side * 6 * s, y + 1, bx + side * 8 * s, ground, dark, special)
        c.ellipse(cx - rx, y - ry, cx + rx, y + ry, col, jit, lightf, special)
        for side in (-1, 1):  # The two great claws in front.
            px_ = cx - rx * 0.9 + (side + 1) * 3 * s
            c.ellipse(px_ - 6 * s, y - ry - 6 * s, px_, y - ry, col, jit, lightf, special)
        head = (cx - rx * 0.4, y - ry * 0.6, 3 * s)
        back, top = (cx + rx, y), (cx - rx * 0.6, cx + rx * 0.6, y - ry)
    elif plan == 'octopus':
        rx, ry = 11 * s * sx, 10 * s * sy
        y = ground - 10 * s - ry
        for k in range(8):
            x0 = cx - rx * 0.8 + k * rx * 0.23
            for t in range(int(12 * s)):
                c.put(int(x0 + 2 * math.sin(t / 2 + k)), int(y + ry * 0.6 + t), dark, special)
                c.put(int(x0 + 1 + 2 * math.sin(t / 2 + k)), int(y + ry * 0.6 + t), dark, special)
        c.ellipse(cx - rx, y - ry, cx + rx, y + ry, col, jit, lightf, special)
        head = (cx - rx * 0.3, y, 4 * s)
        back, top = (cx + rx, y), (cx - rx * 0.6, cx + rx * 0.6, y - ry)
    elif plan == 'slug':
        rx, ry = 18 * s * sx, 4.5 * s * sy
        y = ground - ry
        c.ellipse(cx - rx, y - ry, cx + rx, y + ry, col, jit, lightf, special)
        hx = cx - rx + 3
        _line(c, hx, y - ry, hx - 2, y - ry - 6 * s, dark, special)
        _line(c, hx + 3, y - ry, hx + 3, y - ry - 6 * s, dark, special)
        head = (hx, y - 1, 3 * s)
        if lk['noun'] == 'snail' and 'shell' not in lk['parts']:
            lk = dict(lk, parts=lk['parts'] + ['shell'], shell='coiled')
        back, top = (cx + rx, y), (cx - rx * 0.4, cx + rx * 0.6, y - ry)
    else:  # fish
        rx, ry = 14 * s * sx, 7 * s * sy
        y = ground - 14 * s
        c.ellipse(cx - rx, y - ry, cx + rx, y + ry, col, jit, lightf, special)
        c.poly([(cx + rx - 2, y), (cx + rx + 8 * s, y - 6 * s), (cx + rx + 8 * s, y + 6 * s)], dark, 8, special=special)
        head = (cx - rx * 0.7, y - 1, 4 * s)
        back, top = (cx + rx + 6 * s, y), (cx - rx * 0.5, cx + rx * 0.5, y - ry)

    hx, hy, hr = head
    # More heads where the description gives them, side by side.
    for k in range(lk['heads']):
        ox = -k * hr * 1.5
        oy = -k * hr * 0.4
        if plan not in ('serpent', 'blob', 'octopus', 'slug'):
            c.ellipse(hx + ox - hr, hy + oy - hr * 0.85, hx + ox + hr, hy + oy + hr * 0.85, col, jit, lightf, special)
    parts = lk['parts']
    if 'shell' in parts and top:  # The shell over the back: knobby, spiky, or plain.
        x0, x1, ty = top
        c.ellipse(x0 - 2, ty - 5 * s, x1 + 2, ty + 5 * s, light, jit, None, special)
        word = lk.get('shell') or ''
        for k in range(int((x1 - x0) / 4) + 1):
            kx = int(x0 + k * 4)
            if 'knob' in word:
                c.rect(kx, int(ty - 5 * s) - 1, 2, 2, shade(light, 18), special=special)
            elif 'spik' in word or 'spin' in word:
                _line(c, kx, ty - 4 * s, kx + 1, ty - 8 * s, shade(light, 10), special)
            elif 'coil' in word:
                pass
            else:
                c.put(kx, int(ty - 2 * s), dark, special)
        if 'coil' in word:
            mx, my = (x0 + x1) / 2, ty
            for t in range(40):
                a, rr = t / 4.0, 6 * s * (1 - t / 44)
                c.put(int(mx + rr * math.cos(a)), int(my + rr * math.sin(a)), dark, special)
    if 'spikes' in parts and top:
        x0, x1, ty = top
        for k in range(int((x1 - x0) / 3) + 1):
            _line(c, x0 + k * 3, ty + 1, x0 + k * 3 + 1, ty - 4 * s, shade(light, 10), special)
    if 'wings' in parts and top:  # Folded high over the back.
        x0, x1, ty = top
        mid = (x0 + x1) / 2
        wing = shade(col, -20) if plan != 'insect' else shade(light, 30)
        c.poly([(mid - 2, ty + 2), (mid - 6 * s, ty - 16 * s), (mid + 12 * s, ty - 10 * s), (mid + 6 * s, ty + 2)],
               wing, 8, special=special)
        _line(c, mid - 2, ty + 2, mid - 6 * s, ty - 16 * s, dark, special)
    if 'tail' in parts and back:
        bx, by = back
        kind = lk.get('tail')
        length = {'short': 5, 'long': 16, 'curling': 14}.get(kind, 10) * s
        prev = (bx, by)
        for t in range(1, 18):
            f = t / 17
            if kind == 'curling':
                a = f * math.pi * 1.6
                p = (bx + length * 0.6 * math.sin(a) + f * 4 * s, by - length * 0.5 * (1 - math.cos(a)))
            else:
                p = (bx + f * length, by + f * 3 * s - f * f * 5 * s)
            _line(c, prev[0], prev[1], p[0], p[1], col, special, max(1, int(2.4 * s * (1 - f * 0.6))))
            prev = p
        if 'sting' in lk['beware']:
            _line(c, prev[0], prev[1], prev[0] + 3, prev[1] - 3, '#e8e0c0', True)
    if 'stinger' in parts and back:
        bx, by = back
        _line(c, bx, by, bx + 5 * s, by - 2, dark, special, 2)
        _line(c, bx + 5 * s, by - 2, bx + 7 * s, by - 5 * s, '#e8e0c0', True)
    if 'trunk' in parts:  # Curling down from the face.
        prev = (hx - hr * 0.8, hy + hr * 0.2)
        for t in range(1, 14):
            f = t / 13
            p = (hx - hr - f * 5 * s + f * f * 3 * s, hy + f * 10 * s)
            _line(c, prev[0], prev[1], p[0], p[1], col, special, 2 if t < 9 else 1)
            prev = p
    if 'horns' in parts:
        _line(c, hx - hr * 0.2, hy - hr * 0.6, hx - hr * 0.8, hy - hr * 1.8, '#d8d0b8', False)
        _line(c, hx + hr * 0.4, hy - hr * 0.7, hx + hr * 0.2, hy - hr * 2.0, '#d8d0b8', False)
    if 'tusks' in parts:
        _line(c, hx - hr * 0.8, hy + hr * 0.3, hx - hr * 1.5, hy + hr * 0.1, '#e8e0c8', False)
    if 'antennae' in parts:
        _line(c, hx - hr * 0.4, hy - hr * 0.7, hx - hr * 1.8, hy - hr * 2.4, dark, special)
        _line(c, hx, hy - hr * 0.8, hx - hr * 0.6, hy - hr * 2.6, dark, special)
    if 'pincers' in parts or 'mandibles' in parts:
        _line(c, hx - hr, hy, hx - hr * 1.8, hy - hr * 0.5, dark, special, 2)
        _line(c, hx - hr, hy + hr * 0.4, hx - hr * 1.8, hy + hr * 0.8, dark, special, 2)
    if 'beak' in parts:
        c.poly([(hx - hr * 0.8, hy - 1), (hx - hr * 2, hy + 1), (hx - hr * 0.8, hy + 2)], '#c8a040', 4)
    if 'tentacles' in parts and plan != 'octopus':
        for k in range(3):
            prev = (hx - hr * 0.5, hy + hr * 0.5)
            for t in range(1, 10):
                p = (prev[0] - 1, prev[1] + 1 + math.sin(t + k) * 0.8)
                _line(c, prev[0], prev[1], p[0], p[1], dark, special)
                prev = p
    if 'fangs' in parts:
        c.put(int(hx - hr * 0.7), int(hy + hr * 0.7), '#e8e0c8')
        c.put(int(hx - hr * 0.3), int(hy + hr * 0.8), '#e8e0c8')
    # Eyes: as many as the description says; two when it says nothing; none if eyeless.
    eyes = 2 if lk['eyes'] is None else lk['eyes']
    for h_ in range(lk['heads'] if plan not in ('serpent', 'blob', 'octopus', 'slug') else 1):
        ox, oy = -h_ * hr * 1.5, -h_ * hr * 0.4
        for k in range(min(eyes, 9)):
            ex = hx + ox - hr * 0.5 + (k % 3) * max(1, hr * 0.45)
            ey = hy + oy - hr * 0.25 + (k // 3) * 2
            c.put(int(ex), int(ey), '#ffe14a', True)
    # Its markings: what the description says of its scales, feathers or fur, or a pattern of its own.
    pattern = lk['pattern']
    note = lk.get('cover_note') or ''
    box = (int(cx - 18 * s), int(ground - 34 * s), int(cx + 18 * s), int(ground))
    if lk['cover'] == 'scales' or pattern in ('speckles',):
        step = 4 if 'far apart' in note else 2
        for y in range(box[1], box[3], step):
            for x in range(box[0] + (y // step) % 2, box[2], step * (2 if 'blocky' in note else 1)):
                if 0 <= x < len(c.px[0]) and 0 <= y < len(c.px) and _is(c, x, y, col):
                    c.put(x, y, shade(col, -26), special)
                    if 'blocky' in note:
                        c.put(x + 1, y, shade(col, -26), special)
    elif lk['cover'] == 'feathers':
        for k in range(30):
            x, y = r.randint(box[0], box[2]), r.randint(box[1], box[3])
            if _is(c, x, y, col):
                _line(c, x, y, x + 2, y + 1, shade(col, -22), special)
    elif lk['cover'] in ('fur', 'hair', 'wool'):
        for k in range(60):
            x, y = r.randint(box[0], box[2]), r.randint(box[1], box[3])
            if _is(c, x, y, col):
                c.put(x, y, shade(col, r.choice((-20, 16))), special)
    if pattern in ('spots', 'patches', 'rings'):
        for k in range(10 if pattern == 'spots' else 5):
            x, y = r.randint(box[0], box[2]), r.randint(box[1], box[3])
            if _is(c, x, y, col):
                rr = 1 if pattern == 'spots' else 2
                for yy in range(y - rr, y + rr + 1):
                    for xx in range(x - rr, x + rr + 1):
                        if _is(c, xx, yy, col) and (pattern != 'rings' or abs(xx - x) == rr or abs(yy - y) == rr):
                            c.put(xx, yy, dark, special)
    elif pattern in ('stripes', 'bands'):
        for x in range(box[0], box[2], 4 if pattern == 'stripes' else 6):
            for y in range(box[1], box[3]):
                if _is(c, x, y, col):
                    c.put(x, y, dark, special)
                    if pattern == 'bands' and _is(c, x + 1, y, col):
                        c.put(x + 1, y, dark, special)
    if 'clear' in parts:  # Glass and ice: a hard glint.
        for k in range(8):
            x, y = r.randint(box[0], box[2]), r.randint(box[1], box[3])
            if _is(c, x, y, col):
                c.put(x, y, '#ffffff', True)
    # Its danger, drawn as the game says it.
    beware = lk['beware']
    if 'webs' in beware:
        for k in range(5):
            a = (k + 1) * math.pi / 6
            _line(c, cx, ground - 12 * s, cx + math.cos(a) * 40, ground - 12 * s - math.sin(a) * 40, '#d8d8d0', False)
    if 'dust' in beware:
        for k in range(50):
            c.put(r.randint(box[0] - 8, box[2] + 8), r.randint(box[1] - 6, box[3]), shade(col, 40), special)
    if 'gas' in beware:
        for k in range(60):
            c.put(r.randint(int(hx - 20), int(hx + 4)), r.randint(int(hy - 6), int(hy + 10)), '#9ab070', False)
    if 'fire' in beware:
        for k in range(14):
            c.put(int(hx - hr - 1 - k), int(hy + r.randint(-k // 3 - 1, k // 3 + 1)), ('#ffd040', '#f07020')[k % 2], True)
    if 'blood' in beware:
        for k in range(4):
            x = r.randint(box[0], box[2])
            c.put(x, ground + 1, '#8a1414', True)
            c.put(x + 1, ground + 1, '#8a1414', True)
    if 'spit' in beware or 'secretion' in beware:
        for k in range(6):
            c.put(int(hx - hr - k), int(hy + k // 2 + 1), '#c8c070', False)


def _is(c, x, y, col):
    """Is this pixel part of the beast's body (near its colour)?"""
    if not (0 <= y < len(c.px) and 0 <= x < len(c.px[0])):
        return False
    p = c.px[y][x]
    ref = c.col(col)
    return sum(abs(a - b) for a, b in zip(p, ref)) < 70

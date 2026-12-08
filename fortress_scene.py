"""Pictures drawn only from what is really there (owner, 2026-12-08 19:32: "Never draw
something that doesn't exist. Use the available data on the location to create an image
prompt, also the mood and feelings of the dwarves").

A picture starts from a reading of the place it shows (`scene_observe.lua`: the tiles,
furniture and workshops, water and plants, who is there and how each dwarf feels) and of
the land around the fort (`land.json`). `prompt()` turns those readings into an image prompt:
a plain description of everything in the picture and nothing else, which is kept with the
picture (pictures.jsonl `prompt`) and shown under it on the blog. `draw()` draws that
description in the approved style (low-resolution pixel art, flat muted colour, black
silhouettes for the dwarves). Whatever the readings do not show is not drawn: no stock
walls, flags, clouds, onlookers or tables.
"""
import math
import re

import fortress_beastlook

from fortress_pictures import (Canvas, DF_COLOURS, W, H, hexc, shade, land_look, landscape, fort_entrance,
                               tree_shape, draw_creature, beast_colour, interior)

THOUGHT_WORDS = {
    'WatchPerform': 'a performance', 'ReadBook': 'a book', 'LearnTopic': 'learning', 'SatisfiedAtWork': 'their work',
    'SawDeadBody': 'a body they saw', 'ReceivedComplaint': 'a complaint', 'Syndrome': 'strong drink',
    'LearnSkill': 'learning a skill', 'NeedsUnfulfilled': 'needs unmet', 'Talked': 'a conversation', 'Death': 'a death',
    'Rest': 'rest', 'GoodMeal': 'a good meal', 'AdmireBuilding': 'a fine building', 'AdmireArrangedBuilding': 'a fine room',
    'Pray': 'prayer', 'ReceivedWater': 'water', 'Trauma': 'what they saw', 'GhostHaunt': 'a ghost', 'Argument': 'an argument'}
FURNITURE_WORDS = {'Table': 'table', 'Chair': 'chair', 'Bed': 'bed', 'Coffin': 'coffin', 'Bookcase': 'bookcase',
                   'Box': 'chest', 'Cabinet': 'cabinet', 'Door': 'door', 'Hatch': 'hatch', 'Statue': 'statue',
                   'Weaponrack': 'weapon rack', 'Armorstand': 'armour stand', 'Well': 'well', 'TradeDepot': 'trade depot',
                   'Wagon': 'wagon', 'Stairs or ramp': 'stair or ramp', 'Bridge': 'bridge', 'Floodgate': 'floodgate',
                   'Slab': 'memorial slab', 'Instrument': 'instrument', 'Cage': 'cage', 'Chain': 'chain', 'Trap': 'trap',
                   'Lever': 'lever', 'Hive': 'hive', 'Bookcase ': 'bookcase'}
BAND_LIGHT = {'content': ('#e8c070', 22), 'getting by': ('#d8c8a0', 10), 'unhappy': ('#7a8aa8', -8), 'miserable': ('#5a6a8a', -18)}
SEASONS = ('spring', 'summer', 'autumn', 'winter')


def plural(n, word):
    if n == 1:
        return 'one ' + word
    if word.endswith(('s', 'sh', 'ch', 'x')):
        return '%d %ses' % (n, word)
    return '%d %ss' % (n, word)


def mood_of(scene):
    """How the dwarves in the picture feel: the commonest band, and each one's strongest feeling."""
    bands = [d.get('band') for d in scene.get('dwarves') or [] if d.get('band')]
    if not bands:
        return None
    order = ['miserable', 'unhappy', 'getting by', 'content']
    counts = {b: bands.count(b) for b in order if bands.count(b)}
    common = max(counts, key=lambda b: (counts[b], -order.index(b)))
    return {'common': common, 'counts': counts}


def thought_words(about):
    """'OfficeQuality' / 'officequality' -> words a reader knows."""
    about = str(about or '')
    if about in THOUGHT_WORDS:
        return THOUGHT_WORDS[about]
    try:
        from story_queue import THOUGHTS, split_words
        key = about.replace('_', '').lower()
        if key in THOUGHTS:
            return THOUGHTS[key]
        if re.search(r'[a-z][A-Z]', about):
            return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', about).lower()
        return split_words(key) or None
    except Exception:
        return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', about).lower() or None


def feeling_words(dwarf):
    f = dwarf.get('feeling') or {}
    emotion = str(f.get('emotion') or '').lower()
    if not emotion or emotion == 'anything':
        return None
    about = thought_words(f.get('about')) if f.get('about') and f.get('about') != 'None' else None
    return emotion + (' at ' + about if about else '')


def cast_names(scene, cast):
    """The names the stories use for everyone in a reading (the saga's cast, by unit id), so a picture
    never shows a dwarf under a second name (fair play: a creature that hides among the dwarves
    may go by another name in the game)."""
    names = {str(k): v.get('name') for k, v in (cast or {}).items() if v.get('name')}
    scene = dict(scene)
    if scene.get('subject') and names.get(str(scene['subject'].get('id'))):
        scene['subject'] = dict(scene['subject'], name=names[str(scene['subject']['id'])])
    scene['dwarves'] = [dict(d, name=names.get(str(d.get('id')), d.get('name'))) for d in scene.get('dwarves') or []]
    return scene


def short(name):
    return str(name or '').split(' "')[0].split(',')[0].strip()


def prompt(kind, scene, land, caption, extra=None):
    """The image prompt: everything that is there, in words; nothing that is not."""
    extra = extra or {}
    season = SEASONS[(scene.get('tick') or 0) // 100800 % 4]
    look = land_look(land, (scene.get('tick') or 0) // 100800) if land else None
    parts = ['Low-resolution pixel art, flat muted colours, blocky shading, black silhouettes for dwarves.']
    if scene.get('outside'):
        where = 'Outdoors at the hold'
        if look:
            biome = str(look['biome']).replace('_', ' ').lower()
            where += ', on %s land, %s' % ({'flat': 'flat', 'hills': 'gently rolling', 'mountains': 'mountainous'}[look['relief']],
                                           biome or 'open')
        where += ', in %s' % season
        weather = (land or {}).get('weather')
        if weather in ('Rain', 'Snow'):
            where += ', %s falling' % weather.lower()
        parts.append(where + '.')
        ground = scene.get('floor') or {}
        grass = sum(v for k, v in ground.items() if 'GRASS' in k)
        if grass:
            parts.append('Grass underfoot%s.' % (', dry and gold' if look and look['season'] == 2 else ''))
        trees = (scene.get('plants') or {}).get('tree', 0) + sum(v for k, v in (scene.get('walls') or {}).items() if k.startswith('TREE'))
        kinds = sorted(((land or {}).get('trees') or {}).items(), key=lambda kv: -kv[1])
        if trees:
            parts.append('Trees nearby%s.' % (' (%s)' % ', '.join(k.replace('_', ' ').lower() for k, _ in kinds[:3]) if kinds else ''))
        shrubs = (scene.get('plants') or {}).get('shrub', 0)
        if shrubs:
            parts.append('Low shrubs in the grass.')
    elif kind == 'beast' and not scene.get('buildings'):
        parts.append('Deep in the caverns below the hold, in %s, the walls dark and wet.' % season)
    else:
        stone = [s.get('name') for s in (land or {}).get('stone') or []][:1]
        smooth = any('smooth' in k for k in (scene.get('floor') or {}))
        parts.append('Inside the hold, in %s cut from %s%s.' % (
            caption_place(kind), stone[0] if stone else 'the rock', ', the floor smoothed' if smooth else ''))
    liquids = scene.get('liquids') or {}
    if liquids.get('water'):
        parts.append('Water.')
    if liquids.get('magma'):
        parts.append('Glowing magma.')
    things = dict(scene.get('buildings') or {})
    items = [plural(n, FURNITURE_WORDS.get(t, t.lower())) for t, n in sorted(things.items(), key=lambda kv: -kv[1])
             if FURNITURE_WORDS.get(t)]
    if items:
        parts.append('In the picture: %s.' % ', '.join(items))
    shops = scene.get('workshops') or {}
    if shops:
        parts.append('Workshops: %s.' % ', '.join(plural(n, k.lower().replace('_', ' ')) for k, n in shops.items()))
    dwarves = scene.get('dwarves') or []
    subject = (scene.get('subject') or {}).get('id')
    if dwarves:
        named = []
        for d in dwarves[:8]:
            words = feeling_words(d)
            named.append('%s%s (%s%s)' % (short(d['name']), ' the child' if d.get('child') else '',
                                         d.get('band') or 'calm', ', ' + words if words else ''))
        rest = len(dwarves) - len(named)
        parts.append('Dwarves present: %s%s.' % ('; '.join(named), ' and %d more' % rest if rest > 0 else ''))
        mood = mood_of(scene)
        if mood:
            parts.append('The mood among them: mostly %s.' % mood['common'])
    if subject:
        parts.append('At the centre, %s.' % short((scene.get('subject') or {}).get('name')))
    others = scene.get('others') or {}
    if others:
        parts.append('Also there: %s.' % ', '.join(plural(n, k) for k, n in sorted(others.items(), key=lambda kv: -kv[1])))
    for beast in scene.get('beasts') or []:
        lk = beast_look(beast, extra)
        if lk:  # How it looks, in the game's own words (fortress_beastlook).
            parts.append('The %s %s: %s' % (lk.get('kind') or 'great beast', short(beast.get('name')), fortress_beastlook.words(lk)))
        else:
            parts.append('The great beast %s (%s).' % (short(beast.get('name')), beast.get('race')))
    if extra.get('enemies_in_sight') and not any('hostile' in k for k in others):
        parts.append('Far off on the land, a host of %d enemies.' % extra['enemies_in_sight'])
    if extra.get('gate') == 'locked' and things.get('Hatch'):
        parts.append('The hatch over the stair is shut.')
    if extra.get('note'):
        parts.append(extra['note'])
    return ' '.join(parts)


def beast_look(beast, extra):
    return fortress_beastlook.find((extra or {}).get('looks') or {}, beast.get('name'))


def draw_beast(c, beast, extra, ground):
    lk = beast_look(beast, extra)
    if lk:
        fortress_beastlook.draw(c, lk, cx=84, ground=ground)
    else:
        draw_creature(c, beast.get('race') or beast.get('name'), beast_colour(beast.get('race') or beast.get('name')))


def caption_place(kind):
    return {'burial': 'the hall of the dead', 'library': 'the library', 'followed': 'a room of the hold',
            'beast': 'a cavern', 'portrait': 'the hold'}.get(kind, 'a hall')


def draw_furniture(c, kind, n, floor, colour, x0, x1):
    """Simple shapes for the furniture the reading found; n of them across the floor."""
    n = max(0, min(n, 10))
    if not n:
        return
    step = max(4, (x1 - x0) // n)
    for i in range(n):
        x = x0 + i * step + 1
        if kind == 'Table':
            c.rect(x, floor - 3, 6, 1, colour)
            c.rect(x, floor - 2, 1, 2, colour)
            c.rect(x + 5, floor - 2, 1, 2, colour)
        elif kind == 'Chair':
            c.rect(x, floor - 3, 1, 3, colour)
            c.rect(x, floor - 1, 3, 1, colour)
        elif kind == 'Bed':
            c.rect(x, floor - 2, 7, 2, colour)
            c.rect(x, floor - 3, 2, 1, '#c8c0b0')
        elif kind == 'Coffin':
            c.rect(x, floor - 2, 6, 2, colour)
        elif kind == 'Bookcase':
            c.rect(x, floor - 14, 7, 14, colour, 6)
            for shelf in range(3):
                for k in range(6):
                    c.put(x + 1 + k, floor - 12 + shelf * 4, ('#8a3a3a', '#3a4a7a', '#b8a050', '#3a6a4a')[(k + shelf) % 4])
        elif kind in ('Box', 'Cabinet'):
            c.rect(x, floor - (4 if kind == 'Cabinet' else 2), 3, 4 if kind == 'Cabinet' else 2, colour)
        elif kind == 'Statue':
            c.rect(x + 1, floor - 8, 2, 8, colour)
            c.rect(x, floor - 1, 4, 1, colour)
        elif kind == 'Door':
            c.rect(x, floor - 8, 4, 8, colour)
        elif kind in ('Weaponrack', 'Armorstand'):
            c.rect(x, floor - 6, 1, 6, colour)
            c.rect(x + 2, floor - 6, 1, 6, colour)
        elif kind == 'Well':
            c.rect(x, floor - 3, 5, 3, colour)
            c.rect(x + 2, floor - 8, 1, 5, '#5a4430')
        elif kind == 'Slab':
            c.rect(x, floor - 5, 3, 5, colour)


def draw_workshop(c, x, floor, colour):
    c.rect(x, floor - 4, 9, 4, colour, 6)
    c.rect(x + 1, floor - 6, 2, 2, '#4a4a4a')
    c.rect(x + 6, floor - 7, 1, 3, '#7a6a5a')


def figures(c, scene, floor, x0, x1, subject_at=None):
    """The dwarves who are there, and the others: one silhouette each, no more, no fewer (up to 18)."""
    dwarves = [d for d in scene.get('dwarves') or [] if d.get('id') != (scene.get('subject') or {}).get('id')]
    total = min(18, len(dwarves))
    span = max(1, x1 - x0)
    for i, d in enumerate(dwarves[:total]):
        x = x0 + int((i + 0.5) * span / max(1, total))
        y = floor - (i % 2)
        if d.get('child'):
            c.child(x, y)
        else:
            c.dwarf(x, y, axe=bool(d.get('soldier')), flip=(i % 2 == 1))
    others = scene.get('others') or {}
    k = 0
    for what, n in others.items():
        for _ in range(min(n, 6)):
            x = x1 - 2 - k * 4
            k += 1
            if 'hostile' in what:
                c.dwarf(x, floor + 1, c='#1e2a22')
            elif what.split(' ')[0] in ('human', 'elf', 'goblin', 'dwarf', 'kobold'):
                c.dwarf(x, floor, c='#3a3a3a')
                c.put(x, floor - 4, '#3a3a3a')
            else:  # An animal: a small four-legged shape.
                c.rect(x, floor - 2, 3, 1, '#2a2a2a')
                c.put(x, floor - 1, '#2a2a2a')
                c.put(x + 2, floor - 1, '#2a2a2a')
                c.put(x + 3, floor - 3, '#2a2a2a')
    if subject_at and scene.get('subject'):
        sx, sy = subject_at
        me = next((d for d in scene.get('dwarves') or [] if d.get('id') == scene['subject'].get('id')), {})
        c.glow(sx + 1, sy - 2, 6, 18)
        if me.get('child'):
            c.child(sx, sy)
        else:
            c.dwarf(sx, sy)


def mood_light(c, scene, cx, cy):
    mood = mood_of(scene)
    if not mood:
        return
    colour, amount = BAND_LIGHT.get(mood['common'], ('#d8c8a0', 0))
    if amount > 0:
        c.glow(cx, cy, 22, amount)
    elif amount < 0:
        for y in range(H):  # A colder, dimmer room where the dwarves are low.
            for x in range(W):
                r, g, b = c.px[y][x]
                c.px[y][x] = (max(0, r + amount), max(0, g + amount), max(0, min(255, b + amount // 3)))


def draw(kind, scene, land, extra=None):
    """The picture of the prompt: only what the readings show."""
    extra = extra or {}
    c = Canvas(extra.get('seed', 7))
    season = (scene.get('tick') or 0) // 100800
    look = land_look(land, season) if land else land_look({}, season)
    things = scene.get('buildings') or {}
    if scene.get('outside'):
        trees = (scene.get('plants') or {}).get('tree', 0) + sum(v for k, v in (scene.get('walls') or {}).items() if k.startswith('TREE'))
        here = dict(look, trees=0.12 if trees else 0.0, water=0.01 if (scene.get('liquids') or {}).get('water') else 0.0,
                    stone_ground=0.0)
        horizon = landscape(c, here, horizon=38, fort_side='right', clouds=False)
        if (land or {}).get('weather') in ('Rain', 'Snow'):
            for k in range(160):
                x, y = c.r.randint(0, W - 1), c.r.randint(0, H - 1)
                c.put(x, y, '#9aa8b8' if land.get('weather') == 'Rain' else '#e8ecf0')
        shrubs = (scene.get('plants') or {}).get('shrub', 0)
        for k in range(min(30, shrubs // 6)):
            x, y = c.r.randint(0, W - 2), c.r.randint(horizon + 3, H - 2)
            c.rect(x, y, 2, 1, shade(hexc(look['ground']), -24))
        gate = None
        if things.get('Hatch') or things.get('Stairs or ramp'):
            gate = fort_entrance(c, look, horizon, x=88, marks=False)
            if extra.get('gate') == 'locked' and things.get('Hatch'):
                c.rect(gate[0] - 4, gate[1] + 1, 16, 7, shade(hexc(look['stone']), -10), 6)
        if things.get('TradeDepot'):
            col = DF_COLOURS[(scene.get('colours') or {}).get('TradeDepot', 6) % 16]
            c.rect(54, horizon + 8, 14, 6, col, 6)
            c.rect(53, horizon + 7, 16, 1, shade(hexc(col), -20))
        if things.get('Wagon'):
            col = DF_COLOURS[(scene.get('colours') or {}).get('Wagon', 6) % 16]
            c.rect(40, horizon + 12, 9, 3, col)
            c.rect(41, horizon + 15, 2, 2, '#2a2a2a')
            c.rect(46, horizon + 15, 2, 2, '#2a2a2a')
        if extra.get('enemies_in_sight') and not any('hostile' in k for k in scene.get('others') or {}):
            for i in range(min(24, extra['enemies_in_sight'])):  # Seen far off: small, on the horizon.
                c.rect(4 + i * 2, horizon + 1 - (i % 2), 1, 2, '#1e2a22')
        figures(c, scene, horizon + 22, 10, 80, subject_at=(70, horizon + 20) if scene.get('subject') else None)
        for beast in (scene.get('beasts') or [])[:1]:
            draw_beast(c, beast, extra, horizon + 18)
        mood_light(c, scene, 60, horizon)
        return c
    # Inside: the hold's own rock, the furniture and workshops that are there, the people who are there.
    in_cavern = kind == 'beast' and (land or {}).get('ever', {}).get('caverns') and not things
    if in_cavern:
        from fortress_pictures import cavern
        cavern(c, dict(look, magma=bool((scene.get('liquids') or {}).get('magma'))))
    else:
        interior(c, look, top=0, floor=40)
    if scene.get('room_of'):  # A dwarf's own room, drawn close (their page's portrait).
        return draw_portrait(c, scene, look)
    floor = 58
    portrait = False
    order = ['Bookcase', 'Coffin', 'Table', 'Chair', 'Bed', 'Statue', 'Slab', 'Cabinet', 'Box', 'Door', 'Weaponrack', 'Armorstand', 'Well']
    present = [k for k in order if things.get(k)]
    slots = max(1, len(present))
    left, width = (32, 56) if portrait else (6, W - 12)
    for i, k in enumerate(present):
        x0 = left + i * width // slots
        x1 = left + (i + 1) * width // slots - 2
        col = DF_COLOURS[(scene.get('colours') or {}).get(k, 6) % 16]
        draw_furniture(c, k, things[k], floor if k != 'Bookcase' else 46, col, x0, x1)
    for i, (shop, n) in enumerate(list((scene.get('workshops') or {}).items())[:4]):
        draw_workshop(c, 8 + i * 28, 46, '#7a6a58')
    water = (scene.get('liquids') or {}).get('water')
    if water:
        c.rect(0, 64, W, 4, '#4a6a8a')
    if (scene.get('liquids') or {}).get('magma'):
        c.rect(0, 64, W, 4, '#e0601a', special=True)
    for beast in (scene.get('beasts') or [])[:1]:
        draw_beast(c, beast, extra, 52 if in_cavern else 60)
    figures(c, scene, 66, 32 if portrait else 8, 88 if portrait else 110, subject_at=(58, 64) if scene.get('subject') else None)
    mood_light(c, scene, 60, 20)
    return c


def zoom(c, x0, y0, w, h):
    """Bring a part of the picture nearer: that part, twice the size, fills the picture."""
    part = [row[x0:x0 + w] for row in c.px[y0:y0 + h]]
    for y in range(H):
        for x in range(W):
            sy, sx = min(h - 1, y * h // H), min(w - 1, x * w // W)
            c.px[y][x] = part[sy][sx]


def big_dwarf(c, x, ground, scale=1.0, child=False, soldier=False, colour='#101010'):
    """A dwarf drawn close: head, beard, broad body, legs; an axe for a soldier."""
    k = scale * (0.7 if child else 1.0)
    head_r = 4 * k
    hy = ground - 26 * k
    c.ellipse(x - head_r, hy - head_r, x + head_r, hy + head_r, colour, 0)
    if not child:  # The beard.
        c.poly([(x - 3 * k, hy + 1), (x + 3 * k, hy + 1), (x, hy + 9 * k)], colour, 0)
    c.poly([(x - 6 * k, hy + 5 * k), (x + 6 * k, hy + 5 * k), (x + 8 * k, ground - 6 * k), (x - 8 * k, ground - 6 * k)], colour, 0)
    c.rect(int(x - 5 * k), int(ground - 6 * k), max(2, int(3 * k)), int(6 * k), colour)
    c.rect(int(x + 2 * k), int(ground - 6 * k), max(2, int(3 * k)), int(6 * k), colour)
    c.poly([(x - 6 * k, hy + 6 * k), (x - 10 * k, ground - 10 * k), (x - 8 * k, ground - 9 * k), (x - 5 * k, hy + 9 * k)], colour, 0)
    c.poly([(x + 6 * k, hy + 6 * k), (x + 10 * k, ground - 10 * k), (x + 8 * k, ground - 9 * k), (x + 5 * k, hy + 9 * k)], colour, 0)
    if soldier:
        c.rect(int(x + 10 * k), int(hy - 2 * k), 1, int(18 * k), '#5a4430')
        c.poly([(x + 10 * k, hy - 2 * k), (x + 15 * k, hy), (x + 15 * k, hy + 5 * k), (x + 10 * k, hy + 3 * k)], '#8a8a90', 0)


def draw_portrait(c, scene, look):
    """A dwarf in their own room: the room's real furniture, large, and the dwarf among it."""
    stone = hexc(look['stone'])
    c.bands([shade(stone, -58), shade(stone, -50), shade(stone, -44)], [16, 34])
    smooth = any('smooth' in k for k in (scene.get('floor') or {}))
    for y in range(46, H):
        for x in range(W):
            c.put(x, y, shade(stone, -20 + (0 if smooth else c.r.randint(-8, 8)) + (y - 46) // 3))
    c.rect(0, 45, W, 1, shade(stone, -64))
    things = scene.get('buildings') or {}
    colours = scene.get('colours') or {}
    col = lambda k: DF_COLOURS[colours.get(k, 6) % 16]
    rows = {'back': [6, 52], 'front': [4, 64]}  # A row along the wall, and one nearer the viewer.
    ground = 52

    def room(w):
        """Where the next piece goes: along the wall first, then nearer; the middle stays the dwarf's."""
        nonlocal ground
        for name in ('back', 'front'):
            x, g = rows[name]
            at = x
            if at < 70 and at + w > 44:
                at = 72
            if at + w < W - 2:
                rows[name][0] = at + w + 4
                ground = g
                return at
        return None

    for kind in ('Door', 'Bed', 'Bookcase', 'Cabinet', 'Table', 'Chair', 'Box', 'Coffin', 'Statue', 'Weaponrack', 'Armorstand'):
        for _ in range(min(2, things.get(kind) or 0)):
            if kind == 'Door':
                at = room(12)
                if at is None: break
                c.rect(at, 22, 12, 24, col(kind), 6)
                c.rect(at + 9, 34, 1, 2, '#c8b060')
            elif kind == 'Bed':
                at = room(26)
                if at is None: break
                c.rect(at, ground - 8, 26, 6, col(kind), 6)
                c.rect(at, ground - 2, 2, 2, shade(hexc(col(kind)), -30))
                c.rect(at + 24, ground - 2, 2, 2, shade(hexc(col(kind)), -30))
                c.rect(at + 1, ground - 11, 7, 3, '#d8d0c0')
                c.rect(at + 9, ground - 10, 16, 2, '#7a3a32')
            elif kind == 'Bookcase':
                at = room(14)
                if at is None: break
                c.rect(at, 18, 14, ground - 18, col(kind), 6)
                for shelf in range(4):
                    for b in range(12):
                        c.put(at + 1 + b, 21 + shelf * 7, ('#8a3a3a', '#3a4a7a', '#b8a050', '#3a6a4a')[(b + shelf) % 4])
                        c.put(at + 1 + b, 22 + shelf * 7, ('#8a3a3a', '#3a4a7a', '#b8a050', '#3a6a4a')[(b + shelf) % 4])
            elif kind == 'Cabinet':
                at = room(10)
                if at is None: break
                c.rect(at, ground - 20, 10, 20, col(kind), 6)
                c.rect(at + 4, ground - 12, 2, 1, '#c8b060')
            elif kind == 'Table':
                at = room(18)
                if at is None: break
                c.rect(at, ground - 10, 18, 2, col(kind), 4)
                c.rect(at + 1, ground - 8, 2, 8, col(kind))
                c.rect(at + 15, ground - 8, 2, 8, col(kind))
            elif kind == 'Chair':
                at = room(8)
                if at is None: break
                c.rect(at, ground - 16, 2, 16, col(kind))
                c.rect(at, ground - 7, 8, 2, col(kind))
                c.rect(at + 6, ground - 5, 2, 5, col(kind))
            elif kind == 'Box':
                at = room(10)
                if at is None: break
                c.rect(at, ground - 7, 10, 7, col(kind), 6)
                c.rect(at, ground - 8, 10, 1, shade(hexc(col(kind)), 20))
            elif kind == 'Coffin':
                at = room(22)
                if at is None: break
                c.rect(at, ground - 5, 22, 5, col(kind), 6)
            elif kind == 'Statue':
                at = room(8)
                if at is None: break
                c.rect(at, ground - 3, 8, 3, col(kind))
                c.rect(at + 2, ground - 22, 4, 19, col(kind), 6)
                c.ellipse(at + 1, ground - 27, at + 7, ground - 21, col(kind), 6)
            elif kind in ('Weaponrack', 'Armorstand'):
                at = room(8)
                if at is None: break
                c.rect(at, ground - 18, 2, 18, col(kind))
                c.rect(at + 6, ground - 18, 2, 18, col(kind))
                c.rect(at, ground - 18, 8, 2, col(kind))
    subject = (scene.get('subject') or {}).get('id')
    me = next((d for d in scene.get('dwarves') or [] if d.get('id') == subject), {})
    others = [d for d in scene.get('dwarves') or [] if d.get('id') != subject][:2]
    c.glow(58, 34, 16, 14)
    for i, d in enumerate(others):  # Anyone else really there, further back.
        big_dwarf(c, 30 + i * 70, 50, 0.7, child=d.get('child'), soldier=d.get('soldier'), colour='#2a2a2a')
    big_dwarf(c, 58, 56, 1.0, child=me.get('child'), soldier=me.get('soldier'))
    mood_light(c, scene, 58, 30)
    return c

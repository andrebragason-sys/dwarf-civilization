"""The nine district layouts of the districts page (0.100.187), three each for the barracks, guild halls and temple.

Written as on the page (the same calls and numbers), on the Grid of fortress_districts; `fortress_architect` chooses
one for the dwarves who will use the district. Every layout passes fortress_districts.check (every room reached
through its own door) and has a tile of rock between rooms.
"""
import re

from fortress_districts import Grid, W, STREET

FURN = {'rack': 'Weaponrack', 'stand': 'Armorstand', 'target': 'ArcheryTarget', 'statue': 'Statue', 'box': 'Box',
        'table': 'Table', 'chair': 'Chair', 'bed': 'Bed', 'chest': 'Box', 'cab': 'Cabinet'}
# What each kind of room is zoned as, by words in its name; and a stockpile for the stores.
ZONES = (('barracks', ('B', 'Barracks')), ('archery', ('a', 'ArcheryRange')), ('captain', ('o', 'Office')),
         ('temple', ('m{location=temple}', 'MeetingHall')), ('shrine', ('m{location=temple}', 'MeetingHall')),
         ('chapel', ('m{location=temple}', 'MeetingHall')), ('hall', ('m', 'MeetingHall')),
         ('garden', ('m', 'MeetingHall')), ('meditation', ('m', 'MeetingHall')), ('square', ('m', 'MeetingHall')),
         ('records', ('o', 'Office')), ('priest', ('b', 'Bedroom')), ('trophy', ('m', 'MeetingHall')))
PILES = {'store': 'p', 'armoury': 'd'}
SHOPS = {'Masons': 'Masons', 'Smiths': 'MetalsmithsForge', 'Crafts': 'Craftsdwarfs', 'Weavers': 'Loom'}


class Page(Grid):
    """The page's drawing calls on a Grid."""

    def __init__(self):
        super().__init__()
        self.puts, self.count = [], {}

    def main(self):
        self.street(0, STREET, W, 3)

    def plaza(self, x, y, w, h):
        self.fill(x, y, w, h, 'S')

    def page_room(self, x, y, w, h, dx, dy, label='', shop=None):
        base = re.sub(r'[^a-z]+', '_', (label or 'workshop').lower()).strip('_') or 'room'
        self.count[base] = self.count.get(base, 0) + 1
        name = base if self.count[base] == 1 else '%s%d' % (base, self.count[base])
        low = name.replace('_', ' ')
        zone = next((z for k, z in ZONES if k in low), None)
        pile = next((p for k, p in PILES.items() if k in low), None)
        self.room(name, x, y, w, h, (dx, dy), label or 'a guild workshop', zone=zone, pile=pile)
        if shop:
            self.rooms[-1]['shop'] = shop

    def put(self, x, y, kind):
        self.puts.append((x, y, kind))

    def page_home(self, x, y, dx, dy):
        self.home(x, y, (dx, dy))

    def compact(self, sx, y0, rows, sides='both'):
        self.side_street(sx, y0, rows, {'both': 'both', 'w': 'w', 'e': 'e'}[sides])

    def finish(self):
        for x, y, kind in self.puts:
            if kind in ('pile', 'crop', 'fort', 'forge'):
                continue
            for r in self.rooms:
                bx, by, bw, bh = r['box']
                if bx <= x < bx + bw and by <= y < by + bh:
                    r['furniture'].append((FURN[kind], x, y))
                    break
        for r in self.rooms:   # A guild workshop: its workshop in the room.
            if r.get('shop'):
                bx, by, bw, bh = r['box']
                r['furniture'].append(('Workshop:' + r['shop'], bx, by + 1))
        return self


def drill():
    a = Page(); a.main()
    a.page_room(4, 3, 15, 9, 11, 12, 'Parade barracks')
    for x in range(5, 18, 2): a.put(x, 3, 'rack')
    for x in range(5, 18, 2):
        if x != 11: a.put(x, 11, 'stand')
    a.page_room(22, 5, 15, 7, 29, 12, 'Archery range')
    for y in (6, 8, 10): a.put(36, y, 'target')
    a.page_room(40, 7, 5, 5, 42, 12, 'Squad store')
    a.page_room(48, 9, 3, 3, 49, 12, 'Captain'); a.put(48, 9, 'table'); a.put(48, 10, 'chair'); a.put(50, 9, 'chest')
    for sx in (8, 24, 40, 56): a.compact(sx, 16, 4)
    return a.finish()


def heroes():
    a = Page(); a.main()
    a.page_room(3, 3, 21, 9, 13, 12, 'Great barracks')
    for x in range(4, 23, 3): a.put(x, 3, 'rack')
    for x in range(5, 23, 4): a.put(x, 7, 'statue')
    for x in range(4, 23, 3):
        if x != 13: a.put(x, 11, 'stand')
    a.page_room(27, 3, 9, 9, 31, 12, 'Trophy hall')
    for x, y in ((28, 4), (34, 4), (28, 10), (34, 10), (31, 7)): a.put(x, y, 'statue')
    for x, y in ((29, 4), (33, 4)): a.put(x, y, 'box')
    a.page_room(39, 5, 15, 7, 46, 12, 'Archery range')
    for y in (6, 8, 10): a.put(53, y, 'target')
    a.page_room(57, 9, 3, 3, 58, 12, 'Captain'); a.put(57, 9, 'table'); a.put(57, 10, 'chair'); a.put(59, 9, 'chest')
    a.plaza(22, 16, 19, 6)
    for i in range(5): a.page_home(23 + i * 4, 23, 23 + i * 4, 22)
    a.compact(8, 16, 4); a.compact(48, 16, 4); a.compact(58, 16, 4, 'w')
    return a.finish()


def ready():
    a = Page(); a.main()
    a.page_room(26, 3, 11, 9, 31, 12, 'Barracks')
    for x in range(27, 36, 2): a.put(x, 3, 'rack')
    for x in range(27, 36, 2):
        if x != 31: a.put(x, 11, 'stand')
    a.page_room(40, 7, 5, 5, 42, 12, 'Armoury')
    a.page_room(18, 9, 5, 3, 20, 12, 'Lookout')
    a.page_room(48, 9, 3, 3, 49, 12, 'Captain'); a.put(48, 9, 'table'); a.put(48, 10, 'chair'); a.put(50, 9, 'chest')
    a.street(3, 5, 11, 3); a.street(14, 5, 3, 8)
    for x in (4, 7, 10): a.page_home(x, 2, x, 4); a.page_home(x, 9, x, 8)
    a.street(51, 5, 7, 3); a.street(58, 5, 3, 8)
    for x in (52, 55): a.page_home(x, 2, x, 4); a.page_home(x, 9, x, 8)
    for sx in (12, 26, 36, 50): a.compact(sx, 16, 4)
    return a.finish()


def row():
    a = Page(); a.main()
    for i, x in enumerate((3, 18, 33, 48)):
        n = ('Masons', 'Smiths', 'Crafts', 'Weavers')[i]
        a.page_room(x, 3, 9, 9, x + 4, 12, n + ' hall')
        a.put(x + 1, 5, 'table'); a.put(x + 2, 5, 'chair'); a.put(x + 6, 8, 'table'); a.put(x + 7, 8, 'chair')
        a.put(x + 4, 4, 'statue'); a.put(x, 3, 'box')
        a.page_room(x + 10, 7, 4, 5, x + 11, 12, n + ' workshop', shop=SHOPS[n])
    a.street(23, 16, 3, 1)
    a.page_room(18, 18, 13, 9, 24, 17, 'Market hall')
    for x, y in ((19, 20), (19, 24), (29, 20), (29, 24)): a.put(x, y, 'statue')
    for x, y in ((22, 21), (26, 21), (22, 24), (26, 24)): a.put(x, y, 'table'); a.put(x + 1, y, 'chair')
    a.compact(8, 16, 4); a.compact(38, 16, 4); a.compact(54, 16, 4, 'w')
    return a.finish()


def square():
    a = Page(); a.main()
    a.street(14, 1, 3, 12); a.street(46, 1, 3, 12); a.street(14, 1, 35, 3)
    a.plaza(20, 5, 23, 7)
    a.street(30, 4, 3, 1); a.street(30, 12, 3, 1)
    a.page_room(4, 3, 9, 9, 13, 7, 'Masons hall'); a.page_room(50, 3, 9, 9, 49, 7, 'Smiths hall')
    a.page_room(18, 17, 9, 9, 22, 16, 'Crafts hall'); a.page_room(36, 17, 9, 9, 40, 16, 'Weavers hall')
    for x, y in ((4, 3), (50, 3), (18, 17), (36, 17)):
        a.put(x + 1, y + 2, 'table'); a.put(x + 2, y + 2, 'chair'); a.put(x + 4, y + 1, 'statue'); a.put(x + 7, y + 7, 'box')
    a.compact(8, 16, 4); a.compact(52, 16, 4)
    return a.finish()


def cloister():
    a = Page(); a.main()
    for i, (x, side) in enumerate(((2, 'n'), (33, 'n'), (2, 's'), (33, 's'))):
        n = ('Masons', 'Smiths', 'Crafts', 'Weavers')[i]
        top = side == 'n'
        if top: a.street(x + 11, 1, 3, 12)
        else: a.street(x + 11, 16, 3, 13)
        hy = 2 if top else 18
        a.page_room(x + 1, hy, 9, 9, x + 10, hy + 4, n + ' hall')
        a.put(x + 2, hy + 2, 'table'); a.put(x + 3, hy + 2, 'chair'); a.put(x + 5, hy + 1, 'statue'); a.put(x + 1, hy, 'box')
        for k in range(3): a.page_home(x + 15, hy + k * 3, x + 14, hy + k * 3)
    a.page_room(29, 17, 3, 3, 30, 16, 'Records'); a.put(29, 17, 'table'); a.put(30, 17, 'chair'); a.put(31, 19, 'box')
    return a.finish()


def pantheon():
    a = Page(); a.main()
    a.page_room(20, 1, 13, 11, 26, 12, 'Grand temple')
    for x, y in ((21, 2), (31, 2), (21, 10), (31, 10), (26, 2), (21, 6), (31, 6)): a.put(x, y, 'statue')
    a.put(24, 9, 'box'); a.put(28, 9, 'box')
    for x in (4, 11, 37, 44):
        a.page_room(x, 7, 5, 5, x + 2, 12, 'Shrine'); a.put(x + 2, 8, 'statue'); a.put(x, 7, 'box')
    for x in (51, 55):
        a.page_room(x, 9, 3, 3, x + 1, 12, 'Priest'); a.put(x, 9, 'bed'); a.put(x + 2, 9, 'chest'); a.put(x + 2, 11, 'cab')
    a.street(25, 16, 3, 1)
    a.page_room(21, 18, 11, 7, 26, 17, 'Cave garden'); a.put(26, 21, 'statue')
    a.compact(8, 16, 4); a.compact(40, 16, 4); a.compact(54, 16, 2, 'w')
    return a.finish()


def high():
    a = Page(); a.main()
    a.page_room(14, 1, 25, 11, 26, 12, 'High temple of the chief god')
    for x in range(16, 38, 3): a.put(x, 3, 'statue'); a.put(x, 9, 'statue')
    a.put(26, 6, 'statue'); a.put(15, 2, 'box'); a.put(37, 2, 'box')
    a.page_room(5, 7, 5, 5, 7, 12, 'Chapel'); a.put(7, 8, 'statue')
    a.page_room(43, 7, 5, 5, 45, 12, 'Chapel'); a.put(45, 8, 'statue')
    for x in (51, 55):
        a.page_room(x, 9, 3, 3, x + 1, 12, 'Priest'); a.put(x, 9, 'bed'); a.put(x + 2, 9, 'chest'); a.put(x + 2, 11, 'cab')
    a.plaza(18, 16, 17, 3)
    a.compact(8, 16, 4); a.compact(40, 16, 4); a.compact(54, 16, 4, 'w')
    for i in range(4): a.page_home(19 + i * 4, 20, 19 + i * 4, 19)
    return a.finish()


def garden():
    a = Page(); a.main()
    a.street(19, 9, 15, 3); a.street(25, 12, 3, 1)
    a.page_room(18, 17, 17, 11, 26, 16, 'Cave garden'); a.put(26, 22, 'statue')
    a.page_room(17, 1, 7, 7, 20, 8, 'Chapel'); a.put(20, 3, 'statue')
    a.page_room(29, 1, 7, 7, 32, 8, 'Chapel'); a.put(32, 3, 'statue')
    a.page_room(5, 7, 5, 5, 7, 12, 'Chapel'); a.put(7, 8, 'statue')
    a.page_room(43, 7, 5, 5, 45, 12, 'Chapel'); a.put(45, 8, 'statue')
    a.page_room(51, 8, 5, 4, 53, 12, 'Meditation'); a.put(52, 9, 'chair'); a.put(54, 9, 'chair')
    a.compact(8, 16, 4); a.compact(44, 16, 4); a.compact(56, 16, 4, 'w')
    return a.finish()


LAYOUTS = {'barracks': {'drill': drill, 'heroes': heroes, 'ready': ready},
           'guilds': {'row': row, 'square': square, 'cloister': cloister},
           'temple': {'pantheon': pantheon, 'high': high, 'garden': garden}}

# 0.100.225: the layouts as written here, kept apart from the file's (fortress_layout_files.install replaces LAYOUTS'
# entries): a district laid before the northwest stair is always rebuilt from these.
BUILTIN = {k: dict(v) for k, v in LAYOUTS.items()}
